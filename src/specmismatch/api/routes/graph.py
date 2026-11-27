"""Graph and change-impact routes.

Provides:
  GET /api/projects/{project_id}/runs/{run_id}/graph
  GET /api/projects/{project_id}/runs/{run_id}/impact/{finding_id}
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from ...core import project_store as PS
from ...core.graph import build_graph
from ...core.impact import (
    build_impact_graph_summary,
    enrich_graph_with_component_types,
    estimate_change_impact,
)
from ...core.schemas import Fact, Finding

router = APIRouter(prefix="/api/projects", tags=["graph"])

DATA_DIR = Path(
    os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data")
)


def _load_facts(run_dir: Path) -> list[Fact]:
    p = run_dir / "facts.json"
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("facts", [])
    return [Fact.model_validate(item) for item in items]


def _load_findings(run_dir: Path) -> list[Finding]:
    p = run_dir / "findings.json"
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("findings", [])
    return [Finding.model_validate(item) for item in items]


def _build_enriched_graph(project_id: str, run_id: str) -> tuple[Any, list[Fact], Path]:
    try:
        PS.get_project(DATA_DIR, project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    try:
        rdir = PS.run_path(DATA_DIR, project_id, run_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found in project '{project_id}'")

    facts = _load_facts(rdir)
    G = build_graph(facts)
    enrich_graph_with_component_types(G, facts)
    return G, facts, rdir


@router.get("/{project_id}/runs/{run_id}/graph")
def get_run_graph(project_id: str, run_id: str) -> dict:
    """Return the building intelligence graph as a D3-compatible JSON structure."""
    G, _, _ = _build_enriched_graph(project_id, run_id)
    return build_impact_graph_summary(G)


@router.get("/{project_id}/runs/{run_id}/impact/{finding_id}")
def get_finding_impact(project_id: str, run_id: str, finding_id: str) -> dict:
    """Estimate downstream impact of a specific finding via BFS graph traversal.

    Returns an ImpactEstimate with ESTIMATE_ONLY flag — no engineering decisions.
    """
    G, facts, rdir = _build_enriched_graph(project_id, run_id)
    findings = _load_findings(rdir)
    target = next((f for f in findings if f.finding_id == finding_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail=f"Finding '{finding_id}' not found")

    impact = estimate_change_impact(target, G, facts)
    return impact.model_dump()
