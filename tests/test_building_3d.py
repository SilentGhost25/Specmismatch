"""Tests for 2D-to-3D Building Intelligence, Multi-Floor Twin, Revision Intelligence & What-If Simulator."""
from __future__ import annotations

from fastapi.testclient import TestClient

from specmismatch.api.app import app
from specmismatch.core.building_3d import (
    MATERIAL_CATALOG,
    build_building_3d_from_facts,
    generate_multi_floor_building_3d,
    generate_revision_intelligence_diff,
    generate_sample_building_3d,
    simulate_material_substitution,
    simulate_what_if_scenario,
)


def test_materials_catalog():
    assert "M30" in MATERIAL_CATALOG
    assert "M20" in MATERIAL_CATALOG
    assert MATERIAL_CATALOG["M30"]["characteristic_compressive_strength_mpa"] == 30.0
    assert MATERIAL_CATALOG["M20"]["characteristic_compressive_strength_mpa"] == 20.0


def test_multi_floor_building_generation_with_defects():
    sample_facts = [
        {
            "component_id": "B107",
            "prop": "depth",
            "value": 450.0,
            "unit": "mm",
            "provenance": {"doc_id": "Drawing-S102.pdf", "page": 1, "bbox": {"x1": 100, "y1": 200, "x2": 150, "y2": 250}},
        }
    ]
    sample_findings = [
        {
            "finding_id": "f-b107",
            "type": "dimension_conflict",
            "subject": "B107:depth",
            "message": "Drawing indicates 450mm depth vs Schedule 500mm depth",
        }
    ]
    model = build_building_3d_from_facts(
        project_id="p-1", run_id="r-1", facts=sample_facts, findings=sample_findings
    )
    assert model.total_area_sqm > 0
    assert len(model.components) >= 40  # Multi-floor has storeys with columns, beams, slabs, walls
    assert len(model.floors) >= 3
    assert model.boq_totals["total_concrete_m3"] > 0
    assert model.boq_totals["total_rebar_tonnes"] > 0

    b107 = next((c for c in model.components if c.id == "B107"), None)
    assert b107 is not None
    assert b107.has_defect is True
    assert "Drawing-S102.pdf" in b107.dimension_source.plan_2d
    assert b107.height == 0.45  # 450mm extracted from facts converted to meters
    assert "Schedule 500mm depth" in b107.defect_summary
    assert len(b107.connected_element_ids) > 0


def test_revision_intelligence_diff():
    model = generate_multi_floor_building_3d(project_id="p-1", run_id="r-1")
    diff = generate_revision_intelligence_diff(model, run_a_id="rev-a", run_b_id="rev-b")

    assert diff.total_components_analyzed > 0
    assert len(diff.added_components) >= 1
    assert len(diff.removed_components) >= 1
    assert len(diff.modified_components) >= 1
    assert len(diff.propagated_impacts) >= 1
    assert diff.boq_cost_variance_usd != 0.0

    # Verify B107 was identified as modified
    b107_mod = next((m for m in diff.modified_components if m["component_id"] == "B107"), None)
    assert b107_mod is not None
    assert "450mm" in b107_mod["modified_rev_b"]

    # Verify downstream deflection impact on SLAB-L1
    slab_impact = next((i for i in diff.propagated_impacts if i["target_component"] == "SLAB-L1"), None)
    assert slab_impact is not None
    assert "deflection" in slab_impact["impact_type"]


def test_what_if_dimension_simulation():
    model = generate_multi_floor_building_3d(project_id="p-1", run_id="r-1")

    # What if Girder B107 depth is reduced to 400mm?
    res = simulate_what_if_scenario(
        model=model,
        component_id="B107",
        action="modify_dimensions",
        proposed_depth_mm=400.0,
    )

    assert res.component_id == "B107"
    assert res.scenario_type == "modify_dimensions"
    assert res.risk_rating in ("high", "critical")
    assert any("deflection" in c.lower() for c in res.structural_consequences)
    assert any("ACI 318" in f or "IS 456" in f for f in res.code_compliance_flags)
    assert res.boq_leakage["potential_rework_exposure_usd"] > 0
    assert len(res.affected_components) > 0


def test_3d_api_endpoints():
    client = TestClient(app)

    # 1. Catalog
    res_cat = client.get("/api/projects/materials/catalog")
    assert res_cat.status_code == 200
    assert "M30" in res_cat.json()["available_grades"]

    # 2. 3D Multi-Floor Model
    res_model = client.get("/api/projects/demo/runs/run-demo/3d/model")
    assert res_model.status_code == 200
    mdata = res_model.json()
    assert len(mdata["components"]) > 0
    assert len(mdata["floors"]) >= 3
    assert "total_concrete_m3" in mdata["boq_totals"]
    assert "revision_summary" in mdata

    # 3. Revision Intelligence Endpoint
    res_rev = client.get("/api/projects/demo/runs/run-demo/3d/revision-intelligence?run_a=revA&run_b=revB")
    assert res_rev.status_code == 200
    rdata = res_rev.json()
    assert len(rdata["added_components"]) > 0
    assert len(rdata["modified_components"]) > 0
    assert len(rdata["propagated_impacts"]) > 0

    # 4. What-If Simulation Endpoint
    res_whatif = client.post(
        "/api/projects/demo/runs/run-demo/3d/what-if-simulate",
        json={"component_id": "B107", "action": "modify_dimensions", "proposed_depth_mm": 400.0},
    )
    assert res_whatif.status_code == 200
    wdata = res_whatif.json()
    assert wdata["component_id"] == "B107"
    assert len(wdata["code_compliance_flags"]) > 0
    assert len(wdata["structural_consequences"]) > 0
    assert wdata["boq_leakage"]["potential_rework_exposure_usd"] > 0

    # 5. Backward compatible substitution
    res_sub = client.post(
        "/api/projects/demo/runs/run-demo/3d/substitution",
        json={"component_id": "B101", "proposed_material": "M25"},
    )
    assert res_sub.status_code == 200
    sdata = res_sub.json()
    assert sdata["specified_material"] == "M30"
    assert sdata["proposed_material"] == "M25"
