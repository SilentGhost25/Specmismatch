import asyncio
import json

import pytest

pytest.importorskip("mcp")

from specmismatch.mcp_server.server import mcp  # noqa: E402
from specmismatch.synthetic import generate_project, make_variant, oracle_facts  # noqa: E402


def _call(name, args):
    async def go():
        return await mcp.call_tool(name, args)
    return asyncio.run(go())


def test_tools_registered():
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert {"ping", "normalize_component_id", "detect_mismatches", "list_data_files"} <= names


def test_detect_via_mcp():
    spec = generate_project(0)
    facts = [f.model_dump(mode="json")
             for f in oracle_facts(spec.project_id, make_variant(spec, "dimension_conflict"))]
    out = _call("detect_mismatches", {"facts": facts})
    text = json.dumps(out, default=str)
    assert "dimension_conflict" in text


def test_path_escape_rejected():
    with pytest.raises(Exception):
        _call("list_data_files", {"subdir": "../.."})


def test_all_workflow_tools_registered_and_secure(tmp_path, monkeypatch):
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert {"ingest_document", "preprocess_page", "classify_regions", "restore_patch", "generate_augmentation",
            "extract_facts", "build_graph", "detect_run_mismatches", "generate_report",
            "draft_rfi", "evaluate_arbitration"} <= names
    from specmismatch import workflow as W
    with pytest.raises(PermissionError):
        W.ingest_document(tmp_path, "../secrets.pdf")
    with pytest.raises(PermissionError):
        W.preprocess_page(tmp_path, "../../x", "a.pdf")


def test_draft_rfi_and_arbitration_tools(tmp_path, monkeypatch):
    import specmismatch.mcp_server.server as S
    from specmismatch import store
    monkeypatch.setattr(S, "DATA_DIR", tmp_path)
    run_id, d = store.new_run(tmp_path)
    store.save_findings(d, [])

    rfi_out = _call("draft_rfi", {"run_id": run_id})
    assert "REQUEST FOR INFORMATION" in str(rfi_out)

    arb_out = _call("evaluate_arbitration", {"run_id": run_id})
    assert "CLEAN" in str(arb_out)
