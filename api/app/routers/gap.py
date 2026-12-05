"""Gap analysis router – compute, trim, add hours."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.ai.client import safe_generate
from app.ai.fallback import gap_narrative_fallback
from app.ai.prompts import gap_narrative_prompt
from app.deps import CurrentUser, DbSession
from app.models import Profile, RoleChoice, UserSkill
from app.schemas import AddHoursRequest, GapAnalysis, GapNarrative, TrimRequest
from app.services.data_loader import load_roles
from app.services.matching import check_feasibility, compute_gaps

router = APIRouter()


def _active_role(user_id: str, session) -> tuple[RoleChoice, dict]:
    rc = session.exec(
        select(RoleChoice).where(
            RoleChoice.user_id == user_id, RoleChoice.is_active == True
        )
    ).first()
    if not rc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active role selected")
    roles = load_roles()
    role = next((r for r in roles if r["id"] == rc.role_id), None)
    if not role:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role data not found")
    return rc, role


def _build_gap(
    user_id: str,
    session,
    role: dict,
    exclude_ids: list[str] | None = None,
) -> GapAnalysis:
    profile = session.exec(select(Profile).where(Profile.user_id == user_id)).first()
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user_id)).all()
    )
    gaps = compute_gaps(role, user_skills)
    if exclude_ids:
        gaps = [g for g in gaps if g.skill_id not in exclude_ids]
    total_hours = sum(g.est_hours for g in gaps)
    hours_pw = profile.hours_per_week if profile else 10
    weeks = profile.target_weeks if profile else 12
    feasible, budget, _ = check_feasibility(gaps, hours_pw, weeks)

    # LLM narrative
    strengths = [s.skill_id for s in user_skills if s.level >= 2]
    sys_p, usr_p = gap_narrative_prompt(gaps, strengths)
    narr = safe_generate(
        sys_p,
        usr_p,
        GapNarrative,
        lambda: gap_narrative_fallback(gaps),
        user_id=user_id,
    )

    return GapAnalysis(
        gaps=gaps,
        total_gap_hours=round(total_hours, 1),
        budget_hours=float(budget),
        feasible=feasible,
        narrative=narr.narrative,
    )


@router.get("", response_model=GapAnalysis)
@router.get("/", response_model=GapAnalysis, include_in_schema=False)
def get_gap(user: CurrentUser, session: DbSession) -> GapAnalysis:
    _, role = _active_role(user.id, session)
    return _build_gap(user.id, session, role)


@router.post("/trim", response_model=GapAnalysis)
def trim_gap(body: TrimRequest, user: CurrentUser, session: DbSession) -> GapAnalysis:
    _, role = _active_role(user.id, session)
    return _build_gap(user.id, session, role, exclude_ids=body.skill_ids)


@router.post("/add-hours", response_model=GapAnalysis)
def add_hours(
    body: AddHoursRequest, user: CurrentUser, session: DbSession
) -> GapAnalysis:
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    profile.hours_per_week = body.hours_per_week
    session.add(profile)
    session.commit()
    _, role = _active_role(user.id, session)
    return _build_gap(user.id, session, role)
