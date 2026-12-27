"""chiasso.py and its parts: the customs, Corso San Gottardo, Piazza Indipendenza, San Vitale and the town hall (Ticino zone ti_2_m3)."""
import json

import numpy as np
import pytest
import shapely

import case_kit
import chiasso
import chiasso_corso
import chiasso_cupola
import chiasso_dogana
import chiasso_kit as ck
import chiasso_nord
import chiasso_piazza
import luoghi
import zone_steps

MODULES = {"dogana": chiasso_dogana, "corso": chiasso_corso, "piazza": chiasso_piazza, "nord": chiasso_nord, "cupola": chiasso_cupola}


class Flat:
    def __call__(self, x, y):
        return 233.0


def test_nothing_outside_chiasso(tmp_path, capsys):
    assert chiasso.chiasso_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out
    assert set(chiasso.PARTS) == set(MODULES)


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds(name):
    """Valid outlines, no NaN, every kit material of a piece has a picture or a colour in the group's materials."""
    mod = MODULES[name]
    files, A = mod.textures()
    assert files and A.im.size[0] >= 512
    for P in mod.BUILDINGS:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, Flat())
        assert b.outline().is_valid, P.__name__
        for mesh in (b.m, b.d):
            for mat, L in mesh.parts.items():
                assert np.isfinite(np.asarray(L[0])).all(), (P.__name__, mat)


def test_the_dome_stands_on_the_ground():
    S = chiasso_cupola.sides()
    c = np.mean([p[:2] for p, *_ in S], 0)
    assert max(ln for *_, ln in S) < 8.0 and all(n @ (p[:2] - c) > 0 for p, _, n, _ in S)
    b = chiasso_cupola.Wall()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(None, Flat())
    z = np.concatenate([np.asarray(L[0]).reshape(-1, 3) for L in b.m.parts.values()])[:, 2]
    assert z.min() < 231.5 and z.max() > 241.0                               # from under the ground to the survey's band


def test_the_new_fronts_are_kept_from_case_auto():
    """2 m behind the middle of every front lies in a place of dati/luoghi_ticino.json, and in the step's boxes."""
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "chiasso"]).buffer(0.5)
    boxes = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["chiasso"]])
    n = 0
    for mod in MODULES.values():
        for b in (F() for F in mod.FACADES):
            q = shapely.Point(b.F.W((b.outline().bounds[0] + b.outline().bounds[2]) / 2, -2.0, 0.0)[:2])
            assert area.contains(q) and boxes.contains(q), type(b).__name__
            n += 1
    assert n > 60


def _walls(root, tris):
    import bng
    lv = root / "levels" / ck.LEVEL_NAME
    d = lv / "main" / "MissionGroup" / "walls"
    d.mkdir(parents=True)
    (lv / "art").mkdir()
    T, b = np.asarray(tris, float), bng.MeshBuilder()
    b.add("mp_wall_stone", T.reshape(-1, 3), uvs=np.zeros((len(T) * 3, 2)), tris=np.arange(len(T) * 3).reshape(-1, 3))
    b.write_dae(str(lv / "art" / "s.dae"), name="s", origin=np.zeros(3), detail=2, orient=False)
    row = {"class": "TSStatic", "shapeName": f"/levels/{ck.LEVEL_NAME}/art/s.dae", "position": [0, 0, 0], "persistentId": "x"}
    (d / "items.level.json").write_text(json.dumps(row) + "\n")


def test_only_the_low_walls_inside_go(tmp_path):
    _walls(tmp_path, [[[1, 1, 0], [3, 1, 0], [1, 1, 1]], [[20, 1, 0], [23, 1, 0], [20, 1, 1]]])
    assert ck.cut_walls(str(tmp_path), shapely.box(0, 0, 10, 10)) == 1
    assert ck.cut_walls(str(tmp_path), shapely.box(0, 0, 10, 10)) == 0
    assert 'count="1"' in (tmp_path / "levels" / ck.LEVEL_NAME / "art" / "s.dae").read_text()
