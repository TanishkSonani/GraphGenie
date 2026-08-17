"""Executive end-to-end demo via the HTTP API (no test framework — runnable script).

Exercises both journeys against a live backend on http://localhost:8000:
  Authoring: create study -> load demo -> answer clarifications -> select SOPs
             -> request figure -> independent assurance (clean) -> approve.
  Review:     create review -> load demo -> select SOPs -> run review (5 findings)
             -> approve blocked -> remediate (4 auto + F-003 SME) -> approve.
Prints a compact pass/fail report against the acceptance expectations.
"""
import json
import os
import sys
import urllib.request

# Port-configurable so the demo can run against a backend on any port
# (GRAPHGENIE_DEMO_PORT); defaults to 8000 for normal use.
BASE = f"http://localhost:{os.environ.get('GRAPHGENIE_DEMO_PORT', '8000')}/api"


def call(path, method="GET", body=None):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def check(label, cond, detail=""):
    mark = "PASS" if cond else "FAIL"
    print(f"  [{mark}] {label}" + (f"  ({detail})" if detail and not cond else ""))
    return cond


def authoring():
    print("\n=== Journey 1: AUTHORING ===")
    r = call("/studies", "POST", {"journey": "author",
            "study_title": "UX016 Longitudinal Response Figure"})
    rid = r["run_id"]
    check("study created (author)", r["journey"] == "author")

    r = call(f"/studies/{rid}/load-authoring-demo", "POST", {})
    ok = check("demo loaded: >=10 data profiles", len(r["data_profiles"]) >= 10,
               str(len(r["data_profiles"])))
    check("No-Assumption: 3 clarifications emitted",
          len(r["task_context"]["pending_clarifications"]) == 3,
          str(len(r["task_context"]["pending_clarifications"])))
    check("population NOT assumed (unconfirmed)",
          r["study_context"]["population_confirmed"] is False)

    r = call(f"/studies/{rid}/clarifications", "POST", {
        "answers": {"q_population": "Month-18 analysis set (N=117)",
                    "q_endpoint": "Synthetic Functional Change Endpoint",
                    "q_method": "Descriptive (mean ± SD, no inferential claim)"}})
    check("analysis N confirmed = 117",
          r["study_context"]["analysis_population_n"] == 117,
          str(r["study_context"]["analysis_population_n"]))
    check("SOPs require user selection (not auto-chosen)",
          r["evidence"]["needs_user_selection"] is True)

    r = call(f"/studies/{rid}/sops", "POST", {"sop_ids": ["SOP-001", "STD-005", "GUIDE-006"]})
    check("SOPs selected by user", set(r["task_context"]["selected_sop_ids"]) ==
          {"SOP-001", "STD-005", "GUIDE-006"})

    r = call(f"/studies/{rid}/run", "POST", {})
    check("figure authored (1 figure)", len(r["figures"]) == 1, str(len(r["figures"])))
    check("analysis plan has deterministic calcs",
          len(r["analysis_plan"]["calculations"]) > 0,
          str(len(r["analysis_plan"]["calculations"])))
    check("narrative sections authored", len(r["sections"]) >= 1, str(len(r["sections"])))
    check("independent assurance PASSED (0 findings)",
          len(r["findings"]) == 0, str([f["finding_id"] for f in r["findings"]]))

    r = call(f"/studies/{rid}/approve", "POST", {"decision": "approved", "reviewer": "sme@demo"})
    check("human approval -> Approved / Publication Ready",
          r["state"] == "Approved" and r["completed"] is True, r["state"])
    check("approval provenance recorded", len(r["approvals"]) >= 1
          and r["approvals"][-1]["is_publication_ready"] is True)
    return ok


def review():
    print("\n=== Journey 2: REVIEW / ASSURANCE ===")
    r = call("/studies", "POST", {"journey": "review"})
    rid = r["run_id"]
    check("review workspace created", r["journey"] == "review")

    r = call(f"/studies/{rid}/load-review-demo", "POST", {})
    check("review demo loaded (3 inputs)",
          [p["dataset_name"] for p in r["data_profiles"]] ==
          ["manually_prepared_report", "review_source_truth", "review_statistical_outputs"])
    check("SOP candidates surfaced, user must select",
          r["evidence"]["needs_user_selection"] is True)

    r = call(f"/studies/{rid}/sops", "POST", {"sop_ids": ["SOP-001", "SOP-002", "STD-005"]})
    r = call(f"/studies/{rid}/run", "POST", {})
    ids = {f["finding_id"] for f in r["findings"]}
    check("all 5 seeded defects detected generically",
          ids == {"F-001", "F-002", "F-003", "F-004", "F-005"}, str(ids))
    check("findings severity-ranked with evidence",
          all(f["evidence"] for f in r["findings"]))
    auto = {f["finding_id"] for f in r["findings"] if f["auto_fixable"]}
    sme = {f["finding_id"] for f in r["findings"] if f["requires_sme_review"]}
    check("F-003 flagged requires_sme_review (not auto-fixable)",
          sme == {"F-003"} and "F-003" not in auto, f"auto={auto} sme={sme}")

    # approval must be blocked while open Critical/High remain
    r = call(f"/studies/{rid}/approve", "POST", {"decision": "approved", "reviewer": "qa@demo"})
    check("approval BLOCKED with open Critical/High -> Needs Revision",
          r["state"] == "Needs Revision" and r["approvals"][-1]["is_publication_ready"] is False,
          r["state"])

    # remediate: auto-fix 4 + SME sign-off on F-003
    r = call(f"/studies/{rid}/remediation", "POST",
             {"finding_ids": ["F-001", "F-002", "F-003", "F-004", "F-005"]})
    f003 = next(f for f in r["findings"] if f["finding_id"] == "F-003")
    check("F-003 resolved via SME sign-off (provenance preserved)",
          f003["status"] == "Resolved" and "SME" in (f003["resolution_note"] or ""),
          f003.get("resolution_note"))
    check("revalidation did not resurrect resolved findings",
          all(f["status"] == "Resolved" for f in r["findings"]),
          str([(f["finding_id"], f["status"]) for f in r["findings"]]))

    r = call(f"/studies/{rid}/approve", "POST", {"decision": "approved", "reviewer": "sme@demo"})
    check("final approval -> Approved / Publication Ready",
          r["state"] == "Approved" and r["completed"] is True, r["state"])
    check("audit trail captured across agents",
          len(r["audit"]) >= 8, str(len(r["audit"])))
    return r["state"] == "Approved"


if __name__ == "__main__":
    try:
        a = authoring()
    except Exception as e:
        print("  AUTHORING ERROR:", e); a = False
    try:
        rv = review()
    except Exception as e:
        print("  REVIEW ERROR:", e); rv = False
    print("\n=== SUMMARY ===")
    print(f"  Authoring: {'OK' if a else 'FAILED'}")
    print(f"  Review:    {'OK' if rv else 'FAILED'}")
    sys.exit(0 if (a and rv) else 1)