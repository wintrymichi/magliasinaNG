"""Humps of a pavement beside a wall (pavements.humps): it keeps to its kerb, but not where a yard begins."""
import numpy as np
import pavements
from scipy.spatial import cKDTree
from test_pavements_own_street import grid


def level(yards=None, kerb=pavements.KERB):
    top = grid(8, 11, 0, 40, lambda x, y: kerb + (0.3 * np.sin(y) if x > 9 else 0.0))
    road = grid(0, 8, 0, 40, lambda x, y: 0.0)
    M, R = pavements.whole(top), pavements.Mesh(road, np.ones(len(road), bool))
    return M, pavements.level_heights(M, *pavements.contacts(M, R), None, True, yards)[0]


def test_a_hump_goes():
    M, z = level()
    assert np.ptp(M.V[:, 2]) > 0.5
    assert np.abs(z - pavements.KERB).max() < 0.13
    even = np.abs(M.V[:, 2] - pavements.KERB) < 0.05
    assert np.allclose(z[even], M.V[even, 2])


def test_a_yard_keeps_its_way_in():
    M, z = level(cKDTree([[11.0, 20.0]]))
    i = np.flatnonzero(np.hypot(M.V[:, 0] - 11, M.V[:, 1] - 20) < 0.1)
    assert len(i) and np.allclose(z[i], M.V[i, 2])


def test_a_walkway_over_the_road_stays():
    M, z = level(kerb=0.33)
    assert np.allclose(z, M.V[:, 2])
