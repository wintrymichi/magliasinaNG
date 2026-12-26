"""citta.py: the houses of a city by rule."""
import gzip
import json
import os
import sys

import numpy as np
import pytest
import shapely

import cdae
import citta
import citta_disegni as art

sys.path.append(os.path.join(os.path.dirname(citta.__file__), "..", "ticino"))


def wall(a, b, z0, z1):
    """Seen from outside, a on the left."""
    a0, b0, b1, a1 = (*a, z0), (*b, z0), (*b, z1), (*a, z1)
    return [[a0, b0, b1], [a0, b1, a1]]


def block(x0, y0, x1, y1, z0, z1):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return np.array([t for i in range(4) for t in wall(c[i], c[(i + 1) % 4], z0, z1)], float)


@pytest.fixture
def town(monkeypatch):
    """Flat ground at 0; a house of 24 x 12 x 20 m, another one of the same height against its east wall."""
    P, Q = block(0, 0, 24, 12, -1, 20), block(24, 0, 40, 12, -1, 20)
    high = citta.Heights((-50, -50, 90, 60))
    for x0, x1 in ((-2, 24), (24, 42)):                        # roofs with an eaves of 2 m
        high.add(np.array([[[x0, -2, 20], [x1, -2, 20], [x1, 14, 20]], [[x0, -2, 20], [x1, 14, 20], [x0, 14, 20]]], float))
    solid = high.only_inside([citta.footprint(P), citta.footprint(Q)])
    monkeypatch.setattr(citta, "_S", dict(ground=lambda x, y: np.zeros(np.shape(x)), solid=solid, high=high,
                                          shops=(None, np.zeros((0, 3)))))
    return P, Q


def house(P, **rec):
    h = citta.House(P, citta.footprint(P), dict(gklas=1122, gbauj=1970, gbaup=None, gastw=6, garea=280) | rec)
    sh = citta.Sheet()
    return h, h.dress(sh), sh


@pytest.mark.parametrize("year,klas,kind", [(1900, 1122, "borgo"), (1930, 1122, "palazzo"), (1955, 1122, "dopoguerra"), (1970, 1122, "condominio"),
                                            (1990, 1122, "mattone"), (2015, 1122, "nuovo"), (1975, 1220, "ufficio")])
def test_kinds_have_windows_on_every_free_side(town, year, klas, kind):
    h, k, sh = house(town[0], gbauj=year, gklas=klas)
    assert k == kind and abs(h.height - 20) < 0.01 and len(h.F) == 4
    W = np.concatenate([t[0] for m in ("mp_citta_atlas", "mp_citta_lit") for t in sh.parts[0, m]])
    c = W.mean(1)
    assert (np.abs(c[:, 1]) < 1).sum() >= 40 and (np.abs(c[:, 1] - 12) < 1).sum() >= 40      # long walls, under eaves of 2 m
    assert (np.abs(c[:, 0]) < 1).any() and not (c[:, 0] > 23.9).any()                        # none on the wall between two houses
    assert W[:, :, 2].min() >= -0.01 and W[:, :, 2].max() < 20
    for level in (1, 2):                                       # the further levels: whole walls and strips
        assert sum(len(t[0]) for t in sh.parts[level, "mp_citta_rows"]) >= 20


def test_near_wall_is_cut_open_exactly_at_the_windows(town):
    h, _, sh = house(town[0], gbauj=1955)
    area = lambda T: np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2
    south = lambda T: T[(np.abs(T[:, :, 1]) < 1e-6).all(1)]
    near = area(south(np.concatenate([t[0] for t in sh.parts[0, "bld_plaster"]])))
    whole = area(south(np.concatenate([t[0] for t in sh.parts[2, "mp_citta_rows"]])))
    glass = np.concatenate([t[0] for m in ("mp_citta_atlas", "mp_citta_lit") for t in sh.parts[0, m]])
    glass = area(glass[(np.abs(glass[:, :, 1] - h.s["recess"]) < 0.2).all(1) & (glass[:, :, 1] > 0).all(1)])
    assert abs(whole - 24 * 21) < 0.5 and abs(near + glass - whole) < 0.5


def test_same_house_every_build(town):
    a, b = house(town[0])[2], house(town[0])[2]
    assert a.parts.keys() == b.parts.keys()
    assert all(np.array_equal(p[0], q[0]) for k in a.parts for p, q in zip(a.parts[k], b.parts[k]))


def test_tile_shape(town):
    h = house(town[0])[0]
    citta._S["tiles"] = {(0, 0): [h]}
    _, data, tri, kinds = citta._build((0, 0))
    d = cdae.decode(data)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    assert len(size) == 3 and size[0] > size[1] > size[2] == 2 and tri[0] > tri[1] > tri[2] > 0 and sum(kinds.values()) == 1
    names = {m["name"] for m in d["materials"]}
    assert names <= {m["name"] for m in citta.materials()} | {"bld_plaster"}
    assert {m for lv, m in house(town[0])[2].parts if lv == 2} == {"mp_citta_rows"}
    rows, _ = art.rows()
    x, y = int(citta.WHITE[0] * rows.width), int((1 - citta.WHITE[1]) * rows.height)
    assert rows.getpixel((x, y)) == (255, 255, 255)
    # far away the walls count for the house's foot and colour (farbld.py)
    import farbld
    roof, _, wp, _ = farbld.shape_parts(data, [64.0, 64.0, 0.0])
    assert len(roof) == 0 and abs(wp[:, 2].min() + 1) < 0.01


def test_owner_of_a_piece(town):
    P, Q = town
    seg = citta.Segments(np.concatenate([P, Q]), np.r_[np.full(len(P), 7), np.zeros(len(Q), int)])
    who, far = seg.owner(np.array([[10, -1.2, 8], [30, -1.2, 8], [10, -1.2, 25], [10, -9, 8]], float))
    assert who.tolist() == [2, 1, 0, 0] and abs(far[0] - 1.2) < 1e-6


def test_pictures_fit():
    r = art.rects()
    assert all(0 <= u0 < u1 <= 1 and 0 <= v0 < v1 <= 1 for k in r for u0, v0, u1, v1 in r[k])
    assert set(art.ROW_CELLS) == set(art.ROWS)
    for kind in ("borgo", "palazzo", "dopoguerra", "condominio", "mattone", "nuovo", "ufficio"):
        for i in range(30):
            s = citta.style(kind, citta.Dice(str(i)))
            assert s["win"][0] in art.MODULES and s["row"] in art.ROWS and s["wall"] in citta.WALL_TILE


def test_data_files():
    c = citta.cities()
    assert all(len(q["box"]) == 4 for q in c["cities"])
    for p in c["leave"]:
        assert shapely.Polygon(p["outline"]).is_valid if "outline" in p else shapely.box(*p["box"]).is_valid
    g = json.load(gzip.open(citta.GWR))
    assert g["columns"][:2] == ["x", "y"] and len(g["rows"]) > 10000
