"""Provider-agnostic LLM adapter.

The PoC runs in an `offline` deterministic mode by default so the demo is
reproducible with zero credentials. Real providers (OpenAI, Anthropic,
OpenAI-compatible) share the same `LLMAdapter` interface and are selected via
config. The orchestration layer never depends on an LLM for material numbers
(those come from the deterministic analytics service); the adapter is only used
for natural-language framing, clarification phrasing and narrative drafting,
and even those are scripted in offline mode.
"""
from __future__ import annotations

import json
from typing import Any, Protocol

from app.config import get_settings


class LLMAdapter(Protocol):
    provider: str

    def complete(self, system: str, user: str, *, max_tokens: int = 800) -> str: ...


class OfflineLLM:
    """Deterministic, scripted 'LLM' for credential-free demo runs."""

    provider = "offline"

    def complete(self, system: str, user: str, *, max_tokens: int = 800) -> str:
        # Echo a deterministic acknowledgement. Offline orchestration does not
        # rely on free-form generation; this keeps the interface usable.
        return (f"[offline] {user.strip()[:120]}")


class HttpLLM:
    """Minimal OpenAI-compatible chat completions adapter."""

    provider = "openai_compatible"

    def __init__(self) -> None:
        s = get_settings()
        if not s.llm_api_key:
            raise RuntimeError("LLM provider configured but GRAPHGENIE_LLM_API_KEY is unset.")
        import httpx
        self._httpx = httpx
        self.base = (s.llm_api_base or "https://api.openai.com/v1").rstrip("/")
        self.key = s.llm_api_key
        self.model = s.llm_model
        self.timeout = s.llm_timeout

    def complete(self, system: str, user: str, *, max_tokens: int = 800) -> str:
        payload = {"model": self.model, "max_tokens": max_tokens,
                   "messages": [{"role": "system", "content": system},
                                {"role": "user", "content": user}]}
        r = self._httpx.post(f"{self.base}/chat/completions", timeout=self.timeout,
                             headers={"Authorization": f"Bearer {self.key}"},
                             json=payload)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]


_adapter: LLMAdapter | None = None


def get_llm() -> LLMAdapter:
    global _adapter
    if _adapter is None:
        s = get_settings()
        if s.llm_provider == "offline":
            _adapter = OfflineLLM()
        elif s.llm_provider in ("openai", "openai_compatible"):
            _adapter = HttpLLM()
        elif s.llm_provider == "anthropic":
            _adapter = HttpLLM()  # same OpenAI-compatible shape; swap as needed
        else:
            _adapter = OfflineLLM()
    return _adapter


def reset_llm() -> None:
    """Drop the cached LLM singleton so the next ``get_llm()`` rebuilds it.

    Call after settings change the LLM provider/model/key so the adapter
    reflects the new configuration.
    """
    global _adapter
    _adapter = None


__all__ = ["LLMAdapter", "OfflineLLM", "HttpLLM", "get_llm", "reset_llm"]