"""Projects router – list, inspect, and track portfolio projects."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select

from app.deps import CurrentUser, DbSession
from app.models import Event, ProjectProgress, ReadinessSnapshot, RoleChoice, UserSkill
from app.schemas import ProjectInfo, ProjectListResponse, ProjectUpdateRequest
from app.services.data_loader import load_projects, load_roles
from app.services.scoring import readiness_score

router = APIRouter()
_VALID_STATUSES = {"not_started", "in_progress", "done"}


def _merge_project(project: dict, progress: ProjectProgress | None) -> ProjectInfo:
    return ProjectInfo(
        id=project["id"],
        role_id=project["role_id"],
        name=project["name"],
        level=project["level"],
        description=project["description"],
        acceptance_checklist=project.get("acceptance_checklist", []),
        skills_used=project.get("skills_used", []),
        status=progress.status if progress else "not_started",
        repo_url=progress.repo_url if progress else None,
    )


@router.get("", response_model=ProjectListResponse)
@router.get("/", response_model=ProjectListResponse, include_in_schema=False)
def list_projects(
    user: CurrentUser,
    session: DbSession,
    role_id: str | None = Query(default=None),
) -> ProjectListResponse:
    projects = load_projects()
    if role_id:
        projects = [p for p in projects if p.get("role_id") == role_id]
    prog_rows = list(
        session.exec(
            select(ProjectProgress).where(ProjectProgress.user_id == user.id)
        ).all()
    )
    prog_map = {p.project_id: p for p in prog_rows}
    return ProjectListResponse(
        projects=[_merge_project(p, prog_map.get(p["id"])) for p in projects]
    )


@router.get("/{project_id}", response_model=ProjectInfo)
def get_project(project_id: str, user: CurrentUser, session: DbSession) -> ProjectInfo:
    project = next((p for p in load_projects() if p["id"] == project_id), None)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    prog = session.exec(
        select(ProjectProgress).where(
            ProjectProgress.user_id == user.id,
            ProjectProgress.project_id == project_id,
        )
    ).first()
    return _merge_project(project, prog)


@router.put("/{project_id}", response_model=ProjectInfo)
@router.patch("/{project_id}", response_model=ProjectInfo)
def update_project(
    project_id: str,
    body: ProjectUpdateRequest,
    user: CurrentUser,
    session: DbSession,
) -> ProjectInfo:
    project = next((p for p in load_projects() if p["id"] == project_id), None)
    if not project:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    if body.status is not None and body.status not in _VALID_STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid project status")

    prog = session.exec(
        select(ProjectProgress).where(
            ProjectProgress.user_id == user.id,
            ProjectProgress.project_id == project_id,
        )
    ).first()
    if not prog:
        prog = ProjectProgress(user_id=user.id, project_id=project_id)

    prev_status = prog.status
    if body.status is not None:
        prog.status = body.status
    if body.repo_url is not None:
        prog.repo_url = body.repo_url
    session.add(prog)

    if prog.status == "done" and prev_status != "done":
        now = datetime.now(UTC)
        session.add(
            Event(
                user_id=user.id,
                name="project_completed",
                props=json.dumps(
                    {"project_id": project_id, "role_id": project["role_id"]}
                ),
                ts=now,
            )
        )
        # Completing a project proves the skills used in it.
        for sid in project.get("skills_used", []):
            us = session.exec(
                select(UserSkill).where(
                    UserSkill.user_id == user.id, UserSkill.skill_id == sid
                )
            ).first()
            if us:
                us.confidence = "proven"
                us.level = max(us.level, 2)
                us.updated_at = now
                session.add(us)
            else:
                session.add(
                    UserSkill(
                        user_id=user.id,
                        skill_id=sid,
                        level=2,
                        confidence="proven",
                        updated_at=now,
                    )
                )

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
                score = readiness_score(user_skills, role)
                session.add(
                    ReadinessSnapshot(
                        user_id=user.id,
                        role_id=rc.role_id,
                        score=round(score, 1),
                        taken_at=now,
                    )
                )

    session.commit()
    session.refresh(prog)
    return _merge_project(project, prog)
