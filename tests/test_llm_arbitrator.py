import pytest
from specmismatch.core.schemas import BBox, DocType, Fact, Finding, FindingType, Prop, Provenance
from specmismatch.llm.arbitrator import draft_rfi, evaluate_arbitration, LocalDeterministicDraftsman


def make_test_finding() -> Finding:
    prov1 = Provenance(doc_id="D01", doc_type=DocType.DRAWING, page=1, bbox=BBox(x1=10, y1=10, x2=50, y2=30), extractor="rapidocr")
    prov2 = Provenance(doc_id="S01", doc_type=DocType.SCHEDULE, page=1, bbox=BBox(x1=20, y1=40, x2=60, y2=60), extractor="rapidocr")
    f1 = Fact(project_id="PRJ-TEST", prop=Prop.WIDTH, component_id="B101", value=250.0, unit="mm", provenance=prov1)
    f2 = Fact(project_id="PRJ-TEST", prop=Prop.WIDTH, component_id="B101", value=300.0, unit="mm", provenance=prov2)
    return Finding(
        finding_id="FND-001",
        project_id="PRJ-TEST",
        type=FindingType.DIMENSION_CONFLICT,
        subject="B101",
        message="Dimension conflict for B101 width: drawing specifies 250.0 mm vs schedule specifies 300.0 mm",
        evidence=[f1, f2],
        low_confidence=False,
    )


def test_offline_local_rfi_drafting():
    finding = make_test_finding()
    draftsman = LocalDeterministicDraftsman()
    rfi_text = draftsman.draft([finding], project_id="PRJ-2026-X")

    assert "REQUEST FOR INFORMATION" in rfi_text
    assert "PRJ-2026-X" in rfi_text
    assert "B101" in rfi_text
    assert "250.0" in rfi_text and "300.0" in rfi_text
    assert "DIMENSION_CONFLICT" in rfi_text or "Dimension conflict" in rfi_text


def test_arbitrator_cascade_offline():
    finding = make_test_finding()
    # When no API keys are provided in environment, draft_rfi automatically uses local offline generator
    rfi = draft_rfi([finding], project_id="PRJ-TEST")
    assert "REQUEST FOR INFORMATION" in rfi
    assert "B101" in rfi

    arb = evaluate_arbitration([finding])
    assert arb["total_findings"] == 1
    assert arb["status"] == "REVIEW_REQUIRED"
    assert "B101" in arb["summary"]
