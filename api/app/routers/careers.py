"""Careers router – list roles with match scores, choose, compare."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select

from app.ai.client import safe_generate
from app.ai.fallback import career_explanation_fallback
from app.ai.prompts import career_explanation_prompt
from app.deps import CurrentUser, DbSession
from app.models import Event, Profile, RoleChoice, UserSkill
from app.schemas import (
    CareerExplanation,
    CareerListResponse,
    RoleChoiceRequest,
    RoleChoiceResponse,
    RoleInfo,
    RoleSkillInfo,
)
from app.services.data_loader import load_roles
from app.services.matching import compute_match

router = APIRouter()


def _build_role_info(
    role: dict,
    profile: Profile,
    user_skills: list[UserSkill],
    use_llm: bool = True,
    user_id: str | None = None,
) -> RoleInfo:
    match_pct = compute_match(profile, role, user_skills)
    skill_map = {s.skill_id: s for s in user_skills}
    skills_info = [
        RoleSkillInfo(
            skill_id=sk["skill_id"],
            name=sk["name"],
            weight=sk["weight"],
            level_required=sk["level_required"],
            user_level=skill_map[sk["skill_id"]].level
            if sk["skill_id"] in skill_map
            else 0,
        )
        for sk in role["skills"]
    ]
    overlaps = [sk["name"] for sk in role["skills"] if sk["skill_id"] in skill_map]

    if use_llm:
        sys_p, usr_p = career_explanation_prompt(role, overlaps, match_pct)
        result = safe_generate(
            sys_p,
            usr_p,
            CareerExplanation,
            lambda r=role["name"], ov=overlaps: career_explanation_fallback(r, ov),
            user_id=user_id,
        )
    else:
        result = career_explanation_fallback(role["name"], overlaps)

    return RoleInfo(
        id=role["id"],
        name=role["name"],
        summary=role["summary"],
        match_pct=round(match_pct, 1),
        why_this_fits=result.why_this_fits,
        first_step=result.first_step,
        skills=skills_info,
    )


@router.get("", response_model=CareerListResponse)
@router.get("/", response_model=CareerListResponse, include_in_schema=False)
def list_careers(user: CurrentUser, session: DbSession) -> CareerListResponse:
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile required")
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    roles = load_roles()
    ranked = sorted(
        roles,
        key=lambda r: compute_match(profile, r, user_skills),
        reverse=True,
    )
    infos = [
        _build_role_info(r, profile, user_skills, use_llm=(idx < 3), user_id=user.id)
        for idx, r in enumerate(ranked)
    ]
    infos.sort(key=lambda r: r.match_pct, reverse=True)
    return CareerListResponse(roles=infos)


@router.post("/choose", response_model=RoleChoiceResponse)
def choose_role(
    body: RoleChoiceRequest,
    user: CurrentUser,
    session: DbSession,
) -> RoleChoiceResponse:
    roles = load_roles()
    role = next((r for r in roles if r["id"] == body.role_id), None)
    if not role:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    # Deactivate existing choices
    existing = session.exec(
        select(RoleChoice).where(
            RoleChoice.user_id == user.id, RoleChoice.is_active == True
        )
    ).all()
    for rc in existing:
        rc.is_active = False
        session.add(rc)
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    match_pct = compute_match(profile, role, user_skills) if profile else 0.0
    choice = RoleChoice(
        user_id=user.id, role_id=body.role_id, match_pct=round(match_pct, 1)
    )
    session.add(choice)
    session.add(
        Event(
            user_id=user.id,
            name="role_selected",
            props=json.dumps({"role_id": body.role_id}),
        )
    )
    session.commit()
    return RoleChoiceResponse(role_id=choice.role_id, match_pct=choice.match_pct)


@router.get("/compare")
def compare_roles(
    user: CurrentUser,
    session: DbSession,
    ids: str = Query(..., description="Comma-separated role ids"),
) -> dict:
    role_ids = [i.strip() for i in ids.split(",")][:2]
    roles = load_roles()
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    result = []
    for rid in role_ids:
        role = next((r for r in roles if r["id"] == rid), None)
        if role:
            result.append(
                _build_role_info(
                    role, profile, user_skills, use_llm=False, user_id=user.id
                )
            )
    return {"roles": [r.model_dump() for r in result]}
