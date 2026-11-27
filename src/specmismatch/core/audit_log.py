"""Append-only audit log for all tool calls and finding state changes.

Design rules:
- The log is append-only. Entries are never modified or deleted.
- Every entry records who, what, when, and the outcome.
- No sensitive content (API keys, document content) is logged — only metadata.
- Log entries are written as JSONL (one JSON object per line) for easy streaming.

Storage:
    data/audit.log          ← global audit log
    data/projects/{project_id}/audit.log  ← project-scoped log (also written)
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Optional

_GLOBAL_LOG: Optional[Path] = None


def _get_global_log(data_dir: Path) -> Path:
    return Path(data_dir) / "audit.log"


def _get_project_log(data_dir: Path, project_id: str) -> Path:
    return Path(data_dir) / "projects" / project_id / "audit.log"


def _write_entry(log_path: Path, entry: dict) -> None:
    """Append one JSON line to the log. Creates the file if needed."""
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except Exception:
        pass  # Never let logging failure crash the main application


def log_tool_call(data_dir: Path, tool_name: str, actor: str = "system",
                  project_id: Optional[str] = None, run_id: Optional[str] = None,
                  args_summary: Optional[dict] = None, outcome: str = "ok",
                  error: Optional[str] = None, duration_ms: float = 0.0) -> None:
    """Log one tool/API call."""
    entry = {
        "ts": time.time(),
        "event": "tool_call",
        "tool": tool_name,
        "actor": actor,
        "project_id": project_id,
        "run_id": run_id,
        "args_summary": args_summary or {},
        "outcome": outcome,
        "error": error,
        "duration_ms": round(duration_ms, 1),
    }
    _write_entry(_get_global_log(data_dir), entry)
    if project_id:
        _write_entry(_get_project_log(data_dir, project_id), entry)


def log_review_action(data_dir: Path, project_id: str, run_id: str,
                      finding_id: str, reviewer: str, old_state: str,
                      new_state: str, note_len: int = 0) -> None:
    """Log a finding review state change."""
    entry = {
        "ts": time.time(),
        "event": "review_action",
        "project_id": project_id,
        "run_id": run_id,
        "finding_id": finding_id,
        "reviewer": reviewer,
        "old_state": old_state,
        "new_state": new_state,
        "note_chars": note_len,  # length only, never content
    }
    _write_entry(_get_global_log(data_dir), entry)
    _write_entry(_get_project_log(data_dir, project_id), entry)


def log_document_upload(data_dir: Path, project_id: str, run_id: str,
                        doc_id: str, file_size_bytes: int, page_count: int,
                        doc_type: Optional[str] = None,
                        is_duplicate: bool = False) -> None:
    """Log a document upload event."""
    entry = {
        "ts": time.time(),
        "event": "document_upload",
        "project_id": project_id,
        "run_id": run_id,
        "doc_id": doc_id,
        "file_size_bytes": file_size_bytes,
        "page_count": page_count,
        "doc_type": doc_type,
        "is_duplicate": is_duplicate,
    }
    _write_entry(_get_global_log(data_dir), entry)
    _write_entry(_get_project_log(data_dir, project_id), entry)


def log_analysis_complete(data_dir: Path, project_id: str, run_id: str,
                          fact_count: int, finding_count: int,
                          duration_ms: float, warnings: list[str]) -> None:
    """Log the completion of a full analysis run."""
    entry = {
        "ts": time.time(),
        "event": "analysis_complete",
        "project_id": project_id,
        "run_id": run_id,
        "fact_count": fact_count,
        "finding_count": finding_count,
        "duration_ms": round(duration_ms, 1),
        "warning_count": len(warnings),
    }
    _write_entry(_get_global_log(data_dir), entry)
    _write_entry(_get_project_log(data_dir, project_id), entry)


def read_recent_log(data_dir: Path, project_id: Optional[str] = None,
                    n: int = 100) -> list[dict]:
    """Read the last n lines from the audit log (global or project-scoped)."""
    log_path = (_get_project_log(data_dir, project_id)
                if project_id else _get_global_log(data_dir))
    if not log_path.exists():
        return []
    lines = log_path.read_text(encoding="utf-8").strip().split("\n")
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out
