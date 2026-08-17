"""Tests for deterministic analytics — every result is reproducible and carries
provenance (formula, inputs, dataset_id, filter_conditions)."""
import math

import pandas as pd

from app.analytics.deterministic import (
    confidence_interval, count_rows, count_subjects, descriptive_stats,
    group_mean_table, percentage_check, reconcile_value, responder_rate,
)


def _demo_df() -> pd.DataFrame:
    return pd.DataFrame({
        "Subject": ["S1", "S1", "S2", "S2", "S3", "S3", "S4", "S4"],
        "Cohort": ["A", "A", "A", "A", "B", "B", "B", "B"],
        "Timepoint": [0, 1, 0, 1, 0, 1, 0, 1],
        "Value": [10.0, 14.0, 12.0, 16.0, 8.0, 9.0, 11.0, 13.0],
        "Responder": ["No", "Yes", "No", "Yes", "No", "No", "No", "Yes"],
    })


# ── count_rows / count_subjects ───────────────────────────────────────────────

def test_count_rows_total_and_grouped():
    df = _demo_df()
    total = count_rows(df, dataset_id="ds")
    assert total.result == 8
    assert total.formula and "len(rows)" in total.formula
    assert total.dataset_id == "ds"

    grouped = count_rows(df, dataset_id="ds", group_col="Cohort")
    assert grouped.result["by_group"] == {"A": 4, "B": 4}
    assert grouped.result["total"] == 8


def test_count_subjects_uses_distinct_not_rows():
    df = _demo_df()
    c = count_subjects(df, "Subject", dataset_id="ds")
    assert c.result == 4  # 4 distinct subjects, not 8 rows
    assert c.name == "subject_count"
    by_group = count_subjects(df, "Subject", dataset_id="ds", group_col="Cohort")
    assert by_group.result["by_group"] == {"A": 2, "B": 2}
    assert by_group.result["total"] == 4


def test_filters_apply():
    df = _demo_df()
    c = count_rows(df, dataset_id="ds", filters={"Cohort": "A"})
    assert c.result == 4
    assert c.filter_conditions == {"Cohort": "A"}
    c2 = count_rows(df, dataset_id="ds", filters={"Timepoint": 0})
    assert c2.result == 4


# ── descriptive_stats ─────────────────────────────────────────────────────────

def test_descriptive_stats_se_formula():
    df = _demo_df()
    s = descriptive_stats(df, "Value", dataset_id="ds")
    assert s.result["n"] == 8
    assert s.result["mean"] == round(df["Value"].mean(), 4)
    # SE = SD/sqrt(N), sample SD ddof=1
    sd = df["Value"].std(ddof=1)
    assert s.result["se"] == round(sd / math.sqrt(8), 4)
    assert "SD uses sample std" in (s.notes or "")


def test_descriptive_stats_by_group_and_timepoint():
    df = _demo_df()
    s = descriptive_stats(df, "Value", dataset_id="ds", group_col="Cohort",
                         timepoint_col="Timepoint")
    # group A, timepoint 1 -> values [14, 16] mean 15
    assert s.result["A"]["1"]["mean"] == 15.0
    assert s.result["A"]["1"]["n"] == 2
    assert s.result["B"]["0"]["mean"] == 9.5


def test_empty_group_returns_nulls():
    df = _demo_df()
    s = descriptive_stats(df, "Value", dataset_id="ds", filters={"Cohort": "ZZ"})
    assert s.result["n"] == 0 and s.result["mean"] is None


# ── confidence_interval ───────────────────────────────────────────────────────

def test_ci95_normal_approx():
    ci = confidence_interval(mean=50.0, sd=10.0, n=100, dataset_id="ds")
    se = 10.0 / math.sqrt(100)
    assert ci.result["se"] == round(se, 4)
    assert ci.result["lower"] == round(50.0 - 1.959964 * se, 4)
    assert ci.result["upper"] == round(50.0 + 1.959964 * se, 4)


def test_ci_requires_positive_n():
    try:
        confidence_interval(mean=0.0, sd=1.0, n=0, dataset_id="ds")
        assert False, "should have raised"
    except ValueError:
        pass


# ── responder_rate ────────────────────────────────────────────────────────────

def test_responder_rate_denominator_is_subjects():
    df = _demo_df()
    r = responder_rate(df, "Responder", "Subject", dataset_id="ds")
    # responders = S1, S2, S4 (3) over 4 subjects -> 75%
    assert r.result["analysis_n"] == 4
    assert r.result["responders"] == 3
    assert r.result["responder_rate_pct"] == 75.0
    assert "denominator is distinct subjects" in (r.notes or "")


def test_responder_rate_by_group():
    df = _demo_df()
    r = responder_rate(df, "Responder", "Subject", dataset_id="ds", group_col="Cohort")
    # A: S1,S2 responders -> 2/2 = 100 ; B: S4 only -> 1/2 = 50
    assert r.result["A"]["responder_rate_pct"] == 100.0
    assert r.result["B"]["responder_rate_pct"] == 50.0


# ── group_mean_table ──────────────────────────────────────────────────────────

def test_group_mean_table_long_format():
    df = _demo_df()
    calc, rows = group_mean_table(df, "Value", "Cohort", "Timepoint",
                                  dataset_id="ds", se_defined=True)
    pairs = {(r["cohort"], r["timepoint"]): r for r in rows}
    assert pairs[("A", "1")]["mean"] == 15.0
    assert pairs[("B", "0")]["mean"] == 9.5
    # se present when defined
    assert all(r["se"] is not None for r in rows)
    # se None when not defined
    _, rows2 = group_mean_table(df, "Value", "Cohort", "Timepoint",
                                dataset_id="ds", se_defined=False)
    assert all(r["se"] is None for r in rows2)


# ── reconciliation helpers ────────────────────────────────────────────────────

def test_reconcile_value_match_and_mismatch():
    m = reconcile_value(117.0, 117.0, name="n")
    assert m.result["match"] is True and m.result["difference"] == 0.0
    mm = reconcile_value(120.0, 117.0, name="n")
    assert mm.result["match"] is False and mm.result["difference"] == 3.0


def test_percentage_check():
    ok = percentage_check(50.0, numerator=1, denominator=2)
    assert ok.result["match"] is True and ok.result["recomputed_pct"] == 50.0
    bad = percentage_check(28.4, numerator=7, denominator=38)  # 18.42 vs 28.4
    assert bad.result["match"] is False
    assert bad.result["recomputed_pct"] == 18.42
    zero = percentage_check(10.0, numerator=0, denominator=0)
    assert zero.result["match"] is False


def test_all_calcs_carry_provenance():
    df = _demo_df()
    for c in [
        count_rows(df, dataset_id="ds"),
        count_subjects(df, "Subject", dataset_id="ds"),
        descriptive_stats(df, "Value", dataset_id="ds"),
        responder_rate(df, "Responder", "Subject", dataset_id="ds"),
        confidence_interval(1.0, 1.0, 10, dataset_id="ds"),
    ]:
        assert c.calc_id and c.name and c.formula and c.timestamp