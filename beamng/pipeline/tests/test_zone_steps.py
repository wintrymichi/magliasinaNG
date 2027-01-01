"""One pipeline for the Malcantone level and the Ticino zones: which finish steps run where (zone_steps.py), what
build_level.finish does in a zone (a step with nothing to do, an optimisation step that stops, --rest, --minutes)."""
import json
import os
import re
import sys
import types

import pytest

import area
import build_level
import config
import finish_guard as fg
import zone_steps as zs

NAMES = [f[0] for f in build_level.FINISH]
MODULES = {f[0]: f[1] for f in build_level.FINISH}
HERE = os.path.dirname(os.path.abspath(build_level.__file__))
ZONES = os.path.join(HERE, "..", "ticino", "zones", "ti")


def zone(name):
    return json.load(open(os.path.join(ZONES, name + ".json"), encoding="utf-8"))


@pytest.fixture
def in_zone(monkeypatch):
    def put(name):
        z = zone(name) if name else None
        monkeypatch.setattr(config, "ZONE", z)
        monkeypatch.setattr(area, "ZONE", z)
        monkeypatch.setattr(build_level, "ZONE", z)
    return put


def test_every_name_is_a_finish_step():
    for d in (zs.ZONE_ONLY, zs.ZONE_SKIP, zs.PLACES):
        assert set(d) <= set(NAMES), set(d) - set(NAMES)
    assert not set(zs.ZONE_SKIP) & set(zs.PLACES)
    assert set(zs.MULTI) <= set(zs.PLACES)
    assert all(len(why) > 20 for why in [*zs.ZONE_ONLY.values(), *zs.ZONE_SKIP.values()])
    for boxes in zs.PLACES.values():
        assert boxes and all(x0 <= x1 and y0 <= y1 for x0, y0, x1, y1 in boxes)


def test_every_step_is_for_zones_or_says_why_not():
    """A step whose module names a place of the Malcantone by coordinates (constants in local metres) must be in
    PLACES: without it the step would build that place in all 87 zones, or stop there."""
    by_hand = re.compile(r"^(?:SITES?|PLACES?|CENTRE|CENTER|WHERE|HOME|AREA|BOX|SPOT|C0|ORIGIN)\s*=\s*[\[({]*\s*"
                         r"(?:[\"'][^\"']+[\"']\s*:\s*)?[\[(]?\s*-?\d{2,4}(?:\.\d+)?\s*,\s*-?\d{2,4}", re.M)
    for n in NAMES:
        src = open(os.path.join(HERE, MODULES[n] + ".py"), encoding="utf-8").read()
        if by_hand.search(src) and n not in zs.PLACES and n not in zs.ZONE_SKIP and n not in zs.ZONE_ONLY:
            pytest.fail(f"{n} ({MODULES[n]}.py) looks made for one place: add it to zone_steps.PLACES")


def test_malcantone_runs_all_but_the_zone_steps_and_far_places(in_zone):
    in_zone(None)
    far = {n for n in NAMES if n in zs.PLACES and not zs._in_malcantone(zs.PLACES[n])}
    assert {n for n in NAMES if zs.skip(n)} == set(zs.ZONE_ONLY) | far
    assert area.here(0, 0) and area.here(1e6, 1e6)


def test_places_run_in_the_zone_that_has_them(in_zone):
    in_zone("ti_0_0")                                       # x -3390..4290, y -891..6789
    ran = {n for n in NAMES if not zs.skip(n)}
    assert {"tunnels", "zone_names", "bioggio", "breno", "agno_flp", "ristoranti", "case_auto", "perf_collision"} <= ran
    assert not {"races", "perf_stream", "coop_caslano", "tresa_bay"} & ran
    in_zone("ti_0_m1")                                      # south of it: the lake front
    ran = {n for n in NAMES if not zs.skip(n)}
    assert {"coop_caslano", "tresa_bay", "da_renato", "golf_club"} <= ran
    assert not {"breno", "bioggio"} & ran
    in_zone("ti_1_7")                                       # Blenio
    assert {n for n in NAMES if zs.skip(n)} == set(zs.ZONE_SKIP) | set(zs.PLACES)


def test_every_place_is_built_by_some_zone(in_zone):
    left = set(zs.PLACES)
    for f in sorted(os.listdir(ZONES)):
        if f.startswith("ti_"):
            in_zone(f[:-5])
            left -= {n for n in zs.PLACES if not zs.skip(n)}
    assert not left


@pytest.fixture
def level(tmp_path, monkeypatch, in_zone):
    """A small level and finish steps of the test's own."""
    lv = tmp_path / "levels" / "ti_x"
    lv.mkdir(parents=True)
    (lv / "a.txt").write_text("before")
    monkeypatch.setattr(build_level, "LEVEL_DIR", str(lv))
    monkeypatch.setattr(build_level, "WORK", str(tmp_path / "work"))
    monkeypatch.setattr(build_level, "props_group", lambda: None)
    monkeypatch.setattr(build_level, "STEP_FORK", False)
    ran = []
    m = types.ModuleType("fake_steps")

    def good(root):
        ran.append("good")

    def empty(root):
        raise ValueError("need at least one array to concatenate")

    def half(root):
        p = os.path.join(root, "levels", "ti_x", "a.txt")
        open(p + ".tmp", "w").write("half")
        os.replace(p + ".tmp", p)
        raise RuntimeError("stopped here")
    m.good, m.empty, m.half = good, empty, half
    monkeypatch.setitem(sys.modules, "fake_steps", m)

    def chain(*steps):
        monkeypatch.setattr(build_level, "FINISH", [(n, "fake_steps", f, {}) for n, f in steps])
        monkeypatch.setattr(fg, "STEPS", {n: fg.step(True) for n, _ in steps})
    return types.SimpleNamespace(dir=lv, ran=ran, chain=chain)


def test_nothing_there_and_a_stopped_optimisation(level, in_zone, capsys):
    level.chain(("s1", "empty"), ("perf_x", "half"), ("s2", "good"))
    in_zone("ti_1_7")
    assert build_level.finish() == []
    out = capsys.readouterr().out
    assert "::warning title=" in out and "nothing there" in out and "stopped here" in out
    assert (level.dir / "a.txt").read_text() == "before"    # put back
    assert level.ran == ["good"] and not (level.dir.parent.parent / ".before_perf").exists()
    reg = fg.load(str(level.dir))
    assert fg.state(reg, "perf_x") == "done" and fg.state(reg, "s2") == "done"


def test_a_real_error_stops(level, in_zone):
    level.chain(("s1", "half"),)
    in_zone("ti_1_7")
    with pytest.raises(RuntimeError):
        build_level.finish()
    level.chain(("s1", "empty"), ("perf_x", "half"))
    in_zone(None)                                           # the Malcantone: nothing is swallowed
    with pytest.raises(ValueError):
        build_level.finish(["s1"])
    with pytest.raises(RuntimeError):
        build_level.finish(["perf_x"])


def test_minutes_and_rest(level, in_zone):
    level.chain(("s1", "good"), ("s2", "good"), ("s3", "good"))
    in_zone("ti_1_7")
    build_level.finish(["s1"])
    assert build_level.finish(rest=True, minutes=-1) == ["s2", "s3"]
    assert level.ran == ["good"]
    assert build_level.finish(rest=True) == []
    assert level.ran == ["good"] * 3
    assert build_level.finish(rest=True) == [] and len(level.ran) == 3


def test_the_malcantone_leaves_out_the_places_far_from_it(monkeypatch):
    import config
    import zone_steps
    monkeypatch.setattr(config, "ZONE", None)
    for name in ("muralto", "via_zurigo", "via_zurigo_tunnel", "airolo", "chiasso"):
        assert zone_steps.skip(name)
    for name in ("colomba_tornanti", "negozi_caslano", "aeroporto", "ristoranti", "shore", "breno", "lod"):
        assert zone_steps.skip(name) is None
