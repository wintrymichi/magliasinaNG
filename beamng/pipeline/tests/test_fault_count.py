"""fault_count.py: the numbers of all counters, and none that stops a build."""
import sys
import types

import fault_count
import pytest


def module(monkeypatch, name, fn):
    m = types.ModuleType(name)
    m.faults = fn
    monkeypatch.setitem(sys.modules, name, m)


def test_all_counters_together_and_a_broken_one_is_a_warning(monkeypatch, capsys):
    module(monkeypatch, "fc_a", lambda root: {"slits": 3})
    module(monkeypatch, "fc_b", lambda root: 1 / 0)
    module(monkeypatch, "fc_c", lambda root: {"brands": 2.0})
    assert fault_count.count("x", ["fc_a", "fc_b", "fc_c"]) == {"slits": 3, "brands": 2}
    assert "::warning::fault_count: fc_b: ZeroDivisionError" in capsys.readouterr().out


def test_a_name_counted_twice_is_an_error(monkeypatch):
    module(monkeypatch, "fc_a", lambda root: {"slits": 3})
    module(monkeypatch, "fc_b", lambda root: {"slits": 1})
    with pytest.raises(ValueError, match="slits"):
        fault_count.count("x", ["fc_a", "fc_b"])


def test_a_counter_keeps_its_workers_and_they_start_none(monkeypatch):
    import tilepool
    monkeypatch.setenv("TILE_WORKERS", "2")
    module(monkeypatch, "fc_a", lambda root: {"mine": tilepool.workers(), "theirs": max(tilepool.imap(lambda s, i: tilepool.workers(), [1, 2], None))})
    assert fault_count.count("x", ["fc_a"]) == {"mine": 2, "theirs": 1}


def test_every_counter_is_there():
    import importlib
    for name in fault_count.COUNTERS:
        assert callable(importlib.import_module(name).faults)
