"""Document metadata model and multi-page ingestion helpers.

Extends the existing workflow.py ingestion with:
- SHA-256 hash for duplicate detection
- Page count from pypdfium2
- Upload timestamp
- Classifier confidence
- Duplicate-of tracking (same hash = new revision of same content)

This module is consumed by the new /api/projects routes and by the extended
analyze_project_uploads() workflow.

Design rules:
- Original PDFs are NEVER modified.
- Duplicates are flagged, not silently merged.
- Every ingested page retains its page number in provenance.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class DocumentMeta(BaseModel):
    """Metadata captured at upload time for one PDF document."""
    doc_id: str                            # filename, e.g. "Drawing.pdf"
    project_id: str
    run_id: str
    file_path: str                         # path relative to data_dir
    file_hash: str                         # SHA-256 hex
    file_size_bytes: int
    page_count: int
    upload_ts: float = Field(default_factory=time.time)
    doc_type: Optional[str] = None         # classified type
    classifier_confidence: Optional[float] = None
    is_duplicate_of: Optional[str] = None  # hash of previous version if same content
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_page_count(pdf_path: Path) -> int:
    """Return the number of pages in a PDF using pypdfium2."""
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(pdf_path))
        count = len(doc)
        doc.close()
        return count
    except Exception:
        return 1  # safe default


def build_doc_meta(doc_id: str, project_id: str, run_id: str,
                   file_path: str, pdf_path: Path,
                   known_hashes: dict[str, str] | None = None) -> DocumentMeta:
    """Build DocumentMeta for an uploaded file.

    Args:
        known_hashes: dict mapping hash → doc_id for existing versions in this project.
                      Used to detect duplicates.
    """
    file_hash = sha256_file(pdf_path)
    page_count = get_page_count(pdf_path)
    file_size = pdf_path.stat().st_size

    is_duplicate_of = None
    if known_hashes and file_hash in known_hashes:
        is_duplicate_of = file_hash

    return DocumentMeta(
        doc_id=doc_id,
        project_id=project_id,
        run_id=run_id,
        file_path=file_path,
        file_hash=file_hash,
        file_size_bytes=file_size,
        page_count=page_count,
        is_duplicate_of=is_duplicate_of,
    )


def collect_project_hashes(project_id: str, data_dir: Path) -> dict[str, str]:
    """Collect all known file hashes across all runs of a project.

    Returns dict mapping hash → doc_id (most recent occurrence).
    Used for duplicate detection on upload.
    """
    from . import project_store as PS
    try:
        rec = PS.get_project(data_dir, project_id)
    except KeyError:
        return {}

    hashes: dict[str, str] = {}
    for run_id in rec.runs:
        try:
            run_rec = PS.get_run(data_dir, project_id, run_id)
            for d in run_rec.documents:
                hashes[d.file_hash] = d.doc_id
        except Exception:
            pass
    return hashes
