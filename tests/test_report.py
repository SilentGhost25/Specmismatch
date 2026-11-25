import numpy as np

from specmismatch.core.schemas import BBox, DocType, Fact, Finding, FindingType, Prop, Provenance
from specmismatch.report import build_report
from specmismatch.store import load_findings, new_run, run_dir, save_findings


def _f(doc, v, conf=0.9):
    return Fact(project_id="P1", prop=Prop.WIDTH, component_id="B1", value=v, unit="mm", raw_text=f"{v}",
                provenance=Provenance(doc_id=doc, doc_type=DocType.SCHEDULE, page=1,
                                      bbox=BBox(x1=50, y1=50, x2=90, y2=62), ocr_confidence=conf))


def _finding():
    return Finding(finding_id="F1", type=FindingType.DIMENSION_CONFLICT, project_id="P1", subject="B1:width",
                   message="Width differs <b>", evidence=[_f("a.pdf", 300), _f("b.pdf", 350, 0.3)], low_confidence=True)


def test_report_is_self_contained_escaped_and_marked_for_review():
    page = np.full((800, 600), 255, np.uint8)
    h = build_report([_finding()], {"a.pdf": (page, 100), "b.pdf": (page, 100)}, warnings=["no register"])
    assert "data:image/png;base64," in h and "http://" not in h and "https://" not in h
    assert "Width differs &lt;b&gt;" in h and "For human review" in h and "low confidence" in h and "no register" in h
    assert "approved" in h.lower()  # states that nothing is approved


def test_empty_report_and_store_roundtrip(tmp_path):
    assert "No potential mismatches" in build_report([], {})
    rid, d = new_run(tmp_path)
    save_findings(d, [_finding()])
    assert load_findings(run_dir(tmp_path, rid))[0].finding_id == "F1"


def test_run_id_cannot_be_a_path(tmp_path):
    import pytest
    with pytest.raises(PermissionError):
        run_dir(tmp_path, "../../etc")
