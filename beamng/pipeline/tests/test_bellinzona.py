"""bellinzona_centro.py and its parts: the Collegiata, its square, the town hall, the finish of Castelgrande (Ticino zone ti_1_3)."""
import json
import os
import numpy as np
import pytest
import shapely
import bellinzona_castello
import bellinzona_centro
import bellinzona_collegiata
import bellinzona_kit as bk
import bellinzona_nosetto
import bellinzona_piazza
import case_kit
import luoghi
import zone_steps

MODULES = {"collegiata": bellinzona_collegiata, "piazza": bellinzona_piazza, "nosetto": bellinzona_nosetto, "castello": bellinzona_castello}


def parts(mod):
    return getattr(mod, "BUILDINGS", mod.FACADES)


class Flat:
    def __call__(self, x, y):
        return 229.0


def test_nothing_outside_bellinzona(tmp_path, capsys):
    assert bellinzona_centro.centro_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(bellinzona_centro.PARTS) == set(MODULES)


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds_with_its_textures(name):
    mod = MODULES[name]
    files, A = mod.textures()
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in getattr(mod, "materials", bk.materials)("g", "art/shapes/g")}
    pictures = {m["name"]: json.dumps(m) for m in getattr(mod, "materials", bk.materials)("g", "art/shapes/g")}
    for k in ("concio", "calce", "pietrame", "porfido", "rete"):
        assert (f"mp_g_{k}" in pictures) == (k in files)
    for P in parts(mod):
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, Flat())
        assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known | {case_kit.PLASTER}, P.__name__
        for mesh in (b.m, b.d):
            for mat, L in mesh.parts.items():
                assert np.isfinite(np.asarray(L[0])).all(), (P.__name__, mat)


def test_the_new_fronts_are_kept_from_case_auto():
    """2 m behind the middle of every front lies in a place of dati/luoghi_ticino.json, and in the step's box."""
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "bellinzona" or p["name"] == "castelgrande"]).buffer(0.5)
    box = shapely.box(*zone_steps.PLACES["bellinzona_centro"][0])
    n = 0
    for mod in MODULES.values():
        for b in (F() for F in mod.FACADES):
            if not hasattr(b, "push_back"):
                continue
            q = shapely.Point(b.F.W((b.outline().bounds[0] + b.outline().bounds[2]) / 2, -2.0, 0.0)[:2])
            assert area.contains(q) and box.contains(q), type(b).__name__
            n += 1
    assert n > 30


def test_the_steps_of_the_church_go_down_to_the_square():
    """Each step lies under and before the one above; the last one ends on the square."""
    S = bellinzona_collegiata.Stairs()
    O = [S.plan(i) for i in range(S.N)]
    assert all(o.is_valid and o.geom_type == "Polygon" for o in O)
    assert all(b.buffer(0.02).contains(a) for a, b in zip(O[:-1], O[1:]))
    assert 229.0 < bellinzona_collegiata.FLOOR - 0.182 * S.N < 229.4


def _level(root, tris, group="buildings", mats=("bld_plaster",)):
    """A level with one shape of world triangles, a material each group of them."""
    import bng
    lv = root / "levels" / bk.LEVEL_NAME
    d = lv / "main" / "MissionGroup" / group
    d.mkdir(parents=True)
    (lv / "art").mkdir()
    b = bng.MeshBuilder()
    for mat, T in zip(mats, tris):
        T = np.asarray(T, float)
        b.add(mat, T.reshape(-1, 3), uvs=np.zeros((len(T) * 3, 2)), tris=np.arange(len(T) * 3).reshape(-1, 3))
    b.write_dae(str(lv / "art" / "s.dae"), name="s", origin=np.zeros(3), detail=2, orient=False)
    row = {"class": "TSStatic", "shapeName": f"/levels/{bk.LEVEL_NAME}/art/s.dae", "position": [0, 0, 0], "persistentId": "x"}
    (d / "items.level.json").write_text(json.dumps(row) + "\n")
    return str(root)


def test_paving_inside_the_square_is_taken_and_the_edge_comes_back_cut(tmp_path):
    sq = shapely.box(0, 0, 10, 10)
    inside, edge, out = [[1, 1, 5], [3, 1, 5], [1, 3, 5]], [[8, 5, 5], [14, 5, 5], [8, 8, 5]], [[20, 20, 5], [22, 20, 5], [20, 22, 5]]
    root = _level(tmp_path, [[inside, edge, out], [inside]], "roads/surfaces", ("mp_road_sett", "mp_wear_seam"))
    T = np.concatenate(bk.take_ground(root, sq, ("mp_road_sett",)))
    P = [shapely.Polygon(t[:, :2]) for t in T]
    want = shapely.Polygon(inside).area + shapely.Polygon(edge).intersection(sq).area
    assert abs(sum(p.area for p in P) - want) < 1e-6 and all(sq.buffer(1e-6).contains(p) for p in P)
    text = open(os.path.join(root, "levels", bk.LEVEL_NAME, "art", "s.dae")).read()
    assert text.count("<triangles") == 1 and 'count="2"' in text           # the edge and the far one stay, the wear went


def test_reskin_takes_the_walls_and_leaves_the_roof(tmp_path):
    class Skin(bk.Reskin):
        poly, F = shapely.box(0, 0, 10, 10), case_kit.Frame((0, 0), (1, 0))
    wall, roof = [[1, 1, 0], [3, 1, 0], [1, 1, 3]], [[1, 1, 3], [3, 1, 3], [1, 3, 4]]
    root = _level(tmp_path, [[wall], [roof]], mats=("bld_plaster", "bld_roof_piode"))
    assert bk.take(root, [Skin]) == 1 and len(Skin.parts) == 1
    b = Skin()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(None, None)
    assert np.allclose(sorted(map(tuple, b.m.parts[bk.ASHLAR][0][0])), sorted(map(tuple, wall)))
    assert "bld_roof_piode" in open(os.path.join(root, "levels", bk.LEVEL_NAME, "art", "s.dae")).read()


@pytest.mark.parametrize("group", ("roads/surfaces", "buildings"))
def test_a_collision_shape_is_cut_and_not_written_again(tmp_path, group):
    """On a finished level swap_buildings shows x_col too: its triangles go, but only the drawn shape's come back."""
    sq, tri = shapely.box(0, 0, 10, 10), [[1, 1, 0], [3, 1, 0], [1, 2, 3]]
    road = group.startswith("roads")
    root = _level(tmp_path, [[tri]], group, ("mp_road_sett" if road else "bld_plaster",))
    art, items = tmp_path / "levels" / bk.LEVEL_NAME / "art", tmp_path / "levels" / bk.LEVEL_NAME / "main" / "MissionGroup" / group / "items.level.json"
    (art / "s_col.dae").write_text((art / "s.dae").read_text())
    items.write_text(items.read_text() + items.read_text().replace("s.dae", "s_col.dae"))

    class Skin(bk.Reskin):
        poly, F = sq, case_kit.Frame((0, 0), (1, 0))
    if road:
        got = bk.take_ground(root, sq, ("mp_road_sett",))
    else:
        assert bk.take(root, [Skin]) == 2
        got = Skin.parts
    assert sum(map(len, got)) == 1
    assert "s_col.dae" not in items.read_text() or "<triangles" not in (art / "s_col.dae").read_text()
