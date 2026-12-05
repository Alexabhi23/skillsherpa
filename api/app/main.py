"""FastAPI application entry-point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import init_db
from app.routers import (
    assessment,
    auth,
    careers,
    dashboard,
    events,
    gap,
    insights,
    interview,
    profile,
    projects,
    roadmap,
)
from app.schemas import HealthResponse
from app.seed import seed_demo


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and optionally seed demo user on startup."""
    settings = get_settings()
    if settings.AUTO_SEED_DEMO:
        seed_demo()
    else:
        init_db()
    yield


app = FastAPI(
    title="SkillSherpa API",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redirect_slashes=False,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(profile.router, prefix="/api/profile", tags=["profile"])
app.include_router(careers.router, prefix="/api/careers", tags=["careers"])
app.include_router(assessment.router, prefix="/api/assessment", tags=["assessment"])
app.include_router(gap.router, prefix="/api/gap", tags=["gap"])
app.include_router(roadmap.router, prefix="/api/roadmap", tags=["roadmap"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["dashboard"])
app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
app.include_router(interview.router, prefix="/api/interview", tags=["interview"])
app.include_router(insights.router, prefix="/api/insights", tags=["insights"])
app.include_router(events.router, prefix="/api/events", tags=["events"])


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version="1.0.0")
