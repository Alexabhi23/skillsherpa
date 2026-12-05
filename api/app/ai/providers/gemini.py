"""Google Gemini provider adapter using google-generativeai."""

from __future__ import annotations

import os
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class GeminiLLMClient:
    """Gemini JSON-mode adapter."""

    name: str = "gemini"

    def __init__(self, api_key: str, model_name: str | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    @property
    def model_name(self) -> str:
        """Return configured Gemini model name."""
        return self._model_name

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Call Gemini with response_mime_type=application/json."""
        import google.generativeai as genai

        genai.configure(api_key=self._api_key)
        model = genai.GenerativeModel(
            model_name=self._model_name,
            system_instruction=system_prompt,
            generation_config={"response_mime_type": "application/json"},
        )
        response = model.generate_content(user_prompt)
        return response.text or "{}"
