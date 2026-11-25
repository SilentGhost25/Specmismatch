"""Ghost Change Detector: Unclouded Revision Diffing Engine.

Detects unbubbled/unclouded alterations between drawing revision sets,
preventing field rework and contractor cost overruns.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.schemas import BBox, Fact, Prop


@dataclass
class GhostChange:
    change_id: str
    sheet_name: str
    bbox: BBox
    change_type: str
    old_value: str | float | None
    new_value: str | float | None
    is_clouded: bool
    estimated_rework_cost: float
    description: str


def detect_ghost_changes(
    rev_a_facts: list[Fact],
    rev_b_facts: list[Fact],
    revision_clouds: list[BBox] | None = None,
) -> list[GhostChange]:
    """Compare facts between Revision A and Revision B to detect unclouded changes."""
    ghosts: list[GhostChange] = []
    clouds = revision_clouds or []

    # Map facts by (component_id, prop)
    map_a: dict[tuple[str, Prop], Fact] = {}
    for f in rev_a_facts:
        if f.component_id:
            map_a[(f.component_id, f.prop)] = f

    map_b: dict[tuple[str, Prop], Fact] = {}
    for f in rev_b_facts:
        if f.component_id:
            map_b[(f.component_id, f.prop)] = f

    # Find differences in Revision B
    idx = 1
    for (comp_id, prop), fact_b in map_b.items():
        fact_a = map_a.get((comp_id, prop))
        if fact_a and fact_a.value != fact_b.value:
            # Check if fact_b's bbox is inside any revision cloud
            b_box = fact_b.provenance.bbox or BBox(x1=0, y1=0, x2=10, y2=10)
            is_clouded = False
            for c in clouds:
                # Bounding box intersection check
                if not (b_box.x2 < c.x1 or b_box.x1 > c.x2 or b_box.y2 < c.y1 or b_box.y1 > c.y2):
                    is_clouded = True
                    break

            if not is_clouded:
                cost_estimate = 4500.0  # standard engineering change-order impact
                ghosts.append(GhostChange(
                    change_id=f"GHOST-{idx:03d}",
                    sheet_name=fact_b.provenance.doc_id,
                    bbox=b_box,
                    change_type=f"unclouded_{prop.value}_change",
                    old_value=fact_a.value,
                    new_value=fact_b.value,
                    is_clouded=False,
                    estimated_rework_cost=cost_estimate,
                    description=(
                        f"Element '{comp_id}' {prop.value} altered from {fact_a.value} to {fact_b.value} "
                        f"in {fact_b.provenance.doc_id} WITHOUT a revision cloud. High risk of on-site rework."
                    ),
                ))
                idx += 1

    return ghosts
