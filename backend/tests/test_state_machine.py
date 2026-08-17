"""End-to-end state-machine tests for both journeys.

Authoring: intake → demo data → clarifications → SOP selection → figure →
independent assurance (clean) → recommendation → human approval.

Review: intake → demo report → SOP selection → assurance (5 findings) →
remediation (auto-fix 4, SME sign-off F-003) → approval gate (blocked until
open Critical/High cleared, then Approved / Publication Ready).

Verifies the master-prompt governance principles: No-Assumption (clarifications
emitted, SOPs require user selection), independent validation, human approval
gate, provenance/audit, and that approval is never auto-granted.
"""
from app.agents.state_machine import WorkflowEngine
from app.schemas.contracts import FindingStatus, WorkflowState


def _answers_for_authoring(run):
    """Pick the option matching the 'Month-18 analysis set (N=117)' etc."""
    by_id = {c.question_id: c for c in run.task_context.pending_clarifications}
    return {
        "q_population": "Month-18 analysis set (N=117)",
        "q_endpoint": "Synthetic Functional Change Endpoint",
        "q_method": "Descriptive (mean ± SD, no inferential claim)",
    }


# ── Authoring journey ─────────────────────────────────────────────────────────

def test_authoring_full_flow_approves():
    eng = WorkflowEngine()
    run = eng.start_authoring()
    assert run.journey == "author"

    run = eng.load_authoring_demo(run.run_id)
    assert len(run.data_profiles) >= 10
    # No-Assumption: clarifications emitted before any figure
    assert len(run.task_context.pending_clarifications) == 3
    assert run.study_context.population_confirmed is False

    run = eng.answer_clarifications(run.run_id, _answers_for_authoring(run))
    assert run.study_context.population_confirmed is True
    assert run.study_context.analysis_population_n == 117
    assert run.task_context.pending_clarifications == []
    # SOPs must be user-selected — candidates surfaced but not auto-chosen
    assert run.evidence.needs_user_selection is True
    assert run.task_context.selected_sop_ids == []

    run = eng.select_sops(run.run_id, ["SOP-001", "STD-005", "GUIDE-006"])
    assert run.evidence.needs_user_selection is False
    assert set(run.task_context.selected_sop_ids) == {"SOP-001", "STD-005", "GUIDE-006"}

    run = eng.request_figure(run.run_id)
    assert len(run.figures) == 1
    assert run.analysis_plan is not None
    assert run.analysis_plan.calculations  # deterministic calcs with provenance
    assert len(run.sections) >= 1
    # independent assurance ran (same agent must not be only validator)
    assert run.findings is not None
    # deterministically authored clean figure → assurance passes
    assert run.findings == [], [f.finding_id for f in run.findings]

    # human approval gate — publication ready only on explicit approval
    assert run.completed is False
    run = eng.approve(run.run_id, "approved", "sme@demo")
    assert run.state == WorkflowState.approved
    assert run.completed is True
    assert run.approvals[-1].is_publication_ready is True
    assert run.approvals[-1].reviewer == "sme@demo"


def test_authoring_blocks_figure_until_context_confirmed():
    eng = WorkflowEngine()
    run = eng.load_authoring_demo(eng.start_authoring().run_id)
    # no clarifications answered yet
    run = eng.request_figure(run.run_id)
    assert run.figures == []
    assert run.state == WorkflowState.needs_input


def test_authoring_blocks_figure_until_sops_selected():
    eng = WorkflowEngine()
    run = eng.load_authoring_demo(eng.start_authoring().run_id)
    run = eng.answer_clarifications(run.run_id, _answers_for_authoring(run))
    run = eng.request_figure(run.run_id)
    # context confirmed but no SOPs → must prompt selection, not auto-choose
    assert run.figures == []
    assert run.evidence.needs_user_selection is True


# ── Review journey ────────────────────────────────────────────────────────────

def _all_finding_ids(run):
    return {f.finding_id for f in run.findings}


def test_review_full_flow_finds_all_defects_then_approves_after_remediation():
    eng = WorkflowEngine()
    run = eng.start_review()
    assert run.journey == "review"

    run = eng.load_review_demo(run.run_id)
    assert run.evidence.needs_user_selection is True
    assert run.task_context.selected_sop_ids == []

    run = eng.select_sops(run.run_id, ["SOP-001", "SOP-002", "STD-005"])
    run = eng.run_review(run.run_id)

    # All 5 seeded defects detected generically, severity-ranked
    assert _all_finding_ids(run) == {"F-001", "F-002", "F-003", "F-004", "F-005"}
    assert any(f.severity.value == "Critical" for f in run.findings)
    assert len(run.recommendations) == len(run.findings)

    # F-003 is the only non-auto-fixable (requires SME); F-001/F-002/F-004/F-005 auto-fixable
    auto = [f.finding_id for f in run.findings if f.auto_fixable]
    sme = [f.finding_id for f in run.findings if f.requires_sme_review]
    assert set(auto) == {"F-001", "F-002", "F-004", "F-005"}
    assert sme == ["F-003"]

    # Approval blocked while open Critical/High remain
    run = eng.approve(run.run_id, "approved", "qa@demo")
    assert run.state == WorkflowState.needs_revision
    assert run.approvals[-1].is_publication_ready is False
    assert "blocked" in run.approvals[-1].comment.lower()

    # Apply all remediations: auto-fix 4 + SME sign-off on F-003
    run = eng.apply_remediation(run.run_id, ["F-001", "F-002", "F-003", "F-004", "F-005"])
    # F-003 resolved via SME sign-off (not auto-fixed)
    f003 = next(f for f in run.findings if f.finding_id == "F-003")
    assert f003.status == FindingStatus.resolved
    assert "SME" in (f003.resolution_note or "")
    # revalidation must not resurrect resolved findings
    assert all(f.status == FindingStatus.resolved for f in run.findings)

    # Now approval succeeds → Approved / Publication Ready
    run = eng.approve(run.run_id, "approved", "sme@demo")
    assert run.state == WorkflowState.approved
    assert run.completed is True
    assert run.approvals[-1].is_publication_ready is True
    assert run.approvals[-1].open_critical_or_high is False


def test_review_blocks_run_without_sops():
    eng = WorkflowEngine()
    run = eng.load_review_demo(eng.start_review().run_id)
    run = eng.run_review(run.run_id)
    assert run.findings == []
    assert run.state == WorkflowState.needs_input


def test_review_partial_remediation_keeps_f003_open_blocks_approval():
    eng = WorkflowEngine()
    run = eng.load_review_demo(eng.start_review().run_id)
    run = eng.select_sops(run.run_id, ["SOP-001", "STD-005"])
    run = eng.run_review(run.run_id)
    # only auto-fix the 4 auto-fixable; leave F-003 open (no SME sign-off)
    run = eng.apply_remediation(run.run_id, ["F-001", "F-002", "F-004", "F-005"])
    f003 = next(f for f in run.findings if f.finding_id == "F-003")
    assert f003.status != FindingStatus.resolved
    run = eng.approve(run.run_id, "approved", "qa@demo")
    assert run.state == WorkflowState.needs_revision
    assert run.completed is False


# ── Provenance / audit ────────────────────────────────────────────────────────

def test_audit_trail_recorded_for_every_agent():
    eng = WorkflowEngine()
    run = eng.load_authoring_demo(eng.start_authoring().run_id)
    run = eng.answer_clarifications(run.run_id, _answers_for_authoring(run))
    run = eng.select_sops(run.run_id, ["SOP-001"])
    run = eng.request_figure(run.run_id)
    run = eng.approve(run.run_id, "approved", "sme@demo")
    actions = [e.action for e in run.audit]
    # every major transition is audited
    assert "journey_started" in actions
    assert "demo_loaded" in actions
    assert "clarifications_answered" in actions
    assert "sops_selected" in actions
    assert "analysis_plan_built" in actions
    assert "figure_authored" in actions
    assert "independent_validation" in actions
    assert "approval_recorded" in actions
    # each audit event has agent + timestamp
    assert all(e.agent and e.timestamp for e in run.audit)


def test_messages_thread_present():
    eng = WorkflowEngine()
    run = eng.load_authoring_demo(eng.start_authoring().run_id)
    assert len(run.messages) >= 2
    assert any(m.role == "assistant" for m in run.messages)
    # assistant messages attribute an agent (provenance of who said what)
    assert any(m.agent for m in run.messages if m.role == "assistant")


def test_demo_content_labelled_synthetic():
    eng = WorkflowEngine()
    run = eng.load_authoring_demo(eng.start_authoring().run_id)
    # every dataset record flagged synthetic
    assert all(r.is_synthetic for r in eng.get_state(run.run_id).dataset_records)
    # at least one assistant message mentions synthetic/illustrative
    blob = " ".join(m.content for m in run.messages).lower()
    assert "synthetic" in blob or "illustrative" in blob