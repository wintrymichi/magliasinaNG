"""lawn_kerbs.py: the raster of the roofs counts like the list it stands for, and only faces far from every asked place are left out."""
import lawn_kerbs as k
import numpy as np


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
