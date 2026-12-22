"""perf_race: the line follows the road between two checkpoints, and the shapes named are those along it.

    python tests/test_perf_race.py        (or pytest)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import cdae  # noqa: E402
import perf_race  # noqa: E402


def _json(path, x, lines=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(map(json.dumps, x)) if lines else json.dumps(x))


def test_race_step(tmp_path):
    root = str(tmp_path)
    lv = os.path.join(root, "levels", perf_race.LEVEL_NAME)
    road = [[0, 0, 0, 5], [0, 250, 0, 5], [100, 250, 0, 5], [100, 0, 0, 5]]           # a hairpin: 100 m of air, 600 of road
    _json(f"{lv}/main/items.level.json", [{"class": "DecalRoad", "nodes": road}], lines=True)
    P = np.array([[-20, -20, 0], [20, -20, 0], [0, 20, 0]], float)
    d = dict(positions=P, tris=np.array([[0, 1, 2]]), tri_materials=np.array([0]), normals=np.tile([0.0, 0, 1], (3, 1)),
             uvs=np.zeros((3, 2)))
    with open(f"{lv}/a_far.cdae", "wb") as f:
        f.write(cdae.encode_details([(70, d)], ["m"]))
    s = f"/levels/{perf_race.LEVEL_NAME}/a.cdae"
    at = {"top": [50, 250, 0], "edge": [-165, 100, 0], "big": [-250, 100, 0], "far": [-250, 100, 0]}
    e = [{"n": n, "s": s, "c": c, "r": 400} for n, c in at.items()] + [{"n": None, "s": s, "c": [0, 0, 0], "r": 400}]
    e[2]["k"] = [6, 6, 6]
    e[1]["s"] = [s[:-5] + "_0_near.cdae", s[:-5] + "_1_near.cdae"]                    # a cut shape
    _json(f"{lv}/stream/t_0_0.json", e)
    _json(f"{lv}/stream/index.json", {})
    mid = f"{perf_race.LEVEL_NAME}/timeTrial/t1"
    _json(f"{root}/gameplay/missions/{mid}/race.race.json",
          {"pathnodes": [{"oldId": 7, "pos": [100, 0, 0]}, {"oldId": 5, "pos": [0, 0, 0]}], "startNode": 5,
           "segments": [{"from": 5, "to": 7}]})
    st = perf_race.race_step(root)["races"][mid]
    with open(f"{lv}/stream/races.json") as f:
        q = json.load(f)["races"][mid]
    L = np.array(q["line"])
    assert st["straight_gaps"] == 0 and 580 < st["metres"] < 610
    assert L[0].tolist() == [0, 0, 0] and L[-1].tolist() == [100, 0, 0] and L[:, 1].max() > 245
    assert q["near"] == ["top", "edge", "big"]


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
