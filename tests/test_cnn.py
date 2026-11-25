import numpy as np
import pytest

torch = pytest.importorskip("torch")

from specmismatch.core.metrics import macro_f1  # noqa: E402
from specmismatch.ml import cnn  # noqa: E402
from specmismatch.ml.patches import CLASSES, PATCH_H, PATCH_W, letterbox, sample_other_boxes  # noqa: E402
from specmismatch.core.schemas import BBox  # noqa: E402


def test_letterbox_shape_and_padding():
    out = letterbox(np.zeros((10, 300), np.uint8))
    assert out.shape == (PATCH_H, PATCH_W) and out[0, 0] == 255 and out[PATCH_H // 2, PATCH_W // 2] == 0


def test_model_shapes_and_softmax():
    m = cnn.RegionCNN()
    p = cnn.predict_proba(m, np.zeros((5, PATCH_H, PATCH_W), np.uint8))
    assert p.shape == (5, len(CLASSES)) and np.allclose(p.sum(1), 1, atol=1e-5)


def test_augment_never_flips():
    g = torch.Generator().manual_seed(0)
    x = torch.zeros(64, 1, PATCH_H, PATCH_W) + 1
    x[:, :, :, :10] = 0  # ink on the LEFT only
    out = cnn.augment(x, g)
    assert out[:, :, :, :30].mean() < out[:, :, :, -30:].mean()  # still on the left
    assert out.min() >= 0 and out.max() <= 1


def test_macro_f1_perfect_and_wrong():
    assert macro_f1([0, 1, 2], [0, 1, 2], 3)["macro_f1"] == 1.0
    assert macro_f1([0, 1], [1, 0], 2)["macro_f1"] == 0.0


def test_other_boxes_avoid_labels():
    import random
    boxes = [BBox(x1=0, y1=0, x2=800, y2=300)]
    for b in sample_other_boxes(boxes, 20, random.Random(0)):
        assert b.y1 >= 300


def test_tiny_training_learns(tmp_path):
    rng = np.random.default_rng(0)
    X = np.full((200, PATCH_H, PATCH_W), 255, np.uint8)
    y = rng.integers(0, 2, 200)
    X[y == 1, 10:20, 10:80] = 0  # class 1 has a dark bar
    model = cnn.train(X, y, X, y, epochs=4, bs=32, verbose=False)
    pred = cnn.predict_proba(model, X).argmax(1)
    assert (pred == y).mean() > 0.9
    cnn.save(model, tmp_path / "m.pt")
    assert np.allclose(cnn.predict_proba(cnn.load(tmp_path / "m.pt"), X[:4]), cnn.predict_proba(model, X[:4]), atol=1e-5)


def test_temperature_scaling_calibrates(tmp_path):
    rng = np.random.default_rng(42)
    X = np.full((100, PATCH_H, PATCH_W), 255, np.uint8)
    y = rng.integers(0, 2, 100)
    X[y == 1, 10:20, 10:80] = 0
    base_model = cnn.train(X, y, X, y, epochs=3, bs=32, verbose=False)

    p_raw = cnn.predict_proba(base_model, X)
    ece_raw = cnn.compute_ece(p_raw, y)
    assert 0.0 <= ece_raw <= 1.0

    calibrated = cnn.ModelWithTemperature(base_model, init_temp=1.5)
    calibrated.fit(X, y)
    temp = float(calibrated.temperature.detach().cpu())
    assert temp > 0.0

    p_cal = cnn.predict_proba(calibrated, X)
    assert p_cal.shape == (100, len(CLASSES))
    assert np.allclose(p_cal.sum(1), 1.0, atol=1e-5)

    save_path = tmp_path / "calibrated_cnn.pt"
    cnn.save(calibrated, save_path)
    loaded = cnn.load(save_path)
    assert hasattr(loaded, "temperature")
    assert np.isclose(loaded.temperature, temp, atol=1e-4)
