"""perf_textures cuts the blank part of an atlas and moves the uvs with it: every triangle reads the same texels.

    python tests/test_perf_textures.py        (or pytest)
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
import perf_textures as pt  # noqa: E402

N = 1024


def _quads(uvs, mats):
    """One 1 m quad per uv box (u0, v0, u1, v1 in px, v down), each with its material number."""
    P, U = [], []
    for k, (a, b, c, d) in enumerate(uvs):
        P += [[k, 0, 0], [k + 1, 0, 0], [k + 1, 0, 1], [k, 0, 1]]
        U += [[a / N, 1 - d / N], [c / N, 1 - d / N], [c / N, 1 - b / N], [a / N, 1 - b / N]]
    t = np.concatenate([np.array([[0, 1, 2], [0, 2, 3]]) + 4 * k for k in range(len(uvs))])
    return dict(positions=np.array(P, float), tris=t, tri_materials=np.repeat(mats, 2),
                normals=np.tile([0.0, -1, 0], (len(P), 1)), uvs=np.array(U, float))


def _level(tmp):
    lv = os.path.join(str(tmp), "levels", pt.LEVEL_NAME)
    b = os.path.join(lv, "art", "shapes", "house")
    os.makedirs(b), os.makedirs(os.path.join(lv, "main"))
    rng = np.random.default_rng(0)
    for name, ch, blank in (("atlas.png", 3, 255), ("atlas_o.data.png", 1, 255), ("strip.png", 3, 255),
                            ("page.png", 3, 0), ("twice.png", 3, 255), ("deco.png", 3, 255)):
        a = np.full((N, N, ch), blank, np.uint8)
        a[2:150, 2:900] = rng.integers(0, 255, (148, 898, ch), np.uint8) if name != "page.png" else (0, 175, 80)
        Image.fromarray(a.squeeze()).save(os.path.join(b, name), compress_level=1)
    ref = f"/levels/{pt.LEVEL_NAME}/art/shapes/house/"

    def mat(k, **st):
        return {"name": k, "mapTo": k, "class": "Material", "persistentId": k,
                "Stages": [{a: ref + v if a.endswith("Map") else v for a, v in st.items()}, {}, {}, {}]}
    mats = [mat("mp_a", baseColorMap="atlas.png", vertColor=True),
            mat("mp_cut", baseColorMap="atlas.png", opacityMap="atlas_o.data.png"),
            mat("mp_strip", baseColorMap="strip.png"),
            mat("mp_page", baseColorMap="page.png"), mat("mp_twice", baseColorMap="twice.png"),
            mat("mp_deco", baseColorMap="deco.png"), mat("mp_cb_concrete", baseColorFactor=[0.5, 0.5, 0.5, 1])]
    for f, m in (("a", mats), ("b", [mat("mp_twice", baseColorMap="twice.png", roughnessFactor=0.1)])):
        with open(os.path.join(b, f + ".materials.json"), "w") as h:
            json.dump({m_["name"]: m_ for m_ in m}, h)
    with open(os.path.join(lv, "main", "items.level.json"), "w") as h:
        h.write('{"class":"DecalRoad","material":"mp_deco"}\n')
    near = _quads([(2, 2, 100, 90), (400, 60 + 7 * N, 890, 148 + 7 * N), (2, 2, 60, 60 + 2 * N), (50, 50, 50, 50),
                   (2, 2, 90, 90), (2, 2, 90, 90), (2, 2, 90, 90)], [0, 1, 2, 3, 4, 5, 6])
    far = _quads([(300 - 3 * N, 2, 500 - 3 * N, 148)], [0])
    p = os.path.join(b, "house.cdae")
    with open(p, "wb") as f:
        f.write(cdae.encode_details([(300, near), (50, far)],
                                    ["mp_a", "mp_cut", "mp_strip", "mp_page", "mp_twice", "mp_deco",
                                     "mp_rst_concrete"]))
    return lv, b, p


def _uvs(d):
    """{(mesh, material): uv of the triangles}"""
    out = {}
    for i, m in enumerate(d["meshes"]):
        a = cdae.mesh_arrays(m)
        for s, c, k in a["primitives"]:
            out[i, d["materials"][k & cdae.PRIM_MATERIAL_MASK]["name"]] = a["tverts"][a["indices"][s:s + c]]
    return out


def test_textures_step(tmp_path):
    lv, b, p = _level(tmp_path)
    names = ("atlas.png", "atlas_o.data.png", "strip.png", "page.png", "twice.png", "deco.png")
    pic = {n: np.asarray(Image.open(os.path.join(b, n))) for n in names}
    old = cdae.read(p)
    st = pt.textures_step(str(tmp_path))
    new = cdae.read(p)
    size = {n: Image.open(os.path.join(b, n)).size for n in names}
    assert size["atlas.png"] == size["atlas_o.data.png"] == (N, 256)            # both maps, height only
    assert size["strip.png"] == size["twice.png"] == size["deco.png"] == (N, N)  # a tile and more, unclear, a decal
    assert size["page.png"] == (pt.FLAT_MIN, pt.FLAT_MIN)
    A, B = _uvs(old), _uvs(new)
    for (i, k), uv in A.items():
        if k in ("mp_a", "mp_cut"):
            now = np.asarray(Image.open(os.path.join(b, "atlas.png")))
            assert (B[i, k] == uv * np.float32([1, 4])).all()
            w = np.random.default_rng(1).dirichlet((1, 1, 1), 50)
            for t0, t1 in zip(uv.reshape(-1, 3, 2), B[i, k].reshape(-1, 3, 2)):
                q0, q1 = np.floor(w @ t0 * N).astype(int), np.floor(w @ t1 * [N, 256]).astype(int)
                assert (pic["atlas.png"][q0[:, 1] % N, q0[:, 0] % N] == now[q1[:, 1] % 256, q1[:, 0] % N]).all()
        else:
            assert (B[i, k] == uv).all()
    for m0, m1 in zip(old["meshes"], new["meshes"]):
        assert dict(m0, tverts=0) == dict(m1, tverts=0)                         # nothing but the uvs changed
    assert tuple(np.asarray(Image.open(os.path.join(b, "page.png")))[3, 3]) == (0, 175, 80)
    with open(os.path.join(b, "a.materials.json")) as f:
        m = json.load(f)["mp_rst_concrete"]
    assert m["mapTo"] == "mp_rst_concrete" and m["Stages"][0]["baseColorFactor"] == [0.5, 0.5, 0.5, 1]
    assert st["left"].keys() == {"art/shapes/house/twice.png", "art/shapes/house/deco.png"}
    data = open(p, "rb").read()
    assert pt.textures_step(str(tmp_path)) == {"skipped": "already run"} and open(p, "rb").read() == data
    os.remove(os.path.join(lv, pt.MARK))                                        # a second pass finds nothing left
    assert pt.textures_step(str(tmp_path)).get("skipped") == "nothing to do" and open(p, "rb").read() == data
    assert not os.path.exists(os.path.join(lv, pt.MARK))


if __name__ == "__main__":
    import pathlib
    import tempfile
    test_textures_step(pathlib.Path(tempfile.mkdtemp()))
    print("ok")
