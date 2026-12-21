"""ai_roads: cleaning, welding the road ends (weld), the lanes of two-way roads (lanes); islands._ease, which must
never move a road's end node (CLAUDE.md: the first island_lanes cut 19 pieces off the network that way)."""
import copy

import numpy as np
import pytest

import ai_roads
import islands


def road(*pts, w=6.0, z=300.0, **kw):
    return {"nodes": [[float(x), float(y), float(z), float(w)] for x, y in pts], "position": [pts[0][0], pts[0][1], z],
            **kw}


def ends(o):
    return np.asarray(o["nodes"])[[0, -1]]


# ---------------------------------------------------------------- weld
def test_weld_t_junction_adds_a_node_on_the_main_road():
    main = road((0, -50), (0, 0), (0, 50))
    side = road((40, 10), (20, 10), (4, 10))           # stops 4 m short of the main road, heading to it
    main0 = copy.deepcopy(main)
    st = ai_roads.weld([main, side])
    assert st["new_node"] == 1 and st["dead"] == 3         # the free ends of both roads stay dead ends
    assert np.allclose(ends(main), ends(main0))            # the main road's ends never move
    assert [0.0, 10.0, 300.0, 6.0] in main["nodes"]        # a node of the main road at the joint
    assert side["nodes"][-1][:2] == [0.0, 10.0]            # the side road reaches it (one more node)
    assert len(side["nodes"]) == 4 and st["extended"] == 1
    assert side["nodes"][0][:2] == [40.0, 10.0]


def test_weld_end_to_end_moves_the_end_onto_the_other_end():
    a = road((0, 0), (20, 0), (39.2, 0))
    b = road((40, 0), (60, 0), (80, 0))
    b0 = copy.deepcopy(b)
    st = ai_roads.weld([a, b])
    assert st["snap_end"] >= 1 and st["moved"] >= 1
    assert a["nodes"][-1][:2] == [40.0, 0.0] and len(a["nodes"]) == 3
    assert b["nodes"] == b0["nodes"]


def test_weld_snaps_onto_a_near_node():
    main = road((0, -50), (0, 0), (0, 10.3), (0, 50))
    side = road((30, 10), (3, 10))
    ai_roads.weld([main, side])
    assert len(main["nodes"]) == 4                          # no node added: 0.3 m from one (NODE_SNAP 0.5)
    assert side["nodes"][-1][:2] == [0.0, 10.3]


def test_weld_skips_overpass_and_roads_heading_away():
    main = road((0, -50), (0, 50), z=300.0)
    over = road((30, 0), (4, 0), z=308.0)                   # 8 m higher: a bridge over it
    away = road((5, 30), (5, 40), z=300.0)                  # ends beside it, heading away
    st = ai_roads.weld([main, over, away])
    assert st["new_node"] == 0 and st["snap_end"] == 0 and st["snap_node"] == 0
    assert len(main["nodes"]) == 2


def test_weld_leaves_shared_ends():
    a = road((0, 0), (20, 0))
    b = road((20, 0), (40, 0))
    st = ai_roads.weld([a, b])
    assert st["moved"] == 0 and st["extended"] == 0 and st["new_node"] == 0


# ---------------------------------------------------------------- clean_nodes, smooth_widths
def test_clean_nodes_drops_a_spike_and_keeps_the_ends():
    o = road((0, 0), (10, 0), (20, 0), (15, 0.2), (30, 0), (40, 0))
    n = ai_roads.clean_nodes(o)
    assert n == 1                                            # the node where the line turns back goes
    assert [p[:2] for p in o["nodes"]] == [[0, 0], [10, 0], [15, 0.2], [30, 0], [40, 0]]
    assert o["position"] == o["nodes"][0][:3]


def test_smooth_widths_limits_jumps():
    o = road(*[(4 * i, 0) for i in range(12)], w=4.0)
    for i in (5, 6):
        o["nodes"][i][3] = 12.0                              # the mouth of a junction
    ai_roads.smooth_widths(o)
    w = np.asarray(o["nodes"])[:, 3]
    assert w.max() <= 4.0 + 1e-9 and w.min() >= 2.5
    o = road(*[(4 * i, 0) for i in range(24)], w=4.0)
    for i in range(6, 24):
        o["nodes"][i][3] = 8.0                               # a real widening stays, ramped at W_STEP per 4 m
    ai_roads.smooth_widths(o)
    w = np.asarray(o["nodes"])[:, 3]
    assert w[-1] == pytest.approx(8.0) and np.all(np.diff(w) <= ai_roads.W_STEP + 1e-9)


# ---------------------------------------------------------------- lanes
def test_lanes():
    wide = road((0, 0), (50, 0), w=5.0)
    narrow = road((0, 0), (50, 0), w=4.0)
    one_way = road((0, 0), (50, 0), w=7.0, oneWay=True)
    given = road((0, 0), (50, 0), w=7.0, autoLanes=False, lanesLeft=2, lanesRight=1)
    n = ai_roads.lanes([wide, narrow, one_way, given])
    assert n == 1
    assert wide["autoLanes"] is False and wide["lanesLeft"] == 1 and wide["lanesRight"] == 1
    assert "lanesLeft" not in narrow and "lanesLeft" not in one_way
    assert given["lanesLeft"] == 2                          # set by hand: left alone


def test_lanes_threshold_on_most_of_the_length():
    o = road(*[(5 * i, 0) for i in range(10)], w=6.0)
    for i in range(3):                                       # 30 % of the nodes narrow: under the 20th percentile
        o["nodes"][i][3] = 3.5
    assert ai_roads.lanes([o]) == 0
    o = road(*[(5 * i, 0) for i in range(10)], w=6.0)
    o["nodes"][0][3] = 3.5                                   # 10 %: still two lanes
    assert ai_roads.lanes([o]) == 1


# ---------------------------------------------------------------- islands._ease
@pytest.mark.parametrize("known", [{0: 1.5, 3: 1.2, 9: -2.0}, {0: 2.0, 1: 2.0, 8: 1.0, 9: 1.0}, {9: 3.0}])
def test_ease_never_moves_pinned_ends(known):
    v = islands._ease(10, known)
    assert v[0] == 0.0 and v[-1] == 0.0


def test_ease_unpinned_end_takes_the_nearest_value():
    v = islands._ease(10, {4: 1.0, 5: 1.0, 6: 1.0}, pin0=False, pin1=True)
    assert v[0] == pytest.approx(1.0) and v[-1] == 0.0
    v = islands._ease(10, {4: 1.0}, pin0=True, pin1=False)
    assert v[0] == 0.0 and v[-1] == pytest.approx(1.0)


def test_ease_smooths_a_wobble():
    known = {i: 1.0 + (0.3 if i % 2 else -0.3) for i in range(2, 18)}
    v = islands._ease(20, known)
    assert np.ptp(v[6:14]) < 0.3                              # the dm wobble mostly gone
    assert v[0] == 0.0 and v[-1] == 0.0


def test_ease_nothing_known():
    assert not islands._ease(5, {}).any()
    assert not islands._ease(5, {0: 1.0, 4: 2.0}).any()       # only the pinned ends: nothing inside
