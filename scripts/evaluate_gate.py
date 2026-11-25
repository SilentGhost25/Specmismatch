"""THE GATE: end-to-end Config A (exact rules) vs Config F (matched rules) on REAL OCR facts.

  python scripts/evaluate_gate.py --data data/synthetic --engine rapid --templates-per-split 6

Region boxes still come from the renderer (CNN detection replaces them later), so this measures
OCR + parsing + rules, not detection. Held-out templates only (test + OOD splits).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from specmismatch.core.metrics import bootstrap_ci, prf
from specmismatch.core.rules import RuleConfig, detect_mismatches
from specmismatch.core.schemas import FindingType
from specmismatch.extract import facts_from_reads, read_regions
from specmismatch.ocr import RapidEngine, TesseractEngine
from specmismatch.render.dataset import load_manifest, load_sample, pdf_path
from specmismatch.render.degrade import degrade, transform_bbox
from specmismatch.render.raster import rasterize

CONFIGS = {"A_exact": RuleConfig(normalize_ids=False, convert_units=False), "F_matched": RuleConfig()}
MISMATCH_TYPES = {FindingType.DIMENSION_CONFLICT, FindingType.UNRESOLVED_REFERENCE,
                  FindingType.REVISION_INCONSISTENCY}
CONDITIONS = {"clean": None, "blur3": ("blur", 3), "noise3": ("gaussian_noise", 3),
              "lowcontrast3": ("low_contrast", 3), "jpeg3": ("jpeg", 3), "skew3": ("skew", 3)}


def make_engine(name: str):
    return RapidEngine() if name == "rapid" else TesseractEngine(7, "none", True)


def pick(root: Path, per_split: int) -> list[tuple[str, str]]:
    seen: dict[str, set] = defaultdict(set)
    for r in load_manifest(root):
        if r["split"] in ("test", "ood") and len(seen[r["split"]]) < per_split:
            seen[r["split"]].add(r["template_id"])
    return [(t, s) for s, ts in seen.items() for t in sorted(ts)]


def run_condition(args):
    root, engine_name, cond_name, templates, dpi = args
    root, engine = Path(root), make_engine(engine_name)
    deg = CONDITIONS[cond_name]
    cache: dict = {}
    sample_rows, read_rows = [], []
    for template, split in templates:
        for r in (r for r in load_manifest(root) if r["template_id"] == template):
            rec = load_sample(root, r["sample_id"])
            facts = []
            for doc_id, d in rec.documents.items():
                p = pdf_path(root, rec, doc_id)
                key = hashlib.sha1(p.read_bytes()).hexdigest()
                if key not in cache:
                    img = rasterize(p, dpi)
                    boxes = None
                    if deg:
                        img, m = degrade(img, deg[0], deg[1], 0)
                        if deg[0] == "skew":
                            boxes = {i: transform_bbox(l.bbox, m, dpi) for i, l in enumerate(d.labels)}
                    cache[key] = read_regions(img, d.labels, engine, dpi, boxes)
                    for rd in cache[key]:
                        truth = "".join(rd.label.text.split())
                        read_rows.append({"condition": cond_name, "cls": rd.label.cls,
                                          "exact": int("".join(rd.result.text.split()) == truth)})
                facts += facts_from_reads(rec.project_id, d.doc_type, cache[key], engine.name)
            for cfg_name, cfg in CONFIGS.items():
                found = detect_mismatches(facts, cfg)
                pred = {(f.type.value, f.subject) for f in found}
                exp = {(e.type.value, e.subject) for e in rec.expected}
                pred_mm = {(f.type.value, f.subject) for f in found if f.type in MISMATCH_TYPES}
                sample_rows.append({
                    "condition": cond_name, "config": cfg_name, "split": split, "template": template,
                    "kind": rec.kind, "tp": len(pred & exp), "fp": len(pred - exp), "fn": len(exp - pred),
                    "mm_tp": len(pred_mm & exp), "mm_fp": len(pred_mm - exp), "mm_fn": len(exp - pred_mm),
                    "flags": len(pred) - len(pred_mm), "alarm_on_no_mismatch": int(not exp and bool(pred_mm))})
    return sample_rows, read_rows


def summarize(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["condition"], r["config"], r["split"])].append(r)
    out = []
    for (cond, cfg, split), rs in sorted(groups.items()):
        s = {k: sum(r[k] for r in rs) for k in ("tp", "fp", "fn", "mm_tp", "mm_fp", "mm_fn", "flags")}
        per_t = defaultdict(lambda: [0, 0, 0])
        for r in rs:
            t = per_t[r["template"]]
            t[0] += r["mm_tp"]; t[1] += r["mm_fp"]; t[2] += r["mm_fn"]  # noqa: E702
        f1s = [prf(*v)["f1"] for v in per_t.values()]
        mean, lo, hi = bootstrap_ci(f1s)
        clean_docs = [r for r in rs if r["kind"] in ("clean", "unit_variation")]
        m = prf(s["mm_tp"], s["mm_fp"], s["mm_fn"])
        out.append({"condition": cond, "config": cfg, "split": split, "templates": len(per_t),
                    "mismatch_precision": round(m["precision"], 3), "mismatch_recall": round(m["recall"], 3),
                    "mismatch_f1": round(m["f1"], 3), "f1_ci_lo": round(lo, 3), "f1_ci_hi": round(hi, 3),
                    "false_alarm_rate": round(sum(r["alarm_on_no_mismatch"] for r in clean_docs) / max(len(clean_docs), 1), 3),
                    "review_flags_per_set": round(s["flags"] / len(rs), 2)})
    return out


def main() -> None:
    import multiprocessing
    import sys
    try:
        multiprocessing.set_executable(sys.executable)
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--engine", choices=["rapid", "tesseract"], default="rapid")
    ap.add_argument("--templates-per-split", type=int, default=6)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", default="reports/gate")
    a = ap.parse_args()
    root = Path(a.data)
    templates = pick(root, a.templates_per_split)
    jobs = [(str(root), a.engine, c, templates, a.dpi) for c in a.conditions.split(",")]
    with ProcessPoolExecutor(a.workers) as ex:
        results = list(ex.map(run_condition, jobs))
    samples = [r for s, _ in results for r in s]
    reads = [r for _, rd in results for r in rd]
    summary = summarize(samples)
    acc = defaultdict(lambda: [0, 0])
    for r in reads:
        acc[(r["condition"], r["cls"])][0] += r["exact"]
        acc[(r["condition"], r["cls"])][1] += 1
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for name, rows in (("summary", summary), ("samples", samples),
                       ("read_accuracy", [{"condition": c, "cls": k, "exact_rate": round(v[0] / v[1], 3), "n": v[1]}
                                          for (c, k), v in sorted(acc.items())])):
        with open(Path(a.out) / f"{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    for r in summary:
        print(r)


if __name__ == "__main__":
    main()
