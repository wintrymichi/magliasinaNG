"""What the Godot panel writes becomes edits with the map's own words and numbers."""
import json
import os

import numpy as np
import pytest

from shared import draft, edits, turn
from shared.level import put, write_in_place

from conftest import OAK, box_glb
from test_apply import lamp, snapshot
from test_sync import cmd  # noqa: F401


def T(st, grid, tile=(1, 1), move=(0, 0, 0), k=1.0):
    """A state's place as the exporter and Godot have it, rounded as in the package and in 32 bits."""
    x, y, z = st["p"]
    q = st["q"]
    s = st["s"] if isinstance(st["s"], list) else [st["s"]] * 3
    v = [x - grid.x0 - tile[0] * grid.tile_m + move[0], z + move[1], grid.y0 + tile[1] * grid.tile_m - y + move[2],
         q[0], q[2], -q[1], q[3], s[0] * k, s[2] * k, s[1] * k]
    return np.round(np.array(v, "f4"), 4).tolist()


def thing(level, grid, id_, **kw):
    st = level.state(level.by_id(id_))
    return {"id": id_, "mesh": "m", "was": T(st, grid), "now": T(st, grid, **kw)}


def write(tmp_path, tile=(1, 1), **kw):
    p = tmp_path / "draft.json"
    p.write_text(json.dumps({"format": 1, "tile": list(tile), "things": [], "added": [], "notes": [], **kw}))
    return str(p)


def test_every_kind_of_change_comes_out_as_an_edit(cmd, level, grid, shared, tmp_path):  # noqa: F811
    cmd("to-godot")
    id_, st = lamp(level)
    oak = next(t.id for t in level.things((1, 1)) if t.id.startswith("i:tree_oak"))
    glb = str(tmp_path / "Casa mia.glb")
    box_glb(glb, material="Tetto")
    h = grid.z0 + (2809 + 16) * grid.step                         # the made-up ground rises by a step a sample, from 0 in each block
    d = dict(things=[thing(level, grid, id_, move=(2.0, 0, -0.5)), dict(thing(level, grid, oak), now=None),
                     {"id": "s:za/buildings/bld_+01_+01", "mesh": "b", "was": [0] * 10, "now": None}],
             added=[{"model": glb, "now": [5, 300, -5, 0, 0, 0, 1, 1, 1, 1]}, {"copy_of": id_, "now": T(st, grid, move=(0, 0, 3))},
                    {"asset": "prop_clutter_city_bench_wood", "now": [7, 300, -9, 0, 0.7071068, 0, 0.7071068, 1.1, 1.1, 1.1]}],
             ground={"i": [0, 16], "j": [3, 3], "was": [h, h - 16 * grid.step], "now": [h + 0.5, h + 0.5 - 16 * grid.step]},
             notes=[{"text": "qui manca un muro", "p": [1, 2, -3]}])
    p, was = write(tmp_path, **d), snapshot(shared)
    out = cmd("from-godot", p, "--dry-run")
    assert "7 changes" in out and "pipeline" in out and snapshot(shared) == was
    cmd("from-godot", p, "--report", str(tmp_path / "r.json"))
    rep = json.load(open(tmp_path / "r.json"))
    ops = [(e["type"], e.get("op")) for e in rep["edits"]]
    assert ops == [("object", "change"), ("object", "delete"), *[("object", "add")] * 3, *[("terrain", None)] * (len(ops) - 6), ("note", None)]
    assert rep["code"] == 0 and ["fixed", "s:za/buildings/bld_+01_+01"] in rep["told"] and ["material", "Tetto=bld_roof_coppi"] in rep["told"]
    es, bad = edits.load(shared, grid)
    assert not bad
    e = es[0]
    assert e["before"] == st and e["after"]["q"] == st["q"] and e["after"]["s"] == st["s"]           # only the place moved
    assert np.allclose(np.subtract(e["after"]["p"], st["p"]), [2.0, 0.5, 0.0], atol=1e-3)
    bench = es[4]["after"]
    assert turn.angle(bench["q"], [0, 0, 0.5 ** 0.5, 0.5 ** 0.5]) < 0.01 and bench["s"] == 1.1
    assert es[2]["after"]["materials"] == {"Tetto": "bld_roof_coppi"}
    cmd("to-beamng", "--no-branch")
    cmd("to-godot")
    assert "applied" not in cmd("status")
    cmd("check")
    assert "0 files of the level" not in cmd("to-beamng", "--no-branch", "--dry-run")
    # nothing was touched since: the same scene, opened again, has nothing to send
    assert "0 changes" in cmd("from-godot", write(tmp_path))


def test_the_ground_of_two_tiles_and_a_scene_that_is_old(cmd, level, grid, shared, tmp_path):  # noqa: F811
    id_, st = lamp(level)
    old = thing(level, grid, id_, move=(2.0, 0, 0))
    old["was"][0] += 1.0
    assert "update the Godot map first" in cmd("from-godot", write(tmp_path, things=[old]), code=2)
    g = {"i": [16], "j": [0], "was": [100.0], "now": [101.0]}
    assert "update the Godot map first" in cmd("from-godot", write(tmp_path, ground=g), code=2)
    assert edits.load(shared, grid) == ([], [])
    with pytest.raises(draft.DraftError):
        draft.Reader({"format": 2, "tile": [1, 1]}, grid, None, "a", "v")


@pytest.mark.parametrize("keep", ["mine", "map"])
def test_a_conflict_is_decided_and_both_versions_stay(cmd, root, level, grid, shared, make, tmp_path, keep):  # noqa: F811
    id_ = next(t.id for t in level.things((0, 3)) if t.id.startswith("i:tree_oak"))
    st = level.state(level.by_id(id_))
    e = make(st, dict(st, p=[st["p"][0] + 1, st["p"][1], st["p"][2]]), id_)
    edits.save(shared, e)
    th = level.by_id(id_)                                            # the pipeline: another tree there
    row = level.tile("tree", (0, 3))
    row[next(i for i, r in enumerate(row) if r is th.ref)] = [OAK, *th.ref[1:5], 1.7]
    level.touched.add((0, 3))
    write_in_place(level)
    cmd("status", "--report", str(tmp_path / "r.json"), code=1)
    c = json.load(open(tmp_path / "r.json"))["conflicts"][0]
    assert c["where"]["map"]["t"][7] == 1.7 and c["where"]["after"]["t"][0] == pytest.approx(4.0, abs=1e-3)
    cmd("resolve", e["id"], "--keep", keep)
    assert os.path.exists(os.path.join(shared, "edits", "archive", "za", e["id"] + ".json"))
    left, _ = edits.load(shared, grid)
    if keep == "map":
        assert left == []
    else:
        assert left[0]["before"]["s"] == 1.7 and left[0]["after"]["p"] == e["after"]["p"]
    cmd("to-beamng", "--no-branch")
    put(str(tmp_path / "x"), b"")
