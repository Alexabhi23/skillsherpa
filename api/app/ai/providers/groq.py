"""Groq provider adapter."""

from __future__ import annotations

import os
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class GroqLLMClient:
    """Groq Chat Completions JSON-mode adapter."""

    name: str = "groq"

    def __init__(self, api_key: str, model_name: str | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name or os.getenv(
            "GROQ_MODEL", "llama-3.3-70b-versatile"
        )

    @property
    def model_name(self) -> str:
        """Return configured Groq model name."""
        return self._model_name

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Call Groq API with JSON object response format."""
        from groq import Groq

        client = Groq(api_key=self._api_key, timeout=20.0)
        resp = client.chat.completions.create(
            model=self._model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return resp.choices[0].message.content or "{}"
