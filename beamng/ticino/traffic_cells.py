"""The roads of the traffic in squares of 1 km (ai/cells/, read by lua/ge/extensions/ticino/traffic.lua).

The game's traffic needs a road map. The one of all Ticino took 27 s to read and 1.1 GB of Lua, so the Ticino has none
(settings "aiMap" false) and no car ever drove there. BeamNG.Earth gives the game only the roads round the player and
changes them as the player drives on (its server/navgraph.py and lua navgraph.lua, MIT: mod/THIRD_PARTY.md). Here the same,
from the level's own AI roads: made once at the build, one small file a square, no program beside the game.

What is done to the roads (ai/roads.json, whose junctions region_net.py and pipeline/ai_graph.py made explicit):
  - left out: roads without traffic (gatedRoad: narrow, steep, driveways) and closed ones (drivability under MIN_DRIV). The
    zones are built one by one and ai_graph.py gates what a zone alone gives no way back from: that was the A2, whose
    carriageways only join in other zones. One-way roads and fast wide ones are looked at again here (reopened), with
    the whole Ticino in hand;
  - road ends on another road's node are one node (JOIN, as the game does for roads with autoJunction false); the
    tunnels' roads, which are not cut at their mouths, are joined to the nearest road end (TUNNEL_JOIN);
  - what no car could come back from is left out (only pieces of the network of MIN_PIECE_KM and more, one-way roads one way);
  - the nodes that change nothing go (tolerance by the road's width), long straights are cut (MAX_EDGE);
  - speeds: the road's own limit, less in bends (CURVE_ACCEL), before them (BRAKE_ACCEL) and on narrow two-way roads
    (BeamNG.Earth's _speed_profile). "posted" keeps the limit where the target is lower.

    python traffic_cells.py <ai/roads.json> <out folder>

A cell file: {"n": {id: [x, y, z, radius]}, "e": [[in, out, oneWay, lanes along, lanes against, m/s, drivability,
radius in, radius out, posted m/s or 0]]}: every edge that touches the square with both its nodes; index.json lists the squares.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

CELL = 1000.0               # m, a square's side
MIN_DRIV = 0.25             # the game's public roads (gameplay/traffic/roadTracking.lua)
Z_MIN = -100.0              # control points under this lie outside the height model
JOIN, JOIN_DZ = 0.1, 0.5    # m: nodes of two roads this close are one
TUNNEL_JOIN, TUNNEL_DZ = 6.0, 2.0
MIN_PIECE_KM = 2.0
NARROW_GATE, STEEP = 3.5, 0.18            # pipeline/ai_graph.py's NARROW and STEEP
WIDE_FAST, FAST = 5.0, 22.0               # m, m/s: a two-way main road
LANE_W = 3.61               # map.lua's lanes from the width
MAX_EDGE = 80.0             # BeamNG.Earth navgraph.py from here down
CURVE_ACCEL, BRAKE_ACCEL = 2.0, 2.5
MIN_MS = 10 / 3.6
BEND_M = 12.0
NARROW_M, NARROW_MS = 5.5, 30 / 3.6
SPEED_AUTO = 13.9


def log(*a):
    print(time.strftime("%H:%M:%S"), "traffic_cells", *a, flush=True)


def lanes_of(o, width):
    """(one way, lanes along, lanes against, turned round) of a road."""
    one = bool(o.get("oneWay"))
    turned = bool(o.get("flipDirection"))
    if o.get("autoLanes", True) is False:
        back, out = int(o.get("lanesLeft") or 0), int(o.get("lanesRight") or 0)
        if out + back > 0:
            if out == 0:
                return True, back, 0, not turned
            return one or back == 0, out, 0 if one else back, turned
    n = max(1, int(width / LANE_W + 0.5))
    if one:
        return True, n, 0, turned
    return False, max(1, n // 2), max(1, n // 2), turned


def simplify(P, R, tol):
    """Indices kept: the line within tol m (3D, to the finite chord) and the radius within 0.25 m."""
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    keep = np.zeros(len(P), bool)
    keep[[0, -1]] = True
    stack = [(0, len(P) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        d = P[b] - P[a]
        q = P[a + 1:b] - P[a]
        t = np.clip(q @ d / max(float(d @ d), 1e-9), 0, 1)
        off = np.linalg.norm(q - t[:, None] * d, axis=1) / tol
        u = (s[a + 1:b] - s[a]) / max(s[b] - s[a], 1e-9)
        off = np.maximum(off, np.abs(R[a + 1:b] - (R[a] + (R[b] - R[a]) * u)) / 0.25)
        k = int(off.argmax())
        if off[k] > 1:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.flatnonzero(keep)


def speeds(xy, limit, narrow):
    """BeamNG.Earth's _speed_profile: (s, v), the speed a driver takes along the line, a value at least every BEND_M. The
    bend is measured BEND_M before and after a point: the nodes are 1 to 100 m apart, and with its neighbours alone a
    corner between two long straights looked like a wide bend."""
    target = min(limit, NARROW_MS) if narrow else limit
    k = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    s = np.union1d(k, np.linspace(0, k[-1], int(k[-1] / BEND_M) + 2))

    def at(q):
        return np.stack([np.interp(q, k, xy[:, 0]), np.interp(q, k, xy[:, 1])], 1)
    p, r = at(s), np.minimum(BEND_M, np.minimum(s, s[-1] - s))[:, None]
    a, b = p - at(s - r[:, 0]), at(s + r[:, 0]) - p
    cross = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    rad = np.full(len(s), np.inf)
    bend = (cross > 1e-6) & (r[:, 0] > 2)
    rad[bend] = (np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*(a + b).T))[bend] / (2 * cross[bend])
    v2 = np.minimum(target ** 2, np.maximum(MIN_MS ** 2, CURVE_ACCEL * rad))
    d = 2 * BRAKE_ACCEL * s                                   # braking before a bend, speeding up after it
    v2 = np.minimum(np.minimum.accumulate(v2 - d) + d, np.minimum.accumulate((v2 + d)[::-1])[::-1] - d)
    return s, np.sqrt(np.maximum(v2, MIN_MS ** 2 if target > MIN_MS else 0))


def groups(n, pairs):
    if not len(pairs):
        return np.arange(n)
    pairs = np.asarray(pairs)
    return connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)), directed=False)[1]


def reopened(o):
    """A gated road that was only cut off by its zone's border: not narrow, not steep, one-way or fast."""
    N = np.array([n[:4] for n in o["nodes"]], float)
    w = float(np.median(N[:, 3]))
    if not (w >= NARROW_GATE if o.get("oneWay") else w >= WIDE_FAST and float(o.get("speedLimit") or 0) >= FAST):
        return False
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(N[:, :2], axis=0).T))])
    if s[-1] < 10:
        return abs(N[-1, 2] - N[0, 2]) <= STEEP * 10
    t = np.arange(0, s[-1], 1.0)
    z = np.interp(t, s, N[:, 2])
    return len(z) <= 10 or float(np.abs(z[10:] - z[:-10]).max()) <= STEEP * 10


def traffic_roads(roads):
    return [o for o in roads if len(o.get("nodes") or ()) > 1 and (not o.get("gatedRoad") or reopened(o))
            and o.get("drivability", 1) >= MIN_DRIV and min(n[2] for n in o["nodes"]) > Z_MIN]


def graph(roads):
    """(nodes [[x, y, z, r]], edges as in a cell file but with node numbers, report)."""
    roads = traffic_roads(roads)
    P = np.array([n[:4] for o in roads for n in o["nodes"]], float)
    cnt = np.array([len(o["nodes"]) for o in roads])
    start = np.concatenate([[0], np.cumsum(cnt)])
    owner = np.repeat(np.arange(len(roads)), cnt)
    end = np.zeros(len(P), bool)
    end[start[:-1]] = end[start[1:] - 1] = True
    tun = np.array([o.get("g") == "tunnels" for o in roads])[owner]

    # one node where roads meet: ends on ends and on the inner nodes of other roads
    pr = cKDTree(P[:, :2]).query_pairs(JOIN, output_type="ndarray")
    a, b = pr[:, 0], pr[:, 1]
    ok = (end[a] | end[b]) & (np.abs(P[a, 2] - P[b, 2]) < JOIN_DZ) & (owner[a] != owner[b])
    pairs = [tuple(p) for p in pr[ok]]
    met = np.zeros(len(P), bool)
    if pairs:
        met[np.array(pairs).ravel()] = True
    # a tunnel's end on the nearest end of a road outside
    te = np.flatnonzero(end & tun & ~met)
    oe = np.flatnonzero(end & ~tun)
    joined = 0
    if len(te) and len(oe):
        tr = cKDTree(P[oe, :2])
        for i in te:
            c = [oe[j] for j in tr.query_ball_point(P[i, :2], TUNNEL_JOIN)]
            c = [j for j in c if abs(P[j, 2] - P[i, 2]) < TUNNEL_DZ]
            if c:
                pairs.append((i, min(c, key=lambda j: float(np.hypot(*(P[j, :2] - P[i, :2]))))))
                joined += 1
    lab = groups(len(P), pairs)
    n = lab.max() + 1
    size = np.bincount(lab, minlength=n)
    N = np.stack([np.bincount(lab, P[:, k], n) / size for k in range(3)] + [np.zeros(n)], 1)
    np.maximum.at(N[:, 3], lab, P[:, 3] / 2)
    fixed = np.zeros(n, bool)
    fixed[lab[end]] = True
    fixed[size > 1] = True

    edges, extra = [], []
    for k, o in enumerate(roads):
        idx = np.arange(start[k], start[k + 1])
        cuts = [0] + [i for i in range(1, len(idx) - 1) if fixed[lab[idx[i]]]] + [len(idx) - 1]
        limit = float(o.get("speedLimit") or SPEED_AUTO)
        w = float(np.median(P[idx, 3]))
        one, out, back, turned = lanes_of(o, w)
        # the speeds along the whole road, so a cut at a junction hides no bend
        Q = N[lab[idx], :3]
        step = np.concatenate([[True], np.hypot(*np.diff(Q[:, :2], axis=0).T) > 0.05])
        s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
        tol = min(0.6, max(0.1, w * 0.035))
        kept = []
        for i0, i1 in zip(cuts, cuts[1:]):
            r = np.flatnonzero(step[i0:i1 + 1] | (np.arange(i0, i1 + 1) == i1)) + i0
            kept += [int(r[j]) for j in simplify(Q[r], P[idx[r], 3] / 2, tol)][0 if not kept else 1:]
        kept = np.array(kept)
        sv, v = speeds(Q[step, :2], limit, not one and w < NARROW_M) if step.sum() > 1 else (np.zeros(1), np.full(1, limit))
        flat = np.interp(np.arange(len(Q)), np.flatnonzero(step),
                         np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(Q[step, :2], axis=0).T))]))
        for j in range(len(kept) - 1):
            i0, i1 = kept[j], kept[j + 1]
            na, nb = int(lab[idx[i0]]), int(lab[idx[i1]])
            if na == nb:
                continue
            ra, rb = P[idx[i0], 3] / 2, P[idx[i1], 3] / 2
            parts = max(1, math.ceil((s[i1] - s[i0]) / MAX_EDGE))
            chain = [(na, ra)]
            for q in range(1, parts):
                u = q / parts
                extra.append([*(Q[i0] + (Q[i1] - Q[i0]) * u), ra + (rb - ra) * u])
                chain.append((n + len(extra) - 1, ra + (rb - ra) * u))
            chain.append((nb, rb))
            for q, ((c, rc), (d, rd)) in enumerate(zip(chain, chain[1:])):
                at = flat[i0] + (flat[i1] - flat[i0]) * np.linspace(q, q + 1, 5) / parts
                t = min(limit, float(np.interp(at, sv, v).mean()))
                if turned:
                    c, rc, d, rd = d, rd, c, rc
                edges.append([c, d, int(one), out, back, t, float(o["drivability"]), rc, rd, limit if limit - t > 0.3 else 0])
    N = np.concatenate([N, np.array(extra).reshape(-1, 4)]) if extra else N
    if not edges:
        return N, [], {"nodes": 0, "edges": 0, "km": 0.0, "km_left_out": 0.0, "strong_pieces": 0, "biggest_km": 0.0, "tunnel_ends_joined": joined}

    # the strongly connected pieces
    E = np.array([[e[0], e[1]] for e in edges])
    two = np.array([not e[2] for e in edges])
    A, B = np.concatenate([E[:, 0], E[two, 1]]), np.concatenate([E[:, 1], E[two, 0]])
    _, comp = connected_components(coo_matrix((np.ones(len(A)), (A, B)), shape=(len(N),) * 2), directed=True, connection="strong")
    L = np.linalg.norm(N[E[:, 0], :3] - N[E[:, 1], :3], axis=1)
    inside = comp[E[:, 0]] == comp[E[:, 1]]
    km = np.bincount(comp[E[inside, 0]], L[inside], comp.max() + 1) / 1000
    good = inside & (km[comp[E[:, 0]]] >= MIN_PIECE_KM)
    rep = {"nodes": int(len(np.unique(E[good]))), "edges": int(good.sum()), "km": round(float(L[good].sum()) / 1000, 1),
           "km_left_out": round(float(L[~good].sum()) / 1000, 1), "strong_pieces": int((km >= MIN_PIECE_KM).sum()),
           "biggest_km": round(float(km.max()), 1), "tunnel_ends_joined": joined}
    return N, [e for e, g in zip(edges, good) if g], rep


def write(N, edges, out):
    """The squares' files and index.json; returns {"cells", "bytes"}."""
    os.makedirs(out, exist_ok=True)
    cells = {}
    for e in edges:
        for c in {(math.floor(N[i][0] / CELL), math.floor(N[i][1] / CELL)) for i in e[:2]}:
            cells.setdefault(c, []).append(e)
    total = 0
    for (cx, cy), es in sorted(cells.items()):
        ids = sorted({i for e in es for i in e[:2]})
        d = {"n": {f"t{i}": [round(float(v), 2) for v in N[i]] for i in ids},
             "e": [[f"t{e[0]}", f"t{e[1]}", *e[2:5], *(round(float(v), 2) for v in e[5:])] for e in es]}
        text = json.dumps(d, separators=(",", ":"))
        total += len(text)
        with open(os.path.join(out, f"{cx}_{cy}.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"cell": CELL, "cells": [f"{x}_{y}" for x, y in sorted(cells)]}, f, separators=(",", ":"))
    return {"cells": len(cells), "bytes": total}


def build(roads_file, out):
    with open(roads_file, encoding="utf-8") as f:
        roads = [json.loads(line) for line in f if line.strip()]
    N, edges, rep = graph(roads)
    rep.update(write(N, edges, out))
    log(json.dumps(rep))
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roads")
    ap.add_argument("out")
    a = ap.parse_args()
    sys.exit(0 if build(a.roads, a.out)["cells"] else 1)
