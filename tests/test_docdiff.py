import contextlib
import io
import sys
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `third_party.docdiff` import without installing it

from specmismatch.restore.docdiff import (  # noqa: E402
    T_STEPS, DocDiffRestorer, build_network, make_schedule, sample_residual,
)


def test_sampler_matches_reference_implementation():
    """Our quiet sampler == the reference GaussianDiffusion x0-branch (random-init weights)."""
    ref = Path("/tmp/research/DocDiff")
    if not ref.exists():
        pytest.skip("reference repo not cloned")
    sys.path.insert(0, str(ref))
    sys.modules.pop("src", None)  # the reference has its own top-level `src` package
    from schedule.diffusionSample import GaussianDiffusion  # type: ignore
    from schedule.schedule import Schedule  # type: ignore

    torch.manual_seed(0)
    net = build_network("cpu")
    cond = torch.rand(1, 3, 128, 128)
    noise = torch.randn(1, 3, 128, 128)
    with torch.no_grad(), contextlib.redirect_stdout(io.StringIO()):
        want = GaussianDiffusion(net.denoiser, T_STEPS, Schedule("linear", T_STEPS))(noise, cond, "True")
        got = sample_residual(net.denoiser, noise, cond)
    assert torch.allclose(want, got, atol=1e-5)


def test_schedule_shapes():
    sg, s1g = make_schedule()
    assert sg.shape == (T_STEPS,) and float(sg[0]) > float(sg[-1])
    assert torch.allclose(sg**2 + s1g**2, torch.ones(T_STEPS), atol=1e-5)


def test_restorer_shape_dtype_determinism(tmp_path):
    torch.manual_seed(0)
    net = build_network("cpu")
    torch.save(net.init_predictor.state_dict(), tmp_path / "init.pth")
    torch.save(net.denoiser.state_dict(), tmp_path / "denoiser.pth")
    img = (np.random.default_rng(0).random((40, 150)) * 255).astype(np.uint8)  # not tile-aligned
    for mode in ("init", "full"):
        r = DocDiffRestorer(tmp_path, device="cpu", mode=mode)
        a, b = r.restore(img, seed=1), r.restore(img, seed=1)
        assert a.shape == img.shape and a.dtype == np.uint8 and np.array_equal(a, b)
