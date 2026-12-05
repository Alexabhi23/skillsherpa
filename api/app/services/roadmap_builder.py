"""Helpers for building, persisting, and serializing weekly roadmaps."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.ai.client import safe_generate
from app.ai.fallback import week_content_fallback
from app.ai.prompts import week_content_prompt
from app.models import Roadmap, RoleChoice, Task, WeekPlan
from app.schemas import RoadmapResponse, TaskInfo, WeekContent, WeekInfo
from app.services.data_loader import (
    load_projects,
    load_resources,
    load_roles,
    resources_for_skill,
    skill_lookup,
)


def get_active_role(
    user_id: str, session: Session
) -> tuple[RoleChoice, dict[str, Any]]:
    """Return the user's active RoleChoice and role definition or raise 404."""
    rc = session.exec(
        select(RoleChoice).where(
            RoleChoice.user_id == user_id, RoleChoice.is_active.is_(True)
        )  # type: ignore[attr-defined]
    ).first()
    if not rc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active role")
    role = next((r for r in load_roles() if r["id"] == rc.role_id), None)
    if not role:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    return rc, role


def _pick_resource_id(skill_ids: list[str]) -> str | None:
    for sid in skill_ids:
        res = resources_for_skill(sid)
        if res:
            return res[0]["id"]
    return None


def _pick_resource_for_task(td: Any, skill_ids: list[str]) -> str | None:
    """Match a task's title against the week's skills to pick the best resource_id."""
    if not skill_ids:
        return None
    title = (
        td.title
        if isinstance(td, BaseModel) or hasattr(td, "title")
        else str(td.get("title", ""))
        if isinstance(td, dict)
        else ""
    ).lower()
    if title:
        lookup = skill_lookup()
        for sid in skill_ids:
            sname = str(lookup.get(sid, {}).get("name", sid)).lower()
            if sname in title or sid.lower() in title:
                res = resources_for_skill(sid)
                if res:
                    return res[0]["id"]
        best_sid: str | None = None
        best_hits = 0
        title_tokens = set(re.findall(r"[a-z0-9+#.]+", title))
        for sid in skill_ids:
            sname = str(lookup.get(sid, {}).get("name", sid)).lower()
            skill_tokens = {
                tok
                for tok in re.findall(r"[a-z0-9+#.]+", f"{sid.lower()} {sname}")
                if len(tok) >= 3
            }
            hits = len(title_tokens & skill_tokens)
            if hits > best_hits and resources_for_skill(sid):
                best_hits = hits
                best_sid = sid
        if best_sid:
            return resources_for_skill(best_sid)[0]["id"]
    return _pick_resource_id(skill_ids)


def _pick_role_project(role_id: str) -> dict[str, Any] | None:
    projects = [p for p in load_projects() if p.get("role_id") == role_id]
    if not projects:
        return None
    for lvl in ("intermediate", "beginner", "advanced"):
        match = next((p for p in projects if p.get("level") == lvl), None)
        if match:
            return match
    return projects[0]


def create_roadmap_shell(user_id: str, role_id: str, session: Session) -> Roadmap:
    """Mark prior active roadmaps replaced and create a new active Roadmap row."""
    old = list(session.exec(select(Roadmap).where(Roadmap.user_id == user_id)).all())
    for item in old:
        if item.status == "active":
            item.status = "replaced"
            session.add(item)
    next_ver = max((item.version for item in old), default=0) + 1
    roadmap = Roadmap(user_id=user_id, role_id=role_id, version=next_ver)
    session.add(roadmap)
    session.flush()
    return roadmap


def _resource_meta(resource_id: str | None) -> tuple[str | None, str | None]:
    if not resource_id:
        return None, None
    res_map = {r["id"]: r for r in load_resources()}
    item = res_map.get(resource_id)
    if not item:
        return None, None
    return item.get("title"), item.get("url")


def _add_task(
    session: Session,
    week_plan_id: str,
    title: str,
    minutes: int,
    acceptance: list[str],
    resource_id: str | None,
) -> TaskInfo:
    task = Task(
        week_plan_id=week_plan_id,
        title=title,
        minutes=max(20, min(45, minutes)),
        acceptance=json.dumps(acceptance),
        resource_id=resource_id,
    )
    session.add(task)
    session.flush()
    res_title, res_url = _resource_meta(task.resource_id)
    return TaskInfo(
        id=task.id,
        title=task.title,
        minutes=task.minutes,
        acceptance=acceptance,
        resource_id=task.resource_id,
        resource_title=res_title,
        resource_url=res_url,
        status=task.status,
        done_at=task.done_at,
    )


def persist_week(
    session: Session,
    roadmap_id: str,
    user_id: str,
    wp_raw: dict[str, Any],
    role_id: str,
    is_last: bool,
) -> WeekInfo:
    """Generate content for one scheduled week, persist WeekPlan/Tasks, return WeekInfo."""
    skill_objs = wp_raw.get("skills", [])
    skill_names = list(dict.fromkeys(g.name for g in skill_objs))
    skill_ids = list(dict.fromkeys(g.skill_id for g in skill_objs))
    carried_tasks = wp_raw.get("carried_tasks", [])
    carried_minutes = sum(int(ct.get("minutes", 30)) for ct in carried_tasks)
    hours_budget = float(wp_raw["hours_budget"])
    remaining_budget_hours = (
        max(0.5, round(hours_budget - carried_minutes / 60.0, 1))
        if carried_tasks
        else hours_budget
    )
    sys_p, usr_p = week_content_prompt(
        wp_raw["week_no"], skill_names, remaining_budget_hours
    )
    content = safe_generate(
        sys_p,
        usr_p,
        WeekContent,
        lambda w=wp_raw["week_no"], s=skill_names, h=remaining_budget_hours: (
            week_content_fallback(w, s, h)
        ),
        user_id=user_id,
    )

    project = _pick_role_project(role_id) if is_last else None
    milestone = (
        f"{content.milestone} | Portfolio Project: {project['name']}"
        if project
        else content.milestone
    )
    wp = WeekPlan(
        roadmap_id=roadmap_id,
        week_no=wp_raw["week_no"],
        focus=content.focus,
        milestone=milestone,
        hours_budget=hours_budget,
    )
    session.add(wp)
    session.flush()

    default_res = _pick_resource_id(skill_ids)
    tasks_out: list[TaskInfo] = []
    for ct in carried_tasks:
        acc = ct["acceptance"]
        acc_list = json.loads(acc) if isinstance(acc, str) else list(acc)
        tasks_out.append(
            _add_task(
                session,
                wp.id,
                ct["title"],
                int(ct.get("minutes", 30)),
                acc_list,
                ct.get("resource_id") or default_res,
            )
        )

    should_add_new_tasks = not (
        carried_tasks and not skill_objs and carried_minutes >= hours_budget * 60
    )
    if should_add_new_tasks:
        for td in content.tasks:
            if isinstance(td, BaseModel):
                title = td.title
                minutes = td.minutes
                acceptance = list(td.acceptance)
            else:
                title = str(td.get("title", "Study"))
                minutes = int(td.get("minutes", 30))
                acceptance = list(td.get("acceptance", []))
            tasks_out.append(
                _add_task(
                    session,
                    wp.id,
                    title,
                    minutes,
                    acceptance,
                    _pick_resource_for_task(td, skill_ids),
                )
            )

    if project:
        tasks_out.append(
            _add_task(
                session,
                wp.id,
                f"Portfolio Capstone: {project['name']}",
                45,
                list(project.get("acceptance_checklist", [])),
                default_res,
            )
        )

    return WeekInfo(
        id=wp.id,
        week_no=wp.week_no,
        focus=wp.focus,
        milestone=wp.milestone,
        hours_budget=wp.hours_budget,
        tasks=tasks_out,
    )


def build_roadmap_response(roadmap: Roadmap, session: Session) -> RoadmapResponse:
    """Serialize a Roadmap and its WeekPlans/Tasks from DB."""
    weeks_db = list(
        session.exec(
            select(WeekPlan)
            .where(WeekPlan.roadmap_id == roadmap.id)
            .order_by(WeekPlan.week_no)
        ).all()
    )
    weeks: list[WeekInfo] = []
    for wp in weeks_db:
        tasks_db = list(
            session.exec(select(Task).where(Task.week_plan_id == wp.id)).all()
        )
        tasks = []
        for t in tasks_db:
            res_title, res_url = _resource_meta(t.resource_id)
            tasks.append(
                TaskInfo(
                    id=t.id,
                    title=t.title,
                    minutes=t.minutes,
                    acceptance=json.loads(t.acceptance) if t.acceptance else [],
                    resource_id=t.resource_id,
                    resource_title=res_title,
                    resource_url=res_url,
                    status=t.status,
                    done_at=t.done_at,
                )
            )
        weeks.append(
            WeekInfo(
                id=wp.id,
                week_no=wp.week_no,
                focus=wp.focus,
                milestone=wp.milestone,
                hours_budget=wp.hours_budget,
                tasks=tasks,
            )
        )
    return RoadmapResponse(
        id=roadmap.id,
        role_id=roadmap.role_id,
        version=roadmap.version,
        status=roadmap.status,
        created_at=roadmap.created_at,
        weeks=weeks,
    )
