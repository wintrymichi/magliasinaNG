"""The middles of the roundabouts as smooth planted islands (2027-01-02, michi: "puoi fixxarmi anche le rotonde pls"). Ticino zones only,
on the finished level.

roundabouts.py laid the green middle on the highest ground vertex round every point, so that no ground came through it. The ground there is the
survey's small mound in steps of 1.5 m, and the green became a heap of broken faces with edges up to 80 degrees steep; its rim and the ring of setts went up and
down with it. Here, for every middle that step made (art/shapes/roads/roundabouts*):
- the plane is read from the foot of the kerb round the setts, which follows the asphalt;
- ring of setts, kerb and green are made again on that plane: the green is one even dome, as high as the mound that was there, within DOME;
- the ground under it goes down below the new faces (it is only ever lowered);
- plants, signs and lamps that stood on the old green stand on the new one;
- a green with next to nothing on it gets low shrubs, in a group or in a ring, in two kinds (the level's own forest types): none is high enough to hide a car
  on the other side.
A middle where a hand-made place has a floor or a monument of its own (Cadenazzo, Manno) stays as it is.

A second run finds the domes and changes nothing. Also swap_buildings.py (steps=round_greens).
    python round_greens.py <folder that holds levels/> [report.json]
"""
import hashlib
import json
import math
import os
import re
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

import bng
import level_shapes as ls
from clean_ground import kind
from config import LEVEL_NAME

GROUP = "roads/roundabouts"
GREEN, SETTS, KERB = "mp_rb_grass", "mp_island_top", "mp_island_kerb"
APRON_H, GREEN_H, KERB_DOWN = 0.04, 0.16, 0.10        # m over the plane of the asphalt, as in roundabouts.py
DOME = 0.045, 0.11               # of the radius: the height of the dome, at least and at most ...
DOME_MAX = 0.75                  # ... and never over this (m)
SETTS_DOME = 0.03                # of the radius: a small middle that is all setts
SEG, SEG_FAR = 72, 36
RINGS = (0.0, 0.12, 0.25, 0.38, 0.5, 0.61, 0.71, 0.8, 0.88, 0.95, 1.0)      # of the radius: closer together where the dome bends down
GRASS_UV, SETTS_UV = 2.0, 1.5    # m per texture tile, as in roundabouts.py
UNDER = 0.15                     # m the ground stays below the new faces
STANDS = 0.7                     # m a thing's foot may be off the old green and still stand on it
SMALL = 3.0                      # m: a shape wider than this is no thing that stands there
HAND = 1.0                       # m2 of faces of a hand-made place over the green that keep it as it is
STEEP = 30.0                     # degrees: for the count, a green face steeper than this
PLANTED_R = 3.3                  # m: a smaller green is only lawn
PLANTS = 3                       # things that make a green planted already
SHRUBS = {"generibush_small": (0.55, 0.85), "fluffy_bush": (0.6, 0.95)}      # forest type: how high (m)
TUFTS = "edge_"


def u01(*key):
    return int(hashlib.md5(":".join(map(str, key)).encode()).hexdigest()[:8], 16) / 2 ** 32


def dome(t):
    """0..1 over the relative radius t: flat in the middle, running out at the rim at an even slope without a step."""
    t = np.clip(t, 0, 1)
    return (1 - t * t) ** 1.25


def middles(parts):
    """The roundabouts in the triangles of one shape, [(material, T (k, 3, 3))]: [dict(c, R, rg (0: all setts), plane (a, b, h at c), old: the
    triangles on top)]. What is joined in plan is one."""
    T = np.concatenate([t for m, t in parts if m in (GREEN, SETTS, KERB)] or [np.zeros((0, 3, 3))])
    M = np.concatenate([np.full(len(t), m, object) for m, t in parts if m in (GREEN, SETTS, KERB)] or [np.zeros(0, object)])
    if not len(T):
        return []
    k = ls.places(T.reshape(-1, 3)[:, :2], 100).reshape(-1, 3)
    n = int(k.max()) + 1
    g = coo_matrix((np.ones(2 * len(k), bool), (np.r_[k[:, 0], k[:, 1]], np.r_[k[:, 1], k[:, 2]])), shape=(n, n))
    lab = connected_components(g, directed=False)[1][k[:, 0]]
    out = []
    for i in np.unique(lab):
        t, m = T[lab == i], M[lab == i]
        q = t.reshape(-1, 3)
        c = (q[:, :2].min(0) + q[:, :2].max(0)) / 2
        r = np.hypot(*(q[:, :2] - c).T)
        R = float(r.max())
        rim = q[(r > R - 0.05)]
        if not (m == KERB).any() or len(rim) < 3 * 24 or np.ptp(rim[:, 0]) < 1.9 * R or np.ptp(rim[:, 1]) < 1.9 * R:
            continue                                                       # not a ring of roundabouts.py
        # the lowest point at every place of the rim is the foot of the kerb, KERB_DOWN under the asphalt's plane
        p = ls.places(rim[:, :2], 50)
        foot = np.full(p.max() + 1, np.inf)
        np.minimum.at(foot, p, rim[:, 2])
        at = np.zeros((len(foot), 2))
        at[p] = rim[:, :2]
        A = np.c_[at - c, np.ones(len(at))]
        keep = np.ones(len(at), bool)
        for _ in range(3):
            co = np.linalg.lstsq(A[keep], foot[keep], rcond=None)[0]
            e = np.abs(A @ co - foot)
            keep = e < max(0.03, 2.5 * float(np.median(e[keep])))
        green = t[m == GREEN].reshape(-1, 3)
        rg = float(np.hypot(*(green[:, :2] - c).T).max()) if len(green) else 0.0
        out.append({"c": c, "R": R, "rg": rg, "plane": (co[0], co[1], co[2] + KERB_DOWN), "old": t[m != KERB], "green": t[m == GREEN]})
    return out


def on_plane(d, P):
    a, b, h = d["plane"]
    return h + a * (P[..., 0] - d["c"][0]) + b * (P[..., 1] - d["c"][1])


def height_of(d):
    """How high the dome gets: the old mound in the middle, within the limits."""
    r = d["rg"] or d["R"]
    if not d["rg"]:
        return SETTS_DOME * r
    q = d["green"].reshape(-1, 3)
    return float(np.clip(np.percentile(q[:, 2] - on_plane(d, q) - GREEN_H, 90), DOME[0] * r, min(DOME[1] * r, DOME_MAX)))


def surface(d, P):
    """The height of the new faces at the points P (n, 2) (nan: outside)."""
    r = np.hypot(*(np.asarray(P, float) - d["c"]).T)
    z, rg = on_plane(d, np.asarray(P, float)), d["rg"]
    top = d["up"] * dome(r / (rg or d["R"]))
    z = z + (np.where(r <= rg, GREEN_H + top, APRON_H) if rg else APRON_H + top)
    return np.where(r <= d["R"], z, np.nan)


def faces(d, seg=SEG):
    """The new faces of a middle as soup: [(material, P (3k, 3), N, UV)], counter-clockwise."""
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    e = np.c_[np.cos(a), np.sin(a)]
    rg, R, c = d["rg"], d["R"], d["c"]
    slope = np.array(d["plane"][:2])

    def top(radii, mat, lift, up, uv):
        r = np.asarray(radii)[:, None, None] * e[None]                     # (rings, seg, 2)
        x, edge = c + r, radii[-1]
        t = np.hypot(r[..., 0], r[..., 1]) / edge
        z = on_plane(d, x) + lift + up * dome(t)
        # the slope of the dome, along the radius
        g = up * -2.5 * t / edge * np.sqrt(np.maximum(1 - t * t, 0)) ** 0.5
        n = np.concatenate([-(slope + g[..., None] * e[None]), np.ones(t.shape + (1,))], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        V = np.concatenate([x, z[..., None]], -1)
        i, j = np.meshgrid(np.arange(len(radii) - 1), np.arange(seg), indexing="ij")
        i, j, k = i.ravel(), j.ravel(), (j.ravel() + 1) % seg
        corner = [(i, j), (i + 1, j), (i + 1, k)], [(i, j), (i + 1, k), (i, k)]
        keep = [np.ones(len(i), bool), np.asarray(radii)[i] > 1e-6]        # the middle point has one triangle a step
        P, N = (np.concatenate([np.stack([W[q] for q in w], 1)[s] for w, s in zip(corner, keep)]).reshape(-1, 3) for W in (V, n))
        return mat, P, N, P[:, :2] / uv

    def wall(r, lo, hi):
        x = c + r * e
        base = on_plane(d, x)
        u = a * r
        A, B = np.c_[x, base + lo], np.c_[x, base + hi]
        k = np.roll(np.arange(seg), -1)
        u2 = np.r_[u[1:], 2 * np.pi * r]
        P = np.stack([B, A[k], A, B, B[k], A[k]], 1).reshape(-1, 3)[:, :]
        P = P.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
        n = np.c_[e, np.zeros(seg)]
        N = np.stack([n, n[k], n, n, n[k], n[k]], 1).reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
        h = np.full(seg, hi - lo)
        U = np.stack([np.c_[u, h], np.c_[u2, 0 * h], np.c_[u, 0 * h], np.c_[u, h], np.c_[u2, h], np.c_[u2, 0 * h]], 1)
        return KERB, P, N, U.reshape(-1, 3, 2)[:, ::-1].reshape(-1, 2)

    rings = np.array(RINGS)
    if not rg:
        return [top(rings * R, SETTS, APRON_H, d["up"], SETTS_UV), wall(R, -KERB_DOWN, APRON_H)]
    return [top(rings * rg, GREEN, GREEN_H, d["up"], GRASS_UV), top(np.array([rg, R]), SETTS, APRON_H, 0.0, SETTS_UV),
            wall(R, -KERB_DOWN, APRON_H), wall(rg, APRON_H, GREEN_H)]


def renew(zi, s, found):
    """The file of a shape with the middles `found` made again."""
    def change(W, T, M, finest, N, U):
        mid = W[T].mean(1)[:, :2]
        keep, P2, N2, U2, tri, src = np.ones(len(T), bool), [], [], [], [], []
        for d in found:
            mine = np.hypot(*(mid - d["c"]).T) < d["R"] + 0.05
            if not mine.any():
                continue
            first = {m: int(np.flatnonzero(mine & (M == m))[0]) for m in np.unique(M[mine].astype(str))}
            keep &= ~mine
            for m, p, n, u in faces(d, SEG if finest else SEG_FAR):
                f = first.get(m, next(iter(first.values())))
                P2.append(p), N2.append(n), U2.append(u), tri.append(np.full(len(p) // 3, f)), src.append(np.full(len(p), T[f, 0]))
        if keep.all():
            return None
        n = sum(map(len, P2))
        new = ls.New(np.concatenate(src), np.concatenate(P2), np.concatenate(N2), np.concatenate(U2), np.arange(n).reshape(-1, 3), np.concatenate(tri), corners=3)
        return np.zeros(len(W)), None, keep, new
    return ls.mended(zi, s, change)


def done(d):
    """Is the middle the even dome already?"""
    q = d["old"].reshape(-1, 3)
    r = np.hypot(*(q[:, :2] - d["c"]).T)
    rg = d["rg"]
    edge = rg or d["R"]
    q = q[r <= edge - 0.01] if rg else q
    r = np.hypot(*(q[:, :2] - d["c"]).T)
    z = q[:, 2] - on_plane(d, q) - (GREEN_H if rg else APRON_H)
    k = dome(r / edge)
    up = float((z * k).sum() / max((k * k).sum(), 1e-9))
    return up > 0.02 * edge and float(np.abs(z - up * k).max()) < 0.02


def steep(d):
    n = ls.normals_of(d["old"])
    return int((np.abs(n[:, 2]) < math.cos(math.radians(STEEP))).sum())


def all_middles(L):
    """[(shape, middle)] of the level."""
    return [(s, d) for s in L.shapes if s.group == GROUP and not os.path.basename(s.file).startswith("roundabout_fill") for d in middles(L.tris(s))]


def made_by_hand(L, found):
    """Which middles a hand-made place has built on (bool for each)."""
    out = np.zeros(len(found), bool)
    for s in L.shapes:
        if kind(s.group) not in ("place", "house") or len(found) == 0:
            continue
        b = L.bounds(s)
        near = [] if b is None else [i for i, (_, d) in enumerate(found) if not out[i] and (b[0][:2] < d["c"] + d["R"]).all() and (b[1][:2] > d["c"] - d["R"]).all()]
        if not near:
            continue
        T = np.concatenate([t for _, t in L.tris(s)] or [np.zeros((0, 3, 3))])
        area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
        mid = T.mean(1)
        for i in near:
            d = found[i][1]
            k = np.hypot(*(mid[:, :2] - d["c"]).T) < d["R"] - 0.3
            out[i] = (area[k] * (np.abs(mid[k, 2] - on_plane(d, mid[k])) < 4)).sum() > HAND
    return out


def lifts(found, P):
    """How far the things whose feet are at P (n, 3) go up or down, and which middle each stands on (-1: none)."""
    dz, of = np.zeros(len(P)), np.full(len(P), -1)
    for i, (_, d) in enumerate(found):
        k = np.flatnonzero(np.hypot(*(P[:, :2] - d["c"]).T) < d["R"] - 0.02)
        if not len(k):
            continue
        face, _, over = ls.on_faces(P[k], d["old"], -STANDS, STANDS, 0.02)
        k, over = k[face >= 0], over[face >= 0]
        dz[k], of[k] = surface(d, P[k, :2]) - (P[k, 2] - over), i
    return dz, of


def things(zi, lv, L, found, out):
    """Moves what stands on the middles; counts the plants and things of each. -> (moved, [count])"""
    count, moved = np.zeros(len(found), int), 0
    wide = {}
    for s in L.shapes:
        b = L.bounds(s)
        wide[s.file] = 99.0 if b is None else float(np.ptp([b[0][:2], b[1][:2]], axis=0).max())
    for name in zi.namelist():
        forest = re.fullmatch(re.escape(lv) + r"/forest/[^/]+\.forest4\.json", name)
        if not forest and not (name.endswith("/items.level.json") and re.search(r"/MissionGroup/(props|signs)", name)):
            continue
        lines = [r for r in zi.read(name).decode("utf-8").splitlines() if r.strip()]
        key = "pos" if forest else "position"
        objs, at = [], []
        for i, r in enumerate(lines):
            o = json.loads(r)
            p = o.get(key)
            if not isinstance(p, list) or len(p) != 3 or not forest and wide.get(o.get("shapeName", "").lstrip("/"), 0.0) > SMALL:
                continue
            objs.append((i, o)), at.append(p)
        if not at:
            continue
        dz, of = lifts(found, np.array(at, float))
        if not os.path.basename(name).startswith(TUFTS):
            np.add.at(count, of[of >= 0], 1)
        hit = np.flatnonzero(np.abs(dz) > 0.005)
        for k in hit:
            i, o = objs[k]
            o[key][2] = round(float(o[key][2]) + float(dz[k]), 3)
            lines[i] = json.dumps(o, separators=(",", ":"))
        if len(hit):
            moved += len(hit)
            out[name] = ("\n".join(lines) + "\n").encode("utf-8")
    return moved, count


def planting(d, types):
    """[(type, x, y, yaw, height in m)]: low shrubs on a bare green, a group in the middle or a ring round it, the same at every run."""
    x, y = (round(float(v)) for v in d["c"])
    u = lambda *k: u01(x, y, *k)
    rg, out = d["rg"], []
    if rg < PLANTED_R or not types:
        return out
    main, other = (types * 2)[:2] if u("kind") < 0.5 else (types * 2)[:2][::-1]

    def put(t, r, a, k):
        lo, hi = SHRUBS[t]
        out.append((t, *(d["c"] + r * np.array([math.cos(a), math.sin(a)])), 2 * math.pi * u("turn", k), lo + (hi - lo) * u("high", k)))
    if rg > 4.2 and u("form") < 0.5:                                       # a ring, and a few of the other kind inside
        r = 0.55 * rg
        n = int(2 * math.pi * r / 1.25)
        for k in range(n):
            put(main, r + 0.12 * (u("r", k) - 0.5), 2 * math.pi * (k + 0.25 * u("a", k)) / n, k)
        for k in range(3):
            put(other, 0.16 * rg, 2 * math.pi * (k + u("in")) / 3, n + k)
    else:                                                                  # a group: one, then rings of six and more, looser outwards
        put(other, 0.0, 0.0, 0)
        k = 1
        for j, r in enumerate(np.arange(1.15, 0.5 * rg + 0.3, 1.15)):
            n = int(5.2 * (j + 1))
            for i in range(n):
                if j and u("gap", k) < 0.3:
                    k += 1
                    continue
                put(main, r + 0.35 * (u("r", k) - 0.5), 2 * math.pi * (i + 0.5 * u("a", k)) / n, k)
                k += 1
    return out


def plant(zi, lv, found, count, out):
    """The shrubs into the forest files. -> (greens planted, shrubs)"""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "asset_bounds.json"), encoding="utf-8") as f:
        bounds = json.load(f)
    managed = json.loads(zi.read(f"{lv}/art/forest/managedItemData.json"))
    size = {}
    for t in SHRUBS:
        b = bounds.get(managed.get(t, {}).get("shapeFile", ""))
        if b:
            size[t] = float(b[0][2]), float(b[1][2])                       # the foot of its model and its top
    rows, greens = {}, 0
    for (_, d), n in zip(found, count):
        new = planting(d, sorted(size)) if n < PLANTS else []
        greens += bool(new)
        for t, x, y, yaw, h in new:
            k = h / size[t][1]
            z = float(surface(d, np.array([[x, y]]))[0]) - 0.03
            rows.setdefault(t, []).append(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in (x, y, z)], "rotationMatrix": bng.rot_local_x_to(yaw),
                                                      "scale": round(k, 4), "type": t}, separators=(",", ":")))
    for t, new in rows.items():
        name = f"{lv}/forest/{t}.forest4.json"
        old = out[name].decode("utf-8") if name in out else zi.read(name).decode("utf-8") if name in zi.NameToInfo else ""
        out[name] = (old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(new) + "\n").encode("utf-8")
    return greens, sum(map(len, rows.values()))


def lower(ter, found):
    """The ground with the vertices under the new faces below them, and how many went down."""
    q, n = ter.q.copy(), 0
    for _, d in found:
        R = d["R"]
        c0, r0 = (int((d["c"][i] - R - (ter.x0, ter.y0)[i]) / ter.sq) for i in (0, 1))
        m = int(2 * R / ter.sq) + 3
        r0, c0 = max(r0, 0), max(c0, 0)
        w = q[r0:r0 + m, c0:c0 + m]
        r, c = np.mgrid[r0:r0 + w.shape[0], c0:c0 + w.shape[1]]
        P = np.stack([ter.x0 + c * ter.sq, ter.y0 + r * ter.sq], -1).reshape(-1, 2)
        # the plane of the setts, not the dome: a square's straight edge cuts under a dome
        z = on_plane(d, P).reshape(w.shape) - UNDER
        k = (np.hypot(*(P - d["c"]).T) < R).reshape(w.shape) & (ter.z0 + w * (ter.maxh / 65535) > z)
        n += int(k.sum())
        w[k] = np.clip(np.floor((z[k] - ter.z0) / ter.maxh * 65535), 0, 65535).astype("<u2")
    return q, n


def faults(root):
    """For fault_count: green middles of broken faces (those on which a hand-made place has built are left out), and the steep faces in them."""
    zi = bng.LevelFiles(root)
    L = ls.LevelShapes(zi, f"levels/{LEVEL_NAME}")
    found = all_middles(L)
    hand = made_by_hand(L, found)
    n = [steep(d) for (_, d), h in zip(found, hand) if not h]
    return {"broken_round_greens": sum(1 for v in n if v), "steep_green_faces": sum(n)}


def round_greens_step(root, report=None):
    t0 = time.time()
    zi, lv = bng.LevelFiles(root), f"levels/{LEVEL_NAME}"
    L = ls.LevelShapes(zi, lv)
    every = all_middles(L)
    hand = made_by_hand(L, every)
    found = [q for q, h in zip(every, hand) if not h and not done(q[1])]
    rep = {"middles": len(every), "by_hand": int(hand.sum()), "renewed": len(found), "steep_before": sum(steep(d) for _, d in found)}
    if found:
        for _, d in found:
            d["up"] = height_of(d)
        out = {}
        for s in {id(s): s for s, _ in found}.values():
            data = renew(zi, s, [d for t, d in found if t is s])
            if data is not None:
                out[s.file] = data
        rep["moved"], count = things(zi, lv, L, found, out)
        rep["planted"], rep["shrubs"] = plant(zi, lv, found, count, out)
        ter = ls.Terrain(zi, lv)
        q, rep["ground_lowered"] = lower(ter, found)
        if rep["ground_lowered"]:
            out[ter.name] = ter.file(q)
        ls.write_files(zi, out)
        rep["list"] = [{"x": round(float(d["c"][0]), 1), "y": round(float(d["c"][1]), 1), "r": round(d["rg"] or d["R"], 2), "up": round(d["up"], 2), "steep": steep(d)} for _, d in found]
    rep["seconds"] = round(time.time() - t0, 1)
    print("round_greens:", json.dumps({k: v for k, v in rep.items() if k != "list"}), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    round_greens_step(os.path.abspath(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
