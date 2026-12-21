"""finish_guard + build_level.finish: the order check of FINISH and the record of the steps applied
(levels/<name>/finish_steps.json). Fake steps on a temporary level folder; no real step runs."""
import json
import os
import sys
import types

import pytest

import build_level
import finish_guard as fg


def test_finish_order_of_the_repository_is_valid():
    assert fg.check_order(build_level.FINISH) == []


def test_every_step_has_an_entry_and_a_row_in_the_docs():
    names = [f[0] for f in build_level.FINISH]
    assert sorted(names) == sorted(fg.STEPS)
    doc = os.path.join(os.path.dirname(build_level.__file__), "..", "..", "docs", "finish_steps.md")
    text = open(doc, encoding="utf-8").read()
    for n in names:
        assert f"| `{n}` |" in text, f"{n} has no row in docs/finish_steps.md"
        row = next(line for line in text.splitlines() if line.startswith(f"| `{n}` |"))
        assert ("| yes |" in row) == fg.STEPS[n]["idempotent"], f"{n}: docs and finish_guard.STEPS disagree"


STEPS = {"a": fg.step(True), "b": fg.step(False, after=["a"]), "c": fg.step(True, after=["*"])}


def chain(*names):
    return [(n, "m", "f", {}) for n in names]


def test_order_errors():
    assert fg.check_order(chain("a", "b", "c"), STEPS) == []
    errs = fg.check_order(chain("b", "a", "c"), STEPS)
    assert errs == ["b must come after a (FINISH has it before)"]
    errs = fg.check_order(chain("a", "c", "b"), STEPS)
    assert errs == ["c must come after every step, but b comes after it"]
    errs = fg.check_order(chain("a", "b", "c", "d"), STEPS)
    assert errs[0].startswith("d: in FINISH but not in finish_guard.STEPS")
    errs = fg.check_order(chain("a", "c"), STEPS)
    assert "b: in finish_guard.STEPS but not in FINISH" in errs
    errs = fg.check_order(chain("a", "a", "b", "c"), STEPS)
    assert "a: twice in FINISH" in errs
    with pytest.raises(fg.FinishError):
        fg.require_order(chain("b", "a", "c"), STEPS)


def test_plan_refuses_a_second_run_of_a_step_that_is_not_idempotent():
    reg = fg.new("lv", "test")
    assert fg.plan(reg, ["a", "b"], steps=STEPS) == []
    fg.mark(reg, "a", "started")
    fg.mark(reg, "a", "done")
    fg.mark(reg, "b", "started")
    with pytest.raises(fg.FinishError, match="began and never ended"):
        fg.plan(reg, ["b"], steps=STEPS)
    fg.mark(reg, "b", "done")
    with pytest.raises(fg.FinishError, match="has it already"):
        fg.plan(reg, ["a", "b"], steps=STEPS)
    assert fg.plan(reg, ["a", "c"], steps=STEPS) == []          # idempotent steps always run
    assert fg.plan(reg, ["b"], force=True, steps=STEPS) == []


def test_plan_without_a_record():
    with pytest.raises(fg.FinishError, match="no finish_steps.json"):
        fg.plan(None, ["b"], steps=STEPS)
    assert fg.plan(None, ["a"], steps=STEPS) == []
    reg = fg.new("lv", "test", before_unknown=True)
    fg.mark(reg, "a", "done")
    with pytest.raises(fg.FinishError):                          # still unknown whether b is there
        fg.plan(reg, ["b"], steps=STEPS)


def test_plan_warns_about_a_missing_dependency():
    reg = fg.new("lv", "test")
    assert fg.plan(reg, ["b"], steps=STEPS) == ["b follows a, which this level does not have (finish_steps.json)"]
    assert fg.plan(reg, ["a", "b"], steps=STEPS) == []


@pytest.fixture
def level(tmp_path, monkeypatch):
    """A level folder, FINISH = a, b, c of fake steps that write a line into steps.txt."""
    lv = tmp_path / "levels" / "lv"
    lv.mkdir(parents=True)
    (lv / "info.json").write_text("{}")
    mod = types.ModuleType("fake_finish_steps")

    def make(n):
        def run(root, report=None):
            with open(os.path.join(root, "levels", "lv", "steps.txt"), "a") as f:
                f.write(n + "\n")
            if n == "c" and os.environ.get("FAKE_FAIL"):
                raise RuntimeError("step failed")
        return run
    for n in "abc":
        setattr(mod, n, make(n))
    monkeypatch.setitem(sys.modules, "fake_finish_steps", mod)
    monkeypatch.setattr(build_level, "FINISH", [(n, "fake_finish_steps", n, {}) for n in "abc"])
    monkeypatch.setattr(fg, "STEPS", STEPS)
    monkeypatch.setattr(build_level, "LEVEL_DIR", str(lv))
    monkeypatch.setattr(build_level, "LEVEL_NAME", "lv")
    monkeypatch.setattr(build_level, "WORK", str(tmp_path / "work"))
    return lv


def ran(lv):
    p = lv / "steps.txt"
    return p.read_text().split() if p.exists() else []


def test_finish_writes_the_record_and_refuses_a_second_run(level):
    fg.save(str(level), fg.new("lv", "build_level.py stages"))
    build_level.finish()
    assert ran(level) == ["a", "b", "c"]
    reg = json.loads((level / fg.REGISTRY).read_text())
    assert [(h["step"], h["state"]) for h in reg["history"]] == [
        ("a", "started"), ("a", "done"), ("b", "started"), ("b", "done"), ("c", "started"), ("c", "done")]
    with pytest.raises(SystemExit, match="b: not idempotent and the level has it already"):
        build_level.finish(["a", "b"])
    assert ran(level) == ["a", "b", "c"]                         # nothing ran, a included
    build_level.finish(["a", "c"])
    assert ran(level)[-2:] == ["a", "c"]
    build_level.finish(["b"], force=True)
    reg = json.loads((level / fg.REGISTRY).read_text())
    assert reg["history"][-1] == {**reg["history"][-1], "step": "b", "state": "done", "forced": True}


def test_finish_on_a_level_without_a_record(level):
    with pytest.raises(SystemExit, match="no finish_steps.json"):
        build_level.finish(["b"])
    assert ran(level) == []
    build_level.finish(["a"])
    reg = json.loads((level / fg.REGISTRY).read_text())
    assert reg["before_unknown"] is True
    with pytest.raises(SystemExit):
        build_level.finish(["b"])


def test_finish_keeps_a_failed_step_as_started(level, monkeypatch):
    fg.save(str(level), fg.new("lv", "build_level.py stages"))
    monkeypatch.setenv("FAKE_FAIL", "1")
    with pytest.raises(RuntimeError):
        build_level.finish()
    assert fg.state(fg.load(str(level)), "c") == "started"


def test_finish_rejects_an_unknown_step_name(level):
    with pytest.raises(SystemExit, match="no finish step x"):
        build_level.finish(["a", "x"])
    assert ran(level) == []


def test_save_does_not_write_into_a_hard_linked_original(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    fg.save(str(a), fg.new("lv", "x"))
    b.mkdir()
    os.link(a / fg.REGISTRY, b / fg.REGISTRY)                     # what cp -al makes
    reg = fg.load(str(b))
    fg.mark(reg, "a", "done")
    fg.save(str(b), reg)
    assert fg.load(str(a))["history"] == []
    assert fg.load(str(b))["history"][0]["step"] == "a"
