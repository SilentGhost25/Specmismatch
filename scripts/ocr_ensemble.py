"""Two-engine check on DIMENSION crops: does disagreement flag the errors?

For each degraded condition: Tesseract(upscale2+otsu, digit whitelist) vs RapidOCR(rec-only).
Reports agree&correct, agree&WRONG (silent errors), disagree (flagged), and which engine was right
when they disagree.   python scripts/ocr_ensemble.py --data data/synthetic --out reports/ocr_ensemble.csv
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

from specmismatch.ocr import RapidEngine, TesseractEngine
from specmismatch.parse import WHITELIST, parse_dimension_pair, parse_number
from specmismatch.render.dataset import load_sample, pdf_path
from specmismatch.render.degrade import degrade, transform_bbox
from specmismatch.render.raster import crop, rasterize
from ocr_bakeoff import CONDITIONS, pick_templates  # same folder


def value(text: str, n_values: int):
    return parse_dimension_pair(text) if n_values == 2 else parse_number(text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--out", default="reports/ocr_ensemble.csv")
    ap.add_argument("--n", type=int, default=80)
    a = ap.parse_args()
    root = Path(a.data)
    pool = []
    for t in pick_templates(root):
        rec = load_sample(root, f"{t}__clean")
        for doc_id, d in rec.documents.items():
            pool += [(rec.sample_id, doc_id, i) for i, lab in enumerate(d.labels) if lab.cls == "dimension"]
    crops = random.Random(0).sample(pool, a.n)
    tess, rapid = TesseractEngine(7, "upscale2_otsu", True), RapidEngine()
    rows, errors = [], Counter()
    for dpi, kind, sev in CONDITIONS:
        cond = f"{kind}{sev}@{dpi}" if kind else f"clean@{dpi}"
        pages = {}
        tally = Counter()
        for sid, doc_id, i in crops:
            rec = load_sample(root, sid)
            lab = rec.documents[doc_id].labels[i]
            if (sid, doc_id) not in pages:
                img = rasterize(pdf_path(root, rec, doc_id), dpi)
                pages[(sid, doc_id)] = degrade(img, kind, sev, 0) if kind else (img, None)
            img, m = pages[(sid, doc_id)]
            box = transform_bbox(lab.bbox, m, dpi) if kind == "skew" else lab.bbox
            patch = crop(img, box, dpi, pad=max(3, round(6 * dpi / 200)))
            n = len(lab.values)
            truth = tuple(lab.values.values()) if n == 2 else next(iter(lab.values.values()))
            vt = value(tess.read(patch, WHITELIST["dimension"]).text, n)
            rt = rapid.read(patch)
            vr = value(rt.text, n)
            ok_t, ok_r = vt == truth, vr == truth
            if vt is not None and vt == vr:
                tally["agree_correct" if ok_t else "agree_WRONG_silent"] += 1
            else:
                tally["disagree_flagged"] += 1
                tally["flag_tess_right" if ok_t else "flag_rapid_right" if ok_r else "flag_both_wrong"] += 1
            if not ok_r:
                errors[(lab.text, rt.text)] += 1
        rows.append({"condition": cond, "n": len(crops), **tally})
        print(cond, dict(tally), flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    keys = ["condition", "n", "agree_correct", "agree_WRONG_silent", "disagree_flagged",
            "flag_tess_right", "flag_rapid_right", "flag_both_wrong"]
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows({k: r.get(k, 0) for k in keys} for r in rows)
    print("most common RapidOCR dimension errors (truth -> read):", errors.most_common(8))


if __name__ == "__main__":
    main()
