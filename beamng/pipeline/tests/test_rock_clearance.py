"""rock_faces.settle leaves out the rocks over a road or footpath and those that show nowhere, and lets the floating ones
down; vanilla_plants.clear_bushes keeps the shrubs of the tall hedges off the carriageways, walls and roofs.

    python tests/test_rock_clearance.py        (or pytest)
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import bng  # noqa: E402
import cdae  # noqa: E402
import rock_faces as rf  # noqa: E402
import vanilla_plants as vp  # noqa: E402

BOULDER = "italy_rockface_boulder_1"      # about 2.8 x 3.4 x 3.1 m
GROUND = 10.0


def _quad(x0, y0, x1, y1, z, z1=None):
    z1 = z if z1 is None else z1
    p = [(x0, y0, z), (x1, y0, z1), (x1, y1, z1), (x0, y1, z)]
    return [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]


def _shape(lvl, ext, group, name, mat, tris):
    """One TSStatic with the triangles as a .cdae (a released level) or a .dae (a full build)."""
    V = np.array(tris, np.float64).reshape(-1, 3)
    d = os.path.join(lvl, "art", "shapes", name)
    os.makedirs(d, exist_ok=True)
    if ext == "cdae":
        cdae.write(os.path.join(d, name + ".cdae"), V, np.arange(len(V)).reshape(-1, 3), material=mat)
    else:
        mb = bng.MeshBuilder()
        mb.add(mat, V)
        mb.write_dae(os.path.join(d, name + ".dae"), name)
    g = os.path.join(lvl, "main", "MissionGroup", *group.split("/"))
    os.makedirs(g, exist_ok=True)
    with open(os.path.join(g, "items.level.json"), "a") as f:
        f.write(json.dumps({"class": "TSStatic", "position": [0, 0, 0],
                            "shapeName": f"/levels/{rf.LEVEL_NAME}/art/shapes/{name}/{name}.{ext}"}) + "\n")


def _level(root):
    lvl = os.path.join(str(root), "levels", rf.LEVEL_NAME)
    g = os.path.join(lvl, "main", "MissionGroup", "level_objects", "terrain")
    os.makedirs(g)
    bng.write_ter(os.path.join(lvl, "theTerrain.ter"), np.full((128, 128), GROUND), 0.0, 100.0,
                  np.zeros((128, 128), np.uint8), ["Grass"])
    with open(os.path.join(g, "items.level.json"), "w") as f:
        f.write(json.dumps({"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": 100.0, "squareSize": 1}) + "\n")
    return lvl


def _rock(x, y, z):
    return BOULDER, np.eye(3), 1.0, np.array([x, y, z], float)


def test_crossings():
    T = np.array(_quad(0, 0, 40, 40, 1.0, 5.0) + _quad(0, 0, 2, 2, 9.0), float)
    i, z = rf.crossings(np.array([[30.0, 11.0], [1.0, 0.5], [-1.0, 3.0]]), T)
    got = sorted(zip(i.tolist(), z.round(3).tolist()))
    assert got == [(0, 4.0), (1, 1.1), (1, 9.0)]


@pytest.mark.parametrize("ext", ["cdae", "dae"])
def test_settle(tmp_path, ext):
    lvl = _level(tmp_path)
    _shape(lvl, ext, "roads/surfaces", "path", "mp_path_dirt", _quad(20, 0, 60, 40, GROUND))     # one face of 40 m
    _shape(lvl, ext, "level_objects/terrain_skin", "skin", "mp_steep_bank", _quad(80, 80, 100, 100, 20.0))
    stay = [_rock(10, 100, 10), _rock(90, 90, 20)]              # half in the ground, half in the skin
    pieces = [stay[0], _rock(33, 17, 10),                       # in the middle of the path
              _rock(33, 17, 5),                                 # under the ground
              stay[1], _rock(90, 90, 14),                       # over the terrain, behind the skin
              _rock(10, 60, 14)]                                # in the air
    out, st = rf.settle(lvl, pieces)
    assert st == {"over_paved": 1, "hidden": 2, "lowered": 1}
    assert out[0][3] is pieces[0][3] and out[1][3] is pieces[3][3] and len(out) == 3
    low = rf._world(out, [2], True)[0, :, 2].min()
    assert abs(low - (GROUND - rf.SINK)) < 0.01 and (out[2][3][:2] == [10, 60]).all()


@pytest.mark.parametrize("ext", ["cdae", "dae"])
def test_clear_bushes(tmp_path, ext):
    lvl = _level(tmp_path)
    _shape(lvl, ext, "roads/surfaces", "road", "mp_road_asphalt", _quad(20, 0, 26, 120, GROUND))
    _shape(lvl, ext, "walls", "wall", "mp_wall_stone_top", _quad(60, 0, 61, 120, GROUND + 2))
    _shape(lvl, ext, "buildings", "house", "bld_roof_flat", _quad(80, 0, 90, 120, GROUND + 6))
    s = 1.7

    def bush(x):
        return ("m", x, 50.0, GROUND, 1.0, s)

    far, near, close, road, wall, by_wall, roof = map(bush, (30.0, 28.0, 26.5, 23.0, 60.5, 62.0, 85.0))
    out, st = vp.clear_bushes(lvl, [far, near, close, road, wall, by_wall, roof])
    assert st == {"shrunk": 1, "no_room": 1, "in_paved": 1, "in_wall": 1, "under_roof": 1}
    assert out[0] is far and out[2] is by_wall and len(out) == 3
    assert out[1][:5] == near[:5] and vp.BUSH_MIN_S <= out[1][5] < s and out[1][5] * vp.BUSH_R <= 2.0


@pytest.mark.parametrize("ext", ["cdae", "dae"])
def test_coarse_rock(tmp_path, ext):
    """The coarse level is darkened where the finest is rock, only there and only once; the finest stays as it was."""
    lvl = _level(tmp_path)
    _shape(lvl, ext, "level_objects/terrain_skin", "terrain_skin", "mp_steep_bank", _quad(0, 0, 1, 1, 0))
    fine = [(rf.ROCK_MAT, _quad(x, y, x + 1, y + 1, 5)) for x in range(20) for y in range(20)]
    fine += [("mp_steep_bank", _quad(x, y, x + 1, y + 1, 5)) for x in range(20, 60) for y in range(20)]
    p = os.path.join(lvl, "art", "shapes", "terrain_skin", "terrain_skin." + ext)
    far = np.array(_quad(5, 5, 15, 15, 5) + _quad(45, 5, 55, 15, 5), float).reshape(-1, 3)
    mb, mbk = bng.MeshBuilder(), bng.MeshBuilder()
    for m, q in fine:
        mb.add(m, np.array(q, float).reshape(-1, 3), colors=np.full((6, 4), [0.8, 0.8, 0.8, 1.0]))
    mbk.add("mp_steep_bank_far", far, colors=np.full((12, 4), [0.8, 0.8, 0.8, 1.0]))
    dae = os.path.join(str(tmp_path), "s.dae")
    mb.write_dae(dae, name="s", detail=100, weld=False, lods=[(10, mbk)])
    if ext == "dae":
        os.replace(dae, p)
    else:
        import dae2cdae
        dae2cdae.convert(dae, p)

    def colours():
        if ext == "cdae":
            d = cdae.read(p)
            return [np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4) / 255 for m in d["meshes"]]
        import re
        return [np.array(c.split(), float).reshape(-1, 4)
                for c in re.findall(r'-ca" count="\d+">([^<]*)<', open(p, encoding="utf-8").read())]

    before = colours()
    assert rf.coarse_rock(lvl) == {"tiles": 1, "vertices": len(before[1])}
    after = colours()
    assert (after[0] == before[0]).all() and (after[1][:, 3] == 1).all()
    got = np.unique(after[1][:, 0].round(2))
    assert np.allclose(got, [round(0.8 * rf.ROCK_GAIN, 2), 0.8], atol=0.011), got
    assert rf.coarse_rock(lvl)["tiles"] == 0 and all((a == b).all() for a, b in zip(after, colours()))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
