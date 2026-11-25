import pytest

pytest.importorskip("reportlab")
pytest.importorskip("pdfplumber")
pytest.importorskip("pypdfium2")

from specmismatch.core.metrics import score_findings  # noqa: E402
from specmismatch.core.rules import detect_mismatches  # noqa: E402
from specmismatch.render.dataset import (  # noqa: E402
    generate_dataset, load_manifest, validate_dataset,
)
from specmismatch.render.labels import facts_from_labels  # noqa: E402
from specmismatch.render.pdf import render_document  # noqa: E402
from specmismatch.render.raster import crop, rasterize  # noqa: E402
from specmismatch.render.validate import validate_pdf_labels  # noqa: E402
from specmismatch.synthetic import KINDS, generate_project, make_variant, oracle_facts  # noqa: E402


def _key(f):
    return (f.provenance.doc_id, f.prop.value, f.component_id, f.value, f.unit, f.subject_doc_id)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("idx", range(5))  # one template per layout family
def test_render_validates_and_matches_oracle(tmp_path, kind, idx):
    spec = generate_project(idx)
    variant = make_variant(spec, kind)
    facts = []
    for content in variant.contents.values():
        pdf = tmp_path / content.doc_id
        labels = render_document(content, spec, pdf)
        assert validate_pdf_labels(pdf, labels) == []
        facts += facts_from_labels(spec.project_id, content.doc_type, labels)
    assert {_key(f) for f in facts} == {_key(f) for f in oracle_facts(spec.project_id, variant)}
    sc = score_findings(detect_mismatches(facts), variant.expected)
    assert (sc["fp"], sc["fn"]) == (0, 0)


def test_render_is_byte_deterministic(tmp_path):
    spec = generate_project(2)
    c = make_variant(spec, "clean").contents["schedule"]
    render_document(c, spec, tmp_path / "a.pdf")
    render_document(c, spec, tmp_path / "b.pdf")
    assert (tmp_path / "a.pdf").read_bytes() == (tmp_path / "b.pdf").read_bytes()


def test_validator_catches_a_wrong_box(tmp_path):
    spec = generate_project(0)
    c = make_variant(spec, "clean").contents["schedule"]
    labels = render_document(c, spec, tmp_path / "s.pdf")
    k = next(i for i, lab in enumerate(labels) if lab.cls == "dimension")
    labels[k].bbox.x1 += 60
    labels[k].bbox.x2 += 60
    assert validate_pdf_labels(tmp_path / "s.pdf", labels)


def test_raster_crop_contains_ink(tmp_path):
    spec = generate_project(0)
    c = make_variant(spec, "clean").contents["schedule"]
    labels = render_document(c, spec, tmp_path / "s.pdf")
    img = rasterize(tmp_path / "s.pdf", dpi=200)
    assert img.shape == (round(595.28 * 200 / 72), round(841.89 * 200 / 72))
    lab = next(x for x in labels if x.cls == "dimension")
    patch = crop(img, lab.bbox, 200)
    assert patch.min() < 80 and patch.mean() < 250  # dark text on white


def test_dataset_roundtrip_and_leakage(tmp_path):
    generate_dataset(tmp_path, n_templates=10)  # includes 2 'ledger' (OOD) templates
    rows = load_manifest(tmp_path)
    assert len(rows) == 10 * len(KINDS)
    assert {r["split"] for r in rows if r["family"] == "ledger"} == {"ood"}
    assert validate_dataset(tmp_path) == []
