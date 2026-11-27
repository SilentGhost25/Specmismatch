"""FastAPI routes for 2D-to-3D Building Intelligence, Revision Intelligence & What-If Simulator.

Endpoints:
  GET  /api/projects/{project_id}/runs/{run_id}/3d/model
  POST /api/projects/{project_id}/runs/{run_id}/3d/substitution
  GET  /api/projects/{project_id}/runs/{run_id}/3d/revision-intelligence
  POST /api/projects/{project_id}/runs/{run_id}/3d/what-if-simulate
  GET  /api/projects/{project_id}/runs/{run_id}/3d/scenarios/{component_id}
  GET  /api/projects/materials/catalog
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ...core import project_store as PS
from ...core.building_3d import (
    MATERIAL_CATALOG,
    BuildingModel3D,
    RevisionIntelligenceDiff,
    SubstitutionEvaluation,
    WhatIfSimulationResult,
    build_building_3d_from_facts,
    generate_multi_floor_building_3d,
    generate_revision_intelligence_diff,
    simulate_material_substitution,
    simulate_what_if_scenario,
)

router = APIRouter(prefix="/api/projects", tags=["3d_building"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data"))


class SubstitutionRequest(BaseModel):
    component_id: str
    proposed_material: str


class WhatIfRequest(BaseModel):
    component_id: str
    action: Literal["substitute_material", "modify_dimensions", "remove_component"] = "substitute_material"
    proposed_material: str | None = None
    proposed_depth_mm: float | None = None
    proposed_width_mm: float | None = None


def _find_run_dir(project_id: str, run_id: str) -> Path | None:
    """Resolve run directory across project storage and benchmark run pools."""
    candidates = [
        DATA_DIR / "projects" / project_id / "runs" / run_id,
        DATA_DIR / "runs" / run_id,
        DATA_DIR / "runs" / project_id,
    ]
    for c in candidates:
        if c.exists() and (c / "facts.json").exists():
            return c
    # Try PS.run_path if project_store has it
    try:
        rdir = PS.run_path(DATA_DIR, project_id, run_id)
        if rdir.exists():
            return rdir
    except Exception:
        pass
    # Secondary check: any candidate folder that exists
    for c in candidates:
        if c.exists():
            return c
    return None


def _load_run_findings(project_id: str, run_id: str) -> list[dict]:
    try:
        rdir = _find_run_dir(project_id, run_id)
        if rdir:
            fpath = rdir / "findings.json"
            if fpath.exists():
                data = json.loads(fpath.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else data.get("findings", [])
    except Exception:
        pass
    return []


def _load_run_facts(project_id: str, run_id: str) -> list[dict]:
    try:
        rdir = _find_run_dir(project_id, run_id)
        if rdir:
            fpath = rdir / "facts.json"
            if fpath.exists():
                data = json.loads(fpath.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else data.get("facts", [])
    except Exception:
        pass
    return []


@router.get("/materials/catalog")
def get_materials_catalog() -> dict:
    """Return technical datasheets and properties for standard structural materials."""
    return {
        "catalog": MATERIAL_CATALOG,
        "available_grades": list(MATERIAL_CATALOG.keys()),
    }


@router.get("/{project_id}/runs/{run_id}/3d/model")
def get_building_3d_model(
    project_id: str,
    run_id: str,
    include_revisions: bool = Query(True, description="Enrich components with revision status"),
) -> dict:
    """Generate and retrieve the multi-floor 3D building digital twin.

    Synthesizes floor plans, BIM schedules, and BOQ items into multi-floor
    slabs, columns, girders, and walls with physical coordinates, drawing provenance,
    and defect markers.
    """
    facts = _load_run_facts(project_id, run_id)
    findings = _load_run_findings(project_id, run_id)
    model = build_building_3d_from_facts(project_id=project_id, run_id=run_id, facts=facts, findings=findings)

    if include_revisions:
        # Enrich model with Revision Intelligence tags (Rev A vs Rev B)
        diff = generate_revision_intelligence_diff(model)
        model.revision_summary = {
            "rev_a_label": diff.rev_a_label,
            "rev_b_label": diff.rev_b_label,
            "added_count": len(diff.added_components),
            "removed_count": len(diff.removed_components),
            "modified_count": len(diff.modified_components),
            "impacted_count": len(diff.propagated_impacts),
            "boq_cost_variance_usd": diff.boq_cost_variance_usd,
            "carbon_variance_kg": diff.carbon_variance_kg,
            "summary": diff.summary,
        }

    return model.model_dump()


@router.get("/{project_id}/runs/{run_id}/3d/revision-intelligence")
def get_revision_intelligence(
    project_id: str,
    run_id: str,
    run_a: str = Query("rev-a-tender", description="Base drawing revision run"),
    run_b: str = Query("rev-b-addendum1", description="Updated drawing revision run"),
) -> dict:
    """Revision Intelligence: Automatically identify what changed between building drawing revisions.

    Pinpoints:
    - Added structural and architectural components (e.g. shear wall, tie column)
    - Removed / relocated components
    - Respecified and resized elements (e.g. beam depth reduction, concrete grade drop)
    - Downstream impact propagation across connected structural elements, slabs, drawings, and BOQ lines
    """
    facts = _load_run_facts(project_id, run_id)
    findings = _load_run_findings(project_id, run_id)
    model = build_building_3d_from_facts(project_id=project_id, run_id=run_id, facts=facts, findings=findings)

    diff = generate_revision_intelligence_diff(model, run_a_id=run_a, run_b_id=run_b)
    return diff.model_dump()


@router.post("/{project_id}/runs/{run_id}/3d/what-if-simulate")
def evaluate_what_if_scenario(
    project_id: str,
    run_id: str,
    req: WhatIfRequest,
) -> dict:
    """What-If Construction Simulator: Explore consequences of engineering changes before construction.

    Simulates:
    - Material substitution (e.g. M30 -> M20)
    - Cross-section dimension alteration (e.g. beam depth 500mm -> 400mm)
    - Component removal
    Evaluates span-to-depth deflection limits (ACI 318 / IS 456), shear capacity,
    downstream affected elements, BOQ cost leakage, and required SEOR sign-offs.
    """
    facts = _load_run_facts(project_id, run_id)
    findings = _load_run_findings(project_id, run_id)
    model = build_building_3d_from_facts(project_id=project_id, run_id=run_id, facts=facts, findings=findings)

    try:
        res = simulate_what_if_scenario(
            model=model,
            component_id=req.component_id,
            action=req.action,
            proposed_material=req.proposed_material,
            proposed_depth_mm=req.proposed_depth_mm,
            proposed_width_mm=req.proposed_width_mm,
        )
        # Persist scenario to run directory for state restoration across views
        rdir = _find_run_dir(project_id, run_id)
        if rdir:
            try:
                scenarios_file = rdir / "scenarios.json"
                existing = []
                if scenarios_file.exists():
                    existing = json.loads(scenarios_file.read_text(encoding="utf-8"))
                    if not isinstance(existing, list):
                        existing = []
                existing.append(res.model_dump())
                scenarios_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
            except Exception:
                pass

        return res.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{project_id}/runs/{run_id}/3d/substitution")
def evaluate_material_substitution(
    project_id: str,
    run_id: str,
    req: SubstitutionRequest,
) -> dict:
    """Backward-compatible endpoint for simple material substitution simulation."""
    facts = _load_run_facts(project_id, run_id)
    findings = _load_run_findings(project_id, run_id)
    model = build_building_3d_from_facts(project_id=project_id, run_id=run_id, facts=facts, findings=findings)

    try:
        eval_result = simulate_material_substitution(
            model=model,
            component_id=req.component_id,
            proposed_material=req.proposed_material,
        )
        return eval_result.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{project_id}/runs/{run_id}/3d/scenarios/{component_id}")
def get_component_scenarios(
    project_id: str,
    run_id: str,
    component_id: str,
) -> dict:
    """Return a 3-way construction scenario comparison for presentation."""
    facts = _load_run_facts(project_id, run_id)
    findings = _load_run_findings(project_id, run_id)
    model = build_building_3d_from_facts(project_id=project_id, run_id=run_id, facts=facts, findings=findings)

    target_id = component_id.upper().strip()
    comp = next((c for c in model.components if c.id.upper() == target_id), None)
    if not comp and target_id in ("B07", "B107"):
        comp = next((c for c in model.components if c.id.upper() in ("B07", "B107")), None)
    if not comp:
        raise HTTPException(status_code=404, detail=f"Component '{component_id}' not found")

    proposed_mat = "M20" if comp.specified_material == "M30" else "M25"
    sub_eval = simulate_material_substitution(model, component_id, proposed_mat)

    return {
        "component_id": component_id,
        "scenarios": {
            "original": {
                "title": "Specified Baseline",
                "material": comp.specified_material,
                "status": "Engineering Baseline",
                "color_hex": "#0284c7",
                "description": f"Complies with {comp.specification_clause}",
                "affected_components": [],
            },
            "substituted": {
                "title": f"Proposed Alternative ({proposed_mat})",
                "material": proposed_mat,
                "status": f"{sub_eval.risk_level.upper()} Risk Deviation",
                "color_hex": "#f59e0b",
                "strength_delta": f"{sub_eval.strength_delta_percent}%",
                "carbon_delta_kg": sub_eval.carbon_delta_kg,
                "concerns": sub_eval.potential_concerns,
            },
            "impact": {
                "title": "Connected Reassessment Scope",
                "status": "Requires Engineering Review",
                "color_hex": "#a855f7",
                "affected_components": sub_eval.affected_connected_components,
                "required_approvals": sub_eval.required_approvals,
                "disclaimer": sub_eval.disclaimer,
            },
        },
    }
