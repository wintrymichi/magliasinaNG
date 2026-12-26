"""lane_clear: a gate where a wall stands across a lane, a tub on it gone as a whole, all the rest as it was."""
import numpy as np
import shapely
import cdae
import lane_clear as lc
import level_shapes as ls
import tunnel_passages as tp

ROAD = {"name": "tlm_1", "nodes": [[0, 0, 100, 4], [0, 60, 100, 4]]}


def event(**k):
    return {"kind": "wall", "road": "tlm_1", "at": [0, 30, 100], "length": 0.5, "value": 1.0, "width": 4.0, "speed": 8.33} | k


class Files:
    def __init__(self, data):
        self.data = data

    def read(self, name):
        return self.data


def run(P, T, change):
    s = ls.Shape("a.cdae", [0, 0, 0], None, None, "", None, None)
    new = ls.mended(Files(cdae.encode(P, T, material="m")), s, change)
    if new is None:
        return None
    a = cdae.mesh_arrays(cdae.finest_meshes(cdae.decode(new))[0])
    return a["verts"].astype(float)[a["indices"].astype(int).reshape(-1, 3)]


def box(x, y, r=0.4, z=100.0, h=1.0):
    P = np.array([[x + a * r, y + b * r, z + c * h] for c in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
    T = np.array([[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7], [4, 5, 6], [4, 6, 7]])
    return P, T


def test_the_gate_is_as_wide_as_the_lane_and_only_where_the_check_found_something():
    (band, zb, zt), = lc.gates([event(), event(kind="step"), event(width=1.6), event(road="other")], [ROAD])
    assert np.allclose(band.bounds, (-2, 28, 2, 32), atol=0.6) and abs(zb - 100.3) < 1e-6 and abs(zt - 103.4) < 1e-6


def test_a_wall_across_the_lane_gets_a_gate():
    g = lc.gates([event()], [ROAD])
    P = np.array([[-10, 30, 99.0], [10, 30, 99], [10, 30, 102], [-10, 30, 102]], float)
    F = run(P, np.array([[0, 1, 2], [0, 2, 3]]), tp.opened(g, shapely.STRtree([b[0] for b in g])))
    c = F.mean(1)
    assert not ((np.abs(c[:, 0]) < 1.9) & (c[:, 2] > 100.35)).any() and abs(tp.area(F) - (60 - 4 * 1.7)) < 0.2


def test_a_tub_in_the_lane_goes_whole_the_one_beside_it_stays():
    g = lc.gates([event()], [ROAD])
    (P, T), (Q, R) = box(1.8, 30), box(4.0, 30)
    F = run(np.r_[P, Q], np.r_[T, R + len(P)], lc.without(g, shapely.STRtree([b[0] for b in g])))
    assert len(F) == len(R) and F[:, :, 0].min() > 3.5
    assert run(Q, R, lc.without(g, shapely.STRtree([b[0] for b in g]))) is None


def test_a_face_without_a_surface_in_the_gate_goes_and_beside_it_stays():
    # Chiasso, ti_2_m3 12002, -16917: the top of a plinth as a line across the passage
    g = lc.gates([event()], [ROAD])
    P = np.array([[-10, 30, 101.0], [10, 30, 101], [0, 30, 101], [9, 40, 99], [12, 40, 99], [9, 40, 102], [9, 41, 99], [11, 41, 99], [10, 41, 99]], float)
    F = run(P, np.arange(9).reshape(-1, 3), tp.opened(g, shapely.STRtree([b[0] for b in g])))
    assert len(F) == 2 and F[:, :, 0].min() >= 9


def test_an_embankment_is_cut_as_wide_as_the_road_and_further_along():
    e = event(kind="low", width=8.2)
    (narrow, _, _), = lc.gates([e], [ROAD])
    (wide, _, _), = lc.gates([e], [ROAD], lc.RAIL_LANE, lc.RAIL_MORE)
    assert np.allclose(narrow.bounds[::2], (-2.2, 2.2)) and np.allclose(wide.bounds[::2], (-4.1, 4.1))
    assert wide.bounds[3] - wide.bounds[1] > narrow.bounds[3] - narrow.bounds[1] + 10
