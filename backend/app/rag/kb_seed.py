"""Synthetic Knowledge Base seed.

All documents are fabricated for the PoC and are clearly labelled as
synthetic/illustrative within their content. They are NOT real SOPs, standards
or research articles and must not be treated as authoritative guidance.

Each document carries full metadata (document_id, type, version,
effective_date, status, scope, tags, sections) and is chunked by section for
metadata-aware retrieval.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class KBSection:
    heading: str
    body: str


@dataclass
class KBDocument:
    document_id: str
    title: str
    document_type: str
    version: str
    effective_date: str
    status: str
    scope: str
    tags: list[str]
    abstract: str
    sections: list[KBSection] = field(default_factory=list)
    is_synthetic: bool = True

    def full_text(self) -> str:
        parts = [self.title, self.abstract]
        for s in self.sections:
            parts.append(f"{s.heading}\n{s.body}")
        return "\n\n".join(parts)


_SYNTH_NOTE = ("[Synthetic / illustrative PoC document — not a real SOP, standard "
               "or research article. Do not use as authoritative guidance.]")


DOCUMENTS: list[KBDocument] = [

    KBDocument(
        document_id="SOP-001",
        title="Clinical Figure Authoring SOP (Synthetic)",
        document_type="SOP",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Authoring of clinical figures from study data",
        tags=["figure", "authoring", "visualization", "clinical"],
        abstract=("Defines the controlled process for authoring clinical figures from "
                  "validated analytical objects. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Purpose",
                      "Ensure every clinical figure is generated from a validated analytical "
                      "object using deterministic rendering, with full provenance to source "
                      "data and applicable rules."),
            KBSection("2. No-assumption rule",
                      "Before rendering, the authoring agent must confirm study identifier, "
                      "analysis population, endpoint definition, endpoint unit, timepoints, "
                      "treatment groups/cohorts, statistical method and applicable SOPs. "
                      "Missing or ambiguous information must trigger a clarification question."),
            KBSection("3. Evidence-first generation",
                      "Never generate a figure directly from raw data via an LLM. Use: data -> "
                      "validated analytical object -> structured insight -> figure specification "
                      "-> deterministic rendering. The LLM must not compute material numbers."),
            KBSection("4. Figure specification",
                      "A FigureSpec must record title, chart type, axis fields and labels, "
                      "units, grouping, error-bar definition and the source calculation IDs. "
                      "Error bars must reference a statistic that is explicitly defined in the "
                      "approved analysis or supplied statistical output."),
            KBSection("5. Caption and narrative",
                      "Captions and narratives must be evidence-grounded. Each material claim "
                      "must link to source data and/or calculation provenance and applicable "
                      "rules. Causal language is prohibited unless supported by a confirmatory "
                      "causal analysis; observational evidence supports association only."),
        ]),

    KBDocument(
        document_id="SOP-002",
        title="Report Review and Traceability SOP (Synthetic)",
        document_type="SOP",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Independent review of scientific reports",
        tags=["review", "traceability", "assurance", "audit"],
        abstract=("Defines independent assurance and traceability requirements for scientific "
                  "reports. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Independent validation",
                      "The agent that authors content must not be the only agent that validates "
                      "it. The assurance agent independently compares report values against "
                      "source data and analysis outputs."),
            KBSection("2. Data integrity checks",
                      "Reconcile analysis population N, denominators, percentages, means and "
                      "medians against source. Reported N must equal the controlled analysis "
                      "population. Percentages must recompute as numerator/denominator*100 "
                      "within tolerance."),
            KBSection("3. Statistical checks",
                      "Reconcile p-values and confidence intervals where supplied. Verify the "
                      "definition of error bars (SD/SE/CI). If a statistic such as SE is not "
                      "defined in the approved analysis or supplied output, it must not be "
                      "asserted in a figure annotation."),
            KBSection("4. Scientific claim checks",
                      "Claims must map to evidence. Unsupported causal language (caused, led to, "
                      "due to, resulted in) must be flagged as Critical when the evidence "
                      "supports association only. Exploratory findings must not be presented as "
                      "confirmatory."),
            KBSection("5. Traceability",
                      "Every material number, claim and figure must trace: report element -> "
                      "source data/analysis -> applicable rule -> recommendation -> user "
                      "approval. All steps are recorded as audit events."),
        ]),

    KBDocument(
        document_id="SOP-003",
        title="Statistical Graphic Selection Guidance (Synthetic)",
        document_type="Standard",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Selection of appropriate chart types",
        tags=["visualization", "statistics", "graphic", "selection"],
        abstract=("Guidance for matching scientific questions and data types to appropriate "
                  "chart types. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Longitudinal response",
                      "For treatment response measured repeatedly over time across cohorts, a "
                      "line chart of mean change from baseline versus timepoint, with one "
                      "series per cohort and error bars, is appropriate. Baseline should be "
                      "anchored at zero change."),
            KBSection("2. Distribution comparison",
                      "For comparing a continuous endpoint distribution across independent "
                      "groups at a single timepoint, box plots or violin plots are preferred "
                      "over bar charts of means alone, because they expose spread and skew."),
            KBSection("3. Responder analysis",
                      "Responder rates across cohorts are best shown as a grouped bar chart "
                      "with the analysis N annotated per bar, so the denominator is visible."),
            KBSection("4. Association",
                      "For biomarker-versus-function relationships, a scatter plot with a "
                      "regression line and a clearly labelled association (not causation) note "
                      "is appropriate."),
            KBSection("5. Misleading encoding",
                      "Avoid truncated y-axes for magnitude comparisons, dual axes that imply "
                      "causation, and 3D charts. Annotate the error-bar definition on every "
                      "plot that shows them."),
        ]),

    KBDocument(
        document_id="SOP-004",
        title="Publication Readiness Standard (Synthetic)",
        document_type="Standard",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Criteria for publication-ready status",
        tags=["publication", "readiness", "governance", "approval"],
        abstract=("Defines criteria before any artifact may be marked publication ready. "
                  + _SYNTH_NOTE),
        sections=[
            KBSection("1. Human approval gate",
                      "No artifact may be marked Approved or Publication Ready without an "
                      "explicit human approval record. Publication-ready status is never "
                      "assigned automatically."),
            KBSection("2. Open findings",
                      "An artifact may not be marked Publication Ready while any Critical or "
                      "High finding remains unresolved. The status must be Needs Revision until "
                      "all Critical and High findings are Resolved and an approval is recorded."),
            KBSection("3. Required elements",
                      "Publication-ready figures must include a title, axis labels, units, a "
                      "legend, the analysis N, and a defined error-bar statistic. Narratives "
                      "must include a synthetic-data disclaimer for PoC content and cite "
                      "sources."),
            KBSection("4. Disclaimer and terminology",
                      "Reports must use consistent endpoint terminology and include a "
                      "disclaimer stating that PoC data and documents are synthetic and "
                      "illustrative and are not clinically or regulatorily validated."),
        ]),

    KBDocument(
        document_id="STD-005",
        title="Visual Design Standard (Synthetic)",
        document_type="Standard",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Visual integrity and accessibility of figures",
        tags=["visual", "design", "accessibility"],
        abstract=("Visual integrity and accessibility requirements for figures. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Labels and units",
                      "Every axis must have a human-readable label and a unit where the "
                      "variable is dimensional. The chart must have a descriptive title."),
            KBSection("2. Legend and scale",
                      "A legend is required when multiple series are shown. Y-axis scale must "
                      "be appropriate to the comparison; do not truncate to exaggerate "
                      "differences."),
            KBSection("3. Accessibility",
                      "Use colorblind-safe palettes and distinguish series by shape or line "
                      "style in addition to color. Provide text alternatives for key values."),
        ]),

    KBDocument(
        document_id="GUIDE-006",
        title="Scientific Data-to-Insight Guidance (Synthetic)",
        document_type="Guidance",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Translating data into evidence-grounded insight",
        tags=["insight", "narrative", "interpretation"],
        abstract=("How to translate analytical results into evidence-grounded narrative "
                  "without overclaiming. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Evidence-grounded claims",
                      "Each narrative claim must reference the supporting calculation or data "
                      "and state the population, timepoint and cohort. Distinguish descriptive "
                      "from inferential statements."),
            KBSection("2. Causation vs association",
                      "Observational or single-arm evidence supports association only. Use "
                      "phrases such as 'was associated with' rather than 'caused' or 'led to'. "
                      "Causal claims require a confirmatory causal design and SME review."),
            KBSection("3. Exploratory vs confirmatory",
                      "Label exploratory analyses as exploratory. Do not present descriptive "
                      "results as confirmatory efficacy conclusions."),
        ]),

    KBDocument(
        document_id="NOTE-007",
        title="Rare-Disease Context Note (Synthetic)",
        document_type="Context note",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Rare-disease trial reporting considerations",
        tags=["rare-disease", "context", "small-n"],
        abstract=("Considerations for reporting small rare-disease studies. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Small populations",
                      "Rare-disease studies often have small cohorts. Report the analysis N for "
                      "every estimate and avoid over-interpreting differences between small "
                      "groups."),
            KBSection("2. Descriptive emphasis",
                      "Prefer descriptive statistics with clearly defined variability. "
                      "Inferential claims require pre-specified methods and caution."),
        ]),

    KBDocument(
        document_id="ART-008",
        title="Longitudinal Functional Outcome in GNE Myopathy (Synthetic Research Article)",
        document_type="Research article",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Illustrative",
        scope="Longitudinal functional endpoint methodology",
        tags=["longitudinal", "functional", "endpoint", "research"],
        abstract=("Illustrative article on modelling longitudinal functional outcomes. "
                  + _SYNTH_NOTE),
        sections=[
            KBSection("1. Design",
                      "A synthetic substrate-replacement scenario with cohorts of differing "
                      "exposure measured at Baseline, Month 3, 6, 12 and 18 using a 0-100 "
                      "functional score."),
            KBSection("2. Analysis",
                      "Change from baseline was summarized descriptively by cohort and "
                      "timepoint. Responder analysis used a pre-specified threshold. No "
                      "confirmatory inferential claim was made."),
            KBSection("3. Interpretation",
                      "Observed cohort differences in mean change were described as "
                      "associations with exposure level. Causal attribution was not supported "
                      "by the design."),
        ]),

    KBDocument(
        document_id="ART-009",
        title="Biomarker and Functional Association (Synthetic Research Article)",
        document_type="Research article",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Illustrative",
        scope="Biomarker-function relationship",
        tags=["biomarker", "association", "research"],
        abstract=("Illustrative article on biomarker-function association. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Objective",
                      "To describe the association between a synthetic biomarker and functional "
                      "change in a synthetic cohort."),
            KBSection("2. Result",
                      "A positive correlation between biomarker change and functional change "
                      "was observed. The analysis was cross-sectional/observational and cannot "
                      "establish that the biomarker caused the functional improvement."),
            KBSection("3. Conclusion",
                      "The biomarker change is associated with functional change; causation "
                      "requires further controlled study. Reports must use non-causal language."),
        ]),

    KBDocument(
        document_id="ART-010",
        title="AI Quality-by-Design for Scientific Content (Synthetic Research Article)",
        document_type="Research article",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Illustrative",
        scope="Quality-by-design for AI-assisted scientific authoring",
        tags=["ai", "quality", "provenance", "assurance"],
        abstract=("Illustrative article on quality-by-design for AI-assisted scientific "
                  "content. " + _SYNTH_NOTE),
        sections=[
            KBSection("1. Principles",
                      "AI-assisted authoring should embed evidence-first generation, "
                      "independent validation, human governance and full provenance rather "
                      "than treating review as a final manual step."),
            KBSection("2. Deterministic analytics",
                      "Material numbers should be computed by deterministic analytical services "
                      "with recorded provenance; the language model should not perform the "
                      "arithmetic."),
            KBSection("3. Governance",
                      "Publication-ready status requires human approval and zero open "
                      "Critical/High findings."),
        ]),

    KBDocument(
        document_id="SOP-011",
        title="Cross-Content Consistency SOP (Synthetic)",
        document_type="SOP",
        version="DEMO-1.0",
        effective_date="2025-01-01",
        status="Effective",
        scope="Consistency across figures, tables and narrative",
        tags=["consistency", "cross-content", "assurance"],
        abstract=("Checks for consistency of repeated values across report elements. "
                  + _SYNTH_NOTE),
        sections=[
            KBSection("1. Repeated values",
                      "The same N, percentage, mean or endpoint definition appearing in a "
                      "figure, table and narrative must be identical across all elements."),
            KBSection("2. Figure vs table",
                      "Values shown in a figure must match the corresponding table values "
                      "exactly. Discrepancies are Cross-Content findings."),
        ]),
]


def all_documents() -> list[KBDocument]:
    return list(DOCUMENTS)


def get_document(document_id: str) -> KBDocument | None:
    for d in DOCUMENTS:
        if d.document_id == document_id:
            return d
    return None


__all__ = ["KBDocument", "KBSection", "DOCUMENTS", "all_documents", "get_document"]