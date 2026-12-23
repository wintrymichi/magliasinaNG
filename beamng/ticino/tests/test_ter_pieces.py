"""The terrain modes outside the game (terpieces.lua, the 512 window): tests/sim_stream.lua with its terrain audit
(tests/ter_check.lua) on a small made-up level: a drive at 120 and 250 km/h, turns back, teleports, every piece size and
base mode. Also the enlarged base maps: two pieces side by side must be cuts of one map. Needs lupa, numpy, PIL.

    python tests/test_ter_pieces.py [-k part of a case's name] [-v]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
B, C, P, NB = 1280, 256, 4, 5            # 5 x 5 blocks of 1,920 m
MATS = ["Grass", "Asphalt", "Concrete", "Rock"]
TEX = {"Grass": "t_nat", "Rock": "t_rock"}


def make_level(root):
    lv = os.path.join(root, "levels", "ticino")
    for d in ("blocks/terrain", "blocks/base", "art/terrains"):
        os.makedirs(os.path.join(lv, *d.split("/")))
    n = B * NB
    g = np.arange(n)
    for by in range(NB):
        for bx in range(NB):
            x, y = np.meshgrid(g[bx * B:(bx + 1) * B], g[by * B:(by + 1) * B])
            h = ((x * 7 + y * 13) % 65536).astype("<u2")
            lay = ((x // 90 + y // 70) % 4).astype("u1")
            lay[(x // 64 + y // 64) % 97 == 0] = 255
            if bx == 1:                              # blocks with fewer materials: the lean lists
                lay[lay == 2] = 3
            with open(os.path.join(lv, "blocks", "terrain", f"t_{bx}_{by}.bin"), "wb") as f:
                f.write(h.tobytes() + lay.tobytes())
            px, py = np.meshgrid(np.arange(bx * B // P, (bx + 1) * B // P), np.arange(by * B // P, (by + 1) * B // P))
            for i, k in enumerate(sorted(set(TEX.values()))):
                rgb = np.stack([(px // 3) % 200 + i * 20, (py // 5) % 200, (px + py) % 251], -1).astype("u1")
                rgb.tofile(os.path.join(lv, "blocks", "base", f"{k}_{bx}_{by}.rgb"))
    mats = {"set": {"name": "ticinoTerrainMaterialTextureSet", "class": "TerrainMaterialTextureSet",
                    "baseTexSize": [256, 256]}}
    for m in MATS:
        mats[m + "-1"] = {"internalName": m, "class": "TerrainMaterial", "groundmodelName": m.upper(),
                          "baseColorBaseTex": "/x.png", "baseColorBaseTexSize": 2048, "baseColorDetailTexSize": 2.5,
                          "baseColorMacroTexSize": 40, "detailDistances": [0, 0, 70, 160]}
    json.dump(mats, open(os.path.join(lv, "art", "terrains", "main.materials.json"), "w"))
    nt = n // C
    json.dump({"version": 1, "zone": "test", "level": "ticino", "origin": [-7230.0, -4731.0], "square": 1.5, "z0": 150.0,
               "maxHeight": 3500.0, "block": B, "cell": C, "window": 2048, "basePx": P, "blocksPerSide": NB,
               "materials": MATS, "baseTextures": sorted(set(TEX.values())),
               "baseMaterials": [[m + "-1", m, t] for m, t in TEX.items()], "baseSizeUnit": "samples",
               "baseFlat": {m: [40 * i, 90, 60] for i, m in enumerate(MATS)}, "tiles": {}, "farRadius": 6,
               "far": [f"{x}_{y}" for y in range(nt) for x in range(nt)], "collisionRadius": 1, "colCells": [],
               "maxRadius": 5, "start": [1024, 1024]}, open(os.path.join(lv, "stream.json"), "w"))


# name, settings, sim environment, seconds, and what the output must hold (regex)
FAST, TELE = {"SPEED": "250"}, {"TELEPORT": "500,500,8,900,650,14,-5800,-3400,20"}
CASES = [
    ("window 1024 (the default)", {}, {}, 60, r"^terrain: 0 placements"),
    ("window 1024, base map as dds", {"stream": {"BASE_FORMAT": "dds"}}, {}, 60, None),
    ("window 1024, far tiles apart", {"stream": {"FAR_APART": 3}}, {}, 60, None),
    ("window 1024, far tiles apart, 250 km/h", {"stream": {"FAR_APART": 3}}, FAST, 40, None),
    ("window 1024, far tiles apart, teleports", {"stream": {"FAR_APART": 3}}, TELE, 26, None),
    ("window 512", {"level": {"window": 512}}, {}, 60, r"car at least 1[0-4]\d m"),
    ("window 512, 250 km/h", {"level": {"window": 512}}, FAST, 40, None),
    ("window 512, teleports", {"level": {"window": 512}}, TELE, 26, None),
    ("pieces 256", {"terMode": "pieces"}, {}, 90, r"driving \d+ frames.*physics block drawn in 0$"),
    ("pieces 256, 250 km/h", {"terMode": "pieces"}, FAST, 40, r"physics block drawn in 0$"),
    ("pieces 256, teleports", {"terMode": "pieces"}, TELE, 26, None),
    ("pieces 512", {"terMode": "pieces", "terPiece": 512}, {}, 60, r"physics block drawn in 0$"),
    ("pieces 128", {"terMode": "pieces", "terPiece": 128}, {}, 60, r"physics block drawn in 0$"),
    ("pieces 128, teleports", {"terMode": "pieces", "terPiece": 128}, TELE, 26, None),
    ("pieces 256, five in a frame", {"terMode": "pieces", "pieces": {"BATCH": 5}}, {"MAXDRAWN": "5"}, 60,
     r"physics block drawn in 0$"),
    ("pieces 256, five in a frame, teleports", {"terMode": "pieces", "pieces": {"BATCH": 5}}, dict(TELE, MAXDRAWN="5"), 26,
     None),
    # a missing piece counts as near from 720 m: every scroll draws the physics block again, and no hole
    ("pieces 256, the grid behind the car", {"terMode": "pieces", "pieces": {"NEAR_M": 720}}, FAST, 30,
     r"physics block drawn in [1-9]"),
    ("pieces 256 on a 512 window", {"terMode": "pieces", "level": {"window": 512}}, {}, 60, r"physics block drawn in 0$"),
    ("pieces 256, flat colours", {"terMode": "pieces", "pieces": {"BASE": "flat"}}, {}, 20, r" 4 material copies"),
    ("pieces 256, shared materials", {"terMode": "pieces", "pieces": {"BASE": "shared"}}, {}, 20, r" 0 material copies"),
    ("pieces 256, setRenderEnabled, last, made at the start",
     {"terMode": "pieces", "pieces": {"PHYS_HIDE": "render", "PHYS_ORDER": "last", "CREATE": "start"}}, {}, 20, None),
    ("piece of 300 samples: refused", {"terMode": "pieces", "terPiece": 300}, {}, 5, r"^terrain: 0 placements"),
]


def run(root, settings, env, seconds):
    e = dict(os.environ, SETTINGS=json.dumps(settings), CHECK="1", SIMCLOCK="1", DIAG="0", START="-3000,-1000",
             DIR="0.8,0.6")
    e.update(env)
    return subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), os.path.join(HERE, "sim_stream.lua"), root,
                           str(seconds)], capture_output=True, text=True, env=e)


def seams(root):
    """Two pieces side by side, their maps enlarged 4 and 2 times: the columns at the seam differ no more than the
    interpolation of one map does, and f = 1 gives the plain combined map."""
    code = """
package.path = %r .. '/mod/lua/ge/extensions/?.lua;' .. package.path
local t = require('ticino/terwin')
local cfg = { block = 1280, window = 256, basePx = 4, materials = { 'Grass', 'Asphalt', 'Concrete', 'Rock' },
  baseTextures = { 't_nat', 't_rock' }, baseFlat = { Asphalt = { 40, 90, 60 }, Concrete = { 80, 90, 60 } } }
local lk = { Grass = 't_nat', Rock = 't_rock' }
local d = %r .. '/levels/ticino/blocks/'
local nop = function() end
local function map(wx, wy, W, px)
  local c = setmetatable({ window = W }, { __index = cfg })
  local rows, n = t.baseAt(t.newCache(d .. 'terrain/', 9), t.newCache(d .. 'base/', 99), c, lk, wx, wy, px, nop)
  assert(#rows == n)
  local f = io.open(%r .. '/m_' .. wx .. '_' .. W .. '_' .. px .. '.rgb', 'wb'); f:write(table.concat(rows)); f:close()
end
map(1024, 1024, 256, 256); map(1280, 1024, 256, 256); map(1024, 1024, 512, 512); map(1024, 1024, 512, 128)
""" % (os.path.dirname(HERE), root, root)
    p = os.path.join(root, "seams.lua")
    open(p, "w").write(code)
    r = subprocess.run([sys.executable, os.path.join(HERE, "luajit.py"), p], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    rd = lambda n, s: np.fromfile(os.path.join(root, n), "u1").reshape(s, s, 3)
    a, b, two = rd("m_1024_256_256.rgb", 256), rd("m_1280_256_256.rgb", 256), rd("m_1024_512_512.rgb", 512)
    assert (np.hstack([a, b]) == two[256:]).all(), "two pieces are not cuts of one map"
    plain = rd("m_1024_512_128.rgb", 128)             # 4 samples a pixel: the map without enlarging
    d = np.abs(two.reshape(128, 4, 128, 4, 3).astype(float).mean((1, 3)) - plain)
    assert np.median(d) < 6, np.median(d)
    print("ok    base maps: neighbours meet")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", default="")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory() as root:
        make_level(root)
        seams(root)
        for name, settings, env, seconds, need in CASES:
            if a.k not in name:
                continue
            r = run(root, settings, env, seconds)
            ok = r.returncode == 0 and "TERRAIN OK" in r.stdout and (not need or re.search(need, r.stdout, re.M))
            left = os.listdir(os.path.join(root, "temp", "ticino"))
            for f in left:
                os.remove(os.path.join(root, "temp", "ticino", f))
            bad += not ok
            print("ok   " if ok else "FAILED", name)
            if a.v or not ok:
                print("   ", "\n    ".join((r.stdout + r.stderr[-1500:]).strip().splitlines()[-25:]))
    print("all ok" if not bad else f"{bad} FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
