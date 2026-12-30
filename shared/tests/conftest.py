"""A small made-up zone in the format of the published Ticino zips: 2 x 2 terrain blocks of 32 samples, 4 x 4 tiles of 24 m."""
import json
import os
import struct
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from shared import edits  # noqa: E402
from shared.grid import Grid  # noqa: E402
from shared.level import Level, compact  # noqa: E402

LAMP, OAK, BENCH, GRASS = 0, 1, 2, 3
CFG = {"origin_x": -10.0, "origin_y": 20.0, "square": 1.5, "block_samples": 32, "cell_samples": 16,
       "groups": {"props": {"radius": 2}, "buildings": {"radius": 6}, "roads": {"radius": 5}}}
PLAN = {"z0": 150.0, "maxHeight": 3500.0, "layers": ["Grass", "Asphalt", "Gravel"],
        "forestTypes": ["prop_italy_light_single", "tree_oak_large_a", "prop_clutter_city_bench_wood", "edge_tuft_a"],
        "zones": ["za", "zb"]}
ZONES = {"za": [0, 0, 2], "zb": [2, 0, 2]}
LIGHT = {"class": "SpotLight", "range": 40.0, "color": [1.0, 0.615, 0.344, 1.0], "castShadows": False, "nightLight": "1"}


def place(tile, dx, dy):
    return -10.0 + 24 * tile[0] + dx, 20.0 + 24 * tile[1] + dy


def lamp_at(x, y, z, yaw=0.0):
    a = np.radians(yaw)
    return ([LAMP, x, y, z, yaw, 1.0],
            dict(LIGHT, p=[round(x + 1.2 * float(np.cos(a)), 4), round(y + 1.2 * float(np.sin(a)), 4), round(z + 8.4, 4)],
                 q=[0.7071068, -0.0, -0.0, 0.7071068], g="props/street_lights", r=2))


def write_level(root, z=300.0):
    d = os.path.join(root, "levels", "ticino")
    trees, objs = {(i, j): [] for i in range(4) for j in range(4)}, {(i, j): [] for i in range(4) for j in range(4)}
    for t, dx, yaw in (((1, 1), 5.0, 90.0), ((2, 1), 6.0, 0.0)):
        row, light = lamp_at(*place(t, dx, 7.0), z, yaw)
        trees[t].append(row), objs[t].append(light)
    x, y = place((1, 1), 12.0, 12.0)
    trees[(1, 1)] += [[OAK, x, y, z, 1090.5, 1.2], [OAK, x, y, z + 1, 20.0, 1.0], [BENCH, x + 3, y, z, 0.0, 1.0, 4.0, -7.5]]
    trees[(1, 1)] += [[GRASS, x + 0.1 * i, y, z, 0.0, 1.0] for i in range(5)]
    x, y = place((0, 3), 3.0, 3.0)
    trees[(0, 3)].append([OAK, x, y, z, 45.0, 0.9])
    objs[(1, 1)].append({"class": "TSStatic", "shapeName": "/levels/ticino/z/za/art/shapes/buildings/bld_+01_+01.cdae",
                         "collisionType": "None", "p": [14.0, 44.0, 0.0], "g": "buildings", "r": 6, "v": 100})
    objs[(1, 1)].append({"class": "TSStatic", "shapeName": "/levels/italy/art/shapes/buildings/umbrella.DAE",
                         "collisionType": "None", "p": [20.1234, 50.0, 300.0], "q": [0.0, 0.0, -0.3826834, 0.9238795],
                         "g": "props/street_life", "r": 2, "v": 90})
    files = {"z/za/slice.json": b"{}", "z/za/art/shapes/buildings/bld_+01_+01.cdae": b"house"}
    for t in trees:
        files["tiles/t_%d_%d.trees.json" % t] = compact(trees[t])
        files["tiles/o_%d_%d.json" % t] = compact(objs[t])
    h = np.full((32, 32), 2809, "<u2") + np.arange(32, dtype="<u2")
    for i in range(2):
        for j in range(2):
            files[f"blocks/terrain/t_{i}_{j}.bin"] = h.astype("<u2").tobytes() + np.zeros((32, 32), "u1").tobytes()
    files["col/c_0_0.bin"] = b"TCC1" + struct.pack("<iH", 0, 0)
    for p, data in files.items():
        q = os.path.join(d, *p.split("/"))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, "wb") as f:
            f.write(data)
    return root


@pytest.fixture
def grid():
    return Grid(CFG, PLAN, ZONES)


@pytest.fixture
def root(tmp_path):
    return write_level(str(tmp_path / "map"))


@pytest.fixture
def level(root, grid):
    return Level(root, grid)


@pytest.fixture
def shared(tmp_path):
    d = tmp_path / "shared"
    (d / "edits").mkdir(parents=True)
    (d / "models").mkdir()
    return str(d)


@pytest.fixture
def make(grid):
    """make(before, after, target) -> an object edit; make.ground(gx, gy, before, after) -> a terrain edit."""
    n = [0]

    def stamp(e):
        n[0] += 1
        e["created"] = f"2027-01-01T10:00:{n[0]:02d}Z"
        edits.check(e, grid)
        return e

    def make(before, after, target, **kw):
        at = grid.tile_of(*(before or after)["p"][:2])
        return stamp(edits.new("za", at, "object", "michi", "v1", target=target, before=before, after=after, **kw))

    def ground(gx, gy, before, after, ch="height"):
        return stamp(edits.new("za", (int(gx[0]) // 16, int(gy[0]) // 16), "terrain", "michi", "v1",
                               terrain={ch: edits.runs(gx, gy, before, after)}))
    make.ground = ground
    return make


def box_glb(path, material="bld_plaster", size=(4.0, 3.0, 6.0)):
    """A box of size (glTF axes: x, y up, z) standing on y = 0, 12 triangles counter-clockwise from outside."""
    sx, sy, sz = size
    v = np.array([[x * sx, y * sy, z * sz] for x in (0, 1) for y in (0, 1) for z in (0, 1)], "<f4")
    t = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
                  [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], "<u2")
    blob = v.tobytes() + t.tobytes()
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}], "materials": [{"name": material}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
                       {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 96}, {"buffer": 0, "byteOffset": 96, "byteLength": 72}],
         "buffers": [{"byteLength": len(blob)}]}
    j = json.dumps(g).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(b"glTF" + struct.pack("<II", 2, 12 + 8 + len(j) + 8 + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j
                + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
