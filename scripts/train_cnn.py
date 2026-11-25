"""Train and evaluate the region CNN.   python scripts/train_cnn.py --data data/synthetic --out models/cnn.pt

Writes reports/cnn_eval.csv: macro-F1 per split and per degradation (val/test/ood).
Optional --extra path.npz adds GAN-generated patches (arrays X, y) to the training set (Config E).
"""

import argparse
import csv
import time
from pathlib import Path

import numpy as np

from specmismatch.core.splits import assert_no_leakage
from specmismatch.ml import cnn
from specmismatch.ml.patches import build_patches
from specmismatch.render.dataset import load_manifest

DEGS = {"clean": None, "blur3": ("blur", 3), "noise3": ("gaussian_noise", 3), "lowcontrast3": ("low_contrast", 3)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--out", default="models/cnn.pt")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra", default=None)
    ap.add_argument("--det-negatives", type=int, default=12, help="hard-negative `other` patches per page from the detector")
    ap.add_argument("--hn-templates", type=int, default=60, help="templates that get hard negatives (detector is slow)")
    ap.add_argument("--report", default="reports/cnn_eval.csv")
    ap.add_argument("--eval-templates", type=int, default=12, help="templates per eval split")
    a = ap.parse_args()
    rows = load_manifest(a.data)
    assert_no_leakage((r["sample_id"], r["template_id"], r["split"]) for r in rows)
    t0 = time.time()
    X, y, _ = build_patches(a.data, ("train",), jitter=2, seed=a.seed)
    if a.det_negatives:  # hard negatives: real detected text that is not a data field
        Xh, yh, _ = build_patches(a.data, ("train",), jitter=1, seed=a.seed, only=("other",), other_per_doc=0,
                                  det_negatives=a.det_negatives, max_templates=a.hn_templates)
        print("hard negatives:", len(Xh), flush=True)
        X, y = np.concatenate([X, Xh]), np.concatenate([y, yh])
    Xv, yv, _ = build_patches(a.data, ("val",), jitter=1, seed=a.seed)
    if a.extra:
        z = np.load(a.extra)
        X, y = np.concatenate([X, z["X"]]), np.concatenate([y, z["y"]])
        print("added GAN patches:", len(z["X"]))
    print(f"train {len(X)} val {len(Xv)} patches in {time.time() - t0:.0f}s on {cnn.DEVICE}", flush=True)
    model = cnn.train(X, y, Xv, yv, epochs=a.epochs, seed=a.seed)

    # Post-hoc temperature scaling calibration on validation set
    calibrator = cnn.ModelWithTemperature(model)
    calibrator.fit(Xv, yv)
    calibrated_temp = float(calibrator.temperature.detach().cpu())
    print(f"Optimal post-hoc temperature T: {calibrated_temp:.4f}", flush=True)

    # Save model with calibrated temperature
    cnn.save(model, a.out, temperature=calibrated_temp)
    model.temperature = calibrated_temp

    out = []
    for split in ("val", "test", "ood"):
        for dname, deg in DEGS.items():
            Xe, ye, _ = build_patches(a.data, (split,), jitter=1, degradation=deg, seed=a.seed + 1,
                                      max_templates=a.eval_templates)
            r = cnn.evaluate(model, Xe, ye)
            out.append({"split": split, "degradation": dname, "n": len(ye),
                        "macro_f1": round(r["macro_f1"], 4), "accuracy": round(r["accuracy"], 4),
                        "ece": round(r.get("ece", 0.0), 4)})
            print(out[-1], flush=True)
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    with open(a.report, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)  # noqa: E702


if __name__ == "__main__":
    main()
