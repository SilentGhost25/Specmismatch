"""Ground-truth labels -> Facts (what a perfect reader of the rendered page would extract)."""

from __future__ import annotations

from ..core.schemas import DocType, Fact, LabelBox, Prop, Provenance


def facts_from_labels(project_id: str, doc_type: DocType, labels: list[LabelBox],
                      extractor: str = "label-truth-v1") -> list[Fact]:
    facts: list[Fact] = []
    for lab in labels:
        prov = Provenance(doc_id=lab.doc_id, doc_type=doc_type, page=lab.page, bbox=lab.bbox,
                          ocr_confidence=1.0, extractor=extractor)
        if lab.cls == "beam_id":
            facts.append(Fact(project_id=project_id, prop=Prop.PRESENCE, component_id=lab.component_id,
                              value=True, raw_text=lab.text, provenance=prov))
        elif lab.cls == "dimension":
            for key, prop in (("width", Prop.WIDTH), ("depth", Prop.DEPTH)):
                if key in lab.values:
                    facts.append(Fact(project_id=project_id, prop=prop, component_id=lab.component_id,
                                      value=lab.values[key], unit=lab.unit, raw_text=lab.text,
                                      provenance=prov))
        elif lab.cls == "revision" and lab.prop is not None:
            facts.append(Fact(project_id=project_id, prop=lab.prop, value=lab.text,
                              subject_doc_id=lab.subject_doc_id, raw_text=lab.text, provenance=prov))
    return facts
