"""OCR engines behind one interface. Each reads ONE known crop and returns text + confidence.

Tesseract (Apache-2.0) is the default; RapidOCR (Apache-2.0, ONNX, no torch/TF) is the optional
comparison. Heavier engines (docTR, PaddleOCR) can be added behind the same `read` method.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import cv2
import numpy as np

from .preprocess import preprocess


def laplacian_variance(img: np.ndarray) -> float:
    """Compute blur measure using the variance of the Laplacian.
    Lower values indicate higher blur. Below 100 is typically degraded.
    """
    if img.size == 0:
        return 0.0
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


@dataclass
class OcrResult:
    text: str
    conf: float | None  # 0..1, None if the engine gives none


class TesseractEngine:
    def __init__(self, psm: int = 7, method: str = "none", use_whitelist: bool = True,
                 pad: int = 10) -> None:
        self.psm, self.method, self.use_whitelist, self.pad = psm, method, use_whitelist, pad
        self.name = f"tesseract-psm{psm}-{method}{'-wl' if use_whitelist else ''}"

    def read(self, crop: np.ndarray, whitelist: str | None = None, check_rotations: bool = False) -> OcrResult:
        import pytesseract

        if crop.size == 0:
            return OcrResult("", None)

        # If vertical text line (e.g. 90-deg rotated dimension on framing plan), rotate horizontal
        h, w = crop.shape[:2]
        if h > 1.25 * w:
            crop = cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE)

        img = cv2.copyMakeBorder(preprocess(crop, self.method), self.pad, self.pad, self.pad,
                                 self.pad, cv2.BORDER_CONSTANT, value=255)
        cfg = f"--psm {self.psm}"
        if self.use_whitelist and whitelist:
            cfg += f" -c tessedit_char_whitelist={whitelist.replace(' ', '')}"
        d = pytesseract.image_to_data(img, config=cfg, output_type=pytesseract.Output.DICT)
        words = [(t, float(c)) for t, c in zip(d["text"], d["conf"]) if t.strip() and float(c) >= 0]
        if not words:
            return OcrResult("", None)
        return OcrResult(" ".join(t for t, _ in words), sum(c for _, c in words) / len(words) / 100)


def _canon(text: str) -> str:
    return "".join(ch for ch in text.lower().replace("×", "x") if ch in "0123456789.xr")


class EnsembleEngine:
    """Primary engine reads; a verifier re-reads the classes where a wrong digit matters most.

    If the two disagree, the primary text is kept but its confidence is capped, so any finding that
    relies on it is shown as low-confidence for human verification. Disagreement is a flag, never a
    correction: the verifier's text is not used.
    """

    def __init__(self, primary, verifier, verify_classes: tuple[str, ...] = ("dimension", "revision"),
                 cap: float = 0.3) -> None:
        self.primary, self.verifier, self.cap = primary, verifier, cap
        self.verify_classes = verify_classes
        self.name = f"{primary.name}+verify({verifier.name})"
        self.disagreements = 0

    def read(self, crop: np.ndarray, whitelist: str | None = None, cls: str | None = None) -> OcrResult:
        res = self.primary.read(crop, whitelist)
        if cls not in self.verify_classes:
            return res
        other = self.verifier.read(crop, whitelist)
        if _canon(other.text) != _canon(res.text):
            self.disagreements += 1
            return OcrResult(res.text, min(res.conf if res.conf is not None else 1.0, self.cap))
        return res


class RapidEngine:
    """RapidOCR in recognition-only mode (the crop is already one text line)."""

    name = "rapidocr-rec"

    def __init__(self, pad: int = 10) -> None:
        try:
            from rapidocr import RapidOCR
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR

        self._ocr, self.pad = RapidOCR(), pad

    def read(self, crop: np.ndarray, whitelist: str | None = None, check_rotations: bool = False) -> OcrResult:
        if crop.size == 0:
            return OcrResult("", None)

        def _recognize(im: np.ndarray) -> OcrResult:
            img = cv2.copyMakeBorder(im, self.pad, self.pad, self.pad, self.pad, cv2.BORDER_CONSTANT,
                                     value=255)
            res = self._ocr(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False,
                            use_rec=True)
            txts, scores = [], []
            if isinstance(res, tuple):
                items = res[0] or []
                for item in items:
                    if item and len(item) >= 2:
                        txts.append(str(item[0]))
                        scores.append(float(item[1]))
            elif hasattr(res, "txts"):
                txts = list(res.txts or [])
                scores = list(res.scores or [])
            if not txts:
                return OcrResult("", None)
            return OcrResult(" ".join(txts), float(np.mean(scores)) if scores else None)

        h, w = crop.shape[:2]
        if h > 1.25 * w or check_rotations:
            r0 = _recognize(crop)
            r90 = _recognize(cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE))
            r270 = _recognize(cv2.rotate(crop, cv2.ROTATE_90_COUNTERCLOCKWISE))

            def _score(r: OcrResult) -> float:
                sc = r.conf or 0.0
                if re.search(r"\d+\s*[xX×]\s*\d+", r.text):
                    sc += 2.0
                elif any(ch.isdigit() for ch in r.text):
                    sc += 1.0
                return sc

            return max([r0, r90, r270], key=_score)

        return _recognize(crop)
