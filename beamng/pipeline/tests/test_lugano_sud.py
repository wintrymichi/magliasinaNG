"""lugano_sud.py and its parts: the shopping centres of Grancia (Ticino zone ti_1_m1)."""
import json
import os

import case_kit
import lugano_sud
import lugano_sud_kit as c
import numpy as np
import pytest
import shapely
import stazioni_kit as sk
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
PARTS = lugano_sud.parts()
flat = lambda x, y: 295.0


def test_nothing_outside_grancia(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(lugano_sud.luoghi, "places", lambda kind=None: [])
    assert lugano_sud.lugano_sud_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("part", PARTS)
def test_every_part_builds_with_its_pictures(part, monkeypatch):
    """All cells inside the atlas, every material defined, no broken number in a corner."""
    monkeypatch.setattr(c, "GROUND", [flat])
    mod = PARTS[part]
    _, A = mod.textures()
    assert all(0 <= min(q) and max(q) <= 1 for q in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in c.materials("g", "art/shapes/g")}
    level = {c.PLASTER, case_kit.ROOF, case_kit.FLAT_MAT, sk.ASPHALT}
    for q in mod.BUILDINGS:
        b = c.edificio(*q)()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, None)
        assert b.outline().is_valid and b.outline().geom_type == "Polygon", q[0]
        assert set(b.m.parts) | set(b.d.parts) <= known | level, q[0]
        for p in (*b.m.parts.values(), *b.d.parts.values()):
            assert np.isfinite(np.asarray(p[0], float)).all(), q[0]


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "lugano_sud")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(lugano_sud.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["lugano_sud"][0]).contains(want)


def test_ramps_can_be_driven():
    """No ramp steeper than 27 %, no step in one: a car gets up to the roofs."""
    import lugano_sud_parco as p
    import lugano_sud_tondo as t
    tondo = [(*q, z) for q, z in zip(t.RAMPA, (295.4, 296.3, 297.35, 298.35, 299.0, t.DECK))]
    for L in (p.SALITA, p.SALITA_P, tondo):
        P = np.array([(x, y, z or 295.4) for x, y, z in L])
        d = np.diff(P, axis=0)
        assert (np.abs(d[:, 2]) / np.hypot(d[:, 0], d[:, 1])).max() < 0.27


def test_plants_inside_go_and_others_stay(tmp_path, monkeypatch):
    f = tmp_path / "levels" / lugano_sud.LEVEL_NAME / "forest"
    f.mkdir(parents=True)
    x, y = lugano_sud.footprints()[0].representative_point().coords[0]
    rows = [{"type": "tree_a", "pos": [x, y, 295.0]}, {"type": "tree_a", "pos": [x + 900, y, 295.0]}]
    (f / "tree_a.forest4.json").write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(lugano_sud, "Ground", lambda *a: flat)
    assert lugano_sud.clear_ground(str(tmp_path)) == (1, 0)
    assert [json.loads(q)["pos"][0] for q in (f / "tree_a.forest4.json").read_text().splitlines()] == [x + 900]
    assert lugano_sud.clear_ground(str(tmp_path)) == (0, 0)
