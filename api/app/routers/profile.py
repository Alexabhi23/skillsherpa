"""Profile router – get and update user profile and claimed skills."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session, select

from app.deps import CurrentUser, DbSession
from app.models import Event, Profile, UserSkill
from app.schemas import (
    ProfileResponse,
    ProfileUpdate,
    SkillClaim,
    SkillListResponse,
    SkillResponse,
)
from app.services.data_loader import all_skill_ids, load_roles

router = APIRouter()


def _to_response(p: Profile) -> ProfileResponse:
    interests: list[str] = []
    if p.interests:
        try:
            interests = json.loads(p.interests)
        except json.JSONDecodeError:
            interests = []
    return ProfileResponse(
        user_id=p.user_id,
        education=p.education,
        branch=p.branch,
        year=p.year,
        interests=interests,
        goal_role=p.goal_role,
        hours_per_week=p.hours_per_week,
        target_weeks=p.target_weeks,
        onboarding_step=p.onboarding_step,
    )


def _maybe_log_onboarded(session: Session, user_id: str, onboarding_step: int) -> None:
    if onboarding_step < 4:
        return
    already = session.exec(
        select(Event).where(Event.user_id == user_id, Event.name == "onboarded")
    ).first()
    if not already:
        session.add(
            Event(
                user_id=user_id,
                name="onboarded",
                props=json.dumps({"step": onboarding_step}),
            )
        )


@router.get("", response_model=ProfileResponse)
@router.get("/", response_model=ProfileResponse, include_in_schema=False)
def get_profile(user: CurrentUser, session: DbSession) -> ProfileResponse:
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    return _to_response(profile)


@router.put("", response_model=ProfileResponse)
@router.put("/", response_model=ProfileResponse, include_in_schema=False)
def update_profile(
    body: ProfileUpdate,
    user: CurrentUser,
    session: DbSession,
) -> ProfileResponse:
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    data = body.model_dump(exclude_unset=True)
    if data.get("goal_role"):
        valid_roles = {r["id"] for r in load_roles()}
        if data["goal_role"] not in valid_roles:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Unknown goal_role: {data['goal_role']}",
            )
    if "interests" in data and data["interests"] is not None:
        data["interests"] = json.dumps(data["interests"])
    for key, val in data.items():
        setattr(profile, key, val)
    session.add(profile)
    _maybe_log_onboarded(session, user.id, profile.onboarding_step)
    session.commit()
    session.refresh(profile)
    return _to_response(profile)


@router.get("/skills", response_model=SkillListResponse)
def get_skills(user: CurrentUser, session: DbSession) -> SkillListResponse:
    rows = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    return SkillListResponse(
        skills=[
            SkillResponse(
                skill_id=r.skill_id,
                level=r.level,
                confidence=r.confidence,
                updated_at=r.updated_at,
            )
            for r in rows
        ]
    )


@router.put("/skills", response_model=SkillListResponse)
def put_skills(
    body: list[SkillClaim],
    user: CurrentUser,
    session: DbSession,
) -> SkillListResponse:
    valid_ids = all_skill_ids()
    deduped: dict[str, SkillClaim] = {}
    for claim in body:
        if claim.skill_id not in valid_ids:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f"Unknown skill_id: {claim.skill_id}"
            )
        deduped[claim.skill_id] = claim

    now = datetime.now(UTC)
    existing = {
        us.skill_id: us
        for us in session.exec(
            select(UserSkill).where(UserSkill.user_id == user.id)
        ).all()
    }
    for claim in deduped.values():
        if claim.skill_id in existing:
            us = existing[claim.skill_id]
            if claim.level == 0:
                if us.confidence == "claimed":
                    session.delete(us)
                continue
            if us.confidence in ("quizzed", "proven"):
                if claim.level > us.level:
                    us.level = claim.level
                    us.updated_at = now
                    session.add(us)
            else:
                us.level = claim.level
                us.confidence = "claimed"
                us.updated_at = now
                session.add(us)
        elif claim.level > 0:
            us = UserSkill(
                user_id=user.id,
                skill_id=claim.skill_id,
                level=claim.level,
                confidence="claimed",
                updated_at=now,
            )
            session.add(us)

    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if profile:
        _maybe_log_onboarded(session, user.id, profile.onboarding_step)

    session.commit()
    rows = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    return SkillListResponse(
        skills=[
            SkillResponse(
                skill_id=r.skill_id,
                level=r.level,
                confidence=r.confidence,
                updated_at=r.updated_at,
            )
            for r in rows
        ]
    )
