"""zone_names.py: pictures and materials of a zone named by their content, the shapes following."""
import json
import os

import numpy as np
import pytest

import cdae
import zone_names as zn


@pytest.fixture
def level(tmp_path, monkeypatch):
    monkeypatch.setattr(zn, "LEVEL_NAME", "ti_x")

    def make(name, sign):
        lv = tmp_path / name / "levels" / "ti_x"
        shop = lv / "art" / "shapes" / "shops"
        shop.mkdir(parents=True)
        (lv / "main").mkdir()
        (shop / "t_sign.color.png").write_bytes(sign)
        (shop / "t_kept.color.png").write_bytes(b"kept")

        def mat(k, pic):
            return {"name": k, "mapTo": k, "class": "Material", "persistentId": name,
                    "Stages": [{"colorMap": f"/levels/ti_x/art/shapes/shops/{pic}"}]}
        mats = {"shop_sign": mat("shop_sign", "t_sign.color.png"), "bld_roof_a": mat("bld_roof_a", "t_kept.color.png"),
                "road_paint": mat("road_paint", "t_kept.color.png"),
                "plain": {"name": "plain", "class": "Material", "Stages": [{"colorMap": "/assets/x.png"}]}}
        json.dump(mats, open(shop / "main.materials.json", "w"))
        (lv / "main" / "items.level.json").write_text(json.dumps({"class": "DecalRoad", "material": "road_paint"}) + "\n")
        P, T = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float), np.array([[0, 1, 2], [1, 3, 2]])
        (shop / "a.cdae").write_bytes(cdae.encode(P, T, material=["shop_sign", "bld_roof_a"], tri_materials=np.array([0, 1])))
        return str(tmp_path / name), shop
    return make


def names_in(shop):
    return sorted(json.load(open(shop / "main.materials.json"))), sorted(p.name for p in shop.glob("*.png"))


def test_names_by_content(level):
    root, shop = level("a", b"one")
    zn.zone_names_step(root, workers=1)
    mats, pics = names_in(shop)
    new = next(m for m in mats if m.startswith("shop_sign__"))
    assert mats == sorted(["bld_roof_a", "plain", "road_paint", new])           # the scene and farbld.py name the others
    assert "t_kept.color.png" in pics and "t_sign.color.png" not in pics
    d = json.load(open(shop / "main.materials.json"))[new]
    assert d["name"] == d["mapTo"] == new
    pic = os.path.basename(d["Stages"][0]["colorMap"])
    assert pic in pics and pic.endswith(".color.png")
    assert {m["name"] for m in cdae.read(str(shop / "a.cdae"))["materials"]} == {new, "bld_roof_a"}
    zn.zone_names_step(root, workers=1)                                          # a second run changes nothing
    assert names_in(shop) == (mats, pics)


def test_same_content_same_name_other_content_another(level):
    got = []
    for name, sign in (("a", b"one"), ("b", b"one"), ("c", b"two")):
        root, shop = level(name, sign)
        zn.zone_names_step(root, workers=1)
        got.append(names_in(shop))
    assert got[0] == got[1]
    assert set(got[0][0]) & set(got[2][0]) == {"bld_roof_a", "plain", "road_paint"}
