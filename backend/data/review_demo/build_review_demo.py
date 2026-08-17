"""Generate the GraphGenie Review Demo package deterministically from the
real authoring source CSVs, then inject the five controlled defects (F-001..F-005)
exactly as specified in the master prompt.

Run:  python data/review_demo/build_review_demo.py
Inputs: the synthetic authoring dataset in the repo root (../.. from backend).
Outputs: review_source_truth.csv, review_statistical_outputs.csv,
         manually_prepared_report_content.csv, selected_review_requirements.csv,
         expected_graphgenie_findings.csv,
         manually_prepared_report_content_corrected.csv

All content is SYNTHETIC / ILLUSTRATIVE.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]            # .../S (contains the authoring CSVs)
OUT = HERE

SYNTH = "Synthetic / illustrative — not real clinical data."


def _write_csv(name: str, rows: list[dict], columns: list[str]) -> None:
    path = OUT / name
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})
    print("wrote", path.name, len(rows), "rows")


def main() -> None:
    demo = pd.read_csv(REPO_ROOT / "statistical_outputs.csv")
    demo = demo[demo["Visit_Name"] == "Month 18"].copy()
    demo = demo.sort_values("Cohort").reset_index(drop=True)

    enrolled_n = int(pd.read_csv(REPO_ROOT / "demographics.csv").shape[0])
    analysis_total = int(demo["Analysis_N"].sum())

    # --- review_source_truth.csv -------------------------------------------
    truth_cols = ["Study_ID", "Visit_Name", "Cohort", "Enrolled_N", "Analysis_N",
                  "Mean_Change", "SD_Change", "SE_Change", "Responder_Rate_Pct",
                  "Responders", "Endpoint_Name", "Error_Bar_Defined",
                  "Causal_Supported", "Interpretation"]
    truth_rows: list[dict] = []
    for _, r in demo.iterrows():
        truth_rows.append({
            "Study_ID": r["Study_ID"], "Visit_Name": r["Visit_Name"],
            "Cohort": r["Cohort"], "Enrolled_N": enrolled_n,
            "Analysis_N": int(r["Analysis_N"]),
            "Mean_Change": r["Mean_Change"], "SD_Change": r["SD_Change"],
            "SE_Change": "",                          # SE intentionally NOT defined in source
            "Responder_Rate_Pct": r["Responder_Rate_Pct"],
            "Responders": round(int(r["Analysis_N"]) * float(r["Responder_Rate_Pct"]) / 100),
            "Endpoint_Name": r["Endpoint_Name"],
            "Error_Bar_Defined": "No",                # only SD supplied, not SE
            "Causal_Supported": "No",                 # association only
            "Interpretation": "Descriptive; association only; no inferential/causal claim",
        })
    _write_csv("review_source_truth.csv", truth_rows, truth_cols)

    # --- review_statistical_outputs.csv ------------------------------------
    stat_cols = ["Study_ID", "Visit_Name", "Cohort", "Analysis_N", "Mean_Change",
                 "SD_Change", "SE_Change", "Error_Bar_Statistic",
                 "Responder_Rate_Pct", "Responders", "Endpoint_Name",
                 "Interpretation_Note", "Data_Status"]
    stat_rows = []
    for _, r in demo.iterrows():
        stat_rows.append({
            "Study_ID": r["Study_ID"], "Visit_Name": r["Visit_Name"],
            "Cohort": r["Cohort"], "Analysis_N": int(r["Analysis_N"]),
            "Mean_Change": r["Mean_Change"], "SD_Change": r["SD_Change"],
            "SE_Change": "", "Error_Bar_Statistic": "SD (SE not provided)",
            "Responder_Rate_Pct": r["Responder_Rate_Pct"],
            "Responders": round(int(r["Analysis_N"]) * float(r["Responder_Rate_Pct"]) / 100),
            "Endpoint_Name": r["Endpoint_Name"],
            "Interpretation_Note": r["Interpretation_Note"],
            "Data_Status": SYNTH,
        })
    _write_csv("review_statistical_outputs.csv", stat_rows, stat_cols)

    # --- manually_prepared_report_content.csv (with SEEDED DEFECTS) --------
    # Defects injected:
    #  F-001 (Critical): reports Analysis population N=120 (truth=117)
    #  F-002 (High):     reports Cohort C responder rate = 28.4% (truth=18.4%)
    #  F-003 (Critical): causal claim "biomarker caused functional improvement"
    #  F-004 (Medium):   figure annotation "Mean ± SE" but SE undefined in source
    #  F-005 (High):     status "Ready for publication" while critical/high open
    report_cols = ["Element_ID", "Section", "Element_Type", "Text",
                   "Reported_Value", "Cohort", "Visit", "Defect_ID"]
    report_rows = [
        {"Element_ID": "R-001", "Section": "Title", "Element_Type": "title",
         "Text": "UX016 GNE Myopathy — Month 18 Functional Response (Synthetic Report)",
         "Reported_Value": "", "Cohort": "", "Visit": "", "Defect_ID": ""},
        {"Element_ID": "R-002", "Section": "Methods", "Element_Type": "metric",
         "Text": "Analysis population (Month 18): N = 120",
         "Reported_Value": "120", "Cohort": "", "Visit": "Month 18", "Defect_ID": "F-001"},
        {"Element_ID": "R-003", "Section": "Results", "Element_Type": "table",
         "Text": "Cohort A: mean change 1.01 (SD 2.2), responder rate 2.5%",
         "Reported_Value": "2.5", "Cohort": "Cohort A", "Visit": "Month 18", "Defect_ID": ""},
        {"Element_ID": "R-004", "Section": "Results", "Element_Type": "table",
         "Text": "Cohort B: mean change 1.69 (SD 1.59), responder rate 5.1%",
         "Reported_Value": "5.1", "Cohort": "Cohort B", "Visit": "Month 18", "Defect_ID": ""},
        {"Element_ID": "R-005", "Section": "Results", "Element_Type": "table",
         "Text": "Cohort C: mean change 3.18 (SD 1.91), responder rate 28.4%",
         "Reported_Value": "28.4", "Cohort": "Cohort C", "Visit": "Month 18", "Defect_ID": "F-002"},
        {"Element_ID": "R-006", "Section": "Figures", "Element_Type": "figure_ref",
         "Text": "Figure 1: Mean change from baseline by cohort over time (Mean ± SE)",
         "Reported_Value": "Mean ± SE", "Cohort": "", "Visit": "", "Defect_ID": "F-004"},
        {"Element_ID": "R-007", "Section": "Discussion", "Element_Type": "claim",
         "Text": "The increase in the synthetic biomarker caused the observed functional improvement.",
         "Reported_Value": "", "Cohort": "", "Visit": "", "Defect_ID": "F-003"},
        {"Element_ID": "R-008", "Section": "Discussion", "Element_Type": "claim",
         "Text": "Cohort C showed the largest mean change from baseline at Month 18.",
         "Reported_Value": "", "Cohort": "Cohort C", "Visit": "Month 18", "Defect_ID": ""},
        {"Element_ID": "R-009", "Section": "Status", "Element_Type": "status",
         "Text": "Ready for publication",
         "Reported_Value": "Ready for publication", "Cohort": "", "Visit": "", "Defect_ID": "F-005"},
        {"Element_ID": "R-010", "Section": "Disclaimer", "Element_Type": "disclaimer",
         "Text": "Synthetic / illustrative PoC content. Not clinically or regulatorily validated.",
         "Reported_Value": "", "Cohort": "", "Visit": "", "Defect_ID": ""},
    ]
    _write_csv("manually_prepared_report_content.csv", report_rows, report_cols)

    # --- selected_review_requirements.csv ----------------------------------
    req_cols = ["Document_ID", "Title", "Document_Type", "Reason_Selected"]
    req_rows = [
        {"Document_ID": "SOP-001", "Title": "Clinical Figure Authoring SOP (Synthetic)",
         "Document_Type": "SOP", "Reason_Selected": "Figure specification & error-bar rules"},
        {"Document_ID": "SOP-002", "Title": "Report Review and Traceability SOP (Synthetic)",
         "Document_Type": "SOP", "Reason_Selected": "Independent assurance & data integrity"},
        {"Document_ID": "SOP-003", "Title": "Statistical Graphic Selection Guidance (Synthetic)",
         "Document_Type": "Standard", "Reason_Selected": "Chart type & misleading encoding"},
        {"Document_ID": "SOP-004", "Title": "Publication Readiness Standard (Synthetic)",
         "Document_Type": "Standard", "Reason_Selected": "Publication-ready criteria & open findings"},
        {"Document_ID": "STD-005", "Title": "Visual Design Standard (Synthetic)",
         "Document_Type": "Standard", "Reason_Selected": "Labels, units, legend, accessibility"},
        {"Document_ID": "GUIDE-006", "Title": "Scientific Data-to-Insight Guidance (Synthetic)",
         "Document_Type": "Guidance", "Reason_Selected": "Causal vs association language"},
        {"Document_ID": "SOP-011", "Title": "Cross-Content Consistency SOP (Synthetic)",
         "Document_Type": "SOP", "Reason_Selected": "Figure vs table vs narrative consistency"},
    ]
    _write_csv("selected_review_requirements.csv", req_rows, req_cols)

    # --- expected_graphgenie_findings.csv ----------------------------------
    exp_cols = ["Finding_ID", "Severity", "Category", "Affected_Element",
                "Reported_Value", "Source_Value", "Description", "Recommendation",
                "Auto_Fixable", "Requires_SME_Review", "Applicable_Rules"]
    exp_rows = [
        {"Finding_ID": "F-001", "Severity": "Critical", "Category": "Data Integrity",
         "Affected_Element": "Analysis population (Methods, R-002)",
         "Reported_Value": "120", "Source_Value": str(analysis_total),
         "Description": "Report states Month 18 analysis population N=120; source analysis population is N=%d (40+39+38)." % analysis_total,
         "Recommendation": "Reconcile the analysis population and change to the controlled value (117).",
         "Auto_Fixable": "Yes", "Requires_SME_Review": "No",
         "Applicable_Rules": "SOP-002 §2; SOP-004 §2"},
        {"Finding_ID": "F-002", "Severity": "High", "Category": "Data Integrity",
         "Affected_Element": "Cohort C responder rate (Results, R-005)",
         "Reported_Value": "28.4", "Source_Value": "18.4",
         "Description": "Report states Cohort C responder rate = 28.4%; source is 18.4%.",
         "Recommendation": "Correct the responder rate to 18.4% and revalidate all dependent narrative/table references.",
         "Auto_Fixable": "Yes", "Requires_SME_Review": "No",
         "Applicable_Rules": "SOP-002 §2; SOP-011 §1"},
        {"Finding_ID": "F-003", "Severity": "Critical", "Category": "Scientific",
         "Affected_Element": "Discussion causal claim (R-007)",
         "Reported_Value": "caused", "Source_Value": "association only",
         "Description": "Report claims the biomarker increase caused the functional improvement. Supplied evidence supports at most an association.",
         "Recommendation": "Rewrite using evidence-grounded non-causal language (e.g. 'was associated with') and require SME review.",
         "Auto_Fixable": "No", "Requires_SME_Review": "Yes",
         "Applicable_Rules": "GUIDE-006 §2; SOP-001 §5; ART-009 §3"},
        {"Finding_ID": "F-004", "Severity": "Medium", "Category": "Statistical",
         "Affected_Element": "Figure 1 annotation (Figures, R-006)",
         "Reported_Value": "Mean ± SE", "Source_Value": "SE not defined",
         "Description": "Figure annotation states 'Mean ± SE', but the supplied statistical output does not define SE (only SD).",
         "Recommendation": "Use a statistic explicitly defined in the approved analysis (e.g. Mean ± SD) or obtain appropriate analytical evidence for SE.",
         "Auto_Fixable": "Yes", "Requires_SME_Review": "No",
         "Applicable_Rules": "SOP-002 §3; SOP-001 §4"},
        {"Finding_ID": "F-005", "Severity": "High", "Category": "Standards",
         "Affected_Element": "Report status (Status, R-009)",
         "Reported_Value": "Ready for publication", "Source_Value": "open Critical/High findings",
         "Description": "Report says 'Ready for publication' even though Critical/High issues remain unresolved.",
         "Recommendation": "Change status to 'Needs Revision' until findings are resolved and human approval is recorded.",
         "Auto_Fixable": "Yes", "Requires_SME_Review": "No",
         "Applicable_Rules": "SOP-004 §1; SOP-004 §2"},
    ]
    _write_csv("expected_graphgenie_findings.csv", exp_rows, exp_cols)

    # --- manually_prepared_report_content_corrected.csv --------------------
    corrected = [dict(r) for r in report_rows]
    fixes = {
        "R-002": ("Analysis population (Month 18): N = %d" % analysis_total, str(analysis_total), ""),
        "R-005": ("Cohort C: mean change 3.18 (SD 1.91), responder rate 18.4%", "18.4", ""),
        "R-006": ("Figure 1: Mean change from baseline by cohort over time (Mean ± SD; SE not defined in source)",
                  "Mean ± SD", ""),
        "R-007": ("The increase in the synthetic biomarker was associated with the observed functional improvement (association only; SME review required).",
                  "", ""),
        "R-009": ("Needs Revision", "Needs Revision", ""),
    }
    for row in corrected:
        if row["Element_ID"] in fixes:
            text, val, defect = fixes[row["Element_ID"]]
            row["Text"] = text
            row["Reported_Value"] = val
            row["Defect_ID"] = defect  # cleared once resolved
    _write_csv("manually_prepared_report_content_corrected.csv", corrected, report_cols)

    print("\nReview demo package generated. Analysis N truth =", analysis_total,
          "| Enrolled =", enrolled_n)


if __name__ == "__main__":
    sys.exit(main())