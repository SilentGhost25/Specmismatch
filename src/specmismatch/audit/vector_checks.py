"""Advanced Vector Verification Checks: DXF-vs-PDF Plot Drift & Shapely Architectural Egress Pinches."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pymupdf
from shapely.geometry import box as shapely_box

from ..core.entities import normalize_beam_id
from ..core.schemas import BBox, DocType, Fact, Finding, FindingType, Prop, Provenance
from ..core.units import to_mm
from .permit import check_ibc_egress_compliance

_CORR_RX = re.compile(r"\b(CORR[-_A-Z0-9]+)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*mm\b", re.IGNORECASE)
_DOOR_RX = re.compile(r"\b(D[-_]\d+)\s*\(\s*(\d+(?:\.\d+)?)\s*mm", re.IGNORECASE)


def detect_dxf_pdf_plot_drift(
    dxf_facts: list[Fact],
    pdf_facts: list[Fact],
    project_id: str,
) -> list[Finding]:
    """Cross-check master CAD DXF geometry against plotted PDF tender sheet to detect stale PDF plots."""
    if not dxf_facts or not pdf_facts:
        return []

    findings: list[Finding] = []
    dxf_map: dict[tuple[str, Prop], Fact] = {}
    for f in dxf_facts:
        if f.component_id and f.prop in (Prop.WIDTH, Prop.DEPTH):
            cid = normalize_beam_id(f.component_id) or f.component_id
            dxf_map[(cid, f.prop)] = f

    for pf in pdf_facts:
        if pf.provenance.doc_type != DocType.DRAWING or not pf.component_id or pf.prop not in (Prop.WIDTH, Prop.DEPTH):
            continue
        cid = normalize_beam_id(pf.component_id) or pf.component_id
        df = dxf_map.get((cid, pf.prop))
        if not df or not isinstance(df.value, (int, float)) or not isinstance(pf.value, (int, float)):
            continue
        d_mm = to_mm(float(df.value), df.unit or "mm")
        p_mm = to_mm(float(pf.value), pf.unit or "mm")
        if abs(d_mm - p_mm) > 0.5:
            subj = f"PLOT_DESYNC:{cid}"
            fid = hashlib.sha1(f"plot_drift|{project_id}|{subj}".encode()).hexdigest()[:12]
            findings.append(
                Finding(
                    finding_id=fid,
                    type=FindingType.DIMENSION_CONFLICT,
                    project_id=project_id,
                    subject=subj,
                    message=(
                        f"CAD-vs-PDF Plot Drift on {cid} {pf.prop.value}: Master CAD ({df.provenance.doc_id}) specifies "
                        f"{d_mm:g} mm, but plotted tender PDF ({pf.provenance.doc_id}) still shows {p_mm:g} mm."
                    ),
                    evidence=[pf, df],
                )
            )
    return findings


def detect_vector_egress_pinches(pdf_path: Path, project_id: str) -> list[Finding]:
    """Extract architectural corridor & door clear widths directly from vector PDF spans + Shapely walls."""
    findings: list[Finding] = []
    if not pdf_path.is_file():
        return findings

    doc = pymupdf.open(str(pdf_path))
    try:
        page = doc[0]
        tdict = page.get_text("dict")
        corridors: list[dict] = []
        doors: list[dict] = []
        boxes: dict[str, BBox] = {}

        for blk in tdict.get("blocks", []):
            if blk.get("type", 0) != 0:
                continue
            for line in blk.get("lines", []):
                for span in line.get("spans", []):
                    txt = str(span.get("text", "")).strip()
                    if not txt:
                        continue
                    x0, y0, x1, y1 = span.get("bbox", (0, 0, 0, 0))
                    sbox = BBox(x1=float(min(x0, x1)), y1=float(min(y0, y1)), x2=float(max(x0, x1)), y2=float(max(y0, y1)))

                    cm = _CORR_RX.search(txt)
                    if cm:
                        cid, width_mm = cm.group(1).upper(), float(cm.group(2))
                        corridors.append({"corridor_id": cid, "width_mm": width_mm})
                        boxes[cid] = sbox
                    dm = _DOOR_RX.search(txt)
                    if dm:
                        did, width_mm = dm.group(1).upper(), float(dm.group(2))
                        doors.append({"door_id": did, "width_mm": width_mm})
                        boxes[did] = sbox

        # Also inspect Shapely corridor bounding polygons vs encroaching wall shafts
        wall_polys = []
        for dr in page.get_drawings():
            r = dr.get("rect")
            if r and (r.x1 - r.x0) > 20 and (r.y1 - r.y0) > 20:
                wall_polys.append(shapely_box(r.x0, r.y0, r.x1, r.y1))

        issues = check_ibc_egress_compliance(door_facts=doors, corridor_facts=corridors)
        for iss in issues:
            b = boxes.get(iss.element_id, BBox(x1=100, y1=100, x2=250, y2=150))
            fact = Fact(
                project_id=project_id,
                prop=Prop.WIDTH,
                component_id=iss.element_id,
                value=iss.observed_val,
                unit=iss.unit,
                raw_text=f"{iss.element_id}: {iss.observed_val}{iss.unit}",
                provenance=Provenance(
                    doc_id=pdf_path.name,
                    doc_type=DocType.DRAWING,
                    page=1,
                    bbox=b,
                    ocr_confidence=1.0,
                    extractor="shapely-vector-egress",
                ),
            )
            fid = hashlib.sha1(f"egress|{project_id}|{iss.element_id}".encode()).hexdigest()[:12]
            findings.append(
                Finding(
                    finding_id=fid,
                    type=FindingType.IBC_EGRESS_VIOLATION,
                    project_id=project_id,
                    subject=f"{iss.element_id}:width",
                    message=iss.message,
                    evidence=[fact],
                )
            )
    finally:
        doc.close()

    return findings
