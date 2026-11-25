"""Scan degradations with known severity. Deterministic given (kind, severity, seed).

Six OpenCV degradations (the plan's list) plus an optional Augraphy "photocopy" profile for
extra realism. Only `skew` changes geometry; `degrade()` returns the 2x3 affine that was applied so
label boxes can follow (`transform_bbox`). Everything else keeps boxes valid.
"""

from __future__ import annotations

import cv2
import numpy as np

from ..core.schemas import BBox

KINDS = ("blur", "gaussian_noise", "low_contrast", "uneven_brightness", "skew", "jpeg")
SEVERITIES = (1, 2, 3)
# Per-kind parameter for severity 1/2/3. Tuned so level 3 is clearly bad but still human-readable.
PARAMS = {
    "blur": (0.8, 1.4, 2.0),  # gaussian sigma in pixels at 200 dpi
    "gaussian_noise": (8, 18, 30),  # std in gray levels
    "low_contrast": (0.7, 0.5, 0.35),  # contrast factor around mid-gray
    "uneven_brightness": (0.25, 0.45, 0.65),  # depth of a left-to-right illumination gradient
    "skew": (0.4, 0.9, 1.5),  # degrees
    "jpeg": (60, 35, 15),  # JPEG quality
}
IDENTITY = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)


def degrade(img: np.ndarray, kind: str, severity: int, seed: int = 0
            ) -> tuple[np.ndarray, np.ndarray]:
    """img: uint8 grayscale (H, W). Returns (degraded image, 2x3 affine in pixel coordinates)."""
    if kind not in KINDS or severity not in SEVERITIES:
        raise ValueError(f"unknown degradation {kind!r}/{severity!r}")
    p = PARAMS[kind][severity - 1]
    rng = np.random.default_rng(seed * 1009 + severity * 31 + KINDS.index(kind))  # never hash()
    h, w = img.shape[:2]
    f = img.astype(np.float32)
    if kind == "blur":
        out = cv2.GaussianBlur(img, (0, 0), p)
    elif kind == "gaussian_noise":
        out = np.clip(f + rng.normal(0, p, f.shape), 0, 255).astype(np.uint8)
    elif kind == "low_contrast":
        out = np.clip((f - 128) * p + 128, 0, 255).astype(np.uint8)
    elif kind == "uneven_brightness":
        ramp = np.linspace(1 - p, 1.0, w, dtype=np.float32)[None, :]
        out = np.clip(f * ramp, 0, 255).astype(np.uint8)
    elif kind == "skew":
        angle = p * (1 if rng.random() < 0.5 else -1)
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        out = cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
        return out, m
    else:  # jpeg
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(p)])
        out = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)
    return out, IDENTITY


def transform_bbox(bbox: BBox, m: np.ndarray, dpi: int) -> BBox:
    """Map a PDF-point box through a pixel-space affine; returns the enclosing PDF-point box."""
    s = dpi / 72.0
    pts = np.array([[bbox.x1, bbox.y1], [bbox.x2, bbox.y1], [bbox.x2, bbox.y2], [bbox.x1, bbox.y2]]) * s
    out = pts @ m[:, :2].T + m[:, 2]
    x1, y1 = out.min(0) / s
    x2, y2 = out.max(0) / s
    return BBox(x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2))


def augraphy_photocopy(img: np.ndarray, seed: int = 0) -> np.ndarray:
    """Optional realism: Augraphy photocopy/ink effects (no geometry changes). Needs augraphy."""
    import random

    from augraphy import AugraphyPipeline, BadPhotoCopy, InkBleed, NoiseTexturize

    random.seed(seed)
    np.random.seed(seed)
    pipe = AugraphyPipeline(
        ink_phase=[InkBleed(intensity_range=(0.1, 0.3), p=1.0)],
        paper_phase=[NoiseTexturize(sigma_range=(2, 4), turbulence_range=(2, 4), p=1.0)],
        post_phase=[BadPhotoCopy(noise_type=2, noise_side="random", noise_iteration=(1, 1),
                                 noise_size=(1, 2), noise_value=(200, 255), noise_sparsity=(0.2, 0.4),
                                 noise_concentration=(0.3, 0.5), blur_noise=1, p=1.0)],
    )
    bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    out = pipe(bgr)
    out = out[0] if isinstance(out, tuple) else out
    return cv2.cvtColor(out, cv2.COLOR_BGR2GRAY) if out.ndim == 3 else out
