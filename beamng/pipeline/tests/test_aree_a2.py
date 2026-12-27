"""aree_a2.py and its parts: the service areas of the A2 (Ticino zones ti_1_2, ti_1_3 and ti_1_m2)."""
import json
import os

import aree_a2
import aree_a2_coldrerio
import aree_a2_kit as a
import case_kit
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
AREAS = aree_a2.areas()
PLACES = {q["name"].split("_")[2]: q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "aree_a2"}


@pytest.fixture(scope="module")
def drawn():
    """{area: (materials used, [corners], [refuel points])} of every area on flat ground."""
    out = {}
    for name, (blds, _, oz, *_) in AREAS.items():
        a.c.GROUND[0] = lambda x, y, oz=oz: float(oz)
        a.KIT.clear()
        mats, V = set(), []
        _, A = AREAS[name][1]()
        for q in blds:
            b = a.c.edificio(*q, 0.3, 1.5)()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, None)
            assert b.outline().is_valid and b.outline().geom_type == "Polygon", (name, q[0])
            for M in (b.m, b.d):
                mats |= set(M.parts)
                V += [np.asarray(p[0], float).reshape(-1, 3) for p in M.parts.values()]
        assert all(0 <= min(q) and max(q) <= 1 for q in A.cells.values())
        out[name] = mats, np.concatenate(V), [p[0] for _, _, L in a.KIT for p in L]
    return out


def test_nothing_elsewhere(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(aree_a2.luoghi, "places", lambda kind=None: [])
    assert aree_a2.aree_a2_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("name", AREAS)
def test_every_area_builds(name, drawn):
    mats, V, pumps = drawn[name]
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in a.materials("g", "art/shapes/g")}
    assert mats <= known | {a.PLASTER, case_kit.ROOF, case_kit.FLAT_MAT, a.ASFALTO, *(m for m in mats if m.startswith("bld_"))}
    assert np.isfinite(V).all()
    x0, y0, x1, y1 = AREAS[name][3]
    assert ((V[:, :2] > (x0, y0)) & (V[:, :2] < (x1 + 20, y1))).all()
    assert len(pumps) >= 20 and shapely.box(x0, y0, x1, y1).covers(shapely.MultiPoint(pumps))


@pytest.mark.parametrize("name", AREAS)
def test_the_places_file_holds_the_footprints(name):
    p = PLACES[name]
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p.get("more", []))])
    want = shapely.union_all(aree_a2.outlines(name))
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert any(shapely.box(*b).contains(want) for b in zone_steps.PLACES["aree_a2"])


def test_the_ramp_of_coldrerio_is_smooth():
    """The two edges side by side, no slope over 8 % along it or across."""
    W, E = (np.array(q) for q in aree_a2_coldrerio.RAMPA_O)
    assert len(W) == len(E)
    for P, Q in ((W[:-1], W[1:]), (E[:-1], E[1:]), (W, E)):
        d = Q - P
        assert (np.abs(d[:, 2]) / np.hypot(d[:, 0], d[:, 1])).max() < 0.08


def test_old_stations_go_and_others_stay(tmp_path):
    lv = tmp_path / "levels" / aree_a2.LEVEL_NAME
    (lv / "facilities").mkdir(parents=True)
    d = lv / "main" / "MissionGroup" / "props" / "fuel"
    d.mkdir(parents=True)
    rows = [{"name": "fuel_1", "position": [5, 5, 0]}, {"name": "fuel_1_pump0", "position": [6, 5, 0]}, {"name": "fuel_2_pump0", "position": [500, 5, 0]}]
    (d / "items.level.json").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (lv / "facilities" / "facilities.facilities.json").write_text(json.dumps({"gasStations": [{"name": "a", "pumps": [["fuel_1_pump0"]]}, {"name": "b", "pumps": [["fuel_2_pump0"]]}]}))
    (lv / "facilities.sites.json").write_text(json.dumps({"zones": [{"name": "fuel_1"}, {"name": "fuel_2"}]}))
    area = shapely.box(0, 0, 10, 10)
    assert aree_a2.clear_stations(str(tmp_path), area) == 2
    assert [json.loads(q)["name"] for q in (d / "items.level.json").read_text().splitlines()] == ["fuel_2_pump0"]
    assert [s["name"] for s in json.loads((lv / "facilities" / "facilities.facilities.json").read_text())["gasStations"]] == ["b"]
    assert [s["name"] for s in json.loads((lv / "facilities.sites.json").read_text())["zones"]] == ["fuel_2"]
    assert aree_a2.clear_stations(str(tmp_path), area) == 0
