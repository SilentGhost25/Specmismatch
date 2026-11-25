"""Vector-native Fast Path extractor for multi-page blueprints, rotated CTM text, leader lines & CAD DXF.

Bypasses rasterization and OCR for born-digital vector PDFs and AutoCAD DXF drawings,
supporting arbitrary sheet sizes (A4, A1, ARCH D), 90°/270°/45° rotated spans, polyline
leader-line association, compound ft-in / AISC profiles, and multi-page schedules.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf

from ..core.entities import normalize_beam_id
from ..core.schemas import BBox, DocType, Fact, Prop, Provenance
from ..parse import (
    parse_beam_id,
    parse_dimension_pair,
    parse_number_with_unit,
    parse_unit,
)
from .dxf_parser import parse_dxf_drawing

_INLINE_BEAM_DIM_RX = re.compile(
    r"\b([A-Za-z]{1,2}\s*[-_]?\s*\d{1,3})\s+(\d+(?:\.\d+)?\s*[xX×]\s*\d+(?:\.\d+)?)\b"
)


def _classify_doc_type(text_sample: str, filename: str) -> DocType:
    lower_text = text_sample.lower()
    lower_fn = filename.lower()

    if "register" in lower_fn or "revision register" in lower_text or "issue sheet" in lower_text:
        return DocType.REVISION_REGISTER
    if "schedule" in lower_fn or "beam schedule" in lower_text or "door schedule" in lower_text:
        return DocType.SCHEDULE
    return DocType.DRAWING


def _extract_pymupdf_page_tokens(page: pymupdf.Page) -> list[tuple[str, BBox, tuple[float, float]]]:
    """Extract oriented text spans (text, axis-aligned bbox, direction cosine) via PyMuPDF."""
    tokens: list[tuple[str, BBox, tuple[float, float]]] = []
    tdict = page.get_text("dict")
    for blk in tdict.get("blocks", []):
        if blk.get("type", 0) != 0:
            continue
        for line in blk.get("lines", []):
            ldir = tuple(line.get("dir", (1.0, 0.0)))
            for span in line.get("spans", []):
                txt = str(span.get("text", "")).strip()
                if not txt:
                    continue
                x0, y0, x1, y1 = span.get("bbox", (0.0, 0.0, 0.0, 0.0))
                if x1 < x0:
                    x0, x1 = x1, x0
                if y1 < y0:
                    y0, y1 = y1, y0
                tokens.append((txt, BBox(x1=float(x0), y1=float(y0), x2=float(x1), y2=float(y1)), (float(ldir[0]), float(ldir[1]))))
    return tokens


def _extract_leader_segments(page: pymupdf.Page) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Extract vector line segments from page drawings for leader-line tracing."""
    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for dr in page.get_drawings():
        for item in dr.get("items", []):
            if item[0] == "l":
                p1, p2 = item[1], item[2]
                segs.append(((float(p1.x), float(p1.y)), (float(p2.x), float(p2.y))))
    return segs


def _pt_to_box_dist_sq(px: float, py: float, b: BBox) -> float:
    dx = max(b.x1 - px, 0.0, px - b.x2)
    dy = max(b.y1 - py, 0.0, py - b.y2)
    return dx * dx + dy * dy


def _trace_leader_target(
    callout_box: BBox,
    beams_found: list[tuple[str, BBox]],
    segments: list[tuple[tuple[float, float], tuple[float, float]]],
) -> tuple[str, BBox] | None:
    """Trace polyline leader segments starting near callout_box to the nearest beam mark/line."""
    if not segments or not beams_found:
        return None
    # Find segments with one endpoint within 45pt of callout_box
    frontier: list[tuple[float, float]] = []
    for p1, p2 in segments:
        if _pt_to_box_dist_sq(p1[0], p1[1], callout_box) < 2025.0:
            frontier.append(p2)
        elif _pt_to_box_dist_sq(p2[0], p2[1], callout_box) < 2025.0:
            frontier.append(p1)
    if not frontier:
        return None

    # Expand 1 hop through elbow segments
    reached = list(frontier)
    for fp in frontier:
        for p1, p2 in segments:
            if (p1[0] - fp[0]) ** 2 + (p1[1] - fp[1]) ** 2 < 64.0:
                reached.append(p2)
            elif (p2[0] - fp[0]) ** 2 + (p2[1] - fp[1]) ** 2 < 64.0:
                reached.append(p1)

    best: tuple[str, BBox] | None = None
    best_d = float("inf")
    for rx, ry in reached:
        for bid, bbox in beams_found:
            d = _pt_to_box_dist_sq(rx, ry, bbox)
            if d < best_d and d < 14400.0:  # within 120pt of traced endpoint
                best_d = d
                best = (bid, bbox)
    return best


def extract_pdf_vector_facts(pdf_path: Path | str, project_id: str = "PRJ-FAST") -> list[Fact]:
    """Directly extract multi-page text, rotated CTM spans, leader-linked callouts, and tables."""
    p = Path(pdf_path)
    doc_id = p.name
    facts: list[Fact] = []

    try:
        doc = pymupdf.open(str(p))
    except Exception:
        return facts

    try:
        page_texts: list[str] = [page.get_text("text") for page in doc]
        all_page_text = " ".join(page_texts)
        overall_doc_type = _classify_doc_type(all_page_text, doc_id)
        default_unit = parse_unit(all_page_text) or "mm"

        # Pre-extract oriented spans per page
        page_tokens_map: dict[int, list[tuple[str, BBox]]] = {}
        for page_idx, page in enumerate(doc):
            p_num = page_idx + 1
            oriented = _extract_pymupdf_page_tokens(page)
            page_tokens_map[p_num] = [(t, b) for t, b, _ in oriented]

        # Document-level revision extraction (Titleblock Page 1)
        rev_val: str | None = None
        rev_box: BBox | None = None
        first_page_toks = page_tokens_map.get(1, [])
        for idx, (t_str, b_box) in enumerate(first_page_toks):
            if re.fullmatch(r"REV", t_str, re.IGNORECASE) and idx + 1 < len(first_page_toks):
                next_t, next_b = first_page_toks[idx + 1]
                if re.match(r"^[A-Za-z0-9]+$", next_t) and next_t.lower() != "register":
                    rev_val = next_t.upper()
                    rev_box = BBox(
                        x1=float(b_box.x1 - 6.0),
                        y1=float(min(b_box.y1, next_b.y1) - 4.0),
                        x2=float(next_b.x2 + 6.0),
                        y2=float(max(b_box.y2, next_b.y2) + 4.0),
                    )
                    break
            m = re.search(r"\b(?:REVISION|REV)\s*[:.\-]?\s*([A-Za-z0-9]+)\b", t_str, re.IGNORECASE)
            if m and m.group(1).lower() != "register":
                rev_val = m.group(1).upper()
                rev_box = b_box
                break

        if not rev_val:
            rev_match = re.search(r"\b(?:REVISION|REV)\s*[:.\-]?\s*([A-Za-z0-9]+)\b", all_page_text, re.IGNORECASE)
            if rev_match and rev_match.group(1).lower() != "register":
                rev_val = rev_match.group(1).upper()

        if rev_val:
            facts.append(
                Fact(
                    project_id=project_id,
                    prop=Prop.DOC_REVISION,
                    value=rev_val,
                    raw_text=f"REV {rev_val}",
                    provenance=Provenance(
                        doc_id=doc_id,
                        doc_type=overall_doc_type,
                        page=1,
                        bbox=rev_box,
                        ocr_confidence=1.0,
                        extractor="vector-pdf-fast-path",
                    ),
                )
            )

        for page_idx, page in enumerate(doc):
            page_num = page_idx + 1
            width_pt = float(page.rect.width)
            height_pt = float(page.rect.height)
            extracted_tokens = page_tokens_map.get(page_num, [])
            page_txt = page_texts[page_idx]
            # Support multi-page mixed sets (e.g. Page 4 is Schedule inside Structural_Set_Complete.pdf)
            page_doc_type = _classify_doc_type(page_txt, doc_id) if len(doc) > 1 else overall_doc_type
            page_unit = parse_unit(page_txt) or default_unit

            # Inline combined leader callouts ("B12 300 x 600")
            for text_str, box in extracted_tokens:
                inline_m = _INLINE_BEAM_DIM_RX.search(text_str)
                if inline_m:
                    raw_id, raw_dim = inline_m.group(1), inline_m.group(2)
                    canon = normalize_beam_id(raw_id)
                    pair = parse_dimension_pair(raw_dim)
                    if canon and pair:
                        pad_box = BBox(x1=box.x1 - 10, y1=box.y1 - 6, x2=box.x2 + 10, y2=box.y2 + 6)
                        for p_type, val in ((Prop.PRESENCE, None), (Prop.WIDTH, pair[0]), (Prop.DEPTH, pair[1])):
                            facts.append(
                                Fact(
                                    project_id=project_id,
                                    prop=p_type,
                                    component_id=canon,
                                    value=val,
                                    unit=None if p_type == Prop.PRESENCE else page_unit,
                                    raw_text=text_str,
                                    provenance=Provenance(
                                        doc_id=doc_id,
                                        doc_type=page_doc_type,
                                        page=page_num,
                                        bbox=pad_box,
                                        ocr_confidence=1.0,
                                        extractor="vector-leader-fast-path",
                                    ),
                                )
                            )

            # Pass 1: find beam marks
            beams_found: list[tuple[str, BBox]] = []
            for text_str, box in extracted_tokens:
                beam_id = parse_beam_id(text_str)
                if beam_id and normalize_beam_id(beam_id):
                    canon = normalize_beam_id(beam_id)
                    assert canon is not None
                    pad_box = BBox(
                        x1=float(box.x1 - 10.0),
                        y1=float(box.y1 - 6.0),
                        x2=float(box.x2 + 10.0),
                        y2=float(box.y2 + 6.0),
                    )
                    beams_found.append((canon, box))
                    facts.append(
                        Fact(
                            project_id=project_id,
                            prop=Prop.PRESENCE,
                            component_id=canon,
                            raw_text=text_str,
                            provenance=Provenance(
                                doc_id=doc_id,
                                doc_type=page_doc_type,
                                page=page_num,
                                bbox=pad_box,
                                ocr_confidence=1.0,
                                extractor="vector-pdf-fast-path",
                            ),
                        )
                    )

            # Pass 2: find dimensions and associate via leader polyline or spatial proximity
            if page_doc_type == DocType.DRAWING:
                leader_segs = _extract_leader_segments(page) if len(beams_found) > 0 else []
                for text_str, box in extracted_tokens:
                    if _INLINE_BEAM_DIM_RX.search(text_str):
                        continue
                    dim_pair = parse_dimension_pair(text_str)
                    if not dim_pair:
                        continue
                    w_val, d_val = dim_pair
                    u_str = page_unit

                    closest_beam: str | None = None
                    closest_beam_box: BBox | None = None

                    # Priority 1: Vector leader polyline association
                    traced = _trace_leader_target(box, beams_found, leader_segs)
                    if traced:
                        closest_beam, closest_beam_box = traced
                    else:
                        # Priority 2: Closest Euclidean beam mark (wider radius on single-detail sheets)
                        max_pair_dist = max(240.0, height_pt * 0.55) if len(beams_found) == 1 else 240.0
                        max_pair_dist_sq = max_pair_dist * max_pair_dist
                        min_dist = float("inf")
                        cx, cy = (box.x1 + box.x2) / 2.0, (box.y1 + box.y2) / 2.0
                        for b_id, b_box in beams_found:
                            bcx, bcy = (b_box.x1 + b_box.x2) / 2.0, (b_box.y1 + b_box.y2) / 2.0
                            dist = (cx - bcx) ** 2 + (cy - bcy) ** 2
                            if dist < min_dist and dist < max_pair_dist_sq:
                                min_dist = dist
                                closest_beam = b_id
                                closest_beam_box = b_box

                    if closest_beam and closest_beam_box:
                        assembly_box = BBox(
                            x1=float(min(closest_beam_box.x1, box.x1) - 14.0),
                            y1=float(min(closest_beam_box.y1, box.y1) - 8.0),
                            x2=float(max(closest_beam_box.x2, box.x2) + 14.0),
                            y2=float(max(closest_beam_box.y2, box.y2) + 8.0),
                        )
                        for prop_t, val_t in ((Prop.WIDTH, w_val), (Prop.DEPTH, d_val)):
                            facts.append(
                                Fact(
                                    project_id=project_id,
                                    prop=prop_t,
                                    component_id=closest_beam,
                                    value=val_t,
                                    unit=u_str or "mm",
                                    raw_text=text_str,
                                    provenance=Provenance(
                                        doc_id=doc_id,
                                        doc_type=page_doc_type,
                                        page=page_num,
                                        bbox=assembly_box,
                                        ocr_confidence=1.0,
                                        extractor="vector-pdf-fast-path",
                                    ),
                                )
                            )

            # Pass 3: Tabular extraction for Schedules and Revision Registers
            elif page_doc_type == DocType.SCHEDULE:
                body_tokens = [t for t in extracted_tokens if 15 <= t[1].y1 <= height_pt - 15]
                body_tokens.sort(key=lambda t: t[1].y1)
                rows: list[list[tuple[str, BBox]]] = []
                curr_row: list[tuple[str, BBox]] = []
                curr_y: float | None = None
                for t_str, b_box in body_tokens:
                    cy = (b_box.y1 + b_box.y2) / 2.0
                    if curr_y is None or abs(cy - curr_y) < 9.0:
                        curr_row.append((t_str, b_box))
                        curr_y = cy
                    else:
                        rows.append(curr_row)
                        curr_row = [(t_str, b_box)]
                        curr_y = cy
                if curr_row:
                    rows.append(curr_row)

                width_col_x: float | None = None
                depth_col_x: float | None = None
                for r in rows:
                    row_w_x: float | None = None
                    row_d_x: float | None = None
                    for t_str, b_box in r:
                        low = t_str.lower()
                        if "width" in low and "depth" not in low:
                            row_w_x = (b_box.x1 + b_box.x2) / 2.0
                        elif "depth" in low and "width" not in low:
                            row_d_x = (b_box.x1 + b_box.x2) / 2.0
                    if row_w_x is not None and row_d_x is not None:
                        width_col_x = row_w_x
                        depth_col_x = row_d_x
                        break

                for r in rows:
                    r.sort(key=lambda t: t[1].x1)
                    row_beam_id: str | None = None
                    for t_str, b_box in r:
                        bid = parse_beam_id(t_str)
                        if bid and normalize_beam_id(bid):
                            row_beam_id = normalize_beam_id(bid)
                            break
                    if not row_beam_id:
                        continue

                    row_min_x = min(t[1].x1 for t in r) - 8.0
                    row_max_x = max(t[1].x2 for t in r) + 8.0
                    row_min_y = min(t[1].y1 for t in r) - 4.0
                    row_max_y = max(t[1].y2 for t in r) + 4.0
                    full_row_box = BBox(
                        x1=float(row_min_x), y1=float(row_min_y), x2=float(row_max_x), y2=float(row_max_y)
                    )

                    num_idx = 0
                    for t_str, b_box in r:
                        parsed = parse_number_with_unit(t_str, page_unit or "mm")
                        if parsed is not None and parsed[0] > 0.05:
                            val_num, val_unit = parsed
                            cx = (b_box.x1 + b_box.x2) / 2.0
                            if width_col_x is not None and depth_col_x is not None:
                                prop = Prop.WIDTH if abs(cx - width_col_x) < abs(cx - depth_col_x) else Prop.DEPTH
                            else:
                                prop = Prop.WIDTH if num_idx == 0 else Prop.DEPTH
                            num_idx += 1
                            facts.append(
                                Fact(
                                    project_id=project_id,
                                    prop=prop,
                                    component_id=row_beam_id,
                                    value=float(val_num),
                                    unit=val_unit or "mm",
                                    raw_text=t_str,
                                    provenance=Provenance(
                                        doc_id=doc_id,
                                        doc_type=page_doc_type,
                                        page=page_num,
                                        bbox=full_row_box,
                                        ocr_confidence=1.0,
                                        extractor="vector-pdf-fast-path",
                                    ),
                                )
                            )

            elif page_doc_type == DocType.REVISION_REGISTER:
                body_tokens = [t for t in extracted_tokens if 35 <= t[1].y1 <= height_pt - 35]
                body_tokens.sort(key=lambda t: t[1].y1)
                rows = []
                curr_row = []
                curr_y = None
                for t_str, b_box in body_tokens:
                    cy = (b_box.y1 + b_box.y2) / 2.0
                    if curr_y is None or abs(cy - curr_y) < 9.0:
                        curr_row.append((t_str, b_box))
                        curr_y = cy
                    else:
                        rows.append(curr_row)
                        curr_row = [(t_str, b_box)]
                        curr_y = cy
                if curr_row:
                    rows.append(curr_row)

                for r in rows:
                    subject_doc: str | None = None
                    rev_val_reg: str | None = None
                    for t_str, b_box in r:
                        if re.search(r"\.(?:pdf|dwg|dxf)\b", t_str, re.IGNORECASE) or any(
                            s in t_str.lower() for s in ["drawing", "schedule", "plan", "spec"]
                        ):
                            subject_doc = t_str
                        elif re.match(r"^R[0-9]+$", t_str, re.IGNORECASE) or re.match(r"^REV\s*[A-Z0-9]+$", t_str, re.IGNORECASE):
                            rev_val_reg = t_str

                    if subject_doc and rev_val_reg:
                        reg_row_box = BBox(
                            x1=float(min(t[1].x1 for t in r) - 8.0),
                            y1=float(min(t[1].y1 for t in r) - 4.0),
                            x2=float(max(t[1].x2 for t in r) + 8.0),
                            y2=float(max(t[1].y2 for t in r) + 4.0),
                        )
                        facts.append(
                            Fact(
                                project_id=project_id,
                                prop=Prop.APPROVED_REVISION,
                                value=rev_val_reg.upper(),
                                subject_doc_id=subject_doc,
                                raw_text=rev_val_reg,
                                provenance=Provenance(
                                    doc_id=doc_id,
                                    doc_type=page_doc_type,
                                    page=page_num,
                                    bbox=reg_row_box,
                                    ocr_confidence=1.0,
                                    extractor="vector-pdf-fast-path",
                                ),
                            )
                        )
    finally:
        doc.close()

    return facts


def extract_fast_path(file_path: Path | str, project_id: str = "PRJ-FAST") -> list[Fact]:
    """Universal Vector Fast Path: dispatches to PDF or CAD DXF direct extraction."""
    p = Path(file_path)
    ext = p.suffix.lower()

    if ext == ".dxf":
        analysis = parse_dxf_drawing(p, project_id=project_id)
        return analysis.facts
    elif ext == ".pdf":
        return extract_pdf_vector_facts(p, project_id=project_id)
    return []
