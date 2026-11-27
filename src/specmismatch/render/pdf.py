"""ReportLab renderer. Draws exactly what DocContent says and records a LabelBox for every key item.

Bounding boxes are computed from font metrics and validated against PyMuPDF (render/validate.py).
"""

from __future__ import annotations

import math
from pathlib import Path

try:
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen.canvas import Canvas
except ImportError:
    stringWidth = lambda s, font, size: len(s) * size * 0.5  # fallback metric estimate
    Canvas = None

from ..core.schemas import BBox, DocContent, DocType, LabelBox, ProjectSpec, Prop
from ..synthetic import format_id
from .layout import PAGE_H, PAGE_W, STYLES, TITLES, Style


def fmt(v: float) -> str:
    """230.0 -> '230'; 0.23 -> '0.23'."""
    return f"{v:.3f}".rstrip("0").rstrip(".")


class _Page:
    def __init__(self, c: Canvas, doc_id: str) -> None:
        self.c, self.doc_id, self.labels = c, doc_id, []

    def text(self, x: float, baseline: float, s: str, font: str, size: float,
             cls: str | None = None, anchor: str = "left", **kw) -> BBox:
        w = stringWidth(s, font, size)
        if anchor == "center":
            x -= w / 2
        elif anchor == "right":
            x -= w
        self.c.setFont(font, size)
        self.c.drawString(x, PAGE_H - baseline, s)
        box = BBox(x1=round(x, 2), y1=round(baseline - 0.76 * size, 2),
                   x2=round(x + w, 2), y2=round(baseline + 0.22 * size, 2))
        if cls:
            self.labels.append(LabelBox(doc_id=self.doc_id, cls=cls, text=s, bbox=box, **kw))
        return box

    def box(self, cls: str, x1: float, y1: float, x2: float, y2: float) -> None:
        self.labels.append(LabelBox(doc_id=self.doc_id, cls=cls, bbox=BBox(
            x1=round(x1, 2), y1=round(y1, 2), x2=round(x2, 2), y2=round(y2, 2))))

    def line(self, x1: float, y1: float, x2: float, y2: float, lw: float = 0.6) -> None:
        self.c.setLineWidth(lw)
        self.c.line(x1, PAGE_H - y1, x2, PAGE_H - y2)

    def rect(self, x: float, y: float, w: float, h: float, fill: float | None = None,
             stroke: bool = True, lw: float = 0.6) -> None:
        self.c.setLineWidth(lw)
        if fill is not None:
            self.c.setFillGray(fill)
        self.c.rect(x, PAGE_H - y - h, w, h, stroke=int(stroke), fill=int(fill is not None))
        self.c.setFillGray(0)


def _title_block(p: _Page, content: DocContent, spec: ProjectSpec, st: Style) -> tuple[float, float]:
    """Draw the title-block strip; return the (top, bottom) of the free sheet area."""
    y0 = 20.0 if st.tb == "top" else PAGE_H - 70.0
    p.rect(40, y0, PAGE_W - 80, 50, lw=1.0)
    base = y0 + 30
    p.text(50, base, f"PROJECT {spec.project_id}", st.bold, st.fs + 2)
    p.text(250, base, TITLES[content.doc_type.value], st.bold, st.fs + 2)
    p.text(560, base, "REV", st.font, st.fs)
    p.text(592, base, content.revision, st.bold, st.fs + 1, cls="revision",
           prop=Prop.DOC_REVISION)
    if content.doc_type == DocType.DRAWING:
        p.text(650, base, f"DIMENSIONS IN {content.unit}", st.font, st.fs, cls="unit_note",
               unit=content.unit)
    return (80.0, PAGE_H - 30.0) if st.tb == "top" else (30.0, PAGE_H - 80.0)


def _draw_drawing(p: _Page, content: DocContent, st: Style, top: float, bottom: float) -> None:
    ids = sorted(content.beams)
    n = len(ids)
    cols = min(6, max(2, math.ceil(n / 4)))
    rows = math.ceil(n / cols)
    left, right = 50.0, PAGE_W - 50.0
    cw, ch = (right - left) / cols, min((bottom - top) / rows, 110.0)
    for i, bid in enumerate(ids):
        r, col = divmod(i, cols)
        x0, ymid = left + col * cw, top + r * ch + ch * 0.55
        raw = format_id(bid, content.id_style)
        w, d = content.beams[bid]
        xa, xb = x0 + 12, x0 + cw - 12
        p.line(xa, ymid, xb, ymid, st.lw)
        p.rect(xa - 3, ymid - 3, 6, 6, fill=0.0)
        p.rect(xb - 3, ymid - 3, 6, 6, fill=0.0)
        p.box("linework", xa - 3, ymid - 3, xb + 3, ymid + 3)
        if st.distract:
            p.text(xa + 4, ymid - 14, raw, st.bold, st.fs + 1, cls="beam_id", component_id=raw)
            p.text(xb - 4, ymid - 14, f"L={4000 + 150 * i}", st.font, st.fs, anchor="right")
        else:
            p.text((xa + xb) / 2, ymid - 14, raw, st.bold, st.fs + 1, cls="beam_id",
                   anchor="center", component_id=raw)
        p.text((xa + xb) / 2, ymid + 18, f"{fmt(w)} x {fmt(d)}", st.font, st.fs, cls="dimension",
               anchor="center", component_id=raw, values={"width": w, "depth": d},
               unit=content.unit)


def _table(p: _Page, st: Style, x0: float, ty: float, bottom: float, cols: list[dict],
           rows: list[dict]) -> float:
    """Generic table. cols: key, header, w, header_cls/header_kw. rows: {key: (text, cls, kw)}."""
    rh = min(20.0, (bottom - ty) / (len(rows) + 1))
    fsz = min(st.fs + 1, rh * 0.62)
    width = sum(c["w"] for c in cols)
    ys = [ty + k * rh for k in range(len(rows) + 2)]
    if st.shade_header:
        p.rect(x0, ty, width, rh, fill=0.85, stroke=False)
    if st.zebra:
        for k in range(1, len(rows) + 1, 2):
            p.rect(x0, ys[k], width, rh, fill=0.94, stroke=False)
    hlines = ys if st.grid else [ys[0], ys[1], ys[-1]]
    for y in hlines:
        p.line(x0, y, x0 + width, y)
    if st.grid:
        x = x0
        for c in [*cols, None]:
            p.line(x, ty, x, ys[-1])
            x += c["w"] if c else 0
    p.box("table", x0, ty, x0 + width, ys[-1])
    x = x0
    for c in cols:
        kw = c.get("header_kw", {})
        p.text(x + c["w"] / 2, ys[0] + rh / 2 + 0.27 * fsz, c["header"], st.bold, fsz,
               cls=c.get("header_cls"), anchor="center", **kw)
        for k, row in enumerate(rows, start=1):
            if c["key"] not in row:
                continue
            s, cls, kw2 = row[c["key"]]
            if stringWidth(s, st.font, fsz) > c["w"] - 4:
                raise ValueError(f"cell text {s!r} does not fit column {c['key']!r}")
            p.text(x + c["w"] / 2, ys[k] + rh / 2 + 0.27 * fsz, s, st.font, fsz, cls=cls,
                   anchor="center", **kw2)
        x += c["w"]
    return ys[-1]


def _draw_schedule(p: _Page, content: DocContent, st: Style, top: float, bottom: float) -> None:
    unit = content.unit
    p.text(60, top + 12, "BEAM SCHEDULE", st.bold, st.fs + 3)
    spec_cols = {
        "id": dict(key="id", header="Beam ID", w=90),
        "width": dict(key="width", header=f"Width ({unit})", w=110, header_cls="unit_note",
                      header_kw={"unit": unit}),
        "depth": dict(key="depth", header=f"Depth ({unit})", w=110, header_cls="unit_note",
                      header_kw={"unit": unit}),
    }
    cols = [spec_cols[k] for k in st.col_order]
    if st.extra_cols:
        cols += [dict(key="span", header="Span (m)", w=100), dict(key="rem", header="Remarks", w=150)]
    rows = []
    for i, bid in enumerate(sorted(content.beams)):
        raw = format_id(bid, content.id_style)
        w, d = content.beams[bid]
        rows.append({
            "id": (raw, "beam_id", {"component_id": raw}),
            "width": (fmt(w), "dimension", {"component_id": raw, "values": {"width": w},
                                            "unit": unit}),
            "depth": (fmt(d), "dimension", {"component_id": raw, "values": {"depth": d},
                                            "unit": unit}),
            "span": (f"{3.0 + (i * 0.35) % 4:.2f}", None, {}),
            "rem": ("TYP." if i % 2 == 0 else "-", None, {}),
        })
    _table(p, st, 60, top + 25, bottom, cols, rows)


def _draw_register(p: _Page, content: DocContent, st: Style, top: float, bottom: float) -> None:
    p.text(60, top + 12, "REVISION REGISTER", st.bold, st.fs + 3)
    cols = [dict(key="doc", header="Document", w=200), dict(key="rev", header="Revision", w=100),
            dict(key="status", header="Status", w=120), dict(key="date", header="Date", w=120)]
    rows = []
    for doc_id, rev in sorted(content.approved.items()):
        rows.append({
            "doc": (doc_id, None, {}),
            "rev": (rev, "revision", {"prop": Prop.APPROVED_REVISION, "subject_doc_id": doc_id}),
            "status": ("APPROVED", None, {}),
            "date": ("2026-01-15", None, {}),
        })
    _table(p, st, 60, top + 25, bottom, cols, rows)


def render_document(content: DocContent, spec: ProjectSpec, out_pdf: Path) -> list[LabelBox]:
    """Render one document to `out_pdf` (byte-for-byte deterministic) and return its labels."""
    st = STYLES[spec.family]
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    c = Canvas(str(out_pdf), pagesize=(PAGE_W, PAGE_H), invariant=1, pageCompression=1)
    c.setTitle(content.doc_id)
    p = _Page(c, content.doc_id)
    top, bottom = _title_block(p, content, spec, st)
    {DocType.DRAWING: _draw_drawing, DocType.SCHEDULE: _draw_schedule,
     DocType.REVISION_REGISTER: _draw_register}[content.doc_type](p, content, st, top, bottom)
    c.showPage()
    c.save()
    return p.labels
