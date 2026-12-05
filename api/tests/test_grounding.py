"""Tests for AI grounding, prompt sanitization, fallback resilience, and quiz grading."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.ai.client import safe_generate, validate_skill_ids
from app.ai.fallback import interview_questions_fallback
from app.ai.prompts import sanitize_user_text
from app.db import get_session
from app.main import app
from app.schemas import InterviewSetSchema


class _HallucinatingClient:
    name = "hallucinator"

    def generate_json(self, system_prompt: str, user_prompt: str, schema: type) -> str:
        return '{"questions": [{"skill_id": "fake-hallucinated-skill", "question": "Explain?"}]}'


def test_validate_skill_ids_and_fallback() -> None:
    assert (
        validate_skill_ids({"questions": [{"skill_id": "python", "question": "Hi"}]})
        is True
    )
    assert (
        validate_skill_ids(
            {"questions": [{"skill_id": "not-a-skill", "question": "Hi"}]}
        )
        is False
    )

    result = safe_generate(
        "sys",
        "usr",
        InterviewSetSchema,
        lambda: interview_questions_fallback(["python"]),
        client=_HallucinatingClient(),
        check_grounding=True,
    )
    assert result.questions[0]["skill_id"] == "python"


def test_sanitize_user_text_strips_controls_emails_and_caps_length() -> None:
    dirty = "Hello\x00\x07 user@secret.com " + ("x" * 600)
    cleaned = sanitize_user_text(dirty)
    assert "\x00" not in cleaned
    assert "user@secret.com" not in cleaned
    assert len(cleaned) == 500


def test_quiz_saves_questions_and_grades_against_correct_index() -> None:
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
    client = TestClient(app)
    try:
        client.post(
            "/api/auth/signup",
            json={"email": "quiz@example.com", "password": "password123"},
        )
        quiz_resp = client.post("/api/assessment/quiz", json={"skill_ids": ["python"]})
        assert quiz_resp.status_code == 200
        questions = quiz_resp.json()[0]["questions"]
        assert len(questions) == 5
        assert "explanation" in questions[0]

        correct_answers = [q["correct"] for q in questions]
        submit_ok = client.post(
            "/api/assessment/submit",
            json={"skill_id": "python", "answers": correct_answers},
        )
        assert submit_ok.status_code == 200
        data = submit_ok.json()
        assert data["score_pct"] == 100.0
        assert data["new_level"] == 3
        assert data["old_confidence"] == "none"
        assert data["new_confidence"] == "quizzed"

        # Submitting wrong answers grades 0% instead of returning hardcoded fallback score
        wrong_answers = [(q["correct"] + 1) % 4 for q in questions]
        submit_wrong = client.post(
            "/api/assessment/submit",
            json={"skill_id": "python", "answers": wrong_answers},
        )
        assert submit_wrong.status_code == 200
        wrong_data = submit_wrong.json()
        assert wrong_data["score_pct"] == 0.0
        assert wrong_data["new_level"] == 1
        assert wrong_data["old_confidence"] == "quizzed"
    finally:
        app.dependency_overrides.clear()
