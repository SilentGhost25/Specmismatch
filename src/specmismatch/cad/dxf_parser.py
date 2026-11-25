"""CAD DXF parser for Blueprint Integrity.

Extracts dimensional geometry, text annotations (beam marks, dimensions, elevations),
and structural layers directly from CAD drawings (.dxf).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import ezdxf

from ..core.entities import normalize_beam_id
from ..core.schemas import BBox, DocType, Fact, Prop, Provenance
from ..core.units import normalize_unit
from ..parse import parse_beam_id, parse_dimension_pair, parse_number, parse_unit


@dataclass
class CadEntity:
    entity_type: str
    layer: str
    text: str | None = None
    measurement: float | None = None
    start: tuple[float, float] | None = None
    end: tuple[float, float] | None = None
    bbox: BBox | None = None


@dataclass
class CadDrawingAnalysis:
    doc_id: str
    project_id: str
    entities: list[CadEntity] = field(default_factory=list)
    facts: list[Fact] = field(default_factory=list)
    layers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_dxf_drawing(dxf_path: Path | str, project_id: str = "PRJ-CAD") -> CadDrawingAnalysis:
    """Parse a DXF file and extract structural facts deterministically."""
    p = Path(dxf_path)
    doc_id = p.name
    analysis = CadDrawingAnalysis(doc_id=doc_id, project_id=project_id)

    try:
        doc = ezdxf.readfile(str(p))
    except Exception as exc:
        analysis.warnings.append(f"Could not read DXF file {doc_id}: {exc}")
        return analysis

    msp = doc.modelspace()
    doc_layers = [layer.dxf.name for layer in doc.layers]
    entity_layers = [getattr(e.dxf, "layer", "") for e in msp if hasattr(e, "dxf")]
    analysis.layers = sorted(list(set(doc_layers + [l for l in entity_layers if l])))

    # 1. Parse TEXT and MTEXT entities (beam marks, callouts)
    text_entities: list[CadEntity] = []
    for t_ent in msp.query("TEXT MTEXT"):
        if t_ent.dxftype() == "TEXT":
            content = t_ent.dxf.text
        else:
            content = t_ent.plain_text() if hasattr(t_ent, "plain_text") else getattr(t_ent.dxf, "text", "")
        content = str(content).strip()
        if not content:
            continue
        ins = t_ent.dxf.insert
        x, y = float(ins.x), float(ins.y)
        box = BBox(x1=x - 20, y1=y - 10, x2=x + 20, y2=y + 10)
        ent = CadEntity(
            entity_type=t_ent.dxftype(),
            layer=t_ent.dxf.layer,
            text=content,
            bbox=box,
        )
        analysis.entities.append(ent)
        text_entities.append(ent)

    # 2. Parse DIMENSION entities (explicit CAD measurements)
    dim_entities: list[CadEntity] = []
    for d_ent in msp.query("DIMENSION"):
        try:
            val = float(d_ent.get_measurement())
        except Exception:
            val = None

        text_override = d_ent.dxf.text if hasattr(d_ent.dxf, "text") else ""
        disp_text = str(val) if (not text_override or text_override == "<>") else text_override

        # Estimate dimension location
        loc = getattr(d_ent.dxf, "defpoint", None) or getattr(d_ent.dxf, "insert", None)
        x, y = (float(loc.x), float(loc.y)) if loc else (0.0, 0.0)
        box = BBox(x1=x - 15, y1=y - 10, x2=x + 15, y2=y + 10)

        ent = CadEntity(
            entity_type="DIMENSION",
            layer=d_ent.dxf.layer,
            text=disp_text,
            measurement=val,
            bbox=box,
        )
        analysis.entities.append(ent)
        dim_entities.append(ent)

    # 3. Associate dimensions to nearest beam marks
    for d_ent in dim_entities:
        if d_ent.measurement is None:
            continue

        # Find closest text entity that is a valid beam ID
        closest_beam: str | None = None
        min_dist = float("inf")
        for t_ent in text_entities:
            b_id = parse_beam_id(t_ent.text or "")
            if not b_id or not re.match(r"^[A-Za-z]+\s*\d+", b_id):
                continue
            dist = (t_ent.bbox.x1 - d_ent.bbox.x1) ** 2 + (t_ent.bbox.y1 - d_ent.bbox.y1) ** 2
            if dist < min_dist and dist < 250000:  # within 500 drawing units
                min_dist = dist
                closest_beam = b_id

        if closest_beam:
            prov = Provenance(
                doc_id=doc_id,
                doc_type=DocType.DRAWING,
                page=1,
                bbox=d_ent.bbox,
                ocr_confidence=1.0,  # Exact CAD vector measurement
                extractor="ezdxf_cad",
            )
            # Emit width/depth facts
            analysis.facts.append(Fact(
                project_id=project_id,
                prop=Prop.DEPTH,
                component_id=closest_beam,
                value=float(d_ent.measurement),
                unit="mm",
                raw_text=str(d_ent.measurement),
                provenance=prov,
            ))

    # 4. Parse inline and paired TEXT/MTEXT dimension pairs (e.g. "B14 300 x 700" or nearby pair)
    beam_marks: list[tuple[str, CadEntity]] = []
    dim_texts: list[tuple[tuple[float, float, str], CadEntity]] = []
    for t_ent in text_entities:
        txt = t_ent.text or ""
        raw_bid = parse_beam_id(txt)
        b_id = normalize_beam_id(raw_bid) if raw_bid else None
        pair = parse_dimension_pair(txt)
        if b_id and pair:
            prov = Provenance(
                doc_id=doc_id,
                doc_type=DocType.DRAWING,
                page=1,
                bbox=t_ent.bbox,
                ocr_confidence=1.0,
                extractor="ezdxf_cad",
            )
            u = parse_unit(txt) or "mm"
            for pr, val in ((Prop.WIDTH, pair[0]), (Prop.DEPTH, pair[1])):
                analysis.facts.append(
                    Fact(
                        project_id=project_id,
                        prop=pr,
                        component_id=b_id,
                        value=float(val),
                        unit=u,
                        raw_text=txt,
                        provenance=prov,
                    )
                )
        elif b_id:
            beam_marks.append((b_id, t_ent))
        elif pair:
            dim_texts.append((pair, t_ent))

    for b_id, b_ent in beam_marks:
        best_pair: tuple[float, float, str] | None = None
        best_ent: CadEntity | None = None
        min_d = float("inf")
        for pair, d_ent in dim_texts:
            if not b_ent.bbox or not d_ent.bbox:
                continue
            dist = (b_ent.bbox.x1 - d_ent.bbox.x1) ** 2 + (b_ent.bbox.y1 - d_ent.bbox.y1) ** 2
            if dist < min_d and dist < 250000:
                min_d = dist
                best_pair = pair
                best_ent = d_ent
        if best_pair and best_ent:
            prov = Provenance(
                doc_id=doc_id,
                doc_type=DocType.DRAWING,
                page=1,
                bbox=best_ent.bbox,
                ocr_confidence=1.0,
                extractor="ezdxf_cad",
            )
            u = parse_unit(best_ent.text or "") or "mm"
            for pr, val in ((Prop.WIDTH, best_pair[0]), (Prop.DEPTH, best_pair[1])):
                analysis.facts.append(
                    Fact(
                        project_id=project_id,
                        prop=pr,
                        component_id=b_id,
                        value=float(val),
                        unit=u,
                        raw_text=best_ent.text,
                        provenance=prov,
                    )
                )

    return analysis
