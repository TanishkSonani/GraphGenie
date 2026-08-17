"""Data profiling & quality agent logic.

Turns a parsed DataFrame into a structured `DataProfile`: schema/types, row
counts, missing values, duplicates, units, categorical labels, and obvious
data-quality issues. Never invents scientific definitions.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from app.schemas.contracts import (
    ColumnProfile, DataProfile, DataQualityIssue, Severity,
)


def profile_dataframe(df: pd.DataFrame, *, dataset_id: str, dataset_name: str,
                      study_id: str | None = None, version: str | None = None,
                      source: str | None = None,
                      unit_metadata: dict[str, str] | None = None,
                      data_dictionary: dict[str, str] | None = None,
                      is_synthetic: bool = True) -> DataProfile:
    unit_metadata = unit_metadata or {}
    data_dictionary = data_dictionary or {}
    row_count = int(df.shape[0])
    col_count = int(df.shape[1])
    columns: list[ColumnProfile] = []
    issues: list[DataQualityIssue] = []
    categorical_labels: dict[str, list[str]] = {}
    units: dict[str, str] = {}
    missing_total = 0

    for col in df.columns:
        series = df[col]
        col_str = str(col)
        null_count = int(series.isna().sum())
        missing_total += null_count
        non_null = int(series.notna().sum())
        unique = int(series.nunique(dropna=True))
        dtype = str(series.dtype)
        unit = unit_metadata.get(col_str) or _infer_unit(col_str, series, data_dictionary)
        if unit:
            units[col_str] = unit
        is_key = unique == row_count and row_count > 0 and non_null == row_count
        sample = _sample_values(series)
        if (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)
                or isinstance(series.dtype, pd.CategoricalDtype)):
            cats = [str(v) for v in series.dropna().unique().tolist()[:20]]
            categorical_labels[col_str] = cats
            # detect inconsistent categorical labels (case/whitespace variants)
            issues.extend(_categorical_label_issues(col_str, series))
        columns.append(ColumnProfile(
            name=col_str, dtype=dtype, non_null=non_null, null_count=null_count,
            null_pct=round(null_count / row_count * 100, 2) if row_count else 0.0,
            unique_count=unique, unit=unit, is_candidate_key=is_key,
            sample_values=sample,
        ))
        if null_count > 0 and _looks_required(col_str, data_dictionary):
            issues.append(DataQualityIssue(
                severity=Severity.medium, code="missing_required",
                message=f"Required column '{col_str}' has {null_count} missing values.",
                column=col_str))
        # range plausibility for known functional score 0-100
        if "score" in col_str.lower() and pd.api.types.is_numeric_dtype(series):
            lo, hi = float(series.min()), float(series.max())
            if lo < 0 or hi > 100:
                issues.append(DataQualityIssue(
                    severity=Severity.medium, code="out_of_range",
                    message=f"'{col_str}' expected 0-100; observed {lo}-{hi}.",
                    column=col_str))

    dup = int(df.duplicated().sum())
    if dup:
        issues.append(DataQualityIssue(
            severity=Severity.medium, code="duplicate_rows",
            message=f"{dup} duplicate row(s) detected."))

    return DataProfile(
        dataset_id=dataset_id, dataset_name=dataset_name, study_id=study_id,
        version=version, source=source, row_count=row_count, column_count=col_count,
        columns=columns, duplicate_row_count=dup, missing_values_total=missing_total,
        units=units, categorical_labels=categorical_labels, issues=issues,
        is_synthetic=is_synthetic,
    )


def _sample_values(series: pd.Series, n: int = 3) -> list[Any]:
    vals = series.dropna().unique().tolist()[:n]
    out = []
    for v in vals:
        if isinstance(v, float):
            out.append(round(v, 4))
        else:
            out.append(str(v))
    return out


def _infer_unit(col: str, series: pd.Series, data_dict: dict[str, str]) -> str | None:
    c = col.lower()
    if c in data_dict:
        return data_dict[c]
    if "unit" in c and pd.api.types.is_object_dtype(series):
        # if this column literally holds units, return its common value
        vals = series.dropna().unique().tolist()
        if len(vals) == 1:
            return str(vals[0])
    if any(k in c for k in ("age", "duration", "year")):
        return "years"
    if "month" in c:
        return "months"
    return None


def _looks_required(col: str, data_dict: dict[str, str]) -> bool:
    # data_dictionary values sometimes encode "Yes"/"No" required flags
    return data_dict.get(col.lower(), "").strip().lower() == "yes"


def _categorical_label_issues(col: str, series: pd.Series) -> list[DataQualityIssue]:
    issues: list[DataQualityIssue] = []
    vals = series.dropna().astype(str).unique().tolist()
    lowered = {v.lower().strip() for v in vals}
    if len(lowered) < len(vals):
        issues.append(DataQualityIssue(
            severity=Severity.low, code="inconsistent_labels",
            message=f"'{col}' has case/whitespace label variants: {vals}.",
            column=col))
    return issues


__all__ = ["profile_dataframe"]