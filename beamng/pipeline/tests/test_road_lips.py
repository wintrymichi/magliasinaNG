"""road_lips turns the skirt of a carriageway into a slope that ends in the ground, and leaves the top, the yards and
the edges beside a deep drop as they are.

    python tests/test_road_lips.py        (or pytest)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import road_lips as rl  # noqa: E402

LV = os.path.join("levels", rl.LEVEL_NAME)
N, MAXH = 64, 100.0


def _strip(x0, x1, z, y0=10, y1=30, ends=False):
    """A carriageway along y with a 0.5 m skirt on both sides (and at the ends), wound with the normals outwards
    (corners split)."""
    P, T, Nn = [], [], []

    def quad(q, n):
        a = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))
        q = q if a @ np.array(n) > 0 else q[::-1]
        k = len(P)
        P.extend(q), Nn.extend([n] * 4), T.extend([[k, k + 1, k + 2], [k, k + 2, k + 3]])

    for y in range(y0, y1):
        quad([(x0, y, z), (x1, y, z), (x1, y + 1, z), (x0, y + 1, z)], (0, 0, 1))
        for x, s in ((x0, -1), (x1, 1)):
            quad([(x, y, z), (x, y + 1, z), (x, y + 1, z - .5), (x, y, z - .5)], (s, 0, 0))
    for y, s in ((y0, -1), (y1, 1)) if ends else ():
        quad([(x0, y, z), (x1, y, z), (x1, y, z - .5), (x0, y, z - .5)], (0, s, 0))
    return np.array(P, float), np.array(T), np.array(Nn, float)


def _uneven(m):
    """Every other corner at a place 1.5 mm lower, as the rounding of the build leaves them."""
    m[0][::2, 2] -= 0.0015
    return m


def _level(tmp, roads):
    """roads: [(name, material, mesh)] on ground at 50 m, 0 m for x > 50."""
    lv = os.path.join(str(tmp), LV)
    g = os.path.join(lv, "main", "MissionGroup")
    for d in ("level_objects/terrain", "roads/surfaces"):
        os.makedirs(os.path.join(g, d))
    os.makedirs(os.path.join(lv, "art", "shapes", "roads"))
    with open(os.path.join(g, "level_objects", "terrain", "items.level.json"), "w") as f:
        f.write(json.dumps({"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": MAXH, "squareSize": 1}) + "\n")
    q = np.full((N, N), 32768, "<u2")
    q[:, 51:] = 0
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:
        f.write(b"\x09" + np.array([N], "<u4").tobytes() + q.tobytes() + bytes(N * N))
    with open(os.path.join(g, "roads", "surfaces", "items.level.json"), "w") as f:
        for n, mat, (P, T, Nn) in roads:
            d = dict(positions=P, tris=T, tri_materials=np.zeros(len(T), int), normals=Nn, uvs=P[:, :2],
                     colors=np.full((len(P), 4), 255, np.uint8))
            with open(os.path.join(lv, "art", "shapes", "roads", n + ".cdae"), "wb") as h:
                h.write(cdae.encode_details([(350, d), (70, d)], [mat]))
            f.write(json.dumps({"class": "TSStatic", "shapeName": "/" + LV.replace(os.sep, "/")
                                + f"/art/shapes/roads/{n}.cdae", "position": [0, 0, 0]}) + "\n")
    return lv, {n: os.path.join(lv, "art", "shapes", "roads", n + ".cdae") for n, _, _ in roads}


def test_slope(tmp_path):
    z = 50.1 + MAXH / 65535 / 2
    lv, p = _level(tmp_path, [("road", "mp_road_asphalt", _strip(10, 16, z)), ("yard", "mp_hard_asphalt", _strip(24, 30, z)),
                              ("cliff", "mp_road_asphalt", _strip(44, 50, z)),
                              ("over", "mp_road_asphalt", _strip(36, 40, z)), ("under", "mp_path_dirt", _strip(40.2, 43, 49.7))])
    old = {n: open(f, "rb").read() for n, f in p.items()}
    st = rl.road_lips_step(str(tmp_path))
    new = {n: open(f, "rb").read() for n, f in p.items()}
    assert new["yard"] == old["yard"] and new["under"] == old["under"] and st["shapes"] == 3
    a, b = cdae.decode(old["road"]), cdae.decode(new["road"])
    assert a["meshes"][1] == b["meshes"][1]                                       # the far level, bit for bit
    for k in ("indices", "primitives", "tverts", "colors"):
        assert a["meshes"][0].get(k) == b["meshes"][0].get(k)
    (V, _, pa), (W, Nn, _) = rl._parse(a), rl._parse(b)
    I = pa[0][1]
    top = rl._nz(V[I])[:, 2] > .5
    assert (V[I[top]] == W[I[top]]).all() and (Nn[I[top]] == (0, 0, 1)).all()
    n = rl._nz(W[I[~top]])
    assert (n[:, 2] > .8).all() and ((Nn[I[~top]] * n[:, None]).sum(2) > .9).all()        # sloped, facing up and out
    foot = (V != W).any(1)
    assert foot.sum() == (V[:, 2] < z - .1).sum() and (W[foot, 2] < 50).all() and (W[foot, 2] > 49.9).all()
    assert W[foot, 0].min() > 9.5 and W[foot, 0].max() < 16.5
    m = b["meshes"][0]
    assert np.allclose(m["bounds"], np.r_[W.min(0), W.max(0)], atol=1e-3)
    # beside the drop and over the lower path the skirt stays vertical, on the other side it slopes
    for name, x in (("cliff", 50), ("over", 40)):
        V, W = rl._parse(cdae.decode(old[name]))[0], rl._parse(cdae.decode(new[name]))[0]
        assert (V[V[:, 0] == x] == W[V[:, 0] == x]).all() and (V[V[:, 0] < x] != W[V[:, 0] < x]).any()
    assert rl.road_lips_step(str(tmp_path)) == {"skipped": "already run"}
    assert {n: open(f, "rb").read() for n, f in p.items()} == new


def test_cut_between_tiles(tmp_path):
    """The edge of a road cut in two tiles, each with an end face at the cut, stays closed there."""
    z = 50.1 + MAXH / 65535 / 2
    lv, p = _level(tmp_path, [(n, "mp_road_asphalt", _uneven(_strip(10, 16, z, a, b, True))) for n, a, b in
                              (("south", 10, 20), ("north", 20, 30))])
    rl.road_lips_step(str(tmp_path))
    feet = []
    for f in p.values():
        V = rl._parse(cdae.decode(open(f, "rb").read()))[0]
        feet.append({tuple(v) for v in V[(V[:, 2] < z - .05) & (abs(V[:, 1] - 20) < .5)].round(2)})
        assert np.isclose(V[:, 2], z, atol=.002).sum() == 84           # no top corner pulled down
    assert feet[0] == feet[1] and {v[0] for v in feet[0]} != {10, 16}


def test_same_with_workers(tmp_path, monkeypatch):
    """Tiles that share their cuts, settled in the workers or one after the other: the same files."""
    z, out = 50.1 + MAXH / 65535 / 2, []
    for n in ("1", "3"):
        monkeypatch.setenv("TILE_WORKERS", n)
        (tmp_path / n).mkdir()
        _, p = _level(tmp_path / n, [("r%d" % i, "mp_road_asphalt", _uneven(_strip(10 + i % 2, 16, z, y, y + 10, True)))
                                     for i, y in enumerate((5, 15, 25, 35, 45))])
        st = rl.road_lips_step(str(tmp_path / n))
        out.append(({k: open(f, "rb").read() for k, f in p.items()}, {k: v for k, v in st.items() if k != "seconds"}))
    assert out[0] == out[1] and out[0][1]["shapes"] == 5


def test_nothing_to_do(tmp_path):
    lv, p = _level(tmp_path, [("yard", "mp_hard_asphalt", _strip(24, 30, 50.1))])
    rl.road_lips_step(str(tmp_path))
    assert not os.path.exists(os.path.join(str(tmp_path), "levels", rl.LEVEL_NAME, *rl.MARKER.split("/")))


if __name__ == "__main__":
    import pathlib
    import tempfile
    for t in (test_slope, test_cut_between_tiles, test_nothing_to_do):
        t(pathlib.Path(tempfile.mkdtemp()))
    print("ok")
