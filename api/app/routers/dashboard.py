"""Dashboard router – readiness, streak, task toggle."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.deps import CurrentUser, DbSession
from app.models import (
    Event,
    ReadinessSnapshot,
    Roadmap,
    RoleChoice,
    Task,
    UserSkill,
    WeekPlan,
)
from app.schemas import DashboardResponse, TaskToggleRequest
from app.services.data_loader import load_resources, load_roles
from app.services.scoring import compute_streak, readiness_score, week_completion

router = APIRouter()


@router.get("", response_model=DashboardResponse)
@router.get("/", response_model=DashboardResponse, include_in_schema=False)
def get_dashboard(user: CurrentUser, session: DbSession) -> DashboardResponse:
    # Active role
    rc = session.exec(
        select(RoleChoice).where(
            RoleChoice.user_id == user.id, RoleChoice.is_active == True
        )
    ).first()
    if not rc:
        return DashboardResponse(
            readiness=0, streak=0, week_completion=0, current_week=1
        )

    role = next((r for r in load_roles() if r["id"] == rc.role_id), None)
    user_skills = list(
        session.exec(select(UserSkill).where(UserSkill.user_id == user.id)).all()
    )
    readiness = readiness_score(user_skills, role) if role else 0.0

    # Streak
    events = list(
        session.exec(
            select(Event).where(Event.user_id == user.id, Event.name == "task_done")
        ).all()
    )
    streak = compute_streak(events)

    # Current roadmap and week
    roadmap = session.exec(
        select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.status == "active")
    ).first()
    current_week = 1
    wc = 0.0
    milestones: list[str] = []

    if roadmap:
        weeks = list(
            session.exec(
                select(WeekPlan)
                .where(WeekPlan.roadmap_id == roadmap.id)
                .order_by(WeekPlan.week_no)
            ).all()
        )
        for wp in weeks:
            tasks = list(
                session.exec(select(Task).where(Task.week_plan_id == wp.id)).all()
            )
            done = sum(1 for t in tasks if t.status == "done")
            if done < len(tasks):
                current_week = wp.week_no
                wc = week_completion(tasks)
                break
            milestones.append(wp.milestone)
        else:
            if weeks:
                current_week = weeks[-1].week_no
                wc = 100.0

    # Trend from snapshots
    snaps = list(
        session.exec(
            select(ReadinessSnapshot)
            .where(ReadinessSnapshot.user_id == user.id)
            .order_by(ReadinessSnapshot.taken_at)
        ).all()
    )
    trend = [{"date": s.taken_at.isoformat(), "score": s.score} for s in snaps[-14:]]

    return DashboardResponse(
        readiness=round(readiness, 1),
        streak=streak,
        week_completion=round(wc, 1),
        current_week=current_week,
        milestones=milestones,
        trend=trend,
    )


def _resolve_task_skill_id(
    task: Task, wp: WeekPlan | None, role: dict | None
) -> str | None:
    if task.resource_id:
        res = next(
            (r for r in load_resources() if r.get("id") == task.resource_id), None
        )
        if res and res.get("skill_id"):
            return str(res["skill_id"])
    if role:
        haystack = f"{task.title} {wp.focus if wp else ''}".lower()
        for sk in role.get("skills", []):
            if sk["name"].lower() in haystack or sk["skill_id"].lower() in haystack:
                return str(sk["skill_id"])
        if role.get("skills"):
            return str(role["skills"][0]["skill_id"])
    return None


@router.post("/task")
def toggle_task(body: TaskToggleRequest, user: CurrentUser, session: DbSession) -> dict:
    if body.status not in ("todo", "done"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid task status")
    task = session.exec(select(Task).where(Task.id == body.task_id)).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    # Verify ownership
    wp = session.exec(select(WeekPlan).where(WeekPlan.id == task.week_plan_id)).first()
    if wp:
        rm = session.exec(select(Roadmap).where(Roadmap.id == wp.roadmap_id)).first()
        if rm and rm.user_id != user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not your task")

    now = datetime.now(UTC)
    was_done = task.status == "done"
    task.status = body.status
    task.done_at = now if body.status == "done" else None
    session.add(task)

    score: float | None = None
    if body.status == "done":
        prior_done_events = list(
            session.exec(
                select(Event).where(Event.user_id == user.id, Event.name == "task_done")
            ).all()
        )
        already_credited = False
        for ev in prior_done_events:
            try:
                if json.loads(ev.props).get("task_id") == body.task_id:
                    already_credited = True
                    break
            except (json.JSONDecodeError, AttributeError):
                continue

        session.add(
            Event(
                user_id=user.id,
                name="task_done",
                props=json.dumps({"task_id": body.task_id}),
                ts=now,
            )
        )
        rc = session.exec(
            select(RoleChoice).where(
                RoleChoice.user_id == user.id, RoleChoice.is_active == True
            )
        ).first()
        if rc:
            role = next((r for r in load_roles() if r["id"] == rc.role_id), None)
            if not was_done and not already_credited and role:
                skill_id = _resolve_task_skill_id(task, wp, role)
                if skill_id:
                    us = session.exec(
                        select(UserSkill).where(
                            UserSkill.user_id == user.id, UserSkill.skill_id == skill_id
                        )
                    ).first()
                    week_tasks = (
                        list(
                            session.exec(
                                select(Task).where(Task.week_plan_id == wp.id)
                            ).all()
                        )
                        if wp
                        else []
                    )
                    all_week_done = bool(week_tasks) and all(
                        (t.id == task.id or t.status == "done") for t in week_tasks
                    )
                    if us is None:
                        session.add(
                            UserSkill(
                                user_id=user.id,
                                skill_id=skill_id,
                                level=1,
                                confidence="claimed",
                                updated_at=now,
                            )
                        )
                    elif all_week_done and us.confidence != "proven":
                        us.confidence = "proven"
                        us.level = min(3, max(us.level, 1))
                        us.updated_at = now
                        session.add(us)
                    elif us.level < 3:
                        us.level += 1
                        us.updated_at = now
                        session.add(us)
                    elif us.confidence == "claimed":
                        us.confidence = "quizzed"
                        us.updated_at = now
                        session.add(us)
            session.flush()
            user_skills = list(
                session.exec(
                    select(UserSkill).where(UserSkill.user_id == user.id)
                ).all()
            )
            score = readiness_score(user_skills, role) if role else 0.0
            session.add(
                ReadinessSnapshot(
                    user_id=user.id,
                    role_id=rc.role_id,
                    score=round(score, 1),
                    taken_at=now,
                )
            )

    session.commit()
    return {"task_id": body.task_id, "status": body.status, "readiness": score}
