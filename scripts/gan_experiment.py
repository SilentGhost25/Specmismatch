"""Config E: does GAN-generated line-work augmentation improve the region CNN?

  python scripts/gan_experiment.py --data data/synthetic --cnn models/cnn.pt --out models/
Steps: train DCGAN on line-work patches (clean + degraded pages) -> screen samples -> write
models/gan_extra.npz -> compare CNNs trained with vs without those patches in a LOW-DATA regime
(--low-templates templates, 3 seeds), evaluated on held-out and degraded pages.
The honest outcome may be "no improvement"; it is reported either way.
"""

import argparse
import csv
from pathlib import Path

import numpy as np

from specmismatch.ml import cnn, gan
from specmismatch.ml.patches import CLASSES, CLS_ID, build_patches

DEGS = {"clean": None, "blur3": ("blur", 3), "lowcontrast3": ("low_contrast", 3), "noise3": ("gaussian_noise", 3)}
TRAIN_DEGS = [None, ("blur", 2), ("gaussian_noise", 2), ("low_contrast", 2), ("uneven_brightness", 2)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--cnn", default="models/cnn.pt", help="baseline CNN used to screen samples")
    ap.add_argument("--out", default="models")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--n-generate", type=int, default=3000)
    ap.add_argument("--low-templates", type=int, default=10)
    ap.add_argument("--cnn-epochs", type=int, default=8)
    ap.add_argument("--report", default="reports/gan_experiment.csv")
    a = ap.parse_args()
    out = Path(a.out)
    real = np.concatenate([build_patches(a.data, ("train",), jitter=3, only=("linework",), degradation=d, seed=i)[0]
                           for i, d in enumerate(TRAIN_DEGS)])
    print("line-work training patches:", len(real), flush=True)
    G, D, hist = gan.train_gan(real, epochs=a.epochs)
    raw = gan.sample(G, a.n_generate)
    kept, stats = gan.screen(raw, real, cnn.load(a.cnn))
    print("screening:", stats, flush=True)
    np.savez(out / "gan_extra.npz", X=kept, y=np.full(len(kept), CLS_ID["linework"], np.int64))
    import cv2
    grid = np.vstack([np.hstack(list(raw[r * 6:(r + 1) * 6])) for r in range(6)])
    cv2.imwrite(str(out / "gan_samples_raw.png"), cv2.resize(grid, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))
    grid = np.vstack([np.hstack(list(real[r * 6 * 7:(r * 6 + 6) * 7:7])) for r in range(6)])
    cv2.imwrite(str(out / "gan_samples_real.png"), cv2.resize(grid, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))

    Xv, yv, _ = build_patches(a.data, ("val",), jitter=1)
    X, y, _ = build_patches(a.data, ("train",), jitter=2, max_templates=a.low_templates)
    evals = {(s, d): build_patches(a.data, (s,), jitter=1, degradation=DEGS[d], seed=7, max_templates=12)[:2]
             for s in ("test", "ood") for d in DEGS}
    lw = CLS_ID["linework"]
    rows = []
    for seed in (0, 1, 2):
        for name, (Xt, yt) in {"baseline": (X, y), "gan_assisted": (np.concatenate([X, kept]),
                                                                       np.concatenate([y, np.full(len(kept), lw)]))}.items():
            m = cnn.train(Xt, yt, Xv, yv, epochs=a.cnn_epochs, seed=seed, verbose=False)
            for (s, d), (Xe, ye) in evals.items():
                r = cnn.evaluate(m, Xe, ye)
                rows.append({"seed": seed, "training": name, "split": s, "degradation": d, "n_train": len(Xt),
                             "macro_f1": round(r["macro_f1"], 4), "linework_f1": round(r["per_class"][lw]["f1"], 4)})
            print(name, seed, "done", flush=True)
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    with open(a.report, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)  # noqa: E702
    print("screening stats:", stats)


if __name__ == "__main__":
    main()
