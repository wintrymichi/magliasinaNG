"""hand_signs.rename: a picture under a new name takes along everybody who uses it."""
import json
import sys
import types

import pytest
from PIL import Image

import bng
import hand_signs


def test_a_place_that_uses_the_pictures_of_another_follows(tmp_path, monkeypatch):
    art = tmp_path / "levels/z/art/shapes"
    pic = "levels/z/art/shapes/a/t_a__00000000.png"
    for d in "ab":
        (art / d).mkdir(parents=True)
        (art / d / f"{d}.materials.json").write_text(json.dumps({f"mp_{d}__11111111": {"name": f"mp_{d}__11111111", "colorMap": "/" + pic}}))
        (art / d / f"{d}.cdae").write_bytes(b"x")
    (tmp_path / pic).write_bytes(b"old")
    seen = {}
    monkeypatch.setattr(hand_signs.zone_names, "rename_shape", lambda a: seen.update({a[0][-6:]: dict(a[1])}) or 1)
    hand_signs.rename(bng.LevelFiles(str(tmp_path)), "levels/z/art/shapes/a", {pic: b"new"})
    assert not (tmp_path / pic).exists() and len(seen) == 2
    for d in "ab":
        (name, m), = json.loads((art / d / f"{d}.materials.json").read_text()).items()
        assert m["name"] == name != f"mp_{d}__11111111"
        assert (tmp_path / m["colorMap"].lstrip("/")).read_bytes() == b"new"


def test_the_lake_front_of_ponte_tresa_has_its_shops_on_a_finished_zone(monkeypatch):
    """A zone gets no extract from osm.source without the download of the full build: the swap of ti_0_m1 stopped there."""
    asked = []
    monkeypatch.setattr(hand_signs.osm, "source", lambda *a: None)
    m = types.SimpleNamespace(places=lambda src=None: asked.append(src) or {}, textures=lambda P: types.SimpleNamespace(
        S=64, cells={}, im=Image.new("RGBA", (64, 64))))
    monkeypatch.setitem(sys.modules, "lungolago_ponte_tresa", m)
    hand_signs.cells("lungolago_ponte_tresa", "lungolago_ponte_tresa")
    assert asked == [hand_signs.osm.POIS_PINNED]


def test_without_its_font_the_step_stops(monkeypatch):
    """Without Inter it knew 28 of Lugano's 70 signs, called the rest unknown and reported no fault."""
    monkeypatch.setattr(hand_signs, "INTER", "/nowhere.otf")
    with pytest.raises(FileNotFoundError):
        hand_signs.hand_signs_step("/nowhere")


def test_signs_nobody_knows_are_a_fault(monkeypatch):
    monkeypatch.setattr(hand_signs, "INTER", __file__)
    monkeypatch.setattr(hand_signs, "modules", lambda zi: [("m", "here", "p", None, None)])
    monkeypatch.setattr(hand_signs, "redraw", lambda *a: ({}, ["bank", "shop"], None))
    monkeypatch.setattr(hand_signs, "stations", lambda *a: 0)
    monkeypatch.setattr(bng, "LevelFiles", lambda root: None)
    assert hand_signs.faults("x") == {"near_brand_hand_signs": 0, "unknown_hand_signs": 2}
