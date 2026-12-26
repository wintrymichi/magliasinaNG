"""worldmap.build: the painted map of the M key (levels, lakes, roads, the sparse finest level) and the places' ranks."""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import worldmap  # noqa: E402

N = 600                                             # 12 m squares: 7.2 km
WOOD = (63, 66, 41)


def _map(tmp_path):
    H = np.full((N, N), 300.0, np.float32)
    H[100:200, 100:300] = 260.0                      # a lake's bed, in the south
    H[400:404, 400:404] = 260.0                      # a cellar under the lake's level
    H[:, 560:] = np.nan                              # no ground in the east
    C = np.full((N, N, 3), WOOD, np.float32)
    C[300, 300] = (73, 91, 72)                       # one square with a lake's colour
    water = [{"position": [3600.0, 3600.0, 270.0], "scale": [7200.0, 7200.0, 1.0]}]
    roads = [("main", np.array([[600.0, 6000.0], [2400.0, 6000.0]]))]
    info = worldmap.build(H, C, 0.0, 0.0, 12.0, roads, str(tmp_path), water=water, workers=1)
    assert json.load(open(tmp_path / "map.json", encoding="utf-8"))["levels"] == info["levels"]
    return info


def _pixel(info, out, z, x, y):
    m = info["levels"][z]["mpp"] * info["tile"]
    i, j = int((x - info["x0"]) // m), int((info["y1"] - y) // m)
    im = np.asarray(Image.open(os.path.join(out, str(z), "%d_%d.jpg" % (i, j))).convert("RGB")).astype(int)
    k = info["levels"][z]["mpp"]
    return im[int((info["y1"] - y - j * m) // k), int((x - info["x0"] - i * m) // k)]


def test_lakes_woods_and_roads(tmp_path):
    info = _map(tmp_path)
    r, g, b = _pixel(info, tmp_path, 1, 2400, 1800)
    assert b > r + 60                                # the lake
    for x, y in ((3000, 4800), (4824, 4824), (3600, 3600)):      # the wood, the cellar, the stray square
        r, g, b = _pixel(info, tmp_path, 1, x, y)
        assert g > b + 20 and g > r + 20, (x, y)
    r, g, b = _pixel(info, tmp_path, 0, 1500, 6000)
    assert r > 220 and b < 140                       # the main road
    assert np.abs(_pixel(info, tmp_path, 1, 7100, 3600) - worldmap.BG).max() < 6


def test_levels(tmp_path):
    info = _map(tmp_path)
    lv = info["levels"]
    assert [v["mpp"] for v in lv[:3]] == [3.0, 6.0, 12.0] and lv[-1]["tiles"] == ["0_0"]
    fine, whole = set(lv[0]["tiles"]), set(lv[1]["tiles"])
    assert 0 < len(fine) < 4 * len(whole)            # only along the road, and always over a tile of level 1
    assert all("%d_%d" % tuple(int(v) // 2 for v in t.split("_")) in whole for t in fine)
    for v in lv:
        assert sorted(f[:-4] for f in os.listdir(tmp_path / str(v["z"]))) == sorted(v["tiles"])


def test_place_rank():
    S = [("Agno", 0, 0, 2000), ("Isone", 0, 0, 100), ("Zug", 0, 0, 20000)]
    got = [worldmap.place_rank(n, S) for n in ("Lugano", "Zug", "Agno", "Isone", "Acla (6 km SW)", "Vira (Gambarogno)", "Stabio 2")]
    assert got == [3, 3, 2, 1, 0, 1, 0]
