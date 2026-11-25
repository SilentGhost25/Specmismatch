"""Device-safe inference wrapper for the pretrained DocDiff (MIT) document-restoration model.

Two modes:
  "init"  - one pass of DocDiff's initial predictor (fast, deterministic)
  "full"  - initial predictor + 100-step residual diffusion sampler (the diffusion method)

The reference notebook hard-codes `.cuda()` and prints every step; this wrapper runs on CPU or
GPU, batches 128x128 tiles, pads with white, and is deterministic for a given seed.
Restored output is a *preview*: the pipeline must compare OCR on original vs restored.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root, for third_party/
from third_party.docdiff.model import DocDiff  # noqa: E402  vendored, see third_party/docdiff/NOTICE.md

TILE = 128
T_STEPS = 100


def make_schedule(T: int = T_STEPS) -> tuple[torch.Tensor, torch.Tensor]:
    """Linear schedule from the reference code -> (sqrt_gammas, sqrt_one_minus_gammas)."""
    scale = 1000 / T
    betas = torch.linspace(1e-6 * scale, 0.02 * scale, T)
    gammas = torch.cumprod(1.0 - betas, dim=0)
    return torch.sqrt(gammas), torch.sqrt(1.0 - gammas)


def sample_residual(denoiser, x_T: torch.Tensor, cond: torch.Tensor, T: int = T_STEPS) -> torch.Tensor:
    """The reference sampler's x0-prediction branch (pre_ori='True'), without the print spam."""
    sg, s1g = make_schedule(T)
    sg, s1g = sg.to(x_T.device), s1g.to(x_T.device)
    x_t = x_T
    for step in reversed(range(T)):
        t = x_t.new_full((x_T.shape[0],), step, dtype=torch.long)
        ori = denoiser(torch.cat((x_t, cond), dim=1), t)
        if step > 0:
            eps = (x_t - sg[step] * ori) / s1g[step]
            x_t = sg[step - 1] * ori + s1g[step - 1] * eps
        else:
            x_t = ori
    return x_t


def build_network(device: str | torch.device = "cpu") -> DocDiff:
    return DocDiff(input_channels=6, output_channels=3, n_channels=32, ch_mults=[1, 2, 3, 4],
                   n_blocks=1).to(device).eval()


class DocDiffRestorer:
    def __init__(self, weights_dir: Path | str, device: str | None = None, mode: str = "full"):
        if mode not in ("init", "full"):
            raise ValueError("mode must be 'init' or 'full'")
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.mode = mode
        self.net = build_network(self.device)
        w = Path(weights_dir)
        self.net.init_predictor.load_state_dict(torch.load(w / "init.pth", map_location=self.device))
        self.net.denoiser.load_state_dict(torch.load(w / "denoiser.pth", map_location=self.device))
        self.name = f"docdiff-{mode}"

    @torch.no_grad()
    def restore(self, gray: np.ndarray, seed: int = 0) -> np.ndarray:
        """uint8 grayscale crop (H, W) -> restored uint8 grayscale crop of the same size."""
        h, w = gray.shape
        ph, pw = -h % TILE, -w % TILE
        x = torch.from_numpy(gray).float().div(255)[None, None].repeat(1, 3, 1, 1)
        x = torch.nn.functional.pad(x, (0, pw, 0, ph), value=1.0)  # white padding
        _, _, H, W = x.shape
        tiles = x.unfold(2, TILE, TILE).unfold(3, TILE, TILE)  # 1,3,nh,nw,T,T
        nh, nw = tiles.shape[2], tiles.shape[3]
        tiles = tiles.permute(0, 2, 3, 1, 4, 5).reshape(-1, 3, TILE, TILE).to(self.device)
        init = self.net.init_predictor(tiles, 0)
        out = init
        if self.mode == "full":
            g = torch.Generator(device="cpu").manual_seed(seed)
            noise = torch.randn(tiles.shape, generator=g).to(self.device)
            out = init + sample_residual(self.net.denoiser, noise, init)
        out = out.clamp(0, 1).mean(1, keepdim=True).cpu()  # back to gray
        out = out.reshape(1, nh, nw, 1, TILE, TILE).permute(0, 3, 1, 4, 2, 5).reshape(1, 1, H, W)
        return (out[0, 0, :h, :w] * 255).round().to(torch.uint8).numpy()
