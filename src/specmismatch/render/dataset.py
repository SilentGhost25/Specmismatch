"""Build and validate the synthetic benchmark on disk.

Layout:  <root>/pdf/<template>/<kind>/<doc>.pdf   <root>/labels/<template>__<kind>.json
         <root>/manifest.csv   (sample_id, template_id, project_id, family, kind, split, n_beams)
"""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from ..core.metrics import score_findings
from ..core.rules import detect_mismatches
from ..core.schemas import DocType, ExpectedFinding, LabelBox
from ..core.splits import assert_no_leakage, assign_splits
from ..synthetic import KINDS, generate_project, make_variant
from .labels import facts_from_labels
from .pdf import render_document
from .validate import validate_pdf_labels


class DocLabels(BaseModel):
    doc_type: DocType
    revision: str
    unit: str
    labels: list[LabelBox]


class SampleRecord(BaseModel):
    sample_id: str
    template_id: str
    project_id: str
    family: str
    kind: str
    split: str
    expected: list[ExpectedFinding]
    documents: dict[str, DocLabels]


def generate_dataset(root: Path | str, n_templates: int = 150, seed: int = 0,
                     kinds: tuple[str, ...] = tuple(KINDS), holdout_family: str = "ledger",
                     progress: Callable[[int, int], None] | None = None,
                     template_offset: int = 0) -> Path:
    root = Path(root)
    specs = [generate_project(template_offset + i, seed) for i in range(n_templates)]
    splits = assign_splits({s.template_id: s.family for s in specs}, holdout_family=holdout_family,
                           seed=seed)
    (root / "labels").mkdir(parents=True, exist_ok=True)
    rows = []
    for n, spec in enumerate(specs, 1):
        for kind in kinds:
            variant = make_variant(spec, kind, seed)
            docs = {}
            for content in variant.contents.values():
                pdf = root / "pdf" / spec.template_id / kind / content.doc_id
                labels = render_document(content, spec, pdf)
                docs[content.doc_id] = DocLabels(doc_type=content.doc_type, revision=content.revision,
                                                 unit=content.unit, labels=labels)
            sid = f"{spec.template_id}__{kind}"
            rec = SampleRecord(sample_id=sid, template_id=spec.template_id, project_id=spec.project_id,
                               family=spec.family, kind=kind, split=splits[spec.template_id],
                               expected=variant.expected, documents=docs)
            (root / "labels" / f"{sid}.json").write_text(rec.model_dump_json(exclude_none=True))
            rows.append({"sample_id": sid, "template_id": spec.template_id,
                         "project_id": spec.project_id, "family": spec.family, "kind": kind,
                         "split": rec.split, "n_beams": len(spec.beams)})
        if progress:
            progress(n, len(specs))
    with open(root / "manifest.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return root


def load_manifest(root: Path | str) -> list[dict]:
    with open(Path(root) / "manifest.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def load_sample(root: Path | str, sample_id: str) -> SampleRecord:
    return SampleRecord.model_validate_json((Path(root) / "labels" / f"{sample_id}.json").read_text())


def pdf_path(root: Path | str, rec: SampleRecord, doc_id: str) -> Path:
    return Path(root) / "pdf" / rec.template_id / rec.kind / doc_id


def _check_sample(args: tuple[str, str]) -> list[str]:
    root, sid = args
    rec = load_sample(root, sid)
    errs: list[str] = []
    facts = []
    for doc_id, d in rec.documents.items():
        p = pdf_path(root, rec, doc_id)
        if not p.exists():
            errs.append(f"{sid}: missing {p}")
            continue
        errs += [f"{sid}: {e}" for e in validate_pdf_labels(p, d.labels)]
        facts += facts_from_labels(rec.project_id, d.doc_type, d.labels)
    sc = score_findings(detect_mismatches(facts), rec.expected)
    if sc["fp"] or sc["fn"]:
        errs.append(f"{sid}: rules on label facts disagree with expected findings: {sc}")
    return errs


def validate_dataset(root: Path | str, workers: int = 1) -> list[str]:
    """Return a list of problems (empty = dataset is consistent)."""
    import multiprocessing
    import sys
    try:
        multiprocessing.set_executable(sys.executable)
    except Exception:
        pass
    manifest = load_manifest(root)
    assert_no_leakage((r["sample_id"], r["template_id"], r["split"]) for r in manifest)
    jobs = [(str(root), r["sample_id"]) for r in manifest]
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            results = list(ex.map(_check_sample, jobs, chunksize=8))
    else:
        results = [_check_sample(j) for j in jobs]
    return [e for r in results for e in r]
