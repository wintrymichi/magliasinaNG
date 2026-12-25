"""mendrisio.py and its parts: the KFG, the FoxTawn and its casino at Mendrisio (Ticino zone ti_1_m2)."""
import json
import os

import cadenazzo_kit as k
import case_kit
import mendrisio
import mendrisio_foxtown as fox
import mendrisio_kfc as kfc
import numpy as np
import pytest
import shapely
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")


def test_nothing_outside_mendrisio(tmp_path, capsys):
    assert mendrisio.mendrisio_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod, cls, z0", [(kfc, kfc.Kfc, 317.0), (fox, fox.Foxtown, 312.0)])
def test_every_part_builds_with_its_pictures(mod, cls, z0, monkeypatch):
    """All cells inside the atlas, every material defined, no broken number in a corner."""
    import mendrisio_casino as cas
    for m in (mod, cas):
        monkeypatch.setitem(m.GROUND, 0, lambda u, v: z0) if isinstance(m.GROUND, dict) else monkeypatch.setattr(m, "GROUND", [lambda u, v: z0])
    _, A = mod.textures()
    assert all(0 <= min(c) and max(c) <= 1 for c in A.cells.values())
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in k.materials("g", "art/shapes/g")}
    level = {k.PLASTER, k.ROOF, case_kit.FLAT_MAT, "bld_roof_metal"}
    b = cls()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, None)
    assert b.outline().is_valid
    assert set(b.m.parts) | set(b.d.parts) <= known | level
    for part in (*b.m.parts.values(), *b.d.parts.values()):
        assert np.isfinite(np.asarray(part[0], float)).all()


def test_the_places_file_holds_the_footprints():
    there = {q["name"]: shapely.Polygon(q["poly"]) for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "mendrisio"}
    assert set(there) == {"mendrisio_kfc", "mendrisio_foxtown"}
    for name, g in mendrisio.footprints().items():
        want = shapely.Polygon(g.exterior)                  # the file has outer rings only
        assert there[f"mendrisio_{name}"].symmetric_difference(want).area < 0.02 * want.area
        assert shapely.box(*zone_steps.PLACES["mendrisio"][0]).contains(want)


def test_letters_stay_in_their_picture():
    """A name wider than its cell lost its first letter: the size goes down instead."""
    im = np.asarray(fox.lettere("Casinò\nAMMIRALIO", 300, 200, (20, 20, 20), 90))[..., 3]
    assert im.any() and not im[:, :4].any() and not im[:, -4:].any()


def test_boulders_lie_on_the_bank_and_out_of_the_water():
    rocks = [p for p in mendrisio.piante() if p[0].startswith("italy_rock")]
    assert len(rocks) == 34
    assert all(abs(u - 50.05) >= 1.9 and -6.0 <= v <= -3.2 for _, u, v, _, _ in rocks)
    assert fox.monte(50.05, -3.0) == 3.0 and fox.monte(50.05, -6.0) == 0 and fox.monte(56.5, -3.0) == 0
