"""Document Image Quality Assessment (DIQA) & Selective Abstention Gatekeeper.

Enforces zero-fabrication by evaluating physical image properties (blur via Variance of Laplacian,
luminance dynamic range, and DPI estimation) before OCR or neural classification.
When quality is below engineering thresholds, the system abstains from guessing.
"""

from __future__ import annotations

import cv2
import numpy as np
from pydantic import BaseModel, Field


class ImageQualityReport(BaseModel):
    """Quality diagnostic report for a blueprint sheet or cropped callout."""
    vol_score: float = Field(description="Variance of Laplacian blur metric (higher is sharper)")
    is_blurry: bool = Field(description="True if blur score is below critical legibility threshold")
    contrast_range: float = Field(description="Luminance range max(I) - min(I)")
    is_low_contrast: bool = Field(description="True if contrast dynamic range is too narrow")
    estimated_dpi: float = Field(default=200.0, description="Estimated dots per inch")
    quality_status: str = Field(default="sharp", description="'sharp' | 'acceptable' | 'unreadable'")
    rescan_recommendations: list[str] = Field(default_factory=list, description="Actionable re-scan guidance")


def compute_variance_of_laplacian(image: np.ndarray) -> float:
    """Compute the Variance of Laplacian (VoL) to detect optical or motion blur."""
    if image is None or image.size == 0:
        return 0.0
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    # Standard 3x3 Laplacian filter
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    return float(laplacian.var())


def compute_contrast_range(image: np.ndarray) -> float:
    """Compute the luminance dynamic range max(I) - min(I)."""
    if image is None or image.size == 0:
        return 0.0
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    return float(np.max(gray) - np.min(gray))


def assess_patch_fidelity(
    image: np.ndarray,
    threshold_blur: float = 60.0,
    threshold_contrast: float = 45.0,
    dpi: float = 200.0,
) -> ImageQualityReport:
    """Assess whether a blueprint crop is sharp enough for legally defensible extraction."""
    vol = compute_variance_of_laplacian(image)
    contrast = compute_contrast_range(image)

    is_blurry = vol < threshold_blur
    is_low_contrast = contrast < threshold_contrast

    recs = []
    if is_blurry:
        recs.append(
            f"Severe optical or motion blur detected (VoL score {vol:.1f} < {threshold_blur:.1f}). "
            "Re-scan using a stable flatbed scanner or provide original vector PDF."
        )
    if is_low_contrast:
        recs.append(
            f"Faded print / low contrast detected (Dynamic range {contrast:.1f} < {threshold_contrast:.1f}). "
            "Increase scanner exposure / contrast settings or capture under uniform white lighting."
        )
    if dpi < 150.0:
        recs.append(
            f"Sub-optimal resolution ({dpi:.0f} DPI < 150 DPI). "
            "Engineering caliper analysis requires at least 300 DPI (600 DPI for 1/8\" scale details)."
        )

    if is_blurry:
        status = "unreadable"
    elif is_low_contrast or dpi < 150.0:
        status = "acceptable"
    else:
        status = "sharp"

    return ImageQualityReport(
        vol_score=round(vol, 2),
        is_blurry=is_blurry,
        contrast_range=round(contrast, 2),
        is_low_contrast=is_low_contrast,
        estimated_dpi=round(dpi, 1),
        quality_status=status,
        rescan_recommendations=recs,
    )
