"""Does restoration help or HARM exact digit reading?  (diffusion vs OpenCV vs original)

  python tools/fetch_docdiff.py
  python scripts/docdiff_experiment.py --data data/synthetic --weights models/docdiff

Crops: digit-bearing regions (dimension, revision) from held-out templates. Stress conditions go
beyond the severity-3 degradations so there is something to repair. OCR = RapidOCR rec-only.
Key number: broken_rate = share of crops read correctly BEFORE restoration and wrongly AFTER.
"""

from __future__ import annotations

import argparse
import csv
import random
import time
from pathlib import Path

import cv2
import numpy as np

from specmismatch.core.metrics import cer, restoration_effect
from specmismatch.ocr import RapidEngine
from specmismatch.render.dataset import load_sample, pdf_path
from specmismatch.render.raster import crop, rasterize
from ocr_bakeoff import pick_templates  # same folder

STRESS = {
    "blur_s3": lambda im: cv2.GaussianBlur(im, (0, 0), 3.0),
    "blur_s4": lambda im: cv2.GaussianBlur(im, (0, 0), 4.0),
    "noise_sd50": lambda im: np.clip(im + np.random.default_rng(0).normal(0, 50, im.shape), 0, 255).astype(np.uint8),
    "blur2+noise25": lambda im: np.clip(cv2.GaussianBlur(im, (0, 0), 2.0) + np.random.default_rng(1).normal(0, 25, im.shape), 0, 255).astype(np.uint8),
}


def digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def opencv_restore(im: np.ndarray) -> np.ndarray:
    den = cv2.fastNlMeansDenoising(im, None, h=15, templateWindowSize=5, searchWindowSize=15)
    blur = cv2.GaussianBlur(den, (0, 0), 1.5)
    return cv2.addWeighted(den, 1.8, blur, -0.8, 0)  # denoise + unsharp mask


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--weights", default="models/docdiff")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--device", default=None, help="cpu or cuda")
    ap.add_argument("--out", default="reports/docdiff_experiment.csv")
    ap.add_argument("--skip-full", action="store_true", help="skip the slow 100-step diffusion mode")
    a = ap.parse_args()
    import torch
    device = a.device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Running DocDiff experiment on {device}", flush=True)
    from specmismatch.restore.docdiff import DocDiffRestorer

    root = Path(a.data)
    pool = []
    for t in pick_templates(root):
        rec = load_sample(root, f"{t}__clean")
        for doc_id, d in rec.documents.items():
            pool += [(rec.sample_id, doc_id, i) for i, lab in enumerate(d.labels)
                     if lab.cls == "dimension" or (lab.cls == "revision" and lab.prop is not None)]
    crops = random.Random(0).sample(pool, a.n)
    patches, truths, pages = [], [], {}
    for sid, doc_id, i in crops:
        rec = load_sample(root, sid)
        lab = rec.documents[doc_id].labels[i]
        if (sid, doc_id) not in pages:
            pages[(sid, doc_id)] = rasterize(pdf_path(root, rec, doc_id), a.dpi)
        patches.append(crop(pages[(sid, doc_id)], lab.bbox, a.dpi, pad=6))
        truths.append("".join(lab.text.split()))

    ocr = RapidEngine()
    methods = {"none": lambda im: im, "opencv_denoise_unsharp": opencv_restore,
               "docdiff_init": DocDiffRestorer(a.weights, device=device, mode="init").restore}
    if not a.skip_full:
        methods["docdiff_full"] = DocDiffRestorer(a.weights, device=device, mode="full").restore
    rows = []
    for cname, degrade in STRESS.items():
        deg = [degrade(p) for p in patches]
        before = [ocr.read(p).text for p in deg]
        for mname, fn in methods.items():
            t0 = time.perf_counter()
            restored = [fn(p) for p in deg]
            sec = (time.perf_counter() - t0) / len(deg)
            after = before if mname == "none" else [ocr.read(r).text for r in restored]
            eff = restoration_effect(truths, before, after)
            rows.append({"condition": cname, "method": mname, "n": eff["n"],
                         "correct_before": sum(digits(b) == digits(t) for b, t in zip(before, truths)),
                         "correct_after": sum(digits(x) == digits(t) for x, t in zip(after, truths)),
                         "fixed": eff["fixed"], "broken": eff["broken"],
                         "broken_rate": round(eff["broken_rate"], 3),
                         "mean_cer": round(float(np.mean([cer(t, "".join(x.split())) for x, t in zip(after, truths)])), 3),
                         "sec_per_crop": round(sec, 3)})
            print(rows[-1], flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
