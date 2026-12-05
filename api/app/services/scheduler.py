"""Deterministic topological scheduler packing skill gaps into weekly budgets."""

from __future__ import annotations

from typing import Any

from app.schemas import GapItem


def _trim_to_budget(
    gaps: list[GapItem], total_budget: float
) -> tuple[list[GapItem], list[str]]:
    """Drop lowest-weight skills until total estimated hours fits within budget."""
    kept = list(gaps)
    dropped: list[str] = []
    while kept and sum(g.est_hours for g in kept) > total_budget + 1e-6:
        # Lowest weight first; tie-break by largest est_hours to free budget cleanly.
        victim = min(kept, key=lambda g: (g.weight, -g.est_hours, g.skill_id))
        kept.remove(victim)
        dropped.append(victim.skill_id)
    return kept, dropped


def _topo_sort_gaps(
    gaps: list[GapItem], role_skills: list[dict[str, Any]]
) -> list[GapItem]:
    """Order gaps topologically by prerequisites, prioritizing higher weight."""
    by_id = {g.skill_id: g for g in gaps}
    prereqs_map: dict[str, set[str]] = {}
    dependents: dict[str, list[str]] = {sid: [] for sid in by_id}

    raw_prereqs = {sk["skill_id"]: sk.get("prereqs", []) for sk in role_skills}
    for sid in by_id:
        valid_pre = {p for p in raw_prereqs.get(sid, []) if p in by_id and p != sid}
        prereqs_map[sid] = valid_pre
        for p in valid_pre:
            dependents[p].append(sid)

    in_degree = {sid: len(prereqs_map[sid]) for sid in by_id}
    ready = [sid for sid, deg in in_degree.items() if deg == 0]
    ordered: list[GapItem] = []

    while ready:
        ready.sort(key=lambda sid: (-by_id[sid].weight, by_id[sid].est_hours, sid))
        current = ready.pop(0)
        ordered.append(by_id[current])
        for dep in dependents[current]:
            in_degree[dep] -= 1
            if in_degree[dep] == 0:
                ready.append(dep)

    # Break any unexpected cycles deterministically.
    if len(ordered) < len(by_id):
        seen = {g.skill_id for g in ordered}
        remaining = [g for g in gaps if g.skill_id not in seen]
        remaining.sort(key=lambda g: (-g.weight, g.skill_id))
        ordered.extend(remaining)

    return ordered


def schedule(
    gaps: list[GapItem],
    hours_per_week: int,
    weeks: int,
    role_skills: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Schedule skill gaps into weeks without exceeding per-week or total budget."""
    if not gaps or hours_per_week <= 0 or weeks <= 0:
        return []

    total_budget = float(hours_per_week * weeks)
    kept, _ = _trim_to_budget(gaps, total_budget)
    if not kept:
        return []

    ordered = _topo_sort_gaps(kept, role_skills)
    week_plans: list[dict[str, Any]] = []
    week_no = 1
    current_skills: list[GapItem] = []
    hours_used = 0.0
    cap = float(hours_per_week)

    for gap in ordered:
        remaining_hours = float(gap.est_hours)
        while remaining_hours > 1e-6 and week_no <= weeks:
            space = cap - hours_used
            if space <= 1e-6:
                week_plans.append(
                    {
                        "week_no": week_no,
                        "skills": current_skills,
                        "hours_budget": cap,
                        "hours_allocated": round(hours_used, 1),
                    }
                )
                week_no += 1
                current_skills = []
                hours_used = 0.0
                space = cap
                if week_no > weeks:
                    break

            chunk = round(min(remaining_hours, space), 1)
            if chunk <= 0:
                break
            current_skills.append(gap.model_copy(update={"est_hours": chunk}))
            hours_used = round(hours_used + chunk, 1)
            remaining_hours = round(remaining_hours - chunk, 1)

    if current_skills and week_no <= weeks:
        week_plans.append(
            {
                "week_no": week_no,
                "skills": current_skills,
                "hours_budget": cap,
                "hours_allocated": round(hours_used, 1),
            }
        )

    return week_plans
