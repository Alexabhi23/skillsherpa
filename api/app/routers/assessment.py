"""Assessment router – quiz generation and submission."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.ai.client import safe_generate
from app.ai.fallback import quiz_fallback
from app.ai.prompts import quiz_prompt
from app.deps import CurrentUser, DbSession
from app.models import Assessment, Event, ReadinessSnapshot, RoleChoice, UserSkill
from app.schemas import QuizRequest, QuizResponse, QuizResult, QuizSubmitRequest
from app.services.data_loader import all_skill_ids, load_roles, skill_lookup
from app.services.scoring import readiness_score

router = APIRouter()


@router.post("/quiz", response_model=list[QuizResponse])
def generate_quiz(
    body: QuizRequest,
    user: CurrentUser,
    session: DbSession,
) -> list[QuizResponse]:
    valid_ids = all_skill_ids()
    for sid in body.skill_ids:
        if sid not in valid_ids:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown skill_id: {sid}")
    if len(body.skill_ids) > 4:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Max 4 skills per request")

    skills_meta = skill_lookup()
    now = datetime.now(UTC)
    results: list[QuizResponse] = []

    for sid in body.skill_ids:
        skill_name = skills_meta.get(sid, {}).get("name", sid)
        us = session.exec(
            select(UserSkill).where(
                UserSkill.user_id == user.id, UserSkill.skill_id == sid
            )
        ).first()
        level = us.level if us else 0
        sys_p, usr_p = quiz_prompt(skill_name, level, sid)
        quiz_data = safe_generate(
            sys_p,
            usr_p,
            QuizResponse,
            lambda s=sid, n=skill_name: quiz_fallback(s, n),
            user_id=user.id,
            valid_skill_ids={sid},
            check_grounding=True,
        )
        normalized = QuizResponse(skill_id=sid, questions=quiz_data.questions)
        session.add(
            Assessment(
                user_id=user.id,
                skill_id=sid,
                questions=json.dumps([q.model_dump() for q in normalized.questions]),
                score_pct=0.0,
                taken_at=now,
            )
        )
        results.append(normalized)

    session.commit()
    return results


@router.post("/submit", response_model=QuizResult)
def submit_quiz(
    body: QuizSubmitRequest,
    user: CurrentUser,
    session: DbSession,
) -> QuizResult:
    valid_ids = all_skill_ids()
    if body.skill_id not in valid_ids:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown skill_id: {body.skill_id}"
        )

    assessment = session.exec(
        select(Assessment)
        .where(Assessment.user_id == user.id, Assessment.skill_id == body.skill_id)
        .order_by(Assessment.taken_at.desc())  # type: ignore[union-attr]
    ).first()
    questions_data: list[dict] = (
        json.loads(assessment.questions) if assessment and assessment.questions else []
    )
    if not questions_data:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "No generated quiz found for this skill"
        )
    if len(body.answers) != len(questions_data):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Expected {len(questions_data)} answers, got {len(body.answers)}",
        )

    explanations: list[dict] = []
    correct_count = 0
    for ans, q in zip(body.answers, questions_data):
        expected = int(q.get("correct", -1))
        is_correct = ans == expected
        if is_correct:
            correct_count += 1
        explanations.append(
            {
                "question_id": q.get("id"),
                "selected": ans,
                "correct": expected,
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
            }
        )

    score_pct = round((correct_count / len(questions_data)) * 100.0, 1)
    if score_pct >= 80:
        new_level = 3
    elif score_pct >= 50:
        new_level = 2
    else:
        new_level = 1

    us = session.exec(
        select(UserSkill).where(
            UserSkill.user_id == user.id, UserSkill.skill_id == body.skill_id
        )
    ).first()
    old_confidence = us.confidence if us else "none"
    now = datetime.now(UTC)
    if us:
        if us.confidence == "proven":
            effective_confidence = "proven"
            effective_level = max(us.level, new_level)
        else:
            effective_confidence = "quizzed"
            effective_level = new_level
        us.level = effective_level
        us.confidence = effective_confidence
        us.updated_at = now
    else:
        effective_confidence = "quizzed"
        effective_level = new_level
        us = UserSkill(
            user_id=user.id,
            skill_id=body.skill_id,
            level=effective_level,
            confidence=effective_confidence,
            updated_at=now,
        )
    session.add(us)
    session.flush()

    rc = session.exec(
        select(RoleChoice).where(
            RoleChoice.user_id == user.id, RoleChoice.is_active == True
        )
    ).first()
    if rc:
        role = next((r for r in load_roles() if r["id"] == rc.role_id), None)
        if role:
            user_skills = list(
                session.exec(
                    select(UserSkill).where(UserSkill.user_id == user.id)
                ).all()
            )
            readiness = readiness_score(user_skills, role)
            session.add(
                ReadinessSnapshot(
                    user_id=user.id,
                    role_id=rc.role_id,
                    score=round(readiness, 1),
                    taken_at=now,
                )
            )

    assessment.score_pct = score_pct
    assessment.taken_at = now
    session.add(assessment)
    session.add(
        Event(
            user_id=user.id,
            name="quiz_completed",
            props=json.dumps({"skill_id": body.skill_id, "score": score_pct}),
        )
    )
    session.commit()

    return QuizResult(
        skill_id=body.skill_id,
        score_pct=score_pct,
        old_confidence=old_confidence,
        new_confidence=effective_confidence,
        new_level=effective_level,
        confidence=effective_confidence,
        explanations=explanations,
    )
