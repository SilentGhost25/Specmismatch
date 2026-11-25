"""Synthetic benchmark source of truth: specs -> controlled variants -> oracle Facts.

No rendering here. The PDF renderer (Member 1, see STATUS.md) must draw exactly what
`DocContent` says and record real bounding boxes. `oracle_facts` lets the rule engine be built
and tested before any OCR exists.
"""

from __future__ import annotations

import random

from .core.schemas import (
    BBox, BeamSpec, DocContent, DocType, ExpectedFinding, Fact, FindingType, ProjectSpec,
    Prop, Provenance, Variant,
)

FAMILIES = ["classic", "compact", "wide_table", "annotated", "ledger"]
KINDS = ["clean", "dimension_conflict", "unresolved_reference", "revision_conflict",
         "unit_variation"]  # unit_variation is a hard NEGATIVE: same values, different units
DOCS = {"drawing": ("Drawing.pdf", DocType.DRAWING), "schedule": ("Schedule.pdf", DocType.SCHEDULE),
        "register": ("Register.pdf", DocType.REVISION_REGISTER)}


def generate_project(template_idx: int, seed: int = 0) -> ProjectSpec:
    rng = random.Random(f"spec-{seed}-{template_idx}")
    widths = [200, 230, 250, 300, 350, 400]
    beams = []
    for i in range(1, rng.randint(6, 30) + 1):
        w = rng.choice(widths)
        d = rng.choice([x for x in range(300, 901, 50) if x >= w + 50])
        beams.append(BeamSpec(beam_id=f"B{i:02d}", width_mm=w, depth_mm=d))
    return ProjectSpec(project_id=f"P{template_idx + 1:03d}", template_id=f"T{template_idx + 1:03d}",
                       family=FAMILIES[template_idx % len(FAMILIES)],
                       revision=f"R{rng.randint(1, 4)}", beams=beams)


def format_id(canonical: str, style: str) -> str:
    letters, digits = canonical[0], canonical[1:]
    return {"plain": canonical, "dash": f"{letters}-{digits}", "space": f"{letters} {digits}",
            "lower": canonical.lower()}[style]


def _base_contents(spec: ProjectSpec, rng: random.Random, style_noise: float) -> dict[str, DocContent]:
    def style() -> str:
        return rng.choice(["dash", "space", "lower"]) if rng.random() < style_noise else "plain"

    beams = {b.beam_id: (float(b.width_mm), float(b.depth_mm)) for b in spec.beams}
    out = {}
    for key, (doc_id, dtype) in DOCS.items():
        out[key] = DocContent(
            doc_id=doc_id, doc_type=dtype, revision=spec.revision, unit="mm",
            id_style=style() if dtype != DocType.REVISION_REGISTER else "plain",
            beams=dict(beams) if dtype != DocType.REVISION_REGISTER else {})
    out["register"].approved = {"Drawing.pdf": spec.revision, "Schedule.pdf": spec.revision}
    return out


def make_variant(spec: ProjectSpec, kind: str, seed: int = 0, style_noise: float = 0.25) -> Variant:
    if kind not in KINDS:
        raise ValueError(f"unknown variant kind {kind!r}")
    rng = random.Random(f"var-{seed}-{spec.template_id}-{kind}")
    contents = _base_contents(spec, rng, style_noise)
    sched, expected = contents["schedule"], []
    ids = sorted(sched.beams)
    if kind == "dimension_conflict":
        beam = rng.choice(ids)
        w, d = sched.beams[beam]
        sched.beams[beam] = (w, d + rng.choice([50, 100, 150]))
        expected.append(ExpectedFinding(type=FindingType.DIMENSION_CONFLICT, subject=f"{beam}:depth"))
    elif kind == "unresolved_reference":
        beam = rng.choice(ids)
        del sched.beams[beam]
        expected.append(ExpectedFinding(type=FindingType.UNRESOLVED_REFERENCE, subject=beam))
    elif kind == "revision_conflict":
        sched.revision = rng.choice([r for r in ("R1", "R2", "R3", "R4", "R5") if r != spec.revision])
        expected.append(ExpectedFinding(type=FindingType.REVISION_INCONSISTENCY,
                                        subject=sched.doc_id))
    elif kind == "unit_variation":
        sched.unit = "m"
        sched.beams = {k: (w / 1000, d / 1000) for k, (w, d) in sched.beams.items()}
    return Variant(template_id=spec.template_id, kind=kind, contents=contents, expected=expected)


def oracle_facts(project_id: str, variant: Variant) -> list[Fact]:
    """Facts exactly as a perfect extractor would emit them (synthetic boxes, confidence 1.0)."""
    facts: list[Fact] = []

    def prov(c: DocContent, row: int) -> Provenance:
        y = 100.0 + 20 * row
        return Provenance(doc_id=c.doc_id, doc_type=c.doc_type, page=1,
                          bbox=BBox(x1=50, y1=y, x2=300, y2=y + 18), ocr_confidence=1.0,
                          extractor="oracle-v1")

    for c in variant.contents.values():
        facts.append(Fact(project_id=project_id, prop=Prop.DOC_REVISION, value=c.revision,
                          raw_text=c.revision, provenance=prov(c, -2)))
        for row, (bid, (w, d)) in enumerate(sorted(c.beams.items())):
            raw = format_id(bid, c.id_style)
            for prop, val in ((Prop.PRESENCE, True), (Prop.WIDTH, w), (Prop.DEPTH, d)):
                facts.append(Fact(project_id=project_id, prop=prop, component_id=raw, value=val,
                                  unit=None if prop == Prop.PRESENCE else c.unit, raw_text=raw,
                                  provenance=prov(c, row)))
        for row, (doc_id, rev) in enumerate(sorted(c.approved.items())):
            facts.append(Fact(project_id=project_id, prop=Prop.APPROVED_REVISION,
                              subject_doc_id=doc_id, value=rev, raw_text=rev,
                              provenance=prov(c, row)))
    return facts
