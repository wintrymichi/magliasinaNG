#!/usr/bin/env python3
"""The last step on an exported zone: fewer and larger meshes for afar, and one value for every house (FORMAT.md, "Cells and houses").

    python join_far.py ZONE_FOLDER

1. The last detail level of the houses, their small parts, the roads, pavements and walls goes out of its own mesh into one mesh a tile and
   kind. Direct3D 12 gives every buffer whole blocks of 64 KB, and these levels have a few hundred vertices each: 1 GB of nothing on the card.
   Where each piece begins to be drawn stays as it was: the vertices carry the middle of their piece and its distance (uv2.y).
2. Every vertex of a house and of what hangs on it says where the middle of its house is (uv2.x). The game draws by it a house as a whole or not
   at all where a level gives way to another or to nothing: pixel by pixel, window frames far away were a cloud of white dots.

After marks.py, shopwins.py and railings.py, which look for the pieces as they were. A package that has it is left alone."""
import collections
import glob
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tdm  # noqa: E402

TILE = 384.0
KINDS = {"buildings": "houses", "buildings/case_auto": "houses", "buildings/house_looks": "looks", "roads/surfaces": "roads",
         "roads/sidewalks": "walks", "walls": "walls"}
NO_END, LEAST_END = 0.0, 600.0      # a last level that ends nearer than this stays in its piece: it is seen round the car only
CELLS, VERTS = 126, 60000           # most pieces in one mesh (a bit for each in the game's ivec4), and vertices (from 65,536 on an index takes 4 bytes)
# uv2.x: middle of the house in the tile, 256 steps of 1.5 m each way, and 1 + the number of the piece
STEP, NO_HOUSE = 1.5, 65535
# uv2.y: middle of the piece (x, y, z) in steps of 8 m from a corner, and its distance in steps of 24 m; six bits each, so that a float holds all
MID, CORNER, BEGIN = 8.0, np.array([-60.0, 0.0, -444.0]), 24.0
NEAR_M = 30.0                       # a part farther than this from any known house is one by itself


def house_code(x, z):
    """A place (m, Godot axes, in any tile) as two bytes; the same in every tile."""
    c = np.stack([np.round(np.mod(x, TILE) / STEP), np.round(np.mod(z, TILE) / STEP)]).astype(int) % 256
    return np.where((c == 255).all(0), 254, c[0]) + 256 * c[1]


def piece_code(mid, begin):
    """uv2.y for the middle (from the object's place) and the distance (m), None when it has no room."""
    i = np.round((np.asarray(mid) - CORNER) / MID).astype(int)
    b = int(round(begin / BEGIN))
    if (i < 0).any() or (i > 63).any() or not 0 < b < 64:
        return None
    return int(i[0] + 64 * i[1] + 4096 * i[2] + 262144 * b)


def piece_of(code):
    """The middle and the distance again, as the shader reads them."""
    return np.array([code & 63, code >> 6 & 63, code >> 12 & 63]) * MID + CORNER, (code >> 18) * BEGIN


def parts(lod):
    """Of each surface the number of the part its vertices belong to (what hangs together, by place), and the boxes of the parts."""
    P = np.concatenate([s["pos"] for s in lod["surfaces"]])
    base = np.cumsum([0] + [len(s["pos"]) for s in lod["surfaces"]])
    weld = np.unique(np.round(P * 100).astype("i8"), axis=0, return_inverse=True)[1].ravel()
    T = np.concatenate([np.asarray(s["index"], int).reshape(-1, 3) + b for s, b in zip(lod["surfaces"], base)])
    W, n = weld[T], weld.max() + 1
    e = np.concatenate([W[:, :2], W[:, 1:]])
    of = connected_components(coo_matrix((np.ones(len(e), "i1"), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)[1][weld]
    k = of.max() + 1
    lo, hi = np.full((k, 3), np.inf), np.full((k, 3), -np.inf)
    np.minimum.at(lo, of, P)
    np.maximum.at(hi, of, P)
    area = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 2
    return [of[a:b] for a, b in zip(base, base[1:])], lo, hi, np.bincount(of[T[:, 0]], area, k)


def marks_of(job):
    """Worker: where the houses are that a mesh knows of, in metres of the zone: [(x, z)], and the boxes of its larger parts."""
    path, at, looks = job
    with open(path, "rb") as f:
        lod = tdm.decode(f.read())["lods"][0]
    if looks:
        u = [np.unique(s["uv2"], axis=0) for s in lod["surfaces"] if s["uv2"] is not None]
        return (np.concatenate(u) * [1, -1] + [at[0], at[2]] if u else np.zeros((0, 2))), np.zeros((0, 4))
    if not lod["surfaces"]:
        return np.zeros((0, 2)), np.zeros((0, 4))
    _, lo, hi, _ = parts(lod)
    big = (hi - lo)[:, [0, 2]].max(1) > 4.0
    return np.zeros((0, 2)), np.c_[lo[big][:, [0, 2]], hi[big][:, [0, 2]]] + [at[0], at[2]] * 2


def houses(jobs, pool):
    """The middles of all houses: those house_looks knows, and parts of houses far from all of these."""
    got = list(pool.map(marks_of, jobs, chunksize=16))
    known = np.concatenate([np.zeros((0, 2))] + [g[0] for g in got])
    known = np.unique(np.round(known, 2), axis=0)
    box = np.concatenate([np.zeros((0, 4))] + [g[1] for g in got])
    own = np.unique(np.round((box[:, :2] + box[:, 2:]) / 2, 1), axis=0)
    if len(known) and len(own):
        own = own[cKDTree(known).query(own)[0] > NEAR_M]
    # of several parts of one house without a mark the first stands for those round it
    left, tree = np.ones(len(own), bool), cKDTree(own) if len(own) else None
    for i in range(len(own)):
        if left[i]:
            left[[j for j in tree.query_ball_point(own[i], NEAR_M / 3) if j > i]] = False
    return np.concatenate([known, own[left]])


TREE = None


def set_houses(H):
    global TREE
    TREE = (cKDTree(H) if len(H) else None, H)


def house_of(lo, hi, at):
    """The code of the house each part belongs to: the one whose middle lies in it, else the nearest."""
    a, b = lo[:, [0, 2]] + [at[0], at[2]], hi[:, [0, 2]] + [at[0], at[2]]
    mid = (a + b) / 2
    to = mid.copy()
    if TREE[0] is not None:
        d, i = TREE[0].query(mid, k=min(8, len(TREE[1])))
        d, i = d.reshape(len(mid), -1), i.reshape(len(mid), -1)
        C = TREE[1][i]
        inside = ((C >= a[:, None] - 1) & (C <= b[:, None] + 1)).all(2)
        first = np.where(inside.any(1), inside.argmax(1), 0)
        r = np.arange(len(mid))
        ok = inside[r, first] | (d[r, first] < NEAR_M)
        to[ok] = C[r, first][ok]
    return house_code(to[:, 0], to[:, 1])


def work(job):
    """Worker: one mesh with its houses marked, without its last level when that goes to the tile's: (name, bytes, last level or None, note)."""
    name, path, at, group, piece = job
    with open(path, "rb") as f:
        lods = tdm.decode(f.read())["lods"]
    note, codes = "", []
    if group.startswith(("buildings", "props")):
        for lod in lods:
            if not lod["surfaces"]:
                codes.append(([], {}))
                continue
            of, lo, hi, area = parts(lod)
            h = house_of(lo, hi, at)
            own = [h[o] for o in of]
            share = collections.Counter()
            for c, a in zip(h.tolist(), area.tolist()):
                share[c] += a
            if group == "buildings/house_looks":                # they know it better
                own = [o if s["uv2"] is None else house_code(s["uv2"][:, 0] + at[0], at[2] - s["uv2"][:, 1]) for s, o in zip(lod["surfaces"], own)]
                share = {}
            codes.append((own, share))
        # a house that has another middle in the next level would be gone while the two change over, or be there twice
        for (_, a), (_, b) in zip(codes, codes[1:]):
            lost = sum(v for c, v in b.items() if c not in a) / max(sum(b.values()), 1e-6)
            lost = max(lost, sum(v for c, v in a.items() if c not in b and v > 0.1 * sum(a.values())) / max(sum(a.values()), 1e-6))
            if lost > 0.05:
                note = "one value"
        if note:
            one = sum((collections.Counter(c[1]) for c in codes), collections.Counter()).most_common(1)[0][0]
            codes = [([np.full(len(s["pos"]), one) for s in lod["surfaces"]], {}) for lod in lods]
        for lod, (own, _) in zip(lods, codes):
            for s, o in zip(lod["surfaces"], own):
                s["uv2"] = np.c_[65536.0 + o, np.zeros(len(o))]
    last = None
    if piece is not None:
        last = lods.pop()
        lods[-1]["end_m"] = piece
    return name, tdm.encode(lods), last, note


def join(pieces):
    """One mesh of [(number, place to add, uv2.y, last level)]."""
    by = {}
    for i, add, code, lod in pieces:
        for s in lod["surfaces"]:
            n = len(s["pos"])
            own = np.full(n, float(NO_HOUSE)) if s["uv2"] is None or s["uv2"][:1, 0].max(initial=0) < 65536 else s["uv2"][:, 0] - 65536
            t = dict(s, pos=np.asarray(s["pos"], "f8") + add, uv2=np.c_[own + 65536.0 * (i + 1), np.full(n, float(code))])
            by.setdefault((s["material"],) + tuple(s.get(k) is None for k, _, _ in tdm.ARRAYS), []).append(t)
    out = []
    for (mat, *_), ss in sorted(by.items(), key=lambda q: q[0]):
        base = np.cumsum([0] + [len(s["pos"]) for s in ss])
        s = {k: None if ss[0].get(k) is None else np.concatenate([x[k] for x in ss]) for k, _, _ in tdm.ARRAYS if k != "index"}
        s["index"] = np.concatenate([np.asarray(x["index"], int) + b for x, b in zip(ss, base)])
        out.append(dict(s, material=mat))
    return out


def plan(objects, heads, used, boxes, verts):
    """Which objects of a tile give their last level away: {(kind, end, n): [(object, number, middle in the tile, distance, place of the joined mesh)]}."""
    by = collections.defaultdict(list)
    for o in objects:
        ends = heads[o["mesh"]]
        if o["group"] not in KINDS or used[o["mesh"]] != 1 or "q" in o or "s" in o or o.get("solid") or len(ends) < 2:
            continue
        begin = np.ceil(ends[-2] / BEGIN - 0.5)
        if len(ends) > 2 and begin * BEGIN <= ends[-3]:
            begin += 1
        begin = min(begin, 63) * BEGIN
        if begin <= 0 or len(ends) > 2 and begin <= ends[-3] or ends[-1] != NO_END and ends[-1] < max(LEAST_END, begin * 1.3):
            continue
        size = 0 if ends[-1] == NO_END else int(round(np.log(ends[-1]) / np.log(1.6)))
        by[(KINDS[o["group"]], o["radius"], size)].append((o, np.array(boxes[o["mesh"]]) + o["p"], begin))
    out = {}
    for key, list_ in sorted(by.items()):
        low = np.floor(min(m[1] for _, m, _ in list_) / MID) * MID
        place = np.array([0.0, low, 0.0])
        fit = [(o, m, b) for o, m, b in list_ if piece_code(m - place, b) is not None]
        groups, room = [[]], VERTS
        for q in fit:
            if len(groups[-1]) == CELLS or verts[q[0]["mesh"]] > room:
                groups.append([])
                room = VERTS
            groups[-1].append(q)
            room -= verts[q[0]["mesh"]]
        for n, some in enumerate(groups):
            if len(some) > 1:
                out[key + (n,)] = [(o, i, m, b, place) for i, (o, m, b) in enumerate(some)]
    return out


def head_of(path):
    """(distances of the levels, middle of the first one's box, vertices of the last one)"""
    with open(path, "rb") as f:
        lods = tdm.decode(f.read())["lods"]
    P = [s["pos"] for s in lods[0]["surfaces"] if len(s["pos"])] if lods else []
    if not P:
        return [q["end_m"] for q in lods], [0.0, 0.0, 0.0], 0
    return [q["end_m"] for q in lods], ((np.min([p.min(0) for p in P], 0) + np.max([p.max(0) for p in P], 0)) / 2).tolist(), sum(len(s["pos"]) for s in lods[-1]["surfaces"])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(folder, workers=4):
    def at(*p):
        return os.path.join(folder, *p)
    with open(at("manifest.json")) as f:
        man = json.load(f)
    if man.get("joined"):
        print("join_far: the package has it already")
        return {}
    tiles = {}
    for p in sorted(glob.glob(at("tiles", "*.json"))):
        with open(p) as f:
            tiles[os.path.basename(p)[:-5]] = json.load(f)
    used, where = collections.Counter(), {}
    for k, t in tiles.items():
        cx, cy = map(int, k.split("_"))
        for o in t["objects"]:
            used[o["mesh"]] += 1
            if "q" not in o and "s" not in o:
                where.setdefault(o["mesh"], (np.array([cx * TILE, 0, -cy * TILE]) + o["p"], o["group"]))
    stats = collections.Counter()
    with ProcessPoolExecutor(workers) as pool:
        mine = [m for m in where if where[m][1].startswith(("buildings", "props")) or where[m][1] in KINDS]
        heads, boxes, verts = {}, {}, {}
        for m, (ends, mid, n) in zip(mine, pool.map(head_of, [at("mesh", m + ".tdm") for m in mine], chunksize=32)):
            heads[m], boxes[m], verts[m] = ends, mid, n
        for o in (o for t in tiles.values() for o in t["objects"]):
            heads.setdefault(o["mesh"], [])
        H = houses([(at("mesh", m + ".tdm"), where[m][0], where[m][1] == "buildings/house_looks") for m in mine
                    if heads[m] and where[m][1] in ("buildings", "buildings/case_auto", "buildings/house_looks")], pool)
    stats["houses"] = len(H)
    plans = {k: plan(t["objects"], heads, used, boxes, verts) for k, t in tiles.items()}
    piece = {o["mesh"]: b for p in plans.values() for q in p.values() for o, _, _, b, _ in q}
    with open(at("origins.json")) as f:
        origins = json.load(f)

    def write(name, data):
        with open(at(name) + ".new", "wb") as f:
            f.write(data)
        os.replace(at(name) + ".new", at(name))
        return sha(data)
    with ProcessPoolExecutor(workers, initializer=set_houses, initargs=(H,)) as pool:
        # tile after tile, so that not all last levels are in memory at once
        todo = collections.defaultdict(list)
        for k, t in tiles.items():
            for o in t["objects"]:
                if o["mesh"] in boxes and heads[o["mesh"]] and o["mesh"] not in todo["seen"] and (where[o["mesh"]][1].startswith(("buildings", "props")) or o["mesh"] in piece):
                    todo["seen"].append(o["mesh"])
                    todo[k].append((o["mesh"], at("mesh", o["mesh"] + ".tdm"), where[o["mesh"]][0], where[o["mesh"]][1], piece.get(o["mesh"])))
        for k, t in tiles.items():
            lasts = {}
            for name, data, last, note in pool.map(work, todo[k], chunksize=4):
                man["meshes"][name] = write(f"mesh/{name}.tdm", data)
                man["mesh_src"].pop(name, None)                 # the next export makes it anew
                lasts[name] = last
                stats["meshes"] += 1
                stats[note] += bool(note)
            for (kind, radius, size, n), some in plans[k].items():
                mid = f"gen.far_{k}_{kind}{size or ''}_{n}"
                place = some[0][4]
                ends = [heads[o["mesh"]][-1] for o, *_ in some]
                rows = []
                for o, i, m, b, _ in some:
                    code = piece_code(m - place, b)
                    o["mid"] = (piece_of(code)[0] + place - o["p"]).round(3).tolist()
                    o["far"], o["cell"] = mid, i
                    rows.append((i, np.array(o["p"]) - place, code, lasts[o["mesh"]]))
                surfaces = join(rows)
                man["meshes"][mid] = write(f"mesh/{mid}.tdm", tdm.encode([{"end_m": max(ends), "surfaces": surfaces}]))
                origins[f"mesh/{mid}.tdm"] = f"/levels/ticino/tiles/o_{k}.json"
                t["objects"].append({"id": f"far|{k}|{kind}{size or ''}|{n}", "mesh": mid, "p": place.tolist(), "group": some[0][0]["group"].replace("/case_auto", ""),
                                     "radius": radius, "editable": False, "cells": len(some)})
                stats["joined"] += 1
                stats["pieces"] += len(some)
            man["tiles"][k]["objects"] = write(f"tiles/{k}.json", json.dumps(t, separators=(",", ":"), sort_keys=True).encode())
    write("origins.json", json.dumps(origins, separators=(",", ":"), sort_keys=True).encode())
    man["format"], man["joined"] = 2, dict(stats)
    write("manifest.json", json.dumps(man, separators=(",", ":"), sort_keys=True).encode())
    print("join_far:", dict(stats))
    return stats


if __name__ == "__main__":
    run(sys.argv[1])
