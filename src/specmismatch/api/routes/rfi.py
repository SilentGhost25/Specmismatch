"""RFI workflow and revision timeline routes.

Provides:
  POST   /api/projects/{project_id}/runs/{run_id}/findings/{finding_id}/rfi
  PATCH  /api/projects/{project_id}/runs/{run_id}/findings/{finding_id}/rfi
  GET    /api/projects/{project_id}/runs/{run_id}/findings/{finding_id}/rfi
  GET    /api/projects/{project_id}/revisions
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core import project_store as PS

router = APIRouter(prefix="/api/projects", tags=["rfi"])

DATA_DIR = Path(
    os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data")
)

RFI_STATUS = Literal["draft", "sent", "responded", "closed"]


class RFICreateRequest(BaseModel):
    subject: str = ""
    description: str = ""
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    raised_by: str = "system"


class RFIPatchRequest(BaseModel):
    status: RFI_STATUS
    response_note: str = ""


def _rfi_path(run_dir: Path, finding_id: str) -> Path:
    return run_dir / f"rfi_{finding_id}.json"


def _load_findings(run_dir: Path) -> list[dict]:
    p = run_dir / "findings.json"
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data.get("findings", [])


def _get_finding(run_dir: Path, finding_id: str) -> dict:
    findings = _load_findings(run_dir)
    target = next(
        (f for f in findings if f.get("finding_id") == finding_id or f.get("id") == finding_id),
        None,
    )
    if target is None:
        raise HTTPException(status_code=404, detail=f"Finding '{finding_id}' not found")
    return target


def _require_project_and_run(project_id: str, run_id: str) -> Path:
    try:
        PS.get_project(DATA_DIR, project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    try:
        return PS.run_path(DATA_DIR, project_id, run_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found in project '{project_id}'")


@router.post("/{project_id}/runs/{run_id}/findings/{finding_id}/rfi", status_code=201)
def create_rfi(
    project_id: str,
    run_id: str,
    finding_id: str,
    body: RFICreateRequest,
) -> dict:
    """Draft an RFI for a finding and persist JSON + Markdown to the run directory."""
    rdir = _require_project_and_run(project_id, run_id)
    finding = _get_finding(rdir, finding_id)

    rfi_id = f"rfi-{project_id}-{run_id[:8]}-{finding_id[:8]}"
    now_iso = datetime.now(tz=timezone.utc).isoformat()

    rfi_record = {
        "rfi_id": rfi_id,
        "finding_id": finding_id,
        "project_id": project_id,
        "run_id": run_id,
        "status": "draft",
        "subject": body.subject or finding.get("message", f"RFI for {finding_id}"),
        "description": body.description or finding.get("message", ""),
        "priority": body.priority,
        "raised_by": body.raised_by,
        "raised_at": now_iso,
        "updated_at": now_iso,
        "finding_type": finding.get("type", "unknown"),
        "finding_severity": finding.get("severity", "unknown"),
        "response_note": "",
        "markdown": _render_rfi_markdown(rfi_id, body, finding, now_iso),
    }

    _rfi_path(rdir, finding_id).write_text(json.dumps(rfi_record, indent=2), encoding="utf-8")
    (rdir / f"rfi_{finding_id}.md").write_text(rfi_record["markdown"], encoding="utf-8")
    return rfi_record


@router.patch("/{project_id}/runs/{run_id}/findings/{finding_id}/rfi")
def update_rfi_status(
    project_id: str,
    run_id: str,
    finding_id: str,
    body: RFIPatchRequest,
) -> dict:
    """Update RFI status (draft -> sent -> responded -> closed)."""
    rdir = _require_project_and_run(project_id, run_id)
    rfi_path = _rfi_path(rdir, finding_id)
    if not rfi_path.exists():
        raise HTTPException(status_code=404, detail="RFI not found — create it first with POST")

    rfi_record = json.loads(rfi_path.read_text(encoding="utf-8"))
    rfi_record["status"] = body.status
    rfi_record["updated_at"] = datetime.now(tz=timezone.utc).isoformat()
    if body.response_note:
        rfi_record["response_note"] = body.response_note

    rfi_path.write_text(json.dumps(rfi_record, indent=2), encoding="utf-8")
    return rfi_record


@router.get("/{project_id}/runs/{run_id}/findings/{finding_id}/rfi")
def get_rfi(project_id: str, run_id: str, finding_id: str) -> dict:
    """Retrieve the current RFI record for a finding."""
    rdir = _require_project_and_run(project_id, run_id)
    rfi_path = _rfi_path(rdir, finding_id)
    if not rfi_path.exists():
        raise HTTPException(status_code=404, detail="No RFI found for this finding")
    return json.loads(rfi_path.read_text(encoding="utf-8"))


@router.get("/{project_id}/revisions")
def get_project_revisions(project_id: str) -> dict:
    """Return the full revision timeline for a project across all runs."""
    try:
        project = PS.get_project(DATA_DIR, project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    timeline: list[dict] = []
    for run_id in project.runs:
        try:
            run_rec = PS.get_run(DATA_DIR, project_id, run_id)
        except Exception:
            continue
        for doc in run_rec.documents:
            timeline.append(
                {
                    "run_id": run_rec.run_id,
                    "run_label": run_rec.label,
                    "run_created_ts": run_rec.created_ts,
                    "doc_id": doc.doc_id,
                    "file_hash": doc.file_hash,
                    "file_size_bytes": doc.file_size_bytes,
                    "page_count": doc.page_count,
                    "doc_type": doc.doc_type,
                    "upload_ts": doc.upload_ts,
                    "is_duplicate_of": doc.is_duplicate_of,
                }
            )

    timeline.sort(key=lambda x: x.get("upload_ts") or 0, reverse=True)
    return {
        "project_id": project_id,
        "project_name": project.name,
        "total_revisions": len(timeline),
        "timeline": timeline,
    }


def _render_rfi_markdown(rfi_id: str, body: RFICreateRequest, finding: dict, raised_at: str) -> str:
    """Render an RFI as human-readable Markdown."""
    finding_type = finding.get("type", "unknown")
    subject_comp = finding.get("subject", "")
    subject = body.subject or finding.get("message", "")
    description = body.description or finding.get("message", "")
    evidence = json.dumps(finding.get("evidence", []), indent=2)

    return f"""# Request for Information (RFI)

**RFI ID:** {rfi_id}  
**Status:** draft  
**Raised At:** {raised_at}  
**Priority:** {body.priority}  
**Raised By:** {body.raised_by}  

---

## Subject
{subject}

## Description
{description}

---

## Finding Details
| Field | Value |
|---|---|
| Finding Type | `{finding_type}` |
| Component / Subject | `{subject_comp}` |

### Evidence
```json
{evidence}
```

---

## Response

*(awaiting response)*

---
*This RFI was automatically drafted by SpecMismatch. All engineering decisions require human review.*
"""
