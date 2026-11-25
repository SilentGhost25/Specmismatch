"""Run artifacts: every analysis writes to data/runs/<run_id>/ so MCP tools can refer to it by id."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from .core.schemas import Fact, Finding

_RUN_ID = re.compile(r"^[a-f0-9]{12}$")


def new_run(data_dir: Path) -> tuple[str, Path]:
    rid = uuid.uuid4().hex[:12]
    d = Path(data_dir) / "runs" / rid
    d.mkdir(parents=True, exist_ok=False)
    return rid, d


def run_dir(data_dir: Path, run_id: str) -> Path:
    """Validate the id shape first so a run id can never be a path."""
    if not _RUN_ID.match(run_id):
        raise PermissionError("invalid run id")
    d = Path(data_dir) / "runs" / run_id
    if not d.is_dir():
        raise FileNotFoundError(f"unknown run {run_id}")
    return d


def save_facts(d: Path, facts: list[Fact]) -> None:
    (d / "facts.json").write_text(json.dumps([f.model_dump(mode="json") for f in facts], indent=1))


def load_facts(d: Path) -> list[Fact]:
    return [Fact.model_validate(x) for x in json.loads((d / "facts.json").read_text())]


def save_findings(d: Path, findings: list[Finding]) -> None:
    (d / "findings.json").write_text(json.dumps([f.model_dump(mode="json") for f in findings], indent=1))


def load_findings(d: Path) -> list[Finding]:
    return [Finding.model_validate(x) for x in json.loads((d / "findings.json").read_text())]
