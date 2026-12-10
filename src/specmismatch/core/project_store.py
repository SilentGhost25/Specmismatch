"""Persistent Project entity — replaces bare run_id with named, versioned workspaces.

A Project is a named construction project that holds one or more Runs (analysis sessions).
Each Run corresponds to one upload+analysis cycle. Documents are associated with a Run.

Storage layout (backward-compatible with existing data/runs/ directory):
    data/
        projects/
            {project_id}/
                project.json        ← ProjectRecord
                runs/
                    {run_id}/       ← existing run artifacts (facts, findings, docs, report)
        runs/                       ← legacy flat runs (still readable; not written to)

Design rules:
- Project IDs are human-readable slugs (URL-safe, lowercase, hyphenated).
- Run IDs are 12-hex random (existing format, validated by store.py).
- All file I/O is inside DATA_DIR; no path traversal possible.
- JSON storage is chosen for zero-dependency persistence; SQLite migration is a later step.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,61}[a-z0-9]$|^[a-z0-9]$")


class DocumentVersionRecord(BaseModel):
    """One uploaded file version inside a run."""
    doc_id: str                    # filename, e.g. "Drawing.pdf"
    run_id: str
    upload_ts: float               # Unix timestamp
    file_hash: str                 # SHA-256 hex
    file_size_bytes: int
    page_count: int
    doc_type: Optional[str] = None # "drawing" | "schedule" | "revision_register" | ...
    classifier_confidence: Optional[float] = None
    is_duplicate_of: Optional[str] = None  # hash of previous version if same content


class RunRecord(BaseModel):
    """One analysis session (upload + extraction + findings)."""
    run_id: str
    project_id: str
    created_ts: float = Field(default_factory=time.time)
    label: str = ""                # optional human label, e.g. "Rev B submission"
    documents: list[DocumentVersionRecord] = Field(default_factory=list)
    finding_count: int = 0
    status: str = "created"        # created | processing | complete | failed


class ProjectRecord(BaseModel):
    """Named construction project."""
    project_id: str
    name: str
    description: str = ""
    created_ts: float = Field(default_factory=time.time)
    updated_ts: float = Field(default_factory=time.time)
    runs: list[str] = Field(default_factory=list)   # ordered run_ids, newest last
    tags: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _projects_root(data_dir: Path) -> Path:
    return Path(data_dir) / "projects"


def _project_dir(data_dir: Path, project_id: str) -> Path:
    _validate_project_id(project_id)
    return _projects_root(data_dir) / project_id


def _project_file(data_dir: Path, project_id: str) -> Path:
    return _project_dir(data_dir, project_id) / "project.json"


def _run_dir(data_dir: Path, project_id: str, run_id: str) -> Path:
    """Run directory nested inside a project (new layout)."""
    return _project_dir(data_dir, project_id) / "runs" / run_id


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _validate_project_id(project_id: str) -> None:
    if not _SLUG_RE.match(project_id):
        raise ValueError(
            f"project_id must be a URL-safe lowercase slug (got {project_id!r})"
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def create_project(data_dir: Path, name: str, project_id: str | None = None,
                   description: str = "", tags: list[str] | None = None) -> ProjectRecord:
    """Create a new named project. Raises ValueError if the slug already exists."""
    if project_id is None:
        # Auto-generate a slug from the name
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
        slug = slug or "project"
        # Ensure uniqueness
        root = _projects_root(data_dir)
        candidate = slug
        i = 1
        while (root / candidate).exists():
            candidate = f"{slug}-{i}"
            i += 1
        project_id = candidate

    _validate_project_id(project_id)
    d = _project_dir(data_dir, project_id)
    if d.exists():
        raise ValueError(f"Project '{project_id}' already exists")

    rec = ProjectRecord(
        project_id=project_id,
        name=name,
        description=description,
        tags=tags or [],
    )
    d.mkdir(parents=True)
    (d / "runs").mkdir()
    _project_file(data_dir, project_id).write_text(rec.model_dump_json(indent=2))
    return rec


def get_project(data_dir: Path, project_id: str) -> ProjectRecord:
    f = _project_file(data_dir, project_id)
    if not f.exists():
        raise KeyError(f"Project '{project_id}' not found")
    return ProjectRecord.model_validate_json(f.read_text())


def list_projects(data_dir: Path) -> list[ProjectRecord]:
    root = _projects_root(data_dir)
    if not root.exists():
        return []
    out = []
    for d in sorted(root.iterdir()):
        f = d / "project.json"
        if f.exists():
            try:
                out.append(ProjectRecord.model_validate_json(f.read_text()))
            except Exception:
                pass  # corrupted entry — skip gracefully
    return out


def update_project(data_dir: Path, project_id: str, name: str | None = None,
                   description: str | None = None, tags: list[str] | None = None) -> ProjectRecord:
    rec = get_project(data_dir, project_id)
    if name is not None:
        rec.name = name
    if description is not None:
        rec.description = description
    if tags is not None:
        rec.tags = tags
    rec.updated_ts = time.time()
    _project_file(data_dir, project_id).write_text(rec.model_dump_json(indent=2))
    return rec


def new_run_for_project(data_dir: Path, project_id: str,
                        label: str = "") -> tuple[str, Path]:
    """Create a new run directory inside a project. Returns (run_id, run_path)."""
    rec = get_project(data_dir, project_id)
    run_id = uuid.uuid4().hex[:12]
    d = _run_dir(data_dir, project_id, run_id)
    d.mkdir(parents=True)

    run_rec = RunRecord(run_id=run_id, project_id=project_id, label=label)
    (d / "run.json").write_text(run_rec.model_dump_json(indent=2))

    rec.runs.append(run_id)
    rec.updated_ts = time.time()
    _project_file(data_dir, project_id).write_text(rec.model_dump_json(indent=2))
    return run_id, d


def get_run(data_dir: Path, project_id: str, run_id: str) -> RunRecord:
    d = _run_dir(data_dir, project_id, run_id)
    f = d / "run.json"
    if not f.exists():
        raise KeyError(f"Run '{run_id}' not found in project '{project_id}'")
    return RunRecord.model_validate_json(f.read_text())


def update_run(data_dir: Path, project_id: str, run_id: str,
               status: str | None = None, finding_count: int | None = None,
               documents: list[DocumentVersionRecord] | None = None) -> RunRecord:
    d = _run_dir(data_dir, project_id, run_id)
    rec = get_run(data_dir, project_id, run_id)
    if status is not None:
        rec.status = status
    if finding_count is not None:
        rec.finding_count = finding_count
    if documents is not None:
        rec.documents = documents
    (d / "run.json").write_text(rec.model_dump_json(indent=2))
    return rec


def run_path(data_dir: Path, project_id: str, run_id: str) -> Path:
    """Return the run directory path; raises if it doesn't exist."""
    d = _run_dir(data_dir, project_id, run_id)
    if not d.is_dir():
        raise FileNotFoundError(f"Run directory not found: {d}")
    return d


def resolve_run_dir(data_dir: Path, project_id: str, run_id: str) -> Path:
    """Resolve run directory across named project runs and standalone/demo run pools."""
    try:
        d = _run_dir(data_dir, project_id, run_id)
        if d.is_dir():
            return d
    except ValueError:
        pass

    _validate_project_id(run_id)
    pool_dir = Path(data_dir) / "runs" / run_id
    if pool_dir.is_dir():
        return pool_dir

    raise FileNotFoundError(f"Run directory not found for project '{project_id}', run '{run_id}'")


def project_summary(data_dir: Path, project_id: str) -> dict:
    """Aggregate summary for the project dashboard."""
    from . import review as R
    rec = get_project(data_dir, project_id)
    total_findings = 0
    open_findings = 0
    confirmed = 0
    dismissed = 0
    all_docs: set[str] = set()

    for run_id in rec.runs:
        try:
            run_rec = get_run(data_dir, project_id, run_id)
            rdir = _run_dir(data_dir, project_id, run_id)

            # Count findings from the run's findings.json
            findings_file = rdir / "findings.json"
            if findings_file.exists():
                raw = json.loads(findings_file.read_text())
                for f in raw:
                    total_findings += 1
                    state = f.get("review_state", "needs_human_review")
                    if state in ("needs_human_review", "under_review", "needs_clarification"):
                        open_findings += 1
                    elif state == "confirmed":
                        confirmed += 1
                    elif state == "dismissed":
                        dismissed += 1

            # Collect documents
            for d in run_rec.documents:
                all_docs.add(d.doc_id)
        except Exception:
            pass

    return {
        "project_id": project_id,
        "name": rec.name,
        "description": rec.description,
        "run_count": len(rec.runs),
        "document_count": len(all_docs),
        "total_findings": total_findings,
        "open_findings": open_findings,
        "confirmed_findings": confirmed,
        "dismissed_findings": dismissed,
        "consistency_score": max(0, 100 - open_findings * 10) if total_findings > 0 else 100,
        "created_ts": rec.created_ts,
        "updated_ts": rec.updated_ts,
        "tags": rec.tags,
    }
