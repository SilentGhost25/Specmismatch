"""FastAPI routes — Finding review and approval workflow.

Provides endpoints to record human review decisions on findings.
All paths are under /api/projects/{project_id}/runs/{run_id}/findings/{finding_id}/review.

Design rules:
- No review decision automatically changes the underlying document or engineering values.
- Every decision is appended to an immutable log; history is never deleted.
- The 'resolved' state requires a note explaining why.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core import project_store as PS
from ...core import review as R
from ...core.review import ReviewState

router = APIRouter(
    prefix="/api/projects/{project_id}/runs/{run_id}/findings/{finding_id}/review",
    tags=["reviews"],
)

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR",
                               Path(__file__).resolve().parents[4] / "data"))


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class ReviewRequest(BaseModel):
    reviewer: str
    state: ReviewState
    note: str = ""
    rfi_ref: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("")
def get_review_history(project_id: str, run_id: str, finding_id: str) -> dict:
    """Get the full review history for a finding."""
    try:
        rdir = PS.resolve_run_dir(DATA_DIR, project_id, run_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    hist = R.get_review_history(rdir, finding_id, project_id, run_id)
    return hist.model_dump()


@router.post("", status_code=201)
def add_review(project_id: str, run_id: str, finding_id: str,
               req: ReviewRequest) -> dict:
    """Record a new review decision on a finding.

    Valid state transitions:
        needs_human_review → under_review | confirmed | dismissed | needs_clarification
        under_review       → confirmed | dismissed | needs_clarification
        confirmed          → needs_clarification | resolved
        dismissed          → needs_clarification | confirmed (re-open with note)
        needs_clarification→ confirmed | dismissed | resolved
        resolved           → confirmed | dismissed (re-open REQUIRES a note)
    """
    try:
        rdir = PS.resolve_run_dir(DATA_DIR, project_id, run_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if not req.reviewer.strip():
        raise HTTPException(status_code=422, detail="reviewer name is required")

    try:
        hist = R.add_review_decision(
            rdir,
            finding_id=finding_id,
            project_id=project_id,
            run_id=run_id,
            reviewer=req.reviewer,
            state=req.state,
            note=req.note,
            rfi_ref=req.rfi_ref,
        )
        return hist.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/summary")
def review_summary(project_id: str, run_id: str, finding_id: str) -> dict:
    """Get a concise review summary (current state + latest reviewer)."""
    try:
        rdir = PS.resolve_run_dir(DATA_DIR, project_id, run_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    hist = R.get_review_history(rdir, finding_id, project_id, run_id)
    return {
        "finding_id": finding_id,
        "current_state": hist.current_state,
        "reviewer": hist.reviewer,
        "resolution_note": hist.resolution_note,
        "decision_count": len(hist.decisions),
        "last_updated": hist.latest.timestamp if hist.latest else None,
    }
