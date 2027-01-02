"""Three things that stood wrong along the streets (2027-01-01, michi's picture of Viale Cattaneo in Lugano beside the one of how it should be), on
the finished level:

- kerb_lines: lines_orto reads the white lines in the aerial photo, and a pale granite kerb in the sun is a white line there, too. It laid
  them on the road beside the kerb, wavering by what the survey and the photo differ. A white line that runs within BY m of a kerb stone goes.
  Only along the slabs of a centre: looked at in the photo at seven places of Lugano, none of them had a line there. Outside the centres a road
  does have an edge line 0.2 m from its kerb (Biasca, four places of four), and the distance alone can't tell one from the other;
- whole_crossings: the photo shows a crossing half hidden under a car or a tree, and only the other half was laid. A row of yellow bars that ends in
  the middle of the carriageway goes on with the same step to the pavement;
- fences: OpenStreetMap's fences are up to some metres off. One that stood in the middle of a pavement, where people walk, goes to
  its back edge: that is where it is, along the park or the garden.

Runs on .cdae shapes and as often as one likes.
    python street_order.py <folder that holds levels/> [report.json]
"""
import json
import os
import re
import sys
import time

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import bng
import kerb_textures as kt
import straight_lines as sl
import zebra_photo as zp
from config import LEVEL_NAME
from level_shapes import LevelShapes, on_faces, parts_of, plain, write_files
from markings_net import CARRIAGE_MATS, ROAD_MATS
from road_mesh import TriSurface
from stone_kerbs import GROUP, STONE, WALK, area2, rim, weld
from walk_slabs import FLOORS, SLAB, Floors, flat, triangles

BY, BY_MOST = 0.45, 0.70          # m from the line to the kerb stone: the middle value, nine tenths of it
BESIDE = 0.6                      # m from a kerb stone to the slabs behind it
THIN, LONG = 0.21, 6.0            # m: a strip of paint this narrow and long is a line (an arrow is shorter)
HALF = 2.0                        # m to either side that decide whether a line runs along a kerb here
RUN, STUB = 5.0, 3.0              # m: a shorter run along a kerb stays; a shorter rest of a line goes with it
FREE = 1.7                        # m of asphalt between the last bar and the kerb: one more bar fits
REACH = 11.0                      # m a crossing goes on at most
STANDS = 0.35, 0.50               # m from the back edge and from the kerb: between them a fence stands in the way
SHIFT = 3.6                       # m it goes at most
FENCES, LINK = "roads/fences", "mp_chainlink"


def sampled(A, B, step=0.3):
    """Points on the lines from A to B: (points, which line)."""
    n = np.maximum(np.ceil(np.linalg.norm((B - A)[:, :2], axis=1) / step), 1).astype(int)
    r = np.repeat(np.arange(len(A)), n)
    f = (np.arange(len(r)) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[r]
    return A[r] + f[:, None] * (B - A)[r], r


def stone_points(stones):
    return np.concatenate([stones.reshape(-1, 3), sampled(stones.reshape(-1, 3), stones[:, [1, 2, 0]].reshape(-1, 3))[0]])


def pavements(zi, L):
    """(faces of the pavements, faces of the tops of their kerb stones, those of the pavements that are slabs)."""
    W, S, B = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group != GROUP or not s.file.endswith(".cdae"):
            continue
        for (fine, m), g in triangles(s, zi, (WALK, SLAB, STONE)).items():
            if fine:
                for t, _, u in g:
                    if m == STONE:
                        k = flat(t) & (((1 - u[:, :, 1]) % 1.0 * kt.SPAN_M).max(1) < kt.GUTTER_AT - 0.01)      # no strips along walls
                        S.append(t[k])
                    else:
                        W.append(t)
                        if m == SLAB:
                            B.append(t)
    return np.concatenate(W), np.concatenate(S), np.concatenate(B)


def in_centre(L, walk, slabs, stones):
    """The kerb stones along the slabs of a centre (before walk_slabs has laid any: where it will, as far as the houses tell)."""
    if not len(stones):
        return stones
    if not len(slabs):
        return stones[Floors(L, walk.mean(1)).at(stones.mean(1)) >= FLOORS] if len(walk) else stones[:0]
    q, _ = sampled(slabs.reshape(-1, 3), slabs[:, [1, 2, 0]].reshape(-1, 3))
    return stones[np.isfinite(cKDTree(q).query(stones.mean(1), distance_upper_bound=BESIDE)[0])]


def kerb_lines(W, stones):
    """Which of the white triangles W (k, 3, 3) belong to a line that is a kerb, and how many metres of them."""
    gone = np.zeros(len(W), bool)
    if not len(W) or not len(stones):
        return gone, 0.0
    lab, _, width, length, reach = sl.strips(W)
    q, _ = sampled(stones.reshape(-1, 3), stones[:, [1, 2, 0]].reshape(-1, 3))
    c = W.mean(1)
    d, i = cKDTree(q * [1, 1, 0.2]).query(c * [1, 1, 0.2], distance_upper_bound=3.0)
    there = np.isfinite(d)
    there[there] = np.abs(q[i[there], 2] - c[there, 2]) < 0.5                       # a kerb of a bridge above is none
    d = np.where(there, d, 3.0)
    o = np.lexsort((d, lab))
    w = (sl.area_of(W) if hasattr(sl, "area_of") else np.ones(len(W)))[o]
    n = int(lab.max()) + 1
    tot = np.bincount(lab, w, n)
    cum = np.cumsum(w) - np.r_[0, np.cumsum(tot)][lab[o]]
    share = cum / np.maximum(tot[lab[o]], 1e-12)
    mid, most = np.full(n, 9.0), np.full(n, 9.0)
    for lim, v in ((0.5, mid), (0.9, most)):
        k = share >= lim - 1e-9
        np.minimum.at(v, lab[o][k], d[o][k])
    thin = (width < THIN) & (length > LONG) & (reach > 0.8 * np.minimum(length, 20.0))      # no arrow, no letter
    bad = thin & (mid < BY) & (most < BY_MOST)
    gone = bad[lab]
    metres = float(length[bad].sum())
    # a line that is a kerb on a part of its way only (the stones end at an entrance, two lines run together): that part goes
    k = np.flatnonzero(thin[lab] & ~gone)
    if len(k):
        at = np.c_[W[k].mean(1)[:, :2], lab[k] * 1000.0]                            # only the same strip counts
        size = area2(W[k].reshape(-1, 3), np.arange(3 * len(k)).reshape(-1, 3)) / 2 + 1e-9
        pairs = cKDTree(at).query_pairs(HALF, output_type="ndarray")
        i, j = np.r_[pairs[:, 0], pairs[:, 1], np.arange(len(k))], np.r_[pairs[:, 1], pairs[:, 0], np.arange(len(k))]
        here = np.bincount(i, size[j] * (d[k][j] < BY), len(k)) / np.bincount(i, size[j], len(k)) > 0.5
        for want in (True, False):                                                  # the runs along a kerb, then the stubs left between them
            m = np.flatnonzero(here == want)
            if len(m):
                l2, _, _, ln2, _ = sl.strips(W[k[m]])
                flip = ln2 < (RUN if want else STUB)
                if not want:                                                        # a stub is what is left of a line, not a short line
                    flip &= np.bincount(l2, np.isin(lab[k[m]], lab[k[here]]), len(ln2)) > 0
                here[m[flip[l2]]] = not want
        gone[k[here]] = True
        metres += float(size[here].sum() / max(np.median(width[thin]), 0.05))
    return gone, metres


def whole_crossings(Y, on, kerbs):
    """[{old, bars, z, way, lift}]: the bars that are missing between a row of bars and the kerb. kerbs: points of the kerb stones and pavements."""
    _, rows = zp.old_rows(Y)
    tree, every = cKDTree(kerbs[:, :2]), np.concatenate([r["c"] for r in rows]) if rows else np.zeros((0, 2))
    bars_at = cKDTree(every) if len(every) else None
    out = []
    for r in rows:
        if len(r["c"]) < 2:
            continue
        d = r["way"]
        n = np.array([-d[1], d[0]])
        c = r["c"][np.argsort(r["c"] @ n)]
        step = np.diff(c @ n)
        p = float(np.median(step))
        if not 0.7 < p < 1.4:
            continue
        run = (c[-1] - c[0]) / max((c[-1] - c[0]) @ n, 1e-9)              # from bar to bar, for 1 m square to them
        half = d * r["length"] / 2
        for side, start in ((1, c[-1]), (-1, c[0])):
            add, q = [], start
            closed = False
            for _ in range(int(REACH / p) + 1):
                q = q + side * p * run
                if bars_at.query(q)[0] < 0.6 * p:                             # the other half is there
                    add, closed = [], False
                    break
                bar = zp.fit([(q - half, q + half)], r["z"], on)[0]
                if bar is None or tree.query(q)[0] < 0.32:
                    closed = tree.query(q)[0] < 1.2
                    break
                add.append(bar)
            if add and closed:
                out.append({"old": [], "bars": add, "z": r["z"], "way": d, "moved": 0.0, "tilt": 0.0, "was": 0})
    return out


def fence_shift(B, walk, kerb, back):
    """How far every point B (n, 3) of the foot of a fence goes in plan: (n, 2). back, kerb: trees of points of the back edges and the kerbs."""
    D = np.zeros((len(B), 2))
    over = on_faces(B, walk, -0.6, 0.6)[0] >= 0
    if over.mean() < 0.3:
        return D
    db, i = back.query(B[:, :2])
    dk, _ = kerb.query(B[:, :2])
    stands = over & (db > STANDS[0]) & (dk > STANDS[1]) & (db < SHIFT)
    if stands.sum() < 0.3 * len(B):
        return D
    to = back.data[i] - B[:, :2]
    k = over & (db < SHIFT)
    # the same way all along, as the back edge goes: the middle value of the neighbours
    v = np.median(to[stands], 0)
    good = k & (np.linalg.norm(to - v, axis=1) < 1.2)
    if good.sum() < 0.3 * len(B):
        return D
    near = cKDTree(B[good, :2]).query(B[:, :2], k=min(7, int(good.sum())))[1].reshape(len(B), -1)
    return np.median(to[good][near], axis=1)


def fences(zi, L, walk, stones, out):
    lab, P = weld(walk.reshape(-1, 3))
    E, _ = rim(lab.reshape(-1, 3), len(P))
    q, r = sampled(P[E[:, 0]], P[E[:, 1]])
    d = (P[E[:, 1]] - P[E[:, 0]])[r]
    sp, _ = sampled(stones.reshape(-1, 3), stones[:, [1, 2, 0]].reshape(-1, 3))
    near = cKDTree(sp[:, :2]).query(q[:, :2])[0]
    out_n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
    # a kerb towards a road; what is no kerb, or a stone towards a garden, is the back
    road = TriSurface(np.concatenate([np.concatenate([sl.flat_faces(t) for _, t in L.tris(s, lambda m: m in CARRIAGE_MATS)] or [np.zeros((0, 3, 3))])
                                      for s in L.shapes if s.group == "roads/surfaces"]))
    b = q + np.c_[out_n * 0.5, np.zeros(len(q))]
    z = road.height(b[:, 0], b[:, 1], "near", b[:, 2])
    front = np.isfinite(z) & (np.abs(z - b[:, 2]) < 0.5)
    # inside the pavement there are seams between two of its meshes: no edge
    seam = on_faces(q + np.c_[out_n * 0.08, np.zeros(len(q))], walk, -0.2, 0.2)[0] >= 0
    back = ~front & ~seam
    rep = {"fences": 0, "moved": 0, "moved_m": 0.0}
    if not back.any() or not front.any():
        return rep
    wide = (near < 0.3) & back                                         # a low kerb or wall there: the fence stands on it
    tb = cKDTree(q[back, :2] + out_n[back] * np.where(wide[back], 0.12, -0.08)[:, None])
    tk = cKDTree(q[front, :2])
    ground = TriSurface(np.concatenate([walk, stones]))
    for s in L.shapes:
        if s.group != FENCES or not s.file.endswith(".cdae"):
            continue
        link = [t for _, t in L.tris(s, lambda m: m == LINK)]
        if not link:
            continue
        link = np.concatenate(link)
        lab, Q = weld(link.reshape(-1, 3), 0.01)
        F = lab.reshape(-1, 3)
        n, c = connected_components(coo_matrix((np.ones(2 * len(F), bool), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), shape=(len(Q),) * 2), directed=False)
        D = np.zeros((len(Q), 3))
        for k in range(n):
            i = np.flatnonzero(c == k)
            B = Q[i]
            foot = np.array([B[np.hypot(*(B[:, :2] - p).T) < 0.02, 2].min() for p in B[:, :2]])
            v = fence_shift(np.c_[B[:, :2], foot], walk, tk, tb)
            rep["fences"] += 1
            if not v.any():
                continue
            to = B[:, :2] + v
            z0, z1 = (ground.height(a[:, 0], a[:, 1], "near", foot) for a in (B[:, :2], to))
            dz = z1 - z0
            dz = np.where(np.isfinite(dz) & (np.abs(dz) < 0.8), dz, np.nan)
            dz = np.where(np.isfinite(dz), dz, np.nanmedian(dz) if np.isfinite(dz).any() else 0.0)
            D[i] = np.c_[v, dz]
            rep["moved"] += 1
            rep["moved_m"] += float(np.ptp(B[:, :2] @ np.linalg.svd(B[:, :2] - B[:, :2].mean(0), full_matrices=False)[2][0]))
        if not D.any():
            continue
        import cdae
        tree = cKDTree(Q[:, :2])
        d = cdae.decode(zi.read(s.file))
        lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0]:
                continue
            V = cdae.mesh_arrays(m)["verts"].astype(np.float64)
            dist, j = tree.query(s.world(V)[:, :2])
            V = V + np.where((dist < 0.3)[:, None], D[j], 0) / s.scale
            m["verts"] = (*m["verts"][:2], V.astype("<f4").tobytes())
            m["bounds"] = [float(x) for x in np.r_[V.min(0), V.max(0)]]
            lo, hi = np.minimum(lo, V.min(0)), np.maximum(hi, V.max(0))
        d["bounds"] = [float(x) for x in np.r_[np.minimum(d["bounds"][:3], lo), np.maximum(d["bounds"][3:], hi)]]
        out[s.file] = cdae.encode_raw(d)
    rep["moved_m"] = round(rep["moved_m"])
    return rep


def paint(zi, L, stones, centre, out):
    mine, net, names = [], {}, {}
    for s in L.shapes:
        if s.group == sl.GROUP and sl.NET_SHAPE.search(s.file):
            mine.append(s.file)
            names.update({plain(m): m for m, _, _ in parts_of(zi.read(s.file), s.file)})
            for m, T in L.tris(s):
                net.setdefault(m, []).append(T)
    net = {m: np.concatenate(T) for m, T in net.items()}
    none = np.zeros((0, 3, 3))
    W, Y = net.get(sl.WHITE, none), net.get(sl.YELLOW, none)
    gone, metres = kerb_lines(W, centre)
    rep = {"kerb_lines_m": round(metres), "crossings_whole": 0, "bars": 0}
    W = W[~gone]
    faces = {}
    for s in L.shapes:
        if s.group == "roads/surfaces":
            for m, T in L.tris(s, keep=lambda m: m in ROAD_MATS or m in CARRIAGE_MATS):
                faces.setdefault(m, []).append(sl.flat_faces(T))
    paved, on = ([t for m in M for t in faces.get(m, []) if len(t)] for M in (faces, CARRIAGE_MATS))
    todo = []
    if on and len(Y):
        S, on = TriSurface(np.concatenate(paved)), TriSurface(np.concatenate(on))
        todo = whole_crossings(Y, on, stone_points(stones))
    if todo:
        W, _ = zp.lines(W, todo, zp.old_rows(Y)[1], S)
        new = []
        for t in todo:
            for a, b in t["bars"]:
                T = sl.polygon_tris(shapely.LineString([a, b]).buffer(0.25, cap_style="flat"), t["z"], S)
                # as high over the road as the bars that are there: they lie on the wear
                i = np.argsort(np.hypot(*(Y.mean(1)[:, :2] - a).T))[:12]
                m = Y[i].reshape(-1, 3)
                lift = np.nanmedian(m[:, 2] - S.height(m[:, 0], m[:, 1], "near", m[:, 2]))
                f = T.reshape(-1, 3)
                have = np.nanmedian(f[:, 2] - S.height(f[:, 0], f[:, 1], "near", f[:, 2]))
                if np.isfinite(lift - have):
                    T = T + [0, 0, float(np.clip(lift - have, 0, 0.06))]
                new.append(T)
                rep["bars"] += 1
        Y = np.concatenate([Y] + new)
        rep["crossings_whole"] = len(todo)
        rep["places"] = [[round(float(v), 1) for v in np.mean([(a + b) / 2 for a, b in t["bars"]], 0)] for t in todo][:400]
    if not gone.any() and not todo:
        return rep
    gone, metres = kerb_lines(W, centre)                          # what the new bars cut short or made longer
    W = W[~gone]
    rep["kerb_lines_m"] += round(metres)
    net.update({k: v for k, v in ((sl.WHITE, W), (sl.YELLOW, Y)) if len(v)})
    rows_name = f"{L.lv}/main/MissionGroup/{sl.GROUP}/items.level.json"
    rows = [json.loads(ln) for ln in zi.read(rows_name).decode("utf-8").splitlines() if ln.strip()]
    old, keep = {}, []
    for o in rows:
        m = re.search(r"/roads/markings_net_([-+]\d+)_([-+]\d+)\.c?dae$", o.get("shapeName", ""))
        if m:
            old[int(m.group(1)), int(m.group(2))] = o
        elif o.get("shapeName", "").lstrip("/") not in mine:
            keep.append(o)
    files, new = sl.shapes_of(L, zi, {names[m]: T for m, T in net.items()}, all(f.endswith(".cdae") for f in mine), old)
    parent = next((o["__parent"] for o in rows if "__parent" in o), "markings")
    for o in new:
        o["__parent"] = parent
    out.update({f: None for f in mine if f not in files})
    out.update(files)
    out[rows_name] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep + new) + "\n").encode("utf-8")
    return rep


def faults(root):
    """For fault_count: metres of white line that are a kerb, crossings that end in the middle of the road."""
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    walk, stones, slabs = pavements(zi, L)
    if not len(stones):
        return {"kerbs_as_lines_m": 0, "half_crossings": 0}
    T = {m: np.concatenate([np.zeros((0, 3, 3))] + [t for s in L.shapes if s.group == sl.GROUP and sl.NET_SHAPE.search(s.file) for _, t in L.tris(s, lambda k, m=m: k == m)])
         for m in (sl.WHITE, sl.YELLOW)}
    on = [sl.flat_faces(t) for s in L.shapes if s.group == "roads/surfaces" for _, t in L.tris(s, lambda m: m in CARRIAGE_MATS)]
    half = len(whole_crossings(T[sl.YELLOW], TriSurface(np.concatenate(on)), stone_points(stones))) if on and len(T[sl.YELLOW]) else 0
    return {"kerbs_as_lines_m": kerb_lines(T[sl.WHITE], in_centre(L, walk, slabs, stones))[1], "half_crossings": half}


def street_order_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    walk, stones, slabs = pavements(zi, L)
    if not len(walk) or not len(stones):
        print("street_order: no pavement with kerb stones in the level, nothing done", flush=True)
        return 0
    out = {}
    rep = paint(zi, L, stones, in_centre(L, walk, slabs, stones), out)
    rep.update(fences(zi, L, walk, stones, out))
    if out:
        write_files(zi, out)
    rep["seconds"] = round(time.time() - t0)
    print("street_order:", json.dumps({k: v for k, v in rep.items() if k != "places"}), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return 0


if __name__ == "__main__":
    street_order_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
