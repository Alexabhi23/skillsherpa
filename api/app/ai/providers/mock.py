"""Deterministic mock LLM provider returning realistic JSON for every schema."""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel

from app.ai.fallback import (
    answer_feedback_fallback,
    career_explanation_fallback,
    gap_narrative_fallback,
    interview_questions_fallback,
    quiz_fallback,
    replan_note_fallback,
    week_content_fallback,
)
from app.schemas import GapItem

T = TypeVar("T", bound=BaseModel)


class MockLLMClient:
    """Deterministic mock provider used in local dev and automated tests."""

    name: str = "mock"
    model_name: str = "mock"

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Return valid JSON matching the requested Pydantic schema."""
        sname = schema.__name__

        if sname == "CareerExplanation":
            m_role = re.search(r"Role:\s*(.+?)\.\s*Match score:", user_prompt)
            m_skills = re.search(
                r"Matching user skills:\s*(.+?)\.\s*Explain", user_prompt
            )
            role_name = m_role.group(1).strip() if m_role else "this role"
            overlaps = (
                [s.strip() for s in m_skills.group(1).split(",")] if m_skills else []
            )
            return career_explanation_fallback(role_name, overlaps).model_dump_json()

        if sname == "GapNarrative":
            if "Priority gaps: none" in user_prompt:
                return gap_narrative_fallback([]).model_dump_json()
            m_gaps = re.search(r"Priority gaps:\s*([^\n]+?)\.\s*(?:\n|$)", user_prompt)
            items: list[GapItem] = []
            if m_gaps:
                for part in m_gaps.group(1).split(","):
                    name = re.sub(r"\s*\([^)]*\)", "", part).strip()
                    if name and name != "none":
                        items.append(
                            GapItem(
                                skill_id=name.lower().replace(" ", "-"),
                                name=name,
                                weight=3,
                                level_required=2,
                                user_level=0,
                                gap=2,
                                est_hours=10.0,
                            )
                        )
            return gap_narrative_fallback(items).model_dump_json()

        if sname == "QuizResponse":
            m_pair = re.search(r"Skill:\s*(.+?)\s*\(skill_id=([^)]+)\)", user_prompt)
            if m_pair:
                skill_name = m_pair.group(1).strip()
                sid = m_pair.group(2).strip()
            else:
                m_skill = re.search(r"Skill:\s*(.+?)\.\s*Claimed level", user_prompt)
                skill_name = m_skill.group(1).strip() if m_skill else "General Skill"
                sid = skill_name.lower().replace(" ", "-")
            return quiz_fallback(sid, skill_name).model_dump_json()

        if sname == "WeekContent":
            m_week = re.search(r"Week\s+(\d+)", user_prompt)
            m_skills = re.search(
                r"Skills:\s*(.+?)\.\s*Weekly hours budget:", user_prompt
            )
            m_hours = re.search(r"Weekly hours budget:\s*([\d.]+)h", user_prompt)
            w_no = int(m_week.group(1)) if m_week else 1
            skills = (
                [s.strip() for s in m_skills.group(1).split(",")]
                if m_skills
                else ["Core Practice"]
            )
            hrs = float(m_hours.group(1)) if m_hours else 10.0
            return week_content_fallback(w_no, skills, hrs).model_dump_json()

        if sname == "ReplanNote":
            m_c = re.search(r"Carried over\s+(\d+)", user_prompt)
            m_w = re.search(r"into\s+(\d+)\s+remaining", user_prompt)
            m_d = re.search(
                r"Trimmed optional skills:\s*([^\n]+?)\.\s*(?:\n|$)", user_prompt
            )
            carried = int(m_c.group(1)) if m_c else 0
            weeks = int(m_w.group(1)) if m_w else 4
            dropped = (
                []
                if not m_d or m_d.group(1).strip() == "none"
                else [s.strip() for s in m_d.group(1).split(",")]
            )
            return replan_note_fallback(carried, weeks, dropped).model_dump_json()

        if sname == "InterviewSetSchema":
            m_ids = re.search(r"Allowed skill_ids:\s*\[([^\]]+)\]", user_prompt)
            sids = (
                [s.strip() for s in m_ids.group(1).split(",")] if m_ids else ["python"]
            )
            return interview_questions_fallback(sids).model_dump_json()

        if sname == "AnswerFeedbackSchema":
            m_sid = re.search(r"Skill:\s*(.+?)\.\s*Question:", user_prompt)
            m_ans = re.search(r"Candidate answer:\s*(.+)$", user_prompt)
            sid = m_sid.group(1).strip() if m_sid else "python"
            ans = m_ans.group(1).strip() if m_ans else ""
            return answer_feedback_fallback(sid, ans).model_dump_json()

        return json.dumps({})
