"""Change event and impact estimation models.

A ChangeEvent records a detected or reported modification to an engineering component
across document versions. An ImpactEstimate describes the potential downstream effects
of that change on related documents, components, and quantities.

IMPORTANT: All estimates are labelled ESTIMATE_ONLY. The system never certifies
engineering consequences. Human professional review is mandatory before acting on
any impact estimate.

Storage:
    data/projects/{project_id}/runs/{run_id}/changes.json
    — a list of ChangeEvent objects
"""

from __future__ import annotations

import time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ChangeType(str, Enum):
    DIMENSION_CHANGE = "dimension_change"         # a numeric dimension was modified
    MATERIAL_CHANGE = "material_change"           # a material specification was changed
    QUANTITY_CHANGE = "quantity_change"           # a BOQ quantity was changed
    REVISION_BUMP = "revision_bump"               # document revision was incremented
    COMPONENT_ADDED = "component_added"           # a new component appeared
    COMPONENT_REMOVED = "component_removed"       # a component was deleted from a document
    SPECIFICATION_CHANGE = "specification_change" # a clause or spec requirement changed


class ImpactSeverity(str, Enum):
    LOW = "low"           # cosmetic / administrative change
    MEDIUM = "medium"     # may affect other documents but no structural consequence expected
    HIGH = "high"         # likely affects structural calculations or quantities
    UNKNOWN = "unknown"   # insufficient data to estimate


class AffectedItem(BaseModel):
    """One potentially affected document, component, or calculation."""
    item_type: str       # "document" | "component" | "boq_item" | "calculation"
    item_id: str
    item_label: str
    relationship: str    # e.g. "references_same_component", "derives_quantity_from", ...
    confidence: float = 1.0
    note: str = ""


class ImpactEstimate(BaseModel):
    """Qualified downstream impact of a change. ESTIMATE ONLY — never verified engineering."""
    estimate_id: str
    change_event_id: str
    disclaimer: str = (
        "ESTIMATE ONLY. This impact analysis is generated from document relationships "
        "and is not a verified engineering calculation. Human professional review is required "
        "before taking any action based on this estimate."
    )
    severity: ImpactSeverity = ImpactSeverity.UNKNOWN
    affected_items: list[AffectedItem] = Field(default_factory=list)
    quantity_delta_note: str = ""   # e.g. "concrete volume may increase by ~12%"
    documents_to_recheck: list[str] = Field(default_factory=list)
    findings_to_reopen: list[str] = Field(default_factory=list)
    generated_ts: float = Field(default_factory=time.time)


class ChangeEvent(BaseModel):
    """One recorded engineering change detected across document versions."""
    event_id: str
    project_id: str
    run_id: str
    change_type: ChangeType
    component_id: Optional[str] = None      # e.g. "B07", "COL-12"
    component_type: str = "beam"            # "beam" | "column" | "slab" | "wall" | "room" | ...
    source_doc_id: str = ""                 # document where change was detected
    old_value: Optional[str] = None         # previous value as string
    new_value: Optional[str] = None         # new value as string
    unit: Optional[str] = None
    finding_id: Optional[str] = None        # associated finding if one was raised
    impact: Optional[ImpactEstimate] = None
    recorded_ts: float = Field(default_factory=time.time)
    recorded_by: str = "system"             # "system" for auto-detected; reviewer name for manual

    class Config:
        use_enum_values = True


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _changes_file(run_path) -> "Path":
    from pathlib import Path
    return Path(run_path) / "changes.json"


def load_changes(run_path) -> list[ChangeEvent]:
    f = _changes_file(run_path)
    if not f.exists():
        return []
    import json
    return [ChangeEvent.model_validate(x) for x in json.loads(f.read_text())]


def save_changes(run_path, changes: list[ChangeEvent]) -> None:
    import json
    _changes_file(run_path).write_text(
        json.dumps([c.model_dump(mode="json") for c in changes], indent=2)
    )


def record_change(run_path, event: ChangeEvent) -> None:
    """Append one change event to the run's change log."""
    changes = load_changes(run_path)
    changes.append(event)
    save_changes(run_path, changes)
