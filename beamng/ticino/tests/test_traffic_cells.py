"""traffic_cells.py: the roads of the traffic in squares (no level needed)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pytest.importorskip("scipy")
import traffic_cells as T  # noqa: E402


def road(pts, w=7.0, **k):
    return {"nodes": [[x, y, 300.0, w] for x, y in pts], "drivability": 1.0, "speedLimit": 13.9, "g": "AIRoads", **k}


def line(a, b, n=100):
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def test_straight_road_is_cut_in_short_edges():
    N, E, rep = T.graph([road(line((0, 0), (3000, 0)))])
    assert rep["km"] == pytest.approx(3.0) and rep["strong_pieces"] == 1
    assert max(abs(N[a][0] - N[b][0]) for a, b, *_ in E) <= T.MAX_EDGE + 1e-6
    assert len(E) == 38


def test_one_way_dead_end_is_left_out_and_a_motorway_pair_gated_by_the_zones_comes_back():
    main = road(line((0, 0), (3000, 0)))
    trap = road(line((3000, 0), (6000, 0)), oneWay=True)
    _, _, rep = T.graph([main, trap])
    assert rep["km"] == pytest.approx(3.0) and rep["km_left_out"] == pytest.approx(3.0)
    back = road([(6000, 0), (6000, 20), (3000, 20), (3000, 0)], oneWay=True, gatedRoad=True)
    _, _, rep = T.graph([main, dict(trap, gatedRoad=True), back])
    assert rep["km"] == pytest.approx(9.0) and rep["strong_pieces"] == 1


def test_narrow_steep_and_slow_gated_roads_stay_out():
    assert not T.reopened(road([(0, 0), (100, 0)], w=3.0, oneWay=True))
    assert not T.reopened(road([(0, 0), (100, 0)]))
    assert T.reopened(road([(0, 0), (100, 0)], speedLimit=22.2))
    steep = road([(0, 0), (100, 0)], oneWay=True)
    steep["nodes"][1][2] += 25
    assert not T.reopened(steep)


def test_a_bridge_over_a_road_is_no_junction():
    under, over = road(line((0, 0), (3000, 0))), road(line((1500, 0), (1500, 3000)))
    for n in over["nodes"]:
        n[2] += 6
    assert T.graph([under, over])[2]["strong_pieces"] == 2


def test_bends_are_slower_and_lanes_follow_the_road():
    N, E, _ = T.graph([road([*line((0, 0), (1500, 0)), *line((1500, 5), (1500, 1500))], speedLimit=22.2)])
    v = [e[5] for e in E]
    assert min(v) < 18 < 22 < max(v) and all(e[9] == 22.2 for e in E if e[5] < 21.8)
    assert T.lanes_of({"autoLanes": False, "lanesLeft": 0, "lanesRight": 2}, 7) == (True, 2, 0, False)
    assert T.lanes_of({"autoLanes": False, "lanesLeft": 2, "lanesRight": 0}, 7) == (True, 2, 0, True)
    assert T.lanes_of({}, 7) == (False, 1, 1, False)


def test_cells_hold_every_edge_that_touches_them(tmp_path):
    src = tmp_path / "roads.json"
    src.write_text(json.dumps(road(line((-500, 10), (2500, 10)))) + "\n")
    T.build(str(src), str(tmp_path / "cells"))
    idx = json.loads((tmp_path / "cells" / "index.json").read_text())
    assert idx == {"cell": 1000.0, "cells": ["-1_0", "0_0", "1_0", "2_0"]}
    for c in idx["cells"]:
        d = json.loads((tmp_path / "cells" / f"{c}.json").read_text())
        x0 = int(c.split("_")[0]) * 1000
        assert all(a in d["n"] and b in d["n"] for a, b, *_ in d["e"])
        assert all(any(x0 <= d["n"][i][0] < x0 + 1000 for i in e[:2]) for e in d["e"])
