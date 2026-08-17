"""Deterministic figure rendering.

Builds Plotly figure JSON from a structured `FigureSpec` / chart rows. The LLM
never computes the data; it only describes the spec. Colors use a colorblind-safe
palette and series are distinguished by line style as well as color (per the
visual design standard).
"""
from __future__ import annotations

import uuid
from typing import Any

# Colorblind-safe, brand-neutral palette (Okabe-Ito inspired).
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00"]
LINE_DASH = ["solid", "dash", "dot", "dashdot", "longdash"]
MARKER_SYMBOL = ["circle", "square", "diamond", "triangle", "x"]


def build_longitudinal_line(rows: list[dict[str, Any]], *, title: str,
                            x_label: str, y_label: str, y_unit: str | None,
                            error_bar: str | None,
                            error_bar_defined: bool,
                            legend_label: str | None,
                            annotations: list[str] | None,
                            palette: list[str] | None = None,
                            ) -> dict[str, Any]:
    """Build a Plotly figure dict for mean change vs timepoint, one series per cohort."""
    palette = palette or PALETTE
    cohorts: list[str] = []
    for r in rows:
        if r["cohort"] not in cohorts:
            cohorts.append(r["cohort"])
    timepoints = sorted({r["timepoint"] for r in rows},
                        key=lambda t: (len(t), t) if isinstance(t, str) else t)

    data: list[dict[str, Any]] = []
    for i, cohort in enumerate(cohorts):
        crows = [r for r in rows if r["cohort"] == cohort]
        crows.sort(key=lambda r: r["timepoint"])
        x = [str(r["timepoint"]) for r in crows]
        y = [r["mean"] for r in crows]
        err = [r.get("se") if error_bar == "SE" else r.get("sd") for r in crows]
        trace: dict[str, Any] = {
            "type": "scatter", "mode": "lines+markers",
            "name": cohort,
            "x": x, "y": y,
            "line": {"color": palette[i % len(palette)],
                     "dash": LINE_DASH[i % len(LINE_DASH)], "width": 2.5},
            "marker": {"color": palette[i % len(palette)],
                       "symbol": MARKER_SYMBOL[i % len(MARKER_SYMBOL)], "size": 8},
        }
        if error_bar and error_bar_defined and any(e is not None for e in err):
            trace["error_y"] = {"type": "data", "array": err,
                                "visible": True, "thickness": 1.2,
                                "color": palette[i % len(palette)]}
        data.append(trace)

    title_text = title
    if y_unit:
        y_axis_label = f"{y_label} ({y_unit})" if y_label else y_unit
    else:
        y_axis_label = y_label or ""

    layout: dict[str, Any] = {
        "title": {"text": title_text, "font": {"size": 16}},
        "xaxis": {"title": x_label or "", "gridcolor": "#E5E7EB"},
        "yaxis": {"title": y_axis_label, "gridcolor": "#E5E7EB",
                  "zeroline": True, "zerolinecolor": "#9CA3AF"},
        "legend": {"title": {"text": legend_label or "Cohort"},
                   "orientation": "h", "y": -0.25},
        "plot_bgcolor": "#FFFFFF", "paper_bgcolor": "#FFFFFF",
        "margin": {"l": 64, "r": 24, "t": 56, "b": 64},
        "font": {"family": "Inter, system-ui, sans-serif", "size": 12,
                 "color": "#111827"},
    }
    if annotations:
        layout["annotations"] = [
            {"text": a, "showarrow": False, "xref": "paper", "yref": "paper",
             "x": 1.0, "y": -0.35, "xanchor": "right", "yanchor": "top",
             "font": {"size": 10, "color": "#6B7280"}}
            for a in annotations
        ]
    return {"data": data, "layout": layout, "config": {"displaylogo": False, "responsive": True}}


def build_grouped_bar(rows: list[dict[str, Any]], *, title: str, x_label: str,
                      y_label: str, y_unit: str | None, value_key: str,
                      legend_label: str | None, annotations: list[str] | None,
                      palette: list[str] | None = None,
                      ) -> dict[str, Any]:
    palette = palette or PALETTE
    cohorts = []
    for r in rows:
        if r["cohort"] not in cohorts:
            cohorts.append(r["cohort"])
    data = []
    for i, c in enumerate(cohorts):
        crow = next((r for r in rows if r["cohort"] == c), {})
        data.append({
            "type": "bar", "name": c, "x": [c], "y": [crow.get(value_key)],
            "marker": {"color": palette[i % len(palette)]},
            "text": [str(crow.get(value_key))], "textposition": "outside",
        })
    y_axis_label = f"{y_label} ({y_unit})" if y_unit and y_label else (y_label or y_unit or "")
    layout = {
        "title": {"text": title, "font": {"size": 16}},
        "xaxis": {"title": x_label or ""},
        "yaxis": {"title": y_axis_label, "gridcolor": "#E5E7EB"},
        "legend": {"title": {"text": legend_label or "Cohort"}, "orientation": "h", "y": -0.2},
        "plot_bgcolor": "#FFFFFF", "paper_bgcolor": "#FFFFFF",
        "margin": {"l": 64, "r": 24, "t": 56, "b": 56},
        "font": {"family": "Inter, system-ui, sans-serif", "size": 12, "color": "#111827"},
    }
    return {"data": data, "layout": layout, "config": {"displaylogo": False, "responsive": True}}


def new_figure_id() -> str:
    return f"fig-{uuid.uuid4().hex[:8]}"


__all__ = ["build_longitudinal_line", "build_grouped_bar", "new_figure_id", "PALETTE"]