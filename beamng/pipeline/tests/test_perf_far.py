"""cdae.encode_raw is the exact inverse of decode, and perf_far joins the materials of the far level only.

    python tests/test_perf_far.py        (or pytest)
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
import perf_far  # noqa: E402


def test_encode_raw():
    for n in ("lodtest_16_0", "far_7_0_0_3"):
        with open(os.path.join(HERE, "fixtures", n + ".cdae"), "rb") as f:
            b = f.read()
        assert cdae.encode_raw(cdae.decode(b)) == b, n


def _level(tmp):
    lv = os.path.join(str(tmp), "levels", perf_far.LEVEL_NAME)
    b = os.path.join(lv, "art", "shapes", "buildings")
    os.makedirs(b), os.makedirs(os.path.join(lv, "main"))
    P = np.array([[0, 0, 0], [300, 0, 0], [300, 300, 0], [0, 300, 0]], float)
    d = dict(positions=np.concatenate([P, P + [0, 0, 5], P + [0, 0, 9]]),
             tris=np.array([[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7], [8, 9, 10], [8, 10, 11]]),
             tri_materials=np.array([0, 0, 1, 1, 2, 2]), normals=np.tile([0.0, 0, 1], (12, 1)),
             uvs=np.tile([[0, 0], [9, 0], [9, 9], [0, 9]], (3, 1)).astype(float),
             colors=np.tile(np.array([200, 100, 50, 255], np.uint8), (12, 1)))
    with open(os.path.join(b, "bld_m3_0.cdae"), "wb") as f:
        f.write(cdae.encode_details([(350, d), (70, d)], ["wall", "roof", "lit"]))
    Image.new("RGB", (8, 8), (180, 90, 40)).save(os.path.join(b, "w.png"))
    ref = f"/levels/{perf_far.LEVEL_NAME}/art/shapes/buildings/w.png"
    mats = {k: {"name": k, "class": "Material", "Stages": [dict({"baseColorMap": ref, "vertColor": k == "wall"}, **x)]}
            for k, x in (("wall", {}), ("roof", {}), ("lit", {"instanceEmissive": True}))}
    with open(os.path.join(b, "main.materials.json"), "w") as f:
        json.dump(mats, f)
    return lv, os.path.join(b, "bld_m3_0.cdae")


def _soup(d, m):
    a = cdae.mesh_arrays(m)
    return {tuple(sorted(map(tuple, t))) for t in a["verts"][a["indices"]].reshape(-1, 3, 3).tolist()}


def test_far_step(tmp_path):
    lv, p = _level(tmp_path)
    old = cdae.read(p)
    st = perf_far.far_step(str(tmp_path))
    new = cdae.read(p)
    assert (st["primitives_before"], st["primitives_after"]) == (3, 2)          # the lit windows stay apart
    assert new["meshes"][0] == old["meshes"][0]                                 # the near level, bit for bit
    assert _soup(new, new["meshes"][1]) == _soup(old, old["meshes"][1])
    a = cdae.mesh_arrays(new["meshes"][1])
    names = [m["name"] for m in new["materials"]]
    s, c, k = next(q for q in a["primitives"] if names[q[2] & cdae.PRIM_MATERIAL_MASK] == perf_far.NAME)
    i = a["indices"][s:s + c]
    img = np.asarray(Image.open(os.path.join(lv, "art", "shapes", "far_blur", perf_far.TEX)))
    uv = (a["tverts"][i] * perf_far.SIZE).astype(int)
    assert (np.abs(img[uv[:, 1], uv[:, 0]].astype(int) - (180, 90, 40)) <= 1).all()
    col = np.frombuffer(new["meshes"][1]["colors"][2], np.uint8).reshape(-1, 4)[i]
    wall = a["verts"][i][:, 2] == 0
    assert (col[wall] == (200, 100, 50, 255)).all() and (col[~wall] == 255).all()   # vertColor only where it was on
    b = open(p, "rb").read()
    assert perf_far.far_step(str(tmp_path)) == {"skipped": "already run"} and open(p, "rb").read() == b


if __name__ == "__main__":
    import pathlib
    import tempfile
    test_encode_raw()
    test_far_step(pathlib.Path(tempfile.mkdtemp()))
    print("ok")
