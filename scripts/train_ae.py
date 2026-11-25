"""Train AE, DAE and VAE on text-line crops; report PSNR/SSIM and VAE anomaly separation.

  python scripts/train_ae.py --data data/synthetic --out models/ --epochs 12
Writes models/{ae,dae,vae}.pt and reports/ae_eval.csv.
"""

import argparse
import csv
import time
from pathlib import Path

import numpy as np
import torch
from skimage.metrics import peak_signal_noise_ratio as psnr
from skimage.metrics import structural_similarity as ssim

from specmismatch.ml import autoencoder as A
from specmismatch.ml.patches import build_patches

TEXT = ("beam_id", "dimension", "revision", "unit_note")


def auroc(pos: np.ndarray, neg: np.ndarray) -> float:
    """P(score(neg) > score(pos)): how often an anomaly scores above normal text."""
    allv = np.concatenate([pos, neg]); ranks = allv.argsort().argsort() + 1  # noqa: E702
    return float((ranks[len(pos):].sum() - len(neg) * (len(neg) + 1) / 2) / (len(pos) * len(neg)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--out", default="models")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--report", default="reports/ae_eval.csv")
    ap.add_argument("--eval-templates", type=int, default=12)
    a = ap.parse_args()
    size = (A.AE_H, A.AE_W)
    t0 = time.time()
    X, _, _ = build_patches(a.data, ("train",), dpi=200, jitter=2, only=TEXT, size=size, pad_range=(3, 8))
    Xe, _, _ = build_patches(a.data, ("test", "ood"), dpi=200, jitter=1, only=TEXT, size=size, max_templates=a.eval_templates)
    Xo, _, _ = build_patches(a.data, ("test",), dpi=200, jitter=1, only=("linework", "table"), size=size, max_templates=a.eval_templates)
    print(f"train {len(X)} eval {len(Xe)} anomaly-ref {len(Xo)} in {time.time() - t0:.0f}s", flush=True)
    models = {"ae": A.train_ae(X, a.epochs, denoise=False), "dae": A.train_ae(X, a.epochs, denoise=True),
              "vae": A.train_vae(X, a.epochs)}
    for k, m in models.items():
        A.save(m, Path(a.out) / f"{k}.pt", "vae" if k == "vae" else "ae")
    g = torch.Generator().manual_seed(123)
    clean = Xe.astype(np.float32) / 255
    rows = []
    for strength in (0.5, 1.0):
        deg = (A.corrupt(A.to_t(Xe), g, strength).squeeze(1).numpy() * 255).round().astype(np.uint8)
        for name, out in {"degraded_input": deg, **{k: A.reconstruct(m, deg) for k, m in models.items()}}.items():
            o = out.astype(np.float32) / 255
            rows.append({"strength": strength, "method": name, "n": len(clean),
                         "psnr": round(float(np.mean([psnr(c, x, data_range=1.0) for c, x in zip(clean, o)])), 2),
                         "ssim": round(float(np.mean([ssim(c, x, data_range=1.0) for c, x in zip(clean, o)])), 3)})
            print(rows[-1], flush=True)
    s_text, s_other = A.anomaly_score(models["vae"], Xe), A.anomaly_score(models["vae"], Xo)
    rows.append({"strength": "-", "method": "vae_anomaly_auroc(text vs lines/tables)", "n": len(Xe) + len(Xo),
                 "psnr": "", "ssim": round(auroc(s_text, s_other), 3)})
    print(rows[-1])
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    with open(a.report, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)  # noqa: E702


if __name__ == "__main__":
    main()
