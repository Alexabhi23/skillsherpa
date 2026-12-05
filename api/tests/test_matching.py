"""Unit tests for career matching, gap computation, and feasibility checks."""

from __future__ import annotations

import json

from app.models import Profile, UserSkill
from app.services.data_loader import load_roles
from app.services.matching import check_feasibility, compute_gaps, compute_match


def test_compute_match_formula_components() -> None:
    roles = load_roles()
    role = next(r for r in roles if r["id"] == "ai-ml-engineer")
    profile = Profile(
        user_id="u1",
        interests=json.dumps(role["interests"]),
        goal_role="ai-ml-engineer",
        hours_per_week=10,
        target_weeks=12,
    )
    full_skills = [
        UserSkill(
            user_id="u1",
            skill_id=sk["skill_id"],
            level=sk["level_required"],
            confidence="proven",
        )
        for sk in role["skills"]
    ]
    assert compute_match(profile, role, full_skills) == 100.0

    empty_profile = Profile(user_id="u2", interests="[]", goal_role=None)
    assert compute_match(empty_profile, role, []) == 0.0

    goal_only = Profile(user_id="u3", interests="[]", goal_role="ai-ml-engineer")
    assert compute_match(goal_only, role, []) == 15.0


def test_compute_gaps_and_feasibility() -> None:
    role = {
        "id": "test-role",
        "name": "Test Role",
        "skills": [
            {
                "skill_id": "python",
                "name": "Python",
                "weight": 5,
                "est_hours": 18,
                "level_required": 3,
            },
            {
                "skill_id": "sql",
                "name": "SQL",
                "weight": 3,
                "est_hours": 12,
                "level_required": 2,
            },
        ],
    }
    skills = [
        UserSkill(user_id="u1", skill_id="python", level=1, confidence="claimed"),
        UserSkill(user_id="u1", skill_id="sql", level=2, confidence="quizzed"),
    ]
    gaps = compute_gaps(role, skills)
    assert len(gaps) == 1
    assert gaps[0].skill_id == "python"
    assert gaps[0].gap == 2
    assert gaps[0].est_hours == 12.0

    feasible_ok, budget_ok, total_ok = check_feasibility(
        gaps, hours_per_week=6, weeks=2
    )
    assert feasible_ok is True
    assert budget_ok == 12.0
    assert total_ok == 12.0

    feasible_no, budget_no, _ = check_feasibility(gaps, hours_per_week=5, weeks=2)
    assert feasible_no is False
    assert budget_no == 10.0
