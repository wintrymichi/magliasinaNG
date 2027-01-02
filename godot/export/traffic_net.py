"""The road network of the game's traffic: one file for all Ticino, apart from the zone packs.

Reads the level's own AI roads and signals (`ai/roads.json`, `ai/signals.json` in ticino_base_1.zip: swissTLM3D geometry, one-way
streets, limits, lights and give-way points of OpenStreetMap) and writes `godot/game/traffic/ticino.net`: lanes, the curves
across the junctions, who gives way to whom, the lights' times, how many cars an hour use each piece, and the way to the customs.

    python godot/export/traffic_net.py <roads.json> <signals.json> [--out <file>] [--report <json>]

Needs numpy, scipy, numba. About two minutes. The format is in write() and in game/traffic/traffic_net.gd.

The zones gate every road that a zone alone gives no way back from (near a border of the zones that is nearly all: all of Ponte
Tresa and Caslano), so `gatedRoad` is not looked at; narrow, steep and closed roads are left out here.
"""
import argparse
import gzip
import json
import math
import os
import struct
import sys
import time

import numpy as np
from numba import njit
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = 1
ALONE = 7.0                     # m: a light further than this from a junction gets a node of its own, so that the cars stop at its line
MIN_DRIV, Z_MIN = 0.25, -100.0
JOIN, JOIN_DZ = 0.1, 0.6
LOOSE_JOIN = 6.0            # m: an end that meets nothing, on the nearest other end (tunnel mouths)
MIN_W, STEEP = 2.9, 0.24
LAT_ACC, BRAKE = 2.4, 2.0   # m/s2: how a normal driver takes bends
SLOWEST = 2.6               # m/s, the tightest turn
TOUCH = 1.95                # m: two ways across a junction nearer than this cannot be used together
PEAK_TRIPS = 62000.0        # trips an hour that start in all the network at the peak
FLOW_STEP = 24              # one link in so many is a start of trips (the others get theirs through it)
# customs: name, where the road leaves the map (BeamNG x, y), the post (None: 45 m before that), cars an hour that get through, wanted
# at the peak, metres of queue on this side in the evening
CUSTOMS = [
    ("Ponte Tresa", (-756.5, -2783.3), (-710.2, -2740.0), 620.0, 900.0, 3200.0),
    ("Fornasette", (-6318.0, 70.0), (-6288.0, 31.0), 420.0, 420.0, 400.0),
    ("Cremenaga", (-4749.2, -230.2), None, 260.0, 200.0, 120.0),
    ("Gandria", (11953.0, 3168.0), None, 500.0, 450.0, 300.0),
    ("Chiasso strada", (13204.0, -17510.0), None, 700.0, 700.0, 700.0),
    ("Chiasso Brogeda", (13485.0, -16497.0), None, 1800.0, 2200.0, 1000.0),
    ("Stabio Gaggiolo", (3762.0, -16656.0), None, 650.0, 750.0, 1400.0),
    ("Brusino", (3847.0, -8631.0), None, 260.0, 220.0, 150.0),
    ("Dirinella", (-8951.0, 12321.0), None, 260.0, 200.0, 150.0),
    ("Brissago", (-13543.0, 12001.0), None, 350.0, 300.0, 250.0),
    ("Camedo", (-20934.0, 17788.0), None, 200.0, 120.0, 0.0),
]
QUIET = 4.0                 # cars an hour at the peak: small streets with fewer are left out of the file


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- the graph of the roads
def cum(P):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P[:, :3], axis=0), axis=1))])


def keep_road(o):
    if len(o.get("nodes") or ()) < 2 or o.get("drivability", 1) < MIN_DRIV:
        return False
    N = np.array([n[:4] for n in o["nodes"]], float)
    # past an island a main road is two lanes of 2.7 m
    if N[:, 2].min() <= Z_MIN or np.median(N[:, 3]) < (2.0 if o.get("oneWay") or o.get("drivability", 1) >= 0.75 else MIN_W):
        return False
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(N[:, :2], axis=0).T))])
    if s[-1] < 12:
        return s[-1] > 0.05
    t = np.arange(0, s[-1], 1.0)
    z = np.interp(t, s, N[:, 2])
    return float(np.abs(z[10:] - z[:-10]).max(initial=0)) <= STEEP * 10


def lanes(o, w):
    """(lanes along, lanes against, turned round)."""
    fast = float(o.get("speedLimit") or 0) >= 21.0
    if o.get("oneWay"):
        n = 2 if fast and w >= 6.6 else 1
        if o.get("autoLanes", True) is False and fast:
            n = max(1, int(o.get("lanesRight") or 1))
        return min(n, max(1, int(w / 2.9))), 0, bool(o.get("flipDirection"))
    return 1, 1, False


def chains(roads):
    """Roads joined at their ends, cut where they meet: [{P (x, y, z, w), a, b, ...}], node places."""
    P = np.array([n[:4] for o in roads for n in o["nodes"]], float)
    cnt = np.array([len(o["nodes"]) for o in roads])
    start = np.concatenate([[0], np.cumsum(cnt)])
    owner = np.repeat(np.arange(len(roads)), cnt)
    end = np.zeros(len(P), bool)
    end[start[:-1]] = end[start[1:] - 1] = True
    pr = cKDTree(P[:, :2]).query_pairs(JOIN, output_type="ndarray")
    a, b = pr[:, 0], pr[:, 1]
    ok = (end[a] | end[b]) & (np.abs(P[a, 2] - P[b, 2]) < JOIN_DZ) & (owner[a] != owner[b])
    pairs = pr[ok]
    met = np.zeros(len(P), bool)
    met[pairs.ravel()] = True
    e = np.flatnonzero(end)
    tr = cKDTree(P[e, :2])
    extra = []
    for i in np.flatnonzero(end & ~met):
        c = [e[j] for j in tr.query_ball_point(P[i, :2], LOOSE_JOIN)]
        c = [j for j in c if owner[j] != owner[i] and abs(P[j, 2] - P[i, 2]) < 2.0]
        if c:
            extra.append((i, min(c, key=lambda j: float(np.hypot(*(P[j, :2] - P[i, :2]))))))
    if extra:
        pairs = np.concatenate([pairs, np.array(extra)])
    n, lab = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(P),) * 2), directed=False)
    size = np.bincount(lab, minlength=n)
    N = np.stack([np.bincount(lab, P[:, k], n) / size for k in range(3)], 1)
    fixed = np.zeros(n, bool)
    fixed[lab[end]] = True
    fixed[size > 1] = True
    out = []
    for k, o in enumerate(roads):
        idx = np.arange(start[k], start[k + 1])
        Q = P[idx].copy()
        Q[:, :3] = N[lab[idx]]
        cuts = [0] + [i for i in range(1, len(idx) - 1) if fixed[lab[idx[i]]]] + [len(idx) - 1]
        w = float(np.median(Q[:, 3]))
        along, against, turned = lanes(o, w)
        for i0, i1 in zip(cuts, cuts[1:]):
            R = Q[i0:i1 + 1]
            R = R[np.concatenate([[True], np.hypot(*np.diff(R[:, :2], axis=0).T) > 0.05])]
            na, nb = int(lab[idx[i0]]), int(lab[idx[i1]])
            if len(R) < 2 or na == nb and cum(R)[-1] < 25:
                continue
            if turned:
                R, na, nb = R[::-1], nb, na
            out.append({"P": R, "a": na, "b": nb, "along": along, "against": against, "driv": float(o["drivability"]),
                        "limit": float(o.get("speedLimit") or 13.9), "tunnel": o.get("g") == "tunnels", "name": o["name"]})
    return merge(out), N


def merge(ch):
    """Two pieces that only go on into each other become one."""
    at = {}
    for i, c in enumerate(ch):
        for n in (c["a"], c["b"]):
            at.setdefault(n, []).append(i)
    alive = [True] * len(ch)
    for n, who in list(at.items()):
        who = [i for i in at[n] if alive[i]]
        if len(who) != 2 or who[0] == who[1]:
            continue
        c, d = ch[who[0]], ch[who[1]]
        same = all(c[k] == d[k] for k in ("along", "against", "driv", "tunnel")) and abs(c["limit"] - d["limit"]) < 0.5
        if not same or c["a"] == c["b"] or d["a"] == d["b"]:
            continue
        if c["b"] != n:
            if d["b"] == n:
                c, d = d, c
                who = who[::-1]
            elif c["against"] == 0:
                continue
            else:
                c = dict(c, P=c["P"][::-1], a=c["b"], b=c["a"])
        if d["a"] != n:
            if d["against"] == 0:
                continue
            d = dict(d, P=d["P"][::-1], a=d["b"], b=d["a"])
        if c["b"] != n or d["a"] != n or c["a"] == d["b"]:
            continue
        ch[who[0]] = dict(c, P=np.concatenate([c["P"], d["P"][1:]]), b=d["b"])
        alive[who[1]] = False
        at[d["b"]] = [who[0] if i == who[1] else i for i in at[d["b"]]]
    return [c for c, k in zip(ch, alive) if k]


def split_at(ch, N, places):
    """A node on the road at each of the places ([x, y], ...): lights and customs away from a junction. Returns (chains, N, node of each)."""
    N = [tuple(p) for p in N]
    nodes = []
    for x, y in places:
        best = None
        for i, c in enumerate(ch):
            P = c["P"]
            if P[:, 0].min() - 15 > x or P[:, 0].max() + 15 < x or P[:, 1].min() - 15 > y or P[:, 1].max() + 15 < y:
                continue
            A, B = P[:-1, :2], P[1:, :2]
            d = B - A
            t = np.clip(((np.array([x, y]) - A) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
            q = A + d * t[:, None]
            r = np.hypot(q[:, 0] - x, q[:, 1] - y)
            k = int(r.argmin())
            if r[k] < 12 and (best is None or r[k] < best[0]):
                best = (r[k], i, k, t[k])
        if best is None:
            nodes.append(-1)
            continue
        _, i, k, t = best
        c = ch[i]
        q = c["P"][k] + (c["P"][k + 1] - c["P"][k]) * t
        s = cum(c["P"])
        here = s[k] + (s[k + 1] - s[k]) * t
        if here < 6:
            nodes.append(c["a"])
            continue
        if s[-1] - here < 6:
            nodes.append(c["b"])
            continue
        N.append(tuple(q[:3]))
        n = len(N) - 1
        one, two = c["P"][:k + 1], c["P"][k + 1:]
        one = one[:-1] if np.hypot(*(one[-1, :2] - q[:2])) < 0.05 else one
        two = two[1:] if np.hypot(*(two[0, :2] - q[:2])) < 0.05 else two
        ch[i] = dict(c, P=np.concatenate([one, q[None]]), b=n)
        ch.append(dict(c, P=np.concatenate([q[None], two]), a=n))
        nodes.append(n)
    return ch, np.array(N), nodes


def rings(ch):
    """Roundabouts: one-way pieces that close a small loop, always turn left and never sharply (an entry and an exit close one too,
    round their island, but turn back on themselves)."""
    one = [i for i, c in enumerate(ch) if c["against"] == 0 and cum(c["P"])[-1] < 200]
    head, tail, long = {}, {}, {}
    out = {}
    for i in one:
        P = ch[i]["P"][:, :2]
        head[i], tail[i], long[i] = unit(P[1] - P[0]), unit(P[-1] - P[-2]), cum(ch[i]["P"])[-1]
        out.setdefault(ch[i]["a"], []).append(i)
    ring = set()
    for i in one:
        if i in ring:
            continue
        stack = [([i], long[i])]
        steps = 0
        while stack and steps < 600:
            steps += 1
            way, m = stack.pop()
            for j in out.get(ch[way[-1]]["b"], []):
                if float(tail[way[-1]] @ head[j]) < 0.1:
                    continue
                if j == i:
                    P = np.concatenate([ch[k]["P"][:-1, :2] for k in way])
                    area = 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
                    if area > 0.6 * m * m / (4 * math.pi):
                        ring.update(way)
                        stack = []
                        break
                elif j not in way and m + long[j] < 260:
                    stack.append((way + [j], m + long[j]))
    return ring


def unit(v):
    return v / max(float(np.hypot(*v)), 1e-9)


# ---------------------------------------------------------------- lanes
def direction(P):
    T = np.gradient(P[:, :2], axis=0) if len(P) > 1 else np.array([[1.0, 0.0]])
    return T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)


def resample(P, step):
    s = cum(P)
    t = np.linspace(0, s[-1], max(2, int(math.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(t, s, P[:, k]) for k in range(P.shape[1])], 1)


def smooth(P):
    """Fewer corners, ends fixed."""
    if len(P) < 4:
        return P
    Q = P.copy()
    for _ in range(2):
        Q[1:-1, :3] = 0.25 * Q[:-2, :3] + 0.5 * Q[1:-1, :3] + 0.25 * Q[2:, :3]
    return Q


def offsets(w, n, both):
    """Distances to the right of the road's middle of the n lanes of one direction, the rightmost lane first."""
    if both and n == 1:
        return [min(max(w / 4, 0.95), 2.3)]
    if both:
        lane = w / 2 / n
        return [w / 2 - lane * (i + 0.5) for i in range(n)]
    if n == 1:
        return [0.0]
    lane = min(w / n, 3.75)
    return [lane * (n - 1) / 2 - lane * i for i in range(n)]


def simplify(P, tol_xy=0.09, tol_z=0.05):
    keep = np.zeros(len(P), bool)
    keep[[0, -1]] = True
    s = cum(P)
    stack = [(0, len(P) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        t = ((s[a + 1:b] - s[a]) / max(s[b] - s[a], 1e-9))[:, None]
        q = P[a] + (P[b] - P[a]) * t
        d = P[a + 1:b] - q
        off = np.maximum(np.hypot(d[:, 0], d[:, 1]) / tol_xy, np.abs(d[:, 2]) / tol_z)
        k = int(off.argmax())
        if off[k] > 1:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return keep


def pace(P, limit):
    """The speed at each point: bends, and braking before them and gathering speed after them."""
    s = cum(P)
    if len(P) < 3:
        return np.full(len(P), limit)
    r = np.minimum(np.minimum(s, s[-1] - s), 7.0)

    def at(q):
        return np.stack([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], 1)
    a, b = P[:, :2] - at(s - r), at(s + r) - P[:, :2]
    cross = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    rad = np.full(len(P), 1e6)
    ok = (cross > 1e-6) & (r > 1.5)
    rad[ok] = (np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*(a + b).T))[ok] / (2 * cross[ok])
    v2 = np.minimum(limit ** 2, np.maximum(SLOWEST ** 2, LAT_ACC * rad))
    v2 = np.minimum.accumulate(v2 - 2 * 1.6 * s) + 2 * 1.6 * s
    v2 = np.minimum.accumulate((v2 + 2 * BRAKE * s)[::-1])[::-1] - 2 * BRAKE * s
    return np.sqrt(np.maximum(v2, SLOWEST ** 2))


def cut(P, a, b):
    """P without its first a and last b metres."""
    s = cum(P)
    L = s[-1]
    keep = (s > a + 0.05) & (s < L - b - 0.05)

    def at(q):
        return np.array([np.interp(q, s, P[:, k]) for k in range(P.shape[1])])
    return np.concatenate([at(a)[None], P[keep], at(L - b)[None]])


def curve(p0, d0, p1, d1):
    """The way across a junction."""
    c = float(np.hypot(*(p1[:2] - p0[:2])))
    turn = math.acos(max(-1.0, min(1.0, float(d0 @ d1))))
    h = c * (0.36 + 0.10 * turn)
    n = max(2, int(math.ceil(c / 1.3)) + 1) if turn > 0.03 or c > 6 else 2
    t = np.linspace(0, 1, n)[:, None]
    a, b = np.append(p0[:2], p0[2]), np.append(p1[:2], p1[2])
    q0 = np.append(p0[:2] + d0 * h, p0[2] + (p1[2] - p0[2]) / 3)
    q1 = np.append(p1[:2] - d1 * h, p1[2] - (p1[2] - p0[2]) / 3)
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * q0 + 3 * (1 - t) * t ** 2 * q1 + t ** 3 * b


class Net:
    """Links (a lane of a road between two junctions, or a way across one) and what is known of each."""

    def __init__(self):
        self.pts, self.v = [], []
        self.f = {k: [] for k in ("node", "to", "road", "side", "limit", "rank", "flags", "left", "right", "yield_", "light")}

    def add(self, P, v, **k):
        self.pts.append(np.asarray(P)[:, :3])
        self.v.append(np.asarray(v))
        base = {"node": -1, "to": -1, "road": -1, "side": 0, "limit": 13.9, "rank": 0.0, "flags": 0, "left": -1, "right": -1,
                "yield_": 0, "light": -1}
        base.update(k)
        for q, x in base.items():
            self.f[q].append(x)
        return len(self.pts) - 1


RING, FAST, TUNNEL, ACROSS, GATE, OUTSIDE = 1, 2, 4, 8, 16, 32


def build_lanes(ch, N, ring):
    net = Net()
    arms = {}
    for i, c in enumerate(ch):
        P = smooth(resample(c["P"], 2.0))
        c["Q"] = P
        c["L"] = cum(P)[-1]
        T = direction(P)
        m = min(len(P) - 1, 4)
        c["da"] = P[m, :2] - P[0, :2]
        c["db"] = P[-1 - m, :2] - P[-1, :2]
        for k in ("da", "db"):
            c[k] = c[k] / max(np.hypot(*c[k]), 1e-9)
        c["T"] = T
        c["wa"], c["wb"] = float(np.median(P[:6, 3])), float(np.median(P[-6:, 3]))
        arms.setdefault(c["a"], []).append((i, 0))
        arms.setdefault(c["b"], []).append((i, 1))

    def setback(i, e):
        c = ch[i]
        n = c["a"] if e == 0 else c["b"]
        if len(arms[n]) < 2:
            return 0.0
        if len(arms[n]) == 2:
            j, f = next(x for x in arms[n] if x != (i, e)) if arms[n][0] != arms[n][1] else (i, e)
            d1, d2 = c["da" if e == 0 else "db"], ch[j]["da" if f == 0 else "db"]
            return min(0.42 * c["L"], 0.6 + 5.0 * max(0.0, 1 + float(d1 @ d2)))
        d = c["da" if e == 0 else "db"]
        need = 1.5
        for j, f in arms[n]:
            if (j, f) == (i, e):
                continue
            g, w = ch[j]["da" if f == 0 else "db"], ch[j]["wa" if f == 0 else "wb"]
            si = abs(d[0] * g[1] - d[1] * g[0])
            co = float(d @ g)
            if co < -0.94:
                continue                                  # goes straight on
            q = w / 2 / max(si, 0.25) + (2.2 if i not in ring else 0.5)
            if co > 0.9:
                q = 16.0                                  # two roads that run together: a slip road
            need = max(need, q)
        top = 24.0 if c["limit"] > 21 else (4.5 if i in ring else 12.0)
        return min(0.42 * c["L"], need, top)

    ends = {}                                             # (chain, end) -> [(link, comes in)]
    for i, c in enumerate(ch):
        P, T = c["Q"], c["T"]
        cuts = [setback(i, 0), setback(i, 1)]
        both = c["against"] > 0
        w = np.minimum(np.convolve(np.pad(P[:, 3], 3, mode="edge"), np.ones(7) / 7, "valid"), 26.0)
        fl = (RING if i in ring else 0) | (FAST if c["limit"] > 21 and not both else 0) | (TUNNEL if c["tunnel"] else 0)
        for side, count in ((0, c["along"]), (1, c["against"])):
            made = []
            for k in range(count):
                off = np.array([offsets(x, count, both)[k] for x in w])
                R = np.stack([T[:, 1], -T[:, 0]], 1) * (1 if side == 0 else -1)
                L = np.column_stack([P[:, :2] + R * off[:, None], P[:, 2]])
                L, lo, hi = (L, cuts[0], cuts[1]) if side == 0 else (L[::-1], cuts[1], cuts[0])
                L = cut(L, lo, hi)
                if both and (w.min() < 4.6) and c["limit"] > 9:
                    top = max(8.4, c["limit"] * 0.75)     # two cars hardly pass there
                else:
                    top = c["limit"]
                if i in ring:
                    top = min(top, 9.0)
                v = pace(L, top)
                q = simplify(np.column_stack([L, v * 0.04]))
                # the speeds need points of their own, one every 40 m at least
                s = cum(L)
                q[np.searchsorted(s, np.arange(0, s[-1], 40.0)).clip(0, len(L) - 1)] = True
                made.append(net.add(L[q], v[q], node=c["a"] if side == 0 else c["b"], to=c["b"] if side == 0 else c["a"], road=i,
                                    side=side, limit=top, rank=c["driv"], flags=fl))
            for a, b in zip(made, made[1:]):              # the first is the rightmost
                net.f["left"][a], net.f["right"][b] = b, a
            for m in made:
                ends.setdefault((i, 0), []).append((m, side == 1))
                ends.setdefault((i, 1), []).append((m, side == 0))
    return net, arms, ends


def crossings(net, ch, arms, ends):
    """The ways across each junction: {node: [connector]}, with from and to of each."""
    way = {}
    frm, dst = {}, {}
    for n, a in arms.items():
        ins = [(m, i, e) for i, e in a for m, comes in ends.get((i, e), []) if comes]
        outs = [(m, i, e) for i, e in a for m, comes in ends.get((i, e), []) if not comes]
        for g in {(i, e) for _, i, e in ins}:
            lanes_in = [m for m, i, e in ins if (i, e) == g]                  # the rightmost first
            pi = net.pts[lanes_in[0]]
            d0 = pi[-1, :2] - pi[max(0, len(pi) - 2), :2]
            d0 = d0 / max(np.hypot(*d0), 1e-9)
            goals = []
            for h in {(i, e) for _, i, e in outs}:
                if h == g or h[0] == g[0] and ch[g[0]]["a"] != ch[g[0]]["b"]:
                    continue
                lanes_out = [m for m, i, e in outs if (i, e) == h]
                po = net.pts[lanes_out[0]]
                d1 = po[1, :2] - po[0, :2]
                d1 = d1 / max(np.hypot(*d1), 1e-9)
                ang = math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1))      # + to the left
                if abs(ang) > 2.75 and len(arms[n]) > 2:
                    continue                              # no turning round on the spot
                if net.f["flags"][lanes_in[0]] & RING and ang < -2.2:
                    continue
                goals.append((ang, lanes_out, d1))
            goals.sort(key=lambda x: x[0])
            for q, (ang, lanes_out, d1) in enumerate(goals):
                k, m = len(lanes_in), len(lanes_out)
                if k == 1:
                    pairs = [(0, j) for j in range(m)] if m > 1 and len(ins) == 1 else [(0, 0)]
                elif len(goals) > 1 and m < k:
                    pairs = [(0, 0)] if q == 0 else ([(k - 1, m - 1)] if q == len(goals) - 1 else [(j, min(j, m - 1)) for j in range(k)])
                else:
                    pairs = [(j, min(j, m - 1)) for j in range(k)]
                for j, o in pairs:
                    x, y = lanes_in[j], lanes_out[o]
                    px, py = net.pts[x], net.pts[y]
                    dx = px[-1, :2] - px[-2, :2]
                    dy = py[1, :2] - py[0, :2]
                    dx, dy = dx / max(np.hypot(*dx), 1e-9), dy / max(np.hypot(*dy), 1e-9)
                    C = curve(px[-1], dx, py[0], dy)
                    top = min(max(net.f["limit"][x], net.f["limit"][y]), 33.0)
                    fast = net.f["flags"][x] & net.f["flags"][y] & FAST
                    c = net.add(C, pace(C, top) if not fast else np.full(len(C), top), node=n, to=n, road=-1, side=0, limit=top,
                                rank=net.f["rank"][x], flags=ACROSS | (net.f["flags"][x] & net.f["flags"][y] & (RING | FAST)) |
                                ((net.f["flags"][x] | net.f["flags"][y]) & TUNNEL))
                    # the bend is known by its angle too: a short curve has few points
                    r = max(1.0, cum(C)[-1]) / max(abs(ang), 0.05)
                    net.v[c] = np.minimum(net.v[c], max(SLOWEST, math.sqrt(LAT_ACC * r)))
                    frm[c], dst[c] = x, y
                    q = simplify(np.column_stack([net.pts[c], net.v[c] * 0.04]), 0.06, 0.04)
                    net.pts[c], net.v[c] = net.pts[c][q], net.v[c][q]
                    way.setdefault(n, []).append(c)
    return way, frm, dst


class Lanes:
    """How many lanes an approach has: the tags of OpenStreetMap, and the arrows side by side in the aerial photo."""

    def __init__(self, ways, photos):
        import shapely
        self.ways = [w for w in ways if w["tags"].get("highway") not in ("service", "pedestrian")]
        self.tree = shapely.STRtree([w["line"] for w in self.ways])
        A = []
        for f in photos:
            with gzip.open(f, "rt", encoding="utf-8") as h:
                A += [np.mean(p["p"], axis=0) for p in json.load(h)["polys"] if p["t"] == "arrow"]
        self.arrows, self.at = np.array(A), cKDTree(A)

    def __call__(self, c, d, half):
        import shapely
        n = 1
        for k in self.tree.query(shapely.Point(c), predicate="dwithin", distance=9.0):
            w = self.ways[k]
            s = w["line"].project(shapely.Point(c))
            u = np.subtract(w["line"].interpolate(s + 2).coords[0], w["line"].interpolate(max(s - 2, 0)).coords[0])
            co = float(u @ d) / max(float(np.hypot(*u)), 1e-9)
            if abs(co) < 0.85:
                continue
            t, way = w["tags"], "forward" if co > 0 else "backward"
            one = t.get("oneway") in ("yes", "1", "true") or t.get("junction") == "roundabout"
            if one and co < 0:
                continue
            try:
                m = int(t.get("lanes:" + way) or (int(t["lanes"]) if one else int(t["lanes"]) // 2))
            except (KeyError, ValueError):
                m = 1
            n = max(n, m)
        # arrows before the stop line, at the same place along the road: as many as lie side by side
        v = self.arrows[self.at.query_ball_point(c, 40.0)] - c
        along, side = v @ d, v[:, 0] * d[1] - v[:, 1] * d[0]
        v = np.column_stack([along, side])[(along < 2) & (along > -40) & (side > -1.0 - half) & (side < half + 2.5)]
        for a, b in v:
            n = max(n, 1 + len({int(round((q - b) / 3.2)) for p, q in v if abs(p - a) < 4 and abs(q - b) > 2.2}))
        return min(n, 4)


def feet_file():
    """{pole: [x, y, z, how much longer its arm is, kind] or a word: leave it out}, of light_feet.py."""
    f = os.path.join(HERE, "light_feet.json")
    if not os.path.exists(f):
        return {}
    with open(f, encoding="utf-8") as h:
        return json.load(h)


def poles(i, feet):
    """The poles of a light: [(x, y, z, look x, look y, kind, metres its arm is longer)]. 0: a pole with a head, 1 and 2: a mast whose arm holds one or two
    heads over the road, 3: a small head between the carriageways, under the sign of the priority road."""
    p = i.get("post") or {"axis": i["pos"], "look": i["dir"][:2], "half": 2.0, "oneway": False, "lanes": 1, "main": False}
    c, d = np.array(p["axis"], float), np.array(p["look"], float)
    right = np.array([d[1], -d[0]])
    out = []

    def add(ahead, side, kind):
        q = c[:2] + d * ahead + right * side
        at = feet.get(f"{q[0]:.2f} {q[1]:.2f} {kind}", (q[0], q[1], c[2], 0.0, kind))
        if not isinstance(at, str):
            out.append((at[0], at[1], at[2], d[0], d[1], int(at[4]), at[3]))
    add(1.6, p["half"] + 0.9, (2 if p["lanes"] > 1 else 1) if p["main"] else 0)
    if p["main"] and p["oneway"]:
        add(1.6, -p["half"] - 0.6, 3)
    return out


def new_lights(roads, sig, osm_file):
    """signals.json with its lights made again by pipeline/traffic_lights.py, for the whole of Ticino at once: the junctions
    that the map in the packs lacks have their lights here already. MAGLIASO_ROOT must be set (any folder), as for the pipeline."""
    import glob
    import shapely
    sys.path.insert(0, os.path.join(HERE, "..", "..", "beamng", "pipeline"))
    import traffic_lights as tl
    from config import lv95_to_local
    with gzip.open(osm_file, "rt", encoding="utf-8") as f:
        d = json.load(f)
    ways, nodes = [], []
    for i, t, n, p in d["ways"]:
        xy = np.column_stack(lv95_to_local(np.array(p[::2]) / 10, np.array(p[1::2]) / 10))
        ways.append({"id": i, "tags": t, "nodes": n, "xy": xy, "line": shapely.LineString(xy)})
    for i, e, n, t in d["signals"]:
        x, y = lv95_to_local(e, n)
        nodes.append({"id": i, "x": x, "y": y, "tags": t})
    with open(roads, encoding="utf-8") as f:
        rows = [json.loads(x) for x in f if x.strip()]
    rep = {}
    bars = tl.photo_bars(sorted(os.path.basename(f)[:-8] for f in glob.glob(os.path.join(tl.PHOTO, "ti_*.json.gz"))))
    _, js = tl.plan(rows, ways, nodes, rep, bars)
    tl.drop_lights(sig)
    tl.write_signals(sig, js)
    aps = [ap for j in js for ap in j["approaches"]]
    tl.drop_signs(sig, aps)
    lanes_at = Lanes(ways, glob.glob(os.path.join(tl.PHOTO, "ti_*.json.gz")))
    at = {(round(float(ap["pos"][0]), 3), round(float(ap["pos"][1]), 3)): (ap, j) for j in js for ap in j["approaches"]}
    for i in sig["instances"]:
        ap, j = at.get((i["pos"][0], i["pos"][1]), (None, None))
        if ap is not None and i["name"] == ap["name"]:
            lanes = max(lanes_at(ap["axis"][:2], ap["look"], ap["half"]), 1)
            i["post"] = {"axis": [float(v) for v in ap["axis"]], "look": [float(v) for v in ap["look"]], "half": float(ap["half"]),
                         "oneway": bool(ap["oneway"]), "lanes": lanes, "main": ap["drive"] >= 0.95 and j["kind"] == "junction"}
    log("lights", {k: v for k, v in rep.items() if isinstance(v, int)})
    return sig


def signals(net, ch, arms, ends, sig, node_of_light):
    """Lights (index into the table, on the link that ends there) and give-way points."""
    con = {c["id"]: c for c in sig["controllers"]}
    ends_xy, ends_id = [], []
    for m in range(len(net.pts)):
        ends_xy.append(net.pts[m][-1, :2])
        ends_id.append(m)
    tr = cKDTree(np.array(ends_xy))
    phase = {}
    for s in sig["sequences"]:
        t, spans = 0.0, {}
        for p in s["phases"]:
            long = 0.0
            for c in p["controllerIds"]:
                st = con[c].get("states", [])
                d = [float(x["duration"]) for x in st]
                g = [i for i, x in enumerate(st) if x["state"].startswith("green")]
                if g:
                    spans[c] = (t + sum(d[:g[0]]), d[g[0]])
                long = max(long, sum(d))
            t += long
        for c, (a, d) in spans.items():
            phase[c] = (t, a, d, float(s.get("startTime") or 0))
    table, heads, posts, feet = [], [], [], feet_file()
    found = {"light": 0, "stop": 0, "yield": 0, "lost": 0}
    for i in sig["instances"]:
        kind = con.get(i["controllerId"], {}).get("type")
        p, d = np.array(i["pos"][:2]), np.array(i["dir"][:2])
        d = d / max(np.hypot(*d), 1e-9)
        best = None
        for m in tr.query_ball_point(p, 45.0 if kind == "lightsBasicEU" else 28.0):
            P = net.pts[m]
            if abs(P[-1, 2] - i["pos"][2]) > 4:
                continue
            e = P[-1, :2] - P[-2, :2]
            e = e / max(np.hypot(*e), 1e-9)
            if float(e @ d) < 0.6:
                continue
            v = P[-1, :2] - p
            ahead, side = float(v @ d), abs(float(v[0] * d[1] - v[1] * d[0]))
            if side > 6 or ahead < -14:
                continue
            q = side + abs(ahead) * 0.25
            if best is None or q < best[0]:
                best = (q, m)
        if best is None or kind == "lightsBasicEU" and i["controllerId"] not in phase:
            found["lost"] += 1
            continue
        same = [best[1]]
        for k in ("left", "right"):
            x = net.f[k][best[1]]
            while x >= 0:
                same.append(x)
                x = net.f[k][x]
        if kind == "lightsBasicEU":
            table.append(phase[i["controllerId"]])
            for m in same:
                net.f["light"][m] = len(table) - 1
            heads.append(best[1])
            posts += [(len(table) - 1, *q) for q in poles(i, feet)]
            found["light"] += 1
        else:
            k = 2 if kind == "signStop" else 1
            for m in same:
                net.f["yield_"][m] = max(net.f["yield_"][m], k)
            found["stop" if k == 2 else "yield"] += 1
    return table, heads, posts, found


def conflicts(net, way, frm, dst, ch):
    """For each way across a junction the others it cannot be used together with, and whether it has to let them go first."""
    out = {}
    F = net.f
    for n, cs in way.items():
        if len(cs) < 2:
            continue
        D = {}
        for c in cs:
            D[c] = resample(net.pts[c], 1.0)[:, :2]
        for x in range(len(cs)):
            for y in range(x + 1, len(cs)):
                a, b = cs[x], cs[y]
                fa, fb = frm[a], frm[b]
                if fa == fb:
                    continue
                if F["road"][fa] == F["road"][fb] and F["side"][fa] == F["side"][fb] and dst[a] != dst[b]:
                    continue                              # lanes side by side
                if F["road"][fa] == F["road"][dst[b]] and F["road"][fb] == F["road"][dst[a]] and F["road"][fa] != F["road"][fb]:
                    continue                              # the same way there and back
                A, B = D[a], D[b]
                d = np.hypot(A[:, None, 0] - B[None, :, 0], A[:, None, 1] - B[None, :, 1])
                if dst[a] != dst[b] and d.min() > TOUCH:
                    continue
                near = np.argwhere(d < max(TOUCH, d.min() + 0.01))
                la, lb = max(len(A) - 1, 1), max(len(B) - 1, 1)
                La, Lb = cum(net.pts[a])[-1], cum(net.pts[b])[-1]
                who = first(net, a, b, frm, dst)
                out.setdefault(a, []).append((b, who, near[:, 0].min() / la * La, near[:, 1].max() / lb * Lb))
                out.setdefault(b, []).append((a, -who, near[:, 1].min() / lb * Lb, near[:, 0].max() / la * La))
    return out


def turn_of(net, c):
    P = net.pts[c]
    a, b = P[1, :2] - P[0, :2], P[-1, :2] - P[-2, :2]
    return math.atan2(a[0] * b[1] - a[1] * b[0], float(a @ b))


def first(net, a, b, frm, dst):
    """1: a gives way to b, -1: b to a, 0: whoever comes first."""
    F = net.f
    fa, fb = frm[a], frm[b]

    def score(f, c):
        fl = F["flags"][f]
        if fl & RING:
            return 5.0
        y = F["yield_"][f]
        if fl & FAST and F["flags"][dst[c]] & FAST and not y:
            return 4.0 + F["rank"][f] * 0.1 + F["limit"][f] * 0.01
        return (0.0 if y == 2 else 0.5) if y else 1.0 + F["rank"][f] * 2
    sa, sb = score(fa, a), score(fb, b)
    if abs(sa - sb) > 0.05:
        return 1 if sa < sb else -1
    # equal roads: the left turn lets who comes the other way go, then who comes from the right goes first
    pa, pb = net.pts[fa], net.pts[fb]
    da, db = pa[-1, :2] - pa[-2, :2], pb[-1, :2] - pb[-2, :2]
    da, db = da / max(np.hypot(*da), 1e-9), db / max(np.hypot(*db), 1e-9)
    co, si = float(da @ db), float(da[0] * db[1] - da[1] * db[0])
    if co < -0.5:
        ta, tb = turn_of(net, a), turn_of(net, b)
        return 0 if abs(ta - tb) < 0.3 else (1 if ta > tb else -1)
    if co > 0.9:
        return 0
    return 1 if si > 0 else -1                            # b drives to the left of a's way: it comes from the right


# ---------------------------------------------------------------- how many cars
@njit(cache=True)
def pile_up(order, pred, load, flow):
    for k in range(len(order) - 1, -1, -1):
        i = order[k]
        flow[i] += load[i]
        p = pred[i]
        if p >= 0:
            load[p] += load[i]


def edges_of(net, way, frm, dst):
    """The moves from link to link (a way across is a link too), and the time of each link."""
    t = np.array([cum(p)[-1] / max(float(np.mean(v)), 1.0) for p, v in zip(net.pts, net.v)])
    a, b, w = [], [], []
    for cs in way.values():
        for c in cs:
            wait = 1.5 if net.f["yield_"][frm[c]] else (12.0 if net.f["light"][frm[c]] >= 0 else 0.3)
            a += [frm[c], c]
            b += [c, dst[c]]
            w += [t[frm[c]] + wait, t[c]]
    for k in ("left", "right"):
        for m, x in enumerate(net.f[k]):
            if x >= 0:
                a.append(m)
                b.append(x)
                w.append(3.0)
    return np.array(a), np.array(b), np.array(w), t


def flows(net, way, frm, dst, gates):
    """Cars an hour at the peak: inside the canton, to the customs and from them; and the next link on the way to a customs post."""
    n = len(net.pts)
    a, b, w, t = edges_of(net, way, frm, dst)
    G = csr_matrix((w, (a, b)), shape=(n, n))
    road = np.array(net.f["road"]) >= 0
    L = np.array([cum(p)[-1] for p in net.pts])
    rank, lim = np.array(net.f["rank"]), np.array(net.f["limit"])
    home = np.where(road & (rank <= 0.85) & (lim < 16), np.minimum(L, 300.0), 0.0)
    home += np.where(road & (rank > 0.85) & (lim < 16), np.minimum(L, 300.0) * 0.4, 0.0)
    # a place counts by how many streets are round it: a hut's road is as long as a town's
    mid = np.array([p[len(p) // 2, :2] for p in net.pts])
    tr = cKDTree(mid[home > 0])
    who = np.flatnonzero(home > 0)
    near = tr.query_ball_point(mid[who], 350.0, return_length=True)
    home[who] *= np.clip(near / 110.0, 0.04, 2.2)
    rng = np.random.default_rng(7)
    starts = rng.choice(who, size=max(200, len(who) // FLOW_STEP), replace=False, p=home[who] / home[who].sum())
    flow = np.zeros(n)
    each = PEAK_TRIPS / len(starts)
    for k in range(0, len(starts), 32):
        some = starts[k:k + 32]
        D, Pr = dijkstra(G, indices=some, return_predecessors=True, limit=5400.0)
        for d, p in zip(D, Pr):
            ok = np.isfinite(d)
            pull = np.where(ok, home * (np.exp(-d / 420.0) + 0.05 * np.exp(-d / 1500.0)) * (d > 45), 0.0)
            if pull.sum() <= 0:
                continue
            load = pull / pull.sum() * each
            order = np.flatnonzero(ok)
            order = order[np.argsort(d[order], kind="stable")]
            pile_up(order, np.where(p < 0, -1, p).astype(np.int64), load, flow)
    log("flows inside: the busiest", round(flow[road].max()), "cars an hour")
    # to the customs: each place to the post it reaches first, busy posts pull less
    into = np.full(n, -1, np.int64)
    out_flow, in_flow = np.zeros(n), np.zeros(n)
    dist = np.full(n, 1e9)
    post = np.full(n, -1, np.int64)
    if gates:
        T = G.T.tocsr()
        idx = [g["last"] for g in gates]
        D, Pr = dijkstra(T, indices=idx, return_predecessors=True, limit=6000.0)
        cost = D + np.array([[-120.0 * math.log(g["want"] / 300.0)] for g in gates])
        best = np.argmin(np.where(np.isfinite(D), cost, 1e12), axis=0)
        ok = np.isfinite(D.min(axis=0))
        # a tree for each post, then every link belongs to one: a link's next one has the same post
        for q, g in enumerate(gates):
            mine = ok & (best == q)
            into[mine] = Pr[q][mine]
            dist[mine] = D[q][mine]
            post[mine] = q
            pull = np.where(mine, home * np.exp(-D[q].clip(0, 1e6) / 1100.0) * (D[q] > 60), 0.0)
            if pull.sum() > 0:
                order = np.flatnonzero(np.isfinite(D[q]))
                order = order[np.argsort(D[q][order], kind="stable")]
                f = np.zeros(n)
                pile_up(order, np.where(Pr[q] < 0, -1, Pr[q]).astype(np.int64), pull / pull.sum() * g["want"], f)
                out_flow += f
            d, p = dijkstra(G, indices=g["first"], return_predecessors=True, limit=6000.0) if g["first"] >= 0 else (None, None)
            if d is not None:
                pull = np.where(np.isfinite(d), home * np.exp(-np.where(np.isfinite(d), d, 1e6) / 1100.0) * (d > 60), 0.0)
                if pull.sum() > 0:
                    order = np.flatnonzero(np.isfinite(d))
                    order = order[np.argsort(d[order], kind="stable")]
                    pile_up(order, np.where(p < 0, -1, p).astype(np.int64), pull / pull.sum() * g["want"], in_flow)
    return flow, out_flow, in_flow, into, dist, post


def queue_metres(net, frm, into, post, gates):
    """How far each link's end is from its customs post along the way there (m), 1e9 when none."""
    n = len(net.pts)
    L = np.array([cum(p)[-1] for p in net.pts])
    m = np.full(n, 1e9)
    for g in gates:
        m[g["last"]] = 0.0
    todo = [i for i in range(n) if into[i] >= 0]
    for i in todo:
        chain = []
        j = i
        while m[j] >= 1e9 and into[j] >= 0 and len(chain) < 20000:
            chain.append(j)
            j = into[j]
        if m[j] >= 1e9:
            continue
        for k in reversed(chain):
            nxt = into[k]
            side = net.f["left"][k] == nxt or net.f["right"][k] == nxt
            m[k] = m[nxt] + (0.0 if side else L[nxt])
    return m


# ---------------------------------------------------------------- the file
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roads")
    ap.add_argument("signals")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "game", "traffic", "ticino.net"))
    ap.add_argument("--report")
    ap.add_argument("--osm", help="osm_ticino.json.gz (osm_ticino.py): the lights anew from OpenStreetMap by the rule of the map, for a map built before")
    a = ap.parse_args()
    with open(a.roads, encoding="utf-8") as f:
        roads = [o for o in (json.loads(x) for x in f if x.strip()) if keep_road(o)]
    sig = json.load(open(a.signals, encoding="utf-8"))
    if a.osm:
        sig = new_lights(a.roads, sig, a.osm)
    log(len(roads), "roads")
    ch, N = chains(roads)
    log(len(ch), "pieces")
    ring = rings(ch)
    log(len(ring), "pieces of roundabouts")

    con = {c["id"]: c for c in sig["controllers"]}
    lights = [i["pos"][:2] for i in sig["instances"] if con.get(i["controllerId"], {}).get("type") == "lightsBasicEU"]
    nodes = cKDTree(N[np.unique([c[k] for c in ch for k in ("a", "b")]), :2])
    alone = [p for p, d in zip(lights, nodes.query(np.array(lights))[0]) if d > ALONE]
    ch, N, _ = split_at(ch, N, alone)
    gates = customs(ch, N)
    ch, N, at = split_at(ch, N, [g["at"] for g in gates])
    net, arms, ends = build_lanes(ch, N, ring)
    log(len(net.pts), "lanes")
    table, heads, signal_poles, found = signals(net, ch, arms, ends, sig, None)
    log("signals", found)
    way, frm, dst = crossings(net, ch, arms, ends)
    log(len(net.pts), "links with the ways across")
    con_ = conflicts(net, way, frm, dst, ch)
    log(sum(len(v) for v in con_.values()), "conflicts")

    # the customs: the link that ends at the post on the way out, the one that comes in from abroad
    good = []
    for g, n in zip(gates, at):
        if n < 0:
            log("no road at", g["name"])
            continue
        beyond = out_side(ch, arms, n, g)
        lin = [m for i, e in arms[n] for m, comes in ends.get((i, e), []) if comes and (i, e) != beyond]
        lout = [m for i, e in arms[n] for m, comes in ends.get((i, e), []) if not comes and (i, e) == beyond]
        ab = [m for i, e in arms[n] for m, comes in ends.get((i, e), []) if comes and (i, e) == beyond]
        if not lin or not lout:
            log("no way out at", g["name"], len(lin), len(lout))
            continue
        for m in lin:
            net.f["flags"][m] |= GATE
        for m in lout + ab:
            net.f["flags"][m] |= OUTSIDE
        if not ab:                                        # who comes from abroad has a road of their own
            q = [(float(np.hypot(*(net.pts[m][0, :2] - g["at"]))), m) for (i, e), ms in ends.items() for m, comes in ms
                 if not comes and len(arms[ch[i]["a"] if e == 0 else ch[i]["b"]]) == 1 and i != beyond[0]]
            q = min(q) if q else (1e9, -1)
            ab = [q[1]] if q[0] < 250 else []
        good.append(dict(g, last=lout[0], first=ab[0] if ab else -1, stop=lin, node=n))
    flow, out_flow, in_flow, into, dist, post = flows(net, way, frm, dst, good)
    m = queue_metres(net, frm, into, post, good)
    write(a.out, net, frm, dst, con_, table, heads, signal_poles, good, flow, out_flow, in_flow, into, m, post)
    rep = report(net, frm, dst, flow, out_flow, good, m)
    log(json.dumps(rep, ensure_ascii=False))
    if a.report:
        json.dump(rep, open(a.report, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def customs(ch, N):
    """The posts with their place on the road."""
    deg = {}
    for c in ch:
        for n in (c["a"], c["b"]):
            deg[n] = deg.get(n, 0) + 1
    dead = np.array([n for n, d in deg.items() if d == 1])
    tr = cKDTree(N[dead, :2])
    out = []
    for name, end, at, can, want, metres in CUSTOMS:
        d, j = tr.query(end)
        if d > 5:
            log("no road end at", name, end)
            continue
        j = int(dead[j])
        if at is None:
            c = next(c for c in ch if j in (c["a"], c["b"]))
            P = c["P"] if c["a"] == j else c["P"][::-1]
            s = cum(P)
            q = min(45.0, s[-1] * 0.6)
            at = [float(np.interp(q, s, P[:, 0])), float(np.interp(q, s, P[:, 1]))]
        out.append({"name": name, "can": can, "want": want, "queue": metres, "at": list(at), "end": j})
    return out


def out_side(ch, arms, n, g):
    """The arm of the post's node that leads to the end of the map."""
    if g["end"] < 0:
        return arms[n][0]
    best = None
    for i, e in arms[n]:
        seen, j, f, far = {n}, i, e, 0.0
        for _ in range(12):
            far += ch[j]["L"]
            o = ch[j]["b"] if f == 0 else ch[j]["a"]
            if o == g["end"]:
                return (i, e)
            if o in seen:
                break
            seen.add(o)
            nx = [(k, h) for k, h in arms[o] if (k, h) != (j, 1 - f)]
            if len(nx) != 1:
                break
            j, f = nx[0]
        if best is None or far < best[0]:
            best = (far, (i, e))
    return best[1]


def write(path, net, frm, dst, con, table, heads, signal_poles, gates, flow, out_flow, in_flow, into, metres, post):
    """gzip after the open length (int32). Little endian: "TNET", version, number of arrays, then for each: name (16 bytes), type
    (f float32, i int32, h int16, b int8), count, data; at the end the customs' names as JSON."""
    F = {k: np.array(v) for k, v in net.f.items()}
    n = len(net.pts)
    total = flow + out_flow + in_flow
    keep = (F["road"] < 0) | (total >= QUIET) | (F["rank"] > 0.6) & (total >= 1.0) | (F["flags"] & (GATE | OUTSIDE | RING) > 0)
    for c in frm:
        keep[c] = keep[frm[c]] and keep[dst[c]]
    new = np.full(n + 1, -1, np.int64)
    old = np.flatnonzero(keep)
    new[old] = np.arange(len(old))
    pts = [net.pts[i] for i in old]
    first_pt = np.concatenate([[0], np.cumsum([len(p) for p in pts])])
    P = np.concatenate(pts)
    S = np.concatenate([cum(p) for p in pts])
    V = np.concatenate([net.v[i] for i in old])
    succ = [[] for _ in range(n)]
    for c in frm:
        if keep[c]:
            succ[frm[c]].append(c)
            succ[c].append(dst[c])
    nxt = [new[x] for i in old for x in succ[i]]
    first_s = np.concatenate([[0], np.cumsum([len(succ[i]) for i in old])])
    rows, first_c = [], [0]
    for i in old:
        rows += [(new[b], who, mine, theirs) for b, who, mine, theirs in con.get(i, []) if keep[b]]
        first_c.append(len(rows))
    C = np.array(rows, float).reshape(-1, 4)

    def ref(a):
        a = np.asarray(a)[old]
        return np.where(a >= 0, new[a], -1)
    arr = {
        # Godot's axes: x east, y up, z south, centimetres from the grid's corner (tile 0_0)
        "pt": ("i", np.round(np.stack([P[:, 0] + 7230.0, P[:, 2], -(P[:, 1] + 4731.0)], 1).ravel() * 100)),
        "pt_s": ("f", np.round(S, 2)), "pt_v": ("b", np.round(V * 3)), "first_pt": ("i", first_pt), "flags": ("b", F["flags"][old]),
        "node": ("i", np.unique(F["to"][old], return_inverse=True)[1]), "road": ("i", F["road"][old]),
        "limit": ("b", np.round(F["limit"][old] * 3)), "rank": ("b", np.round(F["rank"][old] * 100)),
        "left": ("i", ref(F["left"])), "right": ("i", ref(F["right"])), "sign": ("b", F["yield_"][old]), "light": ("h", F["light"][old]),
        "first_next": ("i", first_s), "next": ("i", nxt), "from": ("i", ref([frm.get(i, -1) for i in range(n)])),
        "first_con": ("i", first_c), "con": ("i", C[:, 0]), "con_who": ("b", C[:, 1]), "con_mine": ("h", np.round(C[:, 2] * 10)),
        "con_theirs": ("h", np.round(C[:, 3] * 10)), "flow": ("h", np.round(flow[old])), "flow_out": ("h", np.round(out_flow[old])),
        "flow_in": ("h", np.round(in_flow[old])), "way_out": ("i", ref(into)), "to_post": ("i", np.minimum(metres[old], 1e6)),
        "post": ("b", post[old]), "lights": ("f", np.array(table).ravel()), "heads": ("i", new[heads]),
        # each pole of a light: its light, the place in metres, where its drivers look to, the kind (poles)
        "poles": ("f", np.array([(n, x + 7230.0, z, -(y + 4731.0), dx, -dy, k, far) for n, x, y, z, dx, dy, k, far in signal_poles]).ravel()),
        "posts": ("f", np.array([[new[g["last"]], new[g["first"]], g["can"], g["want"], g["queue"]] for g in gates]).ravel()),
    }
    kinds = {"f": "<f4", "i": "<i4", "h": "<i2", "b": "<i1"}
    out = bytearray(struct.pack("<4sii", b"TNET", VERSION, len(arr)))
    for k, (t, v) in arr.items():
        v = np.asarray(v, float)
        if t != "f":
            top = {"i": 2 ** 31 - 1, "h": 32767, "b": 127}[t]
            assert np.abs(v).max(initial=0) <= top, (k, np.abs(v).max())
        out += struct.pack("<16s1s3xi", k.encode(), t.encode(), len(v)) + v.astype(kinds[t]).tobytes()
    names = json.dumps([g["name"] for g in gates], ensure_ascii=False).encode()
    out += struct.pack("<i", len(names)) + names
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<i", len(out)) + gzip.compress(bytes(out), 9, mtime=0))
    log(path, round(os.path.getsize(path) / 1e6, 1), "MB,", round(len(out) / 1e6, 1), "MB open,", len(old), "links,", len(P), "points")


def report(net, frm, dst, flow, out_flow, gates, metres):
    L = np.array([cum(p)[-1] for p in net.pts])
    road = np.array(net.f["road"]) >= 0
    q = np.percentile(flow[road], [50, 90, 99, 99.9])
    a, b = [], []
    for c, x in frm.items():
        a += [x, c]
        b += [c, dst[c]]
    _, comp = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(L),) * 2), directed=True, connection="strong")
    big = road & (np.array(net.f["rank"]) >= 0.75)
    km = np.bincount(comp[big], L[big]) / 1000
    rep = {"main_roads_km": round(float(km.sum())), "of_these_in_one_piece": round(float(km.max())), "links": len(net.pts), "points": int(sum(len(p) for p in net.pts)), "km_of_lanes": round(float(L[road].sum()) / 1000),
           "flow_50_90_99_999": [round(float(x)) for x in q], "cars_at_the_peak": round(float((flow * L / 1000 / 40.0)[road].sum())),
           "posts": {g["name"]: {"out": round(float(out_flow[g["last"]])), "links_in_queue": int((metres[road] < g["queue"]).sum())} for g in gates}}
    return rep


if __name__ == "__main__":
    sys.exit(main())
