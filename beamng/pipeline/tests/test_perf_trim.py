"""perf_trim takes out only faces that lie under the ground, in another box or between two rail segments.

    python tests/test_perf_trim.py        (or pytest)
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
import perf_trim  # noqa: E402

LV = perf_trim.LEVEL_NAME


class Soup:
    def __init__(self):
        self.P, self.N, self.M = [], [], []

    def quad(self, p, n, mat):
        self.P.append(np.array(p, float)), self.N.append(n), self.M.append(mat)

    def box(self, o, s, mat, skip=()):
        """The sides of pura_cantonale.Mesh.box3, in its order: x along the wall, y out of it."""
        x, y, z = np.diag(np.array(s, float))
        o = np.array(o, float)
        for k, p, n in (("+y", [o + y, o + y + x, o + y + x + z, o + y + z], y), ("-y", [o + x, o, o + z, o + x + z], -y),
                        ("+x", [o + x + y, o + x, o + x + z, o + x + y + z], x), ("-x", [o, o + y, o + y + z, o + z], -x),
                        ("+z", [o + z, o + z + x, o + z + x + y, o + z + y], z), ("-z", [o + y, o + y + x, o + x, o], -z)):
            if k not in skip:
                self.quad(p, n / np.linalg.norm(n), mat)

    def detail(self):
        P, T = np.concatenate(self.P), []
        for i, (p, n) in enumerate(zip(self.P, self.N)):
            f = np.cross(p[1] - p[0], p[2] - p[0]) @ n > 0        # counter-clockwise from outside
            T += [[4 * i, 4 * i + 1, 4 * i + 2], [4 * i, 4 * i + 2, 4 * i + 3]] if f else \
                 [[4 * i, 4 * i + 2, 4 * i + 1], [4 * i, 4 * i + 3, 4 * i + 2]]
        order = np.argsort(np.repeat(self.M, 2), kind="stable")
        return dict(positions=P, tris=np.array(T)[order], tri_materials=np.repeat(self.M, 2)[order],
                    normals=np.repeat(self.N, 4, 0), uvs=np.zeros((len(P), 2)), colors=np.full((len(P), 4), 255, np.uint8))


def _level(tmp):
    lv = os.path.join(str(tmp), "levels", LV)
    for d in ("main/x", "art/shapes/buildings/case_auto", "art/shapes/railway"):
        os.makedirs(os.path.join(lv, d))
    n = 64
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:      # flat ground at z = 10
        f.write(struct.pack("<BI", 9, n) + np.full(n * n, 10, "<u2").tobytes() + bytes(n * n) + struct.pack("<I", 0))
    items = [{"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": 65535.0, "squareSize": 1.0}]

    def put(rel, levels, names):
        with open(os.path.join(lv, rel), "wb") as f:
            f.write(cdae.encode_details(levels, names))
        items.append({"class": "TSStatic", "shapeName": f"/levels/{LV}/{rel}", "position": [30.0, 30.0, 10.0]})
    s = Soup()
    for x in (0.0, 1.07):                                         # a window: jambs, lintel, sill
        s.box([x - 0.07, 0, 1.0 - 0.07], [0.07, 0.05, 1.54], 0, ("-y",))
    s.box([0, 0, 2.4], [1.0, 0.05, 0.07], 0, ("-y",))
    s.box([-0.08, 0, 0.93], [1.16, 0.12, 0.06], 0, ("-y",))
    s.box([-0.02, -0.01, 3.0], [0.04, 0.04, 1.0], 0, ("-z", "+z"))    # a post in a handrail open below: all of it stays
    s.box([-1, -0.02, 3.95], [2.0, 0.06, 0.06], 0, ("-z",))
    s.quad([[0, 0.012, 1], [1, 0.012, 1], [1, 0.012, 2.4], [0, 0.012, 2.4]], [0, 1, 0], 1)
    near = Soup()
    near.__dict__ = {k: list(v) for k, v in s.__dict__.items()}
    far = Soup()
    far.quad(s.P[-1], s.N[-1], 1)
    for t in (near, far):
        for z in (-2.0, -0.2, 0.2, 2.0):                          # corner stones: one buried, one half out of the ground
            t.box([3, 0, z], [0.6, 0.025, 0.28], 2, ("-y",))
    put("art/shapes/buildings/case_auto/auto_+00_+00.cdae", [(20, near.detail()), (4, far.detail())],
        ["mp_auto_metal", "mp_auto_atlas", "mp_auto_plaster"])
    r = Soup()
    for y in range(3):
        r.box([0, y, 0], [0.07, 1, 0.15], 0, ("-z", "+z"))
        r.box([3, y * 1.01, 0], [0.07, 1, 0.15], 0, ("-z", "+z"))     # 1 cm between the segments: the caps show
    put("art/shapes/railway/rail_+00_+00.cdae", [(10, r.detail())], ["mp_rail_steel"])
    with open(os.path.join(lv, "main/x/items.level.json"), "w") as f:
        f.write("\n".join(json.dumps(o) for o in items))
    return lv


def _quads(p, k):
    d = cdae.read(p)
    ms = perf_trim.levels(d)[k][1]
    f = perf_trim.Faces(d, ms[0])
    assert int(f.T.max()) + 1 == len(np.unique(f.T)) == len(f.V)      # no unused vertex
    return d, f.quads()


def test_trim_step(tmp_path):
    lv = _level(tmp_path)
    p, q = (os.path.join(lv, "art/shapes", x) for x in ("buildings/case_auto/auto_+00_+00.cdae", "railway/rail_+00_+00.cdae"))
    old = cdae.read(p)
    st = perf_trim.trim_step(str(tmp_path))
    new, f = _quads(p, 0)
    a = st["families"]["case_auto"]["triangles"]
    # the two ends of the lintel, the two feet of the jambs; the stone 1.7 m down in both levels; the far stones flat
    assert a["closed_in"] == 8 and a["buried"] == 20
    assert np.isclose(f.C, [-0.035, 0.025, 2.47]).all(1).sum() == 1 and not np.isclose(f.C, [-0.035, 0.025, 0.93]).all(1).any()
    assert not np.isclose(f.C[:, 0], 0).any() or (np.isclose(f.C[:, 0], 0) & (f.C[:, 2] > 2.99)).any()
    assert (f.C[:, 2] > 2.9).sum() == 4 + 5                       # post and handrail whole
    assert (f.names[f.tri] == "mp_auto_atlas").sum() == 1
    assert old["details"] == new["details"] and old["radius"] == new["radius"] and old["center"] == new["center"]
    _, g = _quads(p, 1)
    stones = g.names[g.tri] == "mp_auto_plaster"
    assert a["stone_sides"] == 3 * 8 and stones.sum() == 3 and (g.N[stones][:, 1] > 0.99).all()
    assert st["families"]["railway"]["triangles"]["rail_caps"] == 8
    _, r = _quads(q, 0)
    assert len(r.tri) == 6 * 4 - 4 and (np.isclose(r.C[:, 0], 0.035) & (np.abs(r.N[:, 1]) > 0.9)).sum() == 2
    b = open(p, "rb").read()
    assert perf_trim.trim_step(str(tmp_path)) == {"skipped": "already run"} and open(p, "rb").read() == b
    os.remove(os.path.join(lv, perf_trim.MARK))                   # without the marker too: nothing left to take
    assert perf_trim.trim_step(str(tmp_path)) == {"skipped": "nothing hidden"}
    assert not os.path.exists(os.path.join(lv, perf_trim.MARK)) and open(p, "rb").read() == b


def test_no_shapes(tmp_path):
    os.makedirs(tmp_path / "levels" / LV / "main")
    assert perf_trim.trim_step(str(tmp_path)) == {"skipped": "no .cdae"}
    assert not os.path.exists(tmp_path / "levels" / LV / "art")


if __name__ == "__main__":
    import pathlib
    import tempfile
    test_trim_step(pathlib.Path(tempfile.mkdtemp()))
    test_no_shapes(pathlib.Path(tempfile.mkdtemp()))
    print("ok")
