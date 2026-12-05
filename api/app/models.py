"""SQLModel table definitions for SkillSherpa."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Column, Field, SQLModel, String, Text


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


# ── Users ────────────────────────────────────────────────────────────────


class User(SQLModel, table=True):
    __tablename__ = "users"
    id: str = Field(default_factory=_uuid, primary_key=True)
    email: str = Field(
        sa_column=Column(String(320), unique=True, index=True, nullable=False)
    )
    password_hash: str = Field(sa_column=Column(String(256), nullable=False))
    created_at: datetime = Field(default_factory=_now)


class Profile(SQLModel, table=True):
    __tablename__ = "profiles"
    user_id: str = Field(foreign_key="users.id", primary_key=True)
    education: str | None = None
    branch: str | None = None
    year: int | None = None
    interests: str | None = None  # JSON string
    goal_role: str | None = None
    hours_per_week: int = 10
    target_weeks: int = 12
    onboarding_step: int = 0


# ── Skills & Assessment ──────────────────────────────────────────────────


class UserSkill(SQLModel, table=True):
    __tablename__ = "user_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_id", name="uq_user_skills_user_skill"),
    )
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    skill_id: str
    level: int = Field(default=0, ge=0, le=3)
    confidence: str = Field(default="claimed")  # claimed | quizzed | proven
    updated_at: datetime = Field(default_factory=_now)


class Assessment(SQLModel, table=True):
    __tablename__ = "assessments"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    skill_id: str
    questions: str = Field(default="[]", sa_column=Column(Text))  # JSON
    score_pct: float = 0.0
    taken_at: datetime = Field(default_factory=_now)


# ── Career / Roadmap ────────────────────────────────────────────────────


class RoleChoice(SQLModel, table=True):
    __tablename__ = "role_choices"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    role_id: str
    match_pct: float = 0.0
    is_active: bool = True


class Roadmap(SQLModel, table=True):
    __tablename__ = "roadmaps"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    role_id: str
    version: int = 1
    status: str = "active"  # active | replaced | completed
    created_at: datetime = Field(default_factory=_now)


class WeekPlan(SQLModel, table=True):
    __tablename__ = "week_plans"
    id: str = Field(default_factory=_uuid, primary_key=True)
    roadmap_id: str = Field(foreign_key="roadmaps.id", index=True)
    week_no: int
    focus: str = ""
    milestone: str = ""
    hours_budget: float = 10.0


class Task(SQLModel, table=True):
    __tablename__ = "tasks"
    id: str = Field(default_factory=_uuid, primary_key=True)
    week_plan_id: str = Field(foreign_key="week_plans.id", index=True)
    title: str
    minutes: int = Field(default=30, ge=20, le=45)
    acceptance: str = Field(default="[]", sa_column=Column(Text))  # JSON
    resource_id: str | None = None
    status: str = "todo"  # todo | done
    done_at: datetime | None = None


# ── Progress / Interview ─────────────────────────────────────────────────


class ProjectProgress(SQLModel, table=True):
    __tablename__ = "project_progress"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "project_id", name="uq_project_progress_user_project"
        ),
    )
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    project_id: str
    status: str = "not_started"  # not_started | in_progress | done
    repo_url: str | None = None


class InterviewAttempt(SQLModel, table=True):
    __tablename__ = "interview_attempts"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    skill_id: str
    question: str = Field(sa_column=Column(Text))
    answer: str = Field(default="", sa_column=Column(Text))
    feedback: str = Field(default="{}", sa_column=Column(Text))  # JSON
    created_at: datetime = Field(default_factory=_now)


class ReadinessSnapshot(SQLModel, table=True):
    __tablename__ = "readiness_snapshots"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    role_id: str
    score: float = 0.0
    taken_at: datetime = Field(default_factory=_now)


# ── Analytics ────────────────────────────────────────────────────────────


class Event(SQLModel, table=True):
    __tablename__ = "events"
    id: str = Field(default_factory=_uuid, primary_key=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    name: str
    props: str = Field(default="{}", sa_column=Column(Text))  # JSON
    ts: datetime = Field(default_factory=_now)


class AICache(SQLModel, table=True):
    __tablename__ = "ai_cache"
    key: str = Field(sa_column=Column(String(128), primary_key=True))
    payload: str = Field(default="{}", sa_column=Column(Text))  # JSON
    created_at: datetime = Field(default_factory=_now)
