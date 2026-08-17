"""Tests for /api/studies/{run_id}/recompute-figure and the engine method.

Drives the authoring journey through the API to a point where a figure exists,
then recomputes it: switching chart_type and error_bar, applying a palette,
and filtering cohorts. Verifies that recompute uses the deterministic source
rows (no recalculation, no LLM) and does NOT auto-run assurance (the human
approval gate is preserved).
"""
import pytest
from fastapi.testclient import TestClient

from app.agents.state_machine import get_engine
from app.main import create_app


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


def _authoring_run_with_figure(client):
    """Drive the authoring journey through the API until a figure is authored."""
    rid = client.post("/api/studies", json={"journey": "author"}).json()["run_id"]
    client.post(f"/api/studies/{rid}/load-authoring-demo")
    # clarifications are emitted by the demo loader; fetch them now
    run = client.get(f"/api/studies/{rid}").json()
    pending = run["task_context"]["pending_clarifications"]
    canon = {
        "q_population": "Month-18 analysis set (N=117)",
        "q_endpoint": "Synthetic Functional Change Endpoint",
        "q_method": "Descriptive (mean ± SD, no inferential claim)",
    }
    answers = {c["question_id"]: canon[c["question_id"]]
               for c in pending if c["question_id"] in canon}
    client.post(f"/api/studies/{rid}/clarifications", json={"answers": answers})
    client.post(f"/api/studies/{rid}/sops",
                json={"sop_ids": ["SOP-001", "STD-005", "GUIDE-006"]})
    run = client.post(f"/api/studies/{rid}/run").json()
    return rid, run


def test_recompute_changes_chart_type_and_palette(client):
    rid, run = _authoring_run_with_figure(client)
    fig = run["figures"][0]
    fid = fig["figure_id"]
    assert fig["chart_type"] == "line"

    r = client.post(f"/api/studies/{rid}/recompute-figure", json={
        "figure_id": fid,
        "chart_type": "grouped_bar",
        "palette": ["#111111", "#222222", "#333333"],
        "title": "Custom Bar Title",
    })
    assert r.status_code == 200
    body = r.json()
    new_fig = body["figures"][0]
    assert new_fig["figure_id"] == fid
    assert new_fig["chart_type"] == "grouped_bar"
    assert new_fig["title"] == "Custom Bar Title"
    # palette applied to the first bar trace
    assert new_fig["render_spec"]["data"][0]["marker"]["color"] == "#111111"
    # provenance preserved
    assert new_fig["source_calc_ids"] == fig["source_calc_ids"]
    assert new_fig["applicable_rule_ids"] == fig["applicable_rule_ids"]


def test_recompute_se_error_bar_stamps_undefined(client):
    rid, run = _authoring_run_with_figure(client)
    fid = run["figures"][0]["figure_id"]

    r = client.post(f"/api/studies/{rid}/recompute-figure", json={
        "figure_id": fid, "error_bar": "SE",
    })
    assert r.status_code == 200
    new_fig = r.json()["figures"][0]
    # source rows have no SE → SE is honestly undefined so assurance would
    # re-flag AF-001 on a subsequent validation run
    assert new_fig["error_bar"] == "SE"
    assert new_fig["error_bar_defined"] is False


def test_recompute_filters_cohorts(client):
    rid, run = _authoring_run_with_figure(client)
    fid = run["figures"][0]["figure_id"]

    r = client.post(f"/api/studies/{rid}/recompute-figure", json={
        "figure_id": fid, "cohorts": ["Cohort A"],
    })
    assert r.status_code == 200
    new_fig = r.json()["figures"][0]
    series_names = [t["name"] for t in new_fig["render_spec"]["data"]]
    assert series_names == ["Cohort A"]


def test_recompute_does_not_auto_run_assurance(client):
    rid, run = _authoring_run_with_figure(client)
    fid = run["figures"][0]["figure_id"]
    before_findings = run.get("findings") or []
    r = client.post(f"/api/studies/{rid}/recompute-figure", json={
        "figure_id": fid, "chart_type": "grouped_bar"})
    body = r.json()
    # findings unchanged — recompute does not re-run assurance (human gate)
    assert body["findings"] == before_findings


def test_recompute_missing_figure_id_rejected(client):
    rid, _ = _authoring_run_with_figure(client)
    r = client.post(f"/api/studies/{rid}/recompute-figure", json={})
    assert r.status_code == 400


def test_recompute_unknown_figure_id_404(client):
    rid, _ = _authoring_run_with_figure(client)
    r = client.post(f"/api/studies/{rid}/recompute-figure",
                    json={"figure_id": "nope"})
    assert r.status_code == 404