"""Document parsing for study inputs and uploaded reports.

Returns a `ParsedDocument` with: kind (tabular/document), a DataFrame when
tabular, extracted text/blocks when a document, and structured elements
(figures/tables/claims) parsed from report documents where feasible.

Supported: CSV, XLSX, JSON, PDF, DOCX, PPTX.
"""
from __future__ import annotations

import io
import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

import pymupdf            # PDF
import docx               # DOCX (python-docx)
import pptx               # PPTX (python-pptx)


@dataclass
class ReportElement:
    element_id: str
    kind: str                      # claim / figure_ref / table_ref / metric / status
    text: str
    location: str                  # page/section/slide
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedDocument:
    filename: str
    ext: str
    kind: str                      # tabular / document / presentation
    text: str = ""
    dataframe: pd.DataFrame | None = None
    sheets: dict[str, pd.DataFrame] = field(default_factory=dict)
    elements: list[ReportElement] = field(default_factory=list)
    page_count: int = 0
    slide_count: int = 0
    error: str | None = None

    def to_summary(self) -> dict[str, Any]:
        df_info: dict[str, Any] = {}
        if self.dataframe is not None:
            df_info = {"rows": int(self.dataframe.shape[0]),
                       "cols": int(self.dataframe.shape[1]),
                       "columns": list(self.dataframe.columns.astype(str))}
        return {
            "filename": self.filename, "ext": self.ext, "kind": self.kind,
            "text_len": len(self.text), "page_count": self.page_count,
            "slide_count": self.slide_count,
            "dataframe": df_info,
            "sheets": {k: {"rows": int(v.shape[0]), "cols": int(v.shape[1])}
                       for k, v in self.sheets.items()},
            "elements": len(self.elements),
            "error": self.error,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Dispatcher
# ─────────────────────────────────────────────────────────────────────────────


def parse_file(path: str | Path, *, filename: str | None = None) -> ParsedDocument:
    path = Path(path)
    filename = filename or path.name
    ext = path.suffix.lower().lstrip(".")
    try:
        if ext == "csv":
            return _parse_csv(path, filename)
        if ext in ("xlsx", "xlsm"):
            return _parse_xlsx(path, filename)
        if ext == "json":
            return _parse_json(path, filename)
        if ext == "pdf":
            return _parse_pdf(path, filename)
        if ext in ("docx",):
            return _parse_docx(path, filename)
        if ext in ("pptx",):
            return _parse_pptx(path, filename)
        if ext in ("txt", "md"):
            return ParsedDocument(filename=filename, ext=ext, kind="document",
                                  text=path.read_text(encoding="utf-8", errors="replace"))
        return ParsedDocument(filename=filename, ext=ext, kind="unknown",
                              error=f"Unsupported extension: .{ext}")
    except Exception as e:  # noqa: BLE001
        return ParsedDocument(filename=filename, ext=ext, kind="error", error=str(e))


def parse_bytes(data: bytes, filename: str) -> ParsedDocument:
    ext = Path(filename).suffix.lower().lstrip(".")
    try:
        if ext == "csv":
            df = pd.read_csv(io.BytesIO(data))
            return ParsedDocument(filename=filename, ext=ext, kind="tabular", dataframe=df)
        if ext in ("xlsx", "xlsm"):
            return _parse_xlsx_bytes(data, filename)
        if ext == "json":
            df = _json_to_df(json.loads(data.decode("utf-8")))
            return ParsedDocument(filename=filename, ext=ext, kind="tabular", dataframe=df)
        if ext == "pdf":
            return _parse_pdf_bytes(data, filename)
        if ext == "docx":
            return _parse_docx_bytes(data, filename)
        if ext == "pptx":
            return _parse_pptx_bytes(data, filename)
        return ParsedDocument(filename=filename, ext=ext, kind="unknown",
                              error=f"Unsupported extension: .{ext}")
    except Exception as e:  # noqa: BLE001
        return ParsedDocument(filename=filename, ext=ext, kind="error", error=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Tabular
# ─────────────────────────────────────────────────────────────────────────────


def _parse_csv(path: Path, filename: str) -> ParsedDocument:
    df = pd.read_csv(path)
    return ParsedDocument(filename=filename, ext="csv", kind="tabular", dataframe=df)


def _parse_xlsx(path: Path, filename: str) -> ParsedDocument:
    sheets = pd.read_excel(path, sheet_name=None)
    sheets = {str(k): v for k, v in sheets.items()}
    first = next(iter(sheets.values())) if sheets else pd.DataFrame()
    return ParsedDocument(filename=filename, ext="xlsx", kind="tabular",
                          dataframe=first, sheets=sheets)


def _parse_xlsx_bytes(data: bytes, filename: str) -> ParsedDocument:
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None)
    sheets = {str(k): v for k, v in sheets.items()}
    first = next(iter(sheets.values())) if sheets else pd.DataFrame()
    return ParsedDocument(filename=filename, ext="xlsx", kind="tabular",
                          dataframe=first, sheets=sheets)


def _parse_json(path: Path, filename: str) -> ParsedDocument:
    with open(path, "r", encoding="utf-8") as fh:
        df = _json_to_df(json.load(fh))
    return ParsedDocument(filename=filename, ext="json", kind="tabular", dataframe=df)


def _json_to_df(obj: Any) -> pd.DataFrame:
    if isinstance(obj, list):
        return pd.DataFrame(obj)
    if isinstance(obj, dict):
        # try common shapes
        for key in ("rows", "data", "records"):
            if key in obj and isinstance(obj[key], list):
                return pd.DataFrame(obj[key])
        return pd.DataFrame([obj])
    return pd.DataFrame()


# ─────────────────────────────────────────────────────────────────────────────
# Documents
# ─────────────────────────────────────────────────────────────────────────────


def _parse_pdf(path: Path, filename: str) -> ParsedDocument:
    return _parse_pdf_bytes(path.read_bytes(), filename)


def _parse_pdf_bytes(data: bytes, filename: str) -> ParsedDocument:
    doc = pymupdf.open(stream=data, filetype="pdf")
    text_parts: list[str] = []
    for i, page in enumerate(doc):
        text_parts.append(f"\n[Page {i + 1}]\n" + page.get_text())
    text = "\n".join(text_parts).strip()
    elements = _extract_report_elements(text)
    return ParsedDocument(filename=filename, ext="pdf", kind="document",
                          text=text, elements=elements, page_count=doc.page_count)


def _parse_docx(path: Path, filename: str) -> ParsedDocument:
    return _parse_docx_bytes(path.read_bytes(), filename)


def _parse_docx_bytes(data: bytes, filename: str) -> ParsedDocument:
    d = docx.Document(io.BytesIO(data))
    paras = [p.text for p in d.paragraphs if p.text and p.text.strip()]
    text = "\n".join(paras)
    elements = _extract_report_elements(text)
    # tables
    for ti, tbl in enumerate(d.tables):
        rows = [[c.text for c in r.cells] for r in tbl.rows]
        elements.append(ReportElement(
            element_id=f"el-{uuid.uuid4().hex[:8]}", kind="table_ref",
            text=json.dumps(rows), location=f"table-{ti + 1}",
            raw={"rows": rows}))
    return ParsedDocument(filename=filename, ext="docx", kind="document",
                          text=text, elements=elements)


def _parse_pptx(path: Path, filename: str) -> ParsedDocument:
    return _parse_pptx_bytes(path.read_bytes(), filename)


def _parse_pptx_bytes(data: bytes, filename: str) -> ParsedDocument:
    prs = pptx.Presentation(io.BytesIO(data))
    text_parts: list[str] = []
    for i, slide in enumerate(prs.slides):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append("\n".join(p.text for p in shape.text_frame.paragraphs))
            if shape.has_table:
                tbl = shape.table
                rows = [[c.text for c in r.cells] for r in tbl.rows]
                texts.append(json.dumps(rows))
        text_parts.append(f"\n[Slide {i + 1}]\n" + "\n".join(t for t in texts if t))
    text = "\n".join(text_parts).strip()
    elements = _extract_report_elements(text)
    return ParsedDocument(filename=filename, ext="pptx", kind="presentation",
                          text=text, elements=elements, slide_count=len(prs.slides))


# ─────────────────────────────────────────────────────────────────────────────
# Report element extraction (claims / metrics / status / figure refs)
# ─────────────────────────────────────────────────────────────────────────────


_NUM_METRIC_RE = re.compile(
    r"(N\s*=\s*(\d+))|"
    r"(([\w\.\-\s/]+?)\s*(?:rate|percentage|%\s*of)\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*%)|"
    r"((mean|median|SD|SE|change)\s*(?:±|\+/-)?\s*([0-9]+(?:\.[0-9]+)?))",
    re.IGNORECASE)

_CAUSAL_RE = re.compile(
    r"\b(caused|causes|due to|led to|resulted in|drives|is responsible for|"
    r"because of|attributable to)\b", re.IGNORECASE)

_STATUS_RE = re.compile(
    r"(ready for publication|publication[- ]?ready|approved for release|"
    r"needs revision|draft)", re.IGNORECASE)

_FIGURE_RE = re.compile(r"(figure\s*\d+|fig\.?\s*\d+|chart\s*\d+|table\s*\d+)",
                        re.IGNORECASE)


def _extract_report_elements(text: str) -> list[ReportElement]:
    elements: list[ReportElement] = []
    if not text:
        return elements

    # split into coarse lines for location attribution
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        line_s = line.strip()
        if not line_s:
            continue
        # causal claims
        if _CAUSAL_RE.search(line_s):
            elements.append(ReportElement(
                element_id=f"el-{uuid.uuid4().hex[:8]}", kind="claim",
                text=line_s, location=f"line {idx + 1}",
                raw={"type": "causal_language", "match": _CAUSAL_RE.search(line_s).group(0)}))
        # status statements
        m = _STATUS_RE.search(line_s)
        if m:
            elements.append(ReportElement(
                element_id=f"el-{uuid.uuid4().hex[:8]}", kind="status",
                text=line_s, location=f"line {idx + 1}",
                raw={"status_phrase": m.group(1).lower()}))
        # numeric metrics
        for m in _NUM_METRIC_RE.finditer(line_s):
            groups = m.groups()
            if groups[1]:  # N=...
                elements.append(ReportElement(
                    element_id=f"el-{uuid.uuid4().hex[:8]}", kind="metric",
                    text=m.group(1), location=f"line {idx + 1}",
                    raw={"metric": "analysis_n", "value": int(groups[1]),
                         "context": line_s}))
            elif groups[4]:  # rate %
                elements.append(ReportElement(
                    element_id=f"el-{uuid.uuid4().hex[:8]}", kind="metric",
                    text=m.group(0), location=f"line {idx + 1}",
                    raw={"metric": "percentage", "label": (groups[3] or "").strip(),
                         "value": float(groups[4]), "context": line_s}))
            elif groups[6]:  # mean/median/SD/SE
                elements.append(ReportElement(
                    element_id=f"el-{uuid.uuid4().hex[:8]}", kind="metric",
                    text=m.group(0), location=f"line {idx + 1}",
                    raw={"metric": groups[6].lower(), "value": float(groups[7]),
                         "context": line_s}))
        # figure/table references
        for m in _FIGURE_RE.finditer(line_s):
            elements.append(ReportElement(
                element_id=f"el-{uuid.uuid4().hex[:8]}", kind="figure_ref",
                text=m.group(0), location=f"line {idx + 1}",
                raw={"ref": m.group(0)}))
    return elements


__all__ = ["ParsedDocument", "ReportElement", "parse_file", "parse_bytes"]