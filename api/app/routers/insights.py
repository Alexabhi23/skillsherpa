"""Insights router – retention, completion, adherence, replanning, and funnel metrics."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter
from sqlmodel import select

from app.deps import CurrentUser, DbSession
from app.models import Event, Roadmap, Task, User, WeekPlan
from app.schemas import FunnelStep, InsightsResponse

router = APIRouter()

_FUNNEL_STAGES = [
    "signup",
    "onboarded",
    "role_selected",
    "quiz_completed",
    "roadmap_generated",
    "task_done",
    "project_completed",
]


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@router.get("", response_model=InsightsResponse)
@router.get("/", response_model=InsightsResponse, include_in_schema=False)
def get_insights(user: CurrentUser, session: DbSession) -> InsightsResponse:
    users = list(session.exec(select(User)).all())
    events = list(session.exec(select(Event)).all())
    active_roadmaps = list(
        session.exec(select(Roadmap).where(Roadmap.status == "active")).all()
    )

    events_by_user: dict[str, list[Event]] = {}
    users_by_event: dict[str, set[str]] = {stage: set() for stage in _FUNNEL_STAGES}
    replan_triggered = 0
    replan_accepted = 0

    for ev in events:
        events_by_user.setdefault(ev.user_id, []).append(ev)
        if ev.name in users_by_event:
            users_by_event[ev.name].add(ev.user_id)
        if ev.name == "replan_triggered":
            replan_triggered += 1
        elif ev.name == "replan_accepted":
            replan_accepted += 1

    now = datetime.now(UTC)
    d1_cohort = 0
    d7_cohort = 0
    d1_users = 0
    d7_users = 0
    for u in users:
        u_events = events_by_user.get(u.id, [])
        base_ts = _utc(u.created_at)
        age = now - base_ts
        if age >= timedelta(days=1):
            d1_cohort += 1
            if any(_utc(e.ts) - base_ts >= timedelta(days=1) for e in u_events):
                d1_users += 1
        if age >= timedelta(days=7):
            d7_cohort += 1
            if any(_utc(e.ts) - base_ts >= timedelta(days=7) for e in u_events):
                d7_users += 1

    d1_rate = round((d1_users / d1_cohort) * 100.0, 1) if d1_cohort else 0.0
    d7_rate = round((d7_users / d7_cohort) * 100.0, 1) if d7_cohort else 0.0

    # Weekly completion & plan adherence across active roadmaps
    rm_ids = [rm.id for rm in active_roadmaps]
    week_plans = (
        list(
            session.exec(select(WeekPlan).where(WeekPlan.roadmap_id.in_(rm_ids))).all()
        )  # type: ignore[attr-defined]
        if rm_ids
        else []
    )
    wp_ids = [wp.id for wp in week_plans]
    tasks = (
        list(session.exec(select(Task).where(Task.week_plan_id.in_(wp_ids))).all())  # type: ignore[attr-defined]
        if wp_ids
        else []
    )
    total_tasks = len(tasks)
    done_tasks = sum(1 for t in tasks if t.status == "done")
    weekly_completion = (
        round((done_tasks / total_tasks) * 100.0, 1) if total_tasks else 0.0
    )

    tasks_by_wp: dict[str, list[Task]] = {}
    for t in tasks:
        tasks_by_wp.setdefault(t.week_plan_id, []).append(t)

    started_weeks = 0
    adherent_weeks = 0
    for wp in week_plans:
        wp_tasks = tasks_by_wp.get(wp.id, [])
        if not wp_tasks:
            continue
        wp_done = sum(1 for t in wp_tasks if t.status == "done")
        if wp_done > 0:
            started_weeks += 1
            if (wp_done / len(wp_tasks)) >= 0.7:
                adherent_weeks += 1

    plan_adherence = (
        round((adherent_weeks / started_weeks) * 100.0, 1) if started_weeks else 0.0
    )
    replan_acceptance = (
        min(100.0, round((replan_accepted / replan_triggered) * 100.0, 1))
        if replan_triggered
        else 0.0
    )

    funnel = [
        FunnelStep(step=stage, count=len(users_by_event[stage]))
        for stage in _FUNNEL_STAGES
    ]

    return InsightsResponse(
        d1_return_rate=d1_rate,
        d7_return_rate=d7_rate,
        weekly_task_completion=weekly_completion,
        plan_adherence=plan_adherence,
        replan_acceptance=replan_acceptance,
        funnel=funnel,
    )
