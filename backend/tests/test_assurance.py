"""Tests for the independent Assurance agent.

The review demo embeds 5 controlled defects (F-001..F-005). The assurance agent
detects them GENERICALLY (by reconciling report text against source truth /
statistical outputs), not by matching hard-coded strings — canonical IDs are
assigned by defect category. The authoring validator independently checks
authored figures/claims.
"""
from pathlib import Path

import pandas as pd

from app.agents.assurance import (
    open_critical_or_high, rank_findings, review_report, validate_authoring,
)
from app.config import get_settings
from app.schemas.contracts import (
    AnalysisPlan, FigureSpec, NarrativeClaim, Severity,
)

DEMO = get_settings().review_demo_dir


def _load_review_demo():
    return (
        pd.read_csv(DEMO / "manually_prepared_report_content.csv"),
        pd.read_csv(DEMO / "review_source_truth.csv"),
        pd.read_csv(DEMO / "review_statistical_outputs.csv"),
    )


def _ids(findings):
    return {f.finding_id for f in findings}


# ── review_report: all 5 seeded defects detected generically ──────────────────

def test_review_detects_all_five_seeded_defects():
    report, truth, stat = _load_review_demo()
    findings = review_report(report, truth, stat, selected_sop_ids=["SOP-001", "STD-005"])
    ids = _ids(findings)
    assert ids == {"F-001", "F-002", "F-003", "F-004", "F-005"}, ids


def test_f001_analysis_population_n_mismatch():
    report, truth, stat = _load_review_demo()
    f = next(x for x in review_report(report, truth, stat) if x.finding_id == "F-001")
    assert f.severity == Severity.critical
    assert f.category.value == "Data Integrity"
    assert f.reported_value != f.source_value  # 120 vs 117
    assert f.auto_fixable is True
    # evidence references the source truth dataset
    assert any(e.id == "review_source_truth" for e in f.evidence)


def test_f002_responder_rate_mismatch():
    report, truth, stat = _load_review_demo()
    f = next(x for x in review_report(report, truth, stat) if x.finding_id == "F-002")
    assert f.severity == Severity.high
    # 28.4 reported vs 18.4 source (cohort C)
    assert abs(float(f.reported_value) - 28.4) < 0.01
    assert abs(float(f.source_value) - 18.4) < 0.1
    assert f.auto_fixable is True


def test_f003_causal_claim_requires_sme():
    report, truth, stat = _load_review_demo()
    f = next(x for x in review_report(report, truth, stat) if x.finding_id == "F-003")
    assert f.severity == Severity.critical
    assert f.category.value == "Scientific"
    assert f.auto_fixable is False
    assert f.requires_sme_review is True


def test_f004_undefined_se_error_bar():
    report, truth, stat = _load_review_demo()
    f = next(x for x in review_report(report, truth, stat) if x.finding_id == "F-004")
    assert f.severity == Severity.medium
    assert f.category.value == "Statistical"
    assert "SE" in str(f.reported_value)
    assert f.auto_fixable is True


def test_f005_premature_publication_ready():
    report, truth, stat = _load_review_demo()
    f = next(x for x in review_report(report, truth, stat) if x.finding_id == "F-005")
    assert f.severity == Severity.high
    assert f.category.value == "Standards"


def test_f005_dropped_when_no_other_critical_high():
    """F-005 is conditional: it only stands if other Critical/High findings exist."""
    report, truth, stat = _load_review_demo()
    # craft a clean report: only the publication-ready status line, nothing else
    clean = report.iloc[[-1]].copy() if "status" in report["Element_Type"].str.lower(
        ).tolist() else report.copy()
    # pick just the status row (Element_Type == status)
    status_rows = report[report["Element_Type"].str.lower() == "status"]
    if not status_rows.empty:
        findings = review_report(status_rows, truth, stat)
        # with no other crit/high, the premature-publication finding is withdrawn
        assert "F-005" not in _ids(findings), _ids(findings)


def test_clean_report_yields_no_findings():
    report, truth, stat = _load_review_demo()
    # the corrected report has all defects fixed
    corrected = pd.read_csv(DEMO / "manually_prepared_report_content_corrected.csv")
    findings = review_report(corrected, truth, stat)
    assert findings == [], _ids(findings)


def test_findings_carry_evidence_and_rules():
    report, truth, stat = _load_review_demo()
    for f in review_report(report, truth, stat, selected_sop_ids=["SOP-001"]):
        assert f.evidence, f"{f.finding_id} missing evidence"
        assert f.recommendation
        # rules may be empty if RAG finds nothing, but should not error


# ── ranking & open-critical/high ──────────────────────────────────────────────

def test_rank_findings_orders_by_severity():
    report, truth, stat = _load_review_demo()
    ranked = rank_findings(review_report(report, truth, stat))
    sev_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}
    keys = [sev_rank[f.severity.value] for f in ranked]
    assert keys == sorted(keys)


def test_open_critical_or_high_true_then_false():
    report, truth, stat = _load_review_demo()
    findings = review_report(report, truth, stat)
    assert open_critical_or_high(findings) is True
    # mark all resolved
    from app.schemas.contracts import FindingStatus
    for f in findings:
        f.status = FindingStatus.resolved
    assert open_critical_or_high(findings) is False


# ── validate_authoring (independent of review_report) ─────────────────────────

def _plan() -> AnalysisPlan:
    return AnalysisPlan(plan_id="p", objective="o", population="N=117",
                        cohorts=["A", "B", "C"], timepoints=["0", "1"],
                        endpoint="func", endpoint_unit="score",
                        variables=[], statistical_method="Descriptive (mean ± SD)",
                        statistical_basis_note="descriptive",
                        calculations=[], recommended_visualization="line",
                        visualization_rationale="r",
                        insufficient_evidence_flags=[])


def test_validate_authoring_flags_undefined_error_bar():
    fig = FigureSpec(figure_id="f", title="t", chart_type="line",
                     error_bar="SE", error_bar_defined=False,
                     annotations=[], data=[], render_spec={},
                     source_calc_ids=[], applicable_rule_ids=[])
    findings = validate_authoring(fig, [], _plan(), computed_n=117,
                                  computed_rates=None)
    ids = _ids(findings)
    assert "AF-001" in ids


def test_validate_authoring_flags_causal_claim():
    fig = FigureSpec(figure_id="f", title="t", chart_type="line",
                     error_bar="SD", error_bar_defined=True,
                     annotations=[], data=[], render_spec={},
                     source_calc_ids=[], applicable_rule_ids=[])
    claim = NarrativeClaim(claim_id="c1", text="X caused Y",
                           evidence_refs=[], calculation_refs=[],
                           applicable_rule_refs=[],
                           causal_language=True, interpretive=False)
    findings = validate_authoring(fig, [claim], _plan(), computed_n=117,
                                  computed_rates=None)
    f = next(x for x in findings if x.finding_id == "AF-002")
    assert f.severity == Severity.critical
    assert f.requires_sme_review is True


def test_validate_authoring_clean_passes():
    fig = FigureSpec(figure_id="f", title="t", chart_type="line",
                     error_bar="SD", error_bar_defined=True,
                     annotations=[], data=[], render_spec={},
                     source_calc_ids=[], applicable_rule_ids=[])
    claim = NarrativeClaim(claim_id="c1", text="X was associated with Y",
                           evidence_refs=[], calculation_refs=[],
                           applicable_rule_refs=[],
                           causal_language=False, interpretive=False)
    assert validate_authoring(fig, [claim], _plan(), computed_n=117,
                              computed_rates=None) == []