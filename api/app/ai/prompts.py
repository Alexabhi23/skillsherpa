"""Sanitized prompt templates for all LLM-powered features."""

from __future__ import annotations

import re
from typing import Any

from app.schemas import GapItem

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def sanitize_user_text(text: str, max_len: int = 500) -> str:
    """Strip control characters, redact emails, and cap text at 500 chars."""
    cleaned = _CONTROL_RE.sub(" ", text or "")
    cleaned = _EMAIL_RE.sub("[redacted]", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_len]


def career_explanation_prompt(
    role: dict[str, Any],
    overlaps: list[str],
    match_pct: float,
) -> tuple[str, str]:
    """Prompt explaining why a role fits and recommending the first step."""
    sys_p = (
        "You are a concise career coach. Return JSON with keys: "
        "why_this_fits (string), first_step (string). No markdown."
    )
    role_name = sanitize_user_text(str(role.get("name", "")), 100)
    overlap_str = (
        ", ".join(sanitize_user_text(o, 60) for o in overlaps[:6])
        or "foundational curiosity"
    )
    usr_p = (
        f"Role: {role_name}. Match score: {match_pct:.1f}%. "
        f"Matching user skills: {overlap_str}. "
        "Explain why this role fits in 1-2 sentences and give 1 concrete first step."
    )
    return sys_p, usr_p


def gap_narrative_prompt(gaps: list[GapItem], strengths: list[str]) -> tuple[str, str]:
    """Prompt summarizing the learner's skill gap and strengths."""
    sys_p = (
        "You are a supportive learning advisor. Return JSON with key: narrative (string). "
        "Keep it encouraging, factual, and under 3 sentences."
    )
    gap_list = ", ".join(f"{g.name} ({g.est_hours}h)" for g in gaps[:6]) or "none"
    strength_list = (
        ", ".join(sanitize_user_text(s, 40) for s in strengths[:6]) or "none yet"
    )
    usr_p = f"Strengths: {strength_list}. Priority gaps: {gap_list}."
    return sys_p, usr_p


def quiz_prompt(skill_name: str, level: int, skill_id: str = "") -> tuple[str, str]:
    """Prompt generating a 5-question multiple-choice diagnostic quiz."""
    sys_p = (
        "You are a technical assessor. Return JSON matching QuizResponse: "
        "{skill_id, questions: [{id, question, options (4 strings), correct (0-3 int), explanation}]}. "
        "Generate exactly 5 practical questions."
    )
    safe_skill = sanitize_user_text(skill_name, 80)
    sid_hint = f" (skill_id={sanitize_user_text(skill_id, 50)})" if skill_id else ""
    usr_p = f"Skill: {safe_skill}{sid_hint}. Claimed level (0-3): {level}."
    return sys_p, usr_p


def week_content_prompt(
    week_no: int,
    skill_names: list[str],
    hours_budget: float,
) -> tuple[str, str]:
    """Prompt generating micro-tasks (20-45 min each) for one study week."""
    sys_p = (
        "You are a curriculum designer. Return JSON matching WeekContent: "
        "{focus, milestone, tasks: [{title, minutes (20-45 int), acceptance (list of strings)}]}. "
        "Total task minutes must fit inside the weekly hours budget."
    )
    skills_str = (
        ", ".join(sanitize_user_text(s, 60) for s in skill_names) or "Review & Practice"
    )
    usr_p = f"Week {week_no}. Skills: {skills_str}. Weekly hours budget: {hours_budget:.1f}h."
    return sys_p, usr_p


def replan_note_prompt(
    carried_count: int,
    remaining_weeks: int,
    hours_per_week: int,
    dropped_skills: list[str],
) -> tuple[str, str]:
    """Prompt creating a zero-guilt explanation for a replanned roadmap."""
    sys_p = (
        "You are an encouraging study coach. Never use guilt or blame language. "
        "Return JSON matching ReplanNote: {summary (string), changes (list of strings)}."
    )
    dropped = ", ".join(sanitize_user_text(d, 40) for d in dropped_skills) or "none"
    usr_p = (
        f"Carried over {carried_count} unfinished tasks into {remaining_weeks} remaining weeks "
        f"at {hours_per_week}h/week. Trimmed optional skills: {dropped}."
    )
    return sys_p, usr_p


def interview_questions_prompt(role_name: str, skill_ids: list[str]) -> tuple[str, str]:
    """Prompt generating grounded interview questions for specific skill IDs."""
    sys_p = (
        "You are a technical interviewer. Return JSON matching InterviewSetSchema: "
        "{questions: [{skill_id, question}]}. Use ONLY the provided skill_ids."
    )
    safe_role = sanitize_user_text(role_name, 80)
    ids_str = ", ".join(sanitize_user_text(s, 50) for s in skill_ids)
    usr_p = f"Role: {safe_role}. Allowed skill_ids: [{ids_str}]. Generate 1 question per skill_id."
    return sys_p, usr_p


def answer_feedback_prompt(
    skill_id: str, question: str, answer: str
) -> tuple[str, str]:
    """Prompt evaluating a candidate's interview answer with rubric feedback."""
    sys_p = (
        "You are a fair technical interviewer. Return JSON matching AnswerFeedbackSchema: "
        "{score (0-5 int), strengths, improve, model_outline}."
    )
    safe_sid = sanitize_user_text(skill_id, 50)
    safe_q = sanitize_user_text(question)
    safe_a = sanitize_user_text(answer)
    usr_p = f"Skill: {safe_sid}. Question: {safe_q}. Candidate answer: {safe_a}"
    return sys_p, usr_p
