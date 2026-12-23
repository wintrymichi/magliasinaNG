"""A finishing step that fails in a Ticino zone leaves the level and its record as they were before it (build_level.py)."""
import json
import os
import sys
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
