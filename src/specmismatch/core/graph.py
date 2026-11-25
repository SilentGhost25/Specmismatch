"""Evidence graph (NetworkX). A provenance view over Facts; the rules decide mismatches."""

from __future__ import annotations

import networkx as nx

from .entities import normalize_beam_id
from .schemas import DocType, Fact, Prop


def build_graph(facts: list[Fact]) -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    for n, f in enumerate(facts):
        pid, doc = f.project_id, f.provenance.doc_id
        g.add_node(f"project:{pid}", kind="project")
        g.add_node(f"doc:{doc}", kind="document", doc_type=f.provenance.doc_type.value)
        g.add_edge(f"doc:{doc}", f"project:{pid}", rel="belongs_to")

        ev = f"evidence:{n}"
        g.add_node(ev, kind="evidence", page=f.provenance.page,
                   bbox=f.provenance.bbox.model_dump() if f.provenance.bbox else None,
                   ocr_confidence=f.provenance.ocr_confidence, extractor=f.provenance.extractor,
                   raw_text=f.raw_text)
        g.add_edge(ev, f"doc:{doc}", rel="located_in")

        if f.prop == Prop.DOC_REVISION:
            rev = f"revision:{pid}:{f.value}"
            g.add_node(rev, kind="revision", value=f.value)
            g.add_edge(f"doc:{doc}", rev, rel="has_revision", evidence=ev)
            continue
        if f.prop == Prop.APPROVED_REVISION:
            rev = f"revision:{pid}:{f.value}"
            g.add_node(rev, kind="revision", value=f.value)
            g.add_edge(f"doc:{f.subject_doc_id}", rev, rel="approved_revision", evidence=ev)
            continue

        key = normalize_beam_id(f.component_id)
        if key is None:
            g.add_node(f"unresolved:{pid}:{f.component_id}@{doc}", kind="unresolved")
            g.add_edge(ev, f"unresolved:{pid}:{f.component_id}@{doc}", rel="could_not_match")
            continue
        beam = f"beam:{pid}:{key}"
        g.add_node(beam, kind="beam", beam_id=key)
        rel = "listed_in" if f.provenance.doc_type == DocType.SCHEDULE else "appears_in"
        g.add_edge(beam, f"doc:{doc}", rel=rel)
        if f.prop in (Prop.WIDTH, Prop.DEPTH):
            pnode = f"prop:{pid}:{key}:{f.prop.value}:{doc}"
            g.add_node(pnode, kind="property", prop=f.prop.value, value=f.value, unit=f.unit)
            g.add_edge(beam, pnode, rel="has_property")
            g.add_edge(pnode, ev, rel="supported_by")
    return g


def graph_summary(g: nx.MultiDiGraph) -> dict[str, int]:
    kinds: dict[str, int] = {}
    for _, data in g.nodes(data=True):
        kinds[data.get("kind", "?")] = kinds.get(data.get("kind", "?"), 0) + 1
    return {"nodes": g.number_of_nodes(), "edges": g.number_of_edges(), **kinds}
