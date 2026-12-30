"""A small made-up zone in the exported package format (godot/FORMAT.md), so that the game can be built and tested
without the map: hills, a closed 6 m road, houses, lamps, trees and collision cells.

    python make_synth.py <out folder> [--tile CX CY] [--zone NAME] [--n 5]

--tile is the south-west tile. The ground depends only on the position inside the zone, so the same zone made at
Magliaso and at Airolo differs in nothing but its distance from the origin: that is what the precision test needs.
"""
import argparse
import hashlib
import json
import math
import os
import struct

import numpy as np
from PIL import Image

TILE, SQ, N = 384.0, 1.5, 256
ORIGIN = (-7230.0, -4731.0)
Z0, MAXH = 150.0, 3500.0
GROUND = ["default", "ASPHALT", "GRASS", "GRAVEL", "CONCRETE"]
ROAD_HALF, SHOULDER = 3.0, 9.0


def base_height(x, y):
    return (420 + 24 * np.sin(x / 310.0) * np.cos(y / 270.0) + 9 * np.sin(x / 97.0 + 1.3) * np.sin(y / 83.0)
            + 0.7 * np.sin(x / 17.0) * np.sin(y / 19.0))


class Road:
    """A closed loop round the middle of the zone, a point about every metre."""

    def __init__(self, size):
        t = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
        r = size * (0.33 + 0.05 * np.sin(3 * t) + 0.025 * np.sin(7 * t))
        self.p = np.stack([size / 2 + r * np.cos(t), size / 2 + r * np.sin(t)], 1)
        z = base_height(self.p[:, 0], self.p[:, 1])
        k = np.exp(-0.5 * (np.arange(-120, 121) / 40.0) ** 2)
        self.z = np.convolve(np.concatenate([z[-120:], z, z[:120]]), k / k.sum(), "valid")
        d = np.roll(self.p, -1, 0) - np.roll(self.p, 1, 0)
        self.t = d / np.linalg.norm(d, axis=1, keepdims=True)
        self.left = np.stack([-self.t[:, 1], self.t[:, 0]], 1)
        step = np.linalg.norm(np.roll(self.p, -1, 0) - self.p, axis=1)
        self.s = np.concatenate([[0], np.cumsum(step)])

    def nearest(self, x, y):
        """Distance to the road and its height there, for flat arrays."""
        dist, z = np.empty(len(x)), np.empty(len(x))
        for a in range(0, len(x), 20000):
            q = np.stack([x[a:a + 20000], y[a:a + 20000]], 1)
            d = ((q[:, None, :] - self.p[None, ::4, :]) ** 2).sum(2)
            i = d.argmin(1)
            dist[a:a + 20000] = np.sqrt(d[np.arange(len(q)), i])
            z[a:a + 20000] = self.z[::4][i]
        return dist, z


def ground(road, x, y):
    """Height of the ground: the hills, brought to 5 cm under the road beside it."""
    shape = x.shape
    x, y = x.ravel(), y.ravel()
    d, rz = road.nearest(x, y)
    k = np.clip((d - ROAD_HALF - 1.5) / SHOULDER, 0, 1)
    k = k * k * (3 - 2 * k)
    return ((rz - 0.05) * (1 - k) + base_height(x, y) * k).reshape(shape), d.reshape(shape)


def tdm(lods, colour=None):
    """lods: [(end_m, [(material, pos, normal, uv, index)])], in Godot axes, clockwise from outside."""
    head, data = {"lods": []}, b""
    for end, surfaces in lods:
        out = []
        for mat, pos, nrm, uv, idx in surfaces:
            s = {"material": mat, "verts": len(pos), "indices": int(np.size(idx)), "uv2": None}
            for key, arr, ty in (("pos", pos, "<f4"), ("normal", nrm, "<f4"), ("uv", uv, "<f4"), ("color", colour, "u1"), ("index", idx, "<u4")):
                if arr is None:
                    s[key] = None
                    continue
                s[key] = len(data)
                data += np.ascontiguousarray(arr, ty).tobytes()
            out.append(s)
        head["lods"].append({"end_m": end, "surfaces": out})
    h = json.dumps(head).encode()
    h += b" " * (-len(h) % 4)
    return b"TDM1" + struct.pack("<I", len(h)) + h + data


def quads(corners):
    """Flat shaded quads (n, 4, 3), each clockwise from outside -> pos, normal, uv in metres, index."""
    c = np.asarray(corners, float)
    nrm = np.cross(c[:, 2] - c[:, 0], c[:, 1] - c[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    w = np.linalg.norm(c[:, 1] - c[:, 0], axis=1)
    h = np.linalg.norm(c[:, 2] - c[:, 1], axis=1)
    uv = np.zeros((len(c), 4, 2))
    uv[:, 1, 0] = uv[:, 2, 0] = w
    uv[:, 0, 1] = uv[:, 1, 1] = h
    idx = (np.arange(len(c))[:, None] * 4 + np.array([0, 2, 1, 0, 3, 2])[None])
    # corners come anticlockwise (left bottom, right bottom, right top, left top): the index turns them
    return c.reshape(-1, 3), np.repeat(-nrm, 4, 0), uv.reshape(-1, 2), idx


def box(x0, x1, y0, y1, z0, z1):
    a, b, c, d = (x0, z1), (x1, z1), (x1, z0), (x0, z0)      # anticlockwise from above
    out = [[(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])]
           for p, q in ((a, b), (b, c), (c, d), (d, a))]
    out.append([(p[0], y1, p[1]) for p in (a, b, c, d)])
    return out


def gable(x0, x1, y0, y1, z0, z1):
    m = (z0 + z1) / 2
    slopes = [[(x0, y0, z1), (x1, y0, z1), (x1, y1, m), (x0, y1, m)],
              [(x1, y0, z0), (x0, y0, z0), (x0, y1, m), (x1, y1, m)]]
    ends = [[(x1, y0, z1), (x1, y0, z0), (x1, y1, m), (x1, y1, m)],
            [(x0, y0, z0), (x0, y0, z1), (x0, y1, m), (x0, y1, m)]]
    return slopes, ends


def noise_png(path, rgb, amp, seed, size=512, lines=None):
    rng = np.random.default_rng(seed)
    a = np.zeros((size, size))
    for o in range(1, 9):
        f = 2 ** o
        g = rng.normal(size=(f, f))
        t = np.arange(size) * f / size
        i, u = t.astype(int), t % 1
        u = u * u * (3 - 2 * u)
        gx = g[:, i % f] * (1 - u) + g[:, (i + 1) % f] * u
        a += (gx[i % f] * (1 - u)[:, None] + gx[(i + 1) % f] * u[:, None]) / o ** 0.6
    img = np.clip(np.array(rgb)[None, None] * (1 + amp * a[..., None] / a.std()), 0, 255)
    if lines is not None:
        lines(img)
    Image.fromarray(img.astype(np.uint8)).save(path)


def collision_cells(tris_by_type, col_dir):
    """TCC1 cells of 64 m (beamng/ticino/collision.py): BeamNG axes, metres from the zone grid's origin."""
    cells = {}
    for gt, tris in tris_by_type.items():
        for t in tris:
            c = t.mean(0)
            cells.setdefault((int(c[0] // 64), int(c[1] // 64)), {}).setdefault(gt, []).append(t)
    for (i, j), by in cells.items():
        pieces, zmin = [], min(t[:, 2].min() for ts in by.values() for t in ts)
        z0 = int(math.floor(zmin * 100))
        for gt, ts in by.items():
            for a in range(0, len(ts), 1200):
                v = np.concatenate(ts[a:a + 1200]) * 100 - [i * 6400, j * 6400, z0] + [16384, 16384, 0]
                v, inv = np.unique(np.round(v).astype(int), axis=0, return_inverse=True)
                inv = np.asarray(inv).ravel()
                assert v.min() >= 0 and v.max() < 65536
                pieces.append(struct.pack("<BHH", gt, len(v), len(inv) // 3) + v.astype("<u2").tobytes()
                              + inv.astype("<u2").tobytes())
        with open(os.path.join(col_dir, f"c_{i}_{j}.bin"), "wb") as f:
            f.write(b"TCC1" + struct.pack("<iH", z0, len(pieces)) + b"".join(pieces))
    return len(cells)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--tile", nargs=2, type=int, default=[60, 60])
    ap.add_argument("--zone", default="synth")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--far", action="store_true", help="add a far view")
    a = ap.parse_args()
    out = os.path.join(a.out, a.zone)
    for d in ("terrain", "tiles", "mesh", "col", "textures"):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    cx0, cy0 = a.tile
    size = a.n * TILE
    road = Road(size)

    def write(rel, data):
        with open(os.path.join(out, rel), "wb") as f:
            f.write(data)

    # terrain: layer 0 grass, 1 forest floor, 2 gravel beside the road
    trees = []
    rng = np.random.default_rng(4)
    for ty in range(a.n):
        for tx in range(a.n):
            g = np.arange(N + 1) * SQ
            X, Y = np.meshgrid(tx * TILE + g, ty * TILE + g)
            h, d = ground(road, X, Y)
            u = np.round((h - Z0) / MAXH * 65535).astype("<u2")
            wood = np.sin(X / 140.0) + np.cos(Y / 120.0) > 0.7
            lay = np.where(d < 4.5, 2, np.where(wood & (d > 14), 1, 0))[:N, :N].astype(np.uint8)
            write(f"terrain/{cx0 + tx}_{cy0 + ty}.bin", u.tobytes() + lay.tobytes())
            r = rng.integers(0, N, (2200, 2))
            r = r[lay[r[:, 1], r[:, 0]] == 1]
            trees.append((tx, ty, [(c * SQ, h[q, c], -q * SQ) for c, q in r]))

    # road: one mesh a tile, from the segments that start there
    objects = {(tx, ty): [] for tx in range(a.n) for ty in range(a.n)}
    col = {1: [], 4: []}
    n = len(road.p)
    nz = road.z
    across = np.array([-1, -0.5, 0, 0.5, 1.0]) * ROAD_HALF
    pts = road.p[:, None, :] + road.left[:, None, :] * across[None, :, None]
    tile_of = (road.p // TILE).astype(int)
    for (tx, ty) in objects:
        seg = np.nonzero((tile_of[:, 0] == tx) & (tile_of[:, 1] == ty))[0]
        if not len(seg):
            continue
        P, U, I = [], [], []
        for i in seg:
            k = (i + 1) % n
            b = len(P)
            for row, s in ((i, road.s[i]), (k, road.s[i + 1])):
                for q in range(5):
                    P.append((pts[row, q, 0] - tx * TILE, nz[row], -(pts[row, q, 1] - ty * TILE)))
                    U.append((0.5 - across[q] / 6.0, -s / 6.0))
            for q in range(4):      # q goes to the left of the way, the next row is ahead
                I += [b + q, b + q + 5, b + q + 6, b + q, b + q + 6, b + q + 1]
        P, U = np.array(P), np.array(U)
        I = np.array(I).reshape(-1, 3)
        nr = np.cross(P[I[:, 2]] - P[I[:, 0]], P[I[:, 1]] - P[I[:, 0]])
        if nr[:, 1].mean() < 0:
            I = I[:, ::-1]
        N3 = np.tile([0.0, 1.0, 0.0], (len(P), 1))
        c = np.array([192.0, 0.0, -192.0])
        write(f"mesh/road_{tx}_{ty}.tdm", tdm([(0, [("asphalt", P - c, N3, U, I)])]))
        objects[tx, ty].append({"id": f"road/{tx}_{ty}", "mesh": f"road_{tx}_{ty}", "p": c.tolist(),
                                "group": "roads", "radius": 5})
        W = np.stack([P[:, 0] + tx * TILE, -P[:, 2] + ty * TILE, P[:, 1]], 1)
        col[1] += list(W[I])

    # one house, placed often, with a coarser level
    sl, en = gable(-6.6, 6.6, 6, 9.2, -5.1, 5.1)
    walls = quads(box(-6, 6, -2, 6, -4.5, 4.5) + en)
    roof = quads(sl)
    windows = quads([[(x, y, 4.53), (x + 1.2, y, 4.53), (x + 1.2, y + 1.5, 4.53), (x, y + 1.5, 4.53)]
                     for x in (-4.5, -0.6, 3.3) for y in (0.9, 3.8)])
    write("mesh/house.tdm", tdm([(250, [("plaster", *walls), ("tiles", *roof), ("glass", *windows)]),
                                 (0, [("plaster", *walls), ("tiles", *roof)])]))
    pole = quads(box(-0.06, 0.06, 0, 6, -0.06, 0.06) + box(-0.1, 0.1, 5.9, 6.05, -1.4, 0.1))
    write("mesh/lamp.tdm", tdm([(300, [("metal", *pole)])]))
    k = 0
    lamps = {}
    for i in range(60, n, 128):
        side = 1 if (i // 128) % 2 else -1
        x, y = road.p[i] + road.left[i] * side * 15
        f = -road.left[i] * side                 # the front (Godot +z) looks at the road
        yaw = math.atan2(f[0], -f[1])
        t = (int(x // TILE), int(y // TILE))
        z = float(ground(road, np.array([x]), np.array([y]))[0][0])
        q = [0, math.sin(yaw / 2), 0, math.cos(yaw / 2)]
        objects[t].append({"id": f"house/{k}", "mesh": "house", "p": [x - t[0] * TILE, z, -(y - t[1] * TILE)],
                           "q": q, "group": "buildings", "radius": 6, "editable": True})
        cs, sn = math.cos(yaw), math.sin(yaw)
        P = walls[0]
        G = np.stack([P[:, 0] * cs + P[:, 2] * sn + x, y - (-P[:, 0] * sn + P[:, 2] * cs), P[:, 1] + z], 1)
        col[4] += list(G[np.asarray(walls[3]).reshape(-1, 3)])
        lx, ly = road.p[i + 30] - road.left[i + 30] * side * 4.2
        lt = (int(lx // TILE), int(ly // TILE))
        ln = (road.left[i + 30] * side)
        lyaw = math.atan2(-ln[0], ln[1])
        lamps.setdefault(lt, []).append((f"lamp/{k}", [lx - lt[0] * TILE, float(nz[i + 30]) - 0.05,
                                                       -(ly - lt[1] * TILE), 0, math.sin(lyaw / 2), 0,
                                                       math.cos(lyaw / 2), 1]))
        k += 1

    # a tree: a trunk and three cones
    def cone(r, y0, y1, s=9):
        t = np.arange(s + 1) / s * 2 * np.pi
        return [[(r * math.cos(t[i]), y0, -r * math.sin(t[i])), (r * math.cos(t[i + 1]), y0, -r * math.sin(t[i + 1])),
                 (0, y1, 0), (0, y1, 0)] for i in range(s)]
    trunk = quads(cone(0.25, -0.5, 9))
    leaf = quads(cone(2.6, 1.8, 6) + cone(2.0, 4.2, 8.4) + cone(1.3, 6.6, 11))
    far = quads(cone(2.4, 1.5, 11, 5))
    write("mesh/fir.tdm", tdm([(120, [("bark", *trunk), ("needles", *leaf)]), (0, [("needles", *far)])]))

    for (tx, ty), objs in objects.items():
        inst = []
        pos = next(t[2] for t in trees if t[:2] == (tx, ty))
        if pos:
            r = np.random.default_rng(tx * 100 + ty)
            xf = [[round(p[0], 3), round(float(p[1]), 3), round(p[2], 3), 0, round(math.sin(w / 2), 5), 0,
                   round(math.cos(w / 2), 5), round(s, 3)]
                  for p, w, s in zip(pos, r.uniform(0, 6.28, len(pos)), r.uniform(0.8, 1.7, len(pos)))]
            inst.append({"mesh": "fir", "group": "forest", "radius": 4,
                         "ids": [f"fir/{tx}_{ty}_{i}" for i in range(len(xf))], "xf": xf})
        if (tx, ty) in lamps:
            inst.append({"mesh": "lamp", "group": "props", "radius": 2, "ids": [m[0] for m in lamps[tx, ty]],
                         "xf": [m[1] for m in lamps[tx, ty]]})
        write(f"tiles/{cx0 + tx}_{cy0 + ty}.json", json.dumps({"objects": objs, "instances": inst}).encode())

    off = np.array([cx0 * TILE, cy0 * TILE, 0])
    cells = collision_cells({g: [t + off for t in ts] for g, ts in col.items()}, os.path.join(out, "col"))

    tex = os.path.join(out, "textures")

    def road_lines(img):
        s = img.shape[1]
        img[: s // 2, s // 2 - 5: s // 2 + 5] = 215
        img[:, 14:24] = img[:, -24:-14] = 215
    noise_png(f"{tex}/grass.png", (92, 112, 58), 0.10, 1)
    noise_png(f"{tex}/forest.png", (84, 70, 50), 0.14, 2)
    noise_png(f"{tex}/gravel.png", (138, 130, 118), 0.12, 3)
    noise_png(f"{tex}/asphalt.png", (92, 92, 94), 0.05, 5, lines=road_lines)
    noise_png(f"{tex}/plaster.png", (222, 208, 180), 0.03, 6)
    noise_png(f"{tex}/tiles.png", (150, 84, 62), 0.10, 7)

    def mat(**k):
        return {"color": [1, 1, 1, 1], "albedo": None, "normal": None, "orm": None, "roughness": 0.9, "metallic": 0.0,
                "alpha": "opaque", "cutoff": 0.5, "two_sided": False, "vertex_color": False, "uv_scale": [1, 1],
                "world_m": None, "decal_order": 0, "ground": None, "licence": "CC0", "source": "make_synth.py", **k}
    mats = {
        "ter_grass": mat(albedo="textures/grass.png", world_m=6, ground="GRASS"),
        "ter_forest": mat(albedo="textures/forest.png", world_m=6, ground="GRASS"),
        "ter_gravel": mat(albedo="textures/gravel.png", world_m=4, ground="GRAVEL"),
        "asphalt": mat(albedo="textures/asphalt.png", ground="ASPHALT"),
        "plaster": mat(albedo="textures/plaster.png", uv_scale=[0.25, 0.25]),
        "tiles": mat(albedo="textures/tiles.png", uv_scale=[0.3, 0.3]),
        "glass": mat(color=[0.12, 0.16, 0.2, 1], roughness=0.12),
        "metal": mat(color=[0.45, 0.47, 0.48, 1], roughness=0.5, metallic=0.7),
        "bark": mat(color=[0.3, 0.22, 0.16, 1]),
        "needles": mat(color=[0.16, 0.27, 0.13, 1], two_sided=True),
    }
    write("materials.json", json.dumps(mats, indent=1).encode())

    # the far view of 64 x 64 tiles round the zone: the same hills, higher away from it, and boxes for woods and houses
    far = {}
    if a.far:
        mats["far"] = mat(vertex_color=True)
        write("materials.json", json.dumps(mats, indent=1).encode())
        far = {"ground": {}, "trees": {}, "houses": {}}
        lo = [(cx0 + a.n // 2 - 32) // 8 * 8, (cy0 + a.n // 2 - 32) // 8 * 8]
        for level in (0, 2, 3):
            f = 2 ** level
            for q in range(64 // f):
                for p in range(64 // f):
                    c = (lo[0] // f + p, lo[1] // f + q)
                    g = np.linspace(0, f * TILE, 17)
                    gx, gy = np.meshgrid(g, g)
                    X, Y = gx + (c[0] * f - cx0) * TILE, gy + (c[1] * f - cy0) * TILE
                    away = np.maximum(np.maximum(-X, X - size), np.maximum(np.maximum(-Y, Y - size), 0))
                    H = base_height(X, Y) + away * 0.12 - (4 if level == 0 else 12)
                    P = np.stack([gx.ravel(), H.ravel(), -gy.ravel()], 1)
                    b = (np.arange(16)[:, None] * 17 + np.arange(16)[None]).ravel()[:, None]
                    I = (b + np.array([0, 17, 1, 1, 17, 18])[None]).reshape(-1)
                    colour = {0: (110, 130, 70, 255), 2: (150, 130, 70, 255), 3: (150, 90, 70, 255)}[level]
                    up = np.tile([0.0, 1, 0], (len(P), 1))
                    for kind, dy, col8 in (("ground", 0, colour), ("trees", 9, (40, 70, 35, 255)),
                                           ("houses", 14, (200, 190, 180, 255))):
                        if kind != "ground" and level == 3:
                            continue
                        n0 = f"far.{kind}.{level}.{c[0]}_{c[1]}"
                        J = I if kind == "ground" else I.reshape(-1, 6)[(5 if kind == "trees" else 7)::16].reshape(-1)
                        write(f"mesh/{n0}.tdm", tdm([(0, [("far", P + [0, dy, 0], up, None, J)])],
                                                    np.tile(np.array(col8, np.uint8), (len(P), 1))))
                        far[kind].setdefault(str(level), []).append(f"{c[0]}_{c[1]}")

    def sha(rel):
        with open(os.path.join(out, rel), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    keys = [f"{cx0 + tx}_{cy0 + ty}" for (tx, ty) in objects]
    i = 1500
    sx, sy = road.p[i] - road.left[i] * 1.5
    st = (int(sx // TILE), int(sy // TILE))
    write("manifest.json", json.dumps({
        "format": 1, "zone": a.zone, "map_version": "synthetic", "commit": "", "exporter": "make_synth",
        "origin": list(ORIGIN), "tile_m": TILE, "square": SQ, "tile_samples": N, "z0": Z0, "max_height": MAXH,
        "layers": [{"name": "Grass", "material": "ter_grass", "ground": "GRASS"},
                   {"name": "ForestFloor", "material": "ter_forest", "ground": "GRASS"},
                   {"name": "Gravel", "material": "ter_gravel", "ground": "GRAVEL"}],
        "ground_types": GROUND, "col_cell_m": 64.0,
        "tiles": {k: {"terrain": sha(f"terrain/{k}.bin"), "objects": sha(f"tiles/{k}.json"), "src": ""} for k in keys},
        "meshes": {f[:-4]: sha(f"mesh/{f}") for f in sorted(os.listdir(f"{out}/mesh"))},
        "materials": sha("materials.json"),
        "far": far,
        "col": {f[:-4]: sha(f"col/{f}") for f in sorted(os.listdir(f"{out}/col"))},
        "spawns": [{"name": "Synthetic road", "tile": [cx0 + st[0], cy0 + st[1]],
                    "p": [sx - st[0] * TILE, float(nz[i]) + 0.6, -(sy - st[1] * TILE)],
                    "yaw": math.atan2(-road.t[i][0], road.t[i][1])}]}, indent=1).encode())
    print(f"{out}: {len(keys)} tiles, {k} houses, {sum(len(t[2]) for t in trees)} trees, {cells} collision cells")


if __name__ == "__main__":
    main()
