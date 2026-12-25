"""cpt_locarno.py and its parts: the technical school of Locarno and the houses round it (Ticino zone ti_m1_2)."""
import json
import os

import case_kit
import cpt_case
import cpt_fiera
import cpt_kit as c
import cpt_locarno
import cpt_pronto
import cpt_scuola
import numpy as np
import pytest
import shapely
import zone_steps
from case_kit import FLAT_MAT, PLASTER, ROOF
from PIL import ImageFont

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")
MODS = [cpt_scuola, cpt_pronto, cpt_fiera, cpt_case]


def test_nothing_outside_locarno(tmp_path, capsys):
    assert cpt_locarno.cpt_locarno_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod", MODS)
def test_every_part_builds_with_its_pictures(mod):
    """All cells inside the atlas, every material defined, no broken number in a corner."""
    _, A = mod.textures()
    assert all(0 <= min(q) and max(q) <= 1 for q in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in mod.materials("g", "art/shapes/g")}
    for E in getattr(mod, "SHAPES", mod.BUILDINGS):
        b = E()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, lambda x, y: 200.6)
        assert b.outline().is_valid
        assert set(b.m.parts) | set(b.d.parts) <= known | {PLASTER, ROOF, FLAT_MAT, "bld_roof_metal"}, E.__name__
        for part in (*b.m.parts.values(), *b.d.parts.values()):
            assert np.isfinite(np.asarray(part[0], float)).all(), E.__name__


@pytest.mark.parametrize("mod, cell", [(cpt_scuola, "cpt"), (cpt_pronto, "ambulanza"), (cpt_fiera, "nome")])
def test_the_letters_are_not_cut_off(mod, cell):
    """The first renders read ENTRO PROFESSIONALE TECNIC: the text was wider than its picture."""
    if "DejaVu" in case_kit.font(case_kit.INTER_B, 20).path or not isinstance(case_kit.font(case_kit.INTER_B, 20), ImageFont.FreeTypeFont):
        pytest.skip("the wider stand-in font")
    _, A = mod.textures()
    u0, v0, u1, v1 = (round(q * A.S) for q in A.cells[cell])
    a = np.asarray(A.im.crop((u0, A.S - v1, u1, A.S - v0)))[..., 3]
    assert a.max() > 200 and not a[:, 0].any() and not a[:, -1].any()


def test_the_places_file_holds_the_footprints():
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "cpt_locarno")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(cpt_locarno.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["cpt_locarno"][0]).contains(want)


def test_the_footbridge_reaches_the_square():
    """The door is in the middle of the front, and the edge of the square lies 5 to 9 m before it."""
    s = cpt_scuola.FRONT
    edge = shapely.LineString([cpt_scuola.uv(p) for p in cpt_scuola.SQUARE[:2]])
    d = edge.distance(shapely.Point(*s.uv(s.L / 2)))
    assert 5 < d < 9
    assert not shapely.Polygon([cpt_scuola.uv(p) for p in cpt_scuola.SQUARE]).intersects(shapely.Polygon(cpt_scuola.HALL))


def test_the_frames_are_level_coordinates():
    x, y, _ = cpt_scuola.F.W(0, 0, 0)
    assert abs(x - (c.BASE[0] + 262.6)) < 1e-6 and abs(y - (c.BASE[1] + 155)) < 1e-6
