"""The relief of the fronts and roofs (facade_relief.py) in smaller tiles, its small parts not drawn from far (part of house_looks).

facade_relief writes tiles of 512 m with one level each: 4.3 million triangles in ti_1_0 (Lugano), drawn as a whole until the middle of the
tile is 420 m (fronts) or 600 m (roofs) away on paper, twice to seven times that in the games. Of the roofs only the parapets, the
stair heads and the air conditioners show from there. Here
    relief_f_*  tiles of NEAR_TILE m, drawn NEAR m past their edge: window frames, sills, shutters and what is small on the roofs
                (copings, vents, skylights, the cladding of posts)
    relief_r_*  tiles of 512 m as before: parapets, air conditioners, stair heads
Every triangle is in one tile, nothing is added; the number of tiles in view stays about the same."""
import os
import re

import numpy as np

import bng
import cdae

NEAR_TILE, FAR_TILE = 256.0, 512.0      # m
NEAR = 80.0                             # m past the edge of a tile
FAR = 600.0                             # m from the middle of a tile (lod.CULL)
PIX_K = 1000.0                          # = optimize_level.PIX_K
FAR_PARTS = ("bld_plaster", "mp_hvac", "mp_roofbox")
FOLDER = "art/shapes/buildings/relief"


def is_far(name):
    """Does the material of a roof part show from far? (house_looks gives the plaster names of its own)"""
    return name.startswith(FAR_PARTS)


def tiles_of(P, far):
    """(far or not, x, y) of the tile of every triangle, by its middle. P (k, 3, 3) in level coordinates."""
    size = np.where(far, FAR_TILE, NEAR_TILE)[:, None]
    # the two triangles of a face share its longest edge: its middle puts both in one tile
    e = np.linalg.norm(P - np.roll(P, -1, 1), axis=2).round(3).argmax(1)
    k = np.arange(len(P))
    c = (P[k, e] + P[k, (e + 1) % 3]) / 2
    return np.c_[far.astype(int), np.floor(c[:, :2].round(3) / size).astype(int)]


def retile(level, level_name, read_rows, file_of, corners, plain, put):
    """The relief of the level written again; (rows of its items file, {tiles, near, far (triangles)}) or None if it has none.
    read_rows, file_of, corners, plain, put: house_looks' functions."""
    items = os.path.join(level, "main/MissionGroup/buildings/relief/items.level.json")
    rows = read_rows(items)
    ours = [o for o in rows if re.search(r"/relief_[fr]_[-+]\d+_[-+]\d+\.cdae$", o.get("shapeName", ""))]
    if not ours:
        return None
    parts = {}
    for o in ours:
        f, pos = file_of(level, o["shapeName"]), np.asarray(o["position"], float)
        d = cdae.read(f)
        names = [m["name"] for m in d["materials"]]
        for m in cdae.finest_meshes(d):
            V, N, UV, C, T, M = corners(m)
            keep = (M >= 0) & (T[:, 0] != T[:, 1])
            T, M = T[keep], M[keep]
            if not len(T):
                continue
            P = V.astype(float) + pos
            roof = "/relief_r_" in o["shapeName"]
            far = np.array([roof and is_far(plain(n)) for n in names])[M]
            cell, k = np.unique(tiles_of(P[T], far), axis=0, return_inverse=True)
            for i, c in enumerate(cell):
                for j in np.unique(M[k.ravel() == i]):
                    t = T[(k.ravel() == i) & (M == j)][:, ::-1]                # stored clockwise, the writer turns it round
                    u, inv = np.unique(t, return_inverse=True)
                    parts.setdefault(tuple(int(v) for v in c), []).append((names[j], P[u], inv.reshape(-1, 3), N[u], UV[u],
                                                                          None if C is None else C[u]))
    for o in ours:
        os.remove(file_of(level, o["shapeName"]))
    out, count = [o for o in rows if o not in ours], [0, 0]
    for (far, x, y), L in sorted(parts.items()):
        size = FAR_TILE if far else NEAR_TILE
        origin = np.array([(x + 0.5) * size, (y + 0.5) * size, 0.0])
        mats = sorted({p[0] for p in L})
        n = np.cumsum([0] + [len(p[1]) for p in L])
        P = np.concatenate([p[1] for p in L]) - origin
        a = dict(positions=P, tris=np.concatenate([p[2] + b for p, b in zip(L, n)]),
                 tri_materials=np.concatenate([np.full(len(p[2]), mats.index(p[0])) for p in L]),
                 normals=np.concatenate([p[3] for p in L]).astype(float),
                 uvs=np.concatenate([np.c_[p[4][:, 0], 1.0 - p[4][:, 1]] for p in L]))
        if any(p[5] is not None for p in L):
            a["colors"] = np.concatenate([np.full((len(p[1]), 4), 255, np.uint8) if p[5] is None else p[5] for p in L])
        r = 0.5 * float(np.linalg.norm(np.ptp(P, axis=0)))
        px = max(1 if r < 100 else 2, round(r * PIX_K / (FAR if far else r + NEAR)))
        name = f"relief_{'r' if far else 'f'}_t{x:+03d}_{y:+03d}"              # (t: not the name of a .dae that stayed)
        put(os.path.join(level, FOLDER, name + ".cdae"), cdae.encode_details([(px, a)], mats, "relief_a"))
        o = bng.tsstatic(f"/levels/{level_name}/{FOLDER}/{name}.cdae", origin, collision=False)
        o["__parent"] = "relief"
        out.append(o)
        count[far] += len(a["tris"])
    return out, dict(tiles=len(parts), near=count[0], far=count[1])
