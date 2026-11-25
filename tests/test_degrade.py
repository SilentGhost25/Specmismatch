import numpy as np
import pytest

pytest.importorskip("cv2")

from specmismatch.core.schemas import BBox  # noqa: E402
from specmismatch.render.degrade import KINDS, SEVERITIES, degrade, transform_bbox  # noqa: E402


def _page():
    img = np.full((400, 600), 255, np.uint8)
    img[100:120, 200:400] = 0
    return img


@pytest.mark.parametrize("kind", KINDS)
def test_deterministic_and_shape_preserved(kind):
    a, ma = degrade(_page(), kind, 2, seed=5)
    b, mb = degrade(_page(), kind, 2, seed=5)
    assert a.shape == (400, 600) and a.dtype == np.uint8
    assert np.array_equal(a, b) and np.array_equal(ma, mb)


@pytest.mark.parametrize("kind", [k for k in KINDS if k != "skew"])
def test_severity_increases_damage(kind):
    img = _page()
    err = [float(np.abs(degrade(img, kind, s, 0)[0].astype(float) - img).mean()) for s in SEVERITIES]
    assert err[0] < err[1] < err[2]


def test_only_skew_moves_geometry():
    for k in KINDS:
        _, m = degrade(_page(), k, 3, 0)
        assert (not np.allclose(m, [[1, 0, 0], [0, 1, 0]])) == (k == "skew")


def test_skew_box_follows_the_ink():
    img = _page()
    out, m = degrade(img, "skew", 3, 0)
    dpi = 72  # 1 pixel == 1 point
    box = transform_bbox(BBox(x1=200, y1=100, x2=400, y2=120), m, dpi)
    ys, xs = np.nonzero(out < 128)
    assert box.x1 - 3 <= xs.min() and xs.max() <= box.x2 + 3
    assert box.y1 - 3 <= ys.min() and ys.max() <= box.y2 + 3


def test_bad_args():
    with pytest.raises(ValueError):
        degrade(_page(), "nope", 1)
    with pytest.raises(ValueError):
        degrade(_page(), "blur", 4)
