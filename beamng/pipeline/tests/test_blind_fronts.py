"""Fronts for buildings without openings (blind_fronts.py) and the register behind them (building_register.py)."""
import types
import numpy as np
import pytest
import shapely
import blind_fronts as bf
import building_register as br

UV = {k: [(0, 0), (1, 0), (1, 1), (0, 1)] for k in ("window0", "window1", "window2", "window3", "window_plain", "louvre", "roller", "door", "door_glass",
                                                   "door_metal", "gate", "glazing")}


class Quads:
    def __init__(self):
        self.b = []

    def block(self, mat, P, uv, c, level=0):
        self.b.append((mat, P, level))


def box(w, d, h, at=(40000.0, -30000.0)):
    """Upright walls of a box and their outward normals."""
    c = np.array([(0, 0), (w, 0), (w, d), (0, d)], float) + at
    t, n = [], []
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        m = np.array([(b - a)[1], -(b - a)[0], 0]) / np.linalg.norm(b - a)
        p, q, r, s = (*a, 0), (*b, 0), (*b, h), (*a, h)
        t += [(p, q, r), (p, r, s)]
        n += [m, m]
    return np.array(t, float), np.array(n, float), shapely.Polygon(c)


def front(use, w=24, d=14, h=9.5, floors=3, over=lambda P, z: 0.0, stone=False, busy=np.zeros((0, 3))):
    t, n, hull = box(w, d, h)
    X = types.SimpleNamespace(uv=UV, new_uv=UV, ground=lambda x, y: 0.0, roofed=types.SimpleNamespace(over=over),
                              road_at=lambda c: np.array([0.0, -1.0]))
    q = Quads()
    f = bf.Front(X, q, "k", hull, t, n, busy, use, floors, 2014, stone, "atlas", "lit", "trim")
    return f, f.draw(), q


@pytest.mark.parametrize("use,area,tall,kind", [
    (1122, 455, 13.7, "home"), (1251, 900, 8, "hall"), (1230, 700, 9, "office"), (1263, 900, 9, "public"), (1265, 800, 9, "gym"), (1242, 90, 3, "garage"),
    (1271, 90, 5, "farm"), (1272, 200, 12, "church"), (1274, 18, 3, "tech"), (0, 900, 7, "hall"), (0, 60, 3, "garage"), (0, 10, 3, "-small"),
    (0, 90, 1.5, "-low"), (1272, 30, 20, "-tower")])
def test_kind(use, area, tall, kind):
    assert bf.kind_of(use, area, tall, False, 0) == kind


def test_tank_stays_blank():
    p = shapely.Point(0, 0).buffer(8)
    assert bf.kind_of(1252, p.area, 9, False, 0, p, 32) == "-round"


def test_flats_get_windows_on_every_floor_and_a_door_to_the_road():
    f, new, q = front(1122)
    win = [p for p, *_, k in new if k.startswith("window")]
    assert len({round(p[2] / 3) for p in win}) == 3
    assert len({tuple(np.round(n, 1)) for _, n, _, k in new if k.startswith("window")}) == 4
    door = [n for _, n, _, k in new if k == "door_glass"]
    assert len(door) == 1 and door[0] @ [0, -1, 0] > 0.99
    assert {v for *_, v in q.b} == {0, 1, 2, 4}                             # seen from near, from the street, from afar


def test_openings_lie_on_the_walls_and_do_not_overlap():
    for use in (1122, 1220, 1230, 1251, 1263, 1265, 1242, 1271):
        f, new, _ = front(use, floors=2 if use != 1122 else 3)
        assert new, use
        for i, (p, n, s, _) in enumerate(new):
            e = np.array([-n[1], n[0], 0])
            assert abs(shapely.Point(p[:2]).distance(f.hull.exterior)) < 0.05 and p[2] + s[1] / 2 < 9.5
            for p2, n2, s2, _ in new[:i]:
                if n @ n2 > 0.9:
                    assert abs((p - p2) @ e) > (s[0] + s2[0]) / 2 - 0.01 or abs(p[2] - p2[2]) > (s[1] + s2[1]) / 2 - 0.01


def test_hall_has_a_gate_and_a_band_of_glass():
    _, new, _ = front(1251, 40, 25, 8, 1)
    assert {"gate", "ribbon"} <= {k for *_, k in new}


def test_wall_against_a_neighbour_stays_blank_below_its_roof():
    y = -30000.0 + 14
    over = lambda P, z: float(np.mean((P[:, 1] > y) & (z < 5)))              # a neighbour of 5 m behind the house
    _, new, _ = front(1122, over=over)
    back = [p[2] - s[1] / 2 for p, n, s, _ in new if n[1] > 0.9]
    assert back and min(back) > 5


def test_enclosed():
    f, new, _ = front(1122, over=lambda P, z: 1.0)
    assert f.kind == "-enclosed" and not new


def test_register(tmp_path):
    rows = [(100.0, 200.0, 1251, 1, 1990, 500), (130.0, 200.0, 1110, 2, 0, 90)]
    br.write(rows, tmp_path / "r.npz")
    r = br.Register(tmp_path / "r.npz")
    assert r.of(shapely.box(90, 190, 110, 210)) == (1251, 1, 1990)
    assert r.of(shapely.box(127, 190, 140, 199)) == (1110, 2, 0)          # 1 m beside it
    assert r.of(shapely.box(0, 0, 10, 10)) == (0, 0, 0)
