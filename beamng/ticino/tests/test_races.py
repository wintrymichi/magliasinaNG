"""races.py: the frozen hill climbs and rally stages, what the base, the M map, the leaderboard server and the launcher get
of them, and the Ticino's copy of the time recorder."""
import json
import math
import os
import re
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TICINO = os.path.dirname(HERE)
BEAMNG = os.path.dirname(TICINO)
sys.path.insert(0, TICINO)
import races  # noqa: E402

CAT = races.read_catalogue()
IDS = [e["id"] for e in CAT]


def _load(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def test_catalogue_is_the_table():
    assert sorted(IDS) == sorted([r[0] for r in races.RACES] + list(races.SHARED))
    kinds = {r[0]: r[1] for r in races.RACES}
    assert all(e["kind"] == (kinds.get(e["id"]) or races.SHARED[e["id"]][0]) for e in CAT)
    assert sorted(os.listdir(races.MISSIONS)) == sorted(kinds)
    plan = _load(TICINO, "zones", "ticino_plan.json")["zones"]
    assert all(set(e["zones"]) <= set(plan) for e in CAT)


def test_all_of_the_malcantones_races_and_only_one_copy():
    """michi, 2026-12-29: the Malcantone's time trials are in the Ticino too, all of them and the very same."""
    assert IDS[:len(races.SHARED)] == list(races.SHARED) == sorted(os.listdir(races.MALCANTONE))
    assert [e["id"] for e in CAT if e.get("malcantone")] == list(races.SHARED)
    routes = _load(BEAMNG, "classifiche", "worker", "src", "routes.json")
    assert [r for r in routes if r.startswith("0")] == list(races.SHARED)         # one leaderboard a route, for both maps
    with open(os.path.join(BEAMNG, "launcher", "Core", "Crono.cs"), encoding="utf-8") as f:
        assert re.findall(r'Id = "(\d{3}-\w+)"', f.read()) == list(races.SHARED)
    with open(os.path.join(BEAMNG, "launcher", "Core", "Text.cs"), encoding="utf-8") as f:
        text = dict(re.findall(r'\["race\.(\d{3})"\] = new\[\] \{ "([^"]+)"', f.read()))
    assert {k[:3]: v[1] for k, v in races.SHARED.items()} == text
    own = _load(BEAMNG, "launcher", "Assets", "malcantone_races.json")["races"]
    for a, b in zip(own, CAT):
        assert (a["id"], a["kind"], a["gold_s"], a["length_m"]) == (b["id"], b["kind"], b["gold_s"], b["length_m"])


def test_zone_of_the_cores():
    d = os.path.join(TICINO, "zones", "ti")
    for f in os.listdir(d):
        if not f.startswith("ti_"):
            continue
        x0, y0, x1, y1 = _load(d, f)["core_local"]
        assert races.zone_of(x0 + 1, y0 + 1) == races.zone_of(x1 - 1, y1 - 1) == f[:-5]


@pytest.mark.parametrize("rid", IDS)
def test_mission(rid):
    race, info = races.read_mission(races.folder(rid))
    nodes = race["pathnodes"]
    gaps = [math.dist(a["pos"], b["pos"]) for a, b in zip(nodes, nodes[1:])]
    assert 5 < min(gaps) and max(gaps) < 430
    assert race["startNode"] == nodes[0]["oldId"] and race["endNode"] == nodes[-1]["oldId"]
    ids = [o["oldId"] for k in ("startPositions", "pathnodes", "segments") for o in race[k]]
    assert len(ids) == len(set(ids)) and race["defaultStartPosition"] in ids
    assert info["missionTypeData"]["goldTime"] > 0 and info["name"] == race["name"]
    # no step in the road: a wrong junction between two levels of roads
    e = CAT[IDS.index(rid)]
    assert np.abs(np.diff(e["profile"])).max() < 0.2 * e["length_m"] / (len(e["profile"]) - 1)


def test_leaderboard_server_knows_them():
    routes = _load(BEAMNG, "classifiche", "worker", "src", "routes.json")
    for rid in IDS:
        race, info = races.read_mission(races.folder(rid))
        P = [n["pos"] for n in race["pathnodes"]]
        assert routes[rid]["gaps_m"] == [round(math.dist(a, b), 1) for a, b in zip(P, P[1:])]
        assert routes[rid]["gold_s"] == info["missionTypeData"]["goldTime"]


def test_launcher_has_the_same_catalogue():
    assert _load(BEAMNG, "launcher", "Assets", "ticino_races.json") == _load(races.CATALOGUE)


def _roads(dz=0.0):
    """A road through every position of every mission, dz over the frozen heights."""
    out = []
    for rid in IDS:
        for n in races.read_mission(races.folder(rid))[0]["startPositions"]:
            x, y, z = n["pos"]
            z += dz - races.LIFT
            out.append({"nodes": [[x - 5, y, z, 6], [x + 5, y, z, 6]]})
    return out


def test_install(tmp_path):
    said = []
    entries, spawns = races.install(str(tmp_path), _roads(0.7), log=said.append)
    assert [e["id"] for e in entries] == IDS and not [s for s in said if "WARNING" in s]
    base = tmp_path / "gameplay" / "missions" / "ticino" / "timeTrial"
    for e, sp in zip(entries, spawns):
        d = base / e["id"]
        race, info = _load(d, "race.race.json"), _load(d, "info.json")
        frozen = races.read_mission(races.folder(e["id"]))[0]
        for k in ("pathnodes", "startPositions"):
            for a, b in zip(race[k], frozen[k]):
                assert a["pos"][:2] == b["pos"][:2] and abs(a["pos"][2] - b["pos"][2] - 0.7) < 0.35
        assert "magliaso_pura" not in json.dumps(info)
        first = race["startPositions"][0]
        assert info["startTrigger"]["level"] == "ticino" and info["startTrigger"]["pos"] == first["pos"]
        # the car stands on the circle of the race and looks at the start line
        assert sp["name"] == e["spawn"] and math.dist(sp["position"][:2], first["pos"][:2]) < 0.01
        import spawns as sp_mod
        line, th = race["pathnodes"][0]["pos"], sp_mod.heading(sp["rotationMatrix"])
        to = math.atan2(line[1] - sp["position"][1], line[0] - sp["position"][0])
        assert abs((th - to + math.pi) % (2 * math.pi) - math.pi) < 0.01


def test_install_without_a_zone(tmp_path):
    zones = set(_load(TICINO, "zones", "ticino_plan.json")["zones"]) - {"ti_m3_8"}
    entries, _ = races.install(str(tmp_path), _roads(), zones, log=lambda *a: None)
    assert set(IDS) - {e["id"] for e in entries} == {"111-Tremola"}


def test_heights_take_the_near_deck():
    H = races.Heights([{"nodes": [[0, 0, 100], [50, 0, 100]]}, {"nodes": [[0, 1, 106], [50, 1, 106]]}], [(20, 0, 101)])
    assert H.at(20, 0.4, 101) == 100 and H.at(20, 0.4, 105.5) == 106
    assert H.at(20, 30, 101) is None and H.at(20, 0, 130) is None


def test_previews(tmp_path):
    from PIL import Image
    import worldmap
    n = 700                                             # 12 m squares round Lugano
    H = np.full((n, n), 300.0)
    worldmap.build(H, np.full((n, n, 3), 90, np.float32), 4500.0, -1000.0, 12.0, [], str(tmp_path / "map"),
                   races=races.map_entries(CAT[:1]))
    assert _load(tmp_path / "map", "map.json")["races"][0]["name"] == "race_" + CAT[0]["id"]
    d = tmp_path / "gameplay" / "missions" / "ticino" / "timeTrial" / CAT[0]["id"]
    d.mkdir(parents=True)
    races.previews(str(tmp_path), CAT[:1], str(tmp_path / "map"))
    im = np.asarray(Image.open(d / "preview.jpg").convert("RGB")).astype(int)
    assert im.shape == (288, 512, 3) and (im[..., 0] - im[..., 1] > 100).sum() > 500


def test_time_recorder_is_the_malcantones():
    with open(os.path.join(BEAMNG, "mod", "lua", "ge", "extensions", "magliaso", "tempi.lua"), encoding="utf-8") as f:
        a = f.read()
    with open(os.path.join(TICINO, "mod", "lua", "ge", "extensions", "ticino", "tempi.lua"), encoding="utf-8") as f:
        b = f.read()
    a = a.replace("magliaso_tempi", "ticino_tempi").replace("magliaso_pura", "ticino")
    assert a.splitlines()[2:] == b.splitlines()[2:]
    with open(os.path.join(TICINO, "mod", "scripts", "ticino", "modScript.lua"), encoding="utf-8") as f:
        assert re.search(r"extensions\.load\('ticino_tempi'\)", f.read())
