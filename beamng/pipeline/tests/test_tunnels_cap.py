"""tunnels.cap: the hillside over a tube does not end in the air over its shell (Biaschina, ti_0_6)."""
from types import SimpleNamespace
import numpy as np
import pytest
import tunnels

COLOUR = np.array([0.5, 0.4, 0.3, 1.0])


def ground(h):
    return SimpleNamespace(x0=0.0, y0=0.0, sq=1.5, h=h)


def tube():
    """A tube along y = 30 ... 60 at x = 30, floor at 10, shell 3.5 m to each side and up to 15.5."""
    tb = tunnels.Tube.__new__(tunnels.Tube)
    y = np.arange(30.0, 61.0, 2.0)
    P = np.column_stack([np.full(len(y), 30.0), y, np.full(len(y), 10.0)])
    vars(tb).update(P=P, T=np.tile([0.0, 1.0], (len(y), 1)), N=np.tile([-1.0, 0.0], (len(y), 1)), s=y - 30.0, wall=2.0, crown=5.0,
                    shell=0.5, hw_out=3.5, power=2.0, floor=np.full(len(y), 10.0), grow=0.0)
    tb.back = lambda i, n: n
    tb.arch = lambda t: np.sqrt(np.clip(1 - np.asarray(t) ** 2, 0, 1))
    return tb


def slope():
    """Ground at 14.6 over the middle of the tube, 0.6 m up per metre to the east."""
    return np.tile(14.6 + 0.6 * (np.arange(60) * 1.5 - 30.0), (60, 1))


def heights(T, x, y):
    """Highest face of T over the points (nan: none)."""
    out = np.full(len(x), np.nan)
    for a, b, c in T:
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d
        v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
        k = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        out[k] = np.fmax(out[k], a[2] + u[k] * (b[2] - a[2]) + v[k] * (c[2] - a[2]))
    return out


def squares():
    return (a.ravel() for a in np.mgrid[18:30, 16:24])      # y 27 ... 45, x 24 ... 36: over the portal at y = 30


def test_ground_over_the_shell_is_closed_in_a_zone(monkeypatch):
    monkeypatch.setattr(tunnels, "ZONE", {"name": "x"})
    tb, h = tube(), slope()
    T, C = tunnels.cap(tb, ground(h), *squares(), lambda r, c: COLOUR)
    assert len(T) == len(C)
    x, y = (a.ravel() for a in np.meshgrid(np.arange(26.6, 33.4, 0.13), np.arange(31.1, 44.0, 0.77)))
    top, g = 10.0 + tb.extrados(x - 30.0), 14.6 + 0.6 * (x - 30.0)
    z = heights(T, x, y)
    high = g > top
    assert high.any() and (~high).any()
    assert np.isfinite(z[high]).all() and z[high] == pytest.approx(g[high], abs=0.35)
    seen = np.isfinite(z)
    assert (z[seen] > top[seen] - 0.15).all()                # nothing hangs into the tube
    assert np.isnan(z[(g < top - 0.6) & (np.abs(x - 30.0) < 3.0)]).all()


def test_the_face_of_the_portal_stays_open(monkeypatch):
    monkeypatch.setattr(tunnels, "ZONE", {"name": "x"})
    h = slope()
    h[:20] = 10.0                                           # the way out, up to the face
    T, _ = tunnels.cap(tube(), ground(h), *squares(), lambda r, c: COLOUR)
    mid = T.mean(1)
    front = (mid[:, 1] < 30.0) & (np.abs(mid[:, 0] - 30.0) < 3.0)
    assert front.any() and T[front][:, :, 2].max() <= h[20].max() and T[front & (mid[:, 1] < 28.4)][:, :, 2].max() < 10.01


def test_the_malcantone_keeps_its_caps(monkeypatch):
    monkeypatch.setattr(tunnels, "ZONE", None)
    T, _ = tunnels.cap(tube(), ground(slope()), *squares(), lambda r, c: COLOUR)
    mid = T.mean(1)
    assert not ((np.abs(mid[:, 0] - 30.0) < 3.0) & (mid[:, 1] > 30.2)).any()
