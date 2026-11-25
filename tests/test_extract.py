"""Extractor logic with PERFECT OCR text: linking by geometry must reproduce the oracle facts."""

import pytest

pytest.importorskip("reportlab")

from specmismatch.core.metrics import score_findings  # noqa: E402
from specmismatch.core.rules import detect_mismatches  # noqa: E402
from specmismatch.extract import READ_CLASSES, Read, facts_from_reads  # noqa: E402
from specmismatch.ocr import OcrResult  # noqa: E402
from specmismatch.render.pdf import render_document  # noqa: E402
from specmismatch.synthetic import KINDS, generate_project, make_variant, oracle_facts  # noqa: E402


def _key(f):
    return (f.provenance.doc_id, f.prop.value, f.component_id, f.value, f.unit, f.subject_doc_id)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("idx", range(5))
def test_geometry_linking_with_perfect_reads(tmp_path, kind, idx):
    spec = generate_project(idx)
    variant = make_variant(spec, kind)
    facts = []
    for content in variant.contents.values():
        labels = render_document(content, spec, tmp_path / content.doc_id)
        reads = [Read(lab, OcrResult(lab.text, 1.0)) for lab in labels if lab.cls in READ_CLASSES]
        facts += facts_from_reads(spec.project_id, content.doc_type, reads, "perfect-ocr")
    assert {_key(f) for f in facts} == {_key(f) for f in oracle_facts(spec.project_id, variant)}
    sc = score_findings(detect_mismatches(facts), variant.expected)
    assert (sc["fp"], sc["fn"]) == (0, 0)


def test_unreadable_pieces_become_gaps_not_guesses(tmp_path):
    spec = generate_project(0)
    c = make_variant(spec, "clean").contents["schedule"]
    labels = render_document(c, spec, tmp_path / "s.pdf")
    reads = [Read(lab, OcrResult("?" if lab.cls == "unit_note" else lab.text, 0.2))
             for lab in labels if lab.cls in READ_CLASSES]
    facts = facts_from_reads(spec.project_id, c.doc_type, reads, "x")
    dims = [f for f in facts if f.prop.value in ("width", "depth")]
    assert dims and all(f.unit is None for f in dims)  # unit unreadable -> not guessed
