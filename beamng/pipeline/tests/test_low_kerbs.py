import numpy as np
import pytest

pytest.importorskip("scipy")
import low_kerbs as lk  # noqa: E402
from road_mesh import TriSurface  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402


def slab(x0, y0, x1, y1, z, step=None):
    """A flat top out of squares; z a number or a function of x."""
    xs = np.linspace(x0, x1, int(round((x1 - x0) / step)) + 1) if step else np.array([x0, x1])
    h = z if callable(z) else lambda x: z
    out = []
    for a, b in zip(xs[:-1], xs[1:]):
        p = [(a, y0, h(a)), (b, y0, h(b)), (b, y1, h(b)), (a, y1, h(a))]
        out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(out, float)


ROAD = slab(-50, -50, 50, 50, 0.0)
SAW = lambda x: 0.25 + 0.12 * (int(round(x)) % 2)


def rebuilt(t):
    of, n, _ = lk.find(t, ROAD)
    assert n == 1
    feet = np.array([[0, 0, -0.4]])
    return lk.kerbs(t, of, n, (cKDTree(feet[:, :2]), feet[:, 2]), TriSurface(ROAD))[0]


def test_only_the_low_ones():
    t = np.concatenate([slab(0, 0, 10, 0.3, 0.3, 1), slab(0, 5, 10, 5.3, 1.4, 1), slab(200, 0, 210, .3, 0.3, 1)])
    of, n, rep = lk.find(t, ROAD)
    assert n == 1 and (of[:20] == 0).all() and (of[20:] == -1).all() and rep["m"] == 21


def test_a_saw_becomes_an_even_stone():
    old = slab(0, 0, 10, 0.3, SAW, 1)
    new = rebuilt(old)
    tops = np.concatenate([p[1] for p in new if p[2][0, 2] > 0.5])
    assert np.ptp(tops[:, 2]) < 0.05 < np.ptp(old[:, :, 2])
    assert {p[0] for p in new} == {0}
    assert sum(len(p[4]) for p in new) < len(old) + 10
    area = sum(lk.flat_area(p[1][p[4]]).sum() for p in new if p[2][0, 2] > 0.5)
    assert area == pytest.approx(3.0, rel=0.02)


def test_a_wide_one_has_stones_round_asphalt_and_faces_outwards():
    new = rebuilt(slab(0, 0, 10, 6, 0.3, 1))
    assert {p[0] for p in new} == {0, 1}
    for _, P, N, _, T in new:
        n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        assert ((n * N[T[:, 0]]).sum(1) > 0).all()
        if abs(N[0, 2]) < 0.5:                                    # a face: away from the middle, down under the road
            assert (((P[:, :2] - [5, 3]) * N[:, :2]).sum(1) > 0).all() and P[:, 2].min() < -0.05


def test_the_gap_to_the_wall_is_closed():
    walk, wall = slab(0, 0, 20, 2, 0.12), slab(0, 2.5, 20, 2.8, 1.5)
    s = lk.fill(walk, wall, np.zeros((0, 3, 3)))
    assert lk.flat_area(s).sum() == pytest.approx(10, rel=0.1) and np.allclose(s[:, :, 2], 0.12)
    far = slab(0, 4, 20, 4.3, 1.5)
    assert not len(lk.fill(walk, far, np.zeros((0, 3, 3))))
    # a yard already lies there
    assert lk.flat_area(lk.fill(walk, wall, slab(-1, 2, 21, 2.5, 0.1))).sum() < 0.1 if len(lk.fill(walk, wall, slab(-1, 2, 21, 2.5, 0.1))) else True


def test_a_gap_between_two_heights_is_no_ramp():
    def quad(x0, x1, y0, y1, z):
        a, b, c, d = [x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]
        return [[a, b, c], [a, c, d]]
    wall = np.array(quad(0, 10, 2.5, 3.0, 2.0), float)
    none = np.zeros((0, 3, 3))
    level = np.array(quad(0, 5, 0, 2, 1.0) + quad(5, 10, 0, 2, 1.0), float)
    step = np.array(quad(0, 5, 0, 2, 1.0) + quad(5, 10, 0, 2, 2.0), float)
    slope = lambda t: max((np.hypot(*np.cross(q[1] - q[0], q[2] - q[0])[:2]) / abs(np.cross(q[1] - q[0], q[2] - q[0])[2]) for q in t), default=0)
    assert lk.flat_area(lk.fill(level, wall, none)).sum() > 4.5
    assert slope(lk.fill(step, wall, none)) <= lk.STEEP


def test_a_bank_of_stone_beside_the_road_stays_a_wall():
    """ti_2_4: the stone slopes under the mountain roads became pavements hanging down the slope."""
    bank = slab(0, 0, 10, 4, 0.0, 1)
    bank[..., 2] = 0.1 - 0.8 * bank[..., 1]
    road = np.concatenate([slab(-50, -50, 50, 0, 0.0)])
    assert lk.find(bank, road)[1] == 0
    bank[..., 2] = 0.1 + 0.05 * bank[..., 1]                      # a raised square at the same place
    assert lk.find(bank, road)[1] == 1
