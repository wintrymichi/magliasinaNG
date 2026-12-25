"""The files of the Malcantone's mod that the Ticino mod takes along (package.SHARED)."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import package  # noqa: E402


def test_tyres_are_in_the_mod_and_know_the_level(tmp_path):
    got = {name: p for p, name in package.entries(str(tmp_path))}
    assert all(os.path.isfile(got[n]) for n in package.SHARED)
    with open(got["lua/ge/extensions/magliaso/gomme.lua"], encoding="utf-8") as f:
        assert '"^ticino$"' in re.search(r"local LEVELS = \{(.*)\}", f.read())[1]
    assert "lua/ge/extensions/ticino/stream.lua" in got


def test_bus_and_police_are_in_the_mod(tmp_path):
    names = [name for _, name in package.entries(str(tmp_path))]
    assert len(names) == len(set(names))
    for n in ("vehicles/citybus/mng_pastaauto.pc", "vehicles/etk800/mng_polizia_cantonale.pc",
              "vehicles/vivace/mng_polizia_comunale.pc", "levels/ticino/mng_police.vehGroup.json"):
        assert n in names
    mod = os.path.join(package.SHARED_MOD, "vehicles")
    assert sum(n.startswith("vehicles/") for n in names) == sum(len(fs) for _, _, fs in os.walk(mod))
