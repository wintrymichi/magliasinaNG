"""network_surface in a Ticino zone: roads whose terrain model was rejected, and bridges that lie on the road they join."""
import numpy as np
import network_surface as ns


def test_lost_ground_only_where_the_data_were_rejected_and_the_line_is_near():
    w0 = np.array([1.0, 1.0, 1.0, 1.0, 0.0, 1.0])
    wt = np.array([0.0, 0.4, 0.0, 0.0, 0.0, 0.0])
    d = np.full(6, 100.0)
    zt = np.array([103.0, 100.5, np.nan, 130.0, 103.0, 103.0])
    no = np.array([False, False, False, False, False, True])
    assert ns.lost_ground(wt, w0, d, zt, no, np.zeros((6, 2))).tolist() == [True, False, False, False, False, False]


def test_lost_ground_not_where_the_terrain_is_older_than_the_road():
    n = 30
    wt = np.r_[np.ones(12), np.zeros(6), np.ones(12)]
    d, no, P = np.full(n, 100.0), np.zeros(n, bool), np.c_[np.arange(n) * 2.0, np.zeros(n)]
    zt = np.where(wt == 0, 105.0, 100.2)
    assert np.flatnonzero(ns.lost_ground(wt, np.ones(n), d, zt, no, P)).tolist() == list(range(12, 18))
    zt[wt > 0] = 102.4                                 # the roundabout of Faido
    assert not ns.lost_ground(wt, np.ones(n), d, zt, no, P).any()
    assert not ns.lost_ground(wt, np.ones(n), d, np.where(wt == 0, 95.0, 100.0), no, P).any()


def _seg(first, n, nodes, bridge, kind="road", cls="6m Strasse"):
    return {"first": first, "n": n, "nodes": nodes, "bridge": bridge, "kind": kind, "class": cls}


def test_a_bridge_within_the_width_of_the_road_it_joins_is_a_stub():
    segs = [_seg(0, 3, (1, 2), False), _seg(3, 2, (2, 3), True), _seg(5, 3, (2, 4), True), _seg(8, 2, (2, 5), True, "path")]
    st = dict(s=np.array([0, 5, 10, 0, 4, 0, 10, 20, 0, 3.0]), width=np.full(10, 9.0))
    assert ns.stubs(st, segs) == [(3, 4)]


def test_a_link_on_the_deck_of_a_roundabout_is_a_stub_a_piece_of_the_road_is_not():
    segs = [_seg(0, 3, (1, 2), True), _seg(3, 2, (2, 3), True, cls="Verbindung"), _seg(5, 2, (2, 4), True)]
    st = dict(s=np.array([0, 5, 10, 0, 4, 0, 4.0]), width=np.full(7, 9.0))
    assert ns.stubs(st, segs) == [(3, 4)]


def test_the_end_of_a_road_under_the_width_of_the_deck_it_joins_is_level():
    x = np.r_[np.arange(0, 21, 2.0), np.full(6, 20.0), np.full(6, 20.0)]
    y = np.r_[np.zeros(11), np.arange(0, 11, 2.0), -np.arange(0, 11, 2.0)]
    st = dict(x=x, y=y, width=np.r_[np.full(11, 12.0), np.full(12, 9.0)])
    ring = [_seg(11, 6, (2, 3), True), _seg(17, 6, (2, 4), True)]
    assert ns.arms(st, [_seg(0, 11, (1, 2), True)] + ring) == [(10, 9), (10, 8)]
    assert ns.arms(st, [_seg(0, 11, (1, 2), False)] + ring) == []      # on the ground the terrain has its say
    assert ns.arms(st, [_seg(0, 11, (1, 2), True)] + ring[:1]) == []   # a corner
