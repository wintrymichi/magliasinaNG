"""round_domes: a dome of facets is found and made round, a spire and a hipped roof are left alone."""
import math

import numpy as np

import round_domes as rd


def cap(rings, sides=20, c=(50.0, 20.0)):
    """Triangles of rings [(radius, height)] from the rim to the top."""
    a = np.arange(sides) * 2 * math.pi / sides
    P = [np.c_[c[0] + r * np.cos(a), c[1] + r * np.sin(a), np.full(sides, z)] for r, z in rings]
    V = np.concatenate(P)
    T = []
    for k in range(len(rings) - 1):
        for j in range(sides):
            a0, a1, b0, b1 = k * sides + j, k * sides + (j + 1) % sides, (k + 1) * sides + j, (k + 1) * sides + (j + 1) % sides
            T += [(a0, a1, b1), (a0, b1, b0)]
    return V, np.array(T)


def test_dome_with_a_knee_is_found():
    V, T = cap([(3.8, 300.0), (2.9, 302.5), (0.05, 304.9)])
    (x, y, z, R, h, p), = rd.find(V, T, np.ones(len(T), bool))
    assert math.hypot(x - 50, y - 20) < 0.3 and abs(R - 3.8) < 0.4 and abs(z + h - 304.9) < 0.1 and 1.7 < p < 2.4
    assert rd.inside(V, T, (x, y, z, R, h, p)).all()


def test_spires_and_hipped_roofs_stay():
    for rings, sides in (([(3.8, 300.0), (0.05, 305.0)], 20), ([(3.8, 300.0), (2.0, 302.4), (0.05, 305.0)], 20), ([(6.0, 300.0), (0.05, 303.0)], 4)):
        V, T = cap(rings, sides)
        assert not rd.find(V, T, np.ones(len(T), bool))


def test_the_new_dome_is_round_and_faces_outwards():
    V, N, UV, T = rd.build((50.0, 20.0, 300.0, 3.8, 4.9, 1.9))
    assert T.max() < len(V) == len(N) == len(UV) and np.isfinite(N).all()
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = np.linalg.norm(f, axis=1)
    big = a > 1e-3
    assert ((f * N[T].mean(1)).sum(1)[big] > 0).mean() > 0.98
    assert np.allclose(np.linalg.norm(N, axis=1), 1, atol=0.02)
    assert V[:, 2].min() > 299.8 and np.hypot(V[:, 0] - 50, V[:, 1] - 20).max() < 4.0
