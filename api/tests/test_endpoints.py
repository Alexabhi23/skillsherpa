"""End-to-end API tests for roadmap SSE, replanning, projects, interview, insights, events."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app


def _setup_client() -> TestClient:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)

    def _override():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override
    return TestClient(app)


def test_full_journey_roadmap_stream_replan_projects_interview_insights() -> None:
    client = _setup_client()
    try:
        assert client.get("/api/health").status_code == 200
        client.post(
            "/api/auth/signup",
            json={"email": "flow@example.com", "password": "password123"},
        )
        client.put(
            "/api/profile/",
            json={
                "interests": ["ai", "python"],
                "goal_role": "ai-ml-engineer",
                "hours_per_week": 10,
                "target_weeks": 6,
                "onboarding_step": 4,
            },
        )
        client.put("/api/profile/skills", json=[{"skill_id": "python", "level": 2}])
        assert client.get("/api/careers/").status_code == 200
        assert (
            client.post(
                "/api/careers/choose", json={"role_id": "ai-ml-engineer"}
            ).status_code
            == 200
        )
        assert client.get("/api/gap/").status_code == 200

        # SSE stream generation
        sse = client.get("/api/roadmap/stream?generate=1")
        assert sse.status_code == 200
        lines = [ln for ln in sse.text.splitlines() if ln.startswith("data: ")]
        assert lines[-1] == "data: [DONE]"
        assert len(lines) >= 2
        last_week = json.loads(lines[-2].removeprefix("data: "))
        assert "Portfolio Project" in last_week["milestone"]

        # Toggle first task done via dashboard
        rm = client.get("/api/roadmap/").json()
        first_task_id = rm["weeks"][0]["tasks"][0]["id"]
        assert (
            client.post(
                "/api/dashboard/task", json={"task_id": first_task_id, "status": "done"}
            ).status_code
            == 200
        )
        dash = client.get("/api/dashboard/").json()
        assert dash["streak"] >= 1

        # Replan preview + accept
        preview = client.post("/api/roadmap/replan")
        assert preview.status_code == 200
        assert "replan_note" in preview.json()
        accepted = client.post(
            "/api/roadmap/replan/accept", json={"hours_per_week": 12}
        )
        assert accepted.status_code == 200
        assert accepted.json()["version"] == 2

        # Projects
        projs = client.get("/api/projects/?role_id=ai-ml-engineer").json()["projects"]
        assert len(projs) == 3
        upd = client.put(
            f"/api/projects/{projs[0]['id']}",
            json={"status": "done", "repo_url": "https://github.com/demo/app"},
        )
        assert upd.status_code == 200
        assert upd.json()["status"] == "done"

        # Interview + history
        iv = client.post(
            "/api/interview/generate", json={"role_id": "ai-ml-engineer"}
        ).json()
        assert len(iv["questions"]) >= 1
        q0 = iv["questions"][0]
        fb = client.post(
            "/api/interview/answer",
            json={
                "skill_id": q0["skill_id"],
                "question": q0["question"],
                "answer": "I use pipelines and cross validation.",
            },
        )
        assert fb.status_code == 200
        assert len(client.get("/api/interview/history").json()) == 1

        # Events & Insights
        assert (
            client.post(
                "/api/events/", json={"name": "custom_ping", "props": {"ok": True}}
            ).status_code
            == 201
        )
        ins = client.get("/api/insights/").json()
        assert ins["replan_acceptance"] == 100.0
        assert len(ins["funnel"]) == 7
    finally:
        app.dependency_overrides.clear()
