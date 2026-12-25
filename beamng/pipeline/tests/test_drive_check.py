"""drive_check.look: the faults a car meets on a road, on small made-up roads."""
import numpy as np

import drive_check as d


def quad(x0, x1, y0, y1, z0, z1=None):
    z1 = z0 if z1 is None else z1
    a, b, c, e = [x0, y0, z0], [x1, y0, z0], [x1, y1, z1], [x0, y1, z1]
    return np.array([[a, b, c], [a, c, e]], float)


def upright(x0, x1, y, z0, z1):
    a, b, c, e = [x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]
    return np.array([[a, b, c], [a, c, e]], float)


def faults(T, up, ground=5.0, hole=False):
    S = d.stations([{"nodes": [[0, 0, 10, 6], [0, 60, 10, 6]]}])
    res = d.look(S, T, up, lambda x, y: (np.full(len(x), ground), np.full(len(x), hole)))
    return {k: (float(S[np.flatnonzero(v), 7].min()), float(S[np.flatnonzero(v), 7].max())) for k, v in res.items() if v.any()}


def test_a_good_road():
    T = quad(-4, 4, -1, 61, 10)
    assert faults(T, np.ones(2, bool)) == {}


def test_a_hole_and_a_step():
    T = np.concatenate([quad(-4, 4, -1, 20.1, 10), quad(-4, 4, 25.1, 61, 10.3)])
    f = faults(T, np.ones(4, bool), hole=True)
    assert set(f) == {"void"} and f["void"][0] > 20 and f["void"][1] < 25.2
    T = np.concatenate([quad(-4, 4, -1, 20.1, 10), quad(-4, 4, 20.1, 61, 10.3)])
    assert faults(T, np.ones(4, bool)) == {"step": (20.0, 20.0)}


def test_ground_wall_and_low_deck():
    T = quad(-4, 4, -1, 61, 10)
    assert set(faults(T, np.ones(2, bool), ground=10.3)) == {"ground"}
    W = np.concatenate([T, upright(-4, 4, 30.2, 10, 11)])
    assert faults(W, np.array([1, 1, 0, 0], bool)) == {"wall": (30.0, 30.0)}
    L = np.concatenate([T, quad(-4, 4, 30.2, 33.2, 11.9)])
    assert set(faults(L, np.ones(4, bool))) == {"low"}


def test_narrow():
    T = np.concatenate([quad(-4, 4, -1, 20.1, 10), quad(-1.8, 1.8, 20.1, 61, 10)])
    assert set(faults(T, np.ones(4, bool))) == {"narrow"}


def test_pieces():
    road = lambda *n: {"nodes": [[x, y, 0, 6] for x, y in n]}
    assert d.pieces([road((0, 0), (0, 500), (0, 1000)), road((0.5, 500), (400, 500)), road((900, 0), (900, 100))]) == [1.4, 0.1]
