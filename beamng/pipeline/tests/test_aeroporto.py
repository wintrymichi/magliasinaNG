"""aeroporto.py and its parts: the airport of Lugano at Agno (Ticino zone ti_0_0 and the Malcantone level)."""
import json
import os

import aeroporto
import aeroporto_aerei as aa
import aeroporto_case as ac
import aeroporto_pista as ap
import cadenazzo_kit as k
import case_kit
import lugano_sud_kit as L
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
SHARED = {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"}


@pytest.fixture(scope="module")
def slab():
    return ap.Slab()


def sound(mesh, known):
    """Every material defined, no broken number, as many corners in each list of a part."""
    assert mesh.parts and set(mesh.parts) <= known, set(mesh.parts) - known
    for name, part in mesh.parts.items():
        assert all(np.isfinite(np.asarray(p, float)).all() for p in part[0]), name
        assert len({sum(np.asarray(q).size // w for q in L) for L, w in zip(part, (3, 3, 2, 4))}) == 1, name


def known():
    return {m["name"].replace("mp_g_", "mp_kit_") for m in L.materials("g", "art/shapes/g")} | SHARED


def test_nothing_outside_agno(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(zone_steps, "here", lambda *a, **q: False)
    assert aeroporto.aeroporto_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_the_slab_is_whole_and_almost_flat(slab):
    assert slab.poly.is_valid and 80000 < slab.poly.area < 95000
    x, y = np.array(slab.poly.representative_point().coords[0])
    assert 270 < float(slab.z(np.array([x]), np.array([y]))[0]) < 282


def test_the_houses_stand_beside_the_runway_not_on_it():
    a, b = np.array(ap.O), np.array(ap.O) + np.array(ap.T) * 1412.6
    runway = shapely.LineString([a, b]).buffer(16, cap_style="flat")
    assert not any(f.intersects(runway) for f in aeroporto.footprints())


@pytest.mark.parametrize("which", ["case", "aerei"])
def test_the_pieces_build_with_their_pictures(slab, monkeypatch, which):
    height = lambda x, y: slab.z(np.atleast_1d(x), np.atleast_1d(y)) if np.ndim(x) else float(slab.z(np.array([x]), np.array([y]))[0])
    monkeypatch.setattr(ac, "GROUND", [height])
    _, A = (ac if which == "case" else aa).textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    if which == "aerei":
        m, d = case_kit.Mesh(L.FRAME), case_kit.Mesh(L.FRAME)
        aa.tutto(m, d, A, height)
        sound(m, known())
        sound(d, known())
        return
    for cls in ac.pezzi(slab.poly):
        b = cls()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, None)
        assert b.outline().is_valid
        for x in (b.m, b.d):
            if x.parts:
                sound(x, known())


def test_the_places_file_holds_the_footprints():
    rows = [q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "aeroporto"]
    there, want = shapely.union_all([shapely.Polygon(q["poly"]) for q in rows]), shapely.union_all(aeroporto.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["aeroporto"][0]).contains(want)
