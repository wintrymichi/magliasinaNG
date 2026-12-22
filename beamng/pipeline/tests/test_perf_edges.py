"""perf_edges gives the thin sides of the shutters one white texel, and moves the single street objects to the forest.

    python tests/test_perf_edges.py        (or pytest)
"""
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_edges as pe  # noqa: E402
import perf_textures as pt  # noqa: E402

N, H = 1024, 1.2
CHAIR = "/levels/italy/art/shapes/buildings/italy_clutter_metal_chair.DAE"
LAMP = "/levels/italy/art/shapes/buildings/italy_light_single.dae"
TURN = [0.6, 0.8, 0.0, -0.8, 0.6, 0.0, 0.0, 0.0, 1.0]


def _shape():
    """Quads (4 corners, uvs, material): a front with louvres, its side and its top in metres, the same side on a
    cut-out material, and a side that shares a corner with a triangle of the front."""
    cell = [(0, 1), (0.4, 1), (0.4, 0.7), (0, 0.7)]
    side = [(0, 0), (0.03, 0), (0.03, H), (0, H)]
    Q = [([(0, 0, 0), (0.4, 0, 0), (0.4, 0, H), (0, 0, H)], cell, 0),
         ([(0, 0, 0), (0, 0.03, 0), (0, 0.03, H), (0, 0, H)], side, 0),
         ([(0, 0, H), (0.4, 0, H), (0.4, 0.03, H), (0, 0.03, H)], [(0, 0), (0.4, 0), (0.4, 0.03), (0, 0.03)], 0),
         ([(2, 0, 0), (2, 0.03, 0), (2, 0.03, H), (2, 0, H)], side, 1),
         ([(4, 0, 0), (4, 0.03, 0), (4, 0.03, H), (4, 0, H)], side, 0)]
    P, U = [np.array([p for q in Q for p in q[k]], float) for k in (0, 1)]
    T = np.concatenate([np.array([[0, 1, 2], [0, 2, 3]]) + 4 * k for k in range(len(Q))] + [[[16, 17, 21]]])
    P, U = np.concatenate([P, [(4, 0, 9), (4, 9, 9)]]), np.concatenate([U, [(0.1, 0.8), (0.2, 0.9)]])
    return dict(positions=P, tris=T, tri_materials=np.array([0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0]),
                normals=np.tile([0.0, -1, 0], (len(P), 1)), uvs=U, colors=np.full((len(P), 4), 200, np.uint8))


def _level(tmp):
    lv = os.path.join(str(tmp), "levels", pe.LEVEL_NAME)
    b, g = os.path.join(lv, "art", "shapes", "house"), os.path.join(lv, "main", "MissionGroup", "props")
    for d in (b, os.path.join(lv, "forest"), os.path.join(lv, "art", "forest"), os.path.join(g, "street_lights"),
              os.path.join(g, "ristoranti")):
        os.makedirs(d)
    a = np.full((N, N, 3), 255, np.uint8)
    a[:310, :900] = np.random.default_rng(0).integers(0, 250, (310, 900, 3), np.uint8)
    Image.fromarray(a).save(os.path.join(b, "t_x_atlas.png"), compress_level=1)
    ref = f"/levels/{pe.LEVEL_NAME}/art/shapes/house/t_x_atlas.png"
    M = {k: dict({"name": k, "mapTo": k, "class": "Material", "Stages": [{"baseColorMap": ref, "vertColor": True}, {}]}, **e)
         for k, e in (("mp_x_atlas", {}), ("mp_x_cut", {"alphaTest": True}))}
    with open(os.path.join(b, "x.materials.json"), "w") as f:
        json.dump(M, f)
    with open(os.path.join(b, "house.cdae"), "wb") as f:
        f.write(cdae.encode_details([(300, _shape())], ["mp_x_atlas", "mp_x_cut"]))

    def prop(shape, x, **e):
        return dict({"class": "TSStatic", "persistentId": str(x), "position": [x, 2.00049, 3.0], "shapeName": shape,
                     "rotationMatrix": TURN, "collisionType": "Visible Mesh Final"}, **e)
    light = {"class": "SpotLight", "nightLight": True, "position": [20.72, 2.96, 11.38], "__parent": "street_lights"}
    for d, rows in (("ristoranti", [prop(CHAIR, 10.0, scale=[1.5, 1.5, 1.5])]),
                    ("street_lights", [prop(LAMP, 20.0), prop(LAMP, 30.0, scale=[1, 1, 0.7]), light])):
        with open(os.path.join(g, d, "items.level.json"), "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
    with open(os.path.join(lv, "forest", "prop_italy_light_single.forest4.json"), "w") as f:
        f.write('{"ctxid":1,"pos":[1,1,1],"rotationMatrix":[1,0,0,0,1,0,0,0,1],"scale":1.0,"type":"prop_italy_light_single"}\n')
    with open(os.path.join(lv, "art", "forest", "managedItemData.json"), "w") as f:
        json.dump({"tree": {"name": "tree"}}, f)
    return lv, os.path.join(b, "house.cdae")


def _rows(*path):
    with open(os.path.join(*path)) as f:
        return [json.loads(line) for line in f if line.strip()]


def test_edges_step(tmp_path):
    lv, p = _level(tmp_path)
    link = str(tmp_path / "link.cdae")
    os.link(p, link)                                            # a hard-linked copy of the level
    st = pe.edges_step(str(tmp_path))
    old, new = cdae.read(link), cdae.read(p)
    A, B = (cdae.mesh_arrays(d["meshes"][0]) for d in (old, new))
    moved = (A["tverts"] != B["tverts"]).any(1)
    x = np.round(A["verts"][:, 0], 2)
    assert st["strips"]["triangles"] == 4 and st["strips"]["shared_left"] == 2
    assert moved.sum() == 8 and (x[moved] <= 0.4).all()         # not the cut-out one, not the one with a shared corner
    u = np.unique(B["tverts"][moved], axis=0)
    assert len(u) == 1
    i, j = (u[0] * N).astype(int)
    pic = np.asarray(Image.open(os.path.join(lv, "art/shapes/house/t_x_atlas.png")))
    assert (pic[max(j - 64, 0):j + 64, i - 64:i + 64] == 255).all() and 64 <= j <= 448
    for k in ("verts", "norms", "indices", "primitives"):
        assert (A[k] == B[k]).all()

    lamps = _rows(lv, "forest", "prop_italy_light_single.forest4.json")
    chair, = _rows(lv, "forest", "prop_italy_clutter_metal_chair.forest4.json")
    assert len(lamps) == 2 and lamps[1]["pos"] == [20.0, 2.0, 3.0] and lamps[1]["rotationMatrix"] == TURN
    assert chair["scale"] == 1.5 and chair["pos"] == [10.0, 2.0, 3.0]
    left = _rows(lv, "main/MissionGroup/props/street_lights/items.level.json")
    assert [o["class"] for o in left] == ["TSStatic", "SpotLight"] and left[0]["scale"] == [1, 1, 0.7]
    assert _rows(lv, "main/MissionGroup/props/ristoranti/items.level.json") == []
    with open(os.path.join(lv, "art/forest/managedItemData.json")) as f:
        types = json.load(f)
    assert types["prop_italy_clutter_metal_chair"]["shapeFile"] == CHAIR and "tree" in types
    assert not [f for _, _, fs in os.walk(lv) for f in fs if f.endswith(".tmp")]

    with open(p, "rb") as f:
        data = f.read()
    assert pe.edges_step(str(tmp_path)) == {"skipped": "already run"}
    with open(p, "rb") as f:
        assert f.read() == data


def test_textures_crops_after(tmp_path):
    """The page is not cropped for the metre uvs; the report of perf_edges must not name it either (perf_textures leaves
    alone what another file of the level names)."""
    _, p = _level(tmp_path)
    d = cdae.read(p)                                            # without the two sides that stay in metres
    m = d["meshes"][0]
    a = cdae.mesh_arrays(m)
    t = a["tverts"].copy()
    t[a["verts"][:, 0] >= 2] = 0.05
    m["tverts"] = (len(t), 8, t.tobytes())
    with open(p, "wb") as f:
        f.write(cdae.encode_raw(d))
    pe.edges_step(str(tmp_path))
    st = pt.textures_step(str(tmp_path))
    assert st["cropped"] and st["cropped"][0]["new"] == [N, 512]


def test_nothing_to_do(tmp_path):
    lv = os.path.join(str(tmp_path), "levels", pe.LEVEL_NAME)
    os.makedirs(os.path.join(lv, "main"))
    assert pe.edges_step(str(tmp_path))["skipped"] == "nothing to do"
    assert not os.path.exists(os.path.join(lv, pe.MARK))


if __name__ == "__main__":
    import tempfile
    from pathlib import Path
    for fn in (test_edges_step, test_textures_crops_after, test_nothing_to_do):
        with tempfile.TemporaryDirectory() as tmp:
            fn(Path(tmp))
    print("ok")
