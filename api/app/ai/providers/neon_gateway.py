"""Neon AI Gateway provider adapter (OpenAI-compatible /v1/chat/completions)."""

from __future__ import annotations

from typing import TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class NeonGatewayLLMClient:
    """Calls the branch-scoped Neon AI Gateway using NEON_AI_GATEWAY_* env vars."""

    name: str = "neon-gateway"

    def __init__(
        self,
        base_url: str,
        token: str,
        model_name: str = "gemini-2.5-flash",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        """Return configured Neon AI Gateway model name."""
        return self._model_name

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Call Neon AI Gateway /v1/chat/completions and return raw JSON text."""
        url = f"{self._base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "User-Agent": "SkillSherpa/1.0",
        }
        payload = {
            "model": self._model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"] or "{}"

    def list_models(self) -> list[dict]:
        """Fetch live branch model catalog from /v1/models."""
        url = f"{self._base_url}/v1/models"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "User-Agent": "SkillSherpa/1.0",
        }
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            return resp.json().get("data", [])
