"""OpenCV preprocessing variants (syllabus concept 1). Each takes/returns uint8 grayscale.

Which variant helps depends on the scan, so the pipeline records the choice and the OCR result for
each; nothing is applied blindly.
"""

from __future__ import annotations

import cv2
import numpy as np

METHODS = ("none", "otsu", "adaptive", "clahe", "upscale2", "upscale2_otsu", "denoise")


def preprocess(img: np.ndarray, method: str) -> np.ndarray:
    if method == "none":
        return img
    if method == "otsu":
        return cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if method == "adaptive":
        k = max(15, (min(img.shape[:2]) // 2) | 1)
        return cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, k, 10)
    if method == "clahe":
        return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(img)
    if method == "upscale2":
        return cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    if method == "upscale2_otsu":
        return preprocess(preprocess(img, "upscale2"), "otsu")
    if method == "denoise":
        return cv2.fastNlMeansDenoising(img, None, h=12, templateWindowSize=5, searchWindowSize=15)
    raise ValueError(f"unknown preprocessing method {method!r}")
