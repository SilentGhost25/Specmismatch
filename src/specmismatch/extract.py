"""OCR reads on known regions -> Facts. Nothing here uses ground-truth text.

Regions currently come from the renderer's boxes (the stand-in for CNN region detection). Row and
column linking (which ID a dimension cell belongs to, which header gives its unit) is done from box
geometry plus the OCR'd text, never from the labels' `component_id` / `unit`.

Known shortcut: register rows are linked to documents through `subject_doc_id` from the label,
because the document-name cells are not OCR'd yet. See STATUS.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .core.schemas import DocType, Fact, LabelBox, Prop, Provenance
from .ocr import OcrResult
from .parse import (
    WHITELIST, parse_beam_id, parse_dimension_pair, parse_number, parse_revision, parse_unit,
)
from .render.raster import crop

READ_CLASSES = ("beam_id", "dimension", "revision", "unit_note")


@dataclass
class Read:
    label: LabelBox
    result: OcrResult


def read_regions(img: np.ndarray, labels: list[LabelBox], engine, dpi: int,
                 boxes: dict[int, "object"] | None = None) -> list[Read]:
    """OCR every text region. `boxes` optionally overrides label boxes (e.g. after skew)."""
    out = []
    pad = max(3, round(6 * dpi / 200))
    for i, lab in enumerate(labels):
        if lab.cls not in READ_CLASSES:
            continue
        box = boxes[i] if boxes and i in boxes else lab.bbox
        patch = crop(img, box, dpi, pad)
        wl = WHITELIST.get(lab.cls)
        res = engine.read(patch, wl, cls=lab.cls) if getattr(engine, "verify_classes", None) \
            else engine.read(patch, wl)
        out.append(Read(lab, res))
    return out


def _cy(b) -> float:
    return (b.y1 + b.y2) / 2


def _cx(b) -> float:
    return (b.x1 + b.x2) / 2


def _vover(a, b) -> float:
    return max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1)) / max(min(a.y2 - a.y1, b.y2 - b.y1), 1e-6)


def _hover(a, b) -> float:
    return max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))


def _link_id(dim: Read, ids: list[Read], doc_type: DocType) -> Read | None:
    b = dim.label.bbox
    if doc_type == DocType.SCHEDULE:  # same table row
        c = [r for r in ids if _vover(b, r.label.bbox) >= 0.5]
        return max(c, key=lambda r: _vover(b, r.label.bbox)) if c else None

    # Drawing / framing plan: spatial proximity linking with priority ordering
    candidates = []
    for r in ids:
        dx = abs(_cx(b) - _cx(r.label.bbox))
        dy = _cy(b) - _cy(r.label.bbox)
        dist_sq = (_cx(b) - _cx(r.label.bbox)) ** 2 + (_cy(b) - _cy(r.label.bbox)) ** 2

        # Priority 0: ID directly above dimension (standard framing layout)
        if 0 < dy < 45 and dx < 40:
            candidates.append((0, dist_sq, r))
        # Priority 1: ID directly below or horizontally adjacent
        elif abs(dy) < 45 and dx < 50:
            candidates.append((1, dist_sq, r))
        elif dist_sq < 3600:  # within 60 points radius
            candidates.append((2, dist_sq, r))

    if candidates:
        candidates.sort(key=lambda item: (item[0], item[1]))
        return candidates[0][2]
    return None


def _link_unit(dim: Read, notes: list[Read], doc_type: DocType) -> str | None:
    if not notes:
        return None
    if doc_type == DocType.SCHEDULE:  # header above, same column
        overlapping = [n for n in notes if _hover(dim.label.bbox, n.label.bbox) > 0]
        if overlapping:
            r = max(overlapping, key=lambda n: _hover(dim.label.bbox, n.label.bbox))
            u = parse_unit(r.result.text)
            if u:
                return u
    for n in notes:
        u = parse_unit(n.result.text)
        if u:
            return u
    return None


def facts_from_reads(project_id: str, doc_type: DocType, reads: list[Read],
                     extractor: str) -> list[Fact]:
    ids = [r for r in reads if r.label.cls == "beam_id" and parse_beam_id(r.result.text)]
    notes = [r for r in reads if r.label.cls == "unit_note"]
    facts: list[Fact] = []

    def prov(r: Read) -> Provenance:
        return Provenance(doc_id=r.label.doc_id, doc_type=doc_type, page=r.label.page,
                          bbox=r.label.bbox, ocr_confidence=r.result.conf, extractor=extractor)

    for r in ids:
        facts.append(Fact(project_id=project_id, prop=Prop.PRESENCE,
                          component_id=parse_beam_id(r.result.text), value=True,
                          raw_text=r.result.text, provenance=prov(r)))
    for r in reads:
        lab = r.label
        if lab.cls == "dimension":
            owner = _link_id(r, ids, doc_type)
            if owner is None:
                continue  # cannot tell which beam this belongs to -> no fact (human sees a gap)
            comp, unit = parse_beam_id(owner.result.text), _link_unit(r, notes, doc_type)
            if len(lab.values) == 2:
                pair = parse_dimension_pair(r.result.text)
                vals = dict(zip(("width", "depth"), pair)) if pair else {}
            else:
                v = parse_number(r.result.text)
                vals = {next(iter(lab.values)): v} if v is not None else {}
            for key, val in vals.items():
                facts.append(Fact(project_id=project_id,
                                  prop=Prop.WIDTH if key == "width" else Prop.DEPTH,
                                  component_id=comp, value=val, unit=unit, raw_text=r.result.text,
                                  provenance=prov(r)))
        elif lab.cls == "revision" and lab.prop is not None:
            rev = parse_revision(r.result.text)
            if rev is not None:
                facts.append(Fact(project_id=project_id, prop=lab.prop, value=rev,
                                  subject_doc_id=lab.subject_doc_id, raw_text=r.result.text,
                                  provenance=prov(r)))
    return facts
