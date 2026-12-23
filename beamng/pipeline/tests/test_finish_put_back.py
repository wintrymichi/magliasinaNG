"""A finishing step that fails in a Ticino zone leaves the level and its record as they were before it (build_level.py)."""
import json
import os
import signal
import subprocess
import sys
import time
import types

import pytest

import build_level
import finish_guard as fg

pytestmark = pytest.mark.skipif(not hasattr(os, "fork"), reason="forked steps")


@pytest.fixture
def level(tmp_path, monkeypatch):
    lev = tmp_path / "levels" / "ti_9_9"
    (lev / "art").mkdir(parents=True)
    (lev / "art" / "a.dae").write_text("shape")
    (lev / "items.level.json").write_text('{"a": 1}\n')
    for k, v in dict(LEVEL_DIR=str(lev), LEVEL_NAME="ti_9_9", ZONE="ti_9_9.json", WORK=str(tmp_path / "work"), STEP_FORK=True,
                     props_group=lambda: None).items():
        monkeypatch.setattr(build_level, k, v)
    monkeypatch.setattr(build_level.zone_steps, "skip", lambda n: None)
    monkeypatch.setattr(build_level, "FINISH", [("optimize", "fake_steps", "one", {}), ("grass", "fake_steps", "two", {})])
    monkeypatch.setattr(fg, "require_order", lambda f: None)
    fg.save(str(lev), fg.new("ti_9_9", "test"))
    return lev


def steps(monkeypatch, two):
    def one(root):
        p = os.path.join(root, "levels", "ti_9_9", "art", "b.dae")
        open(p, "w").write("new shape")
    monkeypatch.setitem(sys.modules, "fake_steps", types.SimpleNamespace(one=one, two=two))


def test_failed_step_is_undone_and_the_rest_goes_on(level, monkeypatch):
    def two(root):
        lv = os.path.join(root, "levels", "ti_9_9")
        open(os.path.join(lv, "items.level.json"), "w").write("half writ")          # written into, not replaced
        os.remove(os.path.join(lv, "art", "a.dae"))
        raise RuntimeError("a fault")
    steps(monkeypatch, two)
    with pytest.raises(SystemExit):
        build_level.finish(rest=True)
    assert (level / "art" / "a.dae").read_text() == "shape" and (level / "art" / "b.dae").read_text() == "new shape"
    assert json.loads((level / "items.level.json").read_text()) == {"a": 1}
    reg = fg.load(str(level))
    assert fg.state(reg, "optimize") == "done" and fg.state(reg, "grass") is None
    assert not (level.parent.parent / ".before_step").exists()
    ran = level / "ran"
    steps(monkeypatch, lambda root: ran.write_text("x"))                             # the step with its fault mended
    build_level.finish(rest=True)
    assert ran.exists() and fg.state(fg.load(str(level)), "grass") == "done"


def test_a_file_written_into_is_told(level, monkeypatch, capfd):
    def two(root):
        open(os.path.join(root, "levels", "ti_9_9", "art", "a.dae"), "w").write("in place")
        raise RuntimeError("a fault")
    steps(monkeypatch, two)
    with pytest.raises(SystemExit):
        build_level.finish(rest=True)
    assert "is not the one before grass" in capfd.readouterr().out
    assert fg.state(fg.load(str(level)), "grass") == "started"


def test_the_workers_of_a_killed_step_go_with_it(level, monkeypatch):
    """The OOM killer takes the step's own process: a worker that stayed held the log's pipe and the job for hours."""
    def two(root):
        child = subprocess.Popen(["sleep", "60"])
        with open(os.path.join(root, "pid"), "w") as f:
            f.write(str(child.pid))
        os.kill(os.getpid(), signal.SIGKILL)
    steps(monkeypatch, two)
    t0 = time.time()
    with pytest.raises(SystemExit):
        build_level.finish(rest=True)
    assert time.time() - t0 < 20
    pid = (level.parent.parent / "pid").read_text()
    for _ in range(50):
        try:
            if open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] == "Z":
                break
        except OSError:
            break
        time.sleep(0.1)
    else:
        pytest.fail("the worker is still there")
    assert fg.state(fg.load(str(level)), "grass") is None


def test_a_build_killed_in_a_step_goes_on_before_it(level, monkeypatch):
    seen = []
    steps(monkeypatch, lambda root: seen.append((level / "items.level.json").read_text()))
    build_level.finish(["optimize"])
    reg = fg.load(str(level))
    fg.mark(reg, "grass", "started")
    fg.save(str(level), reg)
    build_level.Before()                                                    # and then the build is killed
    (level / "items.level.json").write_text("half writ")
    monkeypatch.setattr(build_level, "STEP_FORK", False)
    build_level.finish(rest=True)
    assert seen == ['{"a": 1}\n']
    assert [r["state"] for r in fg.load(str(level))["history"] if r["step"] == "grass"] == ["started", "done"]


def test_an_optimisation_that_lost_a_worker_runs_again_with_one(level, monkeypatch):
    from concurrent.futures.process import BrokenProcessPool

    def two(root):
        with open(level / "items.level.json", "a") as f:
            f.write(os.environ["TILE_WORKERS"])
        if os.environ["TILE_WORKERS"] != "1":
            raise BrokenProcessPool("a worker died")
    steps(monkeypatch, two)
    monkeypatch.setenv("TILE_WORKERS", "4")
    monkeypatch.setattr(build_level, "FINISH", [("perf_clean", "fake_steps", "two", {})])
    build_level.finish(rest=True)
    assert (level / "items.level.json").read_text() == '{"a": 1}\n1' and os.environ["TILE_WORKERS"] == "4"
    assert "note" not in fg.load(str(level))["history"][-1]
