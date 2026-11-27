"""Human review and approval model for findings.

Design rules (PROJECT.md §3.3):
- The system NEVER automatically approves or certifies engineering decisions.
- Every review action must record who, when, and why.
- Review state changes are appended to an immutable log; they never delete history.
- Engineers can mark a finding as: confirmed | dismissed | needs_clarification | under_review
- A dismissed finding does NOT mean the document is correct — it means the engineer
  acknowledged the flag and decided it does not require a change.

Storage:
    data/projects/{project_id}/runs/{run_id}/reviews/{finding_id}.json
    — a list of ReviewDecision objects in chronological order
"""

from __future__ import annotations

import json
import time
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ReviewState(str, Enum):
    NEEDS_HUMAN_REVIEW = "needs_human_review"   # initial state (all new findings)
    UNDER_REVIEW = "under_review"                # someone has started reviewing
    CONFIRMED = "confirmed"                      # engineer confirms this is a real issue
    DISMISSED = "dismissed"                      # engineer reviewed and decided no action needed
    NEEDS_CLARIFICATION = "needs_clarification" # more information needed (triggers RFI)
    RESOLVED = "resolved"                        # issue was fixed and re-verified


class ReviewDecision(BaseModel):
    """One human review action on a finding. Immutable once written."""
    decision_id: str
    finding_id: str
    project_id: str
    run_id: str
    reviewer: str                   # name or user ID of the reviewer
    state: ReviewState
    note: str = ""                  # optional explanation / resolution note
    rfi_ref: Optional[str] = None   # reference to associated RFI if raised
    timestamp: float = Field(default_factory=time.time)

    class Config:
        use_enum_values = True


class FindingReviewHistory(BaseModel):
    """Full review history for one finding."""
    finding_id: str
    project_id: str
    run_id: str
    current_state: ReviewState = ReviewState.NEEDS_HUMAN_REVIEW
    decisions: list[ReviewDecision] = Field(default_factory=list)

    @property
    def latest(self) -> ReviewDecision | None:
        return self.decisions[-1] if self.decisions else None

    @property
    def reviewer(self) -> str | None:
        return self.latest.reviewer if self.latest else None

    @property
    def resolution_note(self) -> str:
        return self.latest.note if self.latest else ""


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _reviews_dir(run_path: Path) -> Path:
    d = run_path / "reviews"
    d.mkdir(exist_ok=True)
    return d


def _review_file(run_path: Path, finding_id: str) -> Path:
    # Sanitise finding_id — it's a 12-hex sha1 prefix, safe by construction
    safe = "".join(c for c in finding_id if c.isalnum() or c in "-_")[:64]
    return _reviews_dir(run_path) / f"{safe}.json"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_review_history(run_path: Path, finding_id: str,
                       project_id: str, run_id: str) -> FindingReviewHistory:
    """Load the review history for a finding; returns empty history if none recorded."""
    f = _review_file(run_path, finding_id)
    if not f.exists():
        return FindingReviewHistory(
            finding_id=finding_id,
            project_id=project_id,
            run_id=run_id,
        )
    return FindingReviewHistory.model_validate_json(f.read_text())


def add_review_decision(run_path: Path, finding_id: str, project_id: str,
                        run_id: str, reviewer: str, state: ReviewState,
                        note: str = "", rfi_ref: str | None = None) -> FindingReviewHistory:
    """Append a review decision. This is the ONLY way to change finding review state.

    Raises:
        ValueError: if the transition is not allowed (e.g., re-opening a resolved finding
                    without an explicit note).
    """
    import uuid
    history = get_review_history(run_path, finding_id, project_id, run_id)

    # Guard: resolved findings require a note to reopen
    if history.current_state == ReviewState.RESOLVED and not note:
        raise ValueError(
            "A resolved finding can only be reopened with an explicit note explaining why."
        )

    decision = ReviewDecision(
        decision_id=uuid.uuid4().hex[:12],
        finding_id=finding_id,
        project_id=project_id,
        run_id=run_id,
        reviewer=reviewer,
        state=state,
        note=note,
        rfi_ref=rfi_ref,
    )
    history.decisions.append(decision)
    history.current_state = state

    _review_file(run_path, finding_id).write_text(history.model_dump_json(indent=2))
    return history


def list_reviews(run_path: Path, project_id: str, run_id: str,
                 state_filter: ReviewState | None = None) -> list[FindingReviewHistory]:
    """Return all review histories for a run, optionally filtered by current state."""
    reviews_dir = _reviews_dir(run_path)
    out = []
    for f in sorted(reviews_dir.glob("*.json")):
        try:
            hist = FindingReviewHistory.model_validate_json(f.read_text())
            if state_filter is None or hist.current_state == state_filter:
                out.append(hist)
        except Exception:
            pass
    return out


def bulk_state_summary(run_path: Path, finding_ids: list[str],
                       project_id: str, run_id: str) -> dict[str, ReviewState]:
    """Fast batch lookup: finding_id → current review state.
    
    Returns NEEDS_HUMAN_REVIEW for any finding with no review history.
    """
    result: dict[str, ReviewState] = {}
    for fid in finding_ids:
        hist = get_review_history(run_path, fid, project_id, run_id)
        result[fid] = hist.current_state
    return result


def enrich_findings_with_review(findings: list[dict], run_path: Path,
                                 project_id: str, run_id: str) -> list[dict]:
    """Add review_state, reviewed_by, reviewed_at, resolution_note to each finding dict.
    
    Used by API endpoints to return enriched findings without modifying the core schema.
    """
    finding_ids = [f["finding_id"] for f in findings]
    states = bulk_state_summary(run_path, finding_ids, project_id, run_id)

    enriched = []
    for f in findings:
        fid = f["finding_id"]
        hist = get_review_history(run_path, fid, project_id, run_id)
        enriched.append({
            **f,
            "review_state": states.get(fid, ReviewState.NEEDS_HUMAN_REVIEW).value,
            "reviewed_by": hist.reviewer,
            "reviewed_at": hist.latest.timestamp if hist.latest else None,
            "resolution_note": hist.resolution_note,
        })
    return enriched
