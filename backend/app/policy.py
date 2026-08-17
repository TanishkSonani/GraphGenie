"""Assurance & approval policy (runtime-configurable).

A small, explicit policy object that governs the independent assurance engine's
gating behaviour. Defaults reproduce the original hardcoded behaviour so this
remains additive and non-breaking. Persistence is opt-in (``persist=True`` on
``update_policy`` writes ``data/policy.json``); no secrets are ever stored.

Policy fields:
- block_approval_on_severity: severities that block the human approval gate
  until resolved (default Critical + High — the original behaviour).
- auto_fix_enabled: whether safe auto-fixable corrections may be applied.
- require_sme_review_categories: finding categories that require SME sign-off
  (UI hint this phase; full category enforcement is deferred).
- min_severity_to_report: lowest severity surfaced in findings (default Info
  = no change). Findings below this are filtered by ``rank_findings``.
- require_human_approval_for_publication: invariant — always True; cannot be
  disabled (a published/approved artifact requires a human sign-off).
- revalidation_mode: ``reconcile`` (default, carry forward accepted fixes) or
  ``rerun`` (fresh assurance ignoring prior accepted set).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.config import get_settings
from app.schemas.contracts import FindingCategory, Severity

_POLICY_FILE = "policy.json"


class Policy(BaseModel):
    block_approval_on_severity: list[Severity] = Field(
        default_factory=lambda: [Severity.critical, Severity.high])
    auto_fix_enabled: bool = True
    require_sme_review_categories: list[FindingCategory] = Field(
        default_factory=lambda: [FindingCategory.scientific])
    min_severity_to_report: Severity = Severity.info
    require_human_approval_for_publication: bool = True
    revalidation_mode: str = "reconcile"

    model_config = {"use_enum_values": False}

    @model_validator(mode="after")
    def _invariants(self) -> "Policy":
        # The publication gate is a non-negotiable invariant.
        if not self.require_human_approval_for_publication:
            raise ValueError(
                "require_human_approval_for_publication cannot be disabled — "
                "human approval is required before an artifact is marked Approved.")
        if self.revalidation_mode not in ("reconcile", "rerun"):
            raise ValueError("revalidation_mode must be 'reconcile' or 'rerun'")
        return self

    def to_safe_view(self) -> dict[str, Any]:
        return {
            "block_approval_on_severity": [s.value for s in self.block_approval_on_severity],
            "auto_fix_enabled": self.auto_fix_enabled,
            "require_sme_review_categories": [c.value for c in self.require_sme_review_categories],
            "min_severity_to_report": self.min_severity_to_report.value,
            "require_human_approval_for_publication": self.require_human_approval_for_publication,
            "revalidation_mode": self.revalidation_mode,
        }


# in-memory policy (revert on restart unless persisted)
_policy: Policy | None = None


def _policy_path() -> Path:
    return get_settings().data_dir / _POLICY_FILE


def _load_persisted() -> dict[str, Any] | None:
    path = _policy_path()
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def get_policy() -> Policy:
    """Return the current policy, loading from disk on first access if present."""
    global _policy
    if _policy is None:
        persisted = _load_persisted()
        _policy = Policy(**persisted) if persisted else Policy()
    return _policy


def update_policy(patch: dict[str, Any], *, persist: bool = False) -> Policy:
    """Apply a patch to the in-memory policy and optionally persist it.

    Never writes secrets (policy has none). Returns the new policy.
    """
    global _policy
    current = get_policy().model_dump()
    current.update({k: v for k, v in patch.items() if v is not None})
    new_policy = Policy(**current)
    if persist:
        _policy_path().write_text(
            json.dumps(new_policy.to_safe_view(), indent=2), encoding="utf-8")
    _policy = new_policy
    return new_policy


def reset_policy() -> None:
    """Reset the in-memory policy to defaults (used by tests)."""
    global _policy
    _policy = None
    # do not touch persisted file in tests


__all__ = ["Policy", "get_policy", "update_policy", "reset_policy"]