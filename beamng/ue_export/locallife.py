"""Local life of the map for the game (Grand-Theft-Ticino, Source/.../LocalLife) -> gameplay/{railway,lake,grotti}.json:

| file | what |
|---|---|
| `railway.json` | the Lugano - Ponte Tresa line (FLP) as the level has it, Ponte Tresa to Bioggio: the running line of the trains towards Lugano (`up`) and back (`down`, the other track in the passing loop of Magliaso), stations, level crossings with the roads they stop, pieces without rails and tunnels |
| `lake.json` | closed courses of boats over the water of the level, kept off the shore: the passenger boat with its landing stages, motor boats, sailing boats |
| `grotti.json` | a free, level place of TERRACE m for the terrace of each grotto beside its building |

    python -m ue_export.locallife <level folder> <out>/gameplay        (road_graph.json must be there already)

The rails are measured on the level's own mesh (mp_rail_head): the course from OpenStreetMap only says which way the
line goes, every STEP m the pair of rail heads crossing its normal gives the axis and the height. Positions are Unreal
centimetres (gameplay.p_ue). OpenStreetMap data (c) OpenStreetMap contributors, ODbL.
"""
import collections
import gzip
import heapq
import json
import math
import os
import re
import sys

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from . import shapes
from .gameplay import FORMAT_VERSION, _write, p_ue
from .level import Level

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562      # pipeline/config.py
STEP = 2.0                    # m between the points of the line
GAUGE = (0.95, 1.20)          # m between the middles of the two rail heads of a metre-gauge track
RAIL_START, RAIL_END = 273490203, 273490051     # OSM nodes: buffers of Ponte Tresa, the line beyond Bioggio
WATER = 270.481               # m, LagoDiLugano
TERRACE = 3.6                 # m, radius of a grotto's terrace

# name on the platform, OSM name, half length of the platform (m)
STATIONS = [("Ponte Tresa", 49), ("Caslano", 16), ("Magliaso", 30), ("Magliaso Paese", 16), ("Agno", 50),
            ("Serocca", 50), ("Bioggio", 50)]

# grotti at the places of real ones, under invented names (as the shops and petrol stations of the map)
GROTTI = [("fonti", "Grotto delle Fontane", 837273757), ("ortica", "Grotto dell'Ortica", 1420179788),
          ("lena", "Grotto Lena", 1979290046), ("sgambata", "Grotto Sgambata", 2524038993),
          ("crocevia", "Grotto del Crocevia", 4185416138), ("sasso", "Grotto Sasso Alto", 6227647535),
          ("vallone", "Grotto Vallone", 13141187052), ("collinetta", "Grotto Collinetta", 449423454),
          ("regina", "Grotto Regina", 12883379709)]


def wgs_to_local(lat, lon):
    """swisstopo's approximate formulas (about 1 m), then the level frame of pipeline/config.py."""
    p, l = (lat * 3600 - 169028.66) / 1e4, (lon * 3600 - 26782.5) / 1e4
    e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3
    n = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3
    return np.array([(e - E0) / K, (n - N0) / K])


def osm(name):
    return json.load(gzip.open(os.path.join(DATI, name)))["elements"]


def along(P):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]


def frame(X):
    U = np.gradient(X[:, :2], axis=0)
    U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-9)
    return U, np.column_stack([-U[:, 1], U[:, 0]])         # direction, left


# ------------------------------------------------------------------ railway

def osm_course(elements):
    """The course of the line in OSM from RAIL_START to RAIL_END, sidings only where there is nothing else."""
    adj, pos = collections.defaultdict(list), {}
    for e in elements:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("railway") != "narrow_gauge":
            continue
        P = [wgs_to_local(g["lat"], g["lon"]) if g else None for g in e["geometry"]]
        pos.update({n: p for n, p in zip(e["nodes"], P) if p is not None})
        for a, b in zip(e["nodes"][:-1], e["nodes"][1:]):
            if a in pos and b in pos:
                w = np.linalg.norm(pos[a] - pos[b]) * (3 if t.get("service") else 1)
                adj[a].append((b, w))
                adj[b].append((a, w))
    best, prev, heap = {RAIL_START: 0.0}, {}, [(0.0, RAIL_START)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > best[u]:
            continue
        for v, w in adj[u]:
            if d + w < best.get(v, math.inf):
                best[v], prev[v] = d + w, u
                heapq.heappush(heap, (d + w, v))
    n, out = RAIL_END, [RAIL_END]
    while n != RAIL_START:
        n = prev[n]
        out.append(n)
    return np.array([pos[n] for n in out[::-1]])


def rail_heads(level):
    tri = []
    for o in level.of_class("TSStatic"):
        name = o.get("shapeName", "")
        if "/railway/rail_" not in name:
            continue
        part = shapes.read_shape(level.shape_file(name)).get("mp_rail_head")
        if part is not None:
            tri.append((part.V + np.asarray(o.get("position", [0, 0, 0]), float))[part.T])
    return np.concatenate(tri)


def tracks_across(T, X, reach=8.0):
    """For every point of X: [(lateral offset of a track's axis, + left; height of the rail heads)]."""
    U, N = frame(X)
    c = T[:, :, :2].mean(1)
    r = np.linalg.norm(T[:, :, :2] - c[:, None], axis=2).max()
    near = cKDTree(c).query_ball_point(X[:, :2], reach + r)
    out = []
    for i, j in enumerate(near):
        rails = []
        if j:
            V = T[j] - np.r_[X[i, :2], 0.0]
            a, b = V[:, :, :2] @ U[i], V[:, :, :2] @ N[i]
            for A, B, Z in zip(a, b, V[:, :, 2]):
                if A.min() > 0 or A.max() < 0:
                    continue
                cut = [(B[u] + A[u] / (A[u] - A[v]) * (B[v] - B[u]), Z[u]) for u, v in ((0, 1), (1, 2), (2, 0))
                       if (A[u] < 0) != (A[v] < 0)]
                if len(cut) == 2 and abs(cut[0][0] - cut[1][0]) < 0.2:
                    rails.append((0.5 * (cut[0][0] + cut[1][0]), max(cut[0][1], cut[1][1])))
        rails.sort()
        merged = []
        for y, z in rails:
            if merged and y - merged[-1][0] < 0.1:
                merged[-1] = (0.5 * (merged[-1][0] + y), max(z, merged[-1][1]))
            else:
                merged.append((y, z))
        out.append([(0.5 * (p[0] + q[0]), max(p[1], q[1])) for p, q in zip(merged[:-1], merged[1:])
                    if GAUGE[0] < q[0] - p[0] < GAUGE[1]])
    return out


def follow(X, across, want, reach):
    """The track nearest to the lateral offset want (array), as points (n, 3) and a mask of the measured ones."""
    _, N = frame(X)
    lat, z = np.full(len(X), np.nan), np.full(len(X), np.nan)
    for i, tr in enumerate(across):
        if tr:
            k = min(tr, key=lambda t: abs(t[0] - want[i]))
            if abs(k[0] - want[i]) < reach:
                lat[i], z[i] = k
    ok = np.isfinite(lat)
    s = along(X)
    lat = np.interp(s, s[ok], lat[ok])
    z = np.interp(s, s[ok], z[ok])
    return np.column_stack([X[:, :2] + lat[:, None] * N, z]), ok, lat


def smooth(P, sigma):
    return np.column_stack([ndi.gaussian_filter1d(P[:, k], sigma / STEP, mode="nearest") for k in range(3)])


def resample(P, step=STEP):
    s = along(P)
    q = np.arange(0.0, s[-1], step)
    return np.column_stack([np.interp(q, s, P[:, k]) for k in range(P.shape[1])])


def runs(mask):
    e = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(e[::2], e[1::2]))


def export_railway(level, out_dir, log=print):
    elements = osm("osm_area.json.gz")
    X = resample(osm_course(elements))
    T = rail_heads(level)
    across = tracks_across(T, X)
    last = max(i for i, t in enumerate(across) if any(abs(y) < 2 for y, _ in t))
    X, across = X[:last + 1], across[:last + 1]
    main, ok, lat = follow(X, across, np.zeros(len(X)), 2.0)
    # the second track of the passing loop of Magliaso, left of the main one (towards Bioggio)
    sx = along(X)
    stop = {}
    for e in elements:
        t = e.get("tags", {})
        if t.get("railway") in ("station", "halt"):
            stop[t.get("name")] = float(sx[np.argmin(np.linalg.norm(X - wgs_to_local(e["lat"], e["lon"]), axis=1))])
    two = np.array([any(2.0 < y - l < 4.5 for y, _ in tr) for tr, l in zip(across, lat)])
    m = np.abs(sx - stop["Magliaso"]) < 700
    span = [(a, b) for a, b in runs(ndi.binary_closing(two & m, iterations=60)) if sx[a] - 1 < stop["Magliaso"] < sx[b - 1] + 1]
    a, b = span[0]
    second, ok2, _ = follow(X[a:b], across[a:b], lat[a:b] + 3.2, 1.4)
    ease = int(40 / STEP)                                   # the points where the tracks part
    up = main.copy()
    up[a:b] = second
    for i in range(ease):
        f = (i + 1) / (ease + 1)
        f = f * f * (3 - 2 * f)
        up[a + i] = main[a + i] * (1 - f) + second[i] * f
        up[b - 1 - i] = main[b - 1 - i] * (1 - f) + second[b - a - 1 - i] * f
    first = int(np.flatnonzero(ok)[0])                      # the buffers of Ponte Tresa
    main, up = smooth(main[first:], 5.0), smooth(up[first:], 5.0)
    s0 = sx[first]

    H, _, _, x0, y0, sq = level.terrain()

    def ground(p):
        return float(H[int(round((p[1] - y0) / sq)), int(round((p[0] - x0) / sq))])

    # pieces without rails in the level, split into open ones (rails are laid by the game) and tunnels
    gaps = []
    for i, j in runs(~ok[first:]):
        if (j - i) * STEP < 6:
            continue
        cover = np.median([ground(p) for p in main[i:j]]) - np.median(main[i:j, 2])
        gaps.append({"from": round(i * STEP * 100), "to": round((j - 1) * STEP * 100), "tunnel": bool(cover > 3.0)})

    # level crossings: open roads of the AI graph through the line at its height
    graph = json.load(open(os.path.join(out_dir, "road_graph.json"), encoding="utf-8"))
    tree = cKDTree(main[:, :2])
    crossings = []
    tun = [(g["from"] / 100, g["to"] / 100) for g in gaps if g["tunnel"]]
    for ei, e in enumerate(graph["edges"]):
        P = np.asarray(e["pts"], float)[:, :4] / 100 * np.array([1, -1, 1, 1])
        for p, q in zip(P[:-1], P[1:]):
            d, i = tree.query(0.5 * (p + q)[:2])
            if d > 0.5 * np.linalg.norm((q - p)[:2]) + 3:
                continue
            for k in range(max(i - 25, 0), min(i + 25, len(main) - 1)):
                A, B = main[k], main[k + 1]
                D = np.array([[q[0] - p[0], A[0] - B[0]], [q[1] - p[1], A[1] - B[1]]])
                det = np.linalg.det(D)
                if abs(det) < 1e-6:
                    continue
                u, v = np.linalg.solve(D, A[:2] - p[:2])
                if not (0 <= u < 1 and 0 <= v < 1):
                    continue
                at = p + u * (q - p)
                s = (k + v) * STEP
                if abs(at[2] - (A[2] + v * (B[2] - A[2]))) > 1.5 or any(t0 - 5 < s < t1 + 5 for t0, t1 in tun):
                    continue
                r = (q - p)[:2] / np.linalg.norm((q - p)[:2])
                crossings.append({"s": round(s * 100), "pos": p_ue(at), "road": [round(float(r[0]), 4), round(-float(r[1]), 4)],
                                  "width": round(float(at[3]) * 100), "edge": ei, "gated": bool(e["gated"])})
    crossings.sort(key=lambda c: c["s"])

    # ------ stations: middle of the platform
    lift = []
    for e in elements:
        t = e.get("tags", {})
        if e["type"] == "way" and t.get("railway") == "platform":
            q = np.array([wgs_to_local(g["lat"], g["lon"]) for g in e["geometry"] if g])
            d, i = tree.query(q)
            if d.min() < 9:
                lift.append((i[d < 14].min() * STEP, i[d < 14].max() * STEP))
    stations = []
    for name, half in STATIONS:
        c = stop[name] - s0
        near = [x for x in lift if x[0] - 40 < c < x[1] + 40 and x[1] - x[0] > 10]
        if near:
            c = float(np.median([0.5 * (x[0] + x[1]) for x in near]))
        stations.append({"name": name, "s": round(c * 100), "half": half * 100})
    end = along(main)[-1]
    data = {"format": FORMAT_VERSION, "step_cm": STEP * 100, "up": [p_ue(p) for p in up], "down": [p_ue(p) for p in main],
            "loop": [round((a - first) * STEP * 100), round((b - 1 - first) * STEP * 100)],
            "stations": stations, "crossings": crossings, "gaps": gaps}
    _write(out_dir, "railway.json", data, log)
    U, N = frame(main)
    log(f"railway: {end:.0f} m, loop {data['loop']}, stations "
        + ", ".join(f"{s['name']} {s['s'] / 100:.0f}" for s in stations) + f"; {len(crossings)} crossings; gaps {gaps}")
    return data


# ------------------------------------------------------------------ lake

LANDINGS = [("Ponte Tresa", (-648, -2700)), ("Caslano", (1222, -2424)), ("Magliaso", (2094, -1140)),
            ("Agno", (2215, 90))]
# courses by way points (level metres), each closed; kind, speed m/s
COURSES = [
    ("motor", 9.0, [(-420, -2560), (-120, -2250), (120, -2450), (-60, -2800), (-380, -2760)]),
    ("motor", 11.5, [(2300, -900), (2900, 0), (3000, -700), (2600, -1700), (2150, -1650)]),
    ("motor", 10.0, [(1500, -2250), (2250, -2350), (2500, -3000), (2300, -3500), (1900, -2900)]),
    ("motor", 7.0, [(2300, -200), (2750, 150), (2950, -300), (2500, -600)]),
    ("motor", 12.5, [(2350, -3300), (2500, -2300), (2400, -1500), (2700, -900), (2600, -2000), (2650, -3200)]),
    ("sail", 2.6, [(2500, -1300), (2900, -500), (2600, -300), (2300, -1000)]),
    ("sail", 2.2, [(1550, -2100), (2150, -2150), (2100, -2600), (1700, -2350)]),
    ("sail", 2.4, [(-350, -2450), (0, -2350), (50, -2700), (-300, -2800)]),
    ("sail", 2.8, [(2300, -3000), (2600, -2700), (2500, -3600), (2250, -3600)]),
    ("sail", 2.3, [(2350, 0), (2800, 100), (2900, -250), (2450, -350)]),
]
CLEAR = {"ship": 16.0, "motor": 35.0, "sail": 45.0}       # m kept from the shore where there is room


def moorings(level, count=7):
    """Free water beside the lake's piers, where the player finds a boat to drive: [(x, y, heading in degrees)]."""
    H, _, _, x0, y0, sq = level.terrain()
    piers = []
    for o in level.of_class("TSStatic"):
        name = o.get("shapeName", "")
        if "/lake/lake_" not in name:
            continue
        for part in shapes.read_shape(level.shape_file(name)).values():
            piers.append(part.V + np.asarray(o.get("position", [0, 0, 0]), float))
    V = np.concatenate(piers)
    V = V[(V[:, 2] > WATER - 0.5) & (V[:, 2] < WATER + 4)]
    c = 0.75
    lo = V[:, :2].min(0) - 12
    ij = ((V[:, :2] - lo) / c).astype(int)
    shape = ij.max(0) + 20
    solid = np.zeros(shape, bool)
    solid[ij[:, 0], ij[:, 1]] = True
    solid = ndi.binary_closing(solid, iterations=2)
    lab, _ = ndi.label(solid)
    size = np.bincount(lab.ravel()) * c * c
    size[0] = 0
    pier = (size >= 8)[lab]                                # the piers; smaller pieces are piles, buoys, boats
    gx, gy = lo[0] + (np.arange(shape[0]) + 0.5) * c, lo[1] + (np.arange(shape[1]) + 0.5) * c
    bed = np.asarray(H[np.ix_(np.clip(np.round((gy - y0) / sq).astype(int), 0, H.shape[0] - 1),
                              np.clip(np.round((gx - x0) / sq).astype(int), 0, H.shape[1] - 1))]).T
    ground = bed > WATER - 0.8
    free = ndi.distance_transform_edt(~(solid | ground)) * c
    d_pier, near = ndi.distance_transform_edt(~pier, return_indices=True)
    d_pier = d_pier * c
    d_land = ndi.distance_transform_edt(bed < WATER + 0.1) * c
    score = np.where((free > 2.0) & (d_pier < 3.2) & (d_land < 45), size[lab[near[0], near[1]]] ** 0.5 - d_land * 0.05, -np.inf)
    out = []
    while len(out) < count and np.isfinite(score.max()):
        i, j = np.unravel_index(np.argmax(score), score.shape)
        # along the pier: the direction with free water on both sides
        best = max(range(0, 180, 15), key=lambda a: min(
            free[np.clip(int(i + k * math.cos(math.radians(a)) / c), 0, shape[0] - 1),
                 np.clip(int(j + k * math.sin(math.radians(a)) / c), 0, shape[1] - 1)] for k in (-3.2, -1.6, 0, 1.6, 3.2)))
        ends = [free[np.clip(int(i + k * math.cos(math.radians(best)) / c), 0, shape[0] - 1),
                     np.clip(int(j + k * math.sin(math.radians(best)) / c), 0, shape[1] - 1)] for k in (9, -9)]
        if min(free[np.clip(int(i + k * math.cos(math.radians(best)) / c), 0, shape[0] - 1),
                    np.clip(int(j + k * math.sin(math.radians(best)) / c), 0, shape[1] - 1)] for k in (-3.2, 3.2)) > 1.2:
            out.append((float(gx[i]), float(gy[j]), best if ends[0] >= ends[1] else best - 180))
            far = np.hypot(gx[:, None] - gx[i], gy[None] - gy[j]) < 180
        else:
            far = np.hypot(gx[:, None] - gx[i], gy[None] - gy[j]) < 1.5
        score[far] = -np.inf
    return out


def export_lake(level, out_dir, log=print):
    H, _, _, x0, y0, sq = level.terrain()
    k = 4                                                  # 6 m cells
    c0, r1 = int((-900 - x0) / sq), int((500 - y0) / sq)
    h = np.asarray(H[:r1, c0:c0 + int(4400 / sq)])
    h = h[:h.shape[0] // k * k, :h.shape[1] // k * k].reshape(h.shape[0] // k, k, -1, k).max((1, 3))
    ox, oy, cell = x0 + c0 * sq + 1.5 * sq, y0 + 1.5 * sq, sq * k
    wet = h < WATER - 0.9
    for o in level.of_class("TSStatic"):                   # the piers of the lake and the boats moored there
        if "/lake/lake_" in o.get("shapeName", ""):
            sh = shapes.read_shape(level.shape_file(o["shapeName"]))
            for part in sh.values():
                V = part.V + np.asarray(o.get("position", [0, 0, 0]), float)
                i = np.round((V[:, 1] - oy) / cell).astype(int)
                j = np.round((V[:, 0] - ox) / cell).astype(int)
                m = (i >= 0) & (j >= 0) & (i < wet.shape[0]) & (j < wet.shape[1])
                wet[i[m], j[m]] = False
    lab, _ = ndi.label(wet)
    big = lab == np.bincount(lab[lab > 0]).argmax()
    # the edge of the terrain is not a shore, but boats turn before it
    room = ndi.distance_transform_edt(np.pad(big, 1))[1:-1, 1:-1] * cell

    def cellof(p):
        ij = np.array([round((p[1] - oy) / cell), round((p[0] - ox) / cell)], int)
        ij = np.clip(ij, 0, np.array(big.shape) - 1)
        if not big[tuple(ij)]:
            ii, jj = np.nonzero(big)
            n = np.argmin((ii - ij[0]) ** 2 + (jj - ij[1]) ** 2)
            ij = np.array([ii[n], jj[n]])
        return tuple(int(v) for v in ij)

    def leg(a, b, clear):
        a, b = cellof(a), cellof(b)
        cost = 1.0 + 6.0 * np.clip(1.0 - room / clear, 0, 1) ** 2 * 4
        best, prev, heap = {a: 0.0}, {}, [(0.0, a)]
        while heap:
            f, u = heapq.heappop(heap)
            if u == b:
                break
            g = best[u]
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    v = (u[0] + di, u[1] + dj)
                    if (di or dj) and 0 <= v[0] < big.shape[0] and 0 <= v[1] < big.shape[1] and big[v]:
                        w = g + math.hypot(di, dj) * cost[v]
                        if w < best.get(v, math.inf):
                            best[v], prev[v] = w, u
                            heapq.heappush(heap, (w + math.hypot(v[0] - b[0], v[1] - b[1]), v))
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        ij = np.array(out[::-1], float)
        return np.column_stack([ox + ij[:, 1] * cell, oy + ij[:, 0] * cell])

    def clearance(P):
        i = np.clip(np.round((P[:, 1] - oy) / cell).astype(int), 0, big.shape[0] - 1)
        j = np.clip(np.round((P[:, 0] - ox) / cell).astype(int), 0, big.shape[1] - 1)
        return room[i, j]

    def course(points, clear, sigma):
        P = np.concatenate([leg(p, q, clear)[:-1] for p, q in zip(points, points[1:] + points[:1])])
        s = np.r_[along(P), 0]
        P = np.vstack([P, P[:1]])
        s = along(P)
        q = np.arange(0, s[-1], 5.0)
        P = np.column_stack([np.interp(q, s, P[:, i]) for i in (0, 1)])
        while True:
            Q = np.column_stack([ndi.gaussian_filter1d(P[:, i], sigma / 5.0, mode="wrap") for i in (0, 1)])
            if clearance(Q).min() > 7 or sigma < 6:
                return Q
            sigma *= 0.7

    boats = []
    # the passenger boat: out along the landings and back, so its course is one closed loop
    stops = [p for _, p in LANDINGS]
    P = course(stops + stops[-2:0:-1], CLEAR["ship"], 25.0)
    names = [n for n, _ in LANDINGS]
    calls = []
    s = np.arange(len(P)) * 5.0
    lo = 0
    for n, p in list(zip(names, stops)) + list(zip(names[-2:0:-1], stops[-2:0:-1])):
        d = np.linalg.norm(P - np.asarray(p, float), axis=1)
        d[:lo] = np.inf
        ahead = np.flatnonzero(d < np.min(d[lo:lo + max(1, len(P) // 2)]) + 1.0)
        i = int(ahead[0])
        calls.append({"name": n, "s": round(float(s[i]) * 100), "off_m": round(float(d[i]), 1)})
        lo = i + 20
    boats.append({"kind": "ship", "speed": 550, "pts": [[round(x * 100), round(-y * 100)] for x, y in P], "calls": calls})
    low = [clearance(P).min()]
    for kind, v, pts in COURSES:
        Q = course(pts, CLEAR[kind], 45.0)
        low.append(clearance(Q).min())
        boats.append({"kind": kind, "speed": round(v * 100), "pts": [[round(x * 100), round(-y * 100)] for x, y in Q]})
    berths = moorings(level)
    log(f"moorings: {[(round(x), round(y), a) for x, y, a in berths]}")
    _write(out_dir, "lake.json", {"format": FORMAT_VERSION, "level_cm": round(WATER * 100, 1), "boats": boats,
                                  "moorings": [{"pos": [round(x * 100), round(-y * 100)], "yaw": -a} for x, y, a in berths]}, log)
    log("lake: " + ", ".join(f"{b['kind']} {len(b['pts']) * 5} m (shore {c:.0f} m)" for b, c in zip(boats, low)) + f"; calls {calls}")
    return boats, big, (ox, oy, cell)


# ------------------------------------------------------------------ grotti

def export_grotti(level, out_dir, log=print, debug=None):
    pois = {e["id"]: e for e in osm("osm_pois.json.gz")}
    places = {}
    for gid, name, oid in GROTTI:
        e = pois[oid]
        c = e if "lat" in e else e["center"]
        places[gid] = wgs_to_local(c["lat"], c["lon"])
    C = np.array(list(places.values()))
    R = 45.0
    # what stands within R m: triangles rasterised on a 0.5 m grid (yards and roads: "paved", all else: "solid")
    n = int(2 * R / 0.5)
    solid = {g: np.zeros((n, n), bool) for g in places}
    house = {g: np.zeros((n, n), bool) for g in places}
    paved = {g: np.full((n, n), -np.inf) for g in places}
    for o in level.of_class("TSStatic"):
        name = o.get("shapeName", "")
        if not name.startswith("/levels/") or any(x in name for x in ("/water/", "backdrop", "terrain_skin", "/groundcover/")):
            continue
        p = np.asarray(o.get("position", [0, 0, 0]), float)
        if np.linalg.norm(C - p[:2], axis=1).min() > 800:
            continue
        f = level.shape_file(name)
        if not f:
            continue
        M = np.asarray(o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]), float).reshape(3, 3).T
        road = "/roads/" in name
        for part in shapes.read_shape(f).values():
            V = (part.V * np.asarray(o.get("scale", [1, 1, 1]), float)) @ M.T + p
            c = V[part.T].mean(1)
            for g, q in places.items():
                T = V[part.T[np.hypot(c[:, 0] - q[0], c[:, 1] - q[1]) < R + 5]]
                for t in T:
                    # points every 0.4 m on the triangle
                    k = min(max(int(np.ceil(max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0])) / 0.4)), 1), 90)
                    u, v = np.meshgrid(np.linspace(0, 1, k + 1), np.linspace(0, 1, k + 1))
                    m = u + v <= 1 + 1e-9
                    S = t[0] + u[m][:, None] * (t[1] - t[0]) + v[m][:, None] * (t[2] - t[0])
                    i, j = np.floor((S[:, 1] - q[1] + R) / 0.5).astype(int), np.floor((S[:, 0] - q[0] + R) / 0.5).astype(int)
                    m = (i >= 0) & (j >= 0) & (i < n) & (j < n)
                    if road:
                        np.maximum.at(paved[g], (i[m], j[m]), S[m, 2])
                    else:
                        solid[g][i[m], j[m]] = True
                        if "/buildings/" in name or "/ristoranti/" in name:
                            house[g][i[m], j[m]] = True
    H, _, _, x0, y0, sq = level.terrain()
    graph = json.load(open(os.path.join(out_dir, "road_graph.json"), encoding="utf-8"))
    road = []
    for e in graph["edges"]:
        P = np.asarray(e["pts"], float)[:, :4] / 100 * np.array([1, -1, 1, 1])
        if np.linalg.norm(C[:, None] - P[None, :, :2], axis=2).min() > 200:
            continue
        for a, b in zip(P[:-1], P[1:]):
            k = max(1, int(np.linalg.norm((b - a)[:2])))
            road.append(np.column_stack([a + np.linspace(0, 1, k + 1)[:, None] * (b - a), np.full(k + 1, float(e["gated"]))]))
    road = np.concatenate(road)
    trees = []
    for f in level.forest_files():
        if any(x in os.path.basename(f) for x in ("guardrail", "fern", "grass", "groundcover")):
            continue
        with open(f, encoding="utf-8") as h:
            q = np.array(re.findall(r'"pos": ?\[([-0-9.eE]+), ?([-0-9.eE]+)', h.read()), float).reshape(-1, 2)
        trees += [q[np.abs(q - c).max(1) < R] for c in C]
    trees = np.concatenate(trees) if trees else np.zeros((0, 2))
    park = json.load(open(os.path.join(out_dir, "parking.json"), encoding="utf-8"))["spots"] \
        if os.path.exists(os.path.join(out_dir, "parking.json")) else []
    park = np.array([[p[0] / 100, -p[1] / 100] for p in park]).reshape(-1, 2)
    ax = (np.arange(n) + 0.5) * 0.5 - R
    dx, dy = np.meshgrid(ax, ax)
    out = []
    for gid, name, _ in GROTTI:
        q = places[gid]
        X, Y = q[0] + dx, q[1] + dy
        g = H[np.clip(((Y - y0) / sq).round().astype(int), 0, len(H) - 1), np.clip(((X - x0) / sq).round().astype(int), 0, len(H) - 1)]
        top = np.where(paved[gid] > g - 0.5, paved[gid], g)
        disc = np.hypot(*np.meshgrid(np.arange(-8, 9), np.arange(-8, 9))) * 0.5 <= TERRACE
        rough = ndi.maximum_filter(top, footprint=disc) - ndi.minimum_filter(top, footprint=disc)
        free = ndi.distance_transform_edt(~solid[gid]) * 0.5
        d_house = ndi.distance_transform_edt(~house[gid]) * 0.5
        near = road[np.linalg.norm(road[:, :2] - q, axis=1) < R + 40]
        dr, ir = cKDTree(near[:, :2]).query(np.column_stack([X.ravel(), Y.ravel()]))
        edge = (dr - near[ir, 3] / 2).reshape(X.shape)
        dt = cKDTree(trees).query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(X.shape) if len(trees) else np.full(X.shape, 99.0)
        dp = cKDTree(park).query(np.column_stack([X.ravel(), Y.ravel()]))[0].reshape(X.shape)
        best = None
        for slack in (1.0, 0.85, 0.7):
            good = (free > TERRACE * slack) & (edge > TERRACE + 0.8) & (dt > TERRACE * slack) & (dp > TERRACE + 2.6) & (rough < 0.9 / slack)
            if good.any():
                score = np.where(good, rough * 6 + np.maximum(d_house - TERRACE, 0) * 0.5 + np.maximum(edge - 12, 0) * 0.25
                                 + np.maximum(np.hypot(dx, dy) - 12, 0) * 0.35, np.inf)
                best = np.unravel_index(np.argmin(score), score.shape)
                break
        if best is None:
            log(f"  grotto {name}: no free place")
            continue
        x, y = X[best], Y[best]
        z = float(ndi.maximum_filter(top, footprint=disc)[best])
        rp = near[np.argmin(np.linalg.norm(near[:, :2] - (x, y), axis=1))]
        out.append({"id": gid, "name": name, "pos": p_ue((x, y, z)), "drop_cm": round(float(rough[best]) * 100),
                    "yaw": round(math.degrees(math.atan2(-(rp[1] - y), rp[0] - x)), 1), "road": p_ue(rp[:3]),
                    "scale": slack})
        log(f"  grotto {name}: {x:.0f}, {y:.0f}, uneven {rough[best]:.2f} m, house {d_house[best]:.1f} m, road {edge[best]:.1f} m")
        if debug is not None:
            debug[gid] = (q, (x, y), solid[gid], house[gid], paved[gid])
    _write(out_dir, "grotti.json", {"format": FORMAT_VERSION, "grotti": out}, log)
    return out


def export_locallife(level, out_dir, log=print):
    export_railway(level, out_dir, log)
    export_lake(level, out_dir, log)
    export_grotti(level, out_dir, log)


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True)
    export_locallife(Level(sys.argv[1]), sys.argv[2])
