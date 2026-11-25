"""Path allow-listing for anything reachable through MCP. No arbitrary paths, no commands."""

from __future__ import annotations

from pathlib import Path

ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".json", ".csv", ".txt", ".yaml"}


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
