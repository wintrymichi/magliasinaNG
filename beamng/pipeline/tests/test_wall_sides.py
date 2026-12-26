"""network_mesh.wall_sides: two roads side by side with a wall between them are two sides of their surface."""
import numpy as np
import shapely

import network_mesh as nm


def test_a_road_on_a_wall():
    H, W = 80, 24
    r = np.arange(H)[:, None] * 0.5
    up = np.repeat(np.arange(W)[None] < 10, H, 0)
    # the upper road leaves the lower one at the top of the window (row 0) and climbs
    Z = np.where(up, 0.12 * r, 0.0) * np.ones((H, W))
    G = np.where(up, 1, 0)
    A = np.repeat(r, W, 1)
    m = np.ones((H, W), bool)
    LR, LD = np.zeros((H, W), bool), np.zeros((H, W), bool)
    LR[:, :-1] = np.abs(np.diff(Z, axis=1)) < nm.STEP_Z
    LD[:-1] = True
    side = nm.wall_sides(Z, G, A, LR, LD, m)
    wall = np.abs(Z[:, 9] - Z[:, 10]) > nm.STEP_Z
    assert wall.sum() > 60 and (side[wall, 9] != side[wall, 10]).all()
    assert len(np.unique(side[wall][:, 10:])) == 1 and len(np.unique(side)) <= 3


def test_no_wall_no_sides():
    m = np.ones((20, 20), bool)
    L = np.ones((20, 20), bool)
    L[:, -1] = L[-1] = False
    assert (nm.wall_sides(np.zeros((20, 20)), np.zeros((20, 20), int), np.zeros((20, 20)), L, L, m) == -1).all()


def small_net():
    """Two roads, 0 ending 2 m short of the middle of 1, and 2 going on from the end of 1; w 4 m."""
    net = nm.Network.__new__(nm.Network)
    P = [np.c_[np.zeros(11), np.linspace(-22, -2, 11)], np.c_[np.linspace(-20, 20, 21), np.zeros(21)],
         np.c_[np.full(11, 20.0), np.linspace(0, 20, 11)]]
    nodes = [(0, 1), (2, 3), (3, 4)]
    first = np.r_[0, np.cumsum([len(p) for p in P])]
    net.segs = [{"id": i, "kind": "road", "bridge": False, "nodes": n, "first": int(first[i]), "n": len(p)}
                for i, (p, n) in enumerate(zip(P, nodes))]
    net.x, net.y = np.concatenate(P).T
    net.arc = np.concatenate([np.linspace(0, 2.0 * (len(p) - 1), len(p)) for p in P])
    net.w = np.full(len(net.x), 4.0)
    net.n0, net.n1 = np.array(nodes).T
    net.node_xy = np.array([P[0][0], P[0][-1], P[1][0], P[1][-1], P[2][-1]])
    net.path = np.zeros(3, bool)
    return net


def test_a_road_that_ends_short_of_another_one_joins_it():
    net = small_net()
    assert set(net.touches()) == {(0, 1), (1, 0)} and np.allclose(net.touches()[0, 1], (0, 0))
    G = np.array([[1, 1], [0, 1]])
    assert net._touch_links(G[:, :1], G[:, 1:], np.array([0.0]), np.array([0.0, -2.0]))[:, 0].tolist() == [False, True]
    assert not net._touch_links(G[:, :1], G[:, 1:], np.array([15.0]), np.array([0.0, -2.0])).any()       # far from the end


def test_the_lane_goes_round_a_node_but_not_past_an_open_end():
    net = small_net()
    G, U = np.array([[1, 1, 1, 0, 1]]), np.array([[0.5, 0.5, 2.0, 0.5, 0.5]])
    E, A = np.array([[0.0, 2.0, 0.0, 2.0, 2.0]]), np.array([[20.0, 40.0, 20.0, 20.0, 0.0]])
    # on the lane, past the end where road 2 goes on, beside the lane, past the end of 0, past the open end of 1
    assert net.lane_cells(G, U, E, A).tolist() == [[True, True, False, False, False]]


def test_a_lane_in_the_ground_is_not_raised_cell_by_cell():
    own = np.zeros((20, 20), np.int32)
    L = np.ones((20, 20), bool)
    S = nm.surface_fit.Surface(own, np.full((20, 20), 98.0), L, L, 0.0, 10.0, 0.5)
    x, y, low = np.array([2.0, 8.0]), np.array([5.0, 5.0]), np.array([99.0, 99.0])
    assert np.allclose(nm.not_sunk(S, x, y, 0, 0, low), 99.0)
    S.lane = np.zeros((20, 20), bool)
    S.lane[:, :10] = True
    assert np.allclose(nm.not_sunk(S, x, y, 0, 0, low), [98.0, 99.0])


def test_a_tongue_between_two_parts_goes_to_one_of_them():
    left, right = shapely.box(0, 0, 5, 10), shapely.box(5.3, 0, 10, 10)
    top = shapely.union_all([shapely.box(0, 10, 10, 12), shapely.box(5, 0, 5.3, 10)])
    out = dict((k, g) for g, k in nm.no_slivers([(left, 1), (right, 2), (top, 3)]))
    assert abs(sum(g.area for g in out.values()) - 120) < 1e-6
    assert out[3].bounds[1] > 9.5 and max(out[1].area - left.area, out[2].area - right.area) > 2.8


def test_no_kerb_of_a_subway_wall_across_the_road_over_it(monkeypatch):
    import walls
    F = shapely.box(0, 0, 100, 12)
    V = np.array([[50.0, 3.0], [50.0, 6.0], [50.0, 20.0]])
    way = np.full(3, 305.0)
    monkeypatch.setattr(walls, "ZONE", {"name": "x"})
    assert walls.kerb_across(V, np.array([305.2, 305.2, 304.0]), way, F)
    assert not walls.kerb_across(V, np.array([304.0, 304.0, 306.0]), way, F)      # under the road, or beside it
    monkeypatch.setattr(walls, "ZONE", None)
    assert not walls.kerb_across(V, np.array([305.2, 305.2, 304.0]), way, F)      # the Malcantone as it was


def test_no_carriageway_goes_to_the_facet_beside_it():
    """Co' d'Denta (ti_0_1, 3971, 8570): a mitred negative buffer of GEOS loses the larger of these two pieces."""
    small = [(38.92, 18.15), (34.5, 14.2), (34.5, 15), (33.31, 16.28), (36.86, 21), (39.89, 21)]
    lane = [(4.3, 4.41), (5.53, 10.56), (3.73, 12.81), (0, 13.84), (0, 17.89), (11.49, 15.86), (6.91, 4.12)]
    road = shapely.MultiPolygon([shapely.Polygon(small), shapely.Polygon(lane)])
    low = shapely.box(-5, -5, 45, 25).difference(road)
    out = dict((k, g) for g, k in nm.no_slivers([(road, 1), (low, 2)]))
    assert abs(out[1].area - road.area) < 1.0
