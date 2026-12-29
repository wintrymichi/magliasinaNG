"""lugano_corsie.py: the cuts take what lies in the ring and leave the rest whole, the ramp's new edge stays on the old deck."""
import json
import os

import numpy as np

import area
import config
import lugano_corsie as lc
import zone_steps

HERE = os.path.dirname(os.path.abspath(lc.__file__))


def size(t):
    return np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) / 2


def test_the_rings_are_convex_and_counterclockwise():
    for place in lc.PLACES:
        for r in place().rings:
            a = np.roll(r, -1, 0) - r
            b = np.roll(a, -1, 0)
            assert (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] > 0).all(), place.NAME


def test_a_split_loses_nothing():
    ring = np.array([(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)])
    for t in ([(-1, 1, 0), (3, 1, 0), (1, 5, 1)], [(-1, 1, 0), (3, 1, 0), (3, 1, 2)], [(5, 5, 0), (6, 5, 0), (5, 6, 0)], [(0.5, 0.5, 0), (1, 0.5, 0), (1, 1, 0)]):
        t = np.array(t, float)
        out, into = lc.split(t, ring)
        assert abs(sum(size(w @ t) for w in out + into) - size(t)) < 1e-6
        for w in into:
            assert ((w @ t)[:, :2] > -1e-3).all() and ((w @ t)[:, :2] < 2.001).all()


def test_the_wall_goes_and_the_cut_is_closed():
    p = lc.StubNorth()
    a, b = np.array(p.A) - 2 * p.t, np.array(p.B)
    W = np.array([(*a, 364.0), (*b, 364.0), (*b, 365.6), (*a, 365.6)])
    T, n = np.array([(0, 1, 2), (0, 2, 3)]), np.tile([*p.n, 0.0], (4, 1))
    _, _, keep, new = p.change(W, T, ["mp_wall_stone"] * 2, True, n, np.zeros((4, 2)))
    assert not keep.any()
    assert ((new.P[:, :2] - p.A) @ p.t).max() < 1e-3                                # nothing left beyond the edge of the road
    assert abs(p.gone - 1.6 * np.hypot(*(b - p.A))) < 0.05
    W2 = new.P.reshape(-1, 3)
    assert lc.StubNorth().change(W2, np.arange(len(W2)).reshape(-1, 3), ["mp_wall_stone"] * (len(W2) // 3), True, np.tile([1.0, 0, 0], (len(W2), 1)),
                                 np.zeros((len(W2), 2))) is None                    # a second run finds nothing


def test_the_parapet_of_the_ramp_begins_low_and_has_no_gap():
    p = lc.Ramp()
    S = p.stations()
    at = np.array([s[0] for s in S])
    assert np.hypot(*np.diff(at, axis=0).T).max() < 1.3
    assert np.abs(at[-1] - p.EDGE[-1, :2]).max() < 1e-6                              # ends on the old edge
    z = np.array([s[2] for s in S])
    assert (np.diff(z) > 0).all() and abs(z[0] - p.EDGE[0, 2]) < 0.25
    top = [f[1][:, 2] if isinstance(f[1], np.ndarray) else np.array(f[1])[:, 2] for f in p.faces() if f[0] == lc.PARAPET]
    assert max(t.max() for t in top) <= z[-1] + lc.HIGH + 1e-6


def test_the_line_of_the_ramp_moves_away_from_the_new_edge_only():
    p = lc.Ramp()
    far = np.array([(5600.0, 0.0, 302.0, 11.0), (5610.0, 0.0, 302.0, 11.0)])
    assert (p.lane(far) == far).all()


def test_only_in_the_zone_of_lugano(monkeypatch):
    for name, n in (("ti_1_0", True), ("ti_1_3", False)):
        z = json.load(open(os.path.join(HERE, "..", "ticino", "zones", "ti", name + ".json"), encoding="utf-8"))
        monkeypatch.setattr(config, "ZONE", z)
        monkeypatch.setattr(area, "ZONE", z)
        assert (lc.LEVEL == name) == n
    monkeypatch.setattr(config, "ZONE", None)
    assert zone_steps.skip("lugano_corsie")
