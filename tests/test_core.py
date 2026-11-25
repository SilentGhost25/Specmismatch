import pytest

from specmismatch.core.entities import normalize_beam_id
from specmismatch.core.graph import build_graph, graph_summary
from specmismatch.core.metrics import bootstrap_ci, cer, prf, restoration_effect, score_findings
from specmismatch.core.rules import RuleConfig, detect_mismatches
from specmismatch.core.schemas import (
    BBox, DocType, Fact, FindingType, Prop, Provenance,
)
from specmismatch.core.security import resolve_inside
from specmismatch.core.splits import assert_no_leakage, assign_splits
from specmismatch.core.units import UnitError, to_mm
from specmismatch.synthetic import KINDS, generate_project, make_variant, oracle_facts


def test_units():
    assert to_mm(0.45, "m") == pytest.approx(450)
    assert to_mm(45, "cm") == pytest.approx(450)
    with pytest.raises(UnitError):
        to_mm(450, None)
    with pytest.raises(UnitError):
        to_mm(450, "furlong")


def test_normalize_id():
    assert normalize_beam_id("b-12") == "B12"
    assert normalize_beam_id("B 1") == "B01"
    assert normalize_beam_id("B12") == "B12"
    assert normalize_beam_id("BI2") is None  # OCR confusion is NOT repaired
    assert normalize_beam_id("hello world") is None
    assert normalize_beam_id(None) is None


def test_bbox_validation():
    with pytest.raises(ValueError):
        BBox(x1=10, y1=0, x2=5, y2=5)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("idx", range(0, 10))
def test_rules_match_ground_truth_on_oracle_facts(kind, idx):
    spec = generate_project(idx)
    v = make_variant(spec, kind)
    found = detect_mismatches(oracle_facts(spec.project_id, v))
    sc = score_findings(found, v.expected)
    assert (sc["fp"], sc["fn"]) == (0, 0), (kind, [(f.type, f.subject) for f in found])


def test_exact_baseline_false_alarms_on_unit_variation():
    spec = generate_project(0)
    v = make_variant(spec, "unit_variation", style_noise=0.0)
    facts = oracle_facts(spec.project_id, v)
    assert detect_mismatches(facts) == []
    assert detect_mismatches(facts, RuleConfig(normalize_ids=False, convert_units=False))


def test_every_finding_has_provenance():
    spec = generate_project(3)
    for kind in KINDS:
        for f in detect_mismatches(oracle_facts(spec.project_id, make_variant(spec, kind))):
            assert f.evidence and f.status == "needs_human_review"
            assert all(e.provenance.doc_id and e.provenance.page >= 1 for e in f.evidence)


def _fact(comp, prop, value, unit, doc, dtype=DocType.SCHEDULE, conf=1.0):
    return Fact(project_id="P", prop=prop, component_id=comp, value=value, unit=unit,
                provenance=Provenance(doc_id=doc, doc_type=dtype, page=1, ocr_confidence=conf))


def test_no_guessing_on_unmatchable_id():
    facts = [_fact("B12", Prop.DEPTH, 500, "mm", "D", DocType.DRAWING),
             _fact("BI2", Prop.DEPTH, 600, "mm", "S")]  # OCR read "I" for "1"
    kinds = {f.type for f in detect_mismatches(facts)}
    assert FindingType.UNRESOLVED_MATCH in kinds
    assert FindingType.DIMENSION_CONFLICT not in kinds  # never compared unrelated values


def test_missing_unit_is_not_guessed():
    facts = [_fact("B12", Prop.DEPTH, 500, "mm", "D", DocType.DRAWING),
             _fact("B12", Prop.DEPTH, 500, None, "S")]
    kinds = {f.type for f in detect_mismatches(facts)}
    assert kinds == {FindingType.UNIT_AMBIGUITY}


def test_revision_without_register_does_not_pick_a_winner():
    facts = [_fact(None, Prop.DOC_REVISION, "R1", None, "D", DocType.DRAWING),
             _fact(None, Prop.DOC_REVISION, "R2", None, "S")]
    out = detect_mismatches(facts)
    assert [f.type for f in out] == [FindingType.REVISION_UNVERIFIABLE]


def test_low_confidence_flag():
    facts = [_fact("B12", Prop.DEPTH, 500, "mm", "D", DocType.DRAWING, conf=0.3),
             _fact("B12", Prop.DEPTH, 600, "mm", "S")]
    assert detect_mismatches(facts)[0].low_confidence is True


def test_graph_builds():
    spec = generate_project(1)
    g = build_graph(oracle_facts(spec.project_id, make_variant(spec, "clean")))
    s = graph_summary(g)
    assert s["beam"] == len(spec.beams) and s["document"] == 3


def test_splits_no_leakage_and_ood_holdout():
    specs = [generate_project(i) for i in range(100)]
    sp = assign_splits({s.template_id: s.family for s in specs}, holdout_family="ledger")
    assert {sp[s.template_id] for s in specs if s.family == "ledger"} == {"ood"}
    assert all(sp[s.template_id] != "ood" for s in specs if s.family != "ledger")
    assert_no_leakage((f"{s.template_id}-{k}", s.template_id, sp[s.template_id])
                      for s in specs for k in KINDS)
    with pytest.raises(AssertionError):
        assert_no_leakage([("a", "T1", "train"), ("b", "T1", "test")])


def test_generator_is_deterministic():
    assert generate_project(7, seed=1) == generate_project(7, seed=1)
    assert make_variant(generate_project(7), "dimension_conflict") == \
        make_variant(generate_project(7), "dimension_conflict")


def test_path_allowlist(tmp_path):
    (tmp_path / "ok.json").write_text("{}")
    assert resolve_inside(tmp_path, "ok.json").name == "ok.json"
    with pytest.raises(PermissionError):
        resolve_inside(tmp_path, "../etc/passwd")
    with pytest.raises(PermissionError):
        resolve_inside(tmp_path, "run.exe")


def test_metrics():
    assert cer("500", "600") == pytest.approx(1 / 3)
    r = restoration_effect(["500", "450"], ["5?0", "450"], ["500", "480"])
    assert (r["fixed"], r["broken"]) == (1, 1)
    assert prf(8, 2, 0)["recall"] == 1.0
    mean, lo, hi = bootstrap_ci([0.8, 0.9, 1.0, 0.85])
    assert lo <= mean <= hi
