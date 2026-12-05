"""Regression tests covering auth, Neon gateway/JWKS, AI grounding, profile, roadmap, dashboard, projects, and replanning."""

from __future__ import annotations

import json
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any, Self

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.ai.cache import make_cache_key
from app.ai.client import get_client
from app.ai.prompts import gap_narrative_prompt, quiz_prompt, week_content_prompt
from app.ai.providers.mock import MockLLMClient
from app.ai.providers.neon_gateway import NeonGatewayLLMClient
from app.config import get_settings
from app.db import get_session
from app.main import app
from app.models import (
    Profile,
    ReadinessSnapshot,
    Roadmap,
    Task,
    User,
    UserSkill,
    WeekPlan,
)
from app.schemas import GapItem, GapNarrative, QuizResponse, WeekContent
from app.services.replan import replan


@pytest.fixture()
def api_ctx() -> Iterator[tuple[TestClient, Any]]:
    """Provide an isolated FastAPI TestClient backed by an in-memory SQLite StaticPool engine."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)

    def _override_session() -> Iterator[Session]:
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_session
    client = TestClient(app)
    try:
        yield client, test_engine
    finally:
        app.dependency_overrides.clear()


# ── 1. Auth login: Neon-managed user & case-insensitive email ────────────


def test_login_neon_user_returns_401_and_email_is_case_insensitive(
    api_ctx: tuple[TestClient, Any],
) -> None:
    client, test_engine = api_ctx

    # Signup normalizes mixed-case email; login should be case-insensitive
    signup = client.post(
        "/api/auth/signup",
        json={"email": "CaseUser@Example.COM", "password": "password123"},
    )
    assert signup.status_code == 201
    assert signup.json()["user"]["email"] == "caseuser@example.com"
    client.post("/api/auth/logout")

    ok_login = client.post(
        "/api/auth/login",
        json={"email": "CASEUSER@example.com", "password": "password123"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["user"]["email"] == "caseuser@example.com"

    # Neon-provisioned user has password_hash="neon-managed-auth" -> must return 401, never 500
    with Session(test_engine) as session:
        neon_user = User(
            email="neononly@example.com", password_hash="neon-managed-auth"
        )
        session.add(neon_user)
        session.flush()
        session.add(Profile(user_id=neon_user.id))
        session.commit()

    neon_login = client.post(
        "/api/auth/login",
        json={"email": "NeonOnly@Example.COM", "password": "any-password"},
    )
    assert neon_login.status_code == 401


# ── 2. Neon Auth bearer verification & /api/auth/neon-exchange ───────────


def test_neon_exchange_valid_connection_error_and_invalid_jwt(
    api_ctx: tuple[TestClient, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import deps

    client, test_engine = api_ctx
    monkeypatch.setenv(
        "NEON_AUTH_JWKS_URL", "https://auth.example.com/.well-known/jwks.json"
    )
    get_settings.cache_clear()
    deps._jwks_client.cache_clear()

    try:
        # Valid mocked JWKS token -> provisions user & sets session_token cookie
        class _ValidJWKS:
            def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
                assert token == "valid-neon-jwt"
                return SimpleNamespace(key="mock-public-key")

        real_jwt_decode = deps.jwt.decode

        def _mock_decode(
            token: str,
            key: Any,
            algorithms: list[str] | None = None,
            **kwargs: Any,
        ) -> dict[str, Any]:
            if token == "valid-neon-jwt":
                return {"sub": "neon-user-123", "email": "  Neon.Dev@Example.COM "}
            return real_jwt_decode(token, key, algorithms=algorithms, **kwargs)

        monkeypatch.setattr(deps, "_jwks_client", lambda url: _ValidJWKS())
        monkeypatch.setattr(deps.jwt, "decode", _mock_decode)

        res = client.post(
            "/api/auth/neon-exchange",
            headers={"Authorization": "Bearer valid-neon-jwt"},
        )
        assert res.status_code == 200
        assert res.json()["user"]["email"] == "neon.dev@example.com"
        assert "session_token" in res.cookies

        with Session(test_engine) as session:
            provisioned = session.exec(
                select(User).where(User.email == "neon.dev@example.com")
            ).first()
            assert provisioned is not None
            assert provisioned.password_hash == "neon-managed-auth"

        # Cookie works on /api/auth/me without Bearer header
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "neon.dev@example.com"

        # JWKS connection error -> 503
        class _DownJWKS:
            def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
                raise jwt.PyJWKClientConnectionError("JWKS unreachable")

        monkeypatch.setattr(deps, "_jwks_client", lambda url: _DownJWKS())
        err_503 = client.post(
            "/api/auth/neon-exchange",
            headers={"Authorization": "Bearer any-token"},
        )
        assert err_503.status_code == 503

        # Invalid JWT -> 401
        class _BadTokenJWKS:
            def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
                raise jwt.InvalidTokenError("Malformed JWT")

        monkeypatch.setattr(deps, "_jwks_client", lambda url: _BadTokenJWKS())
        err_401 = client.post(
            "/api/auth/neon-exchange",
            headers={"Authorization": "Bearer bad-token"},
        )
        assert err_401.status_code == 401
    finally:
        get_settings.cache_clear()


# ── 3. NeonGatewayLLMClient selection, httpx call, and model cache key ───


def test_neon_gateway_client_selection_generate_json_and_cache_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "neon-gateway")
    monkeypatch.setenv("NEON_AI_GATEWAY_BASE_URL", "https://ai.neon.example.com/")
    monkeypatch.setenv("NEON_AI_GATEWAY_TOKEN", "gw-secret-token")
    monkeypatch.setenv("NEON_AI_GATEWAY_MODEL", "gemini-2.5-pro")
    get_settings.cache_clear()

    try:
        client = get_client()
        assert isinstance(client, NeonGatewayLLMClient)
        assert client.name == "neon-gateway"
        assert client.model_name == "gemini-2.5-pro"

        captured: dict[str, Any] = {}

        class _FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, Any]:
                return {
                    "choices": [
                        {"message": {"content": '{"narrative": "Solid progress."}'}}
                    ]
                }

        class _FakeHttpxClient:
            def __init__(self, timeout: float) -> None:
                captured["timeout"] = timeout

            def __enter__(self) -> Self:
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def post(
                self, url: str, headers: dict[str, str], json: dict[str, Any]
            ) -> _FakeResponse:
                captured["url"] = url
                captured["headers"] = headers
                captured["payload"] = json
                return _FakeResponse()

        monkeypatch.setattr(httpx, "Client", _FakeHttpxClient)
        raw = client.generate_json("sys prompt", "usr prompt", GapNarrative)
        parsed = GapNarrative.model_validate_json(raw)
        assert parsed.narrative == "Solid progress."
        assert captured["url"] == "https://ai.neon.example.com/v1/chat/completions"
        assert captured["headers"]["Authorization"] == "Bearer gw-secret-token"
        assert captured["payload"]["model"] == "gemini-2.5-pro"

        key_a = make_cache_key(
            "neon-gateway", "gemini-2.5-flash", "GapNarrative", "sys", "usr"
        )
        key_b = make_cache_key(
            "neon-gateway", "gemini-2.5-pro", "GapNarrative", "sys", "usr"
        )
        assert key_a != key_b
    finally:
        get_settings.cache_clear()


# ── 4. MockLLMClient decimal hours and dotted skill names ────────────────


def test_mock_llm_client_parses_decimal_hours_and_dotted_skill_names() -> None:
    mock = MockLLMClient()

    gaps = [
        GapItem(
            skill_id="nodejs",
            name="Node.js & Express",
            weight=3,
            level_required=2,
            user_level=0,
            gap=2,
            est_hours=18.0,
        ),
        GapItem(
            skill_id="python",
            name="Python Programming",
            weight=5,
            level_required=3,
            user_level=1,
            gap=2,
            est_hours=12.5,
        ),
    ]
    sys_g, usr_g = gap_narrative_prompt(gaps, ["Git & Version Control"])
    assert "(18.0h)" in usr_g
    assert "(12.5h)" in usr_g
    gap_out = GapNarrative.model_validate_json(
        mock.generate_json(sys_g, usr_g, GapNarrative)
    )
    assert "Node.js & Express" in gap_out.narrative
    assert "Python Programming" in gap_out.narrative

    sys_q, usr_q = quiz_prompt("Node.js & Express", 1, "nodejs")
    quiz_out = QuizResponse.model_validate_json(
        mock.generate_json(sys_q, usr_q, QuizResponse)
    )
    assert quiz_out.skill_id == "nodejs"
    assert len(quiz_out.questions) == 5
    assert "Node.js & Express" in quiz_out.questions[0].question

    sys_w, usr_w = week_content_prompt(1, ["Node.js & Express", "REST APIs"], 10.0)
    week_out = WeekContent.model_validate_json(
        mock.generate_json(sys_w, usr_w, WeekContent)
    )
    assert "Node.js & Express" in week_out.focus
    assert any("Node.js & Express" in t.title for t in week_out.tasks)


# ── 5. Profile validation, skill deduplication, confidence & level=0 ─────


def test_profile_goal_role_validation_and_skill_dedup_confidence_rules(
    api_ctx: tuple[TestClient, Any],
) -> None:
    client, test_engine = api_ctx
    signup = client.post(
        "/api/auth/signup",
        json={"email": "prof@example.com", "password": "password123"},
    )
    user_id = signup.json()["user"]["id"]

    bad_role = client.put("/api/profile", json={"goal_role": "does-not-exist"})
    assert bad_role.status_code == 400

    # Deduplicate repeated skill_ids (last claim wins), and seed quizzed/proven skills
    dedup = client.put(
        "/api/profile/skills",
        json=[
            {"skill_id": "git", "level": 1},
            {"skill_id": "git", "level": 2},
            {"skill_id": "python", "level": 2},
            {"skill_id": "sql", "level": 2},
        ],
    )
    assert dedup.status_code == 200
    skills_by_id = {s["skill_id"]: s for s in dedup.json()["skills"]}
    assert len(skills_by_id) == 3
    assert skills_by_id["git"]["level"] == 2
    assert skills_by_id["git"]["confidence"] == "claimed"

    with Session(test_engine) as session:
        py_skill = session.exec(
            select(UserSkill).where(
                UserSkill.user_id == user_id, UserSkill.skill_id == "python"
            )
        ).first()
        sql_skill = session.exec(
            select(UserSkill).where(
                UserSkill.user_id == user_id, UserSkill.skill_id == "sql"
            )
        ).first()
        assert py_skill is not None and sql_skill is not None
        py_skill.confidence = "quizzed"
        sql_skill.confidence = "proven"
        session.add(py_skill)
        session.add(sql_skill)
        session.commit()

    # level=0 deletes "claimed" (git), preserves "proven" (sql), and lower/higher claims preserve "quizzed" (python)
    upd = client.put(
        "/api/profile/skills",
        json=[
            {"skill_id": "git", "level": 0},
            {"skill_id": "sql", "level": 0},
            {"skill_id": "python", "level": 1},
            {"skill_id": "python", "level": 3},
        ],
    )
    assert upd.status_code == 200
    after = {s["skill_id"]: s for s in upd.json()["skills"]}
    assert "git" not in after
    assert after["sql"]["confidence"] == "proven"
    assert after["sql"]["level"] == 2
    assert after["python"]["confidence"] == "quizzed"
    assert after["python"]["level"] == 3


# ── 6. Assessment single-skill grounding & submit proven preservation ────


def test_assessment_single_skill_grounding_and_submit_preserves_proven(
    api_ctx: tuple[TestClient, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ai import client as ai_client_mod

    client, test_engine = api_ctx
    signup = client.post(
        "/api/auth/signup",
        json={"email": "assess@example.com", "password": "password123"},
    )
    user_id = signup.json()["user"]["id"]
    client.post("/api/careers/choose", json={"role_id": "ai-ml-engineer"})

    # Provider returns a valid catalog skill ("sql") that is NOT the requested skill ("python")
    class _CrossSkillClient:
        name = "cross-skill-mock"
        model_name = "test"

        def generate_json(
            self, system_prompt: str, user_prompt: str, schema: type
        ) -> str:
            return json.dumps(
                {
                    "skill_id": "sql",
                    "questions": [
                        {
                            "id": 1,
                            "question": "Wrong skill question?",
                            "options": ["a", "b", "c", "d"],
                            "correct": 0,
                            "explanation": "x",
                        }
                    ],
                }
            )

    monkeypatch.setattr(ai_client_mod, "get_client", lambda: _CrossSkillClient())

    quiz_resp = client.post("/api/assessment/quiz", json={"skill_ids": ["python"]})
    assert quiz_resp.status_code == 200
    payload = quiz_resp.json()[0]
    assert payload["skill_id"] == "python"
    assert len(payload["questions"]) == 5
    assert "Python" in payload["questions"][0]["question"]

    # Mark python as proven at level=2 before submitting wrong answers
    with Session(test_engine) as session:
        session.add(
            UserSkill(user_id=user_id, skill_id="python", level=2, confidence="proven")
        )
        session.commit()

    wrong_answers = [(q["correct"] + 1) % 4 for q in payload["questions"]]
    submit = client.post(
        "/api/assessment/submit",
        json={"skill_id": "python", "answers": wrong_answers},
    )
    assert submit.status_code == 200
    res_data = submit.json()
    assert res_data["old_confidence"] == "proven"
    assert res_data["new_confidence"] == "proven"
    assert res_data["confidence"] == "proven"
    assert res_data["new_level"] == 2

    with Session(test_engine) as session:
        snaps = list(
            session.exec(
                select(ReadinessSnapshot).where(ReadinessSnapshot.user_id == user_id)
            ).all()
        )
        assert len(snaps) >= 1
        assert snaps[-1].role_id == "ai-ml-engineer"


# ── 7. Roadmap generate exclude & 0-gap 1-week capstone fallback ─────────


def test_roadmap_generate_excludes_trimmed_skills_and_zero_gap_capstone(
    api_ctx: tuple[TestClient, Any],
) -> None:
    client, _ = api_ctx
    client.post(
        "/api/auth/signup",
        json={"email": "roadmap@example.com", "password": "password123"},
    )
    client.put("/api/profile/", json={"hours_per_week": 10, "target_weeks": 6})
    client.post("/api/careers/choose", json={"role_id": "ai-ml-engineer"})

    # Exclude mlops & nlp-llm via query param
    gen = client.post("/api/roadmap/generate?exclude=mlops,nlp-llm")
    assert gen.status_code == 200
    rm = gen.json()
    assert len(rm["weeks"]) >= 1
    combined_text = " ".join(
        f"{w['focus']} " + " ".join(t["title"] for t in w["tasks"]) for w in rm["weeks"]
    ).lower()
    assert "mlops" not in combined_text
    assert "nlp & llm" not in combined_text

    # Meet all ai-ml-engineer skills -> 0 gaps -> 1-week capstone fallback
    all_target_claims = [
        {"skill_id": sid, "level": 3}
        for sid in (
            "python",
            "pandas-numpy",
            "stats",
            "ml-fundamentals",
            "deep-learning",
            "nlp-llm",
            "mlops",
        )
    ]
    assert client.put("/api/profile/skills", json=all_target_claims).status_code == 200
    capstone = client.post("/api/roadmap/generate")
    assert capstone.status_code == 200
    cap_rm = capstone.json()
    assert len(cap_rm["weeks"]) == 1
    assert cap_rm["weeks"][0]["week_no"] == 1
    assert "Portfolio Project" in cap_rm["weeks"][0]["milestone"]


# ── 8. Dashboard task toggle idempotency & 100.0% week completion ────────


def test_dashboard_task_toggle_no_repeat_increment_and_full_completion(
    api_ctx: tuple[TestClient, Any],
) -> None:
    client, test_engine = api_ctx
    signup = client.post(
        "/api/auth/signup",
        json={"email": "dash@example.com", "password": "password123"},
    )
    user_id = signup.json()["user"]["id"]
    client.put("/api/profile/", json={"hours_per_week": 10, "target_weeks": 4})
    client.put("/api/profile/skills", json=[{"skill_id": "python", "level": 1}])
    client.post("/api/careers/choose", json={"role_id": "ai-ml-engineer"})

    rm = client.post("/api/roadmap/generate").json()
    all_tasks = [t for w in rm["weeks"] for t in w["tasks"]]
    assert len(all_tasks) >= 2

    first_task = all_tasks[0]
    assert (
        client.post(
            "/api/dashboard/task", json={"task_id": first_task["id"], "status": "done"}
        ).status_code
        == 200
    )

    with Session(test_engine) as session:
        skills_after_first = {
            us.skill_id: us.level
            for us in session.exec(
                select(UserSkill).where(UserSkill.user_id == user_id)
            ).all()
        }

    # Toggling done -> todo -> done must NOT re-increment any UserSkill.level
    assert (
        client.post(
            "/api/dashboard/task", json={"task_id": first_task["id"], "status": "todo"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/dashboard/task", json={"task_id": first_task["id"], "status": "done"}
        ).status_code
        == 200
    )

    with Session(test_engine) as session:
        skills_after_repeat = {
            us.skill_id: us.level
            for us in session.exec(
                select(UserSkill).where(UserSkill.user_id == user_id)
            ).all()
        }
    assert skills_after_repeat == skills_after_first

    # Complete all remaining tasks -> GET /api/dashboard returns week_completion == 100.0
    for task in all_tasks[1:]:
        resp = client.post(
            "/api/dashboard/task", json={"task_id": task["id"], "status": "done"}
        )
        assert resp.status_code == 200

    dash = client.get("/api/dashboard").json()
    assert dash["week_completion"] == 100.0
    assert dash["current_week"] == rm["weeks"][-1]["week_no"]


# ── 9. PATCH /api/projects/{id} creates proven UserSkill & snapshot ──────


def test_patch_project_done_creates_proven_skills_and_snapshot(
    api_ctx: tuple[TestClient, Any],
) -> None:
    client, test_engine = api_ctx
    signup = client.post(
        "/api/auth/signup",
        json={"email": "proj@example.com", "password": "password123"},
    )
    user_id = signup.json()["user"]["id"]
    client.post("/api/careers/choose", json={"role_id": "ai-ml-engineer"})

    # Ensure none of proj-aiml-1 skills exist yet
    with Session(test_engine) as session:
        assert (
            session.exec(select(UserSkill).where(UserSkill.user_id == user_id)).all()
            == []
        )
        assert (
            session.exec(
                select(ReadinessSnapshot).where(ReadinessSnapshot.user_id == user_id)
            ).all()
            == []
        )

    patch_resp = client.patch(
        "/api/projects/proj-aiml-1",
        json={"status": "done", "repo_url": "https://github.com/demo/churn-classifier"},
    )
    assert patch_resp.status_code == 200
    body = patch_resp.json()
    assert body["status"] == "done"
    assert body["repo_url"] == "https://github.com/demo/churn-classifier"

    with Session(test_engine) as session:
        user_skills = {
            us.skill_id: us
            for us in session.exec(
                select(UserSkill).where(UserSkill.user_id == user_id)
            ).all()
        }
        for expected_sid in ("python", "pandas-numpy", "ml-fundamentals"):
            assert expected_sid in user_skills
            assert user_skills[expected_sid].confidence == "proven"
            assert user_skills[expected_sid].level >= 2

        snaps = list(
            session.exec(
                select(ReadinessSnapshot).where(ReadinessSnapshot.user_id == user_id)
            ).all()
        )
        assert len(snaps) == 1
        assert snaps[0].role_id == "ai-ml-engineer"


# ── 10. replan() does not double-book carried_tasks + new tasks ──────────


def test_replan_does_not_double_book_carried_and_new_tasks_over_budget() -> None:
    roadmap = Roadmap(user_id="u-replan", role_id="ai-ml-engineer", version=1)
    wp1 = WeekPlan(roadmap_id=roadmap.id, week_no=1, hours_budget=6.0)
    wp2 = WeekPlan(roadmap_id=roadmap.id, week_no=2, hours_budget=6.0)

    # 8 unfinished tasks of 45m = 6.0h total carried load across 2 remaining weeks @ 6h/wk (12h total budget)
    unfinished = [
        Task(week_plan_id=wp1.id, title=f"Carry {i}", minutes=45, status="todo")
        for i in range(8)
    ]
    profile = Profile(user_id="u-replan", hours_per_week=6, target_weeks=2)
    role = {
        "id": "ai-ml-engineer",
        "skills": [
            {
                "skill_id": "python",
                "name": "Python",
                "weight": 5,
                "est_hours": 10,
                "prereqs": [],
                "level_required": 3,
            },
            {
                "skill_id": "stats",
                "name": "Statistics",
                "weight": 4,
                "est_hours": 8,
                "prereqs": [],
                "level_required": 2,
            },
        ],
    }

    res = replan(
        roadmap=roadmap,
        user_skills=[],
        completed_tasks=[],
        profile=profile,
        role=role,
        unfinished_tasks=unfinished,
        week_plans=[wp1, wp2],
    )

    assert res["carried_over_count"] == 8
    for week in res["weeks"]:
        carried_hours = sum(t["minutes"] for t in week["carried_tasks"]) / 60.0
        new_skill_hours = sum(s.est_hours for s in week["skills"])
        assert week["hours_allocated"] <= week["hours_budget"] + 1e-6
        assert round(carried_hours + new_skill_hours, 1) <= week["hours_budget"] + 1e-6
