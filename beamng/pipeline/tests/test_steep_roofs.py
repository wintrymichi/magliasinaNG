"""Steep gables that trees gave to small buildings (steep_roofs.py)."""
import numpy as np
import pytest
import shapely
import steep_roofs as sr
from missing_buildings import gable


def shape(w, d, rise, z=300.0, at=(7000.0, 41000.0)):
    foot = shapely.box(at[0], at[1], at[0] + d, at[1] + w)
    walls, roofs, _ = gable(foot, z, z + 3, z + 3 + rise)
    V = np.concatenate([walls, roofs]).reshape(-1, 3)
    return V, np.arange(len(V)).reshape(-1, 3), np.arange(len(V) // 3) >= len(walls)


def test_the_ridge_of_a_tree_is_not_taken():
    assert sr.lower_ridge(3, 16, 2.5) == pytest.approx(3 + 0.45 * 2.5)
    assert sr.lower_ridge(3, 5, 4) == 5 and sr.lower_ridge(3, 5.5, 1) == 5.5       # a usual roof, a small one


def test_only_steep_gables_are_found():
    V, T, roof = shape(5, 8, 13)
    g, = sr.find(V, T, roof)
    assert g.h == pytest.approx(2.5) and g.e == pytest.approx(303) and g.r == pytest.approx(316)
    assert sr.foot_z(V, T, g) == pytest.approx(300) and sr.wanted(V, T, g)
    assert not sr.find(*shape(8, 12, 2.5))
    a, b, c, d, t = (0, 0, 9), (4, 0, 9), (4, 4, 9), (0, 4, 9), (2, 2, 25)               # a spire
    P = np.array([a, b, t, b, c, t, c, d, t, d, a, t], float)
    assert not sr.find(P, np.arange(12).reshape(-1, 3), np.ones(4, bool))


def test_the_gable_is_pressed_and_its_neighbour_is_not():
    V, T, roof = shape(5, 8, 13)
    W, U, _ = shape(6, 8, 2, z=310, at=(7000.0, 41005.0))                            # a higher house against the eaves
    P, I = np.concatenate([V, W]), np.concatenate([T, U + len(V)])
    g, = sr.find(V, T, roof)
    window = np.array([(7000 - .01, 41002, 306), (7000 - .01, 41003, 306), (7000 - .01, 41003, 307.5)])
    P, I = np.concatenate([P, window]), np.concatenate([I, [[len(P), len(P) + 1, len(P) + 2]]])
    goes = np.arange(len(I)) == len(I) - 1
    Q, N, stay = sr.press(P, np.tile((0.0, 0.0, 1.0), (len(P), 1)), I, None, g, goes, False)
    n = len(V)
    assert Q[:n, 2].max() == pytest.approx(303 + 0.45 * 2.5) and Q[:n, 2].min() == 300
    assert np.array_equal(Q[n:], P[n:]) and stay.tolist() == [True] * (len(I) - 1) + [False]


def test_belfries_towers_and_villas_stay():
    def asked(w, d, rise, foot=0.0, walls=True):
        V, T, roof = shape(w, d, rise)
        g, = sr.find(V, T, roof)
        V = V.copy()
        V[V[:, 2] == 300, 2] -= foot
        return sr.wanted(V, T if walls else T[roof], g)
    assert not asked(1.6, 1.7, 5.7)                             # a belfry
    assert not asked(5, 8, 13, foot=9)                          # a tower
    assert not asked(7, 12, 10.6, walls=False)                  # a gable of a villa, its walls elsewhere
    assert asked(3, 6, 9.6, walls=False)                        # a shelter without walls under a tree
