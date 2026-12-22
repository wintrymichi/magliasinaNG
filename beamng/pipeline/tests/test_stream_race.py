"""The race mode of the streaming loader: in a time trial only the shapes along its road get their near object."""
import json
import math

import pytest

pytest.importorskip("lupa")
from test_stream_lua import World  # noqa: E402

RACE = "magliaso_pura/timeTrial/t1"
ROAD = [[x, 0, 0] for x in range(-1500, 1501, 20)]
BESIDE = 150


class RaceWorld(World):
    def __init__(self):
        super().__init__()
        self.along = {e["s"] for e in self.entries if e["n"] and abs(e["c"][1]) < BESIDE and abs(e["c"][0]) < 1500 + BESIDE}
        self.files["/levels/magliaso_pura/stream/races.json"] = json.dumps({"version": 1, "races": {RACE: {
            "line": ROAD, "near": [e["n"] for e in self.entries if e["s"] in self.along]}}})
        self.lua.execute("gameplay_missions_missionManager = {getForegroundMissionId = function() return W.mission_id end}")

    def only_road(self, at):
        """Near: along the road and the shapes without a far copy, nothing else."""
        whole = {e["s"] for e in self.entries if not e["n"]}
        n = self.near()
        assert (self.want(at, extra=-16) & (self.along | whole)) <= n
        assert n <= self.along | whole


def test_race():
    w = RaceWorld()
    w.begin((-1400, 0, 0))
    w.settle()
    w.exact((-1400, 0, 0))
    free = len(w.near())
    w.W.mission_id = RACE                                       # the start screen of the time trial
    w.frame(10)
    w.settle()
    w.only_road((-1400, 0, 0))
    assert len(w.near()) < 0.7 * free and w.status()["race"] == RACE
    town = w.entries
    w.entries = [e for e in town if e["s"] in w.along or not e["n"]]
    assert w.drive((-1400, 0, 0), (0, 0, 0), 150) == 0          # nothing of the road is late at 150 km/h
    w.entries = town
    w.settle()
    w.only_road((0, 0, 0))
    w.W.mission_id = None                                       # finished or left: the map is back
    w.frame(10)
    w.settle()
    w.exact((0, 0, 0))
    assert "race" not in w.status()


def test_off_the_road_and_switched_off():
    w = RaceWorld()
    w.W.mission_id = RACE
    w.begin((0, 0, 0))
    w.settle()
    w.only_road((0, 0, 0))
    w.car((0, 200, 0))                                          # lost: 200 m beside the road
    w.frame(10), w.settle()
    w.exact((0, 200, 0))
    w.car((0, 120, 0))                                          # between BACK_M and OFF_M nothing changes
    w.frame(10), w.settle()
    w.exact((0, 120, 0))
    w.car((0, 50, 0))
    w.frame(10), w.settle()
    w.only_road((0, 50, 0))
    w.M.setRaceMode(False)
    w.frame(10), w.settle()
    w.exact((0, 50, 0))


def test_other_missions_and_broken_files():
    for races, mission in ((None, RACE), ('{"version":1,"races":{"x":7}}', "x"), ("[1", RACE),
                           ('{"version":2,"races":{}}', RACE), (0, "magliaso_pura/delivery/d1")):
        w = RaceWorld()
        f = "/levels/magliaso_pura/stream/races.json"
        if races is None:
            del w.files[f]
        elif races:
            w.files[f] = races
        w.W.mission_id = mission
        w.begin((0, 0, 0))
        w.settle()
        w.exact((0, 0, 0))
    assert math.isfinite(w.status()["near"])
