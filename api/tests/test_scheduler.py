"""Unit tests for topological scheduler and zero-guilt replanning."""

from __future__ import annotations

from app.models import Profile, Roadmap, Task, UserSkill, WeekPlan
from app.schemas import GapItem
from app.services.replan import replan
from app.services.scheduler import schedule


def test_scheduler_respects_prereqs_and_budget() -> None:
    role_skills = [
        {"skill_id": "python", "prereqs": []},
        {"skill_id": "pandas-numpy", "prereqs": ["python"]},
        {"skill_id": "ml-fundamentals", "prereqs": ["pandas-numpy"]},
        {"skill_id": "mlops", "prereqs": ["ml-fundamentals"]},
    ]
    gaps = [
        GapItem(
            skill_id="mlops",
            name="MLOps",
            weight=1,
            level_required=2,
            user_level=0,
            gap=2,
            est_hours=12.0,
        ),
        GapItem(
            skill_id="ml-fundamentals",
            name="ML",
            weight=5,
            level_required=3,
            user_level=0,
            gap=3,
            est_hours=10.0,
        ),
        GapItem(
            skill_id="pandas-numpy",
            name="Pandas",
            weight=4,
            level_required=2,
            user_level=0,
            gap=2,
            est_hours=8.0,
        ),
        GapItem(
            skill_id="python",
            name="Python",
            weight=5,
            level_required=3,
            user_level=0,
            gap=3,
            est_hours=8.0,
        ),
    ]
    # Total hours = 38, budget = 10 * 3 = 30 -> lowest-weight `mlops` (weight 1) trimmed!
    weeks = schedule(gaps, hours_per_week=10, weeks=3, role_skills=role_skills)
    assert len(weeks) <= 3
    scheduled_ids = [sk.skill_id for w in weeks for sk in w["skills"]]
    assert "mlops" not in scheduled_ids
    assert scheduled_ids.index("python") < scheduled_ids.index("pandas-numpy")
    assert scheduled_ids.index("pandas-numpy") < scheduled_ids.index("ml-fundamentals")
    for w in weeks:
        assert w["hours_allocated"] <= 10.0


def test_replan_carries_unfinished_without_guilt() -> None:
    roadmap = Roadmap(user_id="u1", role_id="ai-ml-engineer", version=1)
    wp1 = WeekPlan(roadmap_id=roadmap.id, week_no=1, hours_budget=8.0)
    wp2 = WeekPlan(roadmap_id=roadmap.id, week_no=2, hours_budget=8.0)
    done = Task(week_plan_id=wp1.id, title="Completed Task", minutes=30, status="done")
    todo = Task(week_plan_id=wp2.id, title="Carryover Task", minutes=40, status="todo")
    profile = Profile(user_id="u1", hours_per_week=8, target_weeks=4)
    role = {
        "id": "ai-ml-engineer",
        "skills": [
            {
                "skill_id": "python",
                "name": "Python",
                "weight": 5,
                "est_hours": 12,
                "prereqs": [],
                "level_required": 3,
            },
        ],
    }
    res = replan(
        roadmap=roadmap,
        user_skills=[UserSkill(user_id="u1", skill_id="python", level=1)],
        completed_tasks=[done],
        profile=profile,
        role=role,
        unfinished_tasks=[todo],
        week_plans=[wp1, wp2],
    )
    assert res["carried_over_count"] == 1
    assert res["remaining_weeks"] == 3
    carried = [t["title"] for w in res["weeks"] for t in w["carried_tasks"]]
    assert "Carryover Task" in carried
