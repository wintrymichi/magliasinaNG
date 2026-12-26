"""icec.py and its parts: the school of commerce of Bellinzona and what stands round it (Ticino zone ti_1_3)."""
import json
import os

import case_kit
import icec
import icec_dintorni
import icec_kit as k
import icec_passerella
import icec_scuola
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")


def test_nothing_outside_bellinzona(tmp_path, capsys):
    assert icec.icec_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod", [icec_scuola, icec_dintorni, icec_passerella])
def test_every_part_builds_with_its_pictures(mod, monkeypatch):
    """All cells inside the atlas, every material defined, no broken number in a corner."""
    monkeypatch.setitem(k.GROUND, 0, lambda u, v: 224.5) if isinstance(k.GROUND, dict) else monkeypatch.setattr(k, "GROUND", [lambda u, v: 224.5])
    _, A = mod.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in k.materials("g", "art/shapes/g")}
    known |= {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"}
    for P in (k.edificio(*b) for b in mod.BUILDINGS):
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, None)
        assert b.outline().is_valid
        assert set(b.m.parts) | set(b.d.parts) <= known, (P.__name__, (set(b.m.parts) | set(b.d.parts)) - known)
        for part in (*b.m.parts.values(), *b.d.parts.values()):
            assert np.isfinite(np.asarray(part[0], float)).all(), P.__name__


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "icec")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.affinity.translate(shapely.union_all(icec.footprints()), *k.ORIGIN)
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["icec"][0]).contains(want)
