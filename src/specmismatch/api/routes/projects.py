"""FastAPI routes — Project management.

Provides CRUD for named Projects and their Runs. Wraps core/project_store.py.
All paths are under /api/projects.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel

from ...core import audit_log as AL
from ...core import doc_meta as DM
from ...core import project_store as PS
from ...core import review as R
from ...core import security as SEC

router = APIRouter(prefix="/api/projects", tags=["projects"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR",
                               Path(__file__).resolve().parents[4] / "data"))


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class CreateProjectRequest(BaseModel):
    name: str
    project_id: Optional[str] = None
    description: str = ""
    tags: list[str] = []


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None


class CreateRunRequest(BaseModel):
    label: str = ""


# ---------------------------------------------------------------------------
# Project CRUD
# ---------------------------------------------------------------------------

@router.post("", status_code=201)
def create_project(req: CreateProjectRequest) -> dict:
    """Create a new named project workspace."""
    try:
        rec = PS.create_project(
            DATA_DIR,
            name=req.name,
            project_id=req.project_id,
            description=req.description,
            tags=req.tags,
        )
        return rec.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("")
def list_projects() -> list[dict]:
    """List all projects."""
    return [p.model_dump() for p in PS.list_projects(DATA_DIR)]


@router.get("/{project_id}")
def get_project(project_id: str) -> dict:
    """Get project details."""
    try:
        return PS.get_project(DATA_DIR, project_id).model_dump()
    except (KeyError, ValueError):
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")


@router.patch("/{project_id}")
def update_project(project_id: str, req: UpdateProjectRequest) -> dict:
    """Update project name, description or tags."""
    try:
        rec = PS.update_project(DATA_DIR, project_id,
                                name=req.name, description=req.description, tags=req.tags)
        return rec.model_dump()
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")


@router.get("/{project_id}/summary")
def project_summary(project_id: str) -> dict:
    """Aggregated project dashboard data: finding counts, consistency score, document list."""
    try:
        return PS.project_summary(DATA_DIR, project_id)
    except (KeyError, ValueError):
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------

@router.post("/{project_id}/runs", status_code=201)
def create_run(project_id: str, req: CreateRunRequest) -> dict:
    """Create a new analysis run inside a project."""
    try:
        run_id, _ = PS.new_run_for_project(DATA_DIR, project_id, label=req.label)
        return {"project_id": project_id, "run_id": run_id, "label": req.label}
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")


@router.get("/{project_id}/runs")
def list_runs(project_id: str) -> list[dict]:
    """List all runs for a project."""
    try:
        rec = PS.get_project(DATA_DIR, project_id)
    except (KeyError, ValueError):
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    runs = []
    for run_id in rec.runs:
        try:
            run_rec = PS.get_run(DATA_DIR, project_id, run_id)
            runs.append(run_rec.model_dump())
        except Exception:
            pass
    return runs


@router.get("/{project_id}/runs/{run_id}")
def get_run(project_id: str, run_id: str) -> dict:
    """Get details for one run."""
    try:
        return PS.get_run(DATA_DIR, project_id, run_id).model_dump()
    except (KeyError, FileNotFoundError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")


# ---------------------------------------------------------------------------
# Documents (listing and version history)
# ---------------------------------------------------------------------------

@router.post("/{project_id}/runs/{run_id}/documents", status_code=201)
async def upload_project_document(
    project_id: str,
    run_id: str,
    file: UploadFile = File(...),
) -> dict:
    """Upload a PDF document to a specific project run.

    Validates PDF magic bytes and size, computes SHA-256 for duplicate detection,
    counts pages via pypdfium2, and records DocumentVersionRecord in run.json.
    """
    import time

    try:
        PS.get_project(DATA_DIR, project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    try:
        rdir = PS.run_path(DATA_DIR, project_id, run_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    content = await file.read()
    try:
        SEC.validate_upload_size(len(content))
    except ValueError as e:
        raise HTTPException(status_code=413, detail=str(e))

    filename = Path(file.filename or "document.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported on this endpoint")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF file (missing %PDF header)")

    docs_dir = rdir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    dest = SEC.resolve_inside(docs_dir, filename)
    dest.write_bytes(content)

    known_hashes = DM.collect_project_hashes(project_id, DATA_DIR)
    rel_path = str(dest.relative_to(DATA_DIR))
    meta = DM.build_doc_meta(
        doc_id=filename,
        project_id=project_id,
        run_id=run_id,
        file_path=rel_path,
        pdf_path=dest,
        known_hashes=known_hashes,
    )

    if meta.page_count > SEC.MAX_PDF_PAGES:
        meta.warnings.append(
            f"Page count ({meta.page_count}) exceeds recommended limit ({SEC.MAX_PDF_PAGES})"
        )

    run_rec = PS.get_run(DATA_DIR, project_id, run_id)
    ver = PS.DocumentVersionRecord(
        doc_id=meta.doc_id,
        run_id=run_id,
        upload_ts=time.time(),
        file_hash=meta.file_hash,
        file_size_bytes=meta.file_size_bytes,
        page_count=meta.page_count,
        doc_type=meta.doc_type,
        classifier_confidence=meta.classifier_confidence,
        is_duplicate_of=meta.is_duplicate_of,
    )
    updated_docs = [d for d in run_rec.documents if d.doc_id != filename] + [ver]
    PS.update_run(DATA_DIR, project_id, run_id, documents=updated_docs)

    AL.log_document_upload(
        DATA_DIR,
        project_id=project_id,
        run_id=run_id,
        doc_id=filename,
        file_hash=meta.file_hash,
        page_count=meta.page_count,
        is_duplicate=meta.is_duplicate_of is not None,
    )
    return meta.model_dump()


@router.get("/{project_id}/documents")
def list_documents(project_id: str) -> list[dict]:
    """List all documents across all runs of a project, with version history."""
    try:
        rec = PS.get_project(DATA_DIR, project_id)
    except (KeyError, ValueError):
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    # Collect all doc versions across runs, grouped by doc_id
    by_doc: dict[str, list[dict]] = {}
    for run_id in rec.runs:
        try:
            run_rec = PS.get_run(DATA_DIR, project_id, run_id)
            for d in run_rec.documents:
                by_doc.setdefault(d.doc_id, []).append(d.model_dump())
        except Exception:
            pass

    return [{"doc_id": doc_id, "versions": versions}
            for doc_id, versions in sorted(by_doc.items())]


# ---------------------------------------------------------------------------
# Findings (with review state)
# ---------------------------------------------------------------------------

@router.get("/{project_id}/runs/{run_id}/findings")
def get_findings(project_id: str, run_id: str,
                 state: Optional[str] = None) -> list[dict]:
    """Get findings for a run, enriched with their current review state."""
    try:
        rdir = PS.resolve_run_dir(DATA_DIR, project_id, run_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    findings_file = rdir / "findings.json"
    if not findings_file.exists():
        return []

    raw_findings = json.loads(findings_file.read_text(encoding="utf-8"))
    findings = raw_findings if isinstance(raw_findings, list) else raw_findings.get("findings", [])
    enriched = R.enrich_findings_with_review(findings, rdir, project_id, run_id)

    # Optional filter by review state
    if state:
        enriched = [f for f in enriched if f.get("review_state") == state]

    return enriched


@router.get("/{project_id}/runs/{run_id}/findings/export.csv")
def export_findings_csv(project_id: str, run_id: str):
    """Export findings as a downloadable CSV."""
    from fastapi.responses import Response
    import csv, io

    try:
        rdir = PS.resolve_run_dir(DATA_DIR, project_id, run_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    findings_file = rdir / "findings.json"
    if not findings_file.exists():
        findings = []
    else:
        raw_findings = json.loads(findings_file.read_text(encoding="utf-8"))
        findings = raw_findings if isinstance(raw_findings, list) else raw_findings.get("findings", [])

    enriched = R.enrich_findings_with_review(findings, rdir, project_id, run_id)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "finding_id", "type", "project_id", "subject", "message",
        "low_confidence", "review_state", "reviewed_by", "reviewed_at", "resolution_note",
        "evidence_docs", "evidence_pages",
    ])
    for f in enriched:
        evidence = f.get("evidence", [])
        docs = "; ".join(e.get("provenance", {}).get("doc_id", "") for e in evidence)
        pages = "; ".join(str(e.get("provenance", {}).get("page", "")) for e in evidence)
        writer.writerow([
            f.get("finding_id"), f.get("type"), f.get("project_id"), f.get("subject"),
            f.get("message"), f.get("low_confidence"),
            f.get("review_state"), f.get("reviewed_by"), f.get("reviewed_at"),
            f.get("resolution_note"), docs, pages,
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=findings_{project_id}_{run_id}.csv"},
    )


# ---------------------------------------------------------------------------
# Export (structured JSON)
# ---------------------------------------------------------------------------

@router.get("/{project_id}/export.json")
def export_project_json(project_id: str) -> dict:
    """Export all project data as structured JSON (findings, documents, runs, review states)."""
    try:
        rec = PS.get_project(DATA_DIR, project_id)
    except (KeyError, ValueError):
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    runs_data = []
    for run_id in rec.runs:
        try:
            rdir = PS.run_path(DATA_DIR, project_id, run_id)
            run_rec = PS.get_run(DATA_DIR, project_id, run_id)

            findings_file = rdir / "findings.json"
            findings = json.loads(findings_file.read_text()) if findings_file.exists() else []
            enriched = R.enrich_findings_with_review(findings, rdir, project_id, run_id)

            changes_file = rdir / "changes.json"
            changes = json.loads(changes_file.read_text()) if changes_file.exists() else []

            runs_data.append({
                "run": run_rec.model_dump(),
                "findings": enriched,
                "changes": changes,
            })
        except Exception:
            pass

    return {
        "project": rec.model_dump(),
        "runs": runs_data,
        "export_ts": __import__("time").time(),
        "disclaimer": "Findings are for human review. This export does not constitute engineering certification.",
    }
