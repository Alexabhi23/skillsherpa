"""LLM client protocol, provider factory, caching, grounding, rate limiting, and retries."""

from __future__ import annotations

import logging
import re
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.cache import get_cached, make_cache_key, set_cached
from app.ai.providers.anthropic import AnthropicLLMClient
from app.ai.providers.gemini import GeminiLLMClient
from app.ai.providers.groq import GroqLLMClient
from app.ai.providers.mock import MockLLMClient
from app.ai.providers.neon_gateway import NeonGatewayLLMClient
from app.config import get_settings
from app.services.data_loader import all_skill_ids

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)
_RATE_WINDOWS: dict[str, deque[float]] = defaultdict(deque)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class LLMClient(Protocol):
    """Protocol implemented by every LLM provider adapter."""

    name: str

    def generate_json(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> str:
        """Generate a raw JSON string conforming to `schema`."""
        ...


def get_client() -> LLMClient:
    """Instantiate the configured LLM provider, defaulting to mock if key missing."""
    settings = get_settings()
    provider = settings.LLM_PROVIDER.strip().lower()
    if (
        provider in ("neon-gateway", "neon")
        and settings.NEON_AI_GATEWAY_BASE_URL
        and settings.NEON_AI_GATEWAY_TOKEN
    ):
        return NeonGatewayLLMClient(
            settings.NEON_AI_GATEWAY_BASE_URL,
            settings.NEON_AI_GATEWAY_TOKEN,
            settings.NEON_AI_GATEWAY_MODEL,
        )
    if provider == "gemini" and settings.GEMINI_API_KEY:
        return GeminiLLMClient(settings.GEMINI_API_KEY)
    if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
        return AnthropicLLMClient(settings.ANTHROPIC_API_KEY)
    if provider == "groq" and settings.GROQ_API_KEY:
        return GroqLLMClient(settings.GROQ_API_KEY)
    return MockLLMClient()


def _parse_rate_limit(spec: str) -> int:
    match = re.match(r"^\s*(\d+)", spec or "")
    return max(1, int(match.group(1))) if match else 20


def check_rate_limit(user_id: str, now: float | None = None) -> bool:
    """Enforce per-user 60-second sliding-window AI call limit."""
    limit = _parse_rate_limit(get_settings().RATE_LIMIT_AI)
    ts = now if now is not None else time.monotonic()
    window = _RATE_WINDOWS[user_id]
    while window and ts - window[0] > 60.0:
        window.popleft()
    if len(window) >= limit:
        return False
    window.append(ts)
    return True


def validate_skill_ids(payload: Any, valid_ids: set[str] | None = None) -> bool:
    """Verify every skill_id / skills_used value in payload exists in roles.json."""
    allowed = valid_ids if valid_ids is not None else all_skill_ids()
    data: Any = payload.model_dump() if isinstance(payload, BaseModel) else payload

    if isinstance(data, dict):
        for key, val in data.items():
            if key == "skill_id" and isinstance(val, str) and val not in allowed:
                return False
            if (
                key == "skills_used"
                and isinstance(val, list)
                and any(isinstance(item, str) and item not in allowed for item in val)
            ):
                return False
            if not validate_skill_ids(val, allowed):
                return False
    elif isinstance(data, list):
        for item in data:
            if not validate_skill_ids(item, allowed):
                return False
    return True


def _strip_fences(raw: str) -> str:
    return _FENCE_RE.sub("", raw.strip()).strip()


def safe_generate(
    system_prompt: str,
    user_prompt: str,
    schema: type[T],
    fallback_fn: Callable[[], T],
    user_id: str | None = None,
    valid_skill_ids: set[str] | None = None,
    client: LLMClient | None = None,
    check_grounding: bool = False,
) -> T:
    """Generate schema-validated, grounded JSON with cache, 2 retries, and fallback."""
    if user_id and not check_rate_limit(user_id):
        return fallback_fn()

    active_client = client or get_client()
    model_id = str(
        getattr(active_client, "model_name", "")
        or getattr(active_client, "model_id", "")
    )
    cache_key = make_cache_key(
        active_client.name, model_id, schema.__name__, system_prompt, user_prompt
    )
    cached_raw = get_cached(cache_key)
    if cached_raw:
        try:
            parsed = schema.model_validate_json(cached_raw)
            if not check_grounding or validate_skill_ids(parsed, valid_skill_ids):
                return parsed
        except ValidationError:
            pass

    prompt_attempt = user_prompt
    for attempt in range(3):  # initial + 2 retries
        try:
            raw = active_client.generate_json(system_prompt, prompt_attempt, schema)
            cleaned = _strip_fences(raw)
            parsed = schema.model_validate_json(cleaned)
            if check_grounding and not validate_skill_ids(parsed, valid_skill_ids):
                raise ValueError("Output referenced unknown skill_id outside catalog")
            set_cached(cache_key, parsed.model_dump_json())
            return parsed
        except Exception as exc:  # noqa: BLE001 – never leak provider/network errors to users
            logger.debug("LLM attempt %d failed: %s", attempt + 1, exc)
            prompt_attempt = f"{user_prompt}\nPrevious output was invalid ({str(exc)[:200]}). Return valid JSON only."
            if attempt == 2:
                break

    return fallback_fn()
