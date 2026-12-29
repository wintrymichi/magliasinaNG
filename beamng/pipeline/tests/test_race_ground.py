"""race_ground: a level gets the time trials it lacks, and every position stands on the road under it.

    python tests/test_race_ground.py        (or pytest)
"""
import json
import os
import struct
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import race_ground as rg  # noqa: E402

LV = f"levels/{rg.LEVEL_NAME}"


def _json(path, x, lines=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(map(json.dumps, x)) if lines else json.dumps(x))


def _road(path, z):
    P = np.array([[-20, -5, z], [20, -5, z], [20, 5, z], [-20, 5, z]], float)
    d = dict(positions=P, tris=np.array([[0, 1, 2], [0, 2, 3]]), tri_materials=np.array([0, 0]),
             normals=np.tile([0.0, 0, 1], (4, 1)), uvs=np.zeros((4, 2)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(cdae.encode_details([(70, d)], ["mp_road_a"]))


def _mission(folder, z):
    """A checkpoint on the lower road, one off the road, one far over everything, and a start on the bridge."""
    at = lambda x, y, h: [float(x), float(y), h]                                      # noqa: E731
    _json(f"{folder}/race.race.json", {
        "defaultStartPosition": 1,
        "pathnodes": [{"oldId": 5, "pos": at(0, 0, z)}, {"oldId": 6, "pos": at(0, 30, z)}, {"oldId": 7, "pos": at(0, 0, 90)}],
        "startPositions": [{"oldId": 1, "pos": at(5, 0, z + 6)}]})
    _json(f"{folder}/info.json", {"startTrigger": {"pos": [0, 0, 0]}})


@pytest.fixture
def level(tmp_path, monkeypatch):
    root = str(tmp_path / "level")
    monkeypatch.setattr(rg, "MISSIONS", str(tmp_path / "dati"))
    _road(f"{root}/{LV}/art/shapes/roads/low.cdae", 10.0)
    _road(f"{root}/{LV}/art/shapes/roads/bridge.cdae", 16.0)
    _json(f"{root}/{LV}/main/MissionGroup/roads/surfaces/items.level.json",
          [{"class": "TSStatic", "shapeName": f"/{LV}/art/shapes/roads/{n}.cdae", "position": [0, 0, 0]}
           for n in ("low", "bridge")], lines=True)
    n = 128
    _json(f"{root}/{LV}/main/MissionGroup/level_objects/terrain/items.level.json",
          [{"class": "TerrainBlock", "position": [-64, -64, 0], "maxHeight": 65.535, "squareSize": 1}], lines=True)
    q = np.full((n, n), 9000, "<u2")                                                  # 9 m: under the road
    with open(f"{root}/{LV}/theTerrain.ter", "wb") as f:
        f.write(b"\x09" + struct.pack("<I", n) + q.tobytes() + bytes(n * n))
    _json(f"{root}/{LV}/theTerrain.terrain.json", {"materials": ["a"]})
    _mission(f"{root}/gameplay/missions/{rg.LEVEL_NAME}/timeTrial/001-A", 10.5)
    _mission(str(tmp_path / "dati" / "001-A"), 77.0)                                  # the level's own one stays
    _mission(str(tmp_path / "dati" / "005-B"), 9.6)
    return root


def _z(root, rid):
    d = f"{root}/gameplay/missions/{rg.LEVEL_NAME}/timeTrial/{rid}"
    with open(f"{d}/race.race.json") as f:
        r = json.load(f)
    with open(f"{d}/info.json") as f:
        i = json.load(f)
    return [o["pos"][2] for o in r["pathnodes"]], r["startPositions"][0]["pos"], i["startTrigger"]["pos"]


def test_race_ground(level):
    rep = rg.race_ground_step(level)
    assert rep["added"] == ["005-B"]
    for rid in ("001-A", "005-B"):
        nodes, start, trigger = _z(level, rid)
        assert nodes == pytest.approx([10.1, 9.1, 90.0], abs=0.002)                   # road, terrain, nothing near
        assert start == pytest.approx([5, 0, 16.4], abs=0.002) and trigger == start   # the bridge, not the road under it
        assert (rep["races"][rid]["on_terrain"], rep["races"][rid]["left"]) == (1, 1)
    again = rg.race_ground_step(level)
    assert again["added"] == [] and all(r["moved"] == 0 for r in again["races"].values())


def test_another_route_gives_way(level):
    """A level built again on new AI roads may have worked out another route: the one of dati/missions takes its place."""
    f = f"{level}/gameplay/missions/{rg.LEVEL_NAME}/timeTrial/001-A/race.race.json"
    with open(f) as fh:
        r = json.load(fh)
    r["pathnodes"][1]["pos"][0] += 3
    _json(f, r)
    assert rg.race_ground_step(level)["added"] == ["001-A", "005-B"]
    with open(f) as fh:
        assert json.load(fh)["pathnodes"][1]["pos"][0] == 0


def test_missions_in_dati_are_the_servers():
    """The leaderboard server knows every mission of dati/missions with the same checkpoints."""
    src = os.path.join(HERE, "..", "..", "dati", "missions")
    with open(os.path.join(HERE, "..", "..", "classifiche", "worker", "src", "routes.json"), encoding="utf-8") as f:
        routes = json.load(f)
    for rid in os.listdir(src):
        with open(os.path.join(src, rid, "race.race.json"), encoding="utf-8") as f:
            P = np.array([n["pos"] for n in sorted(json.load(f)["pathnodes"], key=lambda n: n["oldId"])])
        assert np.linalg.norm(np.diff(P, axis=0), axis=1) == pytest.approx(routes[rid]["gaps_m"], abs=0.06)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
