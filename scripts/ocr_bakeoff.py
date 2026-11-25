"""OCR bake-off on OUR crops: engines x preprocessing x resolution x degradation.

  python scripts/ocr_bakeoff.py --data data/synthetic --out reports/ocr_bakeoff.csv

Crops come from held-out (test + OOD) templates, clean variant. Truth is the rendered label text.
"""

from __future__ import annotations

import argparse
import csv
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from specmismatch.core.metrics import cer
from specmismatch.ocr import RapidEngine, TesseractEngine
from specmismatch.parse import WHITELIST, parse_unit
from specmismatch.render.dataset import load_manifest, load_sample, pdf_path
from specmismatch.render.degrade import degrade, transform_bbox
from specmismatch.render.raster import crop, rasterize

QUOTA = {"dimension": 60, "beam_id": 60, "revision": 40, "unit_note": 40}
CONDITIONS = [(150, None, 0), (200, None, 0), (300, None, 0), (200, "blur", 3),
              (200, "gaussian_noise", 3), (200, "low_contrast", 3), (200, "uneven_brightness", 3),
              (200, "jpeg", 3), (200, "skew", 3)]


def make_engines():
    eng = [TesseractEngine(7, "none", True), TesseractEngine(7, "none", False),
           TesseractEngine(7, "upscale2", True), TesseractEngine(7, "upscale2_otsu", True)]
    try:
        eng.append(RapidEngine())
    except Exception as exc:  # noqa: BLE001
        print("RapidOCR unavailable:", exc)
    return eng


def pick_templates(root: Path, per_family: int = 2) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for r in load_manifest(root):
        if r["kind"] == "clean" and r["split"] in ("test", "ood") and seen.get(r["family"], 0) < per_family:
            seen[r["family"]] = seen.get(r["family"], 0) + 1
            out.append(r["template_id"])
    return out


def sample_crops(root: Path, templates: list[str], seed: int) -> list[tuple[str, str, int]]:
    pool: dict[str, list] = {c: [] for c in QUOTA}
    for t in templates:
        rec = load_sample(root, f"{t}__clean")
        for doc_id, d in rec.documents.items():
            for i, lab in enumerate(d.labels):
                if lab.cls in QUOTA and (lab.cls != "revision" or lab.prop is not None):
                    pool[lab.cls].append((rec.sample_id, doc_id, i))
    rng = random.Random(seed)
    return [x for c, q in QUOTA.items() for x in rng.sample(pool[c], min(q, len(pool[c])))]


def run_condition(args):
    root, crops, (dpi, kind, sev) = args
    engines = make_engines()
    pages: dict = {}
    rows = []
    for sid, doc_id, i in crops:
        rec = load_sample(root, sid)
        lab = rec.documents[doc_id].labels[i]
        key = (sid, doc_id)
        if key not in pages:
            img = rasterize(pdf_path(root, rec, doc_id), dpi)
            pages[key] = degrade(img, kind, sev, 0) if kind else (img, None)
        img, m = pages[key]
        bbox = transform_bbox(lab.bbox, m, dpi) if kind == "skew" else lab.bbox
        patch = crop(img, bbox, dpi, pad=max(3, round(6 * dpi / 200)))
        truth = "".join(lab.text.split())
        for e in engines:
            t0 = time.perf_counter()
            res = e.read(patch, WHITELIST.get(lab.cls))
            ms = (time.perf_counter() - t0) * 1000
            pred = "".join(res.text.split())
            ok = parse_unit(res.text) == lab.unit if lab.cls == "unit_note" else pred == truth
            rows.append({"dpi": dpi, "degradation": f"{kind}{sev}" if kind else "clean",
                         "engine": e.name, "cls": lab.cls, "exact": int(ok),
                         "cer": round(cer(truth, pred), 4), "ms": round(ms, 1)})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--out", default="reports/ocr_bakeoff.csv")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    root = Path(a.data)
    crops = sample_crops(root, pick_templates(root), a.seed)
    print(f"{len(crops)} crops, {len(CONDITIONS)} conditions", flush=True)
    jobs = [(str(root), crops, c) for c in CONDITIONS]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = [r for part in ex.map(run_condition, jobs) for r in part]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", a.out, len(rows), "rows", flush=True)


if __name__ == "__main__":
    main()
