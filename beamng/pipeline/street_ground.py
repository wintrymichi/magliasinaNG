"""The paint of the roads over their wear, and an asphalt of their own for the yards (finish step street_ground, 2026-12-31, Ticino zones; alone:
python street_ground.py ROOT [REPORT]). For a finished level (.cdae); a level that has OWN is left alone.

michi's picture of 2026-12-31 (ti_0_0, 2497,1554):
- The yellow bars of a crossing had pale and dark patches with sharp edges. The paint lies 20 mm over the asphalt, the layers of wear
  (road_wear, road_age) 3-19 mm; but road_wear.clear_of lifts whole triangles of wear over every crest of the road, and there they lay up to
  20 mm OVER the paint: seen through a veil on one side of the triangle's edge and clean on the other. Each piece of paint
  goes up here until it is CLEAR over all wear under it, no more than MOST.
- The forecourt could not be told from the road: both had Italy's asphalt. The faces of YARD in the road shapes get OWN, a paler, older
  asphalt laid in lanes with sealed seams (kerb_textures.yard), along the longest side of each yard. Shapes made by hand keep YARD."""
import json
import os
import re
import sys
import tempfile
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import bng
import kerb_textures as kt
import optimize_level
from config import LEVEL_NAME
from level_shapes import COLLISION, FaceIndex, LevelShapes, on_faces, pairs, plain, write_files

PAINT = "mp_road_paint"          # and what begins with it
WEAR = "mp_wear"
MARKS = "roads/markings"
CELL = 6.0                       # m
CLEAR = 0.003                    # m
MOST = 0.045                     # m
YARD, OWN = "mp_hard_asphalt", "mp_yard_asphalt"
ROADS = "roads/surfaces"
WEAR_SHAPE = re.compile(r"/(road|yard)_wear_[^/]*$")
WEAR_M = 240.0                   # m from the middle of its shape. A sliced tile reaches 270 m; the games draw everything about twice as far as planned


def lift_of(P, T, wear):
    """How far each vertex of the paint P (n, 3), T (k, 3) goes up: a connected piece as one, so that it stays flat."""
    lab = connected_components(coo_matrix((np.ones(2 * len(T)), (T[:, [0, 1]].ravel(), T[:, [1, 2]].ravel())), shape=(len(P),) * 2), directed=False)[1]
    F = P[T]
    need = np.zeros(lab.max() + 1)
    # the wear under or over the corners, the middles and the edges of the paint
    q = np.concatenate([F.reshape(-1, 3), F.mean(1), (F[:, [0, 1, 2]] + F[:, [1, 2, 0]]).reshape(-1, 3) / 2])
    who = np.concatenate([np.repeat(lab[T[:, 0]], 3), lab[T[:, 0]], np.repeat(lab[T[:, 0]], 3)])
    # every wear face there, not only the nearest
    p, t = pairs(q, wear, 0.01)
    if len(p):
        a, e, f = wear[t, 0], wear[t, 1] - wear[t, 0], wear[t, 2] - wear[t, 0]
        d = q[p] - a
        det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
        u, v = (d[:, 0] * f[:, 1] - d[:, 1] * f[:, 0]) / det, (e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]) / det
        over = a[:, 2] + u * e[:, 2] + v * f[:, 2] - q[p, 2]
        k = np.isfinite(over) & (np.abs(over) < 0.08)
        np.maximum.at(need, who[p[k]], over[k] + CLEAR)
    # the corners of the wear in the paint
    f, _, o = on_faces(wear.reshape(-1, 3), F, -0.08, 0.08)
    k = f >= 0
    np.maximum.at(need, lab[T[f[k], 0]], o[k] + CLEAR)
    return np.minimum(need, MOST)[lab]


def paint_up(zi, L, out):
    rep = {"pieces_up_m2": 0.0, "most_mm": 0.0, "files": 0}
    wear = [np.zeros((0, 3, 3))]
    marks = [s for s in L.shapes if s.group == MARKS]
    for s in marks:
        wear += [t for _, t in L.tris(s, lambda m: m.startswith(WEAR))]
    wear = np.concatenate(wear)
    n = np.cross(wear[:, 1] - wear[:, 0], wear[:, 2] - wear[:, 0])
    wear = wear[np.abs(n[:, 2]) > 1e-7]
    if not len(wear):
        return rep
    index = FaceIndex(wear, CELL)
    key, first = np.unique(index.key, return_index=True)
    last = np.r_[first[1:], len(index.key)]
    import cdae
    for s in marks:
        if not any(m.startswith(PAINT) for m in L.materials(s)):
            continue
        d = cdae.decode(zi.read(s.file))
        names = [plain(m["name"]) for m in d["materials"]]
        fin = {id(m) for m in cdae.finest_meshes(d)}
        hit = False
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            I = a["indices"].astype(np.int64)
            T = [I[st:st + c].reshape(-1, 3) for st, c, f in a["primitives"].tolist() if names[f & cdae.PRIM_MATERIAL_MASK].startswith(PAINT)]
            if not T:
                continue
            T = np.concatenate(T)
            P = s.world(a["verts"].astype(np.float64))
            use, t = np.unique(T, return_inverse=True)
            t = t.reshape(-1, 3)
            # the wear in the squares the paint lies in
            k = np.flatnonzero(np.isin(key, FaceIndex(P[T], CELL).key))
            near = wear[np.unique(np.concatenate([index.f[a_:b_] for a_, b_ in zip(first[k], last[k])]))] if len(k) else wear[:0]
            dz = lift_of(P[use], t, near) if len(near) else np.zeros(len(use))
            if not (dz > 0.0005).any():
                continue
            hit = True
            if id(m) in fin:
                F = P[use][t]
                ar = np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1) / 2
                rep["pieces_up_m2"] += float(ar[dz[t[:, 0]] > 0.0005].sum())
                rep["most_mm"] = max(rep["most_mm"], float(dz.max()) * 1000)
            V = a["verts"].copy()
            V[use, 2] += (dz / s.scale[2]).astype(V.dtype)
            m["verts"] = (*m["verts"][:2], V.astype("<f4").tobytes())
            for h in (m, d):
                b = list(h["bounds"])
                b[5] = max(b[5], float(V[:, 2].max()))
                h["bounds"] = b
        if hit:
            out[s.file] = cdae.encode_raw(d)
            rep["files"] += 1
    rep = {k: round(v, 1) for k, v in rep.items()}
    return rep


def ways(T):
    """For faces T (k, 3, 3): the number of the yard of each, and the direction (cos, sin) of the longest sides of each yard."""
    key = np.round(T.reshape(-1, 3) * [100, 100, 10]).astype(np.int64)
    _, v = np.unique(key, axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    n = int(v.max()) + 1
    lab = connected_components(coo_matrix((np.ones(2 * len(v), np.int8), (v[:, [0, 1]].ravel(), v[:, [1, 2]].ravel())), shape=(n, n)), directed=False)[1]
    e = v[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    d = (T[:, [1, 2, 0], :2] - T[:, :, :2]).reshape(-1, 2)
    lo, hi = e.min(1).astype(np.int64), e.max(1).astype(np.int64)
    _, i, c = np.unique(lo * n + hi, return_index=True, return_counts=True)
    i = i[c == 1]                                                 # the outline
    ang, ln, who = np.arctan2(d[i, 1], d[i, 0]) % (np.pi / 2), np.hypot(d[i, 0], d[i, 1]), lab[e[i, 0]]
    # the fullest of 45 bins of 2 degrees, right angles count as one
    b = np.minimum((ang / (np.pi / 2) * 45).astype(int), 44)
    m = int(lab.max()) + 1
    H = np.zeros((m, 45))
    np.add.at(H, (who, b), ln)
    H = H + 0.5 * (np.roll(H, 1, 1) + np.roll(H, -1, 1))
    a = (H.argmax(1) + 0.5) / 45 * np.pi / 2
    return lab[v[:, 0]], np.c_[np.cos(a), np.sin(a)]


def yards(zi, L, out):
    import cdae
    shapes = [s for s in L.shapes if s.group == ROADS and YARD in L.materials(s) and not COLLISION.search(s.file)]
    tris = [t for s in shapes for _, t in L.tris(s, lambda m: m == YARD)]
    T = np.concatenate(tris) if tris else np.zeros((0, 3, 3))
    lab, way = ways(T) if len(T) else (np.zeros(0, int), np.zeros((0, 2)))
    tree = cKDTree(T.reshape(-1, 3))
    m2 = float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2)
    for s in shapes:
        d = cdae.decode(zi.read(s.file))
        at = [i for i, m in enumerate(d["materials"]) if plain(m["name"]) == YARD]
        for i in at:
            d["materials"][i]["name"] = d["materials"][i]["name"].replace(YARD, OWN)
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0] or not m["tverts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            use = [a["indices"][st:st + c] for st, c, f in a["primitives"].tolist() if f & cdae.PRIM_MATERIAL_MASK in at]
            if not use:
                continue
            use = np.unique(np.concatenate(use).astype(np.int64))
            P = s.world(a["verts"][use].astype(np.float64))
            w = way[lab[tree.query(P)[1] // 3]]
            U = a["tverts"].copy()
            U[use, 0] = (P[:, 0] * w[:, 1] - P[:, 1] * w[:, 0]) / kt.YARD_M
            U[use, 1] = (P[:, 0] * w[:, 0] + P[:, 1] * w[:, 1]) / kt.YARD_M
            m["tverts"] = (*m["tverts"][:2], U.astype("<f4").tobytes())
        out[s.file] = cdae.encode_raw(d)
    r = f"levels/{LEVEL_NAME}/art/shapes/roads/"
    with tempfile.TemporaryDirectory() as tmp:
        kt.yard(tmp)
        for n in sorted(os.listdir(tmp)):
            with open(os.path.join(tmp, n), "rb") as f:
                out[r + n] = f.read()
    defs = json.loads(zi.read(r + "main.materials.json"))
    defs[OWN] = bng.material(OWN, f"/{r}t_yard_b.color.png", f"/{r}t_yard_nm.normal.png", f"/{r}t_yard_r.data.png", ground_type="ASPHALT")
    out[r + "main.materials.json"] = json.dumps(defs, indent=1).encode("utf-8")
    return {"yards": len(way), "yards_m2": round(m2), "files": len(shapes)}


def nearer(zi, L, out):
    """The wear of roads and yards ends WEAR_M m away (planned, optimize_level.PIX_K; it was 450-600): 11 of the 13 million triangles that lie on
    the streets of Lugano are wear, and from there on nobody tells it from the asphalt."""
    import cdae
    n = 0
    for s in L.shapes:
        if s.group != MARKS or not WEAR_SHAPE.search(s.file) or not s.file.endswith(".cdae"):
            continue
        d = cdae.decode(out.get(s.file) or zi.read(s.file))
        k, size, data = d["details"]
        det = np.frombuffer(data, "<f4").reshape(-1, 13).copy()
        px = float(d["radius"]) * optimize_level.PIX_K / WEAR_M
        low = det[:, 3] > 0
        if not low.any() or det[low, 3].min() >= px:
            continue
        det[low, 3] = np.maximum(det[low, 3], px)
        raw = np.frombuffer(data, "<i4").reshape(-1, 13).copy()
        raw[:, 3] = det[:, 3].view("<i4")
        d["details"] = (k, size, raw.tobytes())
        d["smallestVisibleSize"] = float(det[low, 3].min())
        out[s.file] = cdae.encode_raw(d)
        n += 1
    return n


def street_ground_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    out = {}
    if OWN in json.loads(zi.read(f"levels/{LEVEL_NAME}/art/shapes/roads/main.materials.json")):
        print("street_ground: the level has it already, nothing done", flush=True)      # paint at MOST would go up again
        return 0
    rep = {"paint": paint_up(zi, L, out), "yards": yards(zi, L, out)}
    rep["wear_nearer"] = nearer(zi, L, out)
    if out:
        write_files(zi, out)
    rep["seconds"] = round(time.time() - t0)
    print("street_ground:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return 0


if __name__ == "__main__":
    street_ground_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
