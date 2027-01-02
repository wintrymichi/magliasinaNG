"""shop_pictures: the drawn shop windows of an atlas get their renders, nothing else of it changes, and the Godot step still knows them."""
import json

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("scipy")
import shop_flat  # noqa: E402
import shop_pictures  # noqa: E402


@pytest.fixture
def level(tmp_path, monkeypatch):
    """a level with one atlas of two windows and a wall, and one cell that is no longer what the table says"""
    art = tmp_path / "levels" / shop_pictures.LEVEL_NAME / "art" / "shapes" / "a"
    art.mkdir(parents=True)
    rng = np.random.default_rng(1)
    im = Image.fromarray(rng.integers(90, 100, (256, 512, 3), np.uint8))
    im.paste((10, 200, 10), (0, 0, 120, 200))
    im.paste((200, 10, 10), (130, 0, 250, 200))
    im.paste((250, 250, 250), (260, 0, 380, 200))
    im.save(art / "t_a.png")
    Image.new("RGB", (128, 64)).save(art / "t_a_e.png")
    Image.new("RGB", (512, 256), (90, 90, 200)).save(art / "t_a_nm.png")
    pre = f"/levels/{shop_pictures.LEVEL_NAME}/art/shapes/a/"
    (art / "a.materials.json").write_text(json.dumps({"mp_a_atlas": {"name": "mp_a_atlas", "Stages": [
        {"baseColorMap": pre + "t_a.png", "emissiveMap": pre + "t_a_e.png", "normalMap": pre + "t_a_nm.png"}]}}))

    def cell(x0, kind, colour):
        return [x0, 0, x0 + 120, 200, kind, bytes(colour * 9).hex()]
    table = {"mp_a_atlas": [[[512, 256], {"one": cell(0, "farmacia", (10, 200, 10)), "two": cell(130, "any+door", (200, 10, 10)), "other": cell(260, "any", (0, 0, 0))}]]}
    (tmp_path / "table.json").write_text(json.dumps(table))
    monkeypatch.setattr(shop_pictures, "TABLE", str(tmp_path / "table.json"))
    return tmp_path, art, im, table


def test_only_the_windows_change_and_only_once(level):
    root, art, before, _ = level
    rep = shop_pictures.shop_pictures_step(str(root))
    assert rep["windows"] == 2 and rep["other_pictures"] == ["mp_a/other"]
    a, b = np.asarray(before, int), np.asarray(Image.open(art / "t_a.png"), int)
    same = (a == b).all(2)
    assert same[200:].all() and same[:, 250:].all() and same[:, 120:130].all()
    assert same[:200, :120].mean() < 0.1 and same[:200, 130:250].mean() < 0.1
    light = Image.open(art / "t_a_e.png")
    assert light.size == (256, 128) and np.asarray(light)[:100, :60].mean() > 20 and np.asarray(light)[101:].max() == 0
    assert Image.open(art / "t_a_nm.png").getpixel((50, 50)) == (128, 128, 255)
    data = (art / "t_a.png").read_bytes()
    rep = shop_pictures.shop_pictures_step(str(root))
    assert rep["windows"] == 0 and rep["done_before"] == 2 and (art / "t_a.png").read_bytes() == data


def test_godot_finds_them_before_and_after(level, monkeypatch):
    import shopwins
    root, art, _, table = level
    (root / "shop_cells.json").write_text(json.dumps(table))
    monkeypatch.setattr(shopwins, "HERE", str(root))

    def found():
        p = shopwins.Pictures(str(art), {"mp_a_atlas": {"albedo": "t_a.png"}})
        return sorted(c[4] for c in p.cells("mp_a_atlas")), len(p.changed)
    assert found() == (["any", "farmacia"], 1)
    shop_pictures.shop_pictures_step(str(root))
    assert found() == (["any", "farmacia"], 1)


def test_wide_windows_become_several_and_nothing_written_is_mirrored(monkeypatch):
    import shopwins
    assert len(shop_flat.draw("any", 900, 300, "x")[2]) == 3 and len(shop_flat.draw("any", 300, 300, "x")[2]) == 1
    assert shop_flat.draw("pane", 200, 300, "x")[2] == ["pane"]
    seen = []
    monkeypatch.setattr(shop_flat, "pane", lambda name, w, h, high, flip: seen.append(flip) or (np.zeros((h, w, 3)),) * 2)
    for i in range(20):
        shop_flat.draw(shopwins.WRITTEN[0], 60, 90, i)
    assert not any(seen)


def test_the_atlases_of_the_table_hold_scenes_that_exist():
    import shopwins
    for rows in json.load(open(shop_pictures.TABLE)).values():
        for _, cells in rows:
            for c in cells.values():
                k = c[4].partition("+")[0]
                assert k in ("any", "drop") or set(shopwins.KINDS.get(k, (k,))) <= set(shopwins.SCENES), k
