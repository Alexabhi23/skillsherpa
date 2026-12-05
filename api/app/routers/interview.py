"""Interview router – mock interview question generation, answer evaluation, history."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, status
from pydantic import BaseModel
from sqlmodel import select

from app.ai.client import safe_generate
from app.ai.fallback import answer_feedback_fallback, interview_questions_fallback
from app.ai.prompts import answer_feedback_prompt, interview_questions_prompt
from app.deps import CurrentUser, DbSession
from app.models import Event, InterviewAttempt, RoleChoice, UserSkill
from app.schemas import (
    AnswerFeedback,
    AnswerFeedbackSchema,
    AnswerSubmit,
    InterviewQuestion,
    InterviewSet,
    InterviewSetSchema,
)
from app.services.data_loader import all_skill_ids, load_roles

router = APIRouter()


class InterviewGenerateRequest(BaseModel):
    role_id: str | None = None
    skill_ids: list[str] | None = None


@router.post("/generate", response_model=InterviewSet)
def generate_interview(
    user: CurrentUser,
    session: DbSession,
    body: Annotated[InterviewGenerateRequest | None, Body()] = None,
) -> InterviewSet:
    valid_ids = all_skill_ids()
    roles = load_roles()

    role_id = body.role_id if body and body.role_id else None
    if not role_id:
        rc = session.exec(
            select(RoleChoice).where(
                RoleChoice.user_id == user.id, RoleChoice.is_active.is_(True)
            )  # type: ignore[attr-defined]
        ).first()
        role_id = rc.role_id if rc else roles[0]["id"]

    role = next((r for r in roles if r["id"] == role_id), None)
    if not role:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")

    if body and body.skill_ids:
        for sid in body.skill_ids:
            if sid not in valid_ids:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST, f"Unknown skill_id: {sid}"
                )
        target_skills = body.skill_ids[:3]
    else:
        user_skills = list(
            session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
        )
        skill_lvl = {us.skill_id: us.level for us in user_skills}
        sorted_role_skills = sorted(
            role.get("skills", []),
            key=lambda sk: (
                skill_lvl.get(sk["skill_id"], 0) - int(sk.get("level_required", 2)),
                -int(sk.get("weight", 1)),
            ),
        )
        target_skills = [sk["skill_id"] for sk in sorted_role_skills[:3]]

    target_set = set(target_skills)
    sys_p, usr_p = interview_questions_prompt(role["name"], target_skills)
    raw_set = safe_generate(
        sys_p,
        usr_p,
        InterviewSetSchema,
        lambda: interview_questions_fallback(target_skills),
        user_id=user.id,
        valid_skill_ids=target_set,
        check_grounding=True,
    )
    questions = [
        InterviewQuestion(skill_id=q["skill_id"], question=q["question"])
        for q in raw_set.questions
        if q.get("skill_id") in target_set and q.get("question")
    ]
    if len(questions) < 3 and target_skills:
        fb = interview_questions_fallback(target_skills)
        existing_pairs = {(q.skill_id, q.question) for q in questions}
        covered_skills = {q.skill_id for q in questions}
        fb_items = [InterviewQuestion(**q) for q in fb.questions]
        for item in fb_items:
            if len(questions) >= 3:
                break
            if (
                item.skill_id not in covered_skills
                and (item.skill_id, item.question) not in existing_pairs
            ):
                questions.append(item)
                covered_skills.add(item.skill_id)
                existing_pairs.add((item.skill_id, item.question))
        for item in fb_items:
            if len(questions) >= 3:
                break
            if (item.skill_id, item.question) not in existing_pairs:
                questions.append(item)
                existing_pairs.add((item.skill_id, item.question))
    return InterviewSet(questions=questions)


@router.get("", response_model=InterviewSet)
@router.get("/", response_model=InterviewSet, include_in_schema=False)
def get_interview_set(user: CurrentUser, session: DbSession) -> InterviewSet:
    return generate_interview(user=user, session=session, body=None)


@router.post("/answer", response_model=AnswerFeedback)
def submit_answer(
    body: AnswerSubmit,
    user: CurrentUser,
    session: DbSession,
) -> AnswerFeedback:
    if body.skill_id not in all_skill_ids():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown skill_id: {body.skill_id}"
        )

    sys_p, usr_p = answer_feedback_prompt(body.skill_id, body.question, body.answer)
    fb = safe_generate(
        sys_p,
        usr_p,
        AnswerFeedbackSchema,
        lambda: answer_feedback_fallback(body.skill_id, body.answer),
        user_id=user.id,
    )
    result = AnswerFeedback(
        score=fb.score,
        strengths=fb.strengths,
        improve=fb.improve,
        model_outline=fb.model_outline,
    )
    attempt = InterviewAttempt(
        user_id=user.id,
        skill_id=body.skill_id,
        question=body.question,
        answer=body.answer,
        feedback=result.model_dump_json(),
    )
    session.add(attempt)
    session.add(
        Event(
            user_id=user.id,
            name="interview_answered",
            props=json.dumps({"skill_id": body.skill_id, "score": result.score}),
        )
    )
    session.commit()
    return result


@router.get("/history")
def interview_history(user: CurrentUser, session: DbSession) -> list[dict]:
    rows = list(
        session.exec(
            select(InterviewAttempt)
            .where(InterviewAttempt.user_id == user.id)
            .order_by(InterviewAttempt.created_at.desc())  # type: ignore[union-attr]
            .limit(20)
        ).all()
    )
    out: list[dict] = []
    for row in rows:
        try:
            fb = json.loads(row.feedback)
        except json.JSONDecodeError:
            fb = {}
        out.append(
            {
                "id": row.id,
                "skill_id": row.skill_id,
                "question": row.question,
                "answer": row.answer,
                "feedback": fb,
                "created_at": row.created_at.isoformat(),
            }
        )
    return out
