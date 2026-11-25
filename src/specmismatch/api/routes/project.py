"""Project, file management, health metrics, BOQ upload, and cryptographic PE audit certificates."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from pydantic import BaseModel

from ... import store
from ... import workflow as W
from ...audit.analytics import build_sha256_certificate, compute_run_bundle
from ...audit.budget import audit_budget_vs_takeoff, parse_boq_csv
from ...core.rules import RuleConfig, detect_mismatches
from ...core.schemas import DocType, Fact, Finding, FindingType, Prop, Provenance
from ...core.security import resolve_inside

router = APIRouter(prefix="/api/project", tags=["project"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data"))

CONFLICT_TYPES = {
    "dimension_conflict",
    "boq_scope_gap",
    "ibc_egress_violation",
    "unclouded_revision_change",
    "revision_inconsistency",
}
AMBIGUITY_TYPES = {
    "unit_ambiguity",
    "unresolved_match",
    "unresolved_reference",
    "unreadable_callout",
    "low_fidelity_scan",
    "revision_unverifiable",
}


class ProjectHealth(BaseModel):
    project_id: str
    health_score: int
    total_documents: int
    total_components: int
    conflict_count: int
    ambiguity_count: int
    verified_count: int
    engine_mode: str
    inference_latency_ms: float
    estimated_exposure_usd: float = 0.0
    carbon_variance_kg: float = 0.0
    diqa_avg_vol: float = 0.0
    duckdb_facts_count: int = 0


def _doc_paths_for_run(d: Path) -> dict[str, Path]:
    docs = W._docs(d)
    out: dict[str, Path] = {}
    for name in docs:
        try:
            out[name] = W._pdf(DATA_DIR, d, name)
        except Exception:
            cand = d / name
            if cand.is_file():
                out[name] = cand
    return out


@router.post("/upload")
async def upload_documents(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Ingest uploaded blueprint, schedule, register, CAD DXF, or BOQ files into a new project run."""
    run_id, run_path = store.new_run(DATA_DIR)

    saved_docs = []
    for f in files:
        if not f.filename:
            continue
        ext = Path(f.filename).suffix.lower()
        if ext not in {".pdf", ".dxf", ".csv", ".png", ".jpg"}:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

        dest = run_path / Path(f.filename).name
        content = await f.read()
        dest.write_bytes(content)

        if ext == ".pdf":
            try:
                res = W.ingest_document(DATA_DIR, str(dest.relative_to(DATA_DIR.resolve())), run_id=run_id)
                saved_docs.append({"filename": dest.name, "size_bytes": len(content), "doc_id": res["doc_id"]})
            except Exception as exc:
                saved_docs.append({"filename": dest.name, "size_bytes": len(content), "error": str(exc)})
        else:
            docs = W._docs(run_path)
            docs[dest.name] = str(dest.relative_to(DATA_DIR.resolve()))
            (run_path / "docs.json").write_text(json.dumps(docs, indent=1))
            saved_docs.append({"filename": dest.name, "size_bytes": len(content), "doc_id": dest.name})

    return {
        "run_id": run_id,
        "files_uploaded": len(saved_docs),
        "documents": saved_docs,
        "status": "ready_for_audit",
    }


@router.post("/{run_id}/upload_boq")
async def upload_boq_csv(run_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    """Upload a custom contractor BOQ CSV for an existing run and recompute commercial scope gaps."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    t0 = time.time()
    boq_path = d / "custom_boq.csv"
    boq_path.write_bytes(await file.read())
    boq_items = parse_boq_csv(boq_path)
    if not boq_items:
        raise HTTPException(status_code=400, detail="Could not parse any BOQ line items from uploaded CSV")

    facts = store.load_facts(d)
    base_findings = [f for f in store.load_findings(d) if f.type != FindingType.BOQ_SCOPE_GAP]
    gaps = audit_budget_vs_takeoff(facts, boq_items)

    gap_findings: list[Finding] = []
    for g in gaps:
        ev = [f for f in facts if f.component_id == g.component_id and f.provenance.bbox][:1]
        gap_findings.append(Finding(
            finding_id=f"f_boq_{g.component_id.lower()}",
            type=FindingType.BOQ_SCOPE_GAP,
            project_id=f"PRJ-{run_id[:8].upper()}",
            subject=f"{g.component_id}:takeoff",
            message=g.message,
            evidence=ev or facts[:1],
        ))

    all_findings = base_findings + gap_findings
    store.save_findings(d, all_findings)
    doc_paths = _doc_paths_for_run(d)
    elapsed_ms = (time.time() - t0) * 1000.0
    bundle = compute_run_bundle(
        run_id, d, doc_paths, facts, all_findings,
        elapsed_ms=elapsed_ms, tier_used="Vector FastPath + Custom BOQ Arbitrage",
    )

    return {
        "run_id": run_id,
        "boq_items_count": len(boq_items),
        "gaps_detected": len(gap_findings),
        "findings_count": len(all_findings),
        "findings": [f.model_dump(mode="json") for f in all_findings],
        **bundle,
    }


@router.get("/health/{run_id}")
async def get_project_health(run_id: str) -> ProjectHealth:
    """Return live multi-category project health, exposure, and persisted telemetry."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    findings = store.load_findings(d)
    facts = store.load_facts(d)

    conflicts = sum(1 for f in findings if f.type.value in CONFLICT_TYPES)
    ambiguities = sum(1 for f in findings if f.type.value in AMBIGUITY_TYPES)

    unique_components = {f.component_id for f in facts if f.component_id}
    total_comps = len(unique_components)

    score = 100
    if conflicts > 0:
        score -= min(65, conflicts * 15)
    if ambiguities > 0:
        score -= min(30, ambiguities * 10)
    score = max(10, score)

    telem_file = d / "telemetry.json"
    telem: dict[str, Any] = {}
    if telem_file.exists():
        try:
            telem = json.loads(telem_file.read_text(encoding="utf-8"))
        except Exception:
            telem = {}

    docs_dict = W._docs(d)
    return ProjectHealth(
        project_id=f"PRJ-{run_id[:8].upper()}",
        health_score=score,
        total_documents=len(docs_dict),
        total_components=total_comps,
        conflict_count=conflicts,
        ambiguity_count=ambiguities,
        verified_count=max(0, total_comps - conflicts - ambiguities),
        engine_mode=str(telem.get("tier_used") or "Vector-Native FastPath"),
        inference_latency_ms=float(telem.get("inference_latency_ms") or 0.0),
        estimated_exposure_usd=float(telem.get("estimated_exposure_usd") or 0.0),
        carbon_variance_kg=float(telem.get("carbon_variance_kg") or 0.0),
        diqa_avg_vol=float(telem.get("diqa_avg_vol") or 0.0),
        duckdb_facts_count=int(telem.get("duckdb_summary", {}).get("total_facts", len(facts))),
    )


@router.get("/{run_id}/certificate")
async def get_audit_certificate(run_id: str) -> dict[str, Any]:
    """Return cryptographic SHA-256 chain-of-custody evidence certificate for PE audit trail."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    cert_file = d / "certificate.json"
    if cert_file.exists():
        return json.loads(cert_file.read_text(encoding="utf-8"))

    facts = store.load_facts(d)
    findings = store.load_findings(d)
    cert = build_sha256_certificate(run_id, _doc_paths_for_run(d), facts, findings, {"normalize_ids": True, "convert_units": True})
    cert_file.write_text(json.dumps(cert, indent=2), encoding="utf-8")
    return cert


@router.get("/{run_id}/report")
async def get_html_evidence_report(run_id: str) -> Response:
    """Generate and serve standalone HTML visual evidence report via workflow.generate_report."""
    try:
        d = store.run_dir(DATA_DIR, run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    # Only include PDF docs registered cleanly for raster report
    res = W.generate_report(DATA_DIR, run_id)
    report_path = resolve_inside(DATA_DIR, res["report"], suffixes={".html"})
    return Response(content=report_path.read_text(encoding="utf-8"), media_type="text/html")
