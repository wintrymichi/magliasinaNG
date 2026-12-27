"""crossings_photo.py and zebra_photo.py: a crossing drawn on asphalt is measured, and the paint of the level follows it."""
import numpy as np
import pytest
import shapely
import crossings_photo as cp
import zebra_photo as zp


def drawn(angle, count, spacing=1.0, at=(0.0, 0.0), width=4.0):
    """A photo window with yellow bars across a road that runs along angle."""
    n = int(round(2 * cp.WINDOW / cp.STEP))
    o = (np.arange(n) + 0.5) * cp.STEP - cp.WINDOW
    X, Y = np.meshgrid(o, -o)
    d = np.array([np.cos(angle), np.sin(angle)])
    s, t = (X - at[0]) * d[0] + (Y - at[1]) * d[1], -(X - at[0]) * d[1] + (Y - at[1]) * d[0]
    im = np.random.default_rng(1).normal(105, 5, (n, n, 1)).repeat(3, 2)
    k = np.abs(t[..., None] - (np.arange(count) - (count - 1) / 2) * spacing).min(-1) < spacing / 4
    im[k & (abs(s) < width / 2)] = (205, 180, 70)
    return im.clip(0, 255).astype(np.uint8), d


@pytest.mark.parametrize("angle,count,at", [(0.0, 7, (0, 0)), (0.7, 6, (0.8, -0.6)), (2.0, 8, (-1.0, 0.5))])
def test_a_drawn_crossing_is_measured(angle, count, at):
    im, d = drawn(angle, count, at=at)
    rows = cp.measure(im, d)
    assert len(rows) == 1 and rows[0]["count"] == count
    P = np.concatenate(cp.bars(rows[0], d))
    assert P[:, :2].mean(0) == pytest.approx(at, abs=0.12)


def test_bare_asphalt_has_no_crossing():
    im, d = drawn(0.3, 7)
    assert not cp.measure(np.random.default_rng(2).normal(105, 6, im.shape).clip(0, 255).astype(np.uint8), d)


def test_the_data_is_whole():
    C = zp.measured()
    assert len(C) > 400
    assert all(r["count"] >= 2 and 0.6 < r["spacing"] < 1.6 for c in C for r in c[3])


def test_outline_holds_the_bars():
    im, d = drawn(0.4, 6)
    B = cp.bars(cp.measure(im, d)[0], d)
    o = zp.outline(B)
    assert all(shapely.covers(o.buffer(0.05), shapely.LineString(np.asarray(b)[:, :2])) for b in B)
