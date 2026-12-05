"""Pydantic v2 schemas for every API request / response."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

# ── Auth ─────────────────────────────────────────────────────────────────


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserResponse
    message: str = "ok"


# ── Profile ──────────────────────────────────────────────────────────────


class ProfileUpdate(BaseModel):
    education: str | None = None
    branch: str | None = None
    year: int | None = Field(default=None, ge=1, le=6)
    interests: list[str] | None = None
    goal_role: str | None = None
    hours_per_week: int | None = Field(default=None, ge=2, le=40)
    target_weeks: int | None = Field(default=None, ge=4, le=24)
    onboarding_step: int | None = Field(default=None, ge=1, le=4)


class ProfileResponse(BaseModel):
    user_id: str
    education: str | None = None
    branch: str | None = None
    year: int | None = None
    interests: list[str] = []
    goal_role: str | None = None
    hours_per_week: int = 10
    target_weeks: int = 12
    onboarding_step: int = 0


# ── Skills ───────────────────────────────────────────────────────────────


class SkillClaim(BaseModel):
    skill_id: str
    level: int = Field(ge=0, le=3)


class SkillResponse(BaseModel):
    skill_id: str
    level: int
    confidence: str
    updated_at: datetime


class SkillListResponse(BaseModel):
    skills: list[SkillResponse]


# ── Careers ──────────────────────────────────────────────────────────────


class RoleSkillInfo(BaseModel):
    skill_id: str
    name: str
    weight: int
    level_required: int
    user_level: int = 0


class RoleInfo(BaseModel):
    id: str
    name: str
    summary: str
    match_pct: float
    why_this_fits: str = ""
    first_step: str = ""
    skills: list[RoleSkillInfo] = []


class CareerListResponse(BaseModel):
    roles: list[RoleInfo]


class RoleChoiceRequest(BaseModel):
    role_id: str


class RoleChoiceResponse(BaseModel):
    role_id: str
    match_pct: float
    is_active: bool = True


# ── Assessment ───────────────────────────────────────────────────────────


class QuizQuestion(BaseModel):
    id: int
    question: str
    options: list[str]
    correct: int  # 0-based index
    explanation: str = ""


class QuizRequest(BaseModel):
    skill_ids: list[str] = Field(max_length=4)


class QuizResponse(BaseModel):
    skill_id: str
    questions: list[QuizQuestion]


class QuizSubmitRequest(BaseModel):
    skill_id: str
    answers: list[int]  # user-selected 0-based indices


class QuizResult(BaseModel):
    skill_id: str
    score_pct: float
    old_confidence: str = "none"
    new_confidence: str = "quizzed"
    new_level: int
    confidence: str
    explanations: list[dict] = []


# ── Gap ──────────────────────────────────────────────────────────────────


class GapItem(BaseModel):
    skill_id: str
    name: str
    weight: int
    level_required: int
    user_level: int
    gap: int
    est_hours: float


class GapAnalysis(BaseModel):
    gaps: list[GapItem]
    total_gap_hours: float
    budget_hours: float
    feasible: bool
    narrative: str = ""


class TrimRequest(BaseModel):
    skill_ids: list[str]


class AddHoursRequest(BaseModel):
    hours_per_week: int = Field(ge=1, le=60)


# ── Roadmap ──────────────────────────────────────────────────────────────


class TaskInfo(BaseModel):
    id: str
    title: str
    minutes: int
    acceptance: list[str] = []
    resource_id: str | None = None
    resource_title: str | None = None
    resource_url: str | None = None
    status: str = "todo"
    done_at: datetime | None = None


class WeekInfo(BaseModel):
    id: str
    week_no: int
    focus: str
    milestone: str
    hours_budget: float
    tasks: list[TaskInfo] = []


class RoadmapResponse(BaseModel):
    id: str
    role_id: str
    version: int
    status: str
    created_at: datetime
    weeks: list[WeekInfo] = []


class RoadmapGenerateRequest(BaseModel):
    exclude_skill_ids: list[str] = Field(default_factory=list)


class ReplanAcceptBody(BaseModel):
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    target_weeks: int | None = Field(default=None, ge=1, le=24)


# ── Dashboard ────────────────────────────────────────────────────────────


class TaskToggleRequest(BaseModel):
    task_id: str
    status: Literal["todo", "done"]


class DashboardResponse(BaseModel):
    readiness: float
    streak: int
    week_completion: float
    current_week: int
    milestones: list[str] = []
    trend: list[dict] = []


class ReadinessResponse(BaseModel):
    readiness: float
    taken_at: datetime


# ── Projects ─────────────────────────────────────────────────────────────


class ProjectInfo(BaseModel):
    id: str
    role_id: str
    name: str
    level: str
    description: str
    acceptance_checklist: list[str] = []
    skills_used: list[str] = []
    status: str = "not_started"
    repo_url: str | None = None


class ProjectListResponse(BaseModel):
    projects: list[ProjectInfo]


class ProjectUpdateRequest(BaseModel):
    status: Literal["not_started", "todo", "in_progress", "done"] | None = None
    repo_url: str | None = None


# ── Interview ────────────────────────────────────────────────────────────


class InterviewQuestion(BaseModel):
    skill_id: str
    question: str


class InterviewSet(BaseModel):
    questions: list[InterviewQuestion]


class AnswerSubmit(BaseModel):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    skill_id: str = Field(min_length=1)


class AnswerFeedback(BaseModel):
    score: int = Field(ge=0, le=5)
    strengths: str
    improve: str
    model_outline: str


# ── Insights ─────────────────────────────────────────────────────────────


class FunnelStep(BaseModel):
    step: str
    count: int


class InsightsResponse(BaseModel):
    d1_return_rate: float
    d7_return_rate: float
    weekly_task_completion: float
    plan_adherence: float
    replan_acceptance: float
    funnel: list[FunnelStep]


# ── Events ───────────────────────────────────────────────────────────────


class EventCreate(BaseModel):
    name: str
    props: dict = {}


# ── LLM Output Schemas ──────────────────────────────────────────────────


class CareerExplanation(BaseModel):
    why_this_fits: str
    first_step: str


class GapNarrative(BaseModel):
    narrative: str


class WeekTaskSchema(BaseModel):
    title: str
    minutes: int = Field(default=30, ge=5, le=120)
    acceptance: list[str] = Field(default_factory=list)

    @field_validator("acceptance", mode="before")
    @classmethod
    def _coerce_acceptance(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            return [stripped] if stripped else []
        return value

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


class WeekContent(BaseModel):
    focus: str
    milestone: str
    tasks: list[WeekTaskSchema]


class ReplanNote(BaseModel):
    summary: str
    changes: list[str]


class InterviewSetSchema(BaseModel):
    questions: list[dict]  # [{skill_id, question}]


AnswerFeedbackSchema = AnswerFeedback


# ── Health ───────────────────────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
