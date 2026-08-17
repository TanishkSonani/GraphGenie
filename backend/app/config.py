"""Application configuration.

All settings are environment-driven via pydantic-settings. The PoC is
designed to run fully offline in deterministic/demo mode when no LLM /
embedding / vector-store provider is configured — this keeps the demo
reproducible and credential-free while remaining provider-agnostic.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GRAPHGENIE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Runtime ---
    env: str = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    data_dir: Path = Path("./data")
    artifact_dir: Path = Path("./artifacts")
    db_path: Path = Path("./data/graphgenie.db")

    # --- LLM provider (provider-agnostic adapter) ---
    llm_provider: Literal["offline", "openai", "anthropic", "openai_compatible"] = "offline"
    llm_model: str = "graphgenie-offline"
    llm_api_base: str | None = None
    llm_api_key: str | None = None
    llm_timeout: int = 60

    # --- Embedding provider (provider-agnostic) ---
    embedding_provider: Literal["local", "openai", "none"] = "local"
    embedding_model: str = "local-tfidf"
    embedding_api_base: str | None = None
    embedding_api_key: str | None = None

    # --- Vector store (replaceable) ---
    vector_store: Literal["local", "chroma", "qdrant"] = "local"
    vector_store_path: Path = Path("./data/vector_store.json")

    # --- Demo data ---
    authoring_demo_dir: Path = Path("./data/authoring_demo")
    review_demo_dir: Path = Path("./data/review_demo")

    def ensure_dirs(self) -> None:
        for p in (self.data_dir, self.artifact_dir, self.db_path.parent,
                  self.vector_store_path.parent,
                  self.authoring_demo_dir, self.review_demo_dir):
            p.mkdir(parents=True, exist_ok=True)


# Runtime overrides applied on top of env values (set via update_settings).
# Empty by default → env behaviour unchanged.
_overrides: dict[str, Any] = {}


@lru_cache
def get_settings() -> Settings:
    s = Settings(**_overrides) if _overrides else Settings()
    s.ensure_dirs()
    return s


def update_settings(patch: dict[str, Any], *, persist: bool = False) -> Settings:
    """Apply a runtime patch to settings and return the new Settings.

    Validates through the ``Settings`` model, merges into the in-memory
    ``_overrides``, clears the ``get_settings`` lru_cache so the next call
    rebuilds with overrides, and re-runs ``ensure_dirs``. The LLM singleton
    reset is handled separately by ``app.llm.adapter.reset_llm``; callers that
    change LLM/embedding fields must call it (the API layer does this).

    Opt-in ``persist`` writes ``data/settings.json`` containing only the
    overridable fields (never secrets).
    """
    global _overrides
    # validate the patch by constructing a throwaway Settings (rejects bad values)
    merged = dict(_overrides)
    merged.update({k: v for k, v in patch.items() if v is not None})
    Settings(**merged)  # raises on invalid values / types
    _overrides = merged
    get_settings.cache_clear()
    s = get_settings()
    if persist:
        import json
        safe = {k: (str(v) if isinstance(v, Path) else v)
                for k, v in _overrides.items()
                if k not in ("llm_api_key", "embedding_api_key")}
        (s.data_dir / "settings.json").write_text(
            json.dumps(safe, indent=2), encoding="utf-8")
    return s


def reset_settings_overrides() -> None:
    """Clear in-memory overrides (used by tests)."""
    global _overrides
    _overrides = {}
    get_settings.cache_clear()


# Fields exposed by the safe settings view (no secrets).
_SAFE_FIELDS = (
    "env", "host", "port", "data_dir", "artifact_dir", "db_path",
    "llm_provider", "llm_model", "llm_api_base", "llm_timeout",
    "embedding_provider", "embedding_model", "embedding_api_base",
    "vector_store", "vector_store_path",
    "authoring_demo_dir", "review_demo_dir",
)


def get_safe_settings_view() -> dict[str, Any]:
    """Return settings with secrets replaced by ``*_set`` booleans."""
    s = get_settings()
    fields: dict[str, Any] = {}
    for f in _SAFE_FIELDS:
        v = getattr(s, f)
        fields[f] = str(v) if isinstance(v, Path) else v
    fields["llm_api_key_set"] = bool(s.llm_api_key)
    fields["embedding_api_key_set"] = bool(s.embedding_api_key)
    return {
        "fields": fields,
        "llm_api_key_set": fields["llm_api_key_set"],
        "embedding_api_key_set": fields["embedding_api_key_set"],
        "runtime": {
            "env": s.env,
            "llm_provider": s.llm_provider,
            "vector_store": s.vector_store,
            "embedding_provider": s.embedding_provider,
        },
    }