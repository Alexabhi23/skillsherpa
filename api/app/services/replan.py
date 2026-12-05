"""Zero-guilt roadmap replanning service."""

from __future__ import annotations

from typing import Any

from app.models import Profile, Roadmap, Task, UserSkill, WeekPlan
from app.services.data_loader import load_resources
from app.services.matching import compute_gaps
from app.services.scheduler import _topo_sort_gaps, _trim_to_budget


def _resolve_task_skill_id(
    task: Task,
    wp: WeekPlan | None,
    role: dict[str, Any],
    resources_by_id: dict[str, dict[str, Any]],
) -> str | None:
    """Resolve a task's skill_id via resource lookup or title/focus match."""
    if task.resource_id:
        res = resources_by_id.get(task.resource_id)
        if res and res.get("skill_id"):
            return str(res["skill_id"])
    role_skills = role.get("skills", [])
    title_l = (task.title or "").lower()
    for sk in role_skills:
        if (
            sk.get("name", "").lower() in title_l
            or sk.get("skill_id", "").lower() in title_l
        ):
            return str(sk["skill_id"])
    if wp and wp.focus:
        focus_l = wp.focus.lower()
        for sk in role_skills:
            if (
                sk.get("name", "").lower() in focus_l
                or sk.get("skill_id", "").lower() in focus_l
            ):
                return str(sk["skill_id"])
    return None


def replan(
    roadmap: Roadmap,
    user_skills: list[UserSkill],
    completed_tasks: list[Task],
    profile: Profile,
    role: dict[str, Any],
    unfinished_tasks: list[Task] | None = None,
    week_plans: list[WeekPlan] | None = None,
) -> dict[str, Any]:
    """Carry over unfinished tasks, recompute remaining budget, and re-schedule."""
    hpw = max(1, int(profile.hours_per_week or 10))
    target_weeks = max(1, int(profile.target_weeks or 12))

    # Determine how many weeks are already fully completed or elapsed.
    completed_ids = {t.id for t in completed_tasks}
    unfinished = list(unfinished_tasks or [])
    completed_week_count = 0
    if week_plans:
        unfinished_wp_ids = {t.week_plan_id for t in unfinished}
        for wp in week_plans:
            if wp.id not in unfinished_wp_ids:
                completed_week_count += 1

    remaining_weeks = max(1, target_weeks - completed_week_count)
    gaps = compute_gaps(role, user_skills)

    # Credit completed hours against matching skills first, then fall back to highest-weight gaps.
    wp_map = {wp.id: wp for wp in (week_plans or [])}
    resources_by_id = {r["id"]: r for r in load_resources()}
    gap_ids = {g.skill_id for g in gaps}
    matched_hours: dict[str, float] = {}
    unmatched_hours = 0.0
    for task in completed_tasks:
        hrs = task.minutes / 60.0
        sid = _resolve_task_skill_id(
            task, wp_map.get(task.week_plan_id), role, resources_by_id
        )
        if sid and sid in gap_ids:
            matched_hours[sid] = matched_hours.get(sid, 0.0) + hrs
        else:
            unmatched_hours += hrs

    credited_gaps: list[tuple[Any, float]] = []
    for g in gaps:
        avail = round(matched_hours.pop(g.skill_id, 0.0), 1)
        deduct = min(g.est_hours, avail)
        if avail > deduct:
            unmatched_hours += round(avail - deduct, 1)
        credited_gaps.append((g, round(g.est_hours - deduct, 1)))

    credit_left = round(unmatched_hours, 1)
    adjusted_gaps = []
    for g, rem_hrs in credited_gaps:
        if rem_hrs <= 0.5:
            continue
        if credit_left > 0:
            deduct = min(rem_hrs, credit_left)
            credit_left = round(credit_left - deduct, 1)
            rem_hrs = round(rem_hrs - deduct, 1)
        if rem_hrs > 0.5:
            adjusted_gaps.append(g.model_copy(update={"est_hours": rem_hrs}))

    # Pack unfinished tasks into the front of the replanned schedule within weekly minute budgets.
    carried_bins: dict[int, list[dict[str, Any]]] = {
        w_no: [] for w_no in range(1, remaining_weeks + 1)
    }
    carried_mins_by_week: dict[int, int] = {
        w_no: 0 for w_no in range(1, remaining_weeks + 1)
    }
    max_mins = hpw * 60
    cur_bin = 1
    for task in unfinished:
        while (
            cur_bin <= remaining_weeks
            and carried_mins_by_week[cur_bin] + task.minutes > max_mins
        ):
            if carried_mins_by_week[cur_bin] == 0:
                break
            cur_bin += 1
        target_w = min(cur_bin, remaining_weeks)
        carried_bins[target_w].append(
            {
                "id": task.id,
                "title": task.title,
                "minutes": task.minutes,
                "acceptance": task.acceptance,
                "resource_id": task.resource_id,
            }
        )
        carried_mins_by_week[target_w] += task.minutes

    carried_hours_total = round(sum(t.minutes for t in unfinished) / 60.0, 1)
    remaining_total_budget = max(
        0.0, round(float(hpw * remaining_weeks) - carried_hours_total, 1)
    )
    kept_gaps, dropped_skills = _trim_to_budget(adjusted_gaps, remaining_total_budget)
    ordered_gaps = (
        _topo_sort_gaps(kept_gaps, role.get("skills", [])) if kept_gaps else []
    )

    # Schedule remaining skill gaps into the unallocated capacity of each week.
    week_slots: dict[int, dict[str, Any]] = {}
    for w_no in range(1, remaining_weeks + 1):
        c_hours = round(carried_mins_by_week[w_no] / 60.0, 1)
        week_slots[w_no] = {
            "week_no": w_no,
            "skills": [],
            "carried_tasks": carried_bins[w_no],
            "hours_budget": float(hpw),
            "hours_allocated": c_hours,
        }

    cur_w = 1
    cap = float(hpw)
    for gap in ordered_gaps:
        remaining_hours = float(gap.est_hours)
        while remaining_hours > 1e-6 and cur_w <= remaining_weeks:
            slot = week_slots[cur_w]
            space = round(cap - slot["hours_allocated"], 1)
            if space <= 1e-6:
                cur_w += 1
                continue
            chunk = round(min(remaining_hours, space), 1)
            if chunk <= 0:
                break
            slot["skills"].append(gap.model_copy(update={"est_hours": chunk}))
            slot["hours_allocated"] = round(slot["hours_allocated"] + chunk, 1)
            remaining_hours = round(remaining_hours - chunk, 1)

    new_weeks = [
        week_slots[w_no]
        for w_no in range(1, remaining_weeks + 1)
        if week_slots[w_no]["skills"] or week_slots[w_no]["carried_tasks"]
    ]

    before = {
        "roadmap_id": roadmap.id,
        "version": roadmap.version,
        "completed_tasks": len(completed_ids),
        "unfinished_tasks": len(unfinished),
        "hours_per_week": hpw,
    }
    after = {
        "remaining_weeks": remaining_weeks,
        "planned_weeks": len(new_weeks),
        "hours_per_week": hpw,
        "weeks": [
            {
                "week_no": w["week_no"],
                "skills": [s.skill_id for s in w["skills"]],
                "carried_tasks": [t["title"] for t in w["carried_tasks"]],
                "hours_budget": w["hours_budget"],
            }
            for w in new_weeks
        ],
    }

    return {
        "before": before,
        "after": after,
        "weeks": new_weeks,
        "carried_over_count": len(unfinished),
        "dropped_skills": dropped_skills,
        "remaining_weeks": remaining_weeks,
    }
