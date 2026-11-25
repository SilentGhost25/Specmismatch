import cv2
import numpy as np
import pytest

from specmismatch.ocr import RapidEngine, TesseractEngine, laplacian_variance, OcrResult


def test_laplacian_variance_detects_blur():
    sharp = np.zeros((100, 100), dtype=np.uint8)
    sharp[::2, ::2] = 255  # checkerboard pattern (high frequency edges)
    blur = cv2.GaussianBlur(sharp, (15, 15), 5.0)

    var_sharp = laplacian_variance(sharp)
    var_blur = laplacian_variance(blur)

    assert var_sharp > var_blur
    assert var_sharp / var_blur > 50.0


def test_rapidocr_reads_vertical_rotated_crop():
    horiz = np.full((32, 120), 255, dtype=np.uint8)
    cv2.putText(horiz, "500x250", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    # Rotate 90 degrees clockwise (height > width)
    vert = cv2.rotate(horiz, cv2.ROTATE_90_CLOCKWISE)
    assert vert.shape[0] > vert.shape[1]

    engine = RapidEngine()
    res = engine.read(vert, check_rotations=True)
    assert "500" in res.text and "250" in res.text
    assert res.conf is not None and res.conf > 0.5
