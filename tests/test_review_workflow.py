"""Tests for Phase 1 & 4: project workspace, human review workflow, and CSV export."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from specmismatch.api.routes import projects as projects_route
from specmismatch.api.routes import reviews as reviews_route

_test_app = FastAPI()
_test_app.include_router(projects_route.router)
_test_app.include_router(reviews_route.router)
from specmismatch.core import project_store as PS
from specmismatch.core import review as R
from specmismatch.core.schemas import DocType, Fact, Finding, FindingType, Prop, Provenance


def _seed_finding(run_dir: Path, project_id: str, finding_id: str = "f-001") -> None:
    prov = Provenance(doc_id="Drawing.pdf", doc_type=DocType.DRAWING, page=1, extractor="pdfplumber")
    fact = Fact(
        fact_id="fact-1",
        project_id=project_id,
        component_id="B07",
        prop=Prop.DEPTH,
        value=450.0,
        unit="mm",
        raw_text="B07 depth 450mm",
        provenance=prov,
    )
    finding = Finding(
        finding_id=finding_id,
        type=FindingType.DIMENSION_CONFLICT,
        project_id=project_id,
        subject="B07:depth",
        message="Drawing says 450mm, Schedule says 500mm",
        evidence=[fact],
    )
    (run_dir / "findings.json").write_text(
        json.dumps([finding.model_dump()], indent=2),
        encoding="utf-8",
    )


def test_project_review_workflow_and_csv_export(tmp_path, monkeypatch):
    monkeypatch.setattr(projects_route, "DATA_DIR", tmp_path)
    monkeypatch.setattr(reviews_route, "DATA_DIR", tmp_path)

    client = TestClient(_test_app)

    # 1. Create project
    resp = client.post("/api/projects", json={"name": "Tower Alpha", "tags": ["structural"]})
    assert resp.status_code == 201
    project_id = resp.json()["project_id"]

    # 2. Create run
    resp = client.post(f"/api/projects/{project_id}/runs", json={"label": "Rev A"})
    assert resp.status_code == 201
    run_id = resp.json()["run_id"]

    # 3. Seed synthetic finding
    rdir = PS.run_path(tmp_path, project_id, run_id)
    _seed_finding(rdir, project_id, "f-001")

    # 4. Submit review decision
    resp = client.post(
        f"/api/projects/{project_id}/runs/{run_id}/findings/f-001/review",
        json={"state": "confirmed", "reviewer": "alice", "note": "Verified on S-101"},
    )
    assert resp.status_code == 201
    assert resp.json()["current_state"] == "confirmed"

    # 5. Verify state persists on GET findings
    resp = client.get(f"/api/projects/{project_id}/runs/{run_id}/findings")
    assert resp.status_code == 200
    findings = resp.json()
    assert len(findings) == 1
    assert findings[0]["review_state"] == "confirmed"
    assert findings[0]["reviewed_by"] == "alice"

    # 6. Export CSV
    resp = client.get(f"/api/projects/{project_id}/runs/{run_id}/findings/export.csv")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "f-001" in resp.text
    assert "confirmed" in resp.text


def test_review_history_direct(tmp_path):
    rec = PS.create_project(tmp_path, "Direct Test")
    run_id, rdir = PS.new_run_for_project(tmp_path, rec.project_id)
    R.add_review_decision(
        rdir, "f-99", rec.project_id, run_id,
        reviewer="bob",
        state=R.ReviewState.DISMISSED,
        note="False positive on gridline",
    )
    hist = R.get_review_history(rdir, "f-99", rec.project_id, run_id)
    assert hist.current_state == R.ReviewState.DISMISSED
    assert len(hist.decisions) == 1


def test_demo_pool_run_findings_and_rfi_resolution(tmp_path, monkeypatch):
    """Verify synthesized demo project IDs resolve runs stored in DATA_DIR/runs/{run_id}."""
    monkeypatch.setattr(projects_route, "DATA_DIR", tmp_path)
    monkeypatch.setattr(reviews_route, "DATA_DIR", tmp_path)
    from specmismatch.api.routes import rfi as rfi_route
    monkeypatch.setattr(rfi_route, "DATA_DIR", tmp_path)

    demo_run_id = "2041f2445b71"
    rdir = tmp_path / "runs" / demo_run_id
    rdir.mkdir(parents=True)
    _seed_finding(rdir, "PRJ-2041F244", "f-demo-01")

    from specmismatch.api.app import app
    client = TestClient(app)
    resp = client.get(f"/api/projects/PRJ-2041F244/runs/{demo_run_id}/findings")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["finding_id"] == "f-demo-01"

    # Also verify RFI drafting works on the standalone demo run
    rfi_resp = client.post(
        f"/api/projects/PRJ-2041F244/runs/{demo_run_id}/findings/f-demo-01/rfi",
        json={"subject": "Depth Conflict", "description": "Check B01", "priority": "high", "raised_by": "eng"},
    )
    assert rfi_resp.status_code == 201
    assert "rfi_id" in rfi_resp.json()
