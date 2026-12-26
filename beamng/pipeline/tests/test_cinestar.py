"""cinestar.py and its parts: the Cinestar cinema of Lugano (Ticino zone ti_1_0)."""
import json
import os

import case_kit
import cinestar
import cinestar_intorno
import cinestar_palazzo
import numpy as np
import pytest
import shapely
import trevano_kit as t
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dati")


def test_nothing_outside_lugano(tmp_path, capsys):
    assert cinestar.cinestar_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod", [cinestar_palazzo, cinestar_intorno])
def test_every_part_builds_with_its_pictures(mod, monkeypatch):
    monkeypatch.setattr(t, "GROUND", [lambda x, y: 298.8])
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
    p = next(q for q in json.load(open(os.path.join(DATI, "luoghi_ticino.json"), encoding="utf-8"))["places"] if q["kind"] == "cinestar")
    there = shapely.union_all([shapely.Polygon(q) for q in (p["poly"], *p["more"])])
    want = shapely.union_all(cinestar.footprints())
    assert there.symmetric_difference(want).area < 0.02 * want.area
    assert shapely.box(*zone_steps.PLACES["cinestar"][0]).contains(want)


def test_the_neighbours_of_another_step_are_left_alone():
    """The arena and the sports hall south and west of the cinema belong to the step lugano_tre."""
    arena = shapely.Polygon([(7263, 3681), (7209, 3536), (7094, 3579), (7148, 3724)])
    hall = shapely.Polygon([(7268, 3688), (7159, 3729), (7179, 3782), (7193, 3777), (7190, 3770), (7191, 3768), (7285, 3733)])
    for m in cinestar.parts().values():
        for b in m.BUILDINGS:
            cut = shapely.transform(b().outline(), lambda q, F=b.F: F.W(q[:, 0], q[:, 1], 0)[:, :2])
            assert not cut.intersects(arena) and not cut.intersects(hall), b.__name__


def test_the_writing_is_a_parody_and_rises():
    a = np.asarray(cinestar_palazzo.scritta())[..., 3] > 128
    x = np.nonzero(a)[1]
    low = [np.nonzero(a[:, c:c + 60].any(1))[0].max() for c in (60, a.shape[1] - 100)]
    assert low[1] < low[0] and x.max() - x.min() > 0.8 * a.shape[1]


def test_the_lane_and_the_stairs_are_free_of_garden_walls(tmp_path):
    """The walls of the survey in the lane go, the ones beyond stay, and a second run finds nothing."""
    import bng
    d = tmp_path / "levels" / cinestar.LEVEL_NAME
    (d / "main" / "MissionGroup" / "walls").mkdir(parents=True)
    mb = bng.MeshBuilder()
    for x, y in ((7256.6, 3783.3), (7265.3, 3780.5), (7225.0, 3830.0)):
        mb.add("w", [(x - 1, y, 299), (x + 1, y, 299), (x + 1, y, 300), (x - 1, y, 299), (x + 1, y, 300), (x - 1, y, 300)], np.zeros((6, 2)))
    mb.write_dae(str(d / "w.dae"), name="w", origin=(7200, 3800, 0))
    (d / "main" / "MissionGroup" / "walls" / "items.level.json").write_text(
        json.dumps({"class": "TSStatic", "shapeName": f"/levels/{cinestar.LEVEL_NAME}/w.dae", "position": [7200, 3800, 0]}) + "\n")
    assert cinestar.clear_walls(str(tmp_path)) == 4
    assert cinestar.clear_walls(str(tmp_path)) == 0
