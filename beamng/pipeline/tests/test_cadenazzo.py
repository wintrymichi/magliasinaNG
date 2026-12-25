"""cadenazzo.py and its parts: the Cantonale round the new traffic lights of Cadenazzo (Ticino zone ti_1_2)."""
import json
import math
import os

import cadenazzo
import cadenazzo_centro
import cadenazzo_kit as k
import cadenazzo_ovest
import cadenazzo_ponte
import cadenazzo_silo
import cadenazzo_strada as st
import cartelloni
import case_kit
import numpy as np
import pytest
import shapely
import traffic_lights
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
flat = lambda u, v: 206.0


def test_nothing_outside_cadenazzo(tmp_path, capsys):
    assert cadenazzo.cadenazzo_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod", [cadenazzo_ovest, cadenazzo_centro, cadenazzo_ponte, cadenazzo_silo, st])
def test_every_part_builds_with_its_pictures(mod, monkeypatch):
    """All cells inside the atlas (the first west part ran over it: wrong pictures), every material defined, no broken
    number in a corner."""
    monkeypatch.setitem(cadenazzo_ovest.GROUND, 0, flat) if isinstance(cadenazzo_ovest.GROUND, dict) else monkeypatch.setattr(cadenazzo_ovest, "GROUND", [flat])
    monkeypatch.setattr(st.Strada, "HEIGHT", staticmethod(flat))
    _, A = mod.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in k.materials("g", "art/shapes/g")}
    level = {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"}
    blds = [st.Strada] if mod is st else [cadenazzo_ovest.edificio(*b) for b in mod.BUILDINGS]
    for P in blds:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, None)
        assert b.outline().is_valid
        assert set(b.m.parts) | set(b.d.parts) <= known | level, (P.__name__, set(b.m.parts) | set(b.d.parts))
        for part in (*b.m.parts.values(), *b.d.parts.values()):
            assert np.isfinite(np.asarray(part[0], float)).all(), P.__name__


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "cadenazzo")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.affinity.translate(shapely.union_all(cadenazzo.footprints()), *k.ORIGIN)
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["cadenazzo"][0]).contains(want)


def test_no_billboard_of_the_automatic_step():
    assert cartelloni.in_square((5312, 17924), "ti_1_2") and not cartelloni.in_square((5312, 17924), "ti_1_1")


def test_heads_look_at_the_drivers_and_keep_clear_of_the_lanes():
    """Every junction has its heads, each looks against its traffic; no post stands in a lane, no beam hangs under 5 m."""
    _, A = st.textures()
    m, d = case_kit.Mesh(k.FRAME), case_kit.Mesh(k.FRAME)
    st.arredo(m, d, A, flat)
    heads = [q for q in k.LAMPS if q[2] == "rosso"]
    assert len(heads) == 21 and len(k.LAMPS) == 63
    for at, n, _, _ in heads:
        assert abs(math.hypot(*n) - 1) < 1e-6 and at[2] - 206 > 2.3
        if at[2] - 206 > 4.0:                            # over the lanes
            assert at[2] - 0.8 - 206 > 5.0
    aps = json.load(open(os.path.join(DATI, "semafori_aggiunti.json"), encoding="utf-8"))["junctions"][1:]
    ap = [{"pos": [*traffic_lights.lv95_to_local(*a["at"]), 206.0], "look": [math.sin(math.radians(a["heading"])), math.cos(math.radians(a["heading"]))],
           "name": f"{i}{j}"} for i, q in enumerate(aps) for j, a in enumerate(q["approaches"])]
    lenses = [{"at": list(p), "dir": [-n[0], -n[1]], "lamp": c, "arrow": a} for p, n, c, a in k.LAMPS]
    got = traffic_lights.hand_lenses(ap, lenses)
    assert all(a is not None for a, _ in got)
    assert {a["name"] for a, _ in got} == {a["name"] for a in ap}          # every approach has its light


def test_paint_lies_on_the_lanes():
    p = st.Paint()
    st.paint_ffs(p)
    st.paint_centro(p)
    st.paint_ponte(p)
    assert all(g.is_valid and not g.is_empty for g in p.white + p.yellow)
    assert len(p.yellow) >= 8
    # an arrow painted for a heading points along it
    q = st.Paint()
    q.arrow("straight", (0, 0), 90)
    assert q.white[0].bounds[2] > 4 and abs(q.white[0].centroid.y) < 0.2


def test_deck_is_level_with_the_ring():
    from road_mesh import TriSurface
    a = np.linspace(0, 2 * math.pi, 65)
    x0, y0 = k.ORIGIN[0] + st.FFS[0], k.ORIGIN[1] + st.FFS[1]
    z = lambda x, y: 206 + 0.01 * (x - x0) + 0.004 * (y - y0)
    ring = lambda r: np.column_stack([x0 + r * np.cos(a), y0 + r * np.sin(a), z(x0 + r * np.cos(a), y0 + r * np.sin(a))])
    I, O = ring(8.0), ring(16.0)
    S = TriSurface(np.array([t for i in range(64) for t in ((I[i], O[i], O[i + 1]), (I[i], O[i + 1], I[i + 1]))]))
    T = st.deck(S)
    P = T.reshape(-1, 3)
    assert np.abs(P[:, 2] - z(P[:, 0], P[:, 1])).max() < 0.012
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    assert (n[:, 2] > 0).all()


def test_ai_roads_meet_in_the_middle(tmp_path):
    lv = tmp_path / "levels" / st.LEVEL_NAME / "main" / "MissionGroup" / "AIRoads"
    lv.mkdir(parents=True)
    c = np.array(k.ORIGIN) + st.FFS
    road = lambda n, P, **o: {"class": "DecalRoad", "name": n, "nodes": [[c[0] + x, c[1] + y, 206.0, 7.0] for x, y in P], **o}
    rows = [road("r1", [(12, 0), (0, 12)], oneWay=True), road("r2", [(0, 12), (12, 0)], oneWay=True),
            road("out", [(12, 0), (35, 2)], oneWay=True), road("in", [(35, 2), (12, 0)], oneWay=True),
            road("west", [(-55, -2), (-12, 0)], oneWay=True, gatedRoad=True), road("on", [(35, 2), (90, 2)])]
    (lv / "items.level.json").write_text("\n".join(map(json.dumps, rows)) + "\n")
    assert st.ai_roads(str(tmp_path)) == 2
    out = [json.loads(l) for l in (lv / "items.level.json").read_text().splitlines()]
    assert {o["name"] for o in out} == {"on", "cadenazzo_ffs_E", "cadenazzo_ffs_W"}
    e, w = (next(o for o in out if o["name"].endswith(s)) for s in ("_E", "_W"))
    assert e["nodes"][-1] == w["nodes"][-1] and e["nodes"][0][:2] == [c[0] + 35, c[1] + 2]
    assert not e.get("oneWay") and w["oneWay"] and "gatedRoad" not in w
