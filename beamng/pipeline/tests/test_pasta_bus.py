"""pasta_bus: the bus of the mod is whole (every name it uses exists) and lands beside levels/ and in the zip's list."""
import json
import os
import re
import sys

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


def test_no_real_brand_and_own_names():
    for rel in pasta_bus.mod_files():
        assert "mng" in rel.lower()
        if not rel.endswith((".png", ".jpg")):
            with open(os.path.join(pasta_bus.MOD, rel), encoding="utf-8") as f:
                assert not re.search("postauto|autopostale", f.read(), re.I), rel


def test_step_twice(tmp_path):
    for _ in range(2):
        rep = pasta_bus.pasta_bus_step(str(tmp_path), report=str(tmp_path / "r" / "x.json"))
    got = {os.path.relpath(os.path.join(d, f), tmp_path).replace("\\", "/")
           for d, _, fs in os.walk(tmp_path / "vehicles") for f in fs}
    assert got == set(rep["files"]) and len(got) == 10
