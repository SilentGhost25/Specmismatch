"""Tests for FastAPI backend application routes."""

from __future__ import annotations

import os
from pathlib import Path
from fastapi.testclient import TestClient

from specmismatch import store
from specmismatch.api.app import app
from specmismatch.core.schemas import DocType, Fact, Finding, FindingType, Prop, Provenance

client = TestClient(app)
DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["platform"] == "ConstructGraph Pro"
    assert data["version"] == "2.4.0"


def test_api_project_health_and_rfi_workflow():
    # 1. Create a temporary run with findings
    run_id, rdir = store.new_run(DATA_DIR)
    fact1 = Fact(
        project_id="PRJ-TEST",
        prop=Prop.DEPTH,
        component_id="B12",
        value=600.0,
        unit="mm",
        provenance=Provenance(doc_id="Drawing.pdf", doc_type=DocType.DRAWING, page=1, extractor="cad"),
    )
    fact2 = Fact(
        project_id="PRJ-TEST",
        prop=Prop.DEPTH,
        component_id="B12",
        value=500.0,
        unit="mm",
        provenance=Provenance(doc_id="Schedule.pdf", doc_type=DocType.SCHEDULE, page=1, extractor="cad"),
    )
    finding = Finding(
        finding_id="test-f1",
        type=FindingType.DIMENSION_CONFLICT,
        project_id="PRJ-TEST",
        subject="B12:depth",
        message="Beam B12 depth differs: 600mm vs 500mm.",
        evidence=[fact1, fact2],
    )
    store.save_facts(rdir, [fact1, fact2])
    store.save_findings(rdir, [finding])

    # 2. Test GET /api/project/health/{run_id}
    res_health = client.get(f"/api/project/health/{run_id}")
    assert res_health.status_code == 200
    health_data = res_health.json()
    assert health_data["conflict_count"] == 1
    assert health_data["total_components"] == 1
    assert health_data["health_score"] < 100

    # 3. Test POST /api/audit/rfi
    res_rfi = client.post("/api/audit/rfi", json={"run_id": run_id, "provider": "local"})
    assert res_rfi.status_code == 200
    rfi_data = res_rfi.json()
    assert "rfi_markdown" in rfi_data
    assert "REQUEST FOR INFORMATION (RFI)" in rfi_data["rfi_markdown"]
    assert "Discrepancy Schedule" in rfi_data["rfi_markdown"]


def test_api_benchmark_holdout_random():
    res = client.get("/api/benchmark/holdout/random")
    assert res.status_code == 200
    data = res.json()
    assert "run_id" in data
    assert "status" in data or "sample_name" in data


def test_api_benchmark_demo_and_golden_workflow():
    # 1. Test GET /api/benchmark/demo/scenarios
    res_scenarios = client.get("/api/benchmark/demo/scenarios")
    assert res_scenarios.status_code == 200
    scenarios = res_scenarios.json()
    assert len(scenarios) == 5
    assert any(s["id"] == "dimension_conflict" for s in scenarios)

    # 2. Test POST /api/benchmark/demo/load across all scenarios
    for scen in ["dimension_conflict", "clean", "unresolved_reference", "revision_conflict", "unit_variation"]:
        res_scen = client.post("/api/benchmark/demo/load", json={"scenario": scen})
        assert res_scen.status_code == 200, f"Demo scenario {scen} failed: {res_scen.text}"
        scen_data = res_scen.json()
        assert "run_id" in scen_data
        assert scen_data["scenario"] == scen
        assert len(scen_data["documents"]) > 0

    res_load_demo = client.post("/api/benchmark/demo/load", json={"scenario": "dimension_conflict"})
    assert res_load_demo.status_code == 200
    demo_data = res_load_demo.json()

    # Verify sheet rasterization endpoint returns valid PNG
    res_demo_sheet = client.get(f"/api/canvas/sheet/{demo_data['run_id']}/Drawing.pdf")
    assert res_demo_sheet.status_code == 200
    assert res_demo_sheet.headers["content-type"] == "image/png"
    assert len(res_demo_sheet.content) > 1000

    # Verify crop endpoint returns valid PNG patch
    res_crop = client.get(f"/api/canvas/crop/{demo_data['run_id']}/Drawing.pdf?x1=100&y1=100&x2=200&y2=200")
    assert res_crop.status_code == 200
    assert res_crop.headers["content-type"] == "image/png"
    assert len(res_crop.content) > 100

    # 3. Test GET /api/benchmark/golden/cases
    res_cases = client.get("/api/benchmark/golden/cases")
    assert res_cases.status_code == 200
    cases_data = res_cases.json()
    assert "blind_challenge_cases" in cases_data
    assert len(cases_data["blind_challenge_cases"]) == 6

    # 4. Test POST /api/benchmark/golden/load across ALL 6 golden holdout cases
    golden_cases = [
        "case_01_subtle_50mm_delta",
        "case_02_unit_invariance_control",
        "case_03_ghost_addendum_cloud",
        "case_04_omitted_schedule_mark",
        "case_05_permitshield_egress",
        "case_06_prebid_boq_dollar_gap",
    ]
    for cid in golden_cases:
        res_load_golden = client.post("/api/benchmark/golden/load", json={"case_id": cid})
        assert res_load_golden.status_code == 200, f"Failed on case {cid}: {res_load_golden.text}"
        g_data = res_load_golden.json()
        assert "run_id" in g_data
        assert "delta_metrics" in g_data
        assert len(g_data["documents"]) > 0

    res_load_golden = client.post("/api/benchmark/golden/load", json={"case_id": "case_01_subtle_50mm_delta"})
    golden_data = res_load_golden.json()
    assert golden_data["delta_metrics"]["ground_truth_matches"] is True
    assert golden_data["delta_metrics"]["macro_f1"] >= 0.99
    assert "Drawing.pdf" in golden_data["documents"]

    # Verify golden holdout sheet rasterization endpoint returns valid PNG
    res_golden_sheet = client.get(f"/api/canvas/sheet/{golden_data['run_id']}/Drawing.pdf")
    assert res_golden_sheet.status_code == 200
    assert res_golden_sheet.headers["content-type"] == "image/png"
    assert len(res_golden_sheet.content) > 1000

    # 5. Test POST /api/audit/remediate
    res_remediate = client.post("/api/audit/remediate", json={
        "run_id": golden_data["run_id"],
        "finding_id": golden_data["findings"][0]["finding_id"] if golden_data["findings"] else "f1",
    })
    assert res_remediate.status_code == 200
    rem_data = res_remediate.json()
    assert "root_cause_diagnosis" in rem_data
    assert "remediation_options" in rem_data
    assert len(rem_data["remediation_options"]) == 3
    assert "fixed_formats" in rem_data
    assert "corrected_schedule_row_csv" in rem_data["fixed_formats"]
    assert "corrected_cad_callout_dxf" in rem_data["fixed_formats"]

    # 6. Test POST /api/audit/patch_crop
    res_patch = client.post("/api/audit/patch_crop", json={
        "run_id": golden_data["run_id"],
        "finding_id": golden_data["findings"][0]["finding_id"] if golden_data["findings"] else "f1",
        "note": "Human inspection confirmed 550mm",
    })
    assert res_patch.status_code == 200


def test_core_image_quality_assessment():
    import numpy as np
    from specmismatch.core.quality import assess_patch_fidelity, compute_variance_of_laplacian

    # Synthetic sharp image (high variance checkerboard)
    sharp_img = np.zeros((100, 100), dtype=np.uint8)
    sharp_img[::2, ::2] = 255
    report_sharp = assess_patch_fidelity(sharp_img)
    assert report_sharp.is_blurry is False
    assert report_sharp.quality_status == "sharp"

    # Synthetic blurred image (flat/smooth gradient)
    blurred_img = np.ones((100, 100), dtype=np.uint8) * 128
    report_blur = assess_patch_fidelity(blurred_img)
    assert report_blur.is_blurry is True
    assert report_blur.quality_status == "unreadable"
    assert len(report_blur.rescan_recommendations) > 0


def test_api_upload_and_audit():
    p = DATA_DIR / "synthetic" / "pdf" / "T001" / "dimension_conflict" / "Drawing.pdf"
    if p.exists():
        with open(p, "rb") as f:
            res_upload = client.post("/api/project/upload", files=[("files", ("Drawing.pdf", f.read(), "application/pdf"))])
        assert res_upload.status_code == 200
        u_data = res_upload.json()
        assert "run_id" in u_data

        res_audit = client.post("/api/audit/run", json={"run_id": u_data["run_id"]})
        assert res_audit.status_code == 200
        a_data = res_audit.json()
        assert "facts_count" in a_data
        assert "findings_count" in a_data


def test_dynamic_autofix_simulation_duckdb_diqa_and_custom_generator():
    # 1. Procedurally generate a fresh blueprint package (ledger OOD family, dimension_conflict)
    res_gen = client.post("/api/benchmark/custom/generate", json={
        "family": "ledger",
        "kind": "dimension_conflict",
        "seed": 77,
        "n_beams": 8,
        "degradation": "none",
    })
    assert res_gen.status_code == 200, res_gen.text
    gdata = res_gen.json()
    run_id = gdata["run_id"]
    assert gdata["findings_count"] >= 1
    assert "takeoff_summary" in gdata
    assert "region_decisions" in gdata
    assert len(gdata["region_decisions"]) > 0
    assert "certificate_summary" in gdata

    dim_finding = next(f for f in gdata["findings"] if f["type"] == "dimension_conflict")
    fid = dim_finding["finding_id"]

    # 2. Option switching in remediate must produce distinct outputs
    rem_a = client.post("/api/audit/remediate", json={"run_id": run_id, "finding_id": fid, "selected_option": "opt_schedule_governs"}).json()
    rem_b = client.post("/api/audit/remediate", json={"run_id": run_id, "finding_id": fid, "selected_option": "opt_drawing_governs"}).json()
    assert rem_a["fixed_formats"]["corrected_schedule_row_csv"] != rem_b["fixed_formats"]["corrected_schedule_row_csv"]
    assert "(142.5 88.0)" not in rem_a["fixed_formats"]["corrected_cad_callout_dxf"]

    # 3. Live Visual Auto-Fix via PyMuPDF + Closed-Loop Re-Verification
    res_fix = client.post("/api/audit/apply_fix", json={
        "run_id": run_id,
        "finding_id": fid,
        "selected_option": "opt_schedule_governs",
    })
    assert res_fix.status_code == 200, res_fix.text
    fix_data = res_fix.json()
    assert fix_data["status"] == "applied"
    assert fix_data["patched_doc_id"].endswith("_PROPOSED_FIX.pdf")
    assert fix_data["closed_loop_verification"]["after_findings_count"] == 0
    assert fix_data["closed_loop_verification"]["resolved"] is True

    # Ensure patched PDF can be rasterized for Before/After UI viewer
    res_patched_img = client.get(f"/api/canvas/sheet/{run_id}/{fix_data['patched_doc_id']}")
    assert res_patched_img.status_code == 200
    assert res_patched_img.headers["content-type"] == "image/png"

    # 4. What-If Simulation sensitivity (large tolerance clears conflict; carbon mix updates CO2e)
    sim_loose = client.post("/api/audit/simulate", json={
        "run_id": run_id,
        "tol_mm": 500.0,
        "epd_mix": "recycled_rca",
        "concrete_rate_per_m3": 300.0,
    }).json()
    assert sim_loose["findings_count"] == 0
    assert sim_loose["takeoff_summary"]["totals"]["carbon_savings_vs_opc_kg"] > 0

    # 5. Live DuckDB read-only SQL query & write-protection check
    res_sql = client.post("/api/audit/query", json={
        "run_id": run_id,
        "sql": "SELECT doc_id, COUNT(*) AS cnt FROM facts GROUP BY doc_id",
    })
    assert res_sql.status_code == 200
    assert res_sql.json()["row_count"] >= 2

    res_bad_sql = client.post("/api/audit/query", json={"run_id": run_id, "sql": "DROP TABLE facts;"})
    assert res_bad_sql.status_code == 400

    # 6. DIQA sharpness & blur forensics abstention test
    res_diqa = client.get(f"/api/canvas/diqa/{run_id}/Drawing.pdf")
    assert res_diqa.status_code == 200
    assert res_diqa.json()["vol_score"] > 60.0

    ev_box = dim_finding["evidence"][0]["provenance"]["bbox"]
    res_for = client.post("/api/canvas/forensics", json={
        "run_id": run_id,
        "doc_id": "Drawing.pdf",
        "x1": ev_box["x1"],
        "y1": ev_box["y1"],
        "x2": ev_box["x2"],
        "y2": ev_box["y2"],
        "degrade_kind": "blur",
        "degrade_severity": 3,
        "restore_method": "dae",
    })
    assert res_for.status_code == 200
    fdata = res_for.json()
    assert fdata["diqa"]["vol_score"] < 60.0 or fdata["abstention_triggered"] is True

    # 7. SHA-256 Audit Certificate & Multi-Category Health check (BOQ scope gap must count as conflict)
    res_cert = client.get(f"/api/project/{run_id}/certificate")
    assert res_cert.status_code == 200
    assert len(res_cert.json()["chain_of_custody_root_sha256"]) == 64

    res_boq_case = client.post("/api/benchmark/golden/load", json={"case_id": "case_06_prebid_boq_dollar_gap"}).json()
    res_boq_health = client.get(f"/api/project/health/{res_boq_case['run_id']}").json()
    assert res_boq_health["conflict_count"] >= 1
    assert res_boq_health["health_score"] < 100


def test_plan_07_full_blueprints_units_rotations_plot_drift_and_gauntlet():
    """Verify compound ft-in, AISC W-shapes, multi-page meta, A1 sheet meta, full-suite load, and 5-suite gauntlet."""
    from specmismatch.core.units import parse_aisc_w_shape, parse_compound_ft_in_mm

    assert abs((parse_compound_ft_in_mm("1'-8\"") or 0.0) - 508.0) < 1e-3
    assert abs((parse_compound_ft_in_mm("1'-8 1/2\"") or 0.0) - 520.7) < 0.2
    w_shape = parse_aisc_w_shape("W16x36")
    assert w_shape is not None
    assert w_shape[0] > 150 and w_shape[1] > 350

    res_suites = client.get("/api/benchmark/full/suites")
    assert res_suites.status_code == 200
    suites = res_suites.json()
    assert len(suites) == 6

    # Load MegaBay A1 and verify /api/canvas/meta returns ISO A1 dimensions (~2384x1684 pt)
    res_mega = client.post("/api/benchmark/full/load", json={"suite_id": "MegaBay-A1-Structural"})
    assert res_mega.status_code == 200
    mega = res_mega.json()
    assert mega["findings_count"] >= 1
    mega_run_id = mega["run_id"]
    mega_pdf = next(d for d in mega["documents"] if "framing" in d.lower() and d.endswith(".pdf"))
    res_meta_a1 = client.get(f"/api/canvas/meta/{mega_run_id}/{mega_pdf}")
    assert res_meta_a1.status_code == 200
    a1_meta = res_meta_a1.json()
    assert a1_meta["pages"][0]["width_pt"] > 2000

    # Load MultiPage-Detail-Set and verify 4 pages in /api/canvas/meta + page=2 sheet PNG
    res_multi = client.post("/api/benchmark/full/load", json={"suite_id": "MultiPage-Detail-Set"})
    assert res_multi.status_code == 200
    multi = res_multi.json()
    multi_pdf = next(d for d in multi["documents"] if "structural" in d.lower() and d.endswith(".pdf"))
    res_meta_multi = client.get(f"/api/canvas/meta/{multi['run_id']}/{multi_pdf}")
    assert res_meta_multi.status_code == 200
    assert res_meta_multi.json()["page_count"] == 4
    res_page2 = client.get(f"/api/canvas/sheet/{multi['run_id']}/{multi_pdf}?page=2")
    assert res_page2.status_code == 200
    assert res_page2.headers["content-type"] == "image/png"

    # Run full 6-suite Stress-Test Gauntlet
    res_gauntlet = client.post("/api/benchmark/full/gauntlet")
    assert res_gauntlet.status_code == 200
    gdata = res_gauntlet.json()
    assert gdata["suites_run"] == 6
    assert gdata["overall_pass_rate"] >= 0.8


def test_plan_08_key_vault_arch_floorplan_and_autofix_reedit():
    """Verify persistent key vault status/save, architectural floorplan checks, and custom Auto-Fix re-edit."""
    from specmismatch.core.units import parse_dual_unit_mm_in

    dual = parse_dual_unit_mm_in('4330 [170 1/2"]')
    assert dual is not None
    assert dual[0] == 4330.0 and abs(dual[1] - 4330.7) < 0.2

    # 1. Key Vault status & local test endpoint
    res_st = client.get("/api/providers/status")
    assert res_st.status_code == 200
    assert "masked_keys" in res_st.json()

    res_test_local = client.post("/api/providers/test", json={"provider": "local"})
    assert res_test_local.status_code == 200
    assert res_test_local.json()["ok"] is True

    # 2. Architectural Floorplan Suite (ArchLayout-D1-Apartment)
    res_arch = client.post("/api/benchmark/full/load", json={"suite_id": "ArchLayout-D1-Apartment"})
    assert res_arch.status_code == 200
    arch = res_arch.json()
    arch_subjects = [f["subject"] for f in arch["findings"]]
    assert "LEGEND_ENVELOPE:CEILING" in arch_subjects
    assert "CHAIN_CLOSURE:NORTH-WALL" in arch_subjects
    assert "ROOM_AREA:MASTER BEDROOM" in arch_subjects

    # 3. Custom Re-Edit Auto-Fix on a Demo Conflict
    demo = client.post("/api/benchmark/demo/load", json={"scenario": "dimension_conflict"}).json()
    fid = demo["findings"][0]["finding_id"]
    res_reedit = client.post(
        "/api/audit/apply_fix",
        json={
            "run_id": demo["run_id"],
            "finding_id": fid,
            "selected_option": "opt_schedule_governs",
            "custom_width_mm": 300.0,
            "custom_depth_mm": 650.0,
            "custom_note": "ADDENDUM-04",
        },
    )
    assert res_reedit.status_code == 200
    rdata = res_reedit.json()
    assert "CUSTOM FIX" in rdata["cloud_label"]
    assert "ADDENDUM-04" in rdata["cloud_label"]





