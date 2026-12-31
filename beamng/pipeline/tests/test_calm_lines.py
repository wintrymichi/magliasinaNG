"""Walls whose top goes on calmly, pavements without fins, yards with a line for an edge (calm_lines.py)."""
import numpy as np
import pytest

import calm_lines as cl


def ring(n=60, thick=0.4):
    x = np.linspace(0, 30, n)
    return np.r_[np.c_[x, 0 * x], np.c_[x[::-1], 0 * x + thick]]


def calm(top, foot, least=None):
    xy = ring()
    z, f = (np.array([g(x) for x in xy[:, 0]]) for g in (top, foot))
    k = np.full(len(z), -np.inf) if least is None else np.array([least(x) for x in xy[:, 0]])
    return xy[:, 0], z, cl.calm_ring(xy, z, f, k)


def test_a_wave_goes():
    x, z, y = calm(lambda x: 2 + 4 * np.exp(-((x - 15) / 2) ** 2), lambda x: 0)
    assert y.max() < 2.4 and (y <= z + 1e-9).all()
    assert abs(y[0] - 2) < 0.05


def test_a_wall_that_climbs_up_a_house_becomes_a_wedge():
    x, z, y = calm(lambda x: 2 + 6 / (1 + np.exp(-(x - 15) * 2)), lambda x: 0)
    assert np.diff(y[:60]).max() <= cl.RISE * 30 / 59 + 0.08


def test_a_wall_on_a_steep_road_keeps_its_height():
    x, z, y = calm(lambda x: 2 + 0.6 * x, lambda x: 0.6 * x)
    assert np.abs(y - z)[(x > 2) & (x < 28)].max() < cl.SEEN


def test_a_wall_goes_no_lower_than_what_it_holds():
    x, z, y = calm(lambda x: 2 + 4 * (abs(x - 15) < 3), lambda x: 0, lambda x: 5.5 if abs(x - 15) < 2 else -np.inf)
    assert y[abs(x - 15) < 1.9].min() > 5.4


def test_a_second_run_changes_nothing():
    x, z, y = calm(lambda x: 2 + 4 * np.exp(-((x - 15) / 2) ** 2), lambda x: 0)
    again = cl.calm_ring(ring(), y, 0 * y, np.full(len(y), -np.inf))
    assert (y - again).max() < cl.SEEN


def test_envelope_goes_round_the_ring():
    y = cl.envelope(np.array([0, 9, 9, 9, 9, 9.0]), np.ones(6))
    assert y.tolist() == [0, 1, 2, 3, 2, 1]
    assert cl.envelope(-np.array([0, 9, 9, 9, 9, 9.0]), np.ones(6), low=False).tolist() == [0, -1, -2, -3, -2, -1]


def flat(m=24):
    return np.zeros((m + 1, m + 1)) + 10.0


def test_the_ground_comes_up_to_a_hanging_edge():
    lo, hi, none = np.zeros(2), np.full(2, 36.0), (np.zeros(0, int), np.zeros(0))
    a, b = np.array([[6.0, 18.2, 10.9]]), np.array([[30.0, 18.2, 10.9]])
    H = flat()
    cl.at_edges(H, a, b, none, lo, hi, 1.5)
    q = np.linspace(8, 28, 30)
    g = cl.cg.ground(H, cl.cg.corners(q / 1.5, np.full(30, 18.2 / 1.5)))
    assert (np.abs(g - 10.9) < 0.12).all()
    H = flat()
    cl.at_edges(H, a + [0, 0, 5], b + [0, 0, 5], none, lo, hi, 1.5)
    assert np.allclose(H, 10)                                    # a real drop


@pytest.mark.parametrize("wall", [False, True])
def test_the_ground_does_not_climb_a_front(wall):
    H = flat()
    H[:, :12] = 14                                               # under the house (x < 16.5) and up to its front
    H[:, 12] = 13
    y = np.arange(9, 27, 0.5)
    W = np.c_[0 * y + 16.6, y], np.tile([1.0, 0], (len(y), 1)), 0 * y + 9, 0 * y + 25
    n = 24 * cl.cg.SUB
    c, r = np.meshgrid(np.arange(48, 52), np.arange(n))
    tops = ((r * n + c).ravel(), np.full(c.size, 14.0)) if wall else None
    Q, L, P = cl.fronts(H, W, tops, 0.0, 0.0, 1.5)
    assert (len(P) == 0) if wall else (len(P) == len(y) and L.max() < 10.5)


@pytest.mark.parametrize("f", [np.min, np.max, np.mean, np.median])
def test_slide_is_the_plain_window(f):
    r = np.random.default_rng(1)
    z = r.random(50)
    s = np.r_[0, np.cumsum(r.random(49) + 0.05)]
    a, b = cl.window(s, s[-1] + 0.4, 2.7)
    Z = np.tile(z, 3)
    assert np.allclose(cl.slide(z, a, b, f), [f(Z[i:j]) for i, j in zip(a, b)])


def test_ground_that_comes_up_stays_under_the_paving_beside_it():
    lo, hi = np.zeros(2), np.full(2, 36.0)
    a, b = np.array([[6.0, 18.2, 11.2]]), np.array([[30.0, 18.2, 11.2]])
    n = int(36 / cl.cg.STEP)
    v, u = np.mgrid[0:n, 0:n]
    k = np.abs((v + 0.5) * cl.cg.STEP - 17.0) < 0.6               # a road 1 m off, at the height of the ground
    cell = (v * n + u)[k]
    H = flat()
    cl.at_edges(H, a, b, (cell, np.full(len(cell), 10.06)), lo, hi, 1.5)
    g = cl.cg.ground(H, cl.cg.corners((u[k] + 0.5) / cl.cg.SUB, (v[k] + 0.5) / cl.cg.SUB))
    assert g.max() < 10.06
