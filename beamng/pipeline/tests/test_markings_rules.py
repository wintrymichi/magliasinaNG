"""markings_rules: the interval helpers the lines are cut with, the road axis, the rules dataset, the give-way
pieces of lower drivability (the AI of 0.40 ignores the "yield" action) and signals.json."""
import numpy as np
import pytest

import markings_rules as mr


# ---------------------------------------------------------------- helpers
def test_cross2_matches_3d_cross():
    a, b = np.array([[1.0, 2.0], [3.0, -1.0]]), np.array([[0.5, 4.0], [2.0, 2.0]])
    want = np.cross(np.c_[a, np.zeros(2)], np.c_[b, np.zeros(2)])[:, 2]
    assert np.allclose(mr.cross2(a, b), want)


def test_runs():
    assert mr.runs([0, 1, 1, 0, 1]) == [(1, 3), (4, 5)]
    assert mr.runs([]) == [] and mr.runs([1, 1]) == [(0, 2)]


def test_clean_mask_closes_gaps_then_drops_short_runs():
    m = np.array([1] * 10 + [0] * 2 + [1] * 10 + [0] * 20 + [1] * 3, bool)
    out = mr.clean_mask(m, step=1.0, min_run=5.0, max_gap=3.0)
    assert out[:22].all()                      # the 2 m gap closed
    assert not out[22:].any()                  # the 3 m run dropped, the 20 m gap kept
    edge = np.array([0, 0, 1, 1, 1, 1, 1, 1], bool)
    assert np.array_equal(mr.clean_mask(edge, 1.0, 1.0, 5.0), edge)   # a gap at the start is no gap


def test_merge_and_subtract():
    assert mr.merge([(5, 8), (0, 2), (1, 3)]) == [(0, 3), (5, 8)]
    assert mr.merge([(0, 2), (3, 4)], gap=1.0) == [(0, 4)]
    assert mr.subtract([(0, 10)], [(2, 3), (5, 6)]) == [(0, 2), (3, 5), (6, 10)]
    assert mr.subtract([(0, 10)], [(-1, 11)]) == []
    assert mr.subtract([(0, 10)], [(10, 12)]) == [(0, 10)]


def test_dashes():
    assert mr.dashes(0, 20, 3, 6) == [(0, 3), (9, 12), (18, 20)]          # 2 m of 3: kept (>= MIN_DASH)
    assert mr.dashes(0, 19, 3, 6) == [(0, 3), (9, 12)]                    # 1 m of 3: dropped
    assert mr.dashes(5, 5, 3, 6) == []


def test_rect():
    R = mr.rect(np.array([10.0, 0.0]), (0, 2), 4.0, 1.0)
    assert np.allclose(R.min(0), [9.5, -2.0]) and np.allclose(R.max(0), [10.5, 2.0])
    assert mr.cross2(R[1] - R[0], R[2] - R[1]) > 0                         # counter-clockwise


def test_rules_dataset_numbers():
    R = mr.load_rules()
    assert R is not None and R["w"] > 0
    for k in ("leit", "wind", "junction", "warn", "guide"):
        assert len(R[k]) == 2 and all(v > 0 for v in R[k]), k
    assert 4.0 < R["centre_w_in"] <= R["centre_w_out"] < 7.0       # 5.5 m in villages, 5.8 m outside


# ---------------------------------------------------------------- axis
def test_axis_of_straight_road():
    nodes = [[0, 0, 300, 6], [50, 0, 305, 6], [100, 0, 310, 8]]
    X, z, w, closed = mr.axis_of(nodes)
    assert not closed
    assert np.allclose(np.diff(X[:, 0]), mr.STEP, atol=1e-6) and np.allclose(X[:, 1], 0, atol=1e-6)
    assert X[0, 0] == pytest.approx(0, abs=1e-6) and X[-1, 0] == pytest.approx(100, abs=mr.STEP)
    assert z[0] == pytest.approx(300) and w[-1] == pytest.approx(8, abs=0.05)


def test_axis_of_short_road_and_spike():
    assert mr.axis_of([[0, 0, 0, 5], [5, 0, 0, 5]]) is None              # under MIN_ROAD
    nodes = [[0, 0, 0, 5], [20, 0, 0, 5], [30, 0, 0, 5], [25, 0.1, 0, 5], [40, 0, 0, 5], [60, 0, 0, 5]]
    X, *_ = mr.axis_of(nodes)
    assert np.all(np.diff(X[:, 0]) > 0)                                   # the turn back is gone


def test_axis_of_ring_is_closed():
    t = np.linspace(0, 2 * np.pi, 41)
    nodes = np.column_stack([15 * np.cos(t), 15 * np.sin(t), np.zeros_like(t), np.full_like(t, 6)])
    X, z, w, closed = mr.axis_of(nodes)
    assert closed
    r = np.hypot(X[:, 0], X[:, 1])
    assert np.all(np.abs(r - 15) < 0.5)


def test_road_at_offsets_left():
    o = {"name": "r", "nodes": [[0, 0, 0, 6], [100, 0, 0, 6]]}
    (r,) = mr.load_roads([o])
    P = r.at(np.array([10.0, 50.0]), 2.0)
    assert np.allclose(P, [[10, 2], [50, 2]], atol=1e-6)                 # left of an eastbound road is north
    assert r.W[0] == pytest.approx(6)


# ---------------------------------------------------------------- give way and signals
def _junction(side_drive=1.0):
    main = {"name": "main", "drivability": 1.0, "nodes": [[x, 0.0, 0.0, 7.0] for x in range(-100, 101, 10)]}
    side = {"name": "side", "drivability": side_drive, "nodes": [[0.0, float(y), 0.0, 5.0] for y in range(-120, -3, 4)]}
    objs = [main, side]
    roads = mr.load_roads(objs)
    for i, r in enumerate(roads):          # as paint_level sets them
        r.i, r.lo, r.hi = i, r.X.min(0) - r.w.max() / 2 - 1, r.X.max(0) + r.w.max() / 2 + 1
        r.ring = False
    return objs, roads


def test_give_way_lowers_a_short_piece():
    objs, roads = _junction()
    nodes0 = [list(n) for n in objs[1]["nodes"]]
    point = (np.array([0.0, -8.0, 0.0]), np.array([0.0, 1.0]), "give_way")
    n = mr.give_way_drivability([point], objs, roads)
    assert n == 1
    assert objs[0]["name"] == "main" and "drivability" in objs[0] and objs[0]["drivability"] == 1.0
    pieces = [o for o in objs if o["name"].startswith("side")]
    assert len(pieces) >= 2
    low = [o for o in pieces if o.get("drivability", 1.0) < 1.0]
    assert len(low) == 1 and low[0]["drivability"] == pytest.approx(1.0 - mr.GIVE_WAY_DROP)
    assert low[0]["name"].startswith("side_g")
    ys = [p[1] for p in low[0]["nodes"]]
    assert min(ys) >= -8 - mr.GIVE_WAY_BEFORE - 4 and max(ys) <= -8 + mr.GIVE_WAY_AFTER + 4
    # the pieces chained end to end hold every node of the road once (plus the shared joints)
    chain = pieces[0]["nodes"] + [p for o in pieces[1:] for p in o["nodes"][1:]]
    assert chain == nodes0
    for a, b in zip(pieces, pieces[1:]):
        assert a["nodes"][-1] == b["nodes"][0]


def test_give_way_skipped_when_already_lower():
    objs, roads = _junction(side_drive=0.5)
    point = (np.array([0.0, -8.0, 0.0]), np.array([0.0, 1.0]), "give_way")
    assert mr.give_way_drivability([point], objs, roads) == 0
    assert len(objs) == 2


def test_stop_points_are_not_give_way():
    objs, roads = _junction()
    point = (np.array([0.0, -8.0, 0.0]), np.array([0.0, 1.0]), "stop")
    assert mr.give_way_drivability([point], objs, roads) == 0


def test_signals_json():
    d = np.array([0.0, 1.0])
    pts = [(np.array([0.0, -8.0, 300.0]), d, "give_way"),
           (np.array([0.5, -8.5, 300.0]), d, "give_way"),          # the same point twice (SIGNAL_SAME)
           (np.array([0.5, -8.5, 300.0]), -d, "give_way"),         # same place, the other way: kept
           (np.array([50.0, 3.0, 301.0]), d, "stop")]
    stats = {}
    out = mr.signals_json(pts, stats)
    assert out["sequences"] == {}                                      # an object as in Italy, not a list
    assert {c["name"] for c in out["controllers"]} == {"stop", "give_way"}
    assert stats["signals"] == {"stop": 1, "give_way": 2}
    ids = [i["id"] for i in out["instances"]] + [c["id"] for c in out["controllers"]]
    assert len(ids) == len(set(ids))
    ctrl = {c["id"] for c in out["controllers"]}
    assert all(i["controllerId"] in ctrl and i["dir"][2] == 0.0 for i in out["instances"])


def test_motorway_lanes_ease_over_a_jump_of_the_edge():
    """A bridge of 15 m where the measured edge jumps 3 m: the lanes go aside slowly, stay inside the edge and do not break at the joins."""
    from types import SimpleNamespace as NS

    def road(x0, x1, eL):
        s = np.arange(0.0, x1 - x0 + 0.01, 0.5)
        return NS(oneway=True, n_lanes=2, X=np.c_[x0 + s, 0 * s], s=s, eL=np.full(len(s), eL), eR=np.full(len(s), -5.0))
    roads = [road(0, 200, 5.0), road(200, 215, 8.0), road(215, 400, 6.0)]
    mr.ease_lanes(roads[::-1])
    off = mr.R["edge_off"]
    for r in roads:
        a, b = r.lanes_between
        assert (a <= r.eL - off + 0.17).all() and (b >= r.eR + off - 0.17).all()      # the rounding of a corner, on the asphalt
        assert np.abs(np.diff(a) / np.diff(r.s)).max() <= 1 / mr.MOTORWAY_EASE + 1e-6
    for p, q in zip(roads, roads[1:]):
        assert abs(p.lanes_between[0][-1] - q.lanes_between[0][0]) < 0.05


def test_an_exit_lane_is_no_hard_shoulder(monkeypatch):
    """Lugano Nord: two lanes in the network, three for OSM before the exit. A dashed line before the third lane, the continuous one only where OSM
    has two; without the room it stays a hard shoulder."""
    from types import SimpleNamespace as NS

    def lines(right):
        s = np.arange(0.0, 200.5, 0.5)
        r = NS(n_lanes=2, s=s, L=200.0, eR=np.full(len(s), right), lanes=np.where(s < 100, 2, 3),
               lanes_between=(np.full(len(s), 7.5), np.full(len(s), right)), interp=lambda v, at: np.interp(at, s, v))
        got = []
        monkeypatch.setattr(mr, "lay_pieces", lambda r, pieces, off, *a: got.extend((k, p, q, float(off(p + 0.1))) for p, q, k in pieces))
        mr.lay_lanes(r, None, {})
        return got
    got = lines(-4.5)
    assert {round(o, 1) for k, p, q, o in got if k == "lane"} == {3.8, 0.0}
    assert min(p for k, p, q, o in got if k == "lane" and abs(o) < 0.1) >= 99
    assert [(round(p), round(q)) for k, p, q, o in got if k == "shoulder"] == [(0, 100)]
    got = lines(-2.0)
    assert [(round(p), round(q)) for k, p, q, o in got if k == "shoulder"] == [(0, 200)]


def test_a_ramp_of_two_lanes_has_a_line_between_them(monkeypatch):
    """The entry of Lugano Nord: one lane in the network, two for OSM. No line where the second lane has no room."""
    from types import SimpleNamespace as NS
    s = np.arange(0.0, 200.5, 0.5)
    n = len(s)
    r = NS(s=s, L=200.0, eL=np.full(n, 4.5), eR=np.where(s < 100, -4.5, -1.0), lanes=np.where(s < 150, 2, 1), rank=np.full(n, 6),
           paved=np.ones(n, bool), block=np.zeros(n, bool), interp=lambda v, at: np.interp(at, s, v))
    got = []
    monkeypatch.setattr(mr, "lay_pieces", lambda r, pieces, off, *a: got.extend((p, q, float(off(p))) for p, q, _ in pieces))
    mr.link_lanes(r, None, {})
    assert len(got) >= 5 and max(q for _, q, _ in got) <= 100.5
    assert all(abs(o) < 1.0 for _, _, o in got) and abs(got[0][2]) < 0.1
    got.clear()
    r.rank = np.full(n, 3)                      # a street of a town: its own rules
    mr.link_lanes(r, None, {})
    assert not got
