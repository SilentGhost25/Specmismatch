"""Architectural Floorplan Verification Engine.

Audits born-digital vector architectural floorplans for:
1. Dual-unit inline equivalence (`4330 [170 1/2"]` metric vs imperial bracketed delta)
2. Vertical LEGENDS envelope math (`Sill + Window <= Ceiling - Max Drop Ceiling`)
3. Dimension-chain closure along witness axes (sum of sub-segments == overall)
4. Room L x W / area rollup consistency (`SQ. FT.` or `m2`)
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pymupdf

from ..core.schemas import BBox, DocType, Fact, Finding, FindingType, Prop, Provenance
from ..core.units import parse_dual_unit_mm_in

_LEGEND_RX = re.compile(
    r"(CEILING\s+HEIGHT|WINDOW\s+SILL\s+HEIGHT|WINDOW\s+H[EI]GHT|MAX\s+DROP\s+CEILING\s+HEIGHT)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*mm",
    re.IGNORECASE,
)
_CHAIN_RX = re.compile(
    r"CHAIN\s+([A-Z0-9\-]+)\s*[:=]\s*([\d\s+]+)=\s*(\d+)\s*(?:\|\s*OVERALL\s*=\s*(\d+))?",
    re.IGNORECASE,
)
_ROOM_DIM_AREA_RX = re.compile(
    r"([A-Z][A-Z0-9\s/]+?)\s+(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*m\s*\((\d+(?:\.\d+)?)\s*m2\)",
    re.IGNORECASE,
)


def run_architectural_floorplan_checks(
    pdf_path: Path,
    project_id: str,
    tol_mm: float = 15.0,
) -> list[Finding]:
    """Run deterministic architectural floorplan checks on a born-digital vector PDF."""
    if not pdf_path.is_file():
        return []

    findings: list[Finding] = []
    doc = pymupdf.open(str(pdf_path))
    try:
        for pno, page in enumerate(doc, start=1):
            spans: list[tuple[str, BBox]] = []
            text_dict = page.get_text("dict")
            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    for sp in line.get("spans", []):
                        txt = (sp.get("text") or "").strip()
                        if not txt:
                            continue
                        bb = sp.get("bbox", (0, 0, 0, 0))
                        spans.append((txt, BBox(x1=float(bb[0]), y1=float(bb[1]), x2=float(bb[2]), y2=float(bb[3]))))

            full_text = "\n".join(t for t, _ in spans)

            # 1. Dual-unit inline equivalence check: e.g. "4330 [170 1/2"]"
            for txt, box in spans:
                dual = parse_dual_unit_mm_in(txt)
                if dual:
                    m_mm, imp_mm = dual
                    if abs(m_mm - imp_mm) > tol_mm:
                        subj = f"DUAL_UNIT:{int(m_mm)}mm"
                        fid = hashlib.sha1(f"dual|{project_id}|{pdf_path.name}|{subj}".encode()).hexdigest()[:12]
                        fact = Fact(
                            project_id=project_id,
                            prop=Prop.WIDTH,
                            component_id=subj,
                            value=m_mm,
                            unit="mm",
                            raw_text=txt,
                            provenance=Provenance(
                                doc_id=pdf_path.name,
                                doc_type=DocType.DRAWING,
                                page=pno,
                                bbox=box,
                                ocr_confidence=1.0,
                                extractor="arch-vector-engine",
                            ),
                        )
                        findings.append(
                            Finding(
                                finding_id=fid,
                                type=FindingType.DIMENSION_CONFLICT,
                                project_id=project_id,
                                subject=subj,
                                message=(
                                    f"Dual-unit mismatch on '{txt}': metric {m_mm:g} mm diverges from "
                                    f"bracketed imperial equivalent {imp_mm:g} mm (Δ {abs(m_mm - imp_mm):.1f} mm)."
                                ),
                                evidence=[fact],
                            )
                        )

            # 2. LEGENDS vertical envelope math (Sill + Window <= Ceiling - Drop Ceiling)
            legend_vals: dict[str, tuple[float, BBox]] = {}
            for txt, box in spans:
                for m in _LEGEND_RX.finditer(txt):
                    key = re.sub(r"\s+", " ", m.group(1).upper())
                    legend_vals[key] = (float(m.group(2)), box)

            # Handle split label + number on same row (e.g. "CEILING HEIGHT" ... "3000mm")
            if not legend_vals:
                for i, (txt, box) in enumerate(spans):
                    up = txt.upper()
                    for k in ("CEILING HEIGHT", "WINDOW SILL HEIGHT", "WINDOW HIGHT", "WINDOW HEIGHT", "MAX DROP CEILING"):
                        if k in up:
                            for j in range(max(0, i - 1), min(len(spans), i + 3)):
                                nm = re.search(r"(\d+(?:\.\d+)?)\s*mm", spans[j][0], re.IGNORECASE)
                                if nm and abs(spans[j][1].y1 - box.y1) < 18.0:
                                    legend_vals[k] = (float(nm.group(1)), box)
                                    break

            ceil = legend_vals.get("CEILING HEIGHT")
            sill = legend_vals.get("WINDOW SILL HEIGHT")
            win = legend_vals.get("WINDOW HEIGHT") or legend_vals.get("WINDOW HIGHT")
            drop = legend_vals.get("MAX DROP CEILING HEIGHT") or legend_vals.get("MAX DROP CEILING")
            if ceil and sill and win:
                drop_v = drop[0] if drop else 0.0
                required_h = sill[0] + win[0] + drop_v
                if required_h > ceil[0] + 1.0:
                    subj = "LEGEND_ENVELOPE:CEILING"
                    fid = hashlib.sha1(f"legend|{project_id}|{pdf_path.name}|{subj}".encode()).hexdigest()[:12]
                    ev_fact = Fact(
                        project_id=project_id,
                        prop=Prop.DEPTH,
                        component_id="LEGEND_ENVELOPE",
                        value=required_h,
                        unit="mm",
                        raw_text=f"Sill {sill[0]:g} + Win {win[0]:g} + Drop {drop_v:g} > Ceil {ceil[0]:g}",
                        provenance=Provenance(
                            doc_id=pdf_path.name,
                            doc_type=DocType.DRAWING,
                            page=pno,
                            bbox=win[1],
                            ocr_confidence=1.0,
                            extractor="arch-vector-engine",
                        ),
                    )
                    findings.append(
                        Finding(
                            finding_id=fid,
                            type=FindingType.DIMENSION_CONFLICT,
                            project_id=project_id,
                            subject=subj,
                            message=(
                                f"Vertical envelope clash in LEGENDS: Window Sill ({sill[0]:g}mm) + "
                                f"Window Height ({win[0]:g}mm) + Drop Ceiling ({drop_v:g}mm) = {required_h:g}mm "
                                f"exceeds Ceiling Height ({ceil[0]:g}mm) by {required_h - ceil[0]:g}mm."
                            ),
                            evidence=[ev_fact],
                        )
                    )

            # 3. Dimension-chain closure check
            for m in _CHAIN_RX.finditer(full_text):
                chain_id = m.group(1).upper()
                parts = [float(x) for x in re.findall(r"\d+", m.group(2))]
                stated_sum = float(m.group(3))
                overall = float(m.group(4)) if m.group(4) else stated_sum
                actual_sum = sum(parts)
                if abs(actual_sum - overall) > tol_mm:
                    subj = f"CHAIN_CLOSURE:{chain_id}"
                    fid = hashlib.sha1(f"chain|{project_id}|{pdf_path.name}|{subj}".encode()).hexdigest()[:12]
                    box = next((b for t, b in spans if chain_id in t.upper()), BBox(x1=80, y1=80, x2=240, y2=110))
                    ev_fact = Fact(
                        project_id=project_id,
                        prop=Prop.WIDTH,
                        component_id=chain_id,
                        value=actual_sum,
                        unit="mm",
                        raw_text=m.group(0),
                        provenance=Provenance(
                            doc_id=pdf_path.name,
                            doc_type=DocType.DRAWING,
                            page=pno,
                            bbox=box,
                            ocr_confidence=1.0,
                            extractor="arch-vector-engine",
                        ),
                    )
                    findings.append(
                        Finding(
                            finding_id=fid,
                            type=FindingType.DIMENSION_CONFLICT,
                            project_id=project_id,
                            subject=subj,
                            message=(
                                f"Dimension chain '{chain_id}' fails closure: sub-segments sum to "
                                f"{actual_sum:g}mm vs overall dimension {overall:g}mm (Δ {abs(actual_sum - overall):g}mm)."
                            ),
                            evidence=[ev_fact],
                        )
                    )

            # 4. Room L x W vs printed m2 area check
            for txt, box in spans:
                rm = _ROOM_DIM_AREA_RX.search(txt)
                if rm:
                    rname = rm.group(1).strip().upper()
                    computed = float(rm.group(2)) * float(rm.group(3))
                    labeled = float(rm.group(4))
                    if labeled > 0 and abs(computed - labeled) / labeled > 0.03:
                        subj = f"ROOM_AREA:{rname}"
                        fid = hashlib.sha1(f"area|{project_id}|{pdf_path.name}|{subj}".encode()).hexdigest()[:12]
                        ev_fact = Fact(
                            project_id=project_id,
                            prop=Prop.WIDTH,
                            component_id=rname,
                            value=round(computed, 2),
                            unit="m2",
                            raw_text=txt,
                            provenance=Provenance(
                                doc_id=pdf_path.name,
                                doc_type=DocType.DRAWING,
                                page=pno,
                                bbox=box,
                                ocr_confidence=1.0,
                                extractor="arch-vector-engine",
                            ),
                        )
                        findings.append(
                            Finding(
                                finding_id=fid,
                                type=FindingType.DIMENSION_CONFLICT,
                                project_id=project_id,
                                subject=subj,
                                message=(
                                    f"Room '{rname}' area mismatch: {rm.group(2)}×{rm.group(3)}m = {computed:.2f} m² "
                                    f"vs labeled {labeled:.2f} m²."
                                ),
                                evidence=[ev_fact],
                            )
                        )
    finally:
        doc.close()

    return findings
