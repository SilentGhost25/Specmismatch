import numpy as np
import pytest

torch = pytest.importorskip("torch")

from specmismatch.ml import autoencoder as A  # noqa: E402
from specmismatch.ml import gan  # noqa: E402
from specmismatch.ml.patches import PATCH_H, PATCH_W  # noqa: E402


def _bars(n, h, w, seed=0):
    rng = np.random.default_rng(seed)
    X = np.full((n, h, w), 255, np.uint8)
    for i in range(n):
        r = rng.integers(8, h - 12); X[i, r:r + 6, 10:w - 10] = 0  # noqa: E702
    return X


def test_dae_reduces_error_and_vae_runs():
    X = _bars(256, A.AE_H, A.AE_W)
    dae = A.train_ae(X, epochs=6, bs=32, verbose=False)
    g = torch.Generator().manual_seed(0)
    deg = (A.corrupt(A.to_t(X[:32]), g).squeeze(1).numpy() * 255).round().astype(np.uint8)
    err_in = np.abs(deg.astype(float) - X[:32]).mean()
    err_out = np.abs(A.reconstruct(dae, deg).astype(float) - X[:32]).mean()
    assert err_out < err_in
    vae = A.train_vae(X, epochs=3, bs=32, verbose=False)
    assert A.reconstruct(vae, X[:4]).shape == (4, A.AE_H, A.AE_W) and A.anomaly_score(vae, X[:4]).shape == (4,)


def test_restorer_keeps_crop_size_and_checkpoint_roundtrip(tmp_path):
    X = _bars(64, A.AE_H, A.AE_W)
    m = A.train_ae(X, epochs=1, bs=32, verbose=False)
    A.save(m, tmp_path / "m.pt", "ae")
    crop = np.full((30, 140), 255, np.uint8)
    assert A.make_restorer(A.load(tmp_path / "m.pt"))(crop).shape == (30, 140)


def test_gan_shapes_and_screening():
    G, D = gan.Generator(), gan.Discriminator()
    s = gan.sample(G.eval(), 8)
    assert s.shape == (8, PATCH_H, PATCH_W) and s.dtype == np.uint8
    assert D(torch.zeros(2, 1, PATCH_H, PATCH_W)).shape == (2, 1)
    blank = np.full((4, PATCH_H, PATCH_W), 255, np.uint8)
    line = blank.copy(); line[:, 14:18, 5:90] = 0  # noqa: E702
    kept, st = gan.screen(np.concatenate([blank, line[:1]]), line[1:] * 0 + 255 - (255 - line[1:]) // 2)
    assert st["after_ink_check"] == 1  # blank patches are rejected
