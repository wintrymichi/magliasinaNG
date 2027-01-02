"""lawn_kerbs.py: the raster of the roofs counts like the list it stands for, and only faces far from every asked place are left out."""
import lawn_kerbs as k
import numpy as np
import pytest


def test_the_roofs_within_50_m():
    rng = np.random.default_rng(4)
    roofs, area, p = rng.uniform(0, 400, (4000, 2)), rng.uniform(1, 9, 4000), rng.uniform(0, 400, (50, 2))
    true = np.array([area[np.hypot(*(roofs - q).T) <= 50].sum() for q in p])
    assert np.allclose(k.built_up(roofs, area, p), true, rtol=0.25, atol=150)
    assert (k.built_up(roofs, area, np.array([[1000.0, 1000.0]])) < 1).all()


def test_only_far_faces_are_left_out():
    small = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
    t = np.stack([small, small + [30, 0, 0], small + [500, 0, 0], small * 400])
    got = k.near_places(t, np.array([[5.0, 5.0]]))
    assert len(got) == 3 and not (got == t[2]).all((1, 2)).any()


class Ground:
    """Flat, 0.1 m under the road, squares of 1 m."""
    x0 = y0 = z0 = 0.0
    sq, n, maxh = 1.0, 60, 100.0

    def __init__(self):
        self.q = np.full((60, 60), round(9.9 / 100 * 65535), np.uint16)
    at = k.Terrain.at


@pytest.mark.parametrize("turn", [0, 7, 20, 45, 80, 200])
def test_no_grass_over_the_road_in_front_of_the_stone(turn):
    a = np.radians(turn)
    along, out = np.array([np.cos(a), np.sin(a)]), np.array([np.sin(a), -np.cos(a)])          # the lawn is at the right
    line = np.c_[[30.3, 30.4] + np.linspace(-20, 20, 60)[:, None] * along, np.full(60, 10.0)]
    ter = Ground()
    q, n = k.raise_ground(ter, [line], np.zeros((0, 3, 3)))
    assert n > 30 and (ter.q == Ground().q).all()
    ter.q = q
    p = line[5:-5, :2]
    for e in (0.02, 0.1, 0.25, 0.4, 0.7):
        assert (ter.at(*(p - out * e).T) < 10.0).all()
    assert np.median(ter.at(*(p + out * (k.WIDE + 0.05)).T)) > 9.93          # and the lawn comes up to the stone
