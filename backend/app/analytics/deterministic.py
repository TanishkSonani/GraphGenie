"""Deterministic analytics with full calculation provenance.

The LLM never performs material calculations. Every number that appears in a
figure, table or narrative is produced here with pandas/numpy and recorded as a
`Calculation` (inputs, formula, result, dataset, filter conditions, timestamp)
so it can be independently reconciled by the Assurance agent.
"""
from __future__ import annotations

import math
import uuid
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.contracts import Calculation


def _calc_id(name: str) -> str:
    return f"calc-{name}-{uuid.uuid4().hex[:8]}"


def _filter_desc(filters: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in filters.items() if v is not None}


# ─────────────────────────────────────────────────────────────────────────────
# Basic descriptive statistics
# ─────────────────────────────────────────────────────────────────────────────


def count_rows(df: pd.DataFrame, *, dataset_id: str, group_col: str | None = None,
               filters: dict[str, Any] | None = None) -> Calculation:
    filters = filters or {}
    sub = df
    if filters:
        sub = _apply_filters(df, filters)
    if group_col and group_col in sub.columns:
        counts = sub[group_col].value_counts(dropna=False).to_dict()
        result: Any = {str(k): int(v) for k, v in counts.items()}
        total = int(sub.shape[0])
    else:
        result = int(sub.shape[0])
        total = int(sub.shape[0])
    return Calculation(
        calc_id=_calc_id("count"),
        name="row_count",
        formula=f"len(rows{' grouped by ' + group_col if group_col else ''}) with filters={filters}",
        inputs={"filters": _filter_desc(filters), "group_col": group_col},
        result={"by_group": result, "total": total} if group_col else total,
        dataset_id=dataset_id,
        filter_conditions=_filter_desc(filters),
    )


def count_subjects(df: pd.DataFrame, subject_col: str, *, dataset_id: str,
                   group_col: str | None = None,
                   filters: dict[str, Any] | None = None) -> Calculation:
    """Count distinct subjects (analysis-population / enrollment N)."""
    filters = filters or {}
    sub = _apply_filters(df, filters) if filters else df
    if group_col and group_col in sub.columns:
        result = {str(g): int(sub.loc[sub[group_col] == g, subject_col].nunique())
                  for g in sorted(sub[group_col].dropna().unique())}
        total = int(sub[subject_col].nunique())
    else:
        result = int(sub[subject_col].nunique())
        total = int(sub[subject_col].nunique())
    return Calculation(
        calc_id=_calc_id("subject_count"),
        name="subject_count",
        formula=f"nunique({subject_col}){' grouped by ' + group_col if group_col else ''}",
        inputs={"subject_col": subject_col, "group_col": group_col, "filters": _filter_desc(filters)},
        result={"by_group": result, "total": total} if group_col else total,
        dataset_id=dataset_id,
        filter_conditions=_filter_desc(filters),
    )


def descriptive_stats(df: pd.DataFrame, value_col: str, *, dataset_id: str,
                      group_col: str | None = None,
                      filters: dict[str, Any] | None = None,
                      timepoint_col: str | None = None) -> Calculation:
    """Mean, median, SD, SE, N, min, max (optionally by group and/or timepoint)."""
    filters = filters or {}
    sub = _apply_filters(df, filters) if filters else df
    sub = sub[[value_col] + [c for c in [group_col, timepoint_col] if c and c in sub.columns]].dropna(
        subset=[value_col])

    def _stats(series: pd.Series) -> dict[str, float | int]:
        n = int(series.size)
        if n == 0:
            return {"n": 0, "mean": None, "median": None, "sd": None, "se": None,
                    "min": None, "max": None}
        mean = float(series.mean())
        sd = float(series.std(ddof=1)) if n > 1 else 0.0
        se = sd / math.sqrt(n) if n > 0 else 0.0
        return {"n": n, "mean": round(mean, 4), "median": round(float(series.median()), 4),
                "sd": round(sd, 4), "se": round(se, 4),
                "min": round(float(series.min()), 4), "max": round(float(series.max()), 4)}

    if group_col and timepoint_col and group_col in sub.columns and timepoint_col in sub.columns:
        result: Any = {}
        for g in sorted(sub[group_col].dropna().unique()):
            gsub = sub[sub[group_col] == g]
            result[str(g)] = {str(tp): _stats(gsub.loc[gsub[timepoint_col] == tp, value_col])
                              for tp in sorted(gsub[timepoint_col].dropna().unique())}
    elif group_col and group_col in sub.columns:
        result = {str(g): _stats(sub.loc[sub[group_col] == g, value_col])
                  for g in sorted(sub[group_col].dropna().unique())}
    else:
        result = _stats(sub[value_col])

    return Calculation(
        calc_id=_calc_id("descstats"),
        name="descriptive_statistics",
        formula=f"mean/median/sd/se of {value_col}{' by ' + group_col if group_col else ''}"
                f"{' at ' + timepoint_col if timepoint_col else ''}",
        inputs={"value_col": value_col, "group_col": group_col,
                "timepoint_col": timepoint_col, "filters": _filter_desc(filters)},
        result=result,
        dataset_id=dataset_id,
        filter_conditions=_filter_desc(filters),
        notes="SD uses sample std (ddof=1); SE = SD/sqrt(N).",
    )


def confidence_interval(mean: float, sd: float, n: int, *, dataset_id: str,
                        confidence: float = 0.95, name: str = "ci95") -> Calculation:
    """Normal-approx CI for a mean. Returns {lower, upper, mean, n, sd, se}."""
    if n <= 0:
        raise ValueError("CI requires n > 0")
    se = sd / math.sqrt(n) if n > 0 else 0.0
    # z for 0.95 ~ 1.959964; 0.90 ~ 1.644854; 0.99 ~ 2.575829
    z = {0.90: 1.644854, 0.95: 1.959964, 0.99: 2.575829}.get(confidence, 1.959964)
    lower = mean - z * se
    upper = mean + z * se
    return Calculation(
        calc_id=_calc_id("ci"),
        name=name,
        formula=f"mean ± z*SD/sqrt(N)  (z={z}, confidence={confidence})",
        inputs={"mean": mean, "sd": sd, "n": n, "confidence": confidence},
        result={"lower": round(lower, 4), "upper": round(upper, 4),
                "mean": round(mean, 4), "se": round(se, 4), "n": n},
        dataset_id=dataset_id,
        notes="Normal approximation; appropriate for descriptive PoC use only.",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Derived endpoints
# ─────────────────────────────────────────────────────────────────────────────


def responder_rate(df: pd.DataFrame, responder_col: str, subject_col: str,
                   *, dataset_id: str, group_col: str | None = None,
                   filters: dict[str, Any] | None = None) -> Calculation:
    """Responder rate (%) = responders / analysis_N * 100.

    analysis_N = distinct subjects in the (filtered) population. Denominator is
    the subject count, NOT the row count, to avoid counting visits.
    """
    filters = filters or {}
    sub = _apply_filters(df, filters) if filters else df
    sub = sub[[responder_col, subject_col] + ([group_col] if group_col and group_col in sub.columns else [])]
    sub = sub.dropna(subset=[subject_col])

    def _rate(gsub: pd.DataFrame) -> dict[str, Any]:
        # A subject is a responder if any of their rows is a positive response.
        # Support both boolean-like and Yes/No encodings.
        s = gsub.copy()
        s["_resp"] = s[responder_col].astype(str).str.strip().str.lower().isin(
            ["yes", "true", "1", "y"])
        n = int(s[subject_col].nunique())
        responders = int(s.loc[s["_resp"], subject_col].nunique())
        rate = (responders / n * 100.0) if n else None
        return {"analysis_n": n, "responders": responders,
                "responder_rate_pct": round(rate, 2) if rate is not None else None}

    if group_col and group_col in sub.columns:
        result: Any = {str(g): _rate(sub[sub[group_col] == g])
                       for g in sorted(sub[group_col].dropna().unique())}
    else:
        result = _rate(sub)

    return Calculation(
        calc_id=_calc_id("responder"),
        name="responder_rate",
        formula="responders / analysis_N * 100  (denominator = distinct subjects)",
        inputs={"responder_col": responder_col, "subject_col": subject_col,
                "group_col": group_col, "filters": _filter_desc(filters)},
        result=result,
        dataset_id=dataset_id,
        filter_conditions=_filter_desc(filters),
        notes="Responder = subject with >=1 positive response; denominator is "
              "distinct subjects, not rows, to avoid visit inflation.",
    )


def change_from_baseline(df: pd.DataFrame, value_col: str, subject_col: str,
                         baseline_value_col: str | None = None, *,
                         dataset_id: str, timepoint_col: str | None = None,
                         group_col: str | None = None,
                         filters: dict[str, Any] | None = None) -> Calculation:
    """Change from baseline per subject/timepoint. If baseline rows exist in the
    same frame (timepoint 0), CFB = value - baseline_value(subject)."""
    filters = filters or {}
    sub = _apply_filters(df, filters) if filters else df
    if baseline_value_col is None and timepoint_col and timepoint_col in sub.columns:
        # derive baseline per subject from the minimum timepoint
        sub = sub.sort_values([subject_col, timepoint_col])
        base = sub.loc[sub[timepoint_col] == sub[timepoint_col].min(),
                       [subject_col, value_col]].drop_duplicates(subject_col)
        base = base.rename(columns={value_col: "_baseline"})
        sub = sub.merge(base, on=subject_col, how="left")
        sub["_cfb"] = sub[value_col] - sub["_baseline"]
    else:
        sub["_cfb"] = sub[value_col] - sub[baseline_value_col]
    used_col = "_cfb"
    return descriptive_stats(
        sub, used_col, dataset_id=dataset_id, group_col=group_col,
        timepoint_col=timepoint_col, filters=None,
    ).model_copy(update={
        "name": "change_from_baseline",
        "formula": f"CFB = {value_col} - baseline({subject_col})",
        "calc_id": _calc_id("cfb"),
    })


# ─────────────────────────────────────────────────────────────────────────────
# Reconciliation (used by Assurance)
# ─────────────────────────────────────────────────────────────────────────────


def reconcile_value(reported: float, source: float, *, name: str,
                    tolerance: float = 1e-6, expected: float | None = None,
                    context: dict[str, Any] | None = None) -> Calculation:
    """Compare a reported value against the source-of-truth value."""
    diff = reported - source
    match = abs(diff) <= tolerance
    return Calculation(
        calc_id=_calc_id("reconcile"),
        name=name,
        formula=f"|reported({reported}) - source({source})| <= {tolerance}",
        inputs={"reported": reported, "source": source, "expected": expected,
                "tolerance": tolerance, "context": context or {}},
        result={"match": bool(match), "difference": round(float(diff), 6),
                "reported": reported, "source": source,
                "expected": expected},
        dataset_id=None,
    )


def percentage_check(reported_pct: float, *, numerator: int, denominator: int,
                     name: str = "percentage_check",
                     tolerance: float = 0.05) -> Calculation:
    """Recompute a percentage and compare to the reported one."""
    if denominator == 0:
        recomputed = None
        match = False
    else:
        recomputed = round(numerator / denominator * 100.0, 2)
        match = abs(recomputed - reported_pct) <= tolerance
    return Calculation(
        calc_id=_calc_id("pctcheck"),
        name=name,
        formula="numerator / denominator * 100  vs reported",
        inputs={"reported_pct": reported_pct, "numerator": numerator,
                "denominator": denominator, "tolerance": tolerance},
        result={"match": bool(match), "recomputed_pct": recomputed,
                "reported_pct": reported_pct, "difference":
                    round(float(recomputed - reported_pct), 4) if recomputed is not None else None},
        dataset_id=None,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _apply_filters(df: pd.DataFrame, filters: dict[str, Any]) -> pd.DataFrame:
    sub = df
    for col, val in filters.items():
        if col not in sub.columns or val is None:
            continue
        if isinstance(val, (list, tuple, set)):
            sub = sub[sub[col].isin(list(val))]
        elif isinstance(val, dict) and "min" in val or isinstance(val, dict) and "max" in val:
            if "min" in val:
                sub = sub[sub[col] >= val["min"]]
            if "max" in val:
                sub = sub[sub[col] <= val["max"]]
        else:
            sub = sub[sub[col] == val]
    return sub


def safe_float(x: Any) -> float | None:
    try:
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return None
        return float(x)
    except (TypeError, ValueError):
        return None


def group_mean_table(df: pd.DataFrame, value_col: str, group_col: str,
                     timepoint_col: str, *, dataset_id: str,
                     se_defined: bool = True) -> tuple[Calculation, list[dict[str, Any]]]:
    """Build a long-format table of mean ± error by group & timepoint, suitable
    for a longitudinal line chart. Returns (calculation, chart_rows)."""
    calc = descriptive_stats(df, value_col, dataset_id=dataset_id,
                             group_col=group_col, timepoint_col=timepoint_col)
    rows: list[dict[str, Any]] = []
    by_group = calc.result  # {group: {tp: stats}}
    for group, tps in by_group.items():
        for tp, stats in tps.items():
            if stats.get("mean") is None:
                continue
            err = stats.get("se") if se_defined else None
            rows.append({
                "cohort": group, "timepoint": str(tp),
                "mean": stats["mean"], "sd": stats.get("sd"),
                "se": err, "n": stats.get("n"),
            })
    return calc, rows


__all__ = [
    "count_rows", "count_subjects", "descriptive_stats", "confidence_interval",
    "responder_rate", "change_from_baseline", "reconcile_value",
    "percentage_check", "group_mean_table", "safe_float",
]