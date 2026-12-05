"""Seed script creating realistic demo data: `python -m app.seed`."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from sqlmodel import Session, select

from app.ai.fallback import quiz_fallback, week_content_fallback
from app.db import engine, init_db
from app.models import (
    Assessment,
    Event,
    InterviewAttempt,
    Profile,
    ProjectProgress,
    ReadinessSnapshot,
    Roadmap,
    RoleChoice,
    Task,
    User,
    UserSkill,
    WeekPlan,
)
from app.services.data_loader import load_projects, load_roles, resources_for_skill
from app.services.matching import compute_match
from app.services.scoring import readiness_score

_ph = PasswordHasher()


def seed_demo() -> None:
    """Populate database with demo user Aarav and realistic multi-day history."""
    init_db()
    now = datetime.now(UTC)
    signup_ts = now - timedelta(days=10)

    with Session(engine) as session:
        existing = session.exec(
            select(User).where(User.email == "aarav@demo.com")
        ).first()
        if existing:
            print("Demo user aarav@demo.com already seeded.")
            return

        user = User(
            email="aarav@demo.com",
            password_hash=_ph.hash("demodemo123"),
            created_at=signup_ts,
        )
        session.add(user)
        session.flush()

        profile = Profile(
            user_id=user.id,
            education="B.Tech",
            branch="Computer Science",
            year=3,
            interests=json.dumps(["ai", "ml", "python", "data", "llm"]),
            goal_role="ai-ml-engineer",
            hours_per_week=10,
            target_weeks=12,
            onboarding_step=4,
        )
        session.add(profile)

        skills = [
            UserSkill(
                user_id=user.id,
                skill_id="python",
                level=3,
                confidence="proven",
                updated_at=now - timedelta(days=8),
            ),
            UserSkill(
                user_id=user.id,
                skill_id="pandas-numpy",
                level=2,
                confidence="quizzed",
                updated_at=now - timedelta(days=7),
            ),
            UserSkill(
                user_id=user.id,
                skill_id="stats",
                level=2,
                confidence="quizzed",
                updated_at=now - timedelta(days=6),
            ),
            UserSkill(
                user_id=user.id,
                skill_id="ml-fundamentals",
                level=1,
                confidence="claimed",
                updated_at=now - timedelta(days=5),
            ),
            UserSkill(
                user_id=user.id,
                skill_id="deep-learning",
                level=1,
                confidence="claimed",
                updated_at=now - timedelta(days=5),
            ),
            UserSkill(
                user_id=user.id,
                skill_id="sql",
                level=2,
                confidence="claimed",
                updated_at=now - timedelta(days=9),
            ),
        ]
        for sk in skills:
            session.add(sk)

        role = next(r for r in load_roles() if r["id"] == "ai-ml-engineer")
        match_pct = compute_match(profile, role, skills)
        session.add(
            RoleChoice(
                user_id=user.id,
                role_id="ai-ml-engineer",
                match_pct=match_pct,
                is_active=True,
            )
        )

        # 12-week roadmap with tasks in weeks 1-3 partially/fully done.
        roadmap = Roadmap(
            user_id=user.id,
            role_id="ai-ml-engineer",
            version=1,
            status="active",
            created_at=now - timedelta(days=9),
        )
        session.add(roadmap)
        session.flush()

        role_skills = role["skills"]
        projects = [p for p in load_projects() if p["role_id"] == "ai-ml-engineer"]
        capstone = projects[-1] if projects else None

        for w_no in range(1, 13):
            sk = role_skills[(w_no - 1) % len(role_skills)]
            content = week_content_fallback(w_no, [sk["name"]], 10.0)
            milestone = content.milestone
            if w_no == 12 and capstone:
                milestone = f"{milestone} | Portfolio Project: {capstone['name']}"

            wp = WeekPlan(
                roadmap_id=roadmap.id,
                week_no=w_no,
                focus=content.focus,
                milestone=milestone,
                hours_budget=10.0,
            )
            session.add(wp)
            session.flush()

            res_list = resources_for_skill(sk["skill_id"])
            res_id = res_list[0]["id"] if res_list else None

            for t_idx, td in enumerate(content.tasks[:4]):
                is_done = w_no in (1, 2) or (w_no == 3 and t_idx < 2)
                done_at = now - timedelta(days=max(0, 3 - w_no)) if is_done else None
                session.add(
                    Task(
                        week_plan_id=wp.id,
                        title=td["title"],
                        minutes=td["minutes"],
                        acceptance=json.dumps(td["acceptance"]),
                        resource_id=res_id,
                        status="done" if is_done else "todo",
                        done_at=done_at,
                    )
                )

        # Readiness snapshots showing progression
        base_score = readiness_score(skills, role)
        for idx, offset in enumerate([9, 7, 5, 3, 1, 0]):
            delta = (5 - idx) * 3.5
            session.add(
                ReadinessSnapshot(
                    user_id=user.id,
                    role_id="ai-ml-engineer",
                    score=round(max(10.0, base_score - delta), 1),
                    taken_at=now - timedelta(days=offset),
                )
            )

        # Assessments
        for sid, sname, pct in [
            ("python", "Python Programming", 100.0),
            ("stats", "Probability & Statistics", 80.0),
        ]:
            q = quiz_fallback(sid, sname)
            session.add(
                Assessment(
                    user_id=user.id,
                    skill_id=sid,
                    questions=json.dumps([item.model_dump() for item in q.questions]),
                    score_pct=pct,
                    taken_at=now - timedelta(days=7),
                )
            )

        # Project progress & interview attempt
        session.add(
            ProjectProgress(
                user_id=user.id,
                project_id="proj-aiml-1",
                status="done",
                repo_url="https://github.com/demo/churn-classifier",
            )
        )
        session.add(
            InterviewAttempt(
                user_id=user.id,
                skill_id="ml-fundamentals",
                question="How do you prevent data leakage during feature scaling and cross-validation?",
                answer="Fit scalers and encoders only on the training fold inside a scikit-learn Pipeline, then transform validation folds.",
                feedback=json.dumps(
                    {
                        "score": 5,
                        "strengths": "Clear explanation of fitting transformers inside CV folds using Pipeline.",
                        "improve": "Mention time-based splits for temporal datasets.",
                        "model_outline": "1) Define leakage, 2) Use Pipeline per fold, 3) Handle temporal ordering.",
                    }
                ),
                created_at=now - timedelta(days=2),
            )
        )

        # Events across D0..D10 for streak & insights funnel
        events = [
            ("signup", signup_ts, {}),
            ("onboarded", signup_ts + timedelta(minutes=10), {"step": 4}),
            (
                "role_selected",
                signup_ts + timedelta(minutes=15),
                {"role_id": "ai-ml-engineer"},
            ),
            (
                "quiz_completed",
                now - timedelta(days=9),
                {"skill_id": "python", "score": 100.0},
            ),
            (
                "roadmap_generated",
                now - timedelta(days=9),
                {"role_id": "ai-ml-engineer"},
            ),
            ("task_done", now - timedelta(days=9), {"week": 1}),
            ("task_done", now - timedelta(days=7), {"week": 1}),
            ("replan_triggered", now - timedelta(days=4), {}),
            ("replan_accepted", now - timedelta(days=4), {"version": 1}),
            ("task_done", now - timedelta(days=2), {"week": 2}),
            ("task_done", now - timedelta(days=1), {"week": 3}),
            ("task_done", now, {"week": 3}),
            (
                "project_completed",
                now - timedelta(days=1),
                {"project_id": "proj-aiml-1"},
            ),
        ]
        for name, ts, props in events:
            session.add(
                Event(user_id=user.id, name=name, props=json.dumps(props), ts=ts)
            )

        session.commit()
        print("Seeded demo user aarav@demo.com successfully.")


if __name__ == "__main__":
    seed_demo()
