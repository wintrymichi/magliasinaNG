"""The steps of v3.6 on small levels made here: one_ground (the terrain in the place of the terrain skin), its paved edges,
road_humps, pavements, wall_tops and ground_colours."""
import json
import os

import numpy as np
from scipy.spatial import cKDTree

import cdae
import ground_colours
import level_shapes as ls
import one_ground as og
import pavements
import road_humps
import wall_tops
from config import LEVEL_NAME

LV = f"levels/{LEVEL_NAME}"
N, SQ, MAXH = 128, 1.5, 100.0
NAMES = ["Grass", "GrassVerge", "Asphalt"]


def sheet(x0, x1, y0, y1, z, step=1.0):
    """A grid of faces over x0..x1, y0..y1 with the heights z(x, y), normals up: (P, T)."""
    x, y = (np.linspace(a, b, int(round((b - a) / step)) + 1) for a, b in ((x0, x1), (y0, y1)))
    X, Y = np.meshgrid(x, y)
    P = np.stack([X, Y, np.broadcast_to(z(X, Y), X.shape)], -1).reshape(-1, 3).astype(float)
    i = np.arange(X.size).reshape(X.shape)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
    return P, np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, c], 1)])


def level(tmp, ground, shapes, lay=None, mats=None):
    """A level: ground(x, y) the terrain, shapes [(scene group, file under art/shapes, material, (P, T))]."""
    root = os.path.join(str(tmp), LV)
    mg = os.path.join(root, "main", "MissionGroup")

    def write(name, data):
        p = os.path.join(root, name) if not os.path.isabs(name) else name
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())
    write(os.path.join(mg, "level_objects/terrain/items.level.json"), json.dumps(
        {"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": MAXH, "squareSize": SQ}) + "\n")
    g = np.arange(N) * SQ
    X, Y = np.meshgrid(g, g)
    q = np.rint(np.broadcast_to(ground(X, Y), X.shape) / MAXH * 65535).astype("<u2")
    lay = np.zeros((N, N), np.uint8) if lay is None else lay
    write("theTerrain.ter", b"\x09" + np.array([N], "<u4").tobytes() + q.tobytes() + lay.astype(np.uint8).tobytes())
    write("theTerrain.terrain.json", json.dumps({"materials": NAMES}))
    write("art/terrains/main.materials.json", json.dumps(mats or {}))
    rows = {}
    for group, file, mat, (P, T) in shapes:
        d = dict(positions=P, tris=T, tri_materials=np.zeros(len(T), int), normals=np.tile([0.0, 0, 1], (len(P), 1)),
                 uvs=P[:, :2] / 4, colors=np.full((len(P), 4), 255, np.uint8))
        write(f"art/shapes/{file}.cdae", cdae.encode_details([(70, d)], [mat]))
        rows.setdefault(group, []).append({"class": "TSStatic", "name": os.path.basename(file),
                                           "shapeName": f"/{LV}/art/shapes/{file}.cdae", "position": [0, 0, 0]})
    for group, r in rows.items():
        write(os.path.join(mg, group, "items.level.json"), "".join(json.dumps(o) + "\n" for o in r))
    return str(tmp)


def terrain(root):
    import bng
    return ls.Terrain(bng.LevelFiles(root), LV)


def top(root, file):
    """The vertices of a shape."""
    with open(os.path.join(root, LV, "art", "shapes", file + ".cdae"), "rb") as f:
        return cdae.mesh_arrays(cdae.finest_meshes(cdae.decode(f.read()))[0])["verts"].astype(float)


def slope(x, y):
    return 30 + np.clip(x - 90, 0, 40) * 0.8


def test_the_terrain_takes_the_place_of_the_skin(tmp_path):
    skin = [("level_objects/terrain_skin", f"terrain_skin/skin_{i}", "mp_steep_bank",
             sheet(92, 124, a, b, lambda x, y: slope(x, y) + 0.4)) for i, (a, b) in enumerate(((40, 89), (90.4, 140)))]
    road = ("roads/surfaces", "roads/road_a", "mp_road_asphalt", sheet(80, 88, 10, 180, lambda x, y: 30.1 + 0 * x))
    root = level(tmp_path, slope, skin + [road])
    was = terrain(root).heights(0, N, 0, N)
    r = og.one_ground_step(root, workers=1)
    t = terrain(root)
    now = t.heights(0, N, 0, N)
    g = np.arange(N) * SQ
    X, Y = np.meshgrid(g, g)
    inside = (X > 95) & (X < 121) & (Y > 43) & (Y < 137)           # with the joint between the two tiles
    assert np.abs(now - was - 0.4)[inside].max() < 0.06 and r["rms_m"] < 0.05
    far = (X < 78) | (X > 128) | (Y < 36) | (Y > 144)
    assert (now == was)[far].all()
    assert (now < 30.1 - 0.02)[(X > 81) & (X < 87) & (Y > 12) & (Y < 178)].all()
    left = [f for d, _, fs in os.walk(os.path.join(root, LV)) for f in fs if "skin" in os.path.join(d, f)]
    assert not left                                                # the files and the scene group are gone
    assert og.one_ground_step(root, workers=1) == {}


def test_paved_edges_become_ground_and_a_square_stays(tmp_path):
    g = np.arange(N) * SQ
    X, Y = np.meshgrid(g, g)
    lay = np.where((X > 58) & (X < 70) | (X > 120) & (Y > 60) & (Y < 100), 2, 0)
    road = ("roads/surfaces", "roads/road_a", "mp_road_asphalt", sheet(60, 68, 10, 180, lambda x, y: 30.1 + 0 * x))
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_0", "mp_steep_bank", sheet(20, 24, 20, 24, lambda x, y: 30.05 + 0 * x))
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [road, skin], lay=lay)
    og.one_ground_step(root, workers=1)
    new = terrain(root).lay
    road_part = (Y > 20) & (Y < 170)
    assert (new[(X >= 58) & (X <= 60) & road_part] == 1).all() and (new[(X >= 68) & (X < 70) & road_part] == 1).all()
    assert (new[(X > 62) & (X < 66) & road_part] == 2).all()
    assert (new[(X > 124) & (Y > 64) & (Y < 96)] == 2).all()       # nothing over it: a square of its own


def test_one_vertex_out_of_the_road(tmp_path):
    def z(x, y):
        return 30.2 + np.where(y > 60, (y - 60) * 0.12, 0)          # the road really bends at y = 60
    P, T = sheet(40, 47, 20, 100, z)
    up = np.flatnonzero((P[:, 0] == 47) & (P[:, 1] == 40))
    bad = P.copy()
    bad[up, 2] += 0.4
    root = level(tmp_path, lambda x, y: 29 + 0 * x, [("roads/surfaces", "roads/road_a", "mp_road_asphalt", (bad, T))])
    r = road_humps.road_humps_step(root)
    V = top(root, "roads/road_a")
    _, i = cKDTree(P[:, :2]).query(V[:, :2])
    assert r["moved"] == 1 and np.abs(V[:, 2] - P[i, 2]).max() < 0.01




def test_a_pavement_that_climbs_away_from_its_road(tmp_path):
    road = sheet(40, 47, 20, 100, lambda x, y: 30 + 0 * x)
    P, T = sheet(47, 49, 20, 100, lambda x, y: 30.12 + np.where((y > 50) & (y < 70), (x - 47) * 0.9, 0))
    root = level(tmp_path, lambda x, y: 28 + 0 * x, [("roads/surfaces", "roads/road_a", "mp_road_asphalt", road),
                                                     ("roads/sidewalks", "roads/sidewalks/sidewalks_a", "mp_sidewalk", (P, T))])
    r = pavements.pavements_step(root)
    V = top(root, "roads/sidewalks/sidewalks_a")
    assert r["steep_before"] > 30 and r["steep_after"] == 0
    assert np.abs(V[:, 2] - 30.12).max() < 0.01
    assert np.allclose(top(root, "roads/road_a")[:, 2], 30, atol=1e-3)


def test_straight_tops():
    s = np.arange(0, 60, 0.5)
    line = np.interp(s, [0, 30, 59.5], [2.0, 3.0, 2.4])
    wavy = line + 0.35 * np.sin(s / 2)
    wavy[[0, -1]] = line[[0, -1]]
    z = wall_tops.straight_top(s, wavy)
    bends = np.abs(np.diff(z, 2)) > 1e-6
    assert z[0] == wavy[0] and np.isclose(z[-1], wavy[-1]) and bends.sum() <= 10 and np.abs(z - line).max() < 0.5
    assert np.allclose(wall_tops.straight_top(s, line * 0 + 2), 2)


def test_texture_sizes_count_squares(tmp_path):
    m = {"class": "TerrainMaterial", "internalName": "Grass", "baseColorBaseTex": "x.png"}
    mats = {"a": dict(m, **{k: N * SQ for k in ground_colours.SIZES}), "b": dict(m, internalName="Asphalt", baseColorBaseTexSize=256)}
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [], mats=mats)
    ground_colours.ground_colours_step(root)
    with open(os.path.join(root, LV, "art/terrains/main.materials.json")) as f:
        new = json.load(f)
    assert all(new["a"][k] == N for k in ground_colours.SIZES) and new["b"]["baseColorBaseTexSize"] == 256
