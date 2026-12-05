"""Deterministic fallbacks for every AI output schema."""

from __future__ import annotations

from app.schemas import (
    AnswerFeedbackSchema,
    CareerExplanation,
    GapItem,
    GapNarrative,
    InterviewSetSchema,
    QuizQuestion,
    QuizResponse,
    ReplanNote,
    WeekContent,
)


def career_explanation_fallback(
    role_name: str, overlaps: list[str]
) -> CareerExplanation:
    """Deterministic career fit explanation."""
    if overlaps:
        joined = ", ".join(overlaps[:3])
        why = f"{role_name} aligns strongly with your existing foundation in {joined}."
    else:
        why = f"{role_name} offers a clear structured path starting from core fundamentals."
    first = f"Start with a 30-minute diagnostic check and build your first mini-exercise for {role_name}."
    return CareerExplanation(why_this_fits=why, first_step=first)


def gap_narrative_fallback(gaps: list[GapItem]) -> GapNarrative:
    """Deterministic skill gap summary."""
    if not gaps:
        return GapNarrative(
            narrative="You already meet the target skill levels for this role—focus on portfolio projects and interview prep."
        )
    top = ", ".join(g.name for g in gaps[:3])
    total_h = round(sum(g.est_hours for g in gaps), 1)
    return GapNarrative(
        narrative=f"Your highest-impact focus areas are {top} (~{total_h}h total). Tackling them in prerequisite order will build momentum steadily."
    )


def quiz_fallback(skill_id: str, skill_name: str) -> QuizResponse:
    """Deterministic 5-question diagnostic quiz for any skill."""
    questions = [
        QuizQuestion(
            id=1,
            question=f"When starting a new project using {skill_name}, what is the best first step?",
            options=[
                "Define clear inputs, outputs, and small testable increments",
                "Skip documentation and optimize prematurely",
                "Ignore error handling until production",
                "Duplicate existing code without reviewing requirements",
            ],
            correct=0,
            explanation="Clear requirements and small testable increments reduce rework and bugs.",
        ),
        QuizQuestion(
            id=2,
            question=f"Which practice makes {skill_name} work easier to debug and maintain?",
            options=[
                "Writing monolithic blocks with hidden global state",
                "Isolating responsibilities and verifying edge cases with tests",
                "Hardcoding credentials directly inside source files",
                "Disabling all logs and validation checks",
            ],
            correct=1,
            explanation="Modular boundaries and edge-case tests isolate defects quickly.",
        ),
        QuizQuestion(
            id=3,
            question=f"How should you validate an assumption when working with {skill_name}?",
            options=[
                "Assume it works if it compiles once",
                "Copy an unverified snippet without testing",
                "Run a reproducible check against realistic sample data",
                "Ask users to report failures after launch",
            ],
            correct=2,
            explanation="Reproducible verification against representative data catches subtle issues early.",
        ),
        QuizQuestion(
            id=4,
            question=f"What is a common pitfall when scaling {skill_name} workflows?",
            options=[
                "Tracking versions and dependencies explicitly",
                "Measuring baseline performance before changes",
                "Automating repetitive checks",
                "Leaving bottlenecks unmeasured and skipping input validation",
            ],
            correct=3,
            explanation="Measuring baselines and validating inputs prevents silent degradation at scale.",
        ),
        QuizQuestion(
            id=5,
            question=f"Before shipping work involving {skill_name}, what should you verify?",
            options=[
                "Acceptance criteria, edge cases, and clean reproducibility",
                "Only that the happy path ran once locally",
                "That all warnings are suppressed",
                "That no peer review was performed",
            ],
            correct=0,
            explanation="Checking acceptance criteria and reproducibility ensures reliable delivery.",
        ),
    ]
    return QuizResponse(skill_id=skill_id, questions=questions)


def week_content_fallback(
    week_no: int,
    skill_names: list[str],
    hours_budget: float,
) -> WeekContent:
    """Deterministic micro-tasks fitting within the weekly hours budget."""
    topics = skill_names or ["Core Review"]
    focus = " & ".join(topics[:2])
    milestone = f"Complete core drills and mini-deliverable for {focus}."

    budget_mins = max(30, int(hours_budget * 60))
    tasks: list[dict] = []
    used = 0
    idx = 0
    templates = [
        (
            "Read core concepts & take structured notes on {t}",
            30,
            ["Summarize 3 key concepts", "Write 2 self-test questions"],
        ),
        (
            "Complete guided hands-on exercises for {t}",
            40,
            ["Run exercises without errors", "Verify edge-case outputs"],
        ),
        (
            "Build a focused mini-drill applying {t}",
            45,
            ["Commit working solution", "Pass self-check rubric"],
        ),
        (
            "Review mistakes and consolidate {t} flashcards",
            25,
            ["Fix any failing test cases", "Document 1 takeaway"],
        ),
    ]
    while used + 25 <= budget_mins and len(tasks) < 12:
        topic = topics[idx % len(topics)]
        title_tpl, mins, acc = templates[idx % len(templates)]
        if used + mins > budget_mins:
            mins = max(20, min(45, budget_mins - used))
        tasks.append(
            {"title": title_tpl.format(t=topic), "minutes": mins, "acceptance": acc}
        )
        used += mins
        idx += 1

    if not tasks:
        tasks.append(
            {
                "title": f"Focused review session on {topics[0]}",
                "minutes": 30,
                "acceptance": ["Review notes", "Complete 1 practice prompt"],
            }
        )
    return WeekContent(focus=focus, milestone=milestone, tasks=tasks)


def replan_note_fallback(
    carried_count: int,
    remaining_weeks: int,
    dropped_skills: list[str],
) -> ReplanNote:
    """Zero-guilt replanning summary."""
    changes = [
        f"Moved {carried_count} open task(s) into your upcoming {remaining_weeks}-week schedule.",
        "Balanced weekly workloads so every week stays within your target hours.",
    ]
    if dropped_skills:
        changes.append(
            f"Deferred lower-priority skills ({', '.join(dropped_skills)}) to keep your pace sustainable."
        )
    return ReplanNote(
        summary="Your plan has been refreshed around your current availability so you can keep moving forward smoothly.",
        changes=changes,
    )


def interview_questions_fallback(skill_ids: list[str]) -> InterviewSetSchema:
    """Deterministic grounded interview questions (5 per skill)."""
    templates = [
        "Walk through a production or project scenario where you applied {sid}, including trade-offs and verification.",
        "What are the most common failure modes or bottlenecks when working with {sid}, and how do you debug them?",
        "How do you design tests or validation checks to prove correctness when using {sid}?",
        "Compare two alternative approaches within {sid} and explain when you would pick each.",
        "Describe how you would explain the core concepts of {sid} to a junior teammate during a code review.",
    ]
    questions = [
        {"skill_id": sid, "question": tpl.format(sid=sid)}
        for sid in skill_ids
        for tpl in templates
    ]
    return InterviewSetSchema(questions=questions)


def answer_feedback_fallback(skill_id: str, answer: str) -> AnswerFeedbackSchema:
    """Deterministic structured interview answer feedback."""
    words = len(answer.split())
    score = 4 if words >= 45 else 3 if words >= 20 else 2 if words >= 5 else 1
    return AnswerFeedbackSchema(
        score=score,
        strengths=f"You addressed the core prompt for {skill_id} directly.",
        improve="Add concrete metrics, edge cases, and why you chose your approach over alternatives.",
        model_outline="1) State the problem & constraints, 2) Explain design/trade-offs, 3) Share verification & measurable outcome.",
    )
