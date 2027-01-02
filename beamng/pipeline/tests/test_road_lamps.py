"""road_lamps.py: which stretches of a main road are lit, and one colour of lamps a village."""
import numpy as np
import road_lamps as rl
from scipy.spatial import cKDTree


def road(n=500):
    P = np.c_[np.arange(n) * 2.0, np.zeros(n)]
    return P, np.tile([1.0, 0.0], (n, 1))


def houses(x):
    return np.array([[x + 10 * i, 30.0] for i in range(5)])


def test_lit_between_two_villages_that_are_near():
    P, T = road()
    lit = rl.lit_by_rule(P, T, cKDTree(np.r_[houses(0), houses(420)]))
    assert lit[:260].all() and not lit[-100:].any()


def test_dark_between_two_villages_that_are_far():
    P, T = road(1000)
    lit = rl.lit_by_rule(P, T, cKDTree(np.r_[houses(0), houses(1500)]))
    assert lit[0] and lit[-250] and not lit[300:500].any()


def test_what_the_map_says_counts_more():
    P, T = road()
    said = np.full(len(P), -1)
    said[:100], said[400:] = 0, 1
    lit = rl.lit_by_rule(P, T, cKDTree(houses(0)), said)
    assert not lit[:100].any() and lit[400:].all()


def test_one_colour_a_village():
    a = np.random.default_rng(1).normal((0, 0), 120, (200, 2))
    b = np.random.default_rng(2).normal((4000, 0), 120, (200, 2))
    c = rl.Colours(np.r_[a, b])
    assert len(c.seeds) == 2
    assert len({c.at(*p) for p in a}) == 1
    box = [{"box": [-50, -50, 50, 50], "colour": "cold"}]
    assert rl.Colours(a, box).at(0, 0) == "cold"


def test_a_road_one_step_long_has_no_direction(tmp_path):
    import gzip
    import json
    assert rl.pl.sample([[0, 0, 0, 5], [4, 0, 0, 5]], 4.0) is None                    # one point: np.gradient stopped (ti_0_2, ti_2_m3)
    assert len(rl.pl.sample([[0, 0, 0, 5], [4.5, 0, 0, 5]], 4.0)[0]) == 2
    f = tmp_path / "lit.json.gz"
    with gzip.open(f, "wt") as g:
        json.dump({"roads": [{"xy": [[0, 3], [4, 3]], "lit": 1}, {"xy": [[0, 0], [40, 0]], "lit": 0}]}, g)
    P = np.array([[10.0, 1.0]])
    assert rl.said_by_osm(P, np.array([[1.0, 0.0]]), (-50, -50, 50, 50), str(f)).tolist() == [0]
