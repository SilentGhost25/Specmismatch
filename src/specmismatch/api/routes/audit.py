"""Audit execution, live What-If simulation, DuckDB SQL explorer, Auto-Fix redraw & RFI drafting routes."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ... import store
from ... import workflow as W
from ...audit.analytics import compute_run_bundle
from ...audit.pdf_patcher import apply_visual_autofix
from ...audit.permit import check_ibc_egress_compliance
from ...audit.remediation import synthesize_remediation
from ...cad.fast_path import extract_fast_path
from ...core.duck_graph import DuckGraphEngine
from ...core.key_vault import get_effective_key, load_vault
from ...core.rules import RuleConfig, detect_mismatches
from ...core.schemas import Fact, Finding, FindingType
from ...llm.arbitrator import draft_rfi_with_meta

router = APIRouter(prefix="/api/audit", tags=["audit"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data"))


def _doc_paths(d: Path) -> dict[str, Path]:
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


class AuditRunRequest(BaseModel):
    run_id: str
    classifier: str = "regex"
    use_vector_fast_path: bool = True
    normalize_ids: bool = True
    convert_units: bool = True
    tol_mm: float = 0.5
    concrete_rate_per_m3: float = 220.0
    assumed_span_m: float = 6.0
    epd_mix: str = "opc_c30"


class SimulateRequest(BaseModel):
    run_id: str
    normalize_ids: bool = True
    convert_units: bool = True
    tol_mm: float = 0.5
    concrete_rate_per_m3: float = 220.0
    assumed_span_m: float = 6.0
    epd_mix: str = "opc_c30"
    ibc_occupancy_gt_50: bool = True


class RFIDraftRequest(BaseModel):
    run_id: str
    recipient: str = "Structural Engineer of Record (SEOR)"
    provider: str = "local"
    api_key: str | None = None


@router.post("/run")
async def run_audit(req: AuditRunRequest) -> dict[str, Any]:
    """Execute two-tier audit engine and compute full analytics, carbon, region ledger & SHA-256 packet."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    docs = W._docs(d)
    if not docs:
        raise HTTPException(status_code=400, detail="No documents registered in this run")

    t0 = time.time()
    all_facts: list[Fact] = []
    vector_fast_used = False
    doc_paths = _doc_paths(d)

    # Tier 1: Try Vector Fast Path across PDF & DXF
    if req.use_vector_fast_path:
        for doc_name, full_path in doc_paths.items():
            if full_path.suffix.lower() in {".pdf", ".dxf"}:
                v_facts = extract_fast_path(full_path, project_id=f"PRJ-{req.run_id[:8].upper()}")
                all_facts.extend(v_facts)
        if all_facts:
            vector_fast_used = True

    # Tier 2: Perceptual Fallback if fast path yielded no component facts
    if not any(f.component_id for f in all_facts):
        W.extract_facts(DATA_DIR, req.run_id, classifier=req.classifier)
        all_facts = store.load_facts(d)
        vector_fast_used = False
    else:
        store.save_facts(d, all_facts)

    cfg = RuleConfig(normalize_ids=req.normalize_ids, convert_units=req.convert_units, tol_mm=req.tol_mm)
    findings = detect_mismatches(all_facts, cfg)

    # Run DXF-vs-PDF plot drift, Shapely architectural egress & floorplan checks when applicable
    from ...audit.arch_checks import run_architectural_floorplan_checks
    from ...audit.vector_checks import detect_dxf_pdf_plot_drift, detect_vector_egress_pinches
    dxf_facts = [f for f in all_facts if f.provenance.doc_id.lower().endswith(".dxf")]
    pdf_facts = [f for f in all_facts if f.provenance.doc_id.lower().endswith(".pdf")]
    for doc_name, full_path in doc_paths.items():
        lname = doc_name.lower()
        if full_path.suffix.lower() == ".pdf" and any(k in lname for k in ("arch", "apartment", "floorplan", "layout")):
            findings.extend(run_architectural_floorplan_checks(full_path, project_id=f"PRJ-{req.run_id[:8].upper()}", tol_mm=max(1.0, req.tol_mm)))
    if dxf_facts and pdf_facts:
        findings.extend(detect_dxf_pdf_plot_drift(dxf_facts, pdf_facts, f"PRJ-{req.run_id[:8].upper()}"))
    for dname, fpath in doc_paths.items():
        if fpath.suffix.lower() == ".pdf" and ("egress" in dname.lower() or "a-101" in dname.lower()):
            findings.extend(detect_vector_egress_pinches(fpath, f"PRJ-{req.run_id[:8].upper()}"))

    store.save_findings(d, findings)

    elapsed_ms = (time.time() - t0) * 1000.0
    tier_used = "Vector-Native FastPath" if vector_fast_used else f"Perceptual {req.classifier.upper()} Pipeline"
    bundle = compute_run_bundle(
        req.run_id, d, doc_paths, all_facts, findings,
        elapsed_ms=elapsed_ms,
        tier_used=tier_used,
        rule_cfg={"normalize_ids": req.normalize_ids, "convert_units": req.convert_units, "tol_mm": req.tol_mm},
        concrete_rate_per_m3=req.concrete_rate_per_m3,
        assumed_span_m=req.assumed_span_m,
        epd_mix=req.epd_mix,
    )

    return {
        "run_id": req.run_id,
        "facts_count": len(all_facts),
        "findings_count": len(findings),
        "findings": [f.model_dump(mode="json") for f in findings],
        "tier_used": tier_used,
        **bundle,
    }


@router.post("/simulate")
async def simulate_what_if(req: SimulateRequest) -> dict[str, Any]:
    """Sub-20ms stateless What-If parameter simulation over extracted facts (zero PDF re-parsing)."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    t0 = time.time()
    all_facts = store.load_facts(d)
    existing_special = [
        f for f in store.load_findings(d)
        if f.type in (FindingType.BOQ_SCOPE_GAP, FindingType.IBC_EGRESS_VIOLATION, FindingType.UNCLOUDED_REVISION_CHANGE)
    ]

    # Dynamic IBC occupancy gating when special corridor findings are present
    filtered_special: list[Finding] = []
    for sp in existing_special:
        if sp.type == FindingType.IBC_EGRESS_VIOLATION and not req.ibc_occupancy_gt_50:
            # Under occupancy <= 50, IBC §1020.2 min corridor width reduces from 44" (1117.6mm) to 36" (914.4mm)
            ev_val = sp.evidence[0].value if sp.evidence and isinstance(sp.evidence[0].value, (int, float)) else 1016.0
            if float(ev_val) >= 914.4:
                continue
        filtered_special.append(sp)

    cfg = RuleConfig(normalize_ids=req.normalize_ids, convert_units=req.convert_units, tol_mm=req.tol_mm)
    rule_findings = detect_mismatches(all_facts, cfg)
    combined = filtered_special + rule_findings

    elapsed_ms = (time.time() - t0) * 1000.0
    doc_paths = _doc_paths(d)
    bundle = compute_run_bundle(
        req.run_id, d, doc_paths, all_facts, combined,
        elapsed_ms=elapsed_ms,
        tier_used="What-If Parametric Simulation",
        rule_cfg={
            "normalize_ids": req.normalize_ids,
            "convert_units": req.convert_units,
            "tol_mm": req.tol_mm,
            "ibc_occupancy_gt_50": req.ibc_occupancy_gt_50,
        },
        concrete_rate_per_m3=req.concrete_rate_per_m3,
        assumed_span_m=req.assumed_span_m,
        epd_mix=req.epd_mix,
        persist=False,
    )

    return {
        "run_id": req.run_id,
        "findings_count": len(combined),
        "findings": [f.model_dump(mode="json") for f in combined],
        **bundle,
    }


@router.post("/rfi")
async def generate_rfi(req: RFIDraftRequest) -> dict[str, Any]:
    """Draft an official AIA Document G716 RFI narrative from audit findings."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    findings = store.load_findings(d)
    if not findings:
        raise HTTPException(status_code=400, detail="No findings found for this run")

    vault = load_vault(DATA_DIR)
    eff_provider = req.provider if req.provider != "local" else vault.get("provider", "local")
    if vault.get("air_gapped") and req.provider == "local":
        eff_provider = "local"
    eff_key = get_effective_key(eff_provider, req.api_key, DATA_DIR)
    eff_model = vault.get("models", {}).get(eff_provider)

    rfi_meta = draft_rfi_with_meta(
        findings,
        project_id=f"PRJ-{req.run_id[:8].upper()}",
        recipient=req.recipient,
        provider=eff_provider,
        api_key=eff_key,
        model=eff_model,
    )

    return {
        "run_id": req.run_id,
        "provider": rfi_meta["provider_used"],
        **rfi_meta,
    }


class RemediateRequest(BaseModel):
    run_id: str
    finding_id: str
    provider: str = "local"
    api_key: str | None = None
    selected_option: str | None = None
    concrete_rate_per_m3: float = 220.0
    assumed_span_m: float = 6.0
    epd_mix: str = "opc_c30"
    custom_spec: str | None = None


@router.post("/remediate")
async def remediate_finding(req: RemediateRequest) -> dict[str, Any]:
    """Generate dynamic, option-aware root-cause diagnosis & 4 corrected formats."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    findings = store.load_findings(d)
    all_facts = store.load_facts(d)
    target_finding = next((f for f in findings if f.finding_id == req.finding_id), None)
    if not target_finding:
        target_finding = next((f for f in findings if req.finding_id in f.subject), findings[0] if findings else None)

    if not target_finding:
        raise HTTPException(status_code=404, detail=f"Finding '{req.finding_id}' not found")

    vault = load_vault(DATA_DIR)
    eff_provider = req.provider if req.provider != "local" else vault.get("provider", "local")
    if vault.get("air_gapped") and req.provider == "local":
        eff_provider = "local"
    eff_key = get_effective_key(eff_provider, req.api_key, DATA_DIR)
    eff_model = vault.get("models", {}).get(eff_provider)

    remediation = synthesize_remediation(
        target_finding,
        provider=eff_provider,
        selected_option=req.selected_option,
        all_facts=all_facts,
        concrete_rate_per_m3=req.concrete_rate_per_m3,
        assumed_span_m=req.assumed_span_m,
        epd_mix=req.epd_mix,
        api_key=eff_key,
        model=eff_model,
        custom_spec=req.custom_spec,
    )
    return {
        "run_id": req.run_id,
        **remediation,
    }


class ApplyFixRequest(BaseModel):
    run_id: str
    finding_id: str
    selected_option: str = "opt_schedule_governs"
    custom_width_mm: float | None = None
    custom_depth_mm: float | None = None
    custom_note: str | None = None


@router.post("/apply_fix")
async def apply_visual_fix_endpoint(req: ApplyFixRequest) -> dict[str, Any]:
    """Programmatically redact & redraw PDF revision with AIA Revision Cloud and verify closed-loop."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    findings = store.load_findings(d)
    all_facts = store.load_facts(d)
    target = next((f for f in findings if f.finding_id == req.finding_id), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Finding '{req.finding_id}' not found")

    doc_paths = _doc_paths(d)
    result = apply_visual_autofix(
        run_dir=d,
        doc_paths=doc_paths,
        finding=target,
        chosen_option=req.selected_option,
        all_facts=all_facts,
        rule_cfg=RuleConfig(),
        custom_width_mm=req.custom_width_mm,
        custom_depth_mm=req.custom_depth_mm,
        custom_note=req.custom_note,
    )
    return {
        "run_id": req.run_id,
        "finding_id": req.finding_id,
        **result,
    }


class DuckQueryRequest(BaseModel):
    run_id: str
    sql: str


_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL)\b",
    re.IGNORECASE,
)


@router.post("/query")
async def run_duckdb_query(req: DuckQueryRequest) -> dict[str, Any]:
    """Execute a read-only SELECT/WITH analytical SQL query on the run's DuckGraphEngine."""
    sql_clean = req.sql.strip().rstrip(";")
    if not sql_clean or _FORBIDDEN_SQL.search(sql_clean):
        raise HTTPException(status_code=400, detail="Only read-only SELECT / WITH analytical queries are permitted.")
    if not re.match(r"^(SELECT|WITH)\b", sql_clean, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Query must begin with SELECT or WITH.")

    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    t0 = time.time()
    facts = store.load_facts(d)
    duck = DuckGraphEngine()
    duck.load_facts(facts)
    if not duck.conn:
        raise HTTPException(status_code=503, detail="DuckDB engine unavailable")

    try:
        cur = duck.conn.execute(f"SELECT * FROM ({sql_clean}) LIMIT 200;")
        cols = [desc[0] for desc in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"SQL Error: {exc}")

    return {
        "run_id": req.run_id,
        "columns": cols,
        "rows": rows,
        "row_count": len(rows),
        "execution_ms": round((time.time() - t0) * 1000.0, 2),
    }


class PatchCropRequest(BaseModel):
    run_id: str
    finding_id: str
    replacement_value: float | str | None = None
    note: str = "Human re-scan resolution"


@router.post("/patch_crop")
async def patch_crop(req: PatchCropRequest) -> dict[str, Any]:
    """Update an unreadable callout or finding with a human-provided high-resolution crop value."""
    try:
        d = store.run_dir(DATA_DIR, req.run_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Run not found")

    findings = store.load_findings(d)
    updated = False
    for f in findings:
        if f.finding_id == req.finding_id:
            f.low_confidence = False
            f.message += f" [Resolved via Human Re-Scan: {req.note}]"
            updated = True
            break

    if updated:
        store.save_findings(d, findings)

    return {
        "run_id": req.run_id,
        "finding_id": req.finding_id,
        "status": "patched" if updated else "not_found",
    }
