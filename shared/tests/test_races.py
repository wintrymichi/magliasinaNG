"""The Godot game's races are BeamNG's: the same file made again, and what the game takes for granted about it."""
import json
import math

import pytest

from shared import races

DATA = json.loads(races.OUT.read_text(encoding="utf-8"))["races"]


def test_file_fits_the_missions():
    assert races.OUT.read_text(encoding="utf-8") == races.text(races.make()), "run: python -m shared.races"


def test_every_race_of_the_catalogue_is_there():
    catalogue = json.loads((races.TICINO / "races.json").read_text(encoding="utf-8"))["races"]
    assert [r["id"] for r in DATA] == [r["id"] for r in catalogue]


@pytest.mark.parametrize("r", DATA, ids=[r["id"] for r in DATA])
def test_race(r):
    s = [g["s"] for g in r["gates"]]
    assert s == sorted(s) and 5 < s[0] < 20                       # the car starts before the line
    assert abs(s[-1] - r["length"]) < 0.02 * r["length"]
    assert r["gold"] < r["silver"] < r["bronze"]
    assert len(r["heights"]) == 60
    for g in [r["start"]] + r["gates"]:
        assert 0 <= g["p"][0] < races.TILE and -races.TILE < g["p"][2] <= 0
        assert f"{g['tile'][0]}_{g['tile'][1]}" in r["tiles"]
    # the car looks at the start line, and drives through it the right way
    a, b = r["start"], r["gates"][0]
    d = [(b["tile"][k] - a["tile"][k]) * races.TILE for k in (0, 1)]
    e, n = d[0] + b["p"][0] - a["p"][0], d[1] - b["p"][2] + a["p"][2]
    assert e * -math.sin(b["yaw"]) + n * math.cos(b["yaw"]) > 5


def test_place_turns_the_axes():
    # 10 m east and 20 m north of tile 1_0's corner, looking east
    p = races.place((races.ORIGIN[0] + 394, races.ORIGIN[1] + 20, 300), (1, 0))
    assert p == {"tile": [1, 0], "p": [10, 300, -20], "yaw": pytest.approx(-math.pi / 2, abs=1e-3)}
