"""Anthropic Claude provider adapter."""

from __future__ import annotations

import os
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class AnthropicLLMClient:
    """Anthropic Messages API adapter."""

    name: str = "anthropic"

    def __init__(self, api_key: str, model_name: str | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name or os.getenv(
            "ANTHROPIC_MODEL", "claude-3-5-haiku-latest"
        )

    @property
    def model_name(self) -> str:
        """Return configured Anthropic model name."""
        return self._model_name

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Call Anthropic Messages API expecting strict JSON output."""
        import anthropic

        client = anthropic.Anthropic(api_key=self._api_key, timeout=20.0)
        msg = client.messages.create(
            model=self._model_name,
            max_tokens=1500,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        parts = [
            block.text for block in msg.content if getattr(block, "type", "") == "text"
        ]
        return "\n".join(parts) or "{}"
