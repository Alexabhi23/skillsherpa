"""API tests for auth, cookie sessions, profile, and skill claims."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app


def _make_client() -> TestClient:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)

    def _override_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_session
    return TestClient(app)


def test_auth_signup_login_me_logout_and_skills() -> None:
    client = _make_client()
    try:
        unauth = client.get("/api/auth/me")
        assert unauth.status_code == 401

        res = client.post(
            "/api/auth/signup",
            json={"email": "test@example.com", "password": "secret123"},
        )
        assert res.status_code == 201
        assert res.json()["user"]["email"] == "test@example.com"

        dup = client.post(
            "/api/auth/signup",
            json={"email": "test@example.com", "password": "secret123"},
        )
        assert dup.status_code == 409

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "test@example.com"

        # Profile + skills validation
        prof = client.put(
            "/api/profile/", json={"onboarding_step": 4, "hours_per_week": 12}
        )
        assert prof.status_code == 200
        assert prof.json()["hours_per_week"] == 12

        bad_skill = client.put(
            "/api/profile/skills", json=[{"skill_id": "made-up-skill", "level": 2}]
        )
        assert bad_skill.status_code == 400

        ok_skill = client.put(
            "/api/profile/skills", json=[{"skill_id": "python", "level": 2}]
        )
        assert ok_skill.status_code == 200
        assert ok_skill.json()["skills"][0]["skill_id"] == "python"

        # Logout & invalid login
        assert client.post("/api/auth/logout").status_code == 200
        assert client.get("/api/auth/me").status_code == 401

        bad_login = client.post(
            "/api/auth/login", json={"email": "test@example.com", "password": "wrong"}
        )
        assert bad_login.status_code == 401

        good_login = client.post(
            "/api/auth/login",
            json={"email": "test@example.com", "password": "secret123"},
        )
        assert good_login.status_code == 200
        assert client.get("/api/auth/me").status_code == 200
    finally:
        app.dependency_overrides.clear()
