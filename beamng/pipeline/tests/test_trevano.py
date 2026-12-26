"""trevano.py and its parts: the campus of Trevano (Ticino zone ti_1_0)."""
import json
import os

import case_kit
import numpy as np
import pytest
import shapely
import trevano
import trevano_centro
import trevano_cpt
import trevano_kit as t
import trevano_scuola
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")


def test_nothing_outside_trevano(tmp_path, capsys):
    assert trevano.trevano_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod,ground", [(trevano_cpt, 346.0), (trevano_centro, 344.0), (trevano_scuola, 347.0)])
def test_every_part_builds_with_its_pictures(mod, ground, monkeypatch):
    monkeypatch.setattr(t, "GROUND", [lambda x, y: ground])
    _, A = mod.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in t.materials("g", "art/shapes/g")}
    level = {t.sk.PLASTER, case_kit.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"}
    for P in mod.BUILDINGS + mod.GROUND_PARTS:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, None)
        assert b.outline().is_valid and b.outline().contains(b.plan)
        assert b.m.parts, P.__name__
        assert set(b.m.parts) | set(b.d.parts) <= known | level, (P.__name__, set(b.m.parts) | set(b.d.parts))
        for part in (*b.m.parts.values(), *b.d.parts.values()):
            assert np.isfinite(np.asarray(part[0], float)).all(), P.__name__


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "trevano")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(trevano.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["trevano"][0]).contains(want)


def test_no_window_in_the_slope():
    """campate() leaves out the bays whose ground stands half a metre over the sill."""
    class S:
        got = []
        uv = staticmethod(lambda x, o: (x, o))

        def fill(self, m, A, c, b, o):
            self.got.append(b.bounds[:2])
    t.campate(None, None, S(), 0, 9, 3, [(0, 2), (3, 5)], lambda i, j: "x", z=lambda u, v: 0.3 * u)
    assert S.got == [(0, 0), (0, 3), (3, 3), (6, 3)]


def test_the_forest_makes_room(tmp_path):
    """A tree goes a metre from the walls, a plant only inside them."""
    d = tmp_path / "levels" / trevano.LEVEL_NAME / "forest"
    d.mkdir(parents=True)
    rows = "".join(json.dumps({"pos": [x, 5.0, 0.0]}) + "\n" for x in (5.0, 10.5, 12.0))
    for n in ("tree_oak", "fern"):
        (d / f"{n}.forest4.json").write_text(rows)
    assert trevano.clear_forest(str(tmp_path), [shapely.box(0, 0, 10, 10)], shapely.Polygon()) == 3
    assert [len((d / f"{n}.forest4.json").read_text().splitlines()) for n in ("tree_oak", "fern")] == [1, 2]
