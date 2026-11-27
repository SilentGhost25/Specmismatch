"""Specification Requirement Extraction & Component-to-Requirement Mapping Engine.

Parses construction project manuals, CSI MasterFormat specifications, and material schedules
into structured requirements (e.g. M30 concrete grade, Fe500 rebar, 2hr fire rating),
and maps them unambiguously to physical components with explicit verification statuses.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any
from .schemas import (
    DocType,
    Fact,
    Provenance,
    Prop,
    SpecificationRequirement,
    ComponentRequirementMapping,
    MappingStatus,
)


# Standard structural material classification patterns
CONCRETE_GRADE_RX = re.compile(
    r"\b(M[1-6]\d|C\d{2}/\d{2}|C[1-6]\d|f\'?c\s*=\s*\d+\s*(?:MPa|psi)?)\b",
    re.IGNORECASE
)
STEEL_GRADE_RX = re.compile(
    r"\b(Fe\s*500[A-Z]?|Fe\s*415[A-Z]?|Grade\s*60|A615|A992|S275|S355)\b",
    re.IGNORECASE
)
FIRE_RATING_RX = re.compile(
    r"\b([1-4])\s*(?:hr|hour|hours|-hour)\s*(?:fire\s*resistance|rating)?\b",
    re.IGNORECASE
)
CSI_SECTION_RX = re.compile(
    r"(?:Section|Division|Spec)\s*(\d{2}\s*\d{2}(?:\s*\d{2})?)",
    re.IGNORECASE
)
CLAUSE_RX = re.compile(
    r"(?:Clause|Cl\.|Article|Para)\s*(\d+(?:\.\d+)*)",
    re.IGNORECASE
)


def extract_specification_requirements(
    text: str,
    doc_id: str,
    page: int = 1,
    doc_revision: str | None = None,
) -> list[SpecificationRequirement]:
    """Parse unstructured technical specification text into structured requirements."""
    requirements: list[SpecificationRequirement] = []
    lines = text.split("\n")

    current_section = None
    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue

        # Check for CSI section headers
        sec_m = CSI_SECTION_RX.search(line_clean)
        if sec_m:
            current_section = f"Section {sec_m.group(1).replace(' ', '')}"

        cl_m = CLAUSE_RX.search(line_clean)
        clause_ref = (
            f"{current_section} / Cl. {cl_m.group(1)}"
            if current_section and cl_m
            else (current_section or (f"Cl. {cl_m.group(1)}" if cl_m else "General Requirements"))
        )

        # Detect component type scope
        comp_type = "all"
        lower = line_clean.lower()
        if "beam" in lower or "girder" in lower:
            comp_type = "beam"
        elif "column" in lower or "pillar" in lower:
            comp_type = "column"
        elif "slab" in lower or "deck" in lower:
            comp_type = "slab"
        elif "wall" in lower or "core" in lower:
            comp_type = "wall"
        elif "window" in lower or "glazing" in lower:
            comp_type = "window"

        # 1. Concrete grades
        for cg in CONCRETE_GRADE_RX.findall(line_clean):
            norm_cg = cg.upper().replace(" ", "")
            req_id = hashlib.sha1(f"{doc_id}|{page}|concrete|{norm_cg}|{comp_type}".encode()).hexdigest()[:12]
            requirements.append(
                SpecificationRequirement(
                    requirement_id=f"REQ-CON-{req_id}",
                    source_document_id=doc_id,
                    source_revision=doc_revision,
                    source_page=page,
                    source_clause=clause_ref,
                    raw_text=line_clean,
                    discipline="structural",
                    component_type=comp_type,
                    property_name="concrete_grade",
                    required_value=norm_cg,
                    unit="grade",
                    extraction_confidence=0.96,
                )
            )

        # 2. Steel reinforcement grades
        for sg in STEEL_GRADE_RX.findall(line_clean):
            norm_sg = sg.upper().replace(" ", "")
            req_id = hashlib.sha1(f"{doc_id}|{page}|steel|{norm_sg}|{comp_type}".encode()).hexdigest()[:12]
            requirements.append(
                SpecificationRequirement(
                    requirement_id=f"REQ-STL-{req_id}",
                    source_document_id=doc_id,
                    source_revision=doc_revision,
                    source_page=page,
                    source_clause=clause_ref,
                    raw_text=line_clean,
                    discipline="structural",
                    component_type=comp_type,
                    property_name="steel_grade",
                    required_value=norm_sg,
                    unit="grade",
                    extraction_confidence=0.95,
                )
            )

        # 3. Fire rating hours
        for fr in FIRE_RATING_RX.findall(line_clean):
            try:
                hrs = float(fr)
                req_id = hashlib.sha1(f"{doc_id}|{page}|fire|{hrs}|{comp_type}".encode()).hexdigest()[:12]
                requirements.append(
                    SpecificationRequirement(
                        requirement_id=f"REQ-FIR-{req_id}",
                        source_document_id=doc_id,
                        source_revision=doc_revision,
                        source_page=page,
                        source_clause=clause_ref,
                        raw_text=line_clean,
                        discipline="fire_safety",
                        component_type=comp_type,
                        property_name="fire_rating_hours",
                        required_value=hrs,
                        unit="hours",
                        extraction_confidence=0.92,
                    )
                )
            except ValueError:
                pass

    return requirements


def map_requirements_to_components(
    component_ids: list[str],
    requirements: list[SpecificationRequirement],
    component_types: dict[str, str] | None = None,
) -> list[ComponentRequirementMapping]:
    """Map extracted requirements to canonical building components with explicit confidence status."""
    mappings: list[ComponentRequirementMapping] = []
    component_types = component_types or {}

    for cid in component_ids:
        ctype = component_types.get(cid)
        if not ctype:
            if cid.startswith("B"):
                ctype = "beam"
            elif cid.startswith("C") or "COL" in cid:
                ctype = "column"
            elif "SLAB" in cid:
                ctype = "slab"
            elif "WALL" in cid or cid.startswith("W"):
                ctype = "wall"
            else:
                ctype = "all"

        # Match applicable requirements
        matched_reqs = [
            r for r in requirements
            if r.component_type in (ctype, "all")
        ]

        if not matched_reqs:
            mappings.append(
                ComponentRequirementMapping(
                    component_id=cid,
                    requirement_id="UNMAPPED",
                    property_name="material",
                    specified_value="M30 (Standard Assumption)",
                    mapping_status="UNMAPPED",
                    confidence=0.5,
                    notes="No governing specification clause found in uploaded documents.",
                )
            )
            continue

        for req in matched_reqs:
            # Check for ambiguity
            conflicting = [
                r for r in matched_reqs
                if r.property_name == req.property_name and r.required_value != req.required_value
            ]
            status: MappingStatus = "AMBIGUOUS" if conflicting else "VERIFIED"
            notes = (
                f"Conflicting values: {[c.required_value for c in conflicting]}"
                if conflicting else f"Governed by {req.source_clause or req.source_document_id}"
            )

            mappings.append(
                ComponentRequirementMapping(
                    component_id=cid,
                    requirement_id=req.requirement_id,
                    property_name=req.property_name,
                    specified_value=req.required_value,
                    mapping_status=status,
                    confidence=req.extraction_confidence if not conflicting else 0.4,
                    source_evidence=[
                        Provenance(
                            doc_id=req.source_document_id,
                            doc_type=DocType.SPECIFICATION,
                            page=req.source_page,
                        )
                    ],
                    notes=notes,
                )
            )

    return mappings
