"""lugano.py and its parts: Piazza della Riforma, the LAC and the lake promenade (Ticino zone ti_1_0)."""
import json, math
import numpy as np
import shapely
import bng
import cartelloni
import case_kit
import facciate
import lugano
import lugano_lac
import lugano_lago
import lugano_riforma
import optimize_level
import zone_steps


class Flat:
    def __call__(self, x, y):
        return 272.0


def test_nothing_outside_lugano(tmp_path, capsys):
    assert lugano.lugano_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_facades_look_away_from_their_house():
    """v (left of a to b) points out: the middle of the town hall lies behind each of its fronts."""
    c = np.array([6347.0, 1418.0, 0.0])
    for F in lugano_riforma.FACADES[:4]:
        assert F.F.uv(c)[1] < 0, F.__name__


def test_every_part_builds_with_its_textures():
    for mod, parts in ((lugano_riforma, lugano_riforma.FACADES), (lugano_lac, lugano_lac.PARTS)):
        files, A = mod.textures()
        mats = getattr(mod, "materials", facciate.materials)("g", "art/shapes/g")
        known = {m["name"].replace("mp_g_", "mp_kit_") for m in mats}
        for P in parts:
            b = P()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, Flat())
            assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known | {"mp_plaster", facciate.PLASTER}, P.__name__


def test_quay_and_trees_lie_in_the_box_of_the_step():
    box = shapely.box(*zone_steps.PLACES["lugano"][0])
    assert all(box.contains(shapely.Point(p)) for p in lugano_lago.QUAY)
    road = shapely.LineString([(6227, 1071), (6236, 1180)]).buffer(4.5)
    T = lugano_lago.tree_plan([road])
    assert 120 < len(T) < 260
    assert all(box.contains(shapely.Point(t[:2])) and not road.contains(shapely.Point(t[:2])) for t in T)
    rows = [t for t in T if t[2] < 6]
    assert min(math.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(rows) for b in rows[:i]) > 1.5


def test_planting_replaces_files_and_keeps_the_original(tmp_path, monkeypatch):
    """A cp -al copy shares its files with the released level: they must be replaced, never written in place."""
    lvl = tmp_path / "levels" / lugano_lago.LEVEL_NAME
    (lvl / "forest").mkdir(parents=True)
    (lvl / "art" / "forest").mkdir(parents=True)
    f = lvl / "forest" / "holm_oak.forest4.json"
    f.write_text(json.dumps({"pos": [6199.5, 998.3, 272.0], "type": "holm_oak"}) + "\n")
    (lvl / "art" / "forest" / "managedItemData.json").write_text("{}")
    keep = tmp_path / "original.json"
    keep.hardlink_to(f)
    monkeypatch.setattr(lugano_lago, "Ground", lambda *a: Flat())
    monkeypatch.setattr(lugano_lago, "carriageways", lambda root: [])
    n = lugano_lago.plant(str(tmp_path))
    rows = [json.loads(l) for g in (lvl / "forest").glob("*.json") for l in g.read_text().splitlines()]
    assert n == len(rows) > 150 and [6199.5, 998.3, 272.0] not in [r["pos"] for r in rows]
    assert "998.3" in keep.read_text() and len(keep.read_text().splitlines()) == 1
    assert set(json.loads((lvl / "art" / "forest" / "managedItemData.json").read_text())) == {"holm_oak", "tree_beech_small_d"}


def test_old_walls_in_front_of_a_facade_go_back_to_its_line(tmp_path):
    b = facciate.building("Prova", (0, 0), (10, 0), 0.0, 9.0, lambda f: None)()
    side = 1.0 if b.F.N[1] > 0 else -1.0
    wall = np.array([[0, .5, 0], [10, .5, 0], [10, .5, 8], [20, .5, 0], [30, .5, 0], [30, .5, 8.]]) * (1, side, 1)
    roof = np.array([[0, .8, 9], [10, .8, 9], [5, -5, 12.]]) * (1, side, 1)
    mb = bng.MeshBuilder()
    mb.add("bld_plaster", wall)
    mb.add("bld_roof_coppi", roof)
    p = str(tmp_path / "a.dae")
    mb.write_dae(p, name="a", origin=(0, 0, 0), orient=False)
    s, n = case_kit.push_back(open(p).read(), np.zeros(3), [b])
    V, _, _, _, parts, _ = optimize_level.parse(s)
    parts = dict(parts)
    y = V[parts["bld_plaster"][:, 0], 1] * side
    assert n == 3 and np.allclose(y, [0, 0, 0, .5, .5, .5])           # the neighbour's wall stays
    assert np.allclose(V[parts["bld_roof_coppi"][:, 0]], roof)        # and so do the eaves
    assert case_kit.push_back(s, np.zeros(3), [b]) == (s, 0)


def test_no_billboard_in_piazza_riforma():
    # the four boards of the build of 2026-12-23 in the square go, those on the road along the lake stay
    for c in ((6308, 1452), (6316, 1460), (6362, 1464), (6368, 1468)):
        assert cartelloni.in_square(c, "ti_1_0") and not cartelloni.in_square(c, "magliaso_pura")
    for c in ((6352, 1388), (6400, 1420), (6432, 1460), (6362, 1530)):
        assert not cartelloni.in_square(c, "ti_1_0")
