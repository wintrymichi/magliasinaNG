"""perf_hidden takes out only side faces under the ground, low far skirts, stray awnings and buried rivers.

    python tests/test_perf_hidden.py        (or pytest)
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_hidden  # noqa: E402

LV = perf_hidden.LEVEL_NAME
UP = 10.0                    # m, the flat ground


def detail(quads):
    """[(corners round the face, counter-clockwise from outside, material)]"""
    P = np.concatenate([np.array(q, float) for q, _ in quads])
    T = np.concatenate([[[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]] for i in range(len(quads))])
    m = np.repeat([k for _, k in quads], 2)
    o = np.argsort(m, kind="stable")
    return dict(positions=P, tris=T[o], tri_materials=m[o], uvs=np.zeros((len(P), 2)),
                colors=np.full((len(P), 4), 255, np.uint8))


def wall(z0, z1, mat, x=20.0):
    return [(x, 20, z0), (x + 2, 20, z0), (x + 2, 20, z1), (x, 20, z1)], mat


def flat(z, mat, x=20.0):
    return [(x, 20, z), (x + 2, 20, z), (x + 2, 22, z), (x, 22, z)], mat


SHAPES = {
    "buildings/bld_+00_+00": ([[wall(8, 9, 0), wall(8, 9.8, 0), wall(9, 13, 0), flat(8, 0)]] * 2, ["bld_plaster"], "None"),
    "roads/road_m3_+00_+00": ([[flat(10.1, 0), wall(9, 10.1, 0), wall(9, 10.4, 0), wall(8, 9, 1), wall(9, 10.1, 1)]] * 2,
                              ["mp_road_asphalt", "mp_road_wall"], "None"),
    "roads/road_m3_+01_+00": ([[flat(10.1, 0), wall(9, 10.1, 0), wall(8, 9, 1)]] * 2,
                              ["mp_road_asphalt", "mp_road_wall"], "Visible Mesh Final"),
    "water/river_+00_+00": ([[flat(9.7, 0)]], ["mp_river"], "None"),
    "water/river_+01_+00": ([[flat(9.7, 0), flat(9.9, 0, 30.0)]], ["mp_river"], "None"),
    "novaggio_centro/novaggio_decor": ([[flat(9, 0), wall(9, 11, 0)]], ["mp_nov_white"], "None"),
    "tresa_bay/tresa_bay_decor": ([[wall(10, 12, 0), wall(-40, -39, 0, 60.0), wall(9, 9.5, 1)]],
                                  ["mp_tresa_cloth", "mp_tresa_rail"], "None"),
}


def level(tmp):
    lv = os.path.join(str(tmp), "levels", LV)
    os.makedirs(os.path.join(lv, "main/x"))
    n = 64
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:
        f.write(struct.pack("<BI", 9, n) + np.full(n * n, int(UP) + 50, "<u2").tobytes() + bytes(n * n) + struct.pack("<I", 0))
    items = [{"class": "TerrainBlock", "position": [0, 0, -50], "maxHeight": 65535.0, "squareSize": 1.0}]
    for rel, (lods, mats, col) in SHAPES.items():
        p = os.path.join(lv, "art/shapes", rel + ".cdae")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:                                # the second level from about 500 m
            f.write(cdae.encode_details([(s, detail(q)) for s, q in zip((3, 2), lods)], mats))
        items.append({"class": "TSStatic", "shapeName": f"/levels/{LV}/art/shapes/{rel}.cdae", "position": [0, 0, 0],
                      "collisionType": col})
    with open(os.path.join(lv, "main/x/items.level.json"), "w") as f:
        f.write("".join(json.dumps(o) + "\n" for o in items))
    return lv


def tops(lv, rel):
    """[(material, lowest z, highest z) of every triangle] for each level."""
    d = cdae.read(os.path.join(lv, "art/shapes", rel + ".cdae"))
    out = []
    for m in d["meshes"]:
        a = cdae.mesh_arrays(m)
        out.append(sorted({(d["materials"][k & cdae.PRIM_MATERIAL_MASK]["name"], round(float(z.min()), 1), round(float(z.max()), 1))
                           for s, c, k in a["primitives"] for z in a["verts"][a["indices"][s:s + c].reshape(-1, 3)][:, :, 2]}))
    return d, out


def test_hidden(tmp_path):
    lv = level(tmp_path)
    old = cdae.read(os.path.join(lv, "art/shapes/buildings/bld_+00_+00.cdae"))
    st = perf_hidden.hidden_step(str(tmp_path))
    P = "bld_plaster"
    d, t = tops(lv, "buildings/bld_+00_+00")                    # 9.8 is too near the ground, 8 is not a side face
    assert t == [[(P, 8, 8), (P, 8, 9.8), (P, 9, 13)]] * 2
    assert (d["bounds"], d["radius"], d["details"]) == (old["bounds"], old["radius"], old["details"])
    A, W = "mp_road_asphalt", "mp_road_wall"
    _, t = tops(lv, "roads/road_m3_+00_+00")                    # the low skirt goes in the far level only
    assert t == [[(A, 9, 10.1), (A, 9, 10.4), (A, 10.1, 10.1), (W, 9, 10.1)], [(A, 9, 10.4), (A, 10.1, 10.1), (W, 9, 10.1)]]
    _, t = tops(lv, "roads/road_m3_+01_+00")                    # cars hit this one: only what is under the ground
    assert t == [[(A, 9, 10.1), (A, 10.1, 10.1)]] * 2
    assert st["families"]["roads"]["waiting_for_collision"] == 1
    _, t = tops(lv, "novaggio_centro/novaggio_decor")
    assert t == [[("mp_nov_white", 9, 11)]]
    d, t = tops(lv, "tresa_bay/tresa_bay_decor")
    assert t == [[("mp_tresa_cloth", 10, 12), ("mp_tresa_rail", 9, 9.5)]]
    assert np.allclose(d["bounds"], [20, 20, 9, 22, 20, 12]) and np.isclose(d["radius"], np.hypot(1, 1.5))
    assert not os.path.exists(os.path.join(lv, "art/shapes/water/river_+00_+00.cdae"))
    assert os.path.exists(os.path.join(lv, "art/shapes/water/river_+01_+00.cdae"))
    with open(os.path.join(lv, "main/x/items.level.json")) as f:
        s = f.read()
    assert "river_+00_+00" not in s and s.count("\n") == len(SHAPES) and st["objects_gone"] == 1
    assert perf_hidden.hidden_step(str(tmp_path)) == {"skipped": "already run"}


def test_coarser_terrain(tmp_path):
    lv = level(tmp_path)                                        # a ridge between the points of a grid twice as wide
    q = np.full((64, 64), int(UP) + 50, "<u2")
    q[:, 21:24:2] += 2
    q[:, 22] += 2
    with open(os.path.join(lv, "theTerrain.ter"), "r+b") as f:
        f.seek(5)
        f.write(q.tobytes())
    g = perf_hidden.Ground(lv)
    W = np.array([[(x, 30, z - 1), (x, 32, z - 1), (x, 31, z)] for x, z in ((20.5, 9.0), (21.0, 10.1), (21.0, 11.5))])
    assert g.bared(W).tolist() == [False, False, True]


def test_nothing_to_do(tmp_path):
    os.makedirs(tmp_path / "levels" / LV / "main")
    assert "skipped" in perf_hidden.hidden_step(str(tmp_path))
    assert not os.path.exists(tmp_path / "levels" / LV / perf_hidden.MARK)


if __name__ == "__main__":
    import pathlib
    import tempfile
    for t in (test_hidden, test_coarser_terrain, test_nothing_to_do):
        with tempfile.TemporaryDirectory() as tmp:
            t(pathlib.Path(tmp))
    print("ok")
