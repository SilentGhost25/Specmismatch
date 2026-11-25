"""PDF -> image helpers (pypdfium2, permissive licence). Boxes stay in PDF points (72 per inch)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..core.schemas import BBox


def rasterize(pdf_path: Path | str, dpi: int = 200, page: int = 0) -> np.ndarray:
    """Return the page as a uint8 grayscale array (H, W)."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        bitmap = pdf[page].render(scale=dpi / 72.0, grayscale=True)
        arr = np.asarray(bitmap.to_numpy())
    finally:
        pdf.close()
    return arr[..., 0] if arr.ndim == 3 else arr


def to_px(bbox: BBox, dpi: int, shape: tuple[int, int] | None = None, pad: int = 0
          ) -> tuple[int, int, int, int]:
    """PDF-point box -> integer pixel box (x1, y1, x2, y2), padded and clipped to the image."""
    s = dpi / 72.0
    x1, y1 = int(np.floor(bbox.x1 * s)) - pad, int(np.floor(bbox.y1 * s)) - pad
    x2, y2 = int(np.ceil(bbox.x2 * s)) + pad, int(np.ceil(bbox.y2 * s)) + pad
    if shape is not None:
        h, w = shape[:2]
        x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, w), min(y2, h)
    return x1, y1, x2, y2


def crop(img: np.ndarray, bbox: BBox, dpi: int, pad: int = 4) -> np.ndarray:
    x1, y1, x2, y2 = to_px(bbox, dpi, img.shape, pad)
    return img[y1:y2, x1:x2]
