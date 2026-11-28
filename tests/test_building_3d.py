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

    # 6. IFC Benchmarks & Ingestion
    res_bench = client.get("/api/projects/benchmarks/ifc")
    assert res_bench.status_code == 200
    assert any(b["id"] == "duplex_apartment" for b in res_bench.json()["benchmarks"])

    res_ifc = client.post(
        "/api/projects/demo/runs/run-demo/3d/import-ifc",
        json={"benchmark_id": "duplex_apartment"},
    )
    assert res_ifc.status_code == 200
    ifc_data = res_ifc.json()
    assert ifc_data["building_name"] == "buildingSMART Duplex Apartment"
    assert ifc_data["story_count"] == 2
    assert len(ifc_data["components"]) >= 10


def test_dynamic_twin_changes_shape_by_run_and_file():
    """Verify that different files and runs produce distinct 3D models with different shapes and components."""
    client = TestClient(app)

    # Run 1: 00055c6ec3f5 (6 beams: B01-B06 with defect on B05)
    res_00055 = client.get("/api/projects/00055c6ec3f5/runs/00055c6ec3f5/3d/model")
    assert res_00055.status_code == 200
    m_00055 = res_00055.json()

    # Run 2: 04c4f57a6aab (30 beams: B01-B30 with multiple findings)
    res_04c4 = client.get("/api/projects/04c4f57a6aab/runs/04c4f57a6aab/3d/model")
    assert res_04c4.status_code == 200
    m_04c4 = res_04c4.json()

    # Verify that the two models have different shapes, dimensions, and component counts
    assert len(m_00055["components"]) != len(m_04c4["components"])
    assert m_00055["total_area_sqm"] != m_04c4["total_area_sqm"]
    assert m_00055["boq_totals"]["total_concrete_m3"] != m_04c4["boq_totals"]["total_concrete_m3"]

    # Run 2 has 30 beams, so its component count is substantially larger
    assert len(m_04c4["components"]) > len(m_00055["components"])

    # Run 1 has a defect on B05
    b05_comp = next((c for c in m_00055["components"] if c["id"] == "B05"), None)
    assert b05_comp is not None
    assert b05_comp["has_defect"] is True
    assert "B05" in b05_comp["defect_summary"]

    # Verify building name reflects dynamic extracted components
    assert "Dynamic Twin" in m_00055["building_name"]
    assert "Dynamic Twin" in m_04c4["building_name"]


def test_dynamic_twin_custom_extracted_geometry():
    """Test procedural geometry generation from custom fact coordinates."""
    custom_facts = [
        {"component_id": "B01", "prop": "width", "value": 300.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 100, "y1": 100, "x2": 500, "y2": 150}}},
        {"component_id": "B01", "prop": "depth", "value": 500.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 100, "y1": 100, "x2": 500, "y2": 150}}},
        {"component_id": "B02", "prop": "width", "value": 300.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 600, "y1": 100, "x2": 1000, "y2": 150}}},
        {"component_id": "B02", "prop": "depth", "value": 500.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 600, "y1": 100, "x2": 1000, "y2": 150}}},
        {"component_id": "B03", "prop": "width", "value": 300.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 100, "y1": 500, "x2": 500, "y2": 550}}},
        {"component_id": "B03", "prop": "depth", "value": 500.0, "provenance": {"doc_id": "Plan.pdf", "doc_type": "drawing", "page": 1, "bbox": {"x1": 100, "y1": 500, "x2": 500, "y2": 550}}},
    ]
    custom_findings = [
        {"finding_id": "def-1", "type": "dimension_conflict", "subject": "B01:depth", "message": "B01 depth conflict detected"}
    ]

    model = build_building_3d_from_facts(
        project_id="test-custom",
        run_id="run-custom",
        facts=custom_facts,
        findings=custom_findings,
    )

    assert "Dynamic Twin" in model.building_name
    assert model.defect_count == 1
    b01 = next(c for c in model.components if c.id == "B01")
    assert b01.has_defect is True
    assert b01.height == 0.5  # 500mm converted to meters
    assert b01.width > 0.3
    # Check that columns and slabs were procedurally added
    col_count = sum(1 for c in model.components if c.type == "column")
    slab_count = sum(1 for c in model.components if c.type == "slab")
    assert col_count > 0
    assert slab_count > 0


def test_specification_requirement_extraction_and_mapping():
    """Verify that specification clauses extract into structured requirements and map to components."""
    from specmismatch.core.requirements import (
        extract_specification_requirements,
        map_requirements_to_components,
    )

    spec_text = """
    SECTION 03 30 00 - CAST-IN-PLACE CONCRETE
    Part 2 - Products
    2.1 Concrete Mixes
    Clause 5.2.1: All primary framing beams shall be cast with Grade M30 concrete.
    Clause 5.2.2: Structural columns shall have minimum compressive strength M30.
    Clause 5.2.3: Deformed steel reinforcement bars shall be Fe500 TMT.
    2.2 Fire Safety Requirements
    Article 3.1: Structural floor beams and columns shall maintain a 2-hour fire resistance rating.
    """

    reqs = extract_specification_requirements(spec_text, doc_id="Structural_Spec.pdf", page=14)
    assert len(reqs) >= 3

    # Verify M30 requirement extracted
    m30_req = next((r for r in reqs if r.required_value == "M30" and r.component_type == "beam"), None)
    assert m30_req is not None
    assert m30_req.property_name == "concrete_grade"
    assert "033000" in m30_req.source_clause or "5.2.1" in m30_req.source_clause
    assert m30_req.extraction_confidence >= 0.9

    # Verify Fe500 steel requirement extracted
    fe500_req = next((r for r in reqs if r.required_value == "FE500"), None)
    assert fe500_req is not None
    assert fe500_req.property_name == "steel_grade"

    # Verify 2-hour fire rating extracted
    fire_req = next((r for r in reqs if r.property_name == "fire_rating_hours"), None)
    assert fire_req is not None
    assert fire_req.required_value == 2.0

    # Test Component Mapping
    components = ["B01", "B07", "COL-01", "SLAB-01"]
    mappings = map_requirements_to_components(components, reqs)
    assert len(mappings) >= 4

    b07_mappings = [m for m in mappings if m.component_id == "B07"]
    assert len(b07_mappings) > 0
    assert any(m.specified_value == "M30" for m in b07_mappings)
    assert all(m.mapping_status == "VERIFIED" for m in b07_mappings if m.specified_value in ("M30", "FE500", 2.0))


def test_material_aware_3d_model_properties_and_modes():
    """Verify material categories, visual properties, and explicit model modes."""
    client = TestClient(app)

    # 1. Check catalog exposes material categories and visuals
    res_cat = client.get("/api/projects/materials/catalog")
    assert res_cat.status_code == 200
    catalog = res_cat.json()["catalog"]
    assert "M30" in catalog
    assert "visual" in catalog["M30"]
    assert catalog["M30"]["visual"]["color"] is not None

    # 2. Check 3D model returns model_mode and material_distribution
    res_model = client.get("/api/projects/04c4f57a6aab/runs/04c4f57a6aab/3d/model")
    assert res_model.status_code == 200
    m = res_model.json()
    assert m["model_mode"] == "extracted"
    assert "material_distribution" in m
    assert m["material_distribution"]["concrete"] > 0
    first_beam = m["components"][0]
    assert "material_visual" in first_beam
    assert "mapping_status" in first_beam
    assert first_beam["mapping_status"] == "VERIFIED"


