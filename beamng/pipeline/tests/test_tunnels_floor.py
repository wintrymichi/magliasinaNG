"""tunnels.clear_floor: no grass on the asphalt at the mouth of a tube (Taverne, ti_1_1)."""
from types import SimpleNamespace
import numpy as np
import pytest
import tunnels


def ground(h):
    n = len(h)
    return SimpleNamespace(x0=0.0, y0=0.0, z0=0.0, sq=1.5, maxh=100.0, n=n, h=h.copy(), q=np.zeros((n, n), np.uint16))


def tube(kind="road"):
    tb = tunnels.Tube.__new__(tunnels.Tube)
    y = np.arange(30.0, 61.0, 2.0)
    P = np.column_stack([np.full(len(y), 30.0), y, np.full(len(y), 10.0)])
    vars(tb).update(kind=kind, P=P, T=np.tile([0.0, 1.0], (len(y), 1)), N=np.tile([-1.0, 0.0], (len(y), 1)), s=y - 30.0, cw=6.0,
                    floor=np.full(len(y), 10.0), live=[True, False], ahead=[np.full(14, 10.0), None], half=np.full(len(y), 3.0))
    tb.back = lambda i, n: n
    return tb


def test_ground_a_little_over_the_road_goes_under_it():
    h = np.full((60, 60), 10.1)
    h[:, 20] = 10.05
    h[16, 20] = 11.5                    # in the lane, 6 m in front of the portal
    h[24, 20] = 17.0                    # the hill over the tube
    ter = ground(h)
    assert tunnels.clear_floor(tube(), ter) > 0
    y = np.arange(60) * 1.5
    out = (y >= 30.0 - 13.0) & (y <= 60.0)
    lane = ter.h[:, 19:22][out]
    assert (lane[lane < 17.0] <= 10.0 - tunnels.SINK + 1e-9).all() and ter.h[24, 20] == 17.0
    assert (ter.h[y < 16.0] >= 10.05).all() and (ter.h[y > 62.0] >= 10.05).all()       # beyond the way out, behind the closed end
    assert (ter.h[:, :16] == 10.1).all()
    assert ter.q[25, 20] / 65535 * 100 == pytest.approx(9.9, abs=0.01)


def test_a_railway_keeps_its_ballast():
    ter = ground(np.full((60, 60), 10.1))
    assert tunnels.clear_floor(tube("rail"), ter) == 0


def test_no_lawn_and_no_coarse_ground_under_the_floor(monkeypatch):
    monkeypatch.setattr(tunnels, "ZONE", {"name": "test"})
    ter = ground(np.full((60, 60), 10.05))
    tb = tunnels.Tube("road", {"OBJEKTART": "6m Strasse"}, [[30, 30, 10.0], [30, 60, 10]])
    tb.live = [False, False]
    ter.sample = lambda x, y: np.full(np.shape(x), 9.9)
    ter.layers = ["Grass", "Asphalt"]
    ter.lay = np.zeros(ter.h.shape, np.uint8)
    tunnels.clear_floor(tb, ter)
    assert (ter.lay == 1).any() and (ter.lay == 0).any()
    R, C = tunnels.holes(tb, ter)
    s, n, _ = tb.local(np.column_stack([ter.x0 + (C + 0.5) * ter.sq, ter.y0 + (R + 0.5) * ter.sq]))
    assert len(R) and np.abs(n).max() < tb.hw and s.min() > tb.s[0] and s.max() < tb.s[-1]
