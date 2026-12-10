"""Tests for End-to-End Project Lifecycle Sandbox simulation engine and API."""
from fastapi.testclient import TestClient

from specmismatch.api.app import app
from specmismatch.core.lifecycle_sandbox import SandboxFaultInjection, run_lifecycle_simulation


def test_lifecycle_sandbox_progression_and_resolution():
    res = run_lifecycle_simulation(project_id="sandbox-p", run_id="sandbox-r", preset="commercial_3storey")
    assert len(res.stages) == 5

    s1, s2, s3, s4, s5 = res.stages
    # Stage 1: Clean design intent
    assert s1.active_inconsistencies_count == 0
    assert s1.cumulative_rework_exposure_usd == 0.0
    assert s1.handover_status == "IN_PROGRESS"

    # Stage 2 -> 4: Progressive inconsistencies & downstream impact
    assert s2.active_inconsistencies_count >= 1
    assert s3.active_inconsistencies_count > s2.active_inconsistencies_count
    assert s3.impacted_components_count > 0
    assert s4.active_inconsistencies_count >= s3.active_inconsistencies_count
    assert s4.cumulative_rework_exposure_usd > 0

    # Stage 5: Unresolved faults block handover
    assert s5.handover_status == "BLOCKED"

    # Resolving all faults unlocks Stage 5 handover
    res_clean = run_lifecycle_simulation(
        project_id="sandbox-p",
        run_id="sandbox-r",
        preset="commercial_3storey",
        resolve_all=True,
    )
    assert res_clean.stages[-1].handover_status == "READY"
    assert res_clean.stages[-1].active_inconsistencies_count == 0
    assert res_clean.stages[-1].cumulative_rework_exposure_usd == 0.0


def test_lifecycle_sandbox_api_endpoint():
    client = TestClient(app)

    res = client.post(
        "/api/projects/demo/runs/run-demo/3d/lifecycle-sandbox",
        json={"preset": "duplex_ifc", "resolve_all": False},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["building_name"] == "buildingSMART Duplex Apartment"
    assert len(data["stages"]) == 5
    assert data["stages"][0]["active_inconsistencies_count"] == 0
    assert data["stages"][4]["handover_status"] == "BLOCKED"

    # Custom fault injection
    custom_fault = SandboxFaultInjection(
        fault_id="FLT-TEST-99",
        stage=2,
        component_id="COL-G02",
        fault_type="material_downgrade",
        proposed_material="M20",
        rework_exposure_usd=5000.0,
    ).model_dump()
    res_custom = client.post(
        "/api/projects/demo/runs/run-demo/3d/lifecycle-sandbox",
        json={"preset": "duplex_ifc", "faults": [custom_fault], "resolve_all": False},
    )
    assert res_custom.status_code == 200
    cdata = res_custom.json()
    assert cdata["stages"][1]["cumulative_rework_exposure_usd"] == 5000.0
