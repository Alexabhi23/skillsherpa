"""Roadmap router – generate, stream via SSE, retrieve, and replan roadmaps."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from app.ai.client import safe_generate
from app.ai.fallback import replan_note_fallback
from app.ai.prompts import replan_note_prompt
from app.deps import CurrentUser, DbSession
from app.models import Event, Profile, Roadmap, Task, UserSkill, WeekPlan
from app.schemas import ReplanNote, RoadmapResponse
from app.services.matching import compute_gaps
from app.services.replan import replan as compute_replan
from app.services.roadmap_builder import (
    build_roadmap_response,
    create_roadmap_shell,
    get_active_role,
    persist_week,
)
from app.services.scheduler import schedule

router = APIRouter()


class ReplanAcceptBody(BaseModel):
    hours_per_week: int | None = None
    target_weeks: int | None = None


class RoadmapGenerateBody(BaseModel):
    exclude: list[str] | str | None = None


def _parse_exclude(
    query_exclude: str | None,
    body_exclude: list[str] | str | None = None,
) -> set[str]:
    excluded: set[str] = set()
    for raw in (query_exclude, body_exclude):
        if not raw:
            continue
        items = raw.split(",") if isinstance(raw, str) else raw
        for item in items:
            cleaned = str(item).strip()
            if cleaned:
                excluded.add(cleaned)
    return excluded


def _build_week_plans(
    role: dict[str, Any],
    user_skills: list[UserSkill],
    profile: Profile | None,
    exclude_ids: set[str],
) -> list[dict[str, Any]]:
    hpw = profile.hours_per_week if profile else 10
    weeks_count = profile.target_weeks if profile else 12
    if hpw <= 0 or weeks_count <= 0:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "hours_per_week and target_weeks must be positive",
        )
    gaps = compute_gaps(role, user_skills)
    if exclude_ids:
        gaps = [g for g in gaps if g.skill_id not in exclude_ids]
    week_plans_raw = schedule(gaps, hpw, weeks_count, role.get("skills", []))
    if not week_plans_raw:
        # User already meets all role targets (or trimmed all gaps): schedule a 1-week capstone plan.
        week_plans_raw = [
            {
                "week_no": 1,
                "skills": [],
                "hours_budget": float(hpw),
                "hours_allocated": 0.0,
            }
        ]
    return week_plans_raw


def _load_roadmap_tasks(
    roadmap_id: str,
    session: Session,
) -> tuple[list[WeekPlan], list[Task], list[Task]]:
    week_plans = list(
        session.exec(
            select(WeekPlan)
            .where(WeekPlan.roadmap_id == roadmap_id)
            .order_by(WeekPlan.week_no)
        ).all()
    )
    wp_ids = [wp.id for wp in week_plans]
    tasks = (
        list(session.exec(select(Task).where(Task.week_plan_id.in_(wp_ids))).all())  # type: ignore[attr-defined]
        if wp_ids
        else []
    )
    completed = [t for t in tasks if t.status == "done"]
    unfinished = [t for t in tasks if t.status != "done"]
    return week_plans, completed, unfinished


@router.post("/generate", response_model=RoadmapResponse)
def generate_roadmap(
    user: CurrentUser,
    session: DbSession,
    exclude: str | None = Query(default=None),
    body: Annotated[RoadmapGenerateBody | None, Body()] = None,
) -> RoadmapResponse:
    rc, role = get_active_role(user.id, session)
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    exclude_ids = _parse_exclude(exclude, body.exclude if body else None)
    week_plans_raw = _build_week_plans(role, user_skills, profile, exclude_ids)

    roadmap = create_roadmap_shell(user.id, rc.role_id, session)
    for idx, wp_raw in enumerate(week_plans_raw):
        persist_week(
            session,
            roadmap.id,
            user.id,
            wp_raw,
            rc.role_id,
            is_last=(idx == len(week_plans_raw) - 1),
        )

    session.add(
        Event(
            user_id=user.id,
            name="roadmap_generated",
            props=json.dumps({"role_id": rc.role_id}),
        )
    )
    session.commit()
    session.refresh(roadmap)
    return build_roadmap_response(roadmap, session)


@router.get("/stream")
async def stream_roadmap(
    user: CurrentUser,
    session: DbSession,
    generate: int = Query(default=0),
    exclude: str | None = Query(default=None),
) -> StreamingResponse:
    if generate == 1:
        rc, role = get_active_role(user.id, session)
        profile = session.exec(
            select(Profile).where(Profile.user_id == user.id)
        ).first()
        user_skills = list(
            session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
        )
        exclude_ids = _parse_exclude(exclude)
        week_plans_raw = _build_week_plans(role, user_skills, profile, exclude_ids)

        existing_roadmaps = list(
            session.exec(select(Roadmap).where(Roadmap.user_id == user.id)).all()
        )
        next_ver = max((item.version for item in existing_roadmaps), default=0) + 1
        roadmap = Roadmap(
            user_id=user.id, role_id=rc.role_id, version=next_ver, status="draft"
        )
        session.add(roadmap)
        session.commit()
        session.refresh(roadmap)

        async def _stream_new() -> AsyncGenerator[str, None]:
            for idx, wp_raw in enumerate(week_plans_raw):
                week_info = persist_week(
                    session,
                    roadmap.id,
                    user.id,
                    wp_raw,
                    rc.role_id,
                    is_last=(idx == len(week_plans_raw) - 1),
                )
                session.commit()
                yield f"data: {week_info.model_dump_json()}\n\n"
                await asyncio.sleep(0)

            prior_active = list(
                session.exec(
                    select(Roadmap).where(
                        Roadmap.user_id == user.id,
                        Roadmap.status == "active",
                        Roadmap.id != roadmap.id,
                    )
                ).all()
            )
            for item in prior_active:
                item.status = "superseded"
                session.add(item)
            roadmap.status = "active"
            session.add(roadmap)
            session.add(
                Event(
                    user_id=user.id,
                    name="roadmap_generated",
                    props=json.dumps({"role_id": rc.role_id}),
                )
            )
            session.commit()
            yield "data: [DONE]\n\n"

        return StreamingResponse(_stream_new(), media_type="text/event-stream")

    roadmap = session.exec(
        select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status == "active")
    ).first()
    if not roadmap:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active roadmap")
    resp = build_roadmap_response(roadmap, session)

    async def _stream_existing() -> AsyncGenerator[str, None]:
        for week in resp.weeks:
            yield f"data: {week.model_dump_json()}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(_stream_existing(), media_type="text/event-stream")


@router.post("/replan")
def preview_replan(user: CurrentUser, session: DbSession) -> dict[str, Any]:
    roadmap = session.exec(
        select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status == "active")
    ).first()
    if not roadmap:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active roadmap")
    _, role = get_active_role(user.id, session)
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")

    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    week_plans, completed, unfinished = _load_roadmap_tasks(roadmap.id, session)
    res = compute_replan(
        roadmap,
        user_skills,
        completed,
        profile,
        role,
        unfinished_tasks=unfinished,
        week_plans=week_plans,
    )
    sys_p, usr_p = replan_note_prompt(
        res["carried_over_count"],
        res["remaining_weeks"],
        profile.hours_per_week,
        res["dropped_skills"],
    )
    note = safe_generate(
        sys_p,
        usr_p,
        ReplanNote,
        lambda: replan_note_fallback(
            res["carried_over_count"], res["remaining_weeks"], res["dropped_skills"]
        ),
        user_id=user.id,
    )
    session.add(
        Event(
            user_id=user.id,
            name="replan_triggered",
            props=json.dumps({"roadmap_id": roadmap.id}),
        )
    )
    session.commit()

    return {
        "before": res["before"],
        "after": res["after"],
        "replan_note": note.model_dump(),
        "carried_over_count": res["carried_over_count"],
        "dropped_skills": res["dropped_skills"],
    }


@router.post("/replan/accept", response_model=RoadmapResponse)
def accept_replan(
    user: CurrentUser,
    session: DbSession,
    body: Annotated[ReplanAcceptBody | None, Body()] = None,
) -> RoadmapResponse:
    roadmap = session.exec(
        select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status == "active")
    ).first()
    if not roadmap:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active roadmap")
    rc, role = get_active_role(user.id, session)
    profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    if not profile:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")

    if body and body.hours_per_week:
        profile.hours_per_week = body.hours_per_week
    if body and body.target_weeks:
        profile.target_weeks = body.target_weeks
    session.add(profile)

    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    week_plans, completed, unfinished = _load_roadmap_tasks(roadmap.id, session)
    res = compute_replan(
        roadmap,
        user_skills,
        completed,
        profile,
        role,
        unfinished_tasks=unfinished,
        week_plans=week_plans,
    )
    new_roadmap = create_roadmap_shell(user.id, rc.role_id, session)
    weeks_raw = res["weeks"]
    for idx, wp_raw in enumerate(weeks_raw):
        persist_week(
            session,
            new_roadmap.id,
            user.id,
            wp_raw,
            rc.role_id,
            is_last=(idx == len(weeks_raw) - 1),
        )

    session.add(
        Event(
            user_id=user.id,
            name="replan_accepted",
            props=json.dumps(
                {"roadmap_id": new_roadmap.id, "version": new_roadmap.version}
            ),
        )
    )
    session.commit()
    session.refresh(new_roadmap)
    return build_roadmap_response(new_roadmap, session)


@router.get("", response_model=RoadmapResponse)
@router.get("/", response_model=RoadmapResponse, include_in_schema=False)
def get_active_roadmap(user: CurrentUser, session: DbSession) -> RoadmapResponse:
    roadmap = session.exec(
        select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status == "active")
    ).first()
    if not roadmap:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active roadmap")
    return build_roadmap_response(roadmap, session)


@router.get("/{roadmap_id}", response_model=RoadmapResponse)
def get_roadmap(
    roadmap_id: str, user: CurrentUser, session: DbSession
) -> RoadmapResponse:
    roadmap = session.exec(
        select(Roadmap).where(Roadmap.id == roadmap_id, Roadmap.user_id == user.id)
    ).first()
    if not roadmap:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Roadmap not found")
    return build_roadmap_response(roadmap, session)
