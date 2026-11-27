"""Frozen data contracts. Every module exchanges these types; change them only via DECISIONS.md."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DocType(str, Enum):
    DRAWING = "drawing"
    SCHEDULE = "schedule"
    REVISION_REGISTER = "revision_register"
    SPECIFICATION = "specification"   # Technical specification document
    BOQ = "boq"                       # Bill of Quantities


class Prop(str, Enum):
    WIDTH = "width"
    DEPTH = "depth"
    PRESENCE = "presence"  # the component ID occurs in this document
    DOC_REVISION = "doc_revision"  # revision a document states about itself
    APPROVED_REVISION = "approved_revision"  # revision register entry for subject_doc_id


class BBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float

    @model_validator(mode="after")
    def _ordered(self) -> "BBox":
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError("bbox must satisfy x2>=x1 and y2>=y1")
        return self


class Provenance(BaseModel):
    doc_id: str
    doc_type: DocType
    page: int = Field(ge=1)
    bbox: BBox | None = None
    ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extractor: str = "unknown"  # versioned model/method id, e.g. "tesseract-5.3+whitelist-v1"
    source_crop: str | None = None  # relative artifact path of the cropped evidence image


class Fact(BaseModel):
    """One extracted statement with its evidence. The rule engine only ever sees Facts."""

    project_id: str
    prop: Prop
    component_id: str | None = None  # RAW text as extracted; the rules normalise it
    value: float | str | bool | None = None
    unit: str | None = None  # None means "unit not established" and is never guessed
    subject_doc_id: str | None = None  # for APPROVED_REVISION: which document the entry is about
    raw_text: str | None = None
    provenance: Provenance


class FindingType(str, Enum):
    DIMENSION_CONFLICT = "dimension_conflict"
    UNRESOLVED_REFERENCE = "unresolved_reference"
    REVISION_INCONSISTENCY = "revision_inconsistency"
    REVISION_UNVERIFIABLE = "revision_unverifiable"  # no register evidence; never guess by date
    UNRESOLVED_MATCH = "unresolved_match"  # component ID could not be matched; no comparison made
    UNIT_AMBIGUITY = "unit_ambiguity"
    UNREADABLE_CALLOUT = "unreadable_callout"  # DIQA blur / low OCR confidence; refused to guess
    LOW_FIDELITY_SCAN = "low_fidelity_scan"  # scan quality inadequate for caliper analysis
    IBC_EGRESS_VIOLATION = "ibc_egress_violation"  # PermitShield code non-compliance
    BOQ_SCOPE_GAP = "boq_scope_gap"  # Pre-bid takeoff vs BOQ financial gap
    UNCLOUDED_REVISION_CHANGE = "unclouded_revision_change"  # Ghost unclouded addendum modification
    # Phase 3 — extended comparison rules
    MATERIAL_CONFLICT = "material_conflict"       # material grade differs across documents
    QUANTITY_DISCREPANCY = "quantity_discrepancy" # component count in drawing vs BOQ
    SPECIFICATION_GAP = "specification_gap"       # required spec clause missing from drawing
    COMPLETENESS_MISSING = "completeness_missing" # required document type absent from set


class Finding(BaseModel):
    finding_id: str
    type: FindingType
    project_id: str
    subject: str  # stable key: "B12:depth", "B12", or a doc_id
    message: str
    evidence: list[Fact]
    low_confidence: bool = False
    # The system never approves or certifies anything; every finding is for a human.
    status: Literal["needs_human_review"] = "needs_human_review"
    # Review workflow fields (populated by core/review.py enrichment, not by rules)
    review_state: str = "needs_human_review"
    reviewed_by: str | None = None
    reviewed_at: float | None = None
    resolution_note: str = ""


# ---- synthetic benchmark contracts ---------------------------------------------------------


class BeamSpec(BaseModel):
    beam_id: str  # canonical, e.g. "B01"
    width_mm: int
    depth_mm: int


class ProjectSpec(BaseModel):
    """Source of truth for one synthetic template. Not a real structural design."""

    project_id: str
    template_id: str
    family: str  # layout family; one family is held out entirely as the OOD test
    revision: str
    beams: list[BeamSpec]


LabelClass = Literal["beam_id", "dimension", "revision", "unit_note", "table", "linework"]


class LabelBox(BaseModel):
    """Ground-truth box written by the renderer. Coordinates are PDF points, origin top-left."""

    doc_id: str
    page: int = 1
    cls: LabelClass
    text: str = ""
    bbox: BBox
    prop: Prop | None = None  # revision labels only: DOC_REVISION or APPROVED_REVISION
    component_id: str | None = None  # raw ID text as drawn (beam_id and dimension labels)
    subject_doc_id: str | None = None  # APPROVED_REVISION only
    values: dict[str, float] = Field(default_factory=dict)  # {"width": 230, "depth": 450}
    unit: str | None = None  # unit as established by the document (header / title block)


class DocContent(BaseModel):
    """What one document shows. Variants mutate these; the renderer draws them."""

    doc_id: str
    doc_type: DocType
    revision: str
    unit: str = "mm"
    id_style: Literal["plain", "dash", "space", "lower"] = "plain"
    beams: dict[str, tuple[float, float]] = Field(default_factory=dict)  # id -> (width, depth)
    approved: dict[str, str] = Field(default_factory=dict)  # register only: doc_id -> revision


class ExpectedFinding(BaseModel):
    type: FindingType
    subject: str


class Variant(BaseModel):
    template_id: str
    kind: str
    contents: dict[str, DocContent]
    expected: list[ExpectedFinding]
