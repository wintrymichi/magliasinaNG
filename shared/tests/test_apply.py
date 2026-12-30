"""The edits done to a finished zone: in the right place, once, and never against a change of the map."""
import copy
import hashlib
import json
import os

import numpy as np
import pytest

from shared import apply, edits, ids, turn
from shared.level import Level, write_in_place, write_overlay

from conftest import BENCH, box_glb, place


def snapshot(d):
    out = {}
    for dp, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, d)] = open(p, "rb").read()
    return out


def run(root, grid, es, shared="", version="v2"):
    """The edits into the level itself. Returns (plan, files written)."""
    lv = Level(root, grid)
    es = [apply.link_lights(lv, e) for e in es]
    pl = apply.plan(lv, es)
    apply.execute(lv, pl, es, shared, version)
    return pl, write_in_place(lv), es


def thing(root, grid, id_):
    lv = Level(root, grid)
    th = lv.by_id(id_)
    return lv.state(th) if th else None


def lamp(level):
    th = next(t for t in level.things((1, 1)) if t.id.startswith("i:prop_italy_light"))
    return th.id, level.state(th)


def moved(st, dx=0.0, dy=0.0, dz=0.0, **kw):
    st = copy.deepcopy(st)
    st["p"] = [st["p"][0] + dx, st["p"][1] + dy, st["p"][2] + dz]
    return dict(st, **kw)


def test_lamp_and_its_light_move_together_and_only_once(root, grid, level, make):
    id_, st = lamp(level)
    e = make(st, moved(st, 20.0, 1.25, 0.1), id_)                      # into the next tile
    was = snapshot(root)
    pl, files, es = run(root, grid, [e])
    assert pl.status == {e["id"]: "pending"} and not pl.conflicts
    assert len(es[0]["linked"]) == 1
    now = thing(root, grid, id_)
    assert np.allclose(now["p"], e["after"]["p"], atol=0.01) and turn.angle(now["q"], st["q"]) < 0.01
    light = thing(root, grid, es[0]["linked"][0]["target"])
    assert np.allclose(np.subtract(light["p"], now["p"]), [0, 1.2, 8.4], atol=0.01)      # the lamp looks north
    changed = {k for k, v in snapshot(root).items() if was.get(k) != v}
    assert {os.path.basename(c) for c in changed} == {"t_1_1.trees.json", "t_2_1.trees.json", "o_1_1.json", "o_2_1.json",
                                                      "shared_edits.json"}
    pl, files, _ = run(root, grid, es)
    assert pl.status == {e["id"]: "applied"} and files == []


def test_a_light_in_front_of_a_turned_lamp_turns_with_it(root, grid, level, make):
    id_, st = lamp(level)
    q = turn.mul([0, 0, np.sin(np.pi / 4), np.cos(np.pi / 4)], st["q"])
    _, _, es = run(root, grid, [make(st, dict(st, q=list(q)), id_)])
    light = thing(root, grid, es[0]["linked"][0]["target"])
    assert np.allclose(np.subtract(light["p"], st["p"]), [-1.2, 0, 8.4], atol=0.01)


def test_delete_of_one_of_two_equal_trees_leaves_the_other(root, grid, level, make):
    oaks = [t for t in level.things((1, 1)) if t.id.startswith("i:tree_oak")]
    assert oaks[1].id == oaks[0].id + "~2" and oaks[0].ref[3] < oaks[1].ref[3]
    e = make(level.state(oaks[0]), None, oaks[0].id)
    run(root, grid, [e])
    assert thing(root, grid, oaks[0].id) is None
    assert thing(root, grid, oaks[1].id)["p"][2] == oaks[1].ref[3]      # still under its own name
    pl, files, _ = run(root, grid, [e])
    assert pl.status[e["id"]] == "applied" and files == []


def test_untouched_numbers_stay_to_the_digit(root, grid, level, make):
    bench = next(t for t in level.things((1, 1)) if t.kind == "tree" and t.ref[0] == BENCH)
    st, row = level.state(bench), list(bench.ref)
    run(root, grid, [make(st, moved(st, 1.0), bench.id)])
    now = Level(root, grid).by_id(bench.id).ref
    assert now == [row[0], row[1] + 1.0, *row[2:]]
    oak = next(t for t in level.things((1, 1)) if t.id.startswith("i:tree_oak"))
    run(root, grid, [make(level.state(oak), moved(level.state(oak), 0, 1.0), oak.id)])
    assert Level(root, grid).by_id(oak.id).ref[4] == 1090.5            # the mark of a tree alone stays


def test_ground_up_half_a_metre_also_over_a_block_edge(root, grid, level, make):
    gx, gy = (v.ravel() for v in np.meshgrid(np.arange(28, 36), np.arange(28, 36)))
    was = level.samples(0, gx, gy)
    n = round(0.5 / grid.step)
    e = make.ground(gx, gy, was, was + n)
    assert len(e["terrain"]["height"]) == 8
    pl, files, _ = run(root, grid, [e])
    lv = Level(root, grid)
    assert abs(n * grid.step - 0.5) < grid.step and (lv.samples(0, gx, gy) == was + n).all()
    assert (lv.samples(0, gx - 8, gy) == level.samples(0, gx - 8, gy)).all()
    assert sum(f.startswith("blocks/") for f in files) == 4
    assert run(root, grid, [e])[1] == []


def test_chain_of_ground_edits_and_a_level_that_has_only_the_first(root, grid, level, make):
    gx, gy = np.arange(3, 9), np.full(6, 5)
    h = level.samples(0, gx, gy)
    a, b = make.ground(gx, gy, h, h + 10), make.ground(gx[2:], gy[2:], h[2:] + 10, h[2:] + 4)
    run(root, grid, [a])
    pl, _, _ = run(root, grid, [a, b])
    assert pl.status == {a["id"]: "applied", b["id"]: "pending"}
    assert (Level(root, grid).samples(0, gx, gy) == h + [10, 10, 4, 4, 4, 4]).all()
    assert run(root, grid, [a, b])[1] == []


def test_ground_the_pipeline_changed_is_a_conflict_and_stays(root, grid, level, make):
    gx, gy = np.arange(3, 9), np.full(6, 5)
    h = level.samples(0, gx, gy)
    e, on_top, far = make.ground(gx, gy, h, h + 10), make.ground(gx, gy, h + 10, h + 20), make.ground(gx, gy + 9, h, h + 1)
    level.set_samples(0, gx[:1], gy[:1], h[:1] + 40)
    write_in_place(level)
    pl, _, _ = run(root, grid, [e, on_top, far])
    assert pl.status == {e["id"]: "conflict", on_top["id"]: "conflict", far["id"]: "pending"}
    c = next(c for c in pl.conflicts if c["edit"] == e["id"])
    assert (c["map"], c["before"], c["after"], c["samples"]) == (h[0] + 40, h[0], h[0] + 10, 1)
    assert (Level(root, grid).samples(0, gx, gy) == h + [40, 0, 0, 0, 0, 0]).all()


def test_layer_and_one_step_of_rounding(root, grid, level, make):
    gx, gy = np.arange(3, 6), np.full(3, 5)
    h = level.samples(0, gx, gy)
    e = make.ground(gx, gy, [0, 0, 0], [2, 2, 1], "layer")
    f = make.ground(gx, gy, h + 1, h + 9)                              # made on a build that rounded the other way
    pl, _, _ = run(root, grid, [e, f])
    lv = Level(root, grid)
    assert not pl.conflicts and lv.samples(1, gx, gy).tolist() == [2, 2, 1] and (lv.samples(0, gx, gy) == h + 9).all()


def test_a_house_changed_on_both_sides_is_reported_and_nothing_is_lost(root, grid, level, make):
    th = next(t for t in level.things((1, 1)) if "umbrella" in t.id)
    st = level.state(th)
    e = make(st, moved(st, 2.0), th.id)
    level.set(th, moved(st, 0.0, 0.1))                                 # the pipeline moved it 10 cm north
    write_in_place(level)
    was = snapshot(root)
    pl, files, _ = run(root, grid, [e])
    assert pl.status[e["id"]] == "conflict" and files == [] and snapshot(root) == was
    c = pl.conflicts[0]
    assert c["before"] == st and c["after"] == e["after"] and c["map"]["p"][1] == pytest.approx(st["p"][1] + 0.1)


def test_gone_from_the_map(root, grid, level, make):
    oak = level.things((0, 3))[0]
    id_, st = oak.id, level.state(oak)
    level.set(oak, None)
    write_in_place(level)
    move, delete = make(st, moved(st, 2.0), id_), make(st, None, id_)
    assert run(root, grid, [move])[0].status[move["id"]] == "conflict"
    assert run(root, grid, [delete])[0].status[delete["id"]] == "absorbed"


def test_two_people_move_the_same_thing(root, grid, level, make):
    id_, st = lamp(level)
    a, b = make(st, moved(st, 1.0), id_), make(st, moved(st, -1.0), id_)
    c = make(moved(st, 1.0), moved(st, 2.0), id_)
    assert set(run(root, grid, [a, b])[0].status.values()) == {"conflict"}
    pl, _, _ = run(root, grid, [a, c])
    assert set(pl.status.values()) == {"pending"} and thing(root, grid, id_)["p"][0] == pytest.approx(st["p"][0] + 2, abs=0.01)


def test_a_conflict_in_the_light_keeps_the_lamp_too(root, grid, level, make):
    id_, st = lamp(level)
    e = apply.link_lights(level, make(st, moved(st, 1.0), id_))
    light = level.by_id(e["linked"][0]["target"])
    level.set(light, moved(level.state(light), 0, 0.3))
    write_in_place(level)
    pl, files, _ = run(root, grid, [e])
    assert pl.status[e["id"]] == "conflict" and files == []


def test_the_pipeline_took_an_edit_over(root, grid, level, make):
    oak = level.things((0, 3))[0]
    st = level.state(oak)
    e = make(st, moved(st, 1.5), oak.id)
    level.set(oak, moved(st, 1.5))
    write_in_place(level)                                              # as a new build does it: no record, another ID
    pl, files, _ = run(root, grid, [e])
    assert pl.status[e["id"]] == "absorbed" and files == []


def test_new_lamp_gets_a_light_and_new_house_its_shape(root, grid, level, make, shared):
    _, st = lamp(level)
    x, y = place((0, 0), 10, 10)
    new_lamp = make(None, dict(st, p=[x, y, 300.0], q=[0, 0, 0, 1]), "n:3b0c7a52-0000-4000-8000-00000000000a")
    box_glb(os.path.join(shared, "models", "casa.glb"))
    sha = hashlib.sha256(open(os.path.join(shared, "models", "casa.glb"), "rb").read()).hexdigest()
    house = make(None, {"asset": "model:casa.glb", "kind": "object", "p": [x + 3, y, 300.0], "q": [0, 0, 0, 1], "s": 1, "sha256": sha},
                 "n:3b0c7a52-0000-4000-8000-00000000000b")
    edits.check_models(house, shared)
    pl, files, es = run(root, grid, [new_lamp, house], shared)
    lv = Level(root, grid)
    assert len(lv.tile("object", (0, 0))) == 2 and len(lv.tile("tree", (0, 0))) == 1
    ent = lv.by_id(house["target"]).ref
    assert ent["collisionType"] == "Visible Mesh Final" and ent["r"] == 6
    import cdae
    d = cdae.read(os.path.join(lv.dir, *ent["shapeName"].split("/")[3:]))
    m = cdae.mesh_arrays(cdae.finest_meshes(d)[0])
    assert [x["name"] for x in d["materials"]] == ["bld_plaster"]
    assert np.allclose(m["verts"].min(0), [0, -6, 0]) and np.allclose(m["verts"].max(0), [4, 0, 3])    # 3 m high, z up
    t = m["indices"].reshape(-1, 3)[:, ::-1]                           # the shape has them clockwise
    n = np.cross(m["verts"][t[:, 1]] - m["verts"][t[:, 0]], m["verts"][t[:, 2]] - m["verts"][t[:, 0]])
    assert (np.einsum("ij,ij->i", n, m["verts"][t].mean(1) - [2, -3, 1.5]) > 0).all()
    pl, files, _ = run(root, grid, es, shared)
    assert set(pl.status.values()) == {"applied"} and files == []


def test_a_withdrawn_edit_needs_the_published_level(root, grid, level, make):
    id_, st = lamp(level)
    e = make(st, moved(st, 1.0), id_)
    _, _, es = run(root, grid, [e])
    lv = Level(root, grid)
    assert apply.stale(lv, []) == [e["id"]] and apply.stale(lv, es) == [] and apply.stale(lv, [], {e["id"]}) == []


def test_overlay_leaves_the_level_and_forgets_withdrawn_edits(root, grid, level, make, tmp_path):
    id_, st = lamp(level)
    oak = level.things((0, 3))[0]
    a, b = make(st, moved(st, 1.0), id_), make(level.state(oak), None, oak.id)
    was, out = snapshot(root), str(tmp_path / "over")

    def over(es):
        lv = Level(root, grid)
        es = [apply.link_lights(lv, e) for e in es]
        apply.execute(lv, apply.plan(lv, es), es, "", "v2")
        return write_overlay(lv, out)
    w, r = over([a, b])
    assert sorted(w) == ["tiles/o_1_1.json", "tiles/t_0_3.trees.json", "tiles/t_1_1.trees.json", "z/za/shared_edits.json"] and not r
    assert over([a, b]) == ([], [])
    w, r = over([a])
    assert w == ["z/za/shared_edits.json"] and r == ["tiles/t_0_3.trees.json"]
    assert snapshot(root) == was
    with open(os.path.join(out, "levels", "ticino", "tiles", "o_1_1.json"), "a") as f:
        f.write(" ")
    with pytest.raises(ValueError, match="by hand"):
        over([b])


def test_problem_of_ground_that_moves_under_a_tree(root, grid, level, make):
    oak = level.things((0, 3))[0]
    gx, gy = (v.ravel() for v in np.meshgrid(np.arange(0, 6), np.arange(48, 54)))
    h = level.samples(0, gx, gy)
    pl = apply.plan(level, [make.ground(gx, gy, h, h + 9)])
    assert oak.id.startswith("i:tree") and "1 trees" in apply.problems(level, pl)[0]


def test_ids_stay_unique_after_edits(root, grid, level, make):
    x = level.things((1, 1))
    es = [make(level.state(t), moved(level.state(t), 0.6, 0.6), t.id) for t in x if ids.editable(t.id) and t.kind == "tree"]
    run(root, grid, es)
    lv = Level(root, grid)
    now = [t.id for i in range(4) for j in range(4) for t in lv.things((i, j))]
    assert len(now) == len(set(now)) and {t.id for t in x} <= set(now)
    assert json.load(open(os.path.join(lv.dir, "z", "za", "shared_edits.json")))["alias"]["1_1"]
