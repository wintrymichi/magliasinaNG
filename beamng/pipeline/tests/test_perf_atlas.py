"""perf_atlas moves the used islands of an atlas into smaller sheets: every triangle reads the same texels.

    python tests/test_perf_atlas.py        (or pytest)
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
import perf_atlas as pa  # noqa: E402
import perf_textures as pt  # noqa: E402

N = 2048
NAMES = ["mp_a", "mp_cut", "mp_tile", "mp_deco"]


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
    for name, ch in (("atlas.png", 4), ("atlas_o.data.png", 3), ("tile.png", 3), ("deco.png", 3)):
        a = np.repeat(np.repeat(rng.integers(0, 255, (N // 4, N // 4, ch), np.uint8), 4, 0), 4, 1)
        a[::3, ::5] = 7
        if name == "atlas_o.data.png":
            a[..., 1:] = a[..., :1]                             # three equal channels: becomes single channel
        Image.fromarray(a).save(os.path.join(b, name), compress_level=1)
    ref = f"/levels/{pt.LEVEL_NAME}/art/shapes/house/"

    def mat(k, **st):
        return {"name": k, "mapTo": k, "class": "Material", "persistentId": k,
                "Stages": [{a: ref + v if a.endswith("Map") else v for a, v in st.items()}, {}, {}, {}]}
    mats = [mat("mp_a", baseColorMap="atlas.png", vertColor=True),
            mat("mp_cut", baseColorMap="atlas.png", opacityMap="atlas_o.data.png"),
            mat("mp_tile", baseColorMap="tile.png"), mat("mp_deco", baseColorMap="deco.png")]
    with open(os.path.join(b, "a.materials.json"), "w") as h:
        json.dump({m["name"]: m for m in mats}, h)
    with open(os.path.join(lv, "main", "items.level.json"), "w") as h:
        h.write('{"class":"DecalRoad","material":"mp_deco"}\n')
    near = _quads([(2, 2, 700, 500), (1500, 1400 + 7 * N, 2046, 2046 + 7 * N), (1100, 40, 1300, 170),
                   (0, 1800, 150, N), (2, 2, 60, 60 + 2 * N), (50, 50, 90, 90)], [0, 0, 1, 1, 2, 3])
    far = _quads([(1510 - 3 * N, 1500, 2000 - 3 * N, 1900), (300, 1000, 300, 1000)], [0, 0])
    p = os.path.join(b, "house.cdae")
    with open(p, "wb") as f:
        f.write(cdae.encode_details([(300, near), (50, far)], NAMES))
    d = cdae.read(p)                                            # one vertex for two places, a whole tile apart
    m = d["meshes"][0]
    a = cdae.mesh_arrays(m)
    s, c, _ = a["primitives"][0]
    ix, t = a["indices"].copy(), a["tverts"].copy()
    t[np.unique(ix[s + c - 6:s + c])] = [[-0.05, -0.05], [-0.05, -0.01], [-0.01, -0.05], [-0.02, -0.02]]
    t[ix[s]] = 0.0
    ix[s + c - 1] = ix[s]
    m["indices"] = m["indices"][:2] + (ix.tobytes(),)
    m["tverts"] = m["tverts"][:2] + (t.tobytes(),)
    with open(p, "wb") as f:
        f.write(cdae.encode_raw(d))
    return lv, b, p


def _corners(d):
    """[(mesh, first name of the material, attributes of the 3 corners, uv, material)] of all triangles, sorted."""
    out = []
    for i, m in enumerate(d["meshes"]):
        a = cdae.mesh_arrays(m)
        for s, c, k in a["primitives"]:
            name = d["materials"][k & cdae.PRIM_MATERIAL_MASK]["name"]
            for t in a["indices"][s:s + c].reshape(-1, 3):
                key = b"".join(a[x][t].tobytes() for x in ("verts", "norms", "tangents"))
                out.append((i, name.split("_p")[0], key, a["tverts"][t].astype(float), name))
    return sorted(out, key=lambda r: r[:3])


def _mips(path, n=7):
    a = np.asarray(Image.open(path)).astype(np.float32)
    out = [a.reshape(a.shape[0], a.shape[1], -1)]
    while len(out) < n:
        b = out[-1]
        out.append((b[::2, ::2] + b[1::2, ::2] + b[::2, 1::2] + b[1::2, 1::2]) / 4)
    return out


def _texel(T, uv):
    h, w = T.shape[:2]
    p = uv * [w, h] - 0.5
    i = np.floor(p).astype(int)
    a, b = (p - i)[:, :1], (p - i)[:, 1:]
    g = lambda x, y: T[(i[:, 1] + y) % h, (i[:, 0] + x) % w].astype(float)
    return (g(0, 0) * (1 - a) + g(1, 0) * a) * (1 - b) + (g(0, 1) * (1 - a) + g(1, 1) * a) * b


def _materials(b):
    with open(os.path.join(b, "a.materials.json")) as f:
        return json.load(f)


def test_atlas_step(tmp_path):
    lv, b, p = _level(tmp_path)
    old, M0 = cdae.read(p), _materials(b)
    pic = lambda ref: os.path.join(lv, pt.local(ref))
    T0 = {n: _mips(os.path.join(b, n)) for n in ("atlas.png", "atlas_o.data.png")}
    keep = {n: open(os.path.join(b, n), "rb").read() for n in ("tile.png", "deco.png")}
    st = pa.atlas_step(str(tmp_path))
    new, M1 = cdae.read(p), _materials(b)
    assert st.get("families") == 1, st
    assert st["mpx_after"] < 0.8 * st["mpx_before"] and st["vertices_doubled"] >= 1
    assert "tiles: mp_tile" in st["left"].values()
    assert any("mp_deco" in w or "deco.png" in w for w in st["left"].values())
    assert all(open(os.path.join(b, n), "rb").read() == d for n, d in keep.items())
    for k, m in M1.items():                                     # the opaque ones on a sheet without opacity map
        s, s0 = m["Stages"][0], M0[k.split("_p")[0]]["Stages"][0]
        assert m["mapTo"] == k and s.keys() == s0.keys() and s.get("vertColor") == s0.get("vertColor")
        for a, v in s.items():
            if a.endswith("Map"):
                w, h = Image.open(pic(v)).size
                assert not w & (w - 1) and not h & (h - 1)
    assert M1["mp_a"]["Stages"][0]["baseColorMap"] != M1["mp_cut"]["Stages"][0]["baseColorMap"]
    assert Image.open(pic(M1["mp_cut"]["Stages"][0]["opacityMap"])).mode == "L"
    A, B = _corners(old), _corners(new)
    assert [r[:3] for r in A] == [r[:3] for r in B]             # the same triangles with the same corners
    w, T1 = np.concatenate([np.eye(3), np.random.default_rng(1).dirichlet((1, 1, 1), 60)]), {}
    for r0, r1 in zip(A, B):
        if r0[1] not in ("mp_a", "mp_cut"):
            assert (r0[3] == r1[3]).all()
            continue
        for a, v in M1[r1[4]]["Stages"][0].items():
            if a.endswith("Map"):
                now = T1.setdefault(v, _mips(pic(v)))
                was = T0[os.path.basename(M0[r0[1]]["Stages"][0][a])]
                for x, y in zip(was, now):
                    assert np.abs(_texel(x, w @ r0[3])[:, :y.shape[2]] - _texel(y, w @ r1[3])).max() < 0.1
    for m0, m1 in zip(old["meshes"], new["meshes"]):
        assert (m0["bounds"], m0["radius"], m0["indices"][0]) == (m1["bounds"], m1["radius"], m1["indices"][0])
    data = open(p, "rb").read()
    assert pa.atlas_step(str(tmp_path)) == {"skipped": "already run"} and open(p, "rb").read() == data
    assert not [f for _, _, fs in os.walk(lv) for f in fs if f.endswith(".tmp")]


def test_split_into_two_sheets():
    """Islands that fill 5/8 of a sheet go to two smaller ones, never for a material that must stay whole."""
    side = 1024 - 2 * pa.PAD
    K = {int(pa.keys(np.array([[x + pa.PAD, y + pa.PAD, x + pa.PAD + side, y + pa.PAD + side]]))[0])
         for x, y in ((0, 0), (3072, 0), (0, 3072), (3072, 3072), (1536, 1536))}
    f = dict(materials=["m"], joined=set(), size=(4096, 4096), boxes={"m": K})
    P = pa.plan(f, {"m": ["a.png"]}, {"a.png": 1.0})
    assert len(P) == 2 and sum(p["W"] * p["H"] for p in P) * pa.PAD ** 2 == 5 * 1024 ** 2
    assert set(P[0]["keys"].tolist()) | set(P[1]["keys"].tolist()) == K
    P = pa.plan(f, {"m": ["a.png"]}, {"a.png": 1.0}, ["m"])
    assert len(P) == 1 and P[0]["W"] * P[0]["H"] * pa.PAD ** 2 == 8 * 1024 ** 2


def test_places_do_not_overlap():
    rng = np.random.default_rng(2)
    R = [tuple(int(x) for x in rng.integers(1, 9, 2)) for _ in range(40)]
    W, H, P = pa.pack(R)
    m = np.zeros((H, W), int)
    for (w, h), (x, y) in zip(R, P):
        assert x + w <= W and y + h <= H
        m[y:y + h, x:x + w] += 1
    assert m.max() == 1


if __name__ == "__main__":
    import pathlib
    import tempfile
    test_atlas_step(pathlib.Path(tempfile.mkdtemp()))
    test_split_into_two_sheets()
    test_places_do_not_overlap()
    print("ok")
