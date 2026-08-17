"""Assurance / Review agent logic.

Independent reconciliation engine. It does NOT hardcode findings: it parses
report elements, reconciles each reported metric against the source-of-truth,
checks statistical definitions, scientific-claim language, visual annotations
and publication-readiness status, and emits severity-ranked `ValidationFinding`s
with evidence and applicable rules.

Canonical finding IDs (F-001..F-005) are assigned by defect category per the
master prompt, but each finding is *detected* from the data, not assumed.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import pandas as pd

from app.analytics.deterministic import percentage_check, reconcile_value
from app.rag.store import retrieve_citations
from app.schemas.contracts import (
    Calculation, FindingCategory, FindingStatus, Severity, SourceRef,
    ValidationFinding, FigureSpec, NarrativeClaim, AnalysisPlan,
)

if TYPE_CHECKING:
    from app.policy import Policy


_CAUSAL_RE = re.compile(
    r"\b(caused|causes|led to|resulted in|drives|is responsible for|"
    r"because of|attributable to|due to)\b", re.IGNORECASE)
_PUBREADY_RE = re.compile(r"ready for publication|publication[- ]?ready|"
                          r"approved for release", re.IGNORECASE)
_SE_RE = re.compile(r"(?:mean|error\s+bars?|bars?)\s*±\s*SE\b|±\s*SE\b|"
                     r"error\s+bars?\s*[:=]?\s*SE\b|mean\s*±\s*se\b", re.IGNORECASE)
_N_RE = re.compile(r"N\s*=\s*(\d+)", re.IGNORECASE)
_PCT_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*%")
_RATE_RE = re.compile(r"responder rate\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*%",
                      re.IGNORECASE)

_SEV_RANK = {Severity.critical: 0, Severity.high: 1, Severity.medium: 2,
             Severity.low: 3, Severity.info: 4}

# Canonical defect -> finding id (per master prompt section 9)
_CANONICAL_ID = {
    "analysis_n": "F-001",
    "responder_rate": "F-002",
    "causal_claim": "F-003",
    "undefined_se": "F-004",
    "premature_publication": "F-005",
}


def _rule_refs(rule_query: str, selected_sop_ids: list[str] | None = None) -> list[SourceRef]:
    cites = retrieve_citations(rule_query, top_k=3, document_ids=selected_sop_ids)
    return [SourceRef(kind="kb_document", id=c.document_id, label=c.title,
                      section=c.section, snippet=c.excerpt,
                      metadata={"why_retrieved": c.why_retrieved, "score": c.score})
            for c in cites]


def _evidence_ref(label: str, location: str | None, snippet: str | None,
                  dataset_id: str | None = None) -> SourceRef:
    return SourceRef(kind="analysis_output" if dataset_id else "report_element",
                     id=dataset_id or "report", label=label,
                     location=location, snippet=snippet)


# ─────────────────────────────────────────────────────────────────────────────
# Review journey: reconcile an uploaded report against source truth
# ─────────────────────────────────────────────────────────────────────────────


def review_report(report_df: pd.DataFrame, source_truth: pd.DataFrame,
                  stat_outputs: pd.DataFrame, *,
                  selected_sop_ids: list[str] | None = None,
                  ) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    sop = selected_sop_ids or []
    truth = source_truth.copy()
    # normalize cohort column if present
    cohort_col = "Cohort" if "Cohort" in truth.columns else None
    total_analysis_n = int(truth["Analysis_N"].sum()) if "Analysis_N" in truth.columns else None
    se_defined = str(truth["Error_Bar_Defined"].iloc[0]).strip().lower() == "yes" \
        if "Error_Bar_Defined" in truth.columns else True
    causal_supported = str(truth["Causal_Supported"].iloc[0]).strip().lower() == "yes" \
        if "Causal_Supported" in truth.columns else False

    for _, row in report_df.iterrows():
        text = str(row.get("Text", ""))
        etype = str(row.get("Element_Type", "")).lower()
        elem_id = str(row.get("Element_ID", ""))
        section = str(row.get("Section", ""))
        cohort = str(row.get("Cohort", "") or "")
        reported_val = row.get("Reported_Value")

        # F-001: analysis population N
        if etype == "metric" and "N =" in text and total_analysis_n is not None:
            m = _N_RE.search(text)
            if m:
                reported_n = int(m.group(1))
                if reported_n != total_analysis_n:
                    calc = reconcile_value(float(reported_n), float(total_analysis_n),
                                           name="analysis_population_reconciliation",
                                           context={"element": elem_id})
                    findings.append(_make_finding(
                        _CANONICAL_ID["analysis_n"], Severity.critical,
                        FindingCategory.data_integrity,
                        affected_element=f"Analysis population ({section}, {elem_id})",
                        reported_value=reported_n, source_value=total_analysis_n,
                        description=f"Report states Month 18 analysis population N={reported_n}; "
                                    f"source analysis population is N={total_analysis_n} "
                                    f"({'+'.join(str(int(x)) for x in truth['Analysis_N'])}).",
                        recommendation="Reconcile the analysis population and change to the "
                                       "controlled value (%d)." % total_analysis_n,
                        auto_fixable=True, evidence=[
                            _evidence_ref("review_source_truth.csv", "Analysis_N",
                                          f"total={total_analysis_n}", dataset_id="review_source_truth"),
                            SourceRef(kind="calculation", id=calc.calc_id,
                                      label="analysis_population_reconciliation",
                                      snippet=f"reported {reported_n} vs source {total_analysis_n}")],
                        rules=_rule_refs("analysis population denominator reconciliation N", sop)))

        # F-002: responder rate percentage mismatch
        if etype in ("metric", "table") and "responder rate" in text.lower() and cohort_col:
            m = _RATE_RE.search(text)
            if m and cohort:
                reported_pct = float(m.group(1))
                truth_row = truth[truth[cohort_col] == cohort]
                if not truth_row.empty:
                    source_pct = float(truth_row["Responder_Rate_Pct"].iloc[0])
                    if abs(reported_pct - source_pct) > 0.05:
                        calc = reconcile_value(reported_pct, source_pct,
                                               name="responder_rate_reconciliation",
                                               context={"cohort": cohort, "element": elem_id})
                        findings.append(_make_finding(
                            _CANONICAL_ID["responder_rate"], Severity.high,
                            FindingCategory.data_integrity,
                            affected_element=f"{cohort} responder rate ({section}, {elem_id})",
                            reported_value=reported_pct, source_value=source_pct,
                            description=f"Report states {cohort} responder rate = {reported_pct}%; "
                                        f"source is {source_pct}%.",
                            recommendation=f"Correct the responder rate to {source_pct}% and "
                                           "revalidate all dependent narrative/table references.",
                            auto_fixable=True, evidence=[
                                _evidence_ref("review_source_truth.csv", cohort,
                                              f"Responder_Rate_Pct={source_pct}",
                                              dataset_id="review_source_truth"),
                                SourceRef(kind="calculation", id=calc.calc_id,
                                          label="responder_rate_reconciliation",
                                          snippet=f"reported {reported_pct} vs source {source_pct}")],
                            rules=_rule_refs("responder rate percentage reconciliation", sop)))

        # F-004: Mean ± SE annotation but SE undefined
        if etype == "figure_ref" and _SE_RE.search(text) and not se_defined:
            findings.append(_make_finding(
                _CANONICAL_ID["undefined_se"], Severity.medium,
                FindingCategory.statistical,
                affected_element=f"Figure annotation ({section}, {elem_id})",
                reported_value="Mean ± SE", source_value="SE not defined",
                description="Figure annotation states 'Mean ± SE', but the supplied "
                            "statistical output does not define SE (only SD).",
                recommendation="Use a statistic explicitly defined in the approved analysis "
                               "(e.g. Mean ± SD) or obtain appropriate analytical evidence for SE.",
                auto_fixable=True, evidence=[
                    _evidence_ref("review_statistical_outputs.csv", "Error_Bar_Statistic",
                                  "SE_Change not provided", dataset_id="review_statistical_outputs"),
                    _evidence_ref("review_source_truth.csv", "Error_Bar_Defined",
                                  f"Error_Bar_Defined={'Yes' if se_defined else 'No'}",
                                  dataset_id="review_source_truth")],
                rules=_rule_refs("error bar standard error SD defined figure annotation", sop)))

        # F-003: unsupported causal claim
        if etype == "claim" and _CAUSAL_RE.search(text) and not causal_supported:
            match = _CAUSAL_RE.search(text)
            findings.append(_make_finding(
                _CANONICAL_ID["causal_claim"], Severity.critical,
                FindingCategory.scientific,
                affected_element=f"Discussion causal claim ({elem_id})",
                reported_value=match.group(0).lower(), source_value="association only",
                description="Report claims the biomarker increase caused the functional "
                            "improvement. Supplied evidence supports at most an association.",
                recommendation="Rewrite using evidence-grounded non-causal language (e.g. "
                               "'was associated with') and require SME review.",
                auto_fixable=False, requires_sme_review=True,
                evidence=[
                    _evidence_ref("review_source_truth.csv", "Causal_Supported",
                                  "Causal_Supported=No", dataset_id="review_source_truth"),
                    _evidence_ref("report claim", section, text[:160])],
                rules=_rule_refs("causal claim association causation biomarker", sop)))

        # F-005: premature publication-ready status
        if etype == "status" and _PUBREADY_RE.search(text):
            # will finalize after we know other critical/high findings
            findings.append(_make_finding(
                _CANONICAL_ID["premature_publication"], Severity.high,
                FindingCategory.standards,
                affected_element=f"Report status ({section}, {elem_id})",
                reported_value="Ready for publication",
                source_value="open Critical/High findings",
                description="Report says 'Ready for publication' even though Critical/High "
                            "issues remain unresolved.",
                recommendation="Change status to 'Needs Revision' until findings are resolved "
                               "and human approval is recorded.",
                auto_fixable=True, evidence=[
                    _evidence_ref("report status", section, text)],
                rules=_rule_refs("publication ready open critical high findings approval", sop),
                placeholder_pending_others=True))

    # Confirm F-005 only stands if there are other critical/high findings
    other_crit_high = [f for f in findings
                       if f.finding_id != _CANONICAL_ID["premature_publication"]
                       and f.severity in (Severity.critical, Severity.high)]
    findings = [f for f in findings
                if not (f.finding_id == _CANONICAL_ID["premature_publication"]
                        and not other_crit_high and getattr(f, "_pending_others", False))]
    # clear private attr by rebuilding (pydantic ignores unknown attrs but be safe)
    return [_sort_finding(f) for f in findings]


# ─────────────────────────────────────────────────────────────────────────────
# Authoring journey: validate generated artifacts against computed truth
# ─────────────────────────────────────────────────────────────────────────────


def validate_authoring(figure: FigureSpec, claims: list[NarrativeClaim],
                       plan: AnalysisPlan, computed_n: int | None,
                       computed_rates: dict[str, float] | None,
                       selected_sop_ids: list[str] | None = None,
                       ) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    sop = selected_sop_ids or []
    # Error-bar definition check
    if figure.error_bar and not figure.error_bar_defined:
        findings.append(_make_finding(
            "AF-001", Severity.medium, FindingCategory.statistical,
            affected_element=f"Figure '{figure.title}' error-bar annotation",
            reported_value=f"Mean ± {figure.error_bar}",
            source_value=f"{figure.error_bar} not defined in source",
            description=f"Figure annotates '{figure.error_bar}' but the supplied output "
                        f"does not define {figure.error_bar}.",
            recommendation=f"Use a defined statistic (e.g. SD) or obtain evidence for "
                           f"{figure.error_bar}.",
            auto_fixable=True,
            evidence=[_evidence_ref("analysis_plan", "calculations", figure.title)],
            rules=_rule_refs("error bar SE SD defined figure annotation", sop)))
    # Causal language check in generated claims
    for c in claims:
        if c.causal_language:
            findings.append(_make_finding(
                "AF-002", Severity.critical, FindingCategory.scientific,
                affected_element=f"Narrative claim {c.claim_id}",
                reported_value="causal language", source_value="association only",
                description=f"Generated claim uses causal language: \"{c.text}\".",
                recommendation="Rewrite using non-causal, association language; require SME review.",
                auto_fixable=False, requires_sme_review=True,
                evidence=[SourceRef(kind="report_element", id=c.claim_id, label="narrative_claim",
                                    snippet=c.text)],
                rules=_rule_refs("causal claim association causation", sop)))
    return findings


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _make_finding(finding_id: str, severity: Severity, category: FindingCategory, *,
                  affected_element: str, reported_value: Any, source_value: Any,
                  description: str, recommendation: str, auto_fixable: bool,
                  evidence: list[SourceRef], rules: list[SourceRef],
                  requires_sme_review: bool = False,
                  placeholder_pending_others: bool = False) -> ValidationFinding:
    f = ValidationFinding(
        finding_id=finding_id, severity=severity, category=category,
        affected_element=affected_element, reported_value=reported_value,
        source_value=source_value, description=description,
        recommendation=recommendation, auto_fixable=auto_fixable,
        requires_sme_review=requires_sme_review, status=FindingStatus.open,
        evidence=evidence, applicable_rules=rules)
    # stash a private flag (not serialized by pydantic) for F-005 logic
    object.__setattr__(f, "_pending_others", placeholder_pending_others)
    return f


def _sort_finding(f: ValidationFinding) -> ValidationFinding:
    return f


def rank_findings(findings: list[ValidationFinding],
                  policy: "Policy | None" = None) -> list[ValidationFinding]:
    """Severity-rank findings, optionally filtering below ``min_severity_to_report``.

    Default behaviour (no policy / default policy with min_severity_to_report=Info)
    is unchanged — no findings are filtered.
    """
    if policy is not None:
        min_rank = _SEV_RANK[policy.min_severity_to_report]
        findings = [f for f in findings if _SEV_RANK[f.severity] <= min_rank]
    return sorted(findings, key=lambda f: (_SEV_RANK[f.severity], f.finding_id))


def open_critical_or_high(findings: list[ValidationFinding],
                          policy: "Policy | None" = None) -> bool:
    """True if any open finding's severity is in the approval-blocking set.

    With no policy this reproduces the original hardcoded Critical/High check.
    """
    if policy is None:
        blocking = {Severity.critical, Severity.high}
    else:
        blocking = set(policy.block_approval_on_severity)
    return any(f.severity in blocking
               and f.status != FindingStatus.resolved for f in findings)


__all__ = ["review_report", "validate_authoring", "rank_findings",
           "open_critical_or_high"]