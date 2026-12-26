"""pasta_bus: the bus and the police cars of the mod are whole (every name they use exists) and land beside levels/."""
import json
import os
import re
import sys

import pytest
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import pasta_bus  # noqa: E402


def _load(rel):
    with open(os.path.join(pasta_bus.MOD, rel), encoding="utf-8") as f:
        return json.load(f)


def test_names_fit_together():
    files = set(pasta_bus.mod_files())
    pc = _load("vehicles/citybus/mng_pastaauto.pc")
    skin = _load("vehicles/citybus/mng_pastaauto.jbeam")[pc["parts"]["paint_design"]]
    plate = _load("vehicles/common/licenseplates/mng_pastaauto_ti/ticino-2-1.jbeam")[pc["parts"]["licenseplate_design_2_1"]]
    assert {"vehicles/citybus/info_mng_pastaauto.json", "vehicles/citybus/mng_pastaauto.jpg"} <= files
    assert f"vehicles/citybus/lua/controller/{skin['controller'][1][0]}.lua" in files
    mat = _load("vehicles/citybus/mng_pastaauto.materials.json")["citybus.skin." + skin["globalSkin"]]
    assert mat["Stages"][1]["baseColorMap"] in files
    assert plate["licenseplate_path"] in files
    assert _load(plate["licenseplate_path"])["format"]["52-11"]["background"] in files


CARS = [("etk800", "mng_polizia_cantonale"), ("vivace", "mng_polizia_comunale")]


@pytest.mark.parametrize("car,name", CARS)
def test_police_car_fits_together(car, name):
    files = set(pasta_bus.mod_files())
    d = f"vehicles/{car}/"
    pc = _load(f"{d}{name}.pc")
    skin = _load(f"{d}{name}.jbeam")[pc["parts"]["paint_design"]]
    mat = _load(f"{d}{name}.materials.json")[f"{car}.skin.{skin['globalSkin']}"]
    tex = mat["Stages"][1]["baseColorMap"]
    assert {f"{d}info_{name}.json", f"{d}{name}.jpg", tex} <= files
    assert Image.open(os.path.join(pasta_bus.MOD, tex)).size == (4096, 4096)
    assert pc["model"] == car and _load(f"{d}info_{name}.json")["Config Type"] == "Police"
    assert pc["parts"]["soundscape_siren"] and pc["parts"]["lightbar_sign_eu"] == "lightbar_sign_eu_polizia"


def test_one_plate_and_one_name():
    plate = _load("vehicles/common/licenseplates/mng_pastaauto_ti/ticino.sktemplate.json")["vars"]["plate"]
    for rel in ["vehicles/citybus/mng_pastaauto.pc"] + [f"vehicles/{c}/{n}.pc" for c, n in CARS]:
        pc = _load(rel)
        assert pc["licenseName"] == plate["default"] == "wintrymichi"
        assert len(pc["licenseName"]) <= plate["maxLength"]          # the game cuts the text there
        assert pc["parts"]["licenseplate_design_2_1"] == "mng_pastaauto_ticino_2_1"


def test_police_group_names_our_cars():
    (name,) = pasta_bus.level_files()
    assert "police" in name and name.endswith(".vehGroup.json")      # what gameplay/police.lua looks for
    assert [(v["model"], v["config"]) for v in _load("level/" + name)["data"]] == CARS


def test_no_real_brand_and_own_names():
    for rel in pasta_bus.mod_files():
        assert "mng" in rel.lower()
        if not rel.endswith((".png", ".jpg")):
            with open(os.path.join(pasta_bus.MOD, rel), encoding="utf-8") as f:
                assert not re.search("postauto|autopostale", f.read(), re.I), rel


def test_step_twice(tmp_path):
    (tmp_path / "levels" / "magliaso_pura").mkdir(parents=True)
    for _ in range(2):
        rep = pasta_bus.pasta_bus_step(str(tmp_path), report=str(tmp_path / "r" / "x.json"))
    got = {os.path.relpath(os.path.join(d, f), tmp_path).replace("\\", "/")
           for top in ("vehicles", "levels") for d, _, fs in os.walk(tmp_path / top) for f in fs}
    assert got == set(rep["files"]) == set(pasta_bus.mod_files()) | {"levels/magliaso_pura/mng_police.vehGroup.json"}
