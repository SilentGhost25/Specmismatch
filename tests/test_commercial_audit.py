"""Tests for Phase 2 commercial audit engines (Shark Hunter, PermitShield, Ghost Change Detector)."""

import pytest

from specmismatch.audit.budget import BOQItem, audit_budget_vs_takeoff
from specmismatch.audit.permit import check_ibc_egress_compliance
from specmismatch.audit.ghost import detect_ghost_changes
from specmismatch.core.schemas import BBox, DocType, Fact, Prop, Provenance


def test_budget_shark_hunter_detects_omission():
    prov = Provenance(doc_id="S-101.pdf", doc_type=DocType.DRAWING, page=1)
    facts = [
        Fact(project_id="PRJ-1", prop=Prop.WIDTH, component_id="B01", value=230, unit="mm", provenance=prov),
        Fact(project_id="PRJ-1", prop=Prop.DEPTH, component_id="B01", value=500, unit="mm", provenance=prov),
        Fact(project_id="PRJ-1", prop=Prop.WIDTH, component_id="B02", value=300, unit="mm", provenance=prov),
        Fact(project_id="PRJ-1", prop=Prop.DEPTH, component_id="B02", value=600, unit="mm", provenance=prov),
    ]

    boq = [
        BOQItem(item_code="B01", description="Beam B01", quantity=1.0, unit="ea", unit_rate=1500.0, total_amount=1500.0),
    ]

    discrepancies = audit_budget_vs_takeoff(facts, boq)
    assert len(discrepancies) == 1
    assert discrepancies[0].component_id == "B02"
    assert discrepancies[0].issue_type == "omitted_from_boq"
    assert discrepancies[0].estimated_cost_delta > 0


def test_permit_shield_egress_door_width():
    doors = [
        {"door_id": "D-101", "width_mm": 914.4},  # 36 in (valid)
        {"door_id": "D-102", "width_mm": 750.0},  # less than 812.8 mm (violation)
    ]

    issues = check_ibc_egress_compliance(doors)
    assert len(issues) == 1
    assert issues[0].element_id == "D-102"
    assert issues[0].rule_code == "IBC 1010.1.1"
    assert issues[0].severity == "CRITICAL"


def test_ghost_change_detector_unclouded_alteration():
    prov_a = Provenance(doc_id="S-101_RevA.pdf", doc_type=DocType.DRAWING, page=1, bbox=BBox(x1=10, y1=10, x2=50, y2=30))
    prov_b = Provenance(doc_id="S-101_RevB.pdf", doc_type=DocType.DRAWING, page=1, bbox=BBox(x1=10, y1=10, x2=50, y2=30))

    rev_a = [Fact(project_id="P", prop=Prop.DEPTH, component_id="B01", value=500, unit="mm", provenance=prov_a)]
    rev_b = [Fact(project_id="P", prop=Prop.DEPTH, component_id="B01", value=600, unit="mm", provenance=prov_b)]

    # Case 1: No revision clouds -> flagged as ghost change
    ghosts = detect_ghost_changes(rev_a, rev_b, revision_clouds=[])
    assert len(ghosts) == 1
    assert ghosts[0].change_type == "unclouded_depth_change"
    assert ghosts[0].is_clouded is False

    # Case 2: Cloud covers the coordinate -> not flagged
    cloud = BBox(x1=5, y1=5, x2=60, y2=40)
    ghosts_clouded = detect_ghost_changes(rev_a, rev_b, revision_clouds=[cloud])
    assert len(ghosts_clouded) == 0
