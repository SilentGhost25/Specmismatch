"""Region CNN: conv + ReLU + pooling + dropout + softmax (syllabus concept 2).

Augmentation is brightness/contrast, noise, blur, small rotation and scale. There are NO flips: a
mirrored "450" is a different number.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from ..core.metrics import macro_f1
from .patches import CLASSES, PATCH_H, PATCH_W

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


class RegionCNN(nn.Module):
    def __init__(self, n_classes: int = len(CLASSES), p_drop: float = 0.3) -> None:
        super().__init__()

        def block(i, o):
            return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                                 nn.MaxPool2d(2))

        self.features = nn.Sequential(block(1, 16), block(16, 32), block(32, 64))  # 32x96 -> 4x12
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(64 * (PATCH_H // 8) * (PATCH_W // 8), 128),
                                  nn.ReLU(inplace=True), nn.Dropout(p_drop), nn.Linear(128, n_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # logits; softmax is applied in the loss / predict
        return self.head(self.features(x))


def to_tensor(x: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(x).float().div(255).unsqueeze(1)


def augment(x: torch.Tensor, g: torch.Generator) -> torch.Tensor:
    """x: (B,1,H,W) in [0,1]. Photometric + degradation + small geometry; no flips."""
    b = x.shape[0]
    r = lambda lo, hi, shape=(b, 1, 1, 1): lo + (hi - lo) * torch.rand(shape, generator=g)  # noqa: E731
    # Contrast compression: either around patch mean or around mid-gray 0.5 (simulating low_contrast severity 1-3)
    mode_midgray = (torch.rand(b, 1, 1, 1, generator=g) < 0.5).float()
    mean = x.mean((2, 3), keepdim=True)
    center = mode_midgray * 0.5 + (1 - mode_midgray) * mean
    x = (x - center) * r(0.20, 1.25) + center + r(-0.15, 0.15)
    # Blur filter
    k = torch.tensor([1, 4, 6, 4, 1.0]); k = (k[:, None] * k[None, :]); k = (k / k.sum())[None, None]  # noqa: E702
    blur_mask = (torch.rand(b, 1, 1, 1, generator=g) < 0.45).float()
    x = blur_mask * F.conv2d(F.pad(x, (2, 2, 2, 2), mode="replicate"), k) + (1 - blur_mask) * x
    # Gaussian noise (std up to 0.18, covering gaussian_noise severity 1-3)
    x = x + torch.randn(x.shape, generator=g) * r(0, 0.18)
    # Small rotation and scale (no flips)
    ang = r(-3.5, 3.5, (b,)) * math.pi / 180
    sc = r(0.88, 1.12, (b,))
    theta = torch.zeros(b, 2, 3)
    theta[:, 0, 0], theta[:, 0, 1], theta[:, 1, 0], theta[:, 1, 1] = sc * ang.cos(), -sc * ang.sin(), sc * ang.sin(), sc * ang.cos()
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x - 1, grid, padding_mode="zeros", align_corners=False) + 1  # pad with white
    return x.clamp(0, 1)


class ModelWithTemperature(nn.Module):
    """Wraps a trained RegionCNN model and optimizes a single scalar temperature T to calibrate predictions."""

    def __init__(self, model: RegionCNN, init_temp: float = 1.5):
        super().__init__()
        self.model = model
        self.temperature = nn.Parameter(torch.ones(1) * init_temp)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.model(x) / self.temperature.clamp(min=0.01)

    def fit(self, val_patches: np.ndarray, val_labels: np.ndarray, bs: int = 512):
        """Optimize temperature T using L-BFGS on validation Negative Log-Likelihood (NLL)."""
        device = next(self.model.parameters()).device
        self.to(device)
        self.model.eval()

        Xt = to_tensor(val_patches)
        yt = torch.from_numpy(val_labels).long()

        logits_list = []
        with torch.no_grad():
            for i in range(0, len(Xt), bs):
                logits_list.append(self.model(Xt[i:i + bs].to(device)))
        logits = torch.cat(logits_list, dim=0)
        labels = yt.to(device)

        nll = nn.CrossEntropyLoss()
        optimizer = torch.optim.LBFGS([self.temperature], lr=0.01, max_iter=50)

        def closure():
            optimizer.zero_grad()
            loss = nll(logits / self.temperature.clamp(min=0.01), labels)
            loss.backward()
            return loss

        optimizer.step(closure)
        return self


def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> float:
    """Compute Expected Calibration Error (ECE) across n_bins."""
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == labels).astype(float)

    bin_boundaries = np.linspace(0, 1, n_bins + 1)
    ece = 0.0

    for i in range(n_bins):
        in_bin = (confidences > bin_boundaries[i]) & (confidences <= bin_boundaries[i + 1])
        prop = np.mean(in_bin)
        if prop > 0:
            acc_bin = np.mean(accuracies[in_bin])
            conf_bin = np.mean(confidences[in_bin])
            ece += np.abs(acc_bin - conf_bin) * prop

    return float(ece)


@torch.no_grad()
def predict_proba(model: RegionCNN | ModelWithTemperature, patches: np.ndarray, bs: int = 512,
                  temperature: float | None = None) -> np.ndarray:
    model.eval()
    device = next(model.parameters()).device
    t = temperature if temperature is not None else getattr(model, "temperature", 1.0)
    if isinstance(t, torch.Tensor):
        t = float(t.detach().cpu())
    t = max(float(t), 0.01)

    out = []
    for i in range(0, len(patches), bs):
        logits = model(to_tensor(patches[i:i + bs]).to(device))
        out.append(F.softmax(logits / t, dim=1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, len(CLASSES)))


def evaluate(model: RegionCNN | ModelWithTemperature, X: np.ndarray, y: np.ndarray) -> dict:
    probs = predict_proba(model, X)
    pred = probs.argmax(1)
    res = macro_f1(y.tolist(), pred.tolist(), len(CLASSES))
    res["ece"] = compute_ece(probs, y)
    return res


def focal_loss(logits: torch.Tensor, targets: torch.Tensor, gamma: float = 2.0,
               label_smoothing: float = 0.05, class_weights: torch.Tensor | None = None) -> torch.Tensor:
    """Class-Balanced Focal Loss with Label Smoothing to prevent digit boundary overconfidence."""
    ce_loss = F.cross_entropy(logits, targets, weight=class_weights, label_smoothing=label_smoothing, reduction="none")
    pt = torch.exp(-ce_loss)
    focal = ((1.0 - pt) ** gamma) * ce_loss
    return focal.mean()


def train(X: np.ndarray, y: np.ndarray, Xval: np.ndarray, yval: np.ndarray, epochs: int = 12,
          bs: int = 128, lr: float = 2e-3, seed: int = 0, verbose: bool = True, use_swa: bool = True) -> RegionCNN:
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    model = RegionCNN().to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=epochs * math.ceil(len(X) / bs))
    Xt, yt = to_tensor(X), torch.from_numpy(y)

    swa_model = torch.optim.swa_utils.AveragedModel(model) if use_swa and epochs >= 6 else None
    swa_start = max(epochs - 5, 2)

    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(X), generator=g)
        for i in range(0, len(X), bs):
            idx = perm[i:i + bs]
            xb = augment(Xt[idx], g).to(DEVICE)
            loss = focal_loss(model(xb), yt[idx].to(DEVICE), gamma=2.0, label_smoothing=0.05)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()  # noqa: E702

        if swa_model is not None and ep >= swa_start:
            swa_model.update_parameters(model)

        if verbose:
            current_eval = evaluate(model, Xval, yval)
            print(f"epoch {ep + 1}/{epochs} loss {loss.item():.3f} val macro-F1 "
                  f"{current_eval['macro_f1']:.3f} ECE {current_eval['ece']:.3f}", flush=True)

    if swa_model is not None:
        torch.optim.swa_utils.update_bn(
            torch.utils.data.DataLoader(
                torch.utils.data.TensorDataset(Xt), batch_size=bs, shuffle=False
            ),
            swa_model,
            device=DEVICE,
        )
        return swa_model.module

    return model


def save(model: RegionCNN | ModelWithTemperature, path: Path | str, temperature: float = 1.0) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    base_model = model.model if isinstance(model, ModelWithTemperature) else model
    t_val = float(model.temperature.detach().cpu()) if isinstance(model, ModelWithTemperature) else temperature
    torch.save({"state": base_model.state_dict(), "classes": CLASSES, "hw": (PATCH_H, PATCH_W),
                "temperature": t_val}, path)


def load(path: Path | str) -> RegionCNN:
    ck = torch.load(path, map_location=DEVICE)
    if ck["classes"] != CLASSES:
        raise ValueError("checkpoint classes do not match this code version")
    m = RegionCNN().to(DEVICE)
    m.load_state_dict(ck["state"])
    m.temperature = ck.get("temperature", 1.0)
    return m.eval()
