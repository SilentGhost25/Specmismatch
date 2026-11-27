"""Building intelligence graph — change impact estimation engine.

Extends the existing NetworkX component graph (core/graph.py) with:
- Additional node types: column, slab, wall, room, boq_item, specification_clause
- Additional edge types: affects_quantity, depends_on_spec, change_impacts
- ImpactPath traversal: finding → affected component → related docs → BOQ items

IMPORTANT: All impact estimates are ESTIMATE_ONLY. The system never certifies
engineering consequences. Human professional review is mandatory.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import Optional

from .change_event import AffectedItem, ImpactEstimate, ImpactSeverity
from .schemas import Fact, Finding, FindingType


# ---------------------------------------------------------------------------
# Extended node/edge type constants
# ---------------------------------------------------------------------------

# Node types (extend the existing: project, document, beam, property, evidence, revision)
NT_COLUMN = "column"
NT_SLAB = "slab"
NT_WALL = "wall"
NT_ROOM = "room"
NT_BOQ_ITEM = "boq_item"
NT_SPEC_CLAUSE = "specification_clause"

# Edge types (extend: mentions, has_property, supported_by, links_to)
ET_AFFECTS_QUANTITY = "affects_quantity"
ET_DEPENDS_ON_SPEC = "depends_on_spec"
ET_CHANGE_IMPACTS = "change_impacts"
ET_STRUCTURAL_DEPENDENCY = "structural_dependency"


# ---------------------------------------------------------------------------
# Graph enrichment
# ---------------------------------------------------------------------------

def enrich_graph_with_component_types(G, facts: list[Fact]) -> None:
    """Add extended component type nodes to an existing NetworkX graph.

    Called AFTER the base build_graph() from core/graph.py has run.
    Looks for component_id patterns that suggest columns, slabs, walls, rooms.
    """
    import re
    _COL_RX = re.compile(r"^C(?:OL)?[-_]?\d{1,3}$", re.IGNORECASE)
    _SLAB_RX = re.compile(r"^S(?:LAB)?[-_]?\d{1,3}$|^FS\d", re.IGNORECASE)
    _WALL_RX = re.compile(r"^W(?:ALL)?[-_]?\d{1,3}$", re.IGNORECASE)
    _ROOM_RX = re.compile(r"^R(?:OOM)?[-_]?\d{1,3}$|^RM\d", re.IGNORECASE)

    for fact in facts:
        cid = fact.component_id
        if not cid:
            continue
        node_type = None
        if _COL_RX.match(cid):
            node_type = NT_COLUMN
        elif _SLAB_RX.match(cid):
            node_type = NT_SLAB
        elif _WALL_RX.match(cid):
            node_type = NT_WALL
        elif _ROOM_RX.match(cid):
            node_type = NT_ROOM

        if node_type and cid not in G:
            G.add_node(cid, type=node_type, component_id=cid,
                       confirmed=False, inferred=True)
            # Link to source document
            doc_node = fact.provenance.doc_id
            if doc_node in G:
                G.add_edge(doc_node, cid, type="mentions", confirmed=False)


def add_boq_items(G, boq_data: list[dict]) -> None:
    """Add BOQ items to the graph.

    boq_data: list of dicts with keys: item_id, description, component_ref,
              quantity, unit, doc_id.
    """
    for item in boq_data:
        iid = item["item_id"]
        G.add_node(iid, type=NT_BOQ_ITEM, **item)
        comp_ref = item.get("component_ref")
        if comp_ref and comp_ref in G:
            G.add_edge(comp_ref, iid, type=ET_AFFECTS_QUANTITY, confirmed=True)


def add_spec_clauses(G, spec_data: list[dict]) -> None:
    """Add specification clause nodes.

    spec_data: list of dicts with keys: clause_id, title, component_ref, doc_id.
    """
    for clause in spec_data:
        cid = clause["clause_id"]
        G.add_node(cid, type=NT_SPEC_CLAUSE, **clause)
        comp_ref = clause.get("component_ref")
        if comp_ref and comp_ref in G:
            G.add_edge(comp_ref, cid, type=ET_DEPENDS_ON_SPEC, confirmed=True)


# ---------------------------------------------------------------------------
# Change impact traversal
# ---------------------------------------------------------------------------

def estimate_change_impact(finding: Finding, G,
                            facts: list[Fact]) -> ImpactEstimate:
    """Traverse the graph from a finding's subject and estimate downstream impacts.

    Rules:
    - Only DIMENSION_CONFLICT and UNRESOLVED_REFERENCE findings generate impacts.
    - All estimates are labelled ESTIMATE_ONLY.
    - Graph traversal depth is capped at 3 hops to avoid runaway.
    - BOQ items reachable via affects_quantity edges are listed for rechecking.

    Returns:
        ImpactEstimate with severity, affected items, and documents to recheck.
    """
    estimate_id = hashlib.sha1(
        f"impact|{finding.finding_id}|{time.time()}".encode()
    ).hexdigest()[:12]

    if finding.type not in (
        FindingType.DIMENSION_CONFLICT, FindingType.UNRESOLVED_REFERENCE,
        FindingType.MATERIAL_CONFLICT, FindingType.REVISION_INCONSISTENCY
    ):
        return ImpactEstimate(
            estimate_id=estimate_id,
            change_event_id=finding.finding_id,
            severity=ImpactSeverity.UNKNOWN,
            affected_items=[],
        )

    subject = finding.subject.split(":")[0]  # e.g. "B07" from "B07:depth"
    affected: list[AffectedItem] = []
    docs_to_recheck: set[str] = set()

    # BFS from subject node up to depth 3
    if subject in G:
        visited = {subject}
        queue = [(subject, 0)]
        while queue:
            node, depth = queue.pop(0)
            if depth >= 3:
                continue
            for neighbor in G.neighbors(node):
                if neighbor in visited:
                    continue
                visited.add(neighbor)
                ndata = G.nodes[neighbor]
                ntype = ndata.get("type", "unknown")

                # Document neighbors → add to recheck list
                if ntype == "document":
                    docs_to_recheck.add(neighbor)
                    affected.append(AffectedItem(
                        item_type="document",
                        item_id=neighbor,
                        item_label=neighbor,
                        relationship=f"references_{subject}",
                        confidence=0.8 if depth == 1 else 0.5,
                    ))

                # BOQ items → quantity may be affected
                elif ntype == NT_BOQ_ITEM:
                    affected.append(AffectedItem(
                        item_type="boq_item",
                        item_id=neighbor,
                        item_label=ndata.get("description", neighbor),
                        relationship=ET_AFFECTS_QUANTITY,
                        confidence=0.6,
                        note="Quantity may need recalculation if dimension changes.",
                    ))

                # Other components → structural dependency
                elif ntype in (NT_COLUMN, NT_SLAB, NT_WALL, "beam"):
                    affected.append(AffectedItem(
                        item_type="component",
                        item_id=neighbor,
                        item_label=neighbor,
                        relationship=ET_STRUCTURAL_DEPENDENCY,
                        confidence=0.5,
                        note="ESTIMATE ONLY. Verify structural dependency with engineer.",
                    ))

                queue.append((neighbor, depth + 1))

    # Determine severity
    if finding.type == FindingType.DIMENSION_CONFLICT:
        severity = ImpactSeverity.HIGH if any(
            a.item_type == "boq_item" for a in affected
        ) else ImpactSeverity.MEDIUM
    elif finding.type == FindingType.REVISION_INCONSISTENCY:
        severity = ImpactSeverity.MEDIUM
    elif finding.type == FindingType.UNRESOLVED_REFERENCE:
        severity = ImpactSeverity.MEDIUM
    else:
        severity = ImpactSeverity.LOW

    # Evidence facts source docs → always recheck those
    for fact in finding.evidence:
        docs_to_recheck.add(fact.provenance.doc_id)

    return ImpactEstimate(
        estimate_id=estimate_id,
        change_event_id=finding.finding_id,
        severity=severity,
        affected_items=affected,
        quantity_delta_note=(
            "Concrete volume and reinforcement quantities may be affected. "
            "Recalculate with verified dimensions." if severity == ImpactSeverity.HIGH else ""
        ),
        documents_to_recheck=sorted(docs_to_recheck),
    )


def build_impact_graph_summary(G) -> dict:
    """Return a D3-compatible JSON summary of the full component graph."""
    nodes = []
    links = []

    for node_id, data in G.nodes(data=True):
        nodes.append({
            "id": node_id,
            "type": data.get("type", "unknown"),
            "label": data.get("component_id", node_id),
            "confirmed": data.get("confirmed", True),
            "inferred": data.get("inferred", False),
        })

    seen_edges: set[tuple] = set()
    for u, v, data in G.edges(data=True):
        edge_key = (min(u, v), max(u, v), data.get("type", ""))
        if edge_key in seen_edges:
            continue
        seen_edges.add(edge_key)
        links.append({
            "source": u,
            "target": v,
            "type": data.get("type", ""),
            "confirmed": data.get("confirmed", True),
        })

    return {
        "nodes": nodes,
        "links": links,
        "node_count": len(nodes),
        "link_count": len(links),
        "disclaimer": "Graph edges marked inferred=true are derived from document content and have not been independently verified.",
    }
