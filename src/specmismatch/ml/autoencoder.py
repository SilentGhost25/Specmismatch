"""Convolutional autoencoder family (syllabus concept 3): AE, denoising AE (DAE) and VAE.

Input: grayscale text-line crops letterboxed to 48x160. The DAE is trained to map a corrupted crop to
its clean version; the VAE learns a latent distribution and gives a reconstruction-error map that
flags unusual regions. Reconstructions are PREVIEWS: the pipeline always keeps the original and the
restoration paths are judged by `restoration_effect` (digits fixed vs broken).
"""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

AE_H, AE_W = 48, 160
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _enc(i, o): return nn.Sequential(nn.Conv2d(i, o, 3, 2, 1), nn.BatchNorm2d(o), nn.ReLU(True))  # noqa: E704
def _dec(i, o): return nn.Sequential(nn.ConvTranspose2d(i, o, 4, 2, 1), nn.BatchNorm2d(o), nn.ReLU(True))  # noqa: E704


class ConvAE(nn.Module):
    """AE / DAE: the same network; the DAE is simply trained with corrupted inputs."""

    def __init__(self, ch: int = 32) -> None:
        super().__init__()
        self.enc = nn.Sequential(_enc(1, ch), _enc(ch, ch * 2), _enc(ch * 2, ch * 4))  # 48x160 -> 6x20
        self.dec = nn.Sequential(_dec(ch * 4, ch * 2), _dec(ch * 2, ch), nn.ConvTranspose2d(ch, 1, 4, 2, 1), nn.Sigmoid())

    def forward(self, x):
        return self.dec(self.enc(x))


class ConvVAE(nn.Module):
    def __init__(self, ch: int = 32, latent: int = 96) -> None:
        super().__init__()
        self.enc = nn.Sequential(_enc(1, ch), _enc(ch, ch * 2), _enc(ch * 2, ch * 4))
        self.flat = ch * 4 * (AE_H // 8) * (AE_W // 8)
        self.mu, self.logvar = nn.Linear(self.flat, latent), nn.Linear(self.flat, latent)
        self.fc = nn.Linear(latent, self.flat)
        self.ch = ch
        self.dec = nn.Sequential(_dec(ch * 4, ch * 2), _dec(ch * 2, ch), nn.ConvTranspose2d(ch, 1, 4, 2, 1), nn.Sigmoid())

    def forward(self, x):
        h = self.enc(x).flatten(1)
        mu, lv = self.mu(h), self.logvar(h)
        z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv) if self.training else mu
        out = self.dec(self.fc(z).view(-1, self.ch * 4, AE_H // 8, AE_W // 8))
        return out, mu, lv


def corrupt(x: torch.Tensor, g: torch.Generator, strength: float = 1.0) -> torch.Generator:
    """Random blur / noise / low contrast on (B,1,H,W) in [0,1]. Mirrors the scan degradations."""
    b = x.shape[0]
    r = lambda lo, hi: lo + (hi - lo) * torch.rand((b, 1, 1, 1), generator=g)  # noqa: E731
    sig = r(0.0, 2.2 * strength)
    k = torch.arange(-4, 5).float()
    out = []
    for i in range(b):  # per-sample gaussian blur
        w = torch.exp(-(k ** 2) / (2 * max(float(sig[i]), 0.05) ** 2)); w = w / w.sum()  # noqa: E702
        xi = F.conv2d(F.pad(x[i:i + 1], (4, 4, 0, 0), mode="replicate"), w.view(1, 1, 1, -1))
        out.append(F.conv2d(F.pad(xi, (0, 0, 4, 4), mode="replicate"), w.view(1, 1, -1, 1)))
    x = torch.cat(out)
    m = x.mean((2, 3), keepdim=True)
    x = (x - m) * r(0.4, 1.0) + m
    x = x + torch.randn(x.shape, generator=g) * r(0, 0.18 * strength)
    return x.clamp(0, 1)


def to_t(x: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(x).float().div(255).unsqueeze(1)


def train_ae(X: np.ndarray, epochs: int = 15, bs: int = 64, lr: float = 2e-3, seed: int = 0,
             denoise: bool = True, verbose: bool = True) -> ConvAE:
    torch.manual_seed(seed); g = torch.Generator().manual_seed(seed)  # noqa: E702
    m, opt, Xt = ConvAE().to(DEVICE), None, to_t(X)
    opt = torch.optim.AdamW(m.parameters(), lr=lr)
    for ep in range(epochs):
        m.train(); perm = torch.randperm(len(X), generator=g)  # noqa: E702
        for i in range(0, len(X), bs):
            clean = Xt[perm[i:i + bs]]
            inp = corrupt(clean, g) if denoise else clean
            loss = F.mse_loss(m(inp.to(DEVICE)), clean.to(DEVICE))
            opt.zero_grad(); loss.backward(); opt.step()  # noqa: E702
        if verbose:
            print(f"{'DAE' if denoise else 'AE'} epoch {ep + 1}/{epochs} mse {loss.item():.4f}", flush=True)
    return m.eval()


def train_vae(X: np.ndarray, epochs: int = 15, bs: int = 64, lr: float = 2e-3, beta: float = 1e-3,
              seed: int = 0, verbose: bool = True) -> ConvVAE:
    torch.manual_seed(seed); g = torch.Generator().manual_seed(seed)  # noqa: E702
    m = ConvVAE().to(DEVICE)
    opt = torch.optim.AdamW(m.parameters(), lr=lr)
    Xt = to_t(X)
    for ep in range(epochs):
        m.train(); perm = torch.randperm(len(X), generator=g)  # noqa: E702
        for i in range(0, len(X), bs):
            x = Xt[perm[i:i + bs]].to(DEVICE)
            rec, mu, lv = m(x)
            kl = -0.5 * torch.mean(1 + lv - mu.pow(2) - lv.exp())
            loss = F.mse_loss(rec, x) + beta * kl
            opt.zero_grad(); loss.backward(); opt.step()  # noqa: E702
        if verbose:
            print(f"VAE epoch {ep + 1}/{epochs} loss {loss.item():.4f} kl {kl.item():.3f}", flush=True)
    return m.eval()


@torch.no_grad()
def reconstruct(model, X: np.ndarray, bs: int = 256) -> np.ndarray:
    model.eval(); out = []  # noqa: E702
    for i in range(0, len(X), bs):
        y = model(to_t(X[i:i + bs]).to(DEVICE))
        y = y[0] if isinstance(y, tuple) else y
        out.append((y.squeeze(1).cpu().numpy() * 255).round().astype(np.uint8))
    return np.concatenate(out)


def anomaly_score(model, X: np.ndarray) -> np.ndarray:
    """Per-patch reconstruction error (VAE): high = unlike the text the model was trained on."""
    rec = reconstruct(model, X).astype(np.float32) / 255
    return ((rec - X.astype(np.float32) / 255) ** 2).mean((1, 2))


def make_restorer(model):
    """gray crop (any size) -> restored crop of the same size, via a 48x160 letterbox."""
    from .patches import letterbox

    def restore(gray: np.ndarray) -> np.ndarray:
        h, w = gray.shape
        s = min(AE_H / h, AE_W / w)
        nh, nw = max(1, round(h * s)), max(1, round(w * s))
        out = reconstruct(model, letterbox(gray, AE_H, AE_W)[None])[0]
        y0, x0 = (AE_H - nh) // 2, (AE_W - nw) // 2
        return cv2.resize(out[y0:y0 + nh, x0:x0 + nw], (w, h), interpolation=cv2.INTER_CUBIC)
    return restore


def save(model, path: Path | str, kind: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"kind": kind, "state": model.state_dict()}, path)


def load(path: Path | str):
    ck = torch.load(path, map_location=DEVICE)
    m = (ConvVAE() if ck["kind"] == "vae" else ConvAE()).to(DEVICE)
    m.load_state_dict(ck["state"])
    return m.eval()
