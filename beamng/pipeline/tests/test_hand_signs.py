"""hand_signs.rename: a picture under a new name takes along everybody who uses it."""
import json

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
