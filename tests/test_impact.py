"""Tests for Phase 5: building intelligence graph & BFS change impact estimation."""
from __future__ import annotations

import networkx as nx

from specmismatch.core.change_event import ImpactSeverity
from specmismatch.core.impact import (
    NT_BOQ_ITEM,
    add_boq_items,
    build_impact_graph_summary,
    enrich_graph_with_component_types,
    estimate_change_impact,
)
from specmismatch.core.schemas import DocType, Fact, Finding, FindingType, Prop, Provenance


def test_estimate_change_impact_bfs_and_d3_summary():
    G = nx.DiGraph()
    G.add_node("B07", type="beam", component_id="B07")
    G.add_node("Drawing.pdf", type="document", component_id="Drawing.pdf")
    G.add_edge("B07", "Drawing.pdf", type="appears_in")

    prov = Provenance(doc_id="Drawing.pdf", doc_type=DocType.DRAWING, page=1, extractor="pdfplumber")
    fact = Fact(
        fact_id="f1",
        project_id="p1",
        component_id="C01",
        prop=Prop.WIDTH,
        value=300.0,
        unit="mm",
        raw_text="C01 300mm",
        provenance=prov,
    )
    enrich_graph_with_component_types(G, [fact])
    add_boq_items(
        G,
        [{"item_id": "BOQ-10", "description": "Concrete B07", "component_ref": "B07", "quantity": 12.0, "unit": "m3"}],
    )

    finding = Finding(
        finding_id="find-1",
        type=FindingType.DIMENSION_CONFLICT,
        project_id="p1",
        subject="B07:depth",
        message="Depth mismatch",
        evidence=[fact],
    )

    impact = estimate_change_impact(finding, G, [fact])
    assert "ESTIMATE ONLY" in impact.disclaimer
    assert impact.severity == ImpactSeverity.HIGH
    assert any(item.item_id == "BOQ-10" for item in impact.affected_items)
    assert "Drawing.pdf" in impact.documents_to_recheck

    summary = build_impact_graph_summary(G)
    assert summary["node_count"] >= 4
    assert summary["link_count"] >= 2
    assert any(n["id"] == "BOQ-10" and n["type"] == NT_BOQ_ITEM for n in summary["nodes"])
