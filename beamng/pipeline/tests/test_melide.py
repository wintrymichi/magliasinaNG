"""melide.py and its parts: the Swissminiatur of Melide and the houses round it (Ticino zone ti_1_m1)."""
import json
import os

import cadenazzo_kit as k
import case_kit
import melide
import melide_case
import melide_mini
import melide_parco
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
flat = lambda x, y: np.full(np.shape(x), 273.0) if np.ndim(x) else 273.0


def built(cls, A):
    b = cls()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, None)
    return b


def names(mats):
    return {m["name"].replace("mp_g_", "mp_kit_") for m in mats("g", "art/shapes/g")}


def sound(b, known):
    """Every material defined, no broken number, as many corners in each list of a part."""
    for mesh in (b.m, b.d):
        assert set(mesh.parts) <= known, set(mesh.parts) - known
        for name, part in mesh.parts.items():
            assert all(np.isfinite(np.asarray(p, float)).all() for p in part[0]), name
            assert len({sum(np.asarray(q).size // w for q in L) for L, w in zip(part, (3, 3, 2, 4))}) == 1, name


def test_nothing_outside_melide(tmp_path, capsys):
    assert melide.melide_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_the_houses_build_with_their_pictures():
    _, A = melide_case.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    for row in melide_case.BUILDINGS:
        b = built(melide_case.building(*row), A)
        assert b.outline().is_valid, row[0]
        sound(b, names(k.materials) | {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"})


def test_the_park_builds_with_its_pictures(monkeypatch):
    monkeypatch.setattr(melide_parco.Parco, "HEIGHT", staticmethod(flat), raising=False)
    _, A = melide_parco.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    b = built(melide_parco.Parco, A)
    sound(b, names(melide_mini.materials) | {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"})
    assert melide_parco.SLABS


def test_the_lawn_stays_under_a_slab(monkeypatch):
    monkeypatch.setattr(melide_parco, "SLABS", [(shapely.box(0, 0, 4, 4), 272.9)])
    h = melide_parco.under_slabs(flat)(np.array([2.0, 9.0]), np.array([2.0, 9.0]))
    assert h == pytest.approx([272.83, 273.0])


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "melide")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(melide.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["melide"][0]).contains(want)
