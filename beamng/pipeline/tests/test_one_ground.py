"""The steps of v3.6 on small levels made here: one_ground (the terrain in the place of the terrain skin), its paved edges,
road_humps, pavements, wall_tops and ground_colours."""
import json
import os
from types import SimpleNamespace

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


def level(tmp, ground, shapes, lay=None, mats=None, names=NAMES):
    """A level: ground(x, y) the terrain, shapes [(scene group, file under art/shapes, material, (P, T))], names of the layers."""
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
    write("theTerrain.terrain.json", json.dumps({"materials": names}))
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


def twist(root):
    H = terrain(root).heights(0, N, 0, N)
    return np.abs(H[:-1, :-1] - H[:-1, 1:] - H[1:, :-1] + H[1:, 1:])


def test_no_saw_along_an_edge_athwart_the_grid(tmp_path):
    def z(x, y):                                                   # flat, then 60 degrees down from a line at 27 degrees
        return 60 - np.clip((x - 80) * 0.894 + (y - 90) * 0.447, 0, 25) * 1.73
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_0", "mp_steep_bank",
            sheet(50, 130, 50, 130, lambda x, y: z(x, y) + 0.3, 0.5))
    root = level(tmp_path, z, [skin])
    was = twist(root)
    og.one_ground_step(root, workers=1)
    new, m = twist(root), slice(38, 82)
    assert was[m, m].max() > 1.1 and new[m, m].max() < 2 * og.SAW


def test_the_old_teeth_beside_a_road_get_lower(tmp_path):
    def z(x, y):                                                   # a step of 3 m athwart the grid
        return 30 + 3.0 * (x + 0.7 * y > 140)
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_0", "mp_steep_bank", sheet(20, 24, 20, 24, lambda x, y: 30.05 + 0 * x))
    road = ("roads/surfaces", "roads/road_a", "mp_road_asphalt", sheet(60, 68, 60, 100, lambda x, y: 30.1 + 0 * x))
    wall = ("walls", "walls/walls_a", "mp_wall_stone_top", sheet(84, 98, 62, 78, lambda x, y: 33.2 + 0 * x))
    root = level(tmp_path, z, [skin, road, wall])
    was, old = twist(root), terrain(root).heights(0, N, 0, N)
    og.one_ground_step(root, workers=1)
    new, now = twist(root), terrain(root).heights(0, N, 0, N)
    x, y = (np.arange(N - 1) + 0.5) * SQ, (np.arange(N - 1)[:, None] + 0.5) * SQ
    near = (x < 86) & (y > 92) & (y < 106)
    assert was[near].max() > 2.9 and new[near].max() < 2.0
    assert (now[74:, :] == old[74:, :])[:, :10].all() and (now[90:] == old[90:]).all()             # far from the road
    under = (x > 86) & (x < 96) & (y > 64) & (y < 76)
    assert was[under].max() > 2.9 and (new == was)[under].all()    # the step under the wall stays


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


def yard(tmp, slope_z):
    """A yard at 32 m (x 60..70) whose side towards x = 74 is a bank in the same mesh, over ground at slope_z(x, y): near,
    collision and far shapes, the last two without the bank's name; the bank ends in an upright side, as the road mesh
    makes them."""
    flat = sheet(60, 70, 40, 60, lambda x, y: 32 + 0 * x)
    bank = sheet(70, 74, 40, 60, lambda x, y: 32 - (x - 70) * 0.5)
    y = np.arange(40, 61.0)
    P = np.concatenate([np.c_[np.full(21, 74.0), y, np.full(21, z)] for z in (30.0, 29.5)])      # the side under its edge
    i = np.arange(20)
    side = P, np.concatenate([np.stack([i + 21, i + 1, i], 1)[:, ::-1], np.stack([i + 21, i + 22, i + 1], 1)[:, ::-1]])
    parts = [("mp_hard_asphalt", flat, (0, 0, 1)), ("mp_hard_bank", bank, (0.447, 0, 0.894)), ("mp_hard_asphalt", side, (1, 0, 0))]

    def shape(mats, name, **kw):
        P, T, M, N, k = [], [], [], [], 0
        for (mat, (p, t), n) in parts:
            P.append(p), T.append(t + k), M.append(np.full(len(t), mats.index(name(mat)))), N.append(np.tile(n, (len(p), 1)))
            k += len(p)
        P = np.concatenate(P)
        return cdae.encode_details([(70, dict(positions=P, tris=np.concatenate(T), tri_materials=np.concatenate(M), normals=np.concatenate(N),
                                              uvs=P[:, :2] / 4, colors=np.full((len(P), 4), 255, np.uint8)))], mats)
    root = level(tmp, slope_z, [("roads/surfaces", "roads/road_a", "mp_hard_asphalt", flat)])
    rows = []
    for file, mats, name in (("road_a", ["mp_hard_asphalt", "mp_hard_bank", "mp_unused"], lambda m: m),
                             ("road_a_col", ["mp_road_asphalt"], lambda m: "mp_road_asphalt"),
                             ("road_a_far", ["mp_far_blur"], lambda m: "mp_far_blur")):
        with open(os.path.join(root, LV, "art/shapes/roads", file + ".cdae"), "wb") as f:
            f.write(shape(mats, name))
        rows.append({"class": "TSStatic", "name": file, "shapeName": f"/{LV}/art/shapes/roads/{file}.cdae", "position": [0, 0, 0]})
    with open(os.path.join(root, LV, "main/MissionGroup/roads/surfaces/items.level.json"), "w") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows[1:]))
    os.makedirs(os.path.join(root, LV, "stream"))                  # the near shape is in a tile, as in a released level
    for file, o in (("t_0_0", [{"n": "road_a_far", "s": rows[0]["shapeName"], "p": [0, 0, 0]}]),
                    ("index", {"tiles": {"0_0": 1}, "objects": 1})):
        with open(os.path.join(root, LV, "stream", file + ".json"), "w") as f:
            json.dump(o, f)
    return root


def faces(root, file):
    """[(material, (k, 3, 3))] of a shape's finest detail, and its materials."""
    with open(os.path.join(root, LV, "art/shapes/roads", file + ".cdae"), "rb") as f:
        data = f.read()
    return [(m, V[T]) for m, V, T in ls.parts_of(data, "x.cdae")], [m["name"] for m in cdae.decode(data)["materials"]]


def test_the_banks_of_the_yards_go_from_every_shape(tmp_path):
    root = yard(tmp_path, lambda x, y: 29.3 + 0 * x)
    r = og.one_ground_step(root, workers=1)
    for file in ("road_a", "road_a_col", "road_a_far"):
        T, mats = faces(root, file)
        q = np.concatenate([t for _, t in T])
        n = ls.normals_of(q)
        assert "mp_hard_bank" not in mats and not ((np.abs(n[:, 2]) > 0.1) & (np.abs(n[:, 2]) < 0.99)).any(), file
        assert np.isclose(np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)[n[:, 2] > 0.9].sum() / 2, 200), file
        assert (q[:, :, 0] < 70.01).all(), file                    # the side at the foot of the bank went as well
        up = np.abs(n[:, 2]) < 0.1
        if file.endswith("_far"):
            assert not up.any()
            continue
        s = q[up]                                                  # the yard has a side of its own where the bank was
        assert np.allclose(s[:, :, 0], 70) and np.isclose(np.ptp(s[:, :, 1]), 20) and np.allclose(n[up], [1, 0, 0], atol=1e-6)
        g = terrain(root).at(s[:, :, 0].ravel(), s[:, :, 1].ravel()).reshape(s.shape[:2])
        low = s[:, :, 2] < 31.99
        assert np.isclose(s[:, :, 2].max(), 32) and (s[:, :, 2][low] < np.minimum(31.5, g[low] - og.FOOT) + 1e-3).all()
    ter = terrain(root)                                            # the ground is where the bank was
    x, y = (a.ravel() for a in np.meshgrid(np.arange(71, 73.6, 0.25), np.arange(43, 57, 0.5)))
    e = ter.at(x, y) - (32 - (x - 70) * 0.5)
    assert np.sqrt((e ** 2).mean()) < 0.25 and np.abs(e).max() < 0.6
    assert r["shapes"]["near"]["bank_faces"] > 0 and og.one_ground_step(root, workers=1) == {}


def test_a_wall_reaches_the_ground_that_went_down(tmp_path):
    """The lower edge of a side that hangs a little over the new ground goes into it, a bridge's does not."""
    y = np.arange(40, 61.0)
    def upright(x, z0, z1):
        P = np.concatenate([np.c_[np.full(21, x), y, np.full(21, z)] for z in (z0, z1)])
        i = np.arange(20)
        return P, np.concatenate([np.stack([i, i + 1, i + 21], 1), np.stack([i + 1, i + 22, i + 21], 1)])
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_0", "mp_steep_bank", sheet(20, 24, 20, 24, lambda x, y: 30.05 + 0 * x))
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [skin, ("walls", "walls/walls_a", "mp_wall", upright(60.0, 30.3, 32)),
                                                     ("walls", "walls/walls_b", "mp_wall", upright(80.0, 33, 35))])
    og.one_ground_step(root, workers=1)
    a, b = top(root, "walls/walls_a"), top(root, "walls/walls_b")
    assert np.isclose(a[:, 2].min(), 30 - og.FOOT, atol=0.01) and np.isclose(a[:, 2].max(), 32) and np.isclose(b[:, 2].min(), 33)


def test_holes_of_the_terrain_stay(tmp_path):
    g = np.arange(N) * SQ
    X, Y = np.meshgrid(g, g)
    lay = np.where((X > 58) & (X < 70), 2, 0)
    lay[(X > 56) & (X < 59) & (Y > 50) & (Y < 70)] = 255
    road = ("roads/surfaces", "roads/road_a", "mp_road_asphalt", sheet(60, 68, 10, 180, lambda x, y: 30.1 + 0 * x))
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_0", "mp_steep_bank", sheet(20, 24, 20, 24, lambda x, y: 30.05 + 0 * x))
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [road, skin], lay=lay)
    og.one_ground_step(root, workers=1)
    new = terrain(root).lay
    assert ((new == 255) == (lay == 255)).all()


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


def test_the_picture_of_a_ramp_that_lies_level_now():
    """Three faces: level with the picture of a wall (v goes with the height it had), upright with that of a floor, and good."""
    W = np.array([[4, 8, 2], [6, 8, 2], [4, 10, 2], [4, 8, 2], [6, 8, 2], [4, 8, 5], [0, 0, 2], [4, 0, 2], [0, 4, 2]], float)
    U = np.c_[W[:, 0] / 4 + 7, -W[:, 1] / 4 + 3]
    U[:3, 1] = [3.0, 3.0, 3.01]
    T = np.arange(9).reshape(3, 3)
    bad, new = pavements.picture_again(W, T, np.array([pavements.TOP] * 3), np.tile([0.0, 0, 1], (9, 1)), U)
    assert bad.tolist() == [True, True, False] and new.tri.tolist() == [0, 1] and np.allclose(new.P, W[:6])
    assert np.allclose(new.U[:3], np.c_[W[:3, 0] / 4 + 7, -W[:3, 1] / 4 + 3])
    assert np.allclose(new.U[3:], np.c_[W[3:6, 0] / 4 + 7, -W[3:6, 2] / 4 + 3]) and np.allclose(np.abs(new.N[3:]), [0, 1, 0])
    assert pavements.picture_again(W[6:], T[:1], np.array([pavements.TOP]), np.zeros((3, 3)), U[6:]) is None


def test_the_material_names_of_a_ticino_zone(tmp_path):
    """zone_names ends the names of a zone's own materials in a hash: the steps look for the names without it."""
    import bng
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [
        ("walls", "walls/rwalls_a", "mp_wall_stone_top__0a1b2c3d", sheet(10, 14, 10, 14, lambda x, y: 31 + 0 * x))])
    L = ls.LevelShapes(bng.LevelFiles(root), LV)
    assert L.materials(L.shapes[0]) == ["mp_wall_stone_top"] and [m for m, _ in L.tris(L.shapes[0])] == ["mp_wall_stone_top"]
    assert ls.plain("mp_far_asphalt") == "mp_far_asphalt"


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


def test_a_material_of_the_skin_that_a_tunnel_uses_stays(tmp_path):
    import bng, one_ground
    skin = ("level_objects/terrain_skin", "terrain_skin/skin_a", "mp_steep_bank", sheet(10, 14, 10, 14, lambda x, y: 31 + 0 * x))
    tube = ("tunnels", "tunnels/tunnel_a", "mp_steep_bank", sheet(30, 34, 10, 14, lambda x, y: 31 + 0 * x))
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [skin, tube])
    d = os.path.join(root, LV, "art/shapes/terrain_skin")
    mats = {k: {"Stages": [{"baseColorMap": f"/{LV}/art/shapes/terrain_skin/{k}.png"}]} for k in ("mp_steep_bank", "mp_fringe")}
    with open(os.path.join(d, "terrain_skin.materials.json"), "w") as f:
        json.dump(mats, f)
    for k in mats:
        with open(os.path.join(d, k + ".png"), "wb") as f:
            f.write(b"x")

    class G:
        zi, lv = bng.LevelFiles(root), LV
        shapes = ls.LevelShapes(zi, LV)
    out = {}
    one_ground.drop_skin(G, out)
    ls.write_files(G.zi, out)
    assert sorted(os.listdir(d)) == ["mp_steep_bank.png", "terrain_skin.materials.json"]
    with open(os.path.join(d, "terrain_skin.materials.json")) as f:
        assert list(json.load(f)) == ["mp_steep_bank"]


def test_a_zone_keeps_the_bank_material_for_the_tunnels_built_later(tmp_path, monkeypatch):
    """ti_m3_9, 2026-12-24: a whole finish makes the tunnels after one_ground, 31 shapes had no material."""
    import types

    import bng
    d = tmp_path / LV / "art/shapes/terrain_skin"
    d.mkdir(parents=True)
    (d / "terrain_skin.materials.json").write_text(json.dumps({"mp_steep_bank": {}, "mp_fringe": {}}))
    monkeypatch.setattr(og, "ZONE", {"name": "ti_x"})
    zi = bng.LevelFiles(str(tmp_path))
    out = {}
    og.drop_skin(types.SimpleNamespace(zi=zi, lv=LV, shapes=types.SimpleNamespace(tiles=[])), out)
    assert list(json.loads(out[f"{LV}/art/shapes/terrain_skin/terrain_skin.materials.json"])) == ["mp_steep_bank"]


def test_a_shape_that_was_all_bank_goes_with_its_object(tmp_path):
    import bng
    P, T = sheet(0, 10, 0, 10, lambda x, y: 30 + 0 * x)
    root = level(tmp_path, lambda x, y: 30 + 0 * x, [("roads/surfaces", f, "mp_road_asphalt", (P, T)) for f in ("road_a", "road_b")])
    zi = bng.LevelFiles(root)
    shp, items = f"{LV}/art/shapes/road_a.cdae", f"{LV}/main/MissionGroup/roads/surfaces/items.level.json"
    out = {shp: b"", "x/keep.json": b""}
    og.drop_emptied(SimpleNamespace(zi=zi, lv=LV), out)
    assert out[shp] is None and out["x/keep.json"] == b""
    assert [json.loads(r)["name"] for r in out[items].decode().splitlines()] == ["road_b"]
