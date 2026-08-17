"""Tests for the assurance & approval policy + /api/policy endpoints.

Verifies: defaults reproduce the original hardcoded behaviour (Critical/High
block approval, min_severity_to_report=Info filters nothing), policy-aware
``open_critical_or_high`` reads ``block_approval_on_severity``, and the
publication-approval invariant cannot be disabled.
"""
import pytest
from fastapi.testclient import TestClient

from app.agents.assurance import open_critical_or_high, rank_findings
from app.main import create_app
from app.policy import Policy, get_policy, reset_policy, update_policy
from app.schemas.contracts import (
    FindingCategory, FindingStatus, Severity, ValidationFinding)


def _finding(fid: str, sev: Severity, status: FindingStatus = FindingStatus.open) -> ValidationFinding:
    return ValidationFinding(
        finding_id=fid, severity=sev, category=FindingCategory.statistical,
        affected_element="elem", description="d", recommendation="r", status=status)


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset():
    yield
    reset_policy()


def test_default_policy_matches_hardcoded_behaviour():
    p = get_policy()
    assert set(p.block_approval_on_severity) == {Severity.critical, Severity.high}
    assert p.min_severity_to_report == Severity.info
    # default = original hardcoded check
    assert open_critical_or_high([_finding("F", Severity.high)]) is True
    assert open_critical_or_high([_finding("F", Severity.medium)]) is False
    assert open_critical_or_high([_finding("F", Severity.high, FindingStatus.resolved)]) is False


def test_policy_can_narrow_blocking_set():
    p = update_policy({"block_approval_on_severity": ["Critical"]})
    # High no longer blocks
    assert open_critical_or_high([_finding("F", Severity.high)], p) is False
    assert open_critical_or_high([_finding("F", Severity.critical)], p) is True


def test_min_severity_to_report_filters_low_findings():
    p = update_policy({"min_severity_to_report": "High"})
    findings = [_finding("F-low", Severity.low), _finding("F-high", Severity.high),
                _finding("F-med", Severity.medium)]
    ranked = rank_findings(findings, p)
    assert [f.finding_id for f in ranked] == ["F-high"]


def test_rank_findings_default_no_filter():
    findings = [_finding("F-low", Severity.low), _finding("F-high", Severity.high)]
    ranked = rank_findings(findings)  # no policy → unchanged
    assert len(ranked) == 2
    assert ranked[0].finding_id == "F-high"


def test_publication_invariant_cannot_be_disabled():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Policy(require_human_approval_for_publication=False)


def test_get_policy_endpoint(client):
    r = client.get("/api/policy")
    assert r.status_code == 200
    body = r.json()
    assert body["block_approval_on_severity"] == ["Critical", "High"]
    assert body["require_human_approval_for_publication"] is True


def test_patch_policy_endpoint(client):
    r = client.patch("/api/policy", json={"auto_fix_enabled": False})
    assert r.status_code == 200
    assert r.json()["auto_fix_enabled"] is False
    assert get_policy().auto_fix_enabled is False


def test_patch_policy_rejects_invalid(client):
    r = client.patch("/api/policy", json={"revalidation_mode": "bogus"})
    assert r.status_code == 422