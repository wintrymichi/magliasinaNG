"""races: the orientation of the start positions (checked on north-south roads: on an east-west road both
quaternion conventions agree, which is how v3.0.40 shipped cars across the road), the route along the AI roads
and the race path."""
import math

import numpy as np
import pytest

import races


def inv_rotate_y(q):
    """+Y turned by the inverse of the rotation q = [x, y, z, w] (the game's reading, races.yaw_quat)."""
    x, y, z, w = q
    # rotation about z only: angle a with sin(a/2) = z, cos(a/2) = w; the inverse turns by -a
    a = 2 * math.atan2(z, w)
    assert abs(x) < 1e-9 and abs(y) < 1e-9
    return np.array([math.sin(a), math.cos(a)])          # R(-a) @ (0, 1)


@pytest.mark.parametrize("d", [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 2), (0.3, -1)])
def test_yaw_quat_faces_the_direction(d):
    d = np.asarray(d, float) / np.hypot(*d)
    q = races.yaw_quat(d)
    assert sum(c * c for c in q) == pytest.approx(1.0, abs=1e-5)
    assert np.allclose(inv_rotate_y(q), d, atol=1e-5)


def test_north_south_differ_from_the_old_convention():
    # v3.0.40 used angle = bearing + 90 deg: identical for east (and west), wrong by 180 deg for north and south
    old = lambda d: math.atan2(d[1], d[0]) + math.pi / 2
    new = lambda d: math.pi / 2 - math.atan2(d[1], d[0])
    east, north = (1.0, 0.0), (0.0, 1.0)
    assert math.isclose(math.cos(old(east)), math.cos(new(east)), abs_tol=1e-9)
    assert not math.isclose(math.cos(old(north)), math.cos(new(north)), abs_tol=1e-3)
    assert races.yaw_quat(north) == [0.0, 0.0, 0.0, 1.0]   # north: no turn at all
    assert races.yaw_quat((0.0, -1.0)) == [0.0, 0.0, 1.0, 0.0] or races.yaw_quat((0.0, -1.0)) == [0.0, 0.0, -1.0, 0.0]


def _north_road(length=1500.0, w=6.0, z0=300.0):
    y = np.arange(0.0, length + 1e-9, 10.0)
    return np.column_stack([np.full_like(y, 100.0), y, z0 + 0.05 * y, np.full_like(y, w)])


def test_race_path_on_a_north_south_road():
    L, s = races.resample(_north_road())
    race, start = races.race_path("t", "Test", "desc", L, s, 30)
    fwd, rev = race["startPositions"][0], race["startPositions"][1]
    assert fwd["name"] == "Start Position fwd" and rev["name"] == "Start Position rev"
    # forward starts at the south end facing north, the reverse at the north end facing south
    assert np.allclose(inv_rotate_y(fwd["rot"]), [0, 1], atol=1e-5)
    assert np.allclose(inv_rotate_y(rev["rot"]), [0, -1], atol=1e-5)
    start_line = race["pathnodes"][0]["pos"]
    finish_line = race["pathnodes"][-1]["pos"]
    # the car stands START_BACK m before the start line, 0.3 m up
    assert start_line[1] - fwd["pos"][1] == pytest.approx(races.START_BACK, abs=0.6)
    assert rev["pos"][1] - finish_line[1] == pytest.approx(races.START_BACK, abs=0.6)
    assert fwd["pos"][2] == pytest.approx(300 + 0.05 * fwd["pos"][1] + 0.3, abs=0.01)
    assert start is race["startPositions"][0]


def test_race_path_checkpoints_and_ids():
    L, s = races.resample(_north_road(1500.0))
    race, _ = races.race_path("t", "Test", "desc", L, s, 30)
    nodes = race["pathnodes"]
    ys = [n["pos"][1] for n in nodes]
    assert nodes[0]["name"] == "Start" and nodes[-1]["name"] == "Finish"
    assert np.all(np.diff(ys) > 0)
    assert np.allclose(np.diff(ys[:-1]), races.CP_STEP, atol=0.6)
    assert ys[-1] - ys[-2] >= races.CP_MIN_GAP
    for n in nodes:                                          # gates across a northbound road (5 % up the slope)
        assert n["normal"][0] == pytest.approx(0.0, abs=1e-6) and n["normal"][1] > 0.99
    assert all(races.CP_RADIUS[0] <= n["radius"] <= races.CP_RADIUS[1] for n in nodes)
    ids = [p["oldId"] for p in race["startPositions"]] + [n["oldId"] for n in nodes] + [g["oldId"] for g in race["segments"]]
    assert len(ids) == len(set(ids)) and sorted(ids) == list(range(1, len(ids) + 1))
    assert race["startNode"] == nodes[0]["oldId"] and race["endNode"] == nodes[-1]["oldId"]
    assert all(g["to"] == g["from"] + 1 for g in race["segments"])
    for n in nodes:
        rec = {p["oldId"]: p for p in race["startPositions"]}
        assert np.allclose(inv_rotate_y(rec[n["recovery"]]["rot"]), [0, 1], atol=1e-5)
        assert np.allclose(inv_rotate_y(rec[n["reverseRecovery"]]["rot"]), [0, -1], atol=1e-5)


def test_resample_keeps_the_end():
    L = np.array([[0, 0, 0, 5], [0, 10.5, 1, 5]], float)
    R, s = races.resample(L)
    assert s[-1] == pytest.approx(10.5) and np.allclose(R[-1], L[-1])
    assert np.allclose(np.diff(s)[:-1], 1.0)


def test_trim_ends_cuts_a_hook():
    # the road starts with a hook inside a junction: 8 m east, then turns back west and runs north
    hook = [(x, 0.0) for x in np.arange(0, 8.1, 1.0)] + [(x, 1.0) for x in np.arange(8, -0.1, -1.0)]
    north = [(0.0, y) for y in np.arange(2.0, 300.0, 1.0)]
    L = np.array([[x, y, 0, 5] for x, y in hook + north], float)
    L, s = races.resample(L)
    T, ts = races.trim_ends(L, s)
    assert ts[0] == 0.0 and len(T) < len(L)
    d = np.diff(T[:, :2], axis=0)
    h = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
    assert np.all(np.abs(h - 90) < 1e-6)                    # only the northbound part is left
    straight = np.array([[0, y, 0, 5] for y in range(0, 300)], float)
    S, ss = races.resample(straight)
    T2, _ = races.trim_ends(S, ss)
    assert len(T2) == len(S)


# ---------------------------------------------------------------- routes over the AI roads
def _roads():
    # the cantonal road split into pieces as the build names them, one written the other way round, and the
    # island's other direction "_j" that must not be chained
    return [
        {"name": "cant", "nodes": [[0, 0, 0, 6], [0, 100, 0, 6]]},
        {"name": "cant_1", "nodes": [[0, 100, 0, 6], [0, 200, 0, 6]]},
        {"name": "cant_g2", "nodes": [[0, 300, 0, 6], [0, 200, 0, 6]]},          # reversed
        {"name": "cant_i3", "nodes": [[0, 300, 0, 6], [2, 350, 0, 3]]},
        {"name": "cant_j3", "nodes": [[-2, 350, 0, 3], [0, 300, 0, 3]]},
        {"name": "cant_i3_0", "nodes": [[2, 350, 0, 3], [0, 400, 0, 6]]},
        {"name": "cantina", "nodes": [[0, 400, 0, 4], [50, 400, 0, 4]]},          # another road, same prefix
    ]


def test_route_line_chains_the_named_pieces():
    g = races.RoadGraph(_roads())
    L = races.route_line(g, "cant", {})
    assert np.allclose(L[0, :2], [0, 0]) and np.allclose(L[-1, :2], [0, 400])
    assert np.all(np.diff(L[:, 1]) > 0)                    # always on the way north, the reversed piece turned
    assert not np.any(np.isclose(L[:, 0], -2.0))             # not the other direction past the island
    assert not np.any(L[:, 0] > 2.0)                          # nor "cantina"


def test_route_line_unknown_road():
    with pytest.raises(ValueError):
        races.route_line(races.RoadGraph(_roads()), "nope", {})


def test_route_waypoints_prefer_the_cantonal_road():
    # two ways from A to B: the cantonal road (drivability 1) round a bend and a village lane (0.5) straight
    # across, 30 % shorter: weighted by drivability**4 the cantonal road wins
    roads = [
        {"name": "cant", "drivability": 1.0, "nodes": [[0, 0, 0, 7], [50, 35, 0, 7], [100, 0, 0, 7]]},
        {"name": "lane", "drivability": 0.5, "nodes": [[0, 0, 0, 3], [100, 0, 0, 3]]},
    ]
    g = races.RoadGraph(roads)
    L = races.route_line(g, [(0, 0), (100, 0)], {})
    assert np.any(np.isclose(L[:, 1], 35.0))
    assert np.allclose(L[0, :2], [0, 0]) and np.allclose(L[-1, :2], [100, 0])
