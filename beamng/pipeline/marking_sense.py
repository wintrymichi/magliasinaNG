"""What no road painter would do goes out of the paint read in the aerial photo, before lines_orto lays it (michi, 2026-12-31, on pictures of
Lugano: lane lines that run on through the stop line, an arrow half under a lane line, short dashes scattered before a traffic light).

The photo is read line by line and sign by sign; each may be right alone, together they are not. tidy():
- a line that crosses a stop line, or begins on it, and ends within PAST m behind it, ends at the stop line (guide dashes across the junction are
  longer and stay);
- an arrow stands alone in its lane: where a line runs into it the line keeps CLEAR m away, and a piece of line shorter than REST m that is
  left between an arrow and an end goes. An arrow through which a line of LONG m runs on both sides was read out of that line and goes;
- a dash alone: less than LONE m of paint with no other paint in its course within AHEAD m is a mark of road works, a repair, a car's edge.
  Dashes in the next lane do not count for it, they lie beside its course;
- short strokes less than a lane apart (NEXT m), side by side, are what is left of a worn arrow or a word: they go. Lines with more than LINE m of paint
  (a double line, a lane line beside an edge line) stay.

    python marking_sense.py [zone ...]        (counts, all zones without a name)"""
import json
import sys

import numpy as np
import shapely
from scipy.spatial import cKDTree

PAST = 9.0             # m behind a stop line
REACH = 0.7            # m a stop line counts beyond its ends
SQUARE = 0.6           # sine between a line and the stop line it crosses, at least
CLEAR = 0.35           # m between an arrow and a line
REST = 4.0             # m
LONG = 12.0            # m
LONE = 3.2             # m
AHEAD = 14.0           # m
NEXT = 0.22, 1.6       # m
LINE = 12.0            # m
ASIDE = 0.45           # m off the course at a distance of nothing, and TURN of the distance more
TURN = 0.09
LEAST = 0.4            # m of paint worth laying


def length(P):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def point(P, s, at):
    return np.array([np.interp(at, s, P[:, 0]), np.interp(at, s, P[:, 1])])


def minus(on, a, b):
    """The painted stretches without a..b."""
    out = []
    for p, q in on:
        out += [[x, y] for x, y in ((p, min(q, a)), (max(p, b), q)) if y - x >= LEAST]
    return out


def bar_axis(p):
    """The middle line of a stop line's outline: its two ends, its width."""
    r = shapely.get_coordinates(shapely.Polygon(p).minimum_rotated_rectangle)
    if len(r) < 5:
        return None
    a, b = np.hypot(*(r[1] - r[0])), np.hypot(*(r[2] - r[1]))
    if a > b:
        return (r[0] + r[3]) / 2, (r[1] + r[2]) / 2, b
    return (r[0] + r[1]) / 2, (r[2] + r[3]) / 2, a


def past_stops(lines, tree, stops):
    n = 0
    for o in stops:
        ax = bar_axis(o["p"])
        if ax is None:
            continue
        a, b, w = ax
        d = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        bar = shapely.linestrings([a - d * REACH, b + d * REACH])
        for i in tree.query(bar, predicate="intersects"):
            ln = lines[i]
            P = np.asarray(ln["p"], float)
            s = length(P)
            g = shapely.linestrings(P)
            x = shapely.intersection(g, bar)
            if x.is_empty or not ln["on"]:
                continue
            c = float(shapely.line_locate_point(g, shapely.centroid(x)))
            t = point(P, s, min(c + 1, s[-1])) - point(P, s, max(c - 1, 0))
            t /= max(np.hypot(*t), 1e-9)
            if abs(t[0] * d[1] - t[1] * d[0]) < SQUARE:
                continue
            lo, hi = ln["on"][0][0], ln["on"][-1][1]
            # the paint on the shorter side of the stop line, if it ends soon
            before, after = c - lo, hi - c
            if after <= before and 0.3 < after < PAST and before > after + 2:
                ln["on"], n = minus(ln["on"], c, s[-1] + 1), n + 1
            elif before < after and 0.3 < before < PAST and after > before + 2:
                ln["on"], n = minus(ln["on"], -1, c), n + 1
    return n


def round_arrows(lines, tree, polys):
    """(lines cut, arrows that go)."""
    cut, gone = 0, set()
    for k, o in enumerate(polys):
        if o["t"] != "arrow":
            continue
        g = shapely.make_valid(shapely.Polygon(o["p"]))
        zone = g.buffer(CLEAR)
        core = g.buffer(0.02)
        for i in tree.query(core, predicate="intersects"):
            ln = lines[i]
            if ln["c"] != o["c"]:
                continue
            P = np.asarray(ln["p"], float)
            s, L = length(P), shapely.linestrings(P)
            hits = shapely.get_parts(shapely.intersection(L, zone))
            q = [float(shapely.line_locate_point(L, shapely.points(c))) for h in hits for c in shapely.get_coordinates(h)]
            if not q:
                continue
            a, b = min(q), max(q)
            if not any(p < b and r > a for p, r in ln["on"]):
                continue
            before = sum(max(min(r, a) - p, 0) for p, r in ln["on"])
            after = sum(max(r - max(p, b), 0) for p, r in ln["on"])
            if before > LONG and after > LONG:
                gone.add(k)
                break
            on = minus(ln["on"], a, b)
            if after < REST:
                on = [x for x in on if x[0] < a]
            if before < REST:
                on = [x for x in on if x[1] > b]
            ln["on"], cut = on, cut + 1
    return cut, gone


def lone_dashes(lines, polys):
    """Which lines are a dash alone."""
    E, D, own = [], [], []
    for i, ln in enumerate(lines):
        P = np.asarray(ln["p"], float)
        s = length(P)
        for a, b in ln["on"]:
            for q, r in ((a, min(a + 1.5, b)), (b, max(b - 1.5, a))):
                p = point(P, s, q)
                t = p - point(P, s, r)
                E.append(p), D.append(t / max(np.hypot(*t), 1e-9)), own.append(i)
    if not E:
        return []
    E, D, own = np.array(E), np.array(D), np.array(own)
    kd = cKDTree(E)
    # a short line that leads up to a sign, an island tip, a stop line or a zebra has its reason
    signs = [shapely.Polygon(o["p"]).buffer(0) for o in polys if o["t"] in ("stop", "nose", "hatch", "tooth", "triangle", "word")]
    st = shapely.STRtree(signs)
    out = []
    ends = {}
    for k, i in enumerate(own):
        ends.setdefault(i, []).append(k)
    for i, ln in enumerate(lines):
        on = ln["on"]
        if not on or sum(b - a for a, b in on) > LONE or i not in ends:
            continue
        ok = False
        for k in ends[i]:
            if len(st.query(shapely.points(E[k]), predicate="dwithin", distance=1.0)):
                ok = True
            for j in kd.query_ball_point(E[k], AHEAD):
                if own[j] == i:
                    continue
                v = E[j] - E[k]
                f = float(v @ D[k])
                off = abs(v[0] * D[k][1] - v[1] * D[k][0])
                if f > -0.3 and off < ASIDE + TURN * max(f, 0) and D[j] @ D[k] < -0.93:
                    ok = True
                    break
            if ok:
                break
        if not ok:
            out.append(i)
    return out


def side_by_side(lines):
    """Takes the strokes out that stand side by side in a lane; how many."""
    seg, own, short = [], [], []
    for i, ln in enumerate(lines):
        P = np.asarray(ln["p"], float)
        s = length(P)
        total = sum(b - a for a, b in ln["on"])
        for k, (a, b) in enumerate(ln["on"]):
            seg.append((point(P, s, a), point(P, s, b)))
            own.append((i, k))
            short.append(b - a <= LONE + 0.8 and total <= LINE)
    if not seg:
        return 0
    S, short = np.array(seg), np.array(short)
    tree = shapely.STRtree(shapely.linestrings(S))
    out = {}
    for q in np.flatnonzero(short):
        a, b = S[q]
        n = np.hypot(*(b - a))
        if n < 1e-6:
            continue
        t = (b - a) / n
        for r in tree.query(shapely.linestrings(S[q]), predicate="dwithin", distance=NEXT[1]):
            if own[r][0] == own[q][0]:
                continue
            c, d = S[r]
            u = (d - c) / max(np.hypot(*(d - c)), 1e-9)
            if abs(u @ t) < 0.93:
                continue
            x = np.sort([(c - a) @ t, (d - a) @ t])
            both = min(x[1], n) - max(x[0], 0)
            if both < 0.4 * min(n, x[1] - x[0]):
                continue
            # how far the other lies beside it, in the middle of the stretch they share
            f = (max(x[0], 0) + min(x[1], n)) / 2
            w = c + u * ((a + f * t - c) @ u)
            if NEXT[0] < np.hypot(*(w - a - f * t)) < NEXT[1]:
                out.setdefault(own[q][0], set()).add(own[q][1])
                break
    for i, ks in out.items():
        lines[i]["on"] = [x for k, x in enumerate(lines[i]["on"]) if k not in ks]
    return sum(map(len, out.values()))


def tidy(data):
    """(the data without what makes no sense, figures). The data given is not changed."""
    lines = [dict(ln, on=[list(x) for x in ln["on"]]) for ln in data["lines"]]
    polys = data["polys"]
    good = [i for i, ln in enumerate(lines) if len(ln["p"]) > 1]
    lines = [lines[i] for i in good]
    tree = shapely.STRtree([shapely.linestrings(np.asarray(ln["p"], float)) for ln in lines])
    rep = {"past_stop": past_stops(lines, tree, [o for o in polys if o["t"] == "stop"])}
    rep["at_arrow"], gone = round_arrows(lines, tree, polys)
    rep["false_arrow"] = len(gone)
    polys = [o for k, o in enumerate(polys) if k not in gone]
    rep["side_by_side"] = side_by_side(lines)
    lines = [ln for ln in lines if ln["on"]]
    alone = lone_dashes(lines, polys)
    rep["lone_dash"] = len(alone)
    rep["where"] = [[round(float(x), 1) for x in lines[i]["p"][0]] for i in alone]
    alone = set(alone)
    return dict(data, lines=[ln for i, ln in enumerate(lines) if i not in alone], polys=polys), rep


def removed(data):
    """The middles (k, 2) of the paint tidy() takes out of the lines, where no paint that stays lies beside them."""
    kept = tidy(data)[0]
    new = {json.dumps(ln["p"]): ln["on"] for ln in kept["lines"]}
    stays = []
    for ln in kept["lines"]:
        P = np.asarray(ln["p"], float)
        s = length(P)
        for a, b in ln["on"]:
            stays += [point(P, s, x) for x in np.arange(a, b + 0.3, 0.3)]
    for o in kept["polys"]:
        stays += [np.asarray(q[:2], float) for q in shapely.get_coordinates(shapely.segmentize(shapely.linestrings(np.asarray(o["p"], float)[:, :2]), 0.3))] if len(o.get("p", ())) > 1 else []
    out = []
    for ln in data["lines"]:
        if len(ln["p"]) < 2:
            continue
        P = np.asarray(ln["p"], float)
        s, stay = length(P), new.get(json.dumps(ln["p"]), [])
        for a, b in ln["on"]:
            left = [[a, b]]
            for p, q in stay:
                left = [y for x in left for y in minus([x], p, q)]
            out += [point(P, s, (p + q) / 2) for p, q in left if q - p > 0.5]
    out = np.array(out).reshape(-1, 2)
    return out[cKDTree(np.array(stays)).query(out)[0] > 0.45] if len(out) and stays else out


def faults(root):
    """For fault_count: how many pieces of paint that make no sense lie on the finished level."""
    import bng
    import lines_orto as lo
    from config import LEVEL_NAME
    from level_shapes import LevelShapes, on_faces
    data = lo.load(LEVEL_NAME)
    if data is None:
        return {"senseless_paint": 0}
    at = removed(data)
    L = LevelShapes(bng.LevelFiles(root), f"levels/{LEVEL_NAME}")
    T = [np.zeros((0, 3, 3))]
    for s in L.shapes:
        if s.group == "roads/markings":
            T += [t for _, t in L.tris(s, lambda m: m in (lo.WHITE, lo.YELLOW))]
    f = on_faces(np.c_[at, np.zeros(len(at))], np.concatenate(T), -1e5, 1e5, 0.03)[0] if len(at) else np.zeros(0)
    return {"senseless_paint": int((f >= 0).sum())}


if __name__ == "__main__":
    import os
    import lines_orto as lo
    total = {}
    for z in sys.argv[1:] or sorted(f.split(".")[0] for f in os.listdir(lo.FOLDER) if f.endswith(".json.gz")):
        d = lo.load(z)
        _, rep = tidy(d)
        rep.pop("where")
        again = tidy(_)[1]
        again.pop("where")
        for k, v in rep.items():
            t = total.setdefault(k, [0, 0])
            t[0] += v
            t[1] += again[k]
        print(z, len(d["lines"]), json.dumps(rep), "left", json.dumps(again), flush=True)
    print("all (before, after)", json.dumps(total))
