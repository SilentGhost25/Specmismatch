"""DCGAN for training-time image augmentation (syllabus concept 4).

It learns the appearance of drawing line-work and scan artefacts (no text). Generated patches are
labelled `linework` after screening and only ever added to the CNN's training set. A GAN never
creates engineering text, identifiers or dimensions.
"""

from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .patches import CLS_ID, PATCH_H, PATCH_W

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
ZDIM = 64


class Generator(nn.Module):
    def __init__(self, ngf: int = 48) -> None:
        super().__init__()
        self.ngf = ngf
        self.fc = nn.Linear(ZDIM, ngf * 4 * (PATCH_H // 8) * (PATCH_W // 8))
        up = lambda i, o: nn.Sequential(nn.ConvTranspose2d(i, o, 4, 2, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True))  # noqa: E731
        self.net = nn.Sequential(nn.BatchNorm2d(ngf * 4), nn.ReLU(True), up(ngf * 4, ngf * 2), up(ngf * 2, ngf),
                                 nn.ConvTranspose2d(ngf, 1, 4, 2, 1), nn.Tanh())

    def forward(self, z):
        return self.net(self.fc(z).view(-1, self.ngf * 4, PATCH_H // 8, PATCH_W // 8))


class Discriminator(nn.Module):
    def __init__(self, ndf: int = 48) -> None:
        super().__init__()
        blk = lambda i, o, bn=True: nn.Sequential(nn.Conv2d(i, o, 4, 2, 1, bias=False), *( [nn.BatchNorm2d(o)] if bn else []), nn.LeakyReLU(0.2, True))  # noqa: E731
        self.net = nn.Sequential(blk(1, ndf, False), blk(ndf, ndf * 2), blk(ndf * 2, ndf * 4), nn.Flatten(),
                                 nn.Dropout(0.3), nn.Linear(ndf * 4 * (PATCH_H // 8) * (PATCH_W // 8), 1))

    def forward(self, x):
        return self.net(x)


def train_gan(X: np.ndarray, epochs: int = 30, bs: int = 64, lr: float = 2e-4, seed: int = 0, verbose: bool = True):
    torch.manual_seed(seed)
    G, D = Generator().to(DEVICE), Discriminator().to(DEVICE)
    for m in (G, D):
        for p in m.modules():
            if isinstance(p, (nn.Conv2d, nn.ConvTranspose2d)):
                nn.init.normal_(p.weight, 0, 0.02)
    og, od = (torch.optim.Adam(m.parameters(), lr=lr, betas=(0.5, 0.999)) for m in (G, D))
    Xt = torch.from_numpy(X).float().div(127.5).sub(1).unsqueeze(1)
    hist = []
    for ep in range(epochs):
        perm = torch.randperm(len(X))
        for i in range(0, len(X) - bs + 1, bs):
            real = Xt[perm[i:i + bs]].to(DEVICE)
            fake = G(torch.randn(bs, ZDIM, device=DEVICE))
            ld = F.binary_cross_entropy_with_logits(D(real), torch.full((bs, 1), 0.9, device=DEVICE)) + \
                F.binary_cross_entropy_with_logits(D(fake.detach()), torch.zeros(bs, 1, device=DEVICE))
            od.zero_grad(); ld.backward(); od.step()  # noqa: E702
            lg = F.binary_cross_entropy_with_logits(D(fake), torch.ones(bs, 1, device=DEVICE))
            og.zero_grad(); lg.backward(); og.step()  # noqa: E702
        hist.append((float(ld.detach()), float(lg.detach())))
        if verbose and (ep % 5 == 4 or ep == 0):
            print(f"GAN epoch {ep + 1}/{epochs} D {ld.item():.3f} G {lg.item():.3f}", flush=True)
    return G.eval(), D.eval(), hist


@torch.no_grad()
def sample(G: Generator, n: int, seed: int = 0) -> np.ndarray:
    g = torch.Generator().manual_seed(seed)
    device = next(G.parameters()).device
    z = torch.randn(n, ZDIM, generator=g).to(device)
    return ((G(z).squeeze(1).cpu().numpy() + 1) * 127.5).clip(0, 255).round().astype(np.uint8)


def screen(samples: np.ndarray, train: np.ndarray, cnn_model=None, min_prob: float = 0.6,
           dup_dist: float = 4.0) -> tuple[np.ndarray, dict]:
    """Keep only samples that (1) contain ink in a plausible amount, (2) are not copies of a training
    patch, (3) are not duplicates of each other, (4) the baseline CNN recognises as line-work."""
    stats = {"generated": len(samples)}
    ink = (samples < 128).mean((1, 2))
    keep = (ink > 0.004) & (ink < 0.35)
    stats["after_ink_check"] = int(keep.sum())
    s = samples.astype(np.float32).reshape(len(samples), -1) / 255
    t = train.astype(np.float32).reshape(len(train), -1)[:: max(1, len(train) // 1500)] / 255
    if len(t):
        s2 = (s ** 2).sum(axis=1, keepdims=True)
        t2 = (t ** 2).sum(axis=1, keepdims=True).T
        dist2 = np.maximum(s2 + t2 - 2 * (s @ t.T), 0.0)
        d = np.sqrt(dist2).min(axis=1)
    else:
        d = np.full(len(s), 99.0)
    keep &= d > 0.5  # not a memorised copy
    stats["after_not_memorised"] = int(keep.sum())
    idx, kept = np.nonzero(keep)[0], []
    for i in idx:  # greedy near-duplicate removal among generated samples
        if all(np.linalg.norm(s[i] - s[j]) > dup_dist * 0.25 for j in kept):
            kept.append(i)
    keep = np.zeros(len(samples), bool); keep[kept] = True  # noqa: E702
    stats["after_dedup"] = int(keep.sum())
    if cnn_model is not None:
        from .cnn import predict_proba
        p = predict_proba(cnn_model, samples)[:, CLS_ID["linework"]]
        keep &= p >= min_prob
        stats["after_cnn_label_check"] = int(keep.sum())
    return samples[keep], stats
