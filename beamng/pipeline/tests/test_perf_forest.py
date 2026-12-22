"""perf_forest joins single verge plants two by two without losing, moving or retyping one.

    python tests/test_perf_forest.py        (or pytest)
"""
import json
import os
import re
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import bng  # noqa: E402
import perf_forest as pf  # noqa: E402

KINDS = ("edge_tuft_a", "edge_tall_b")


def _dae(path, xs, h, size):
    mb = bng.MeshBuilder()
    for x in xs:
        mb.add("grass", [[x - 0.1, 0.05, -0.03], [x + 0.1, 0.05, -0.03], [x + 0.1, 0.05, h], [x - 0.1, 0.05, h]],
               [[0, 0], [1, 0], [1, 1], [0, 1]], np.tile([0.0, 0, 1], (4, 1)), tris=[[0, 1, 2], [0, 2, 3]])
    mb.write_dae(path, name="plant", detail=size, weld=False)


def _level(tmp):
    lv = os.path.join(str(tmp), "levels", pf.LEVEL_NAME)
    gc = os.path.join(lv, *pf.GC.split("/"))
    for d in (gc, os.path.join(lv, "forest"), os.path.join(lv, "art", "forest")):
        os.makedirs(d)
    _dae(f"{gc}/edge_tuft_a.dae", [0.2], 0.4, 12)
    _dae(f"{gc}/edge_tall_b.dae", [-0.2, 0.1], 0.9, 12)
    _dae(f"{gc}/edge_clump_r1_0.dae", [-0.8, -0.3, 0.3, 0.8], 0.6, 42)
    rng = np.random.default_rng(5)
    row = []
    for i in range(80):                                       # 40 couples 5 m apart; every 4th is too steep to join
        z = 100.0 + (0.3 if i % 8 == 1 else 0.03 * (i % 2))
        x = round(i // 2 * 5 + i % 2 * 0.43, 3)
        row.append((KINDS[int(rng.integers(0, 2))], [x, 7.0, z], 0.95 + 0.1 * (i % 2)))
    files = {k: [json.dumps({"ctxid": 1, "pos": p, "rotationMatrix": bng.rot_matrix_z(i * 0.7), "scale": round(s, 3),
                             "type": k}, separators=(",", ":"))
                 for i, (t, p, s) in enumerate(row) if t == k] for k in KINDS}
    files["edge_clump_r1_0"] = ['{"ctxid":1,"pos":[1.0,2.0,3.0],"rotationMatrix":[1,0,0,0,1,0,0,0,1],"scale":1.0,'
                                '"type":"edge_clump_r1_0"}']
    for k, v in files.items():
        with open(f"{lv}/forest/{k}.forest4.json", "w") as f:
            f.write("".join(x + "\n" for x in v))
    with open(f"{lv}/art/forest/managedItemData.json", "w") as f:
        json.dump({k: {"name": k, "shapeFile": f"/levels/{pf.LEVEL_NAME}/{pf.GC}/{k}.dae"} for k in files}, f)
    return lv, row


def _read(lv, k):
    with open(f"{lv}/forest/{k}.forest4.json") as f:
        return [json.loads(x) for x in f]


def _tree(lv):
    return {p: open(p, "rb").read() for d, _, fs in os.walk(lv) for p in (os.path.join(d, f) for f in fs)}


def test_forest_step(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "MIN_ITEMS", 2)
    lv, row = _level(tmp_path)
    keep = f"{lv}/forest/edge_tuft_a.keep"
    os.link(f"{lv}/forest/edge_tuft_a.forest4.json", keep)     # the level may be a hard-linked copy
    before = open(keep, "rb").read()
    st = pf.forest_step(str(tmp_path))
    assert open(keep, "rb").read() == before
    assert st["pairs"] >= 25 and st["items_after"] == st["items_before"] - st["pairs"] == 81 - st["pairs"]
    managed = json.load(open(f"{lv}/art/forest/managedItemData.json"))
    got = [(k, o["pos"], o["scale"]) for k in KINDS for o in _read(lv, k)]
    for name in st["pair_shapes"]:
        assert name.startswith(("edge_tuft_", "edge_tall_")) and not re.fullmatch(pf.SINGLE, name)    # lite thins them
        assert os.path.exists(lv + managed[name]["shapeFile"].split(pf.LEVEL_NAME, 1)[1])
        two = ["edge_%s_%s" % (x[:4], x[4:]) for x in name.split("_")[3:5]]
        d = pf.FIRST + int(name.split("_")[5]) * pf.STEP
        parts, size, _ = pf.shape(f"{lv}/{pf.GC}/{name}.dae")
        assert len(parts[0][4]) == sum({"edge_tuft_a": 2, "edge_tall_b": 4}[k] for k in two)      # every blade
        for o in _read(lv, name):
            assert o["type"] == name and max(len(str(v)) for v in o["rotationMatrix"]) <= 9
            for sg, k in zip((-1, 1), two):
                got.append((k, list(np.array(o["pos"]) + sg * o["scale"] * d / 2 * np.array(o["rotationMatrix"][:3])),
                            o["scale"]))
    assert Counter(k for k, _, _ in got) == Counter(k for k, _, _ in row)
    left = list(row)
    for k, p, s in got:                                      # each plant has one of its kind within 3 cm of its place
        j = min(range(len(left)), key=lambda i: (left[i][0] != k, np.abs(np.subtract(left[i][1], p)).sum()))
        q = left.pop(j)
        assert q[0] == k and np.hypot(q[1][0] - p[0], q[1][1] - p[1]) < 0.03 and abs(q[1][2] - p[2]) < 0.03
        assert abs(q[2] - s) <= pf.SCALE_TOL
    assert not left
    steep = {tuple(p) for i, (_, p, _) in enumerate(row) if i % 8 < 2}
    assert steep <= {tuple(o["pos"]) for k in KINDS for o in _read(lv, k)}
    size = int(re.search(r'node id="[^"]*_a(\d+)"', open(f"{lv}/{pf.GC}/edge_clump_r1_0.dae").read())[1])
    assert size < 42 and st["clump_shapes"]["edge_clump_r1_0"][:2] == [42, size]
    t = _tree(lv)
    assert pf.forest_step(str(tmp_path)) == {"skipped": "already run"} and _tree(lv) == t


def test_short_and_empty(tmp_path):
    a = b'{"pos":[1.12345678,2,3],"rotationMatrix":[-0.5723639191071794,1e-17,-0.0,0.1,-1.2e-09,1],"scale":0.8}\n'
    assert pf.short(a) == b'{"pos":[1.12345678,2,3],"rotationMatrix":[-0.572364,0,-0.0,0.1,0,1],"scale":0.8}\n'
    os.makedirs(os.path.join(str(tmp_path), "forest"))
    assert "skipped" in pf.forest_step(str(tmp_path)) and not os.path.exists(os.path.join(str(tmp_path), pf.MARK))
