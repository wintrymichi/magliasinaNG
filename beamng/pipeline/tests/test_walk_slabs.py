"""walk_slabs.py and street_order.py: rows along the kerb that meet in a mitre, nothing lost or doubled, kerbs that are no lines, whole crossings."""
import numpy as np

import kerb_textures as kt
import street_order as so
import walk_slabs as ws
from road_mesh import TriSurface


def sheet(x0, x1, y0, y1, z=0.0, step=1.0):
    out = []
    for a in np.arange(x0, x1, step):
        for b in np.arange(y0, y1, step):
            c, d = min(a + step, x1), min(b + step, y1)
            p = [(a, b, z), (c, b, z), (c, d, z), (a, d, z)]
            out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(out, float)


def m2(T):
    return ws.area2(T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3)) / 2


def corner():
    """A square of 12 m of pavement with a kerb along its south and its west side."""
    T = sheet(0, 12, 0, 12)
    N = np.broadcast_to([0, 0, 1.0], T.shape).copy()
    return ws.lay(T, N, np.zeros(len(T), int), np.array([[0.0, 0], [0, 12]]), np.array([[12.0, 0], [0, 0]]), np.zeros(2, int))


def test_two_legs_meet_in_a_mitre_and_nothing_is_lost():
    T, N, U, _, n = corner()
    assert n == 2
    assert np.isclose(m2(T).sum(), 144) and (m2(T) > 0).all()
    assert np.allclose(N, [0, 0, 1])
    # the rows run along the nearest kerb: across counts from it
    south = np.isclose(U[:, :, 0] * kt.WALK_M, T[:, :, 1]).all(1)
    west = np.isclose(U[:, :, 0] * kt.WALK_M, T[:, :, 0]).all(1)
    assert (south | west).all()
    side = T[:, :, 1] - T[:, :, 0]
    assert (side[south & ~west] < 1e-3).all() and (side[west & ~south] > -1e-3).all()


def test_the_cut_edges_fit_together():
    T, *_ = corner()
    E, _ = ws.rim(ws.weld(T.reshape(-1, 3))[0].reshape(-1, 3), 3 * len(T))
    P = ws.weld(T.reshape(-1, 3))[1]
    ends = P[E].reshape(-1, 3)
    on = np.isclose(ends[:, :2], 0, atol=1e-3).any(1) | np.isclose(ends[:, :2], 12, atol=1e-3).any(1)
    assert on.all()                                    # open edges only round the square


def test_a_short_leg_gives_way():
    T = sheet(0, 20, 0, 3)
    N = np.broadcast_to([0, 0, 1.0], T.shape).copy()
    A, B = np.array([[0.0, 0], [20, 0]]), np.array([[20.0, 0], [20, 0.5]])
    _, _, _, _, n = ws.lay(T, N, np.zeros(len(T), int), A, B, np.zeros(2, int))
    assert n == 1


def test_straight_runs_of_a_bent_kerb():
    a = np.radians(np.linspace(0, 90, 19))
    Q = np.concatenate([np.c_[np.linspace(0, 20, 21), np.zeros(21)], np.c_[20 + 5 * np.sin(a), 5 - 5 * np.cos(a)][1:], np.c_[np.full(20, 25.0), np.linspace(6, 25, 20)]])
    ln = [float(np.hypot(*(Q[b] - Q[a]))) for a, b in ws.straight(Q)]
    assert sum(v > 15 for v in ln) == 2


def line(x0, x1, y, w=0.15):
    return sheet(x0, x1, y - w / 2, y + w / 2, 0.01, 2.0)


def test_a_line_along_the_kerb_goes_and_a_line_in_the_road_stays():
    stones = sheet(0, 40, -0.16, 0, 0.12)
    W = np.concatenate([line(0, 30, 0.3), line(0, 30, 1.2), line(0, 30, 3.5)])
    gone, metres = so.kerb_lines(W, stones)
    y = W.mean(1)[:, 1]
    assert (gone == (y < 0.6)).all() and 28 < metres < 32


def test_an_arrow_beside_the_kerb_stays():
    stones = sheet(0, 40, -0.16, 0, 0.12)
    shaft = line(0, 3, 0.35)
    head = np.array([[[3, 0.35 - 0.075, 0.01], [3.9, 0.35, 0.01], [3, 0.35 + 0.075, 0.01]], [[3, 0.35 + 0.075, 0.01], [3.9, 0.35, 0.01], [3, 0.8, 0.01]],
                     [[3, 0.35 - 0.075, 0.01], [3, 0.05, 0.01], [3.9, 0.35, 0.01]]])
    assert not so.kerb_lines(np.concatenate([shaft, head]), stones)[0].any()


def test_a_kerb_of_a_bridge_above_is_none():
    assert not so.kerb_lines(line(0, 30, 0.3), sheet(0, 40, -0.16, 0, 1.5))[0].any()


def test_a_line_that_leaves_the_kerb_loses_only_the_part_along_it():
    stones = sheet(0, 30, -0.16, 0, 0.12)
    W = line(0, 60, 0.3)
    gone, metres = so.kerb_lines(W, stones)
    x = W.mean(1)[:, 0]
    assert gone[x < 28].all() and not gone[x > 33].any() and 28 < metres < 33


def crossing(ys):
    return np.concatenate([sheet(0, 3, y - 0.25, y + 0.25, 0.01, 3.0) for y in ys])


def test_half_a_crossing_goes_on_to_the_other_kerb():
    on = TriSurface(sheet(-20, 20, 0, 8, 0.0, 2.0))
    stones = np.concatenate([sheet(-20, 20, -0.16, 0, 0.12), sheet(-20, 20, 8, 8.16, 0.12)])
    got = so.whole_crossings(crossing([0.6, 1.6, 2.6]), on, so.stone_points(stones))
    assert len(got) == 1
    y = sorted(float((a[1] + b[1]) / 2) for a, b in got[0]["bars"])
    assert np.allclose(y, [3.6, 4.6, 5.6, 6.6, 7.6], atol=0.05)
    assert not so.whole_crossings(crossing(np.arange(0.6, 8, 1.0)), on, so.stone_points(stones))      # a whole one stays


def test_a_crossing_that_reaches_no_kerb_stays():
    on = TriSurface(sheet(-20, 20, 0, 40, 0.0, 2.0))
    stones = sheet(-20, 20, -0.16, 0, 0.12)
    assert not so.whole_crossings(crossing([0.6, 1.6, 2.6]), on, so.stone_points(stones))


def test_a_fence_in_the_way_goes_to_the_back_edge():
    walk = sheet(0, 40, 0, 3)
    kerb, back = (so.cKDTree(np.c_[np.linspace(0, 40, 200), np.full(200, y)]) for y in (0.0, 2.92))
    at = lambda y: np.c_[np.linspace(1, 39, 77), np.full(77, y), np.zeros(77)]
    v = so.fence_shift(at(1.3), walk, kerb, back)
    assert np.allclose(v[:, 1], 1.62, atol=0.02) and np.abs(v[:, 0]).max() < 0.2
    assert not so.fence_shift(at(2.8), walk, kerb, back).any()          # at the back edge already
    assert not so.fence_shift(at(0.2), walk, kerb, back).any()          # a railing at the kerb


def test_a_gap_between_a_square_and_the_slabs_is_paved():
    class Shape:
        group = ws.SQUARES

    class Level:
        shapes = [Shape()]

        def tris(self, s, keep):
            return [("mp_piazza_x", sheet(0, 10, 3, 9))]
    T, N = ws.fills(Level(), sheet(0, 10, 0, 2), np.concatenate([sheet(0, 10, 2, 3), sheet(0, 10, 9, 20)]))
    assert 9.5 < m2(T).sum() < 11 and T[:, :, 1].max() < 3.1 and np.allclose(T[:, :, 2], ws.LIFT)
    assert not len(ws.fills(Level(), sheet(0, 10, -9, -6), sheet(0, 10, -6, 3))[0])            # too wide
