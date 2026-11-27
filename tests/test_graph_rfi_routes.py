"""Tests for Phase 5 & 6 API routes: graph, impact, RFI, and revision timeline."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from specmismatch.api.routes import graph as graph_route
from specmismatch.api.routes import projects as projects_route
from specmismatch.api.routes import rfi as rfi_route

_test_app = FastAPI()
_test_app.include_router(projects_route.router)
_test_app.include_router(graph_route.router)
_test_app.include_router(rfi_route.router)
from specmismatch.core import project_store as PS
from specmismatch.core.schemas import DocType, Fact, Finding, FindingType, Prop, Provenance


def test_graph_impact_rfi_and_revisions_routes(tmp_path, monkeypatch):
    monkeypatch.setattr(projects_route, "DATA_DIR", tmp_path)
    monkeypatch.setattr(graph_route, "DATA_DIR", tmp_path)
    monkeypatch.setattr(rfi_route, "DATA_DIR", tmp_path)

    client = TestClient(_test_app)

    proj = client.post("/api/projects", json={"name": "Bridge Pier"}).json()
    pid = proj["project_id"]
    run = client.post(f"/api/projects/{pid}/runs", json={"label": "Rev 1"}).json()
    rid = run["run_id"]

    rdir = PS.run_path(tmp_path, pid, rid)
    prov = Provenance(doc_id="Drawing.pdf", doc_type=DocType.DRAWING, page=1, extractor="pdfplumber")
    fact = Fact(
        fact_id="f-1",
        project_id=pid,
        component_id="B07",
        prop=Prop.DEPTH,
        value=450.0,
        unit="mm",
        raw_text="B07 depth 450mm",
        provenance=prov,
    )
    finding = Finding(
        finding_id="find-001",
        type=FindingType.DIMENSION_CONFLICT,
        project_id=pid,
        subject="B07:depth",
        message="Depth mismatch on B07",
        evidence=[fact],
    )
    (rdir / "facts.json").write_text(json.dumps([fact.model_dump()]), encoding="utf-8")
    (rdir / "findings.json").write_text(json.dumps([finding.model_dump()]), encoding="utf-8")

    # Graph endpoint
    g_resp = client.get(f"/api/projects/{pid}/runs/{rid}/graph")
    assert g_resp.status_code == 200
    assert g_resp.json()["node_count"] >= 2

    # Impact endpoint
    i_resp = client.get(f"/api/projects/{pid}/runs/{rid}/impact/find-001")
    assert i_resp.status_code == 200
    assert "ESTIMATE ONLY" in i_resp.json()["disclaimer"]
    assert "Drawing.pdf" in i_resp.json()["documents_to_recheck"]

    # RFI create + patch + get
    rfi_post = client.post(
        f"/api/projects/{pid}/runs/{rid}/findings/find-001/rfi",
        json={"priority": "high", "raised_by": "alice"},
    )
    assert rfi_post.status_code == 201
    assert rfi_post.json()["status"] == "draft"
    assert (rdir / "rfi_find-001.md").exists()

    rfi_patch = client.patch(
        f"/api/projects/{pid}/runs/{rid}/findings/find-001/rfi",
        json={"status": "sent", "response_note": "Sent to structural engineer"},
    )
    assert rfi_patch.status_code == 200
    assert rfi_patch.json()["status"] == "sent"

    rfi_get = client.get(f"/api/projects/{pid}/runs/{rid}/findings/find-001/rfi")
    assert rfi_get.status_code == 200
    assert rfi_get.json()["response_note"] == "Sent to structural engineer"

    # Revisions timeline
    rev_resp = client.get(f"/api/projects/{pid}/revisions")
    assert rev_resp.status_code == 200
    assert rev_resp.json()["project_id"] == pid


def test_local_export_provider(tmp_path):
    from specmismatch.integrations.local import LocalExportProvider

    prov = LocalExportProvider(tmp_path / "cde_out")
    assert prov.health_check()["status"] == "ok"
    res = prov.push_finding({"finding_id": "f-42", "type": "dimension_conflict", "subject": "B07"})
    assert res["status"] == "exported"
    docs = prov.pull_documents("finding_")
    assert len(docs) == 1
    assert docs[0]["document_id"] == "finding_f-42"
