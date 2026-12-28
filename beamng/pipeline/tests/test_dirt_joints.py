"""dirt_joints.py: ridges come down, holes are filled, points of earth in the asphalt get asphalt; the rest stays."""
import numpy as np
import dirt_joints as dj
from road_humps import Mesh
from road_mesh import TriSurface


def sheet(x0, y0, x1, y1, z=lambda x, y: 0.0 * x, step=1.0, skip=()):
    out = []
    for x in np.arange(x0, x1, step):
        for y in np.arange(y0, y1, step):
            if (x, y) in skip:
                continue
            c = np.array([[x, y], [x + step, y], [x + step, y + step], [x, y + step]])
            p = np.column_stack([c, z(c[:, 0], c[:, 1])])
            out += [p[[0, 1, 2]], p[[0, 2, 3]]]
    return np.array(out)


def ridge(x, y):
    return np.where((y > 4.5) & (x > 3.5) & (x < 7.5), 1.0, 0.1)


def test_a_ridge_comes_down_to_its_road():
    T = sheet(0, 0, 12, 5, ridge)
    M = Mesh(T, np.ones(len(T), bool), np.ones(len(T), bool))
    dz, rep = dj.lowered(M, M.V[:, 2], np.zeros(len(M.V)), M.road)
    z = M.V[:, 2] + dz
    assert rep["ridges"] == 1 and (dz <= 0).all() and z.max() < 0.4 and z.min() > 0.09


def test_paved_ground_and_a_bank_that_carries_the_road_stay():
    T = sheet(0, 0, 12, 5, ridge)
    M = Mesh(T, np.ones(len(T), bool), np.zeros(len(T), bool))
    assert not dj.lowered(M, M.V[:, 2], np.zeros(len(M.V)), M.road)[0].any()
    M = Mesh(T, np.ones(len(T), bool), np.ones(len(T), bool))
    assert not dj.lowered(M, M.V[:, 2], M.V[:, 2] - 0.1, M.road)[0].any()              # the terrain rises with it


def flat(x, y):
    return np.zeros(len(np.atleast_1d(x)))


def shut(x, y):
    return np.zeros(len(np.atleast_1d(x)), bool)


def test_a_hole_is_filled_and_a_point_gets_asphalt():
    earth = sheet(20, 20, 40, 30, skip=((25, 25), (26, 25)))
    road = sheet(20, 30, 40, 38, skip={(x, y) for x in (30, 31, 32) for y in (30, 31, 32)})
    point = sheet(30, 30, 33, 33)
    T = np.concatenate([earth, point, road])
    un = np.arange(len(T)) < len(earth) + len(point)
    fill, cover, polys, rep = dj.holes_and_points(T, un * 1, TriSurface(T), flat, shut)

    def area(q):
        return float(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 2].sum() / 2)
    assert rep["holes"] == 1 and 1.8 < area(fill) < 2.6
    assert len(polys) == 1 and 7.0 < area(cover) < 9.6 and cover[:, :, 1].min() > 29.5


def test_a_long_verge_between_two_roads_stays_earth():
    T = np.concatenate([sheet(20, 20, 50, 23), sheet(20, 16, 50, 20), sheet(20, 23, 50, 27)])
    un = np.arange(len(T)) < 180
    assert dj.holes_and_points(T, un * 1, TriSurface(T), flat, shut)[3] == {"holes": 0, "points": 0, "lanes": 0}


def test_wear_goes_under_the_earth_only(monkeypatch):
    import types
    T = np.concatenate([sheet(20, 20, 30, 30), sheet(30, 20, 40, 30)])
    un = np.arange(len(T)) < 200
    W = np.array([[25.0, 25.3, 0.01], [30.0, 25.3, 0.01], [35.0, 25.3, 0.01], [25.0, 25.3, 5.0]])
    got = []
    monkeypatch.setattr(dj, "moved", lambda zi, s, change: got.append(change(W, True, None, None)[0]))
    wear = types.SimpleNamespace(file="art/shapes/roads/road_wear_+00_+00.cdae")
    L = types.SimpleNamespace(shapes=[wear, types.SimpleNamespace(file="art/shapes/roads/road_m0.cdae")], others=[], zi=None)
    assert dj.sink_wear(L, TriSurface(T), un, {}) == 1
    assert len(got) == 1 and got[0].tolist() == [-dj.SINK, 0, 0, 0]


def test_a_paved_road_eaten_by_a_dirt_road_gets_its_width_back():
    road = sheet(0, 0, 80, 5, skip={(x, y) for x in range(40, 46) for y in range(3)})
    earth = np.concatenate([sheet(0, -4, 80, 0), sheet(40, 0, 46, 3)])
    T = np.concatenate([earth, road])
    un = np.arange(len(T)) < len(earth)
    S = TriSurface(T)
    line = np.array([[0.5, 2.5, 0, 4.6], [79.5, 2.5, 0, 4.6]])
    lanes, roads = dj.carriageways([line], S, un * 1)
    assert roads == 1 and len(lanes) == 1
    _, cover, _, rep = dj.holes_and_points(T, un * 1, S, flat, shut, lanes)
    got = np.cross(cover[:, 1] - cover[:, 0], cover[:, 2] - cover[:, 0])[:, 2].sum() / 2
    assert 16.5 < got < 20 and cover[:, :, 1].min() > -0.4
    dirt = np.array([[0.5, -2.0, 0, 3.0], [79.5, -2.0, 0, 3.0]])
    assert dj.carriageways([dirt], S, un * 1) == ([], 0)


def test_a_gravel_yard_at_a_road_stays_gravel():
    road = sheet(0, 0, 40, 5)
    yard = sheet(40, -6, 60, 12)
    T = np.concatenate([yard, road])
    un = np.arange(len(T)) < len(yard)
    line = np.array([[0.5, 2.5, 0, 4.6], [50.0, 2.5, 0, 4.6]])
    assert dj.carriageways([line], TriSurface(T), un * 1) == ([], 0)


def test_yards_of_gravel_are_no_asphalt():
    assert [dj.kinds(m) for m in ("mp_hard_gravel", "mp_path_dirt", "mp_road_asphalt_fresh", "mp_path_paved", "mp_hard_sett")] == [1, 1, 0, 0, 2]
