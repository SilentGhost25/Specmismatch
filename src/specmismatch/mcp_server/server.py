"""Thin MCP wrapper over specmismatch.core. No logic lives here.

Run (stdio):            python -m specmismatch.mcp_server.server
Run (HTTP, localhost):  SPECMISMATCH_TRANSPORT=streamable-http python -m specmismatch.mcp_server.server

Tools registered now: ping, normalize_component_id, detect_mismatches, list_data_files.
Planned tools are listed in PROJECT.md section 4; add each as a wrapper once its core function
exists and has tests. Never add a tool that accepts a shell command or an unrestricted path.
"""

from __future__ import annotations

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from specmismatch.core.entities import normalize_beam_id
from specmismatch.core.rules import RuleConfig, detect_mismatches as _detect
from specmismatch.core.schemas import Fact
from specmismatch.core.security import resolve_inside
from specmismatch import workflow as W

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))

mcp = MCPServer("specmismatch")


@mcp.tool()
def ping() -> str:
    """Health check."""
    return "pong"


@mcp.tool()
def normalize_component_id(raw: str) -> str | None:
    """Normalise a beam ID ('b-12' -> 'B12'). Returns null if it cannot be matched."""
    return normalize_beam_id(raw)


@mcp.tool()
def detect_mismatches(facts: list[dict], normalize_ids: bool = True,
                      convert_units: bool = True) -> list[dict]:
    """Run the deterministic consistency checks over extracted facts (see schemas.Fact)."""
    parsed = [Fact.model_validate(f) for f in facts]
    cfg = RuleConfig(normalize_ids=normalize_ids, convert_units=convert_units)
    return [f.model_dump(mode="json") for f in _detect(parsed, cfg)]


@mcp.tool()
def list_data_files(subdir: str = "") -> list[str]:
    """List allowed files under the data directory. Paths outside it are rejected."""
    target = resolve_inside(DATA_DIR, subdir, suffixes=set())
    if not target.is_dir():
        return []
    return sorted(p.name for p in target.iterdir() if p.is_file())


@mcp.tool()
def ingest_document(path: str, run_id: str | None = None) -> dict:
    """Register a PDF (path inside the data folder) in a run; returns run_id and doc_id."""
    return W.ingest_document(DATA_DIR, path, run_id)


@mcp.tool()
def preprocess_page(run_id: str, doc_id: str, method: str = "none") -> dict:
    """OpenCV preprocessing variant of a page (none, otsu, adaptive, clahe, upscale2, upscale2_otsu, denoise)."""
    return W.preprocess_page(DATA_DIR, run_id, doc_id, method)


@mcp.tool()
def classify_regions(run_id: str, doc_id: str, classifier: str = "regex") -> list[dict]:
    """Find text regions on a page and label them (beam_id, dimension, revision, unit_note, other)."""
    return W.classify_regions(DATA_DIR, run_id, doc_id, classifier)


@mcp.tool()
def restore_patch(run_id: str, doc_id: str, bbox: dict, method: str = "dae") -> dict:
    """Restore one crop (dae, vae or diffusion) for inspection. The original crop is kept; never used as evidence."""
    return W.restore_patch(DATA_DIR, run_id, doc_id, bbox, method)


@mcp.tool()
def generate_augmentation(run_id: str, kind: str = "blur", severity: int = 2, doc_id: str | None = None,
                          n: int = 4) -> dict:
    """Training augmentation images (degraded copies, or kind='gan_linework'). Never contains engineering values."""
    return W.generate_augmentation(DATA_DIR, run_id, kind, severity, doc_id, n)


@mcp.tool()
def extract_facts(run_id: str, classifier: str = "regex") -> dict:
    """Read all ingested documents of a run into facts with page/box evidence."""
    return W.extract_facts(DATA_DIR, run_id, classifier)


@mcp.tool()
def build_graph(run_id: str) -> dict:
    """Summarise the component/document graph of a run."""
    return W.build_graph_tool(DATA_DIR, run_id)


@mcp.tool()
def detect_run_mismatches(run_id: str, normalize_ids: bool = True, convert_units: bool = True) -> list[dict]:
    """Run the deterministic rules over a run's facts. Findings are for human review only."""
    return W.detect_run(DATA_DIR, run_id, normalize_ids, convert_units)


@mcp.tool()
def generate_report(run_id: str) -> dict:
    """Write the HTML evidence report for a run; returns its path inside the data folder."""
    return W.generate_report(DATA_DIR, run_id)


@mcp.tool()
def draft_rfi(run_id: str, recipient: str = "Structural Engineer of Record (SEOR)") -> str:
    """Draft a formal engineering Request For Information (RFI) in Markdown for flagged findings."""
    return W.draft_rfi(DATA_DIR, run_id, recipient)


@mcp.tool()
def evaluate_arbitration(run_id: str) -> dict:
    """Provide a third-opinion discrepancy assessment and breakdown on run findings."""
    return W.evaluate_arbitration(DATA_DIR, run_id)


def main() -> None:
    transport = os.environ.get("SPECMISMATCH_TRANSPORT", "stdio")
    if transport == "streamable-http":  # always bound to localhost
        mcp.run(transport="streamable-http", host="127.0.0.1",
                port=int(os.environ.get("SPECMISMATCH_PORT", "8765")))
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
