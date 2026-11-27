"""Deterministic mismatch rules. They consume Facts only, so OCR/restoration methods are swappable.

RuleConfig(normalize_ids=False, convert_units=False) is the exact-match baseline (Config A);
the defaults are the full entity-matching behaviour (Config F).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass

from .entities import normalize_beam_id
from .schemas import DocType, Fact, Finding, FindingType, Prop
from .units import UnitError, to_mm

_DIMS = (Prop.WIDTH, Prop.DEPTH)
_COMPONENT_PROPS = (Prop.WIDTH, Prop.DEPTH, Prop.PRESENCE)


@dataclass(frozen=True)
class RuleConfig:
    normalize_ids: bool = True
    convert_units: bool = True
    tol_mm: float = 0.5
    low_confidence: float = 0.6  # OCR confidence below this marks a finding low_confidence
    # Phase 3 rule gates — set False to disable individual rule families
    check_completeness: bool = True   # flag missing required document types
    check_materials: bool = True      # flag material grade conflicts
    check_quantities: bool = True     # flag drawing count vs BOQ discrepancies
    required_doc_types: tuple = ()    # e.g. (DocType.DRAWING, DocType.SCHEDULE)


def _key(f: Fact, cfg: RuleConfig) -> str | None:
    if f.component_id is None:
        return None
    return normalize_beam_id(f.component_id) if cfg.normalize_ids else f.component_id.strip()


def _make(ftype: FindingType, subject: str, message: str, evidence: list[Fact],
          cfg: RuleConfig) -> Finding:
    project = evidence[0].project_id
    fid = hashlib.sha1(f"{ftype.value}|{project}|{subject}".encode()).hexdigest()[:12]
    low = any(
        e.provenance.ocr_confidence is not None and e.provenance.ocr_confidence < cfg.low_confidence
        for e in evidence
    )
    return Finding(finding_id=fid, type=ftype, project_id=project, subject=subject,
                   message=message, evidence=evidence, low_confidence=low)


def _unresolved_matches(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    out: dict[str, Finding] = {}
    for f in facts:
        if f.prop in _COMPONENT_PROPS and f.component_id is not None and _key(f, cfg) is None:
            subj = f"{f.component_id.strip()}@{f.provenance.doc_id}"
            out.setdefault(subj, _make(
                FindingType.UNRESOLVED_MATCH, subj,
                f"Component ID '{f.component_id}' in {f.provenance.doc_id} could not be matched; "
                "no values were compared for it.", [f], cfg))
    return list(out.values())


def _dimension_conflicts(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    groups: dict[tuple[str, str, Prop], list[Fact]] = defaultdict(list)
    for f in facts:
        k = _key(f, cfg)
        if f.prop in _DIMS and k is not None and isinstance(f.value, (int, float)) \
                and not isinstance(f.value, bool):
            groups[(f.project_id, k, f.prop)].append(f)
    out: list[Finding] = []
    for (_, comp, prop), items in groups.items():
        if len(items) < 2:
            continue
        subject = f"{comp}:{prop.value}"
        if cfg.convert_units:
            try:
                mm = [to_mm(float(i.value), i.unit) for i in items]  # type: ignore[arg-type]
            except UnitError:
                out.append(_make(
                    FindingType.UNIT_AMBIGUITY, subject,
                    f"{comp} {prop.value}: a unit is missing or unknown, so values were not "
                    "compared.", items, cfg))
                continue
            if max(mm) - min(mm) > cfg.tol_mm:
                shown = ", ".join(f"{i.value:g} {i.unit} ({i.provenance.doc_id})" for i in items)
                out.append(_make(FindingType.DIMENSION_CONFLICT, subject,
                                 f"{comp} {prop.value} differs across documents: {shown}.",
                                 items, cfg))
        else:  # exact baseline: raw value and unit must match as written
            if len({(i.value, i.unit) for i in items}) > 1:
                shown = ", ".join(f"{i.value:g} {i.unit} ({i.provenance.doc_id})" for i in items)
                out.append(_make(FindingType.DIMENSION_CONFLICT, subject,
                                 f"{comp} {prop.value} differs as written: {shown}.", items, cfg))
    return out


def _unresolved_references(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    by_project: dict[str, list[Fact]] = defaultdict(list)
    for f in facts:
        by_project[f.project_id].append(f)
    out: list[Finding] = []
    for project, items in by_project.items():
        present: dict[DocType, set[str]] = {DocType.DRAWING: set(), DocType.SCHEDULE: set()}
        seen_in: dict[str, list[Fact]] = defaultdict(list)
        for f in items:
            k = _key(f, cfg)
            if f.prop in _COMPONENT_PROPS and k is not None \
                    and f.provenance.doc_type in present:
                present[f.provenance.doc_type].add(k)
                if f.prop == Prop.PRESENCE:
                    seen_in[k].append(f)
        doc_types = {t for t, s in present.items() if s}
        if len(doc_types) < 2:
            continue  # nothing to cross-reference against
        for comp in sorted(set().union(*present.values())):
            missing = [t.value for t in doc_types if comp not in present[t]]
            if missing:
                ev = seen_in.get(comp) or [
                    f for f in items if _key(f, cfg) == comp][:1]
                out.append(_make(
                    FindingType.UNRESOLVED_REFERENCE, comp,
                    f"{comp} appears in the document set but not in the uploaded "
                    f"{' / '.join(sorted(missing))}.", ev, cfg))
    return out


def _norm_rev(v: object) -> str:
    return str(v).strip().upper()


def _revisions(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    by_project: dict[str, list[Fact]] = defaultdict(list)
    for f in facts:
        by_project[f.project_id].append(f)
    out: list[Finding] = []
    for project, items in by_project.items():
        doc_revs = [f for f in items if f.prop == Prop.DOC_REVISION
                    and f.provenance.doc_type != DocType.REVISION_REGISTER]
        approved = {f.subject_doc_id: f for f in items if f.prop == Prop.APPROVED_REVISION}
        if not doc_revs:
            continue
        if not approved:
            if len({_norm_rev(f.value) for f in doc_revs}) > 1:
                out.append(_make(
                    FindingType.REVISION_UNVERIFIABLE, "register",
                    "Documents state different revisions but no revision register was supplied. "
                    "Date or order is not used to pick a winner.", doc_revs, cfg))
            continue
        for f in doc_revs:
            entry = approved.get(f.provenance.doc_id)
            doc = f.provenance.doc_id
            if entry is None:
                out.append(_make(FindingType.REVISION_UNVERIFIABLE, doc,
                                 f"{doc} states revision {f.value} but the register has no entry "
                                 "for it.", [f], cfg))
            elif _norm_rev(f.value) != _norm_rev(entry.value):
                out.append(_make(FindingType.REVISION_INCONSISTENCY, doc,
                                 f"{doc} states revision {f.value}; the register lists "
                                 f"{entry.value}.", [f, entry], cfg))
    return out


def detect_mismatches(facts: list[Fact], cfg: RuleConfig | None = None) -> list[Finding]:
    cfg = cfg or RuleConfig()
    found = (_unresolved_matches(facts, cfg) + _dimension_conflicts(facts, cfg)
             + _unresolved_references(facts, cfg) + _revisions(facts, cfg)
             + _completeness_checks(facts, cfg) + _material_conflicts(facts, cfg))
    unique = {f.finding_id: f for f in found}
    return sorted(unique.values(), key=lambda f: (f.type.value, f.subject))


# ---------------------------------------------------------------------------
# Phase 3 — Extended comparison rules
# ---------------------------------------------------------------------------

def _completeness_checks(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    """Flag when required document types are missing from the uploaded set.

    By default, we require at least one DRAWING and one SCHEDULE.
    Missing REVISION_REGISTER triggers REVISION_UNVERIFIABLE (already in _revisions),
    so we don't double-count it here.
    """
    if not cfg.check_completeness:
        return []

    from .schemas import FindingType
    present_types: set[DocType] = {f.provenance.doc_type for f in facts}
    out: list[Finding] = []

    required = set(cfg.required_doc_types) if cfg.required_doc_types else {
        DocType.DRAWING, DocType.SCHEDULE
    }
    missing = required - present_types
    if not missing:
        return []

    project = facts[0].project_id if facts else "UNKNOWN"
    for dt in sorted(missing, key=lambda x: x.value):
        subject = f"missing:{dt.value}"
        fid = hashlib.sha1(f"{FindingType.COMPLETENESS_MISSING.value}|{project}|{subject}".encode()).hexdigest()[:12]
        out.append(Finding(
            finding_id=fid,
            type=FindingType.COMPLETENESS_MISSING,
            project_id=project,
            subject=subject,
            message=(
                f"No {dt.value} document was found in the uploaded set. "
                "Cross-document comparisons involving this document type cannot be completed. "
                "Upload the missing document to enable full consistency checking."
            ),
            evidence=[],  # structural absence — no evidence fact
            low_confidence=False,
        ))
    return out


def _material_conflicts(facts: list[Fact], cfg: RuleConfig) -> list[Finding]:
    """Flag when the same component has different material grades stated across documents.

    Material facts use prop=MATERIAL (a new Prop value) or are detected as text facts
    containing grade strings (e.g. "C30", "C35", "Grade 300", "S275", "S355").

    For now, this rule operates on existing facts with raw_text containing a material
    keyword, so it works with the current extractor without requiring schema changes.
    """
    if not cfg.check_materials:
        return []

    from .schemas import FindingType
    import re
    _GRADE_RX = re.compile(
        r"\b(C\d{2,3}|M\d{2,3}|Grade\s*\d{2,4}|S\d{3}|A\d{3}|f[ck]\s*=\s*\d+|HSS|RHS)\b",
        re.IGNORECASE
    )

    # Group facts that mention a material grade by (project, component_id)
    grade_by_component: dict[tuple, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for f in facts:
        if f.raw_text is None:
            continue
        k = _key(f, cfg)
        if k is None:
            continue
        grades = _GRADE_RX.findall(f.raw_text)
        for g in grades:
            grade_by_component[(f.project_id, k)][g.upper()].append(f.provenance.doc_id)

    out: list[Finding] = []
    for (project, comp), grade_docs in grade_by_component.items():
        if len(grade_docs) < 2:
            continue
        # Multiple different grades for same component
        grades_seen = list(grade_docs.keys())
        if len(grades_seen) == 1:
            continue
        subject = f"{comp}:material"
        fid = hashlib.sha1(f"{FindingType.MATERIAL_CONFLICT.value}|{project}|{subject}".encode()).hexdigest()[:12]
        shown = ", ".join(f"{g} ({', '.join(sorted(set(docs)))})"
                          for g, docs in sorted(grade_docs.items()))
        # Collect relevant facts for evidence
        ev_facts = [f for f in facts
                    if _key(f, cfg) == comp and f.raw_text and
                    _GRADE_RX.search(f.raw_text)][:4]
        if not ev_facts:
            continue
        out.append(_make(
            FindingType.MATERIAL_CONFLICT,
            subject,
            f"{comp}: different material grades found across documents: {shown}. "
            "Verify which grade is the governing specification.",
            ev_facts, cfg
        ))
    return out
