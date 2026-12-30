"""The whole way: an edit made in Godot goes to BeamNG, comes back, and a second run changes nothing."""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

from shared import edits, manifest, sync
from shared.level import Level, put, write_in_place

from conftest import write_level
from test_apply import lamp, moved, snapshot

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def cmd(root, grid, shared, tmp_path, capsys):
    pkg = str(tmp_path / "pkg")
    os.makedirs(pkg)

    def cmd(name, *a, level=root, code=0):
        got = sync.main([name, *a, "--level", level, "--shared", shared, "--package", pkg, "--overlay", str(tmp_path / "over"),
                         "--exporter", os.path.join(HERE, "mini_exporter.py"), "--map-version", "v1", "--author", "michi"], grid)
        out = capsys.readouterr().out
        assert got == code, out
        return out
    cmd.pkg, cmd.over = pkg, str(tmp_path / "over")
    cmd.exported = lambda: open(os.path.join(pkg, "log.txt")).read().splitlines()[-1].split()
    return cmd


def test_there_and_back_and_nothing_the_second_time(cmd, root, grid, level, make, shared):
    cmd("to-godot")
    assert len(cmd.exported()) == 16
    id_, st = lamp(level)
    oak = level.things((0, 3))[0]
    gx, gy = (v.ravel() for v in np.meshgrid(np.arange(36, 40), np.arange(36, 40)))
    h = level.samples(0, gx, gy)
    for e in (make(st, moved(st, 1.0), id_), make(level.state(oak), None, oak.id), make.ground(gx, gy, h, h + 9)):
        edits.save(shared, e)
    was = snapshot(root)
    out = cmd("to-beamng", "--dry-run")
    assert "3 to bring into BeamNG" in out and "dry run" in out and not os.path.exists(os.path.join(cmd.over, "levels"))
    assert "and its light" in cmd("to-beamng", "--no-branch")
    saved = snapshot(shared)
    over = snapshot(cmd.over)
    assert "\n0 files written" in cmd("to-beamng", "--no-branch")
    assert snapshot(root) == was and snapshot(shared) == saved and snapshot(cmd.over) == over

    out = cmd("to-godot")                                              # only the tiles of the edits
    assert sorted(cmd.exported()) == ["0_3", "1_1", "2_2"] and "3 tiles to update" in out
    assert "the two maps are the same" in cmd("check")
    pkg = snapshot(cmd.pkg)
    assert "up to date" in cmd("to-godot") and snapshot(cmd.pkg) == pkg

    # BeamNG publishes the map with the edits in it: Godot has it all already
    shutil.copytree(os.path.join(cmd.over, "levels"), os.path.join(root, "levels"), dirs_exist_ok=True)
    out = cmd("to-godot")
    assert "3 in the map already" in out and "up to date" in out and snapshot(cmd.pkg) == pkg
    assert "the two maps are the same" in cmd("check")


def test_the_pipeline_changes_one_thing_and_one_tile_is_exported(cmd, root, grid, level):
    cmd("to-godot")
    th = level.things((2, 1))[0]
    level.set(th, moved(level.state(th), 1.0))
    write_in_place(level)
    out = cmd("status")
    assert "Godot: 1 tiles to update\n  2_1: trees" in out
    assert "DIFFERENT" in cmd("check", code=1)
    cmd("to-godot")
    assert cmd.exported() == ["2_1"]
    cmd("check")


def test_a_conflict_is_shown_and_the_rest_goes_on(cmd, root, grid, level, make, shared):
    id_, st = lamp(level)
    oak = level.things((0, 3))[0]
    a, b = make(st, moved(st, 1.0), id_), make(level.state(oak), None, oak.id)
    edits.save(shared, a), edits.save(shared, b)
    level.set(level.by_id(id_), moved(st, 0.0, 0.2))
    write_in_place(level)
    out = cmd("to-beamng", "--no-branch", code=1)
    assert "1 in conflict" in out and "the map changed it meanwhile" in out
    assert json.load(open(os.path.join(cmd.over, "conflicts.json")))[0]["edit"] == a["id"]
    assert os.listdir(os.path.join(cmd.over, "levels", "ticino", "tiles")) == ["t_0_3.trees.json"]
    assert os.path.exists(edits.path_of(shared, a))


def test_taken_over_by_the_pipeline_can_be_put_away(cmd, root, grid, level, make, shared):
    oak = level.things((0, 3))[0]
    e = make(level.state(oak), None, oak.id)
    edits.save(shared, e)
    level.set(oak, None)
    write_in_place(level)
    assert "taken over by the pipeline" in cmd("status")
    cmd("archive")
    assert not os.path.exists(edits.path_of(shared, e)) and edits.archived(shared) == {e["id"]}
    assert "no edits" in cmd("status")


def test_a_broken_edit_file_stops_everything(cmd, shared, tmp_path):
    put(os.path.join(shared, "edits", "za", "x.json"), b"{}")
    out = cmd("to-beamng", "--no-branch", code=2)
    assert "nothing was done" in out and "edits/za/x.json" in out and not os.path.exists(cmd.over)


def test_withdrawn_after_publishing_stops(cmd, root, grid, level, make, shared):
    oak = level.things((0, 3))[0]
    e = make(level.state(oak), None, oak.id)
    p = edits.save(shared, e)
    cmd("to-beamng", "--in-place", "--no-branch")
    os.remove(p)
    assert "start from the published zone" in cmd("to-beamng", "--no-branch", code=2)


def test_import_of_a_level_changed_by_hand(cmd, root, grid, level, make, shared, tmp_path):
    changed = write_level(str(tmp_path / "changed"))
    lv = Level(changed, grid)
    id_, st = lamp(lv)
    light = next(t for t in lv.things((1, 1)) if "SpotLight" in t.id)
    lv.set(light, moved(lv.state(light), 3.0)), lv.set(lv.by_id(id_), moved(st, 3.0))
    lv.set(lv.things((0, 3))[0], None)
    lv.add("x", dict(st, asset="tree_oak_large_a", p=[-5.0, 25.0, 300.0]))
    gx, gy = np.arange(30, 34), np.full(4, 3)
    lv.set_samples(0, gx, gy, lv.samples(0, gx, gy) + 5)
    lv.set_samples(1, gx, gy, np.full(4, 1))
    house = next(t for t in lv.things((1, 1)) if t.id.startswith("s:"))
    lv.set(house, None)
    write_in_place(lv)
    out = cmd("import-beamng", changed)
    assert "4 changes found" in out and "and its light" in out and "1 pieces made by the pipeline" in out
    es, bad = edits.load(shared, grid)
    assert not bad and sorted(e["type"] for e in es) == ["object"] * 3 + ["terrain"] and {e["origin"] for e in es} == {"beamng"}
    cmd("to-beamng", "--no-branch")
    a, b = Level(root, grid), Level(changed, grid)
    over = os.path.join(cmd.over, "levels", "ticino")
    for f in ("tiles/t_1_1.trees.json", "tiles/t_0_3.trees.json", "tiles/t_0_0.trees.json", "blocks/terrain/t_0_0.bin"):
        assert open(os.path.join(over, *f.split("/")), "rb").read() == open(os.path.join(b.dir, *f.split("/")), "rb").read(), f
    assert a.zones == ["za"]


def test_import_after_an_overlay_was_tried_finds_only_what_is_new(cmd, root, grid, level, make, shared, tmp_path):
    id_, st = lamp(level)
    edits.save(shared, make(st, moved(st, 1.0), id_))
    cmd("to-beamng", "--no-branch")
    changed = str(tmp_path / "changed")
    shutil.copytree(root, changed), shutil.copytree(os.path.join(cmd.over, "levels"), changed + "/levels", dirs_exist_ok=True)
    assert "0 changes found" in cmd("import-beamng", changed)
    lv = Level(changed, grid)
    lv.set(lv.by_id(id_), moved(lv.state(lv.by_id(id_)), 1.0))
    write_in_place(lv)
    assert "1 changes found" in cmd("import-beamng", changed)
    assert "2 to bring" in cmd("to-beamng", "--no-branch")


def test_the_branch_leaves_the_working_tree_alone(monkeypatch, tmp_path, make, level, shared, grid, capsys):
    repo = str(tmp_path / "repo")
    g = lambda *a: subprocess.run(["git", "-C", repo, *a], check=True, capture_output=True, text=True).stdout
    os.makedirs(os.path.join(repo, "shared", "edits"))
    subprocess.run(["git", "init", "-q", "-b", "work", repo], check=True)
    g("config", "user.email", "t@example.com"), g("config", "user.name", "t")
    open(os.path.join(repo, "a.txt"), "w").write("a")
    g("add", "a.txt"), g("commit", "-qm", "a")
    open(os.path.join(repo, "a.txt"), "w").write("not finished")
    g("add", "a.txt")
    monkeypatch.setattr(sync, "ROOT", repo), monkeypatch.setattr(sync, "HERE", os.path.join(repo, "shared"))
    id_, st = lamp(level)
    e = make(st, None, id_)
    edits.save(os.path.join(repo, "shared"), e)
    was = g("status", "--porcelain")

    class W:
        shared, edits = os.path.join(repo, "shared"), [e]

        class a:
            branch = None
    sync.branch(W)
    assert g("status", "--porcelain") == was and g("branch", "--show-current").strip() == "work"
    assert g("diff", "--name-only", "work", "edits/20270101-100001").split() == [f"shared/edits/za/{e['id']}.json"]


def test_sources_of_a_tile_know_their_neighbours_edge(level):
    a = manifest.tile_sources(level, 1, 1)
    level.set_samples(0, np.array([32]), np.array([20]), np.array([9]))          # the first column of tile 2_1
    assert manifest.diff({"t": a}, {"t": manifest.tile_sources(level, 1, 1)}) == {"t": ["terrain"]}
    assert manifest.diff({"a": {}, "b": {}}, {"b": {}, "c": {}}) == {"a": ["gone"], "c": ["new"]}


def test_runs_as_a_script():
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "sync.py"), "status"], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if not k.startswith("MNG_")})
    assert r.returncode == 0, r.stdout + r.stderr
