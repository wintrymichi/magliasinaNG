"""straight_lines: the pieces of a road joined, the curve along an edge, the runs of the old lines, and a road laid again."""
import numpy as np

import markings_rules as mr
import straight_lines as sl
from road_mesh import TriSurface


def test_base_name():
    assert sl.base_name("tlm_322_g8") == "tlm_322" and sl.base_name("tlm_5_g1_i2_0") == "tlm_5"
    assert sl.base_name("strada_cantonale_j1") == "strada_cantonale" and sl.base_name("tlm_322") == "tlm_322"


def piece(name, *xy, **kw):
    return {"name": name, "nodes": [[x, y, 0.0, 6.0] for x, y in xy], **kw}


def test_welded_goes_straight_on():
    rows = [piece("tlm_1", (0, 0), (50, 0)), piece("tlm_2", (100, 2), (50, 0)), piece("tlm_3", (50, 0), (50, 40))]
    out = sorted(sl.welded(rows), key=lambda o: -len(o["nodes"]))
    assert [len(o["nodes"]) for o in out] == [3, 2]
    assert abs(out[0]["nodes"][0][0] - out[0]["nodes"][-1][0]) == 100


def test_welded_keeps_one_way_directions_apart():
    rows = [piece("tlm_1", (0, 0), (50, 0), oneWay=True), piece("tlm_2", (100, 0), (50, 0), oneWay=True)]
    assert len(sl.welded(rows)) == 2
    rows[1]["nodes"].reverse()
    assert len(sl.welded(rows)) == 1


def test_fair_edge_goes_past_a_lay_by_and_gives_way_to_narrow_asphalt():
    s = np.arange(0, 200.0)
    m = np.full(200, 3.0)
    m[80:100] = 3.8                                      # not told as an opening
    t = sl.fair_edge(s, m, np.ones(200, bool), np.zeros(200))
    assert np.abs(t - 3.0).max() < 0.25
    m = np.full(200, 3.0)
    m[80:120] = 2.4
    t = sl.fair_edge(s, m, np.ones(200, bool), np.zeros(200))
    assert (t[82:118] < 2.55).all() and np.abs(np.diff(t, 3)).max() < 0.02


def test_edge_runs():
    guide = [(20.5 + i, 21.0 + i) for i in range(10)]
    got = sl.edge_runs([(0, 20), *guide, (30.8, 60), (61, 90)])
    assert [g[2] for g in got] == [True, True, False]
    assert got[1][:2] == (30.8, 90) and abs(got[2][0] - 20.5) < 0.01 and abs(got[2][1] - 30.3) < 0.01


def test_centre_runs_and_even():
    dash = [(9.0 * i, 9.0 * i + 3) for i in range(5)] + [(43.0, 46.0), (52.0, 55.0)]      # a cut after 39 m
    assert sl.centre_runs(dash, []) == [(0.0, 55.0, 3)]
    got = sl.centre_runs(dash, [(39.5, 42.5)])           # a crossing in the gap: two runs
    assert [g[:2] for g in got] == [(0.0, 39.0), (43.0, 55.0)]
    p = sl.even(0.0, 55.0, 3.0, 6.0)
    assert p[0][0] == 0 and abs(p[-1][1] - 55) < 1e-9 and np.ptp(np.diff([a for a, _ in p])) < 1e-9


def test_a_wobbly_line_is_laid_straight():
    x = np.arange(0, 201.0)
    def strip(y0, y1):
        a, b = np.c_[x, y0, 0 * x], np.c_[x, y1, 0 * x]
        return np.stack([a[:-1], a[1:], b[1:], a[:-1], b[1:], b[:-1]], 1).reshape(-1, 3, 3)
    road = strip(-3.0 + 0 * x, 3.0 + 0 * x)
    y = 2.7 + 0.15 * np.sin(x / 4)
    old = strip(y - 0.075, y + 0.075) + [0, 0, 0.02]
    letter = np.array([[[100, 0, 0.02], [101, 0, 0.02], [100, 1, 0.02]]], float)
    S = TriSurface(road)
    roads = sl.long_roads([piece("tlm_1", *[(float(v), 0.0) for v in range(0, 201, 10)])])
    sl.measure(roads, S)
    T, rep, new = sl.straighten(roads, np.concatenate([old, letter]), np.zeros((0, 3, 3)), S, log=lambda *a, **k: None)
    assert rep["strips_laid_again"] == 1 and len(new) == 1
    assert np.ptp(new[0][0][:, 1]) < 0.02 and abs(new[0][0][:, 1].mean() - (3.0 - mr.R["edge_off"])) < 0.06
    assert (T[0] == letter[0]).all()                     # the rest stays


def flat_road(x0, x1, w=3.0):
    q = np.array([[x0, -w, 0], [x1, -w, 0], [x1, w, 0], [x0, w, 0]], float)
    return q[[[0, 1, 2], [0, 2, 3]]]


def test_flat_faces_leaves_the_sloped_edge_out():
    lip = np.array([[[0, 3, 0], [9, 3, 0], [9, 3.45, -0.2]]], float)
    T = np.concatenate([flat_road(0, 9), lip])
    assert len(sl.flat_faces(T)) == 2


def test_no_road_takes_no_line():
    C = np.array([[0.0, 0, 0], [1.0, 0, 0]])
    road, *_ = sl.assign([], C, np.array([[1.0, 0], [1.0, 0]]), np.zeros(2, int), np.ones(2))
    assert (road == -1).all()


def test_an_edge_line_is_drawn_in_where_the_asphalt_is_narrower():
    t, lim = np.full(400, 3.0), np.full(400, 3.2)
    lim[180:220] = 2.6
    new = sl.inside(t, lim)
    assert (new <= lim + 0.02).all() and np.abs(np.diff(new)).max() < 0.2 and new[0] == 3.0
    lim[180:220] = 1.0                                   # too far: the line stays where it is (and is left out there)
    assert (sl.inside(t, lim) == t).all()
