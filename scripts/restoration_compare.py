"""Does restoration help or harm digit reading? none vs OpenCV vs DAE vs VAE vs DocDiff (single pass).

  python scripts/restoration_compare.py --data data/synthetic --models models/ --weights models/docdiff
`broken` = read correctly before restoration, wrongly after. Writes reports/restoration_compare.csv.
"""

import argparse
import csv
import random
import time
from pathlib import Path

import numpy as np

from docdiff_experiment import STRESS, digits, opencv_restore  # same folder
from ocr_bakeoff import pick_templates
from specmismatch.core.metrics import cer, restoration_effect
from specmismatch.ml import autoencoder as A
from specmismatch.ocr import RapidEngine
from specmismatch.render.dataset import load_sample, pdf_path
from specmismatch.render.raster import crop, rasterize


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--models", default="models")
    ap.add_argument("--weights", default="models/docdiff")
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out", default="reports/restoration_compare.csv")
    a = ap.parse_args()
    root = Path(a.data)
    pool = []
    for t in pick_templates(root):
        rec = load_sample(root, f"{t}__clean")
        for doc_id, d in rec.documents.items():
            pool += [(rec.sample_id, doc_id, i) for i, lab in enumerate(d.labels)
                     if lab.cls == "dimension" or (lab.cls == "revision" and lab.prop is not None)]
    patches, truths, pages = [], [], {}
    for sid, doc_id, i in random.Random(0).sample(pool, a.n):
        rec = load_sample(root, sid)
        lab = rec.documents[doc_id].labels[i]
        pages.setdefault((sid, doc_id), rasterize(pdf_path(root, rec, doc_id), 200))
        patches.append(crop(pages[(sid, doc_id)], lab.bbox, 200, 6))
        truths.append("".join(lab.text.split()))
    methods = {"none": lambda im: im, "opencv_denoise_unsharp": opencv_restore,
               "dae": A.make_restorer(A.load(Path(a.models) / "dae.pt")),
               "vae": A.make_restorer(A.load(Path(a.models) / "vae.pt"))}
    if (Path(a.weights) / "init.pth").exists():
        from specmismatch.restore.docdiff import DocDiffRestorer
        methods["docdiff_init"] = DocDiffRestorer(a.weights, device="cpu", mode="init").restore
    ocr, rows = RapidEngine(), []
    for cname, degrade in STRESS.items():
        deg = [degrade(p) for p in patches]
        before = [ocr.read(p).text for p in deg]
        for mname, fn in methods.items():
            t0 = time.perf_counter(); restored = [fn(p) for p in deg]; sec = (time.perf_counter() - t0) / len(deg)  # noqa: E702
            after = before if mname == "none" else [ocr.read(r).text for r in restored]
            e = restoration_effect(truths, before, after)
            rows.append({"condition": cname, "method": mname, "n": e["n"],
                         "correct_before": sum(digits(b) == digits(t) for b, t in zip(before, truths)),
                         "correct_after": sum(digits(x) == digits(t) for x, t in zip(after, truths)),
                         "fixed": e["fixed"], "broken": e["broken"], "broken_rate": round(e["broken_rate"], 3),
                         "mean_cer": round(float(np.mean([cer(t, "".join(x.split())) for x, t in zip(after, truths)])), 3),
                         "sec_per_crop": round(sec, 3)})
            print(rows[-1], flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)  # noqa: E702


if __name__ == "__main__":
    main()
