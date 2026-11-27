"""Path allow-listing for anything reachable through MCP. No arbitrary paths, no commands."""

from __future__ import annotations

from pathlib import Path

ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".json", ".csv", ".txt", ".yaml"}

MAX_PDF_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_PDF_PAGES = 20


def validate_upload_size(size_bytes: int) -> None:
    """Raise ValueError if an uploaded file exceeds MAX_PDF_SIZE_BYTES."""
    if size_bytes < 0:
        raise ValueError("Upload size cannot be negative")
    if size_bytes > MAX_PDF_SIZE_BYTES:
        mb = MAX_PDF_SIZE_BYTES // (1024 * 1024)
        raise ValueError(f"File size {size_bytes} bytes exceeds maximum allowed {mb} MB")


def resolve_inside(root: Path, user_path: str, suffixes: set[str] | None = None) -> Path:
    """Resolve user_path under root; raise PermissionError on escape or disallowed suffix."""
    root = root.resolve()
    candidate = (root / user_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise PermissionError(f"path escapes data directory: {user_path!r}")
    allowed = suffixes if suffixes is not None else ALLOWED_SUFFIXES
    if candidate.is_file() or candidate.suffix:
        if candidate.suffix.lower() not in allowed:
            raise PermissionError(f"file type not allowed: {candidate.suffix!r}")
    return candidate
