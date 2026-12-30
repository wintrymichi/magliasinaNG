"""The edits put on a zone as the pipeline builds it (the finish step shared_edits)."""
import copy
import hashlib
import json
import os

import numpy as np

from shared import apply
from shared.level import write_in_place
from shared.plain import PlainZone

from conftest import box_glb
from test_apply import snapshot
from test_importer import two  # noqa: F401


def opened(root, grid):
    return PlainZone(os.path.join(root, "levels", "za"), "za", grid)


def run(root, grid, es, shared=""):
    lv = opened(root, grid)
    es = [apply.link_lights(lv, e) for e in es]
    pl = apply.plan(lv, es)
    apply.execute(lv, pl, es, shared, "v2")
    return pl, sorted(write_in_place(lv))


def state(root, grid, id_):
    lv = opened(root, grid)
    th = lv.by_id(id_)
    return lv.state(th) if th else None


def test_the_four_changes_once_and_nothing_else(two, grid, make, shared):  # noqa: F811
    root = two[0]
    lamp_id, tree_id = "i:prop_italy_light_single@3000,5000", "i:prop_italy_light_single@6000,6000"
    st, tree = state(root, grid, lamp_id), state(root, grid, tree_id)
    box_glb(os.path.join(shared, "models", "hut.glb"))
    data = open(os.path.join(shared, "models", "hut.glb"), "rb").read()
    hut = {"asset": "model:hut.glb", "kind": "object", "p": [50.0, 60.0, 301.0], "q": [0, 0, 0.5 ** 0.5, 0.5 ** 0.5], "s": 1,
           "group": "buildings", "sha256": hashlib.sha256(data).hexdigest(), "materials": {}}
    after = dict(copy.deepcopy(st), p=[41.0, 52.25, 300.1])
    before = opened(root, grid).samples(0, np.array([20, 21]), np.array([10, 10]))
    es = [make(st, after, lamp_id), make(tree, None, tree_id), make(None, hut, "n:12345678-aaaa"),
          make.ground([20, 21], [10, 10], before.tolist(), (before + 9).tolist())]
    was = snapshot(root)
    pl, files = run(root, grid, es, shared)
    assert set(pl.status.values()) == {"pending"}, pl.conflicts
    assert files == sorted(["art/shapes/shared/hut-%s.cdae" % hut["sha256"][:8], "forest/a.forest4.json",
                            "main/MissionGroup/buildings/items.level.json", "main/MissionGroup/items.level.json",
                            "main/MissionGroup/props/street_lights/items.level.json", "shared_edits.json", "theTerrain.ter"])
    assert np.allclose(state(root, grid, lamp_id)["p"], after["p"], atol=0.01)              # it kept its ID
    assert state(root, grid, tree_id) is None
    got = state(root, grid, "n:12345678-aaaa")
    assert got["asset"] == "model:hut.glb" and np.allclose(got["q"], hut["q"], atol=1e-6) and got["p"] == hut["p"]
    assert (opened(root, grid).samples(0, np.array([20, 21, 22]), np.array([10] * 3))[:2] == before + 9).all()
    lines = open(os.path.join(root, "levels", "za", "main/MissionGroup/buildings/items.level.json")).read().splitlines()
    o = json.loads(lines[0])
    assert o["shapeName"].startswith("/levels/za/art/shapes/shared/hut-") and o["__parent"] == "buildings"
    ground = [snapshot(root)["levels/za/theTerrain.ter"], was["levels/za/theTerrain.ter"]]
    assert sum(a != b for a, b in zip(*ground)) <= 4
    now = snapshot(root)
    pl, files = run(root, grid, es, shared)                                                 # a second run changes no file
    assert set(pl.status.values()) == {"applied"} and files == [] and snapshot(root) == now


def test_a_line_that_did_not_change_keeps_its_bytes(two, grid, make):  # noqa: F811
    root, id_ = two[0], "i:prop_italy_light_single@6000,6000"
    st = state(root, grid, id_)
    p = os.path.join(root, "levels", "za", "forest", "a.forest4.json")
    was = open(p).read().splitlines()
    run(root, grid, [make(st, dict(st, s=1.5), id_)])
    now = open(p).read().splitlines()
    assert now[0] == was[0] and json.loads(now[1]) == dict(json.loads(was[1]), scale=1.5)
    # the pipeline makes the zone again from nothing: the edit comes back on it
    open(p, "w").write("\n".join(was) + "\n")
    os.remove(os.path.join(root, "levels", "za", "shared_edits.json"))
    assert run(root, grid, [])[1] == []


def test_a_change_of_the_pipeline_is_told(two, grid, make):  # noqa: F811
    root, id_ = two[0], "i:prop_italy_light_single@6000,6000"
    e = make(dict(state(root, grid, id_), s=0.5), None, id_)
    pl, files = run(root, grid, [e])
    assert pl.status == {e["id"]: "conflict"} and files == []
