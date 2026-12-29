"""one_tree.py: the far trees in the game's own models: same trees, same height, no new file, a second run changes nothing."""
import json
import os
import numpy as np
import canopy
import far_trees
import one_tree
from config import LEVEL_NAME

NEAR = "tree_oak_large_b"


def level(tmp_path):
    lv = tmp_path / "levels" / LEVEL_NAME
    for d in ("forest", "art/forest", "art/shapes/trees"):
        (lv / d).mkdir(parents=True)
    rng = np.random.default_rng(3)
    managed = {NEAR: {"name": NEAR, "class": "TSForestItemData", "shapeFile": "/levels/east_coast_usa/x.dae"}}
    for n in ("far_broad_a", "far_narrow_b", "far_fir_c"):
        rows = [{"ctxid": 1, "pos": [round(float(v), 3) for v in rng.uniform(0, 500, 3)], "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1],
                 "scale": round(float(s), 4), "type": n} for s in rng.uniform(0.4, 3.5, 200)]
        (lv / "forest" / f"{n}.forest4.json").write_text("".join(json.dumps(r) + "\n" for r in rows))
        managed[n] = {"name": n, "class": "TSForestItemData", "shapeFile": f"/levels/{LEVEL_NAME}/art/shapes/trees/{n}.dae"}
        (lv / "art/shapes/trees" / f"{n}.dae").write_text("x")
    (lv / "forest" / f"{NEAR}.forest4.json").write_text('{"pos":[1,2,3],"scale":1,"type":"%s"}\n' % NEAR)
    (lv / "art/forest/managedItemData.json").write_text(json.dumps(managed))
    return lv


def trees(lv):
    out = {}
    for f in sorted((lv / "forest").iterdir()):
        for ln in f.read_text().splitlines():
            o = json.loads(ln)
            assert f.name == o["type"] + ".forest4.json"
            out[tuple(o["pos"])] = o
    return out


def height(o):
    m = one_tree.OLD.match(o["type"])
    return (far_trees.H0 if m else canopy.model_sizes()[o["type"]][0]) * o["scale"]


def test_every_tree_stays_in_a_model_of_the_game(tmp_path):
    lv = level(tmp_path)
    a = trees(lv)
    got = one_tree.one_tree_step(str(tmp_path))
    b = trees(lv)
    assert got["trees"] == 600 and a.keys() == b.keys()
    managed = json.loads((lv / "art/forest/managedItemData.json").read_text())
    for p, o in b.items():
        assert not one_tree.OLD.match(o["type"]) and o["type"] in managed
        if o["type"] != NEAR:
            assert abs(height(o) - height(a[p])) < 0.01
            assert ("fir" in o["type"]) == ("fir" in a[p]["type"])
            d = managed[o["type"]]
            assert d["collidable"] is False and d["shapeFile"].startswith(("/levels/east_coast_usa/", "/levels/italy/"))
            assert os.path.basename(d["shapeFile"]) == o["type"][4:] + ".dae"
    assert b[(1, 2, 3)] == a[(1, 2, 3)]
    assert not list((lv / "art/shapes/trees").glob("far_*")) and not any(one_tree.OLD.match(n) for n in managed)


def test_idempotent_and_the_same_in_two_runs(tmp_path):
    lv, lw = level(tmp_path / "a"), level(tmp_path / "b")
    one_tree.one_tree_step(str(tmp_path / "a"))
    one_tree.one_tree_step(str(tmp_path / "b"), box=(0, 0, 250, 500))         # a trial box, then the rest
    assert any(one_tree.OLD.match(o["type"]) for o in trees(lw).values()) and list((lw / "art/shapes/trees").glob("far_*"))
    one_tree.one_tree_step(str(tmp_path / "b"))
    assert trees(lv) == trees(lw)
    files = {f: f.read_bytes() for f in lv.rglob("*") if f.is_file()}
    assert one_tree.one_tree_step(str(tmp_path / "a"))["trees"] == 0
    assert files == {f: f.read_bytes() for f in lv.rglob("*") if f.is_file()}
