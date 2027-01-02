"""The railings that hand-made places have baked into their meshes: found, counted and laid anew with the game's own models.

    python godot/export/railings.py <package folder>             repairs the exported package of a zone (after shopwins.py)
    python godot/export/railings.py <package folder> --count     only counts

michi, 2027-01-01: railings in the middle of the road, two rows of them side by side, ugly ones. The places made by hand stay as they
are in the map and in BeamNG (agreed with MagliasinaNG); this happens only in the package of the Godot game. By rule, for all zones:

  found     thin bars of metal that lie 0.3 to 1.35 m over the feet of upright bars, in the props of a place, beside a road (ROAD_M)
            and about as high as it: not on balconies, nor along stairs
  lane      where a run stands on the carriageway it goes to the edge of it, if that is at most SHIFT_M away; else it goes
  double    of two rows side by side (DOUBLE_M) one goes: upright bars stay before pipes, pipes before beams; a guard rail of the
            map's own before a beam of a place
  floating  a run that hangs over the ground comes down to it, or goes when there is none near
  new       what is left is drawn by instances of guardrail, railing_bars or railing_pipes (godot/rails), which break when they are
            hit; railings with a colour of their own and no fault stay as they were made

Inside: metres, x and y of the map, z up. `faults(...)` is the count before and after.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import re
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "beamng", "ticino"))
import collision                                             # noqa: E402
import tdm                                                   # noqa: E402

METAL = re.compile(r"(metal|galv|ferro|rail|iron|steel|ringh)")
NOT_METAL = re.compile(r"^(free_|mp_auto_|mp_rail_|mp_cart_|mp_boat|mp_cat|mp_house|bld_|mp_fence|mp_post|mp_guidepost|mp_catenary)")
ROAD = re.compile(r"^(mp_road_(asphalt|sett|cobble)|mp_far_asphalt)")
OVER = re.compile(r"^(mp_sidewalk|mp_kerb|mp_walk|mp_island|mp_rb_)")            # what lies on the asphalt and is no lane
ROAD_M, LANE_M, SHIFT_M, MARGIN = 3.5, 0.35, 3.0, 0.25
DOUBLE_M, STEP = 1.25, 0.5
UP_M = .8
PITCH = {"guardrail": 2.8, "railing_bars": 2.0, "railing_pipes": 2.0}
MESH = {"guardrail": "free.italy_guardrails_basic", "railing_bars": "free.railing_bars", "railing_pipes": "free.railing_pipes"}
RANK = {"railing_bars": 3, "railing_pipes": 2, "map": 1.5, "guardrail": 1}


def plain(name):
    return re.sub(r"__[0-9a-f]{8}$", "", name)


def parts_of(P, F):
    """Number of the connected part of every triangle."""
    w = np.unique(np.round(P * 500).astype(np.int64), axis=0, return_inverse=True)[1].ravel()[F]
    n = int(w.max()) + 1
    return connected_components(coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), shape=(n, n)), directed=False)[1][w[:, 0]]


class Bar:
    """A lying or upright thin part: its ends, how thick it is, and the triangles it is made of."""
    def __init__(self, v, tris, src):
        c = v.mean(0)
        d = np.linalg.eigh((v - c).T @ (v - c))[1][:, 2]
        s = (v - c) @ d
        self.a, self.b = c + d * s.min(), c + d * s.max()
        if self.a[2] > self.b[2]:
            self.a, self.b = self.b, self.a
        r = (v - c) - np.outer(s, d)
        self.long = float(np.ptp(s))
        self.tall = float(np.ptp(r[:, 2]))
        side = np.array([-d[1], d[0], 0.0])
        n = np.linalg.norm(side)
        self.wide = float(np.ptp(r @ (side / n))) if n > .2 else float(max(np.ptp(r[:, 0]), np.ptp(r[:, 1])))
        self.up = abs(float(d[2]))
        self.tris, self.src = tris, src


def straight(P, F):
    """The straight lengths of a bent tube: triangles that touch and whose long edges point the same way."""
    w = np.unique(np.round(P * 500).astype(np.int64), axis=0, return_inverse=True)[1].ravel()[F]
    e = P[F[:, [1, 2, 0]]] - P[F]
    L = np.linalg.norm(e, axis=2)
    d = e[np.arange(len(F)), L.argmax(1)]
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    at = {}
    for i, t in enumerate(w):
        for v in t:
            at.setdefault(int(v), []).append(i)
    rows = [(i, j) for l in at.values() for i in l for j in l if i < j and abs(d[i] @ d[j]) > .9985]
    if not rows:
        return []
    r = np.array(rows)
    lab = connected_components(coo_matrix((np.ones(len(r)), (r[:, 0], r[:, 1])), shape=(len(F), len(F))), directed=False)[1]
    return [np.nonzero(lab == k)[0] for k in np.unique(lab) if (lab == k).sum() > 1]


def bars_of(P, F, src):
    """(lying bars, upright bars) of a surface."""
    lie, up = [], []
    if not len(F):
        return lie, up
    k = parts_of(P, F)
    order = np.argsort(k, kind="stable")
    todo = [(t, False) for t in np.split(order, np.nonzero(np.diff(k[order]))[0] + 1)]
    while todo:
        t, cut = todo.pop()
        v = P[np.unique(F[t])]
        size = np.ptp(v, axis=0)
        if size.max() < .25 or len(v) < 3 or len(t) > 5000:
            continue
        b = Bar(v, t, src)
        if b.up > .94 and .35 < b.long < 2.0 and max(b.wide, b.tall) < .22:
            up.append(b)
        elif b.up < .3 and b.long > .6 and b.wide < .30 and b.tall < .42 and b.long > 3.5 * max(b.wide, b.tall):
            lie.append(b)
        elif not cut and max(size[:2]) > 1.5 and len(t) < 3000 and len(t) > 12:
            todo += [(t[q], True) for q in straight(P, F[t])]
    # a spacer high on a post has no foot of its own
    if up:
        f = np.array([u.a for u in up])
        low = cKDTree(f[:, :2]).query_ball_point(f[:, :2], .15)
        up = [u for i, u in enumerate(up) if u.long > .5 and f[low[i], 2].min() > f[i, 2] - .3]
    return lie, up


class Run:
    """One railing: the line of its feet, its kind, its parts."""
    def __init__(self, line, kind, bars, tint, top):
        self.line, self.kind, self.bars, self.tint, self.top = line, kind, bars, tint, top
        self.lane = self.double = self.floating = 0.0
        self.keep = None


def along(a, b, step=STEP):
    n = max(1, int(round(np.linalg.norm(b - a) / step)))
    return a + (b - a) * (np.arange(n + 1) / n)[:, None]


def runs_of(lie, up, tint=None):
    """The railings among the bars: a lying bar belongs to one when at least two upright ones stand in its line below it."""
    if len(up) < 2 or not lie:
        return []
    feet = np.array([u.a for u in up])
    tops = np.array([u.b[2] for u in up])
    tree = cKDTree(feet[:, :2])
    good, n = [], len(up)
    for i, b in enumerate(lie):
        d = b.b - b.a
        L = np.hypot(*d[:2])
        near = np.array(sorted({j for p in along(b.a, b.b) for j in tree.query_ball_point(p[:2], .9)}), int)
        if not len(near) or L < .3:
            continue
        q = feet[near, :2] - b.a[:2]
        s, off = q @ d[:2] / L, np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / L
        z = b.a[2] + np.clip(s / L, 0, 1) * d[2]
        hit = near[(off < .28) & (s > -.35) & (s < L + .35) & (feet[near, 2] < z - .05) & (tops[near] > z - .45) & (z - feet[near, 2] < 1.6)]
        if len(hit) >= (2 if L > 1.2 else 1):
            good.append((i, hit))
            zh = b.a[2] + np.clip((feet[hit, :2] - b.a[:2]) @ d[:2] / L ** 2, 0, 1) * d[2]
            b.rel = float(np.percentile(zh - feet[hit, 2], 96))             # over the feet of the posts, not of the bars between them
    if not good:
        return []
    # bars that share an upright one, or whose ends meet, are one railing
    rows, cols = [], []
    for k, (i, hit) in enumerate(good):
        rows += [k] * len(hit)
        cols += list(hit)
    ends = np.array([p for i, _ in good for p in (lie[i].a, lie[i].b)])
    m = len(good)
    pair = cKDTree(ends * [1, 1, .2]).query_pairs(.35, output_type="ndarray")
    r = np.r_[rows, pair[:, 0] // 2] if len(pair) else np.array(rows)
    c = np.r_[np.array(cols) + m, pair[:, 1] // 2] if len(pair) else np.array(cols) + m
    lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(m + n, m + n)), directed=False)[1]
    out = []
    for g in np.unique(lab[:m]):
        mine = [lie[good[k][0]] for k in np.nonzero(lab[:m] == g)[0]]
        posts = [up[j] for j in np.nonzero(lab[m:] == g)[0]]
        out += split(mine, posts, tint)
    return out


def split(mine, posts, tint):
    """The lines of a connected railing: its highest bars, put end to end; a corner begins a new one."""
    rel = np.array([b.rel for b in mine])
    w = np.array([b.long for b in mine])
    high = rel[np.argsort(-rel)][np.searchsorted(np.cumsum(w[np.argsort(-rel)]), .1 * w.sum())]          # a tenth of it may be higher
    tops = [b for b, h in zip(mine, rel) if h > high - .22]
    left, lines = list(tops), []
    while left:
        b = left.pop(0)
        line = [b.a, b.b]
        grow = True
        while grow:
            grow = False
            for c in left:
                for at_end in (True, False):
                    tip, prev = (line[-1], line[-2]) if at_end else (line[0], line[1])
                    for p, q in ((c.a, c.b), (c.b, c.a)):
                        u, v = (tip - prev)[:2], (q - p)[:2]
                        cos = u @ v / max(1e-6, np.linalg.norm(u) * np.linalg.norm(v))
                        if np.linalg.norm((p - tip)[:2]) < .5 and abs(p[2] - tip[2]) < (1.6 if np.linalg.norm((p - tip)[:2]) < .1 else .35) and cos > .6:
                            line = line + [p, q] if at_end else [q, p] + line
                            left.remove(c)
                            grow = True
                            break
                    if grow:
                        break
                if grow:
                    break
        lines.append(np.array(line))
    out = []
    lines.sort(key=lambda l: -np.linalg.norm(np.diff(l, axis=0), axis=1).sum())
    for line in lines:
        L = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        pts = resample(line)
        if L < 1.5 or any(beside(pts, r.line, .25) > .7 for r in out):
            continue                                         # the other edge of the same bar
        out.append(Run(pts, None, [], tint, 0.0))
    if not out:
        return []
    near = [cKDTree(r.line[:, :2]) for r in out]
    for b in mine + posts:
        d = [t.query(((b.a + b.b) / 2)[:2])[0] for t in near]
        k = int(np.argmin(d))
        if d[k] < .6:
            out[k].bars.append(b)
    for r in out:
        r.top = float(np.median([b.rel for b in r.bars if b.up < .3 and b.rel > high - .22] or [high]))
        r.line = np.column_stack([r.line[:, :2], r.line[:, 2] - r.top])          # the bar tells the slope better than the feet
        r.step = float(np.abs(np.diff(r.line[:, 2])).max()) > .3
        L = len(r.line) * STEP
        own = [b for b in r.bars if b.up < .3]
        r.kind = ("railing_bars" if sum(b.up > .9 for b in r.bars) > 2.5 * L else
                "guardrail" if any(b.tall > .10 and b.long > 1.2 for b in own) and r.top < 1.05 else "railing_pipes")
    return [r for r in out if .45 < r.top < 1.45]


def resample(line, step=STEP):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
    ok = np.r_[True, np.diff(s) > 1e-6]
    s, line = s[ok], line[ok]
    n = max(1, int(round(s[-1] / step)))
    return np.column_stack([np.interp(np.linspace(0, s[-1], n + 1), s, line[:, k]) for k in range(3)])


def normals(line):
    d = np.gradient(line[:, :2], axis=0) if len(line) > 1 else np.array([[1.0, 0]])
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    return np.column_stack([d[:, 1], -d[:, 0]])              # to the right of the way


def beside(a, b, far):
    """Share of the points of line `a` that have `b` beside them, along the same way and as high."""
    return float(near_mask(a, b, far).mean())


def near_mask(a, b, far):
    d, i = cKDTree(b[:, :2]).query(a[:, :2])
    return (d < far) & (np.abs((normals(a) * normals(b)[i]).sum(1)) > .9) & (np.abs(a[:, 2] - b[i, 2]) < 1.2)


class Tops:
    """The height of the triangles over or under a point: of the lanes, and of what lies on them."""
    def __init__(self, tris, lane):
        self.t, self.lane = tris, lane                       # (n, 3, 3), bool
        self.lo, self.hi = tris[:, :, :2].min(1), tris[:, :, :2].max(1)

    def near(self, lo, hi):
        m = (self.lo < hi).all(1) & (self.hi > lo).all(1)
        return Tops(self.t[m], self.lane[m])

    def __call__(self, q, z, down=.9, above=.9):
        """For points q (n, 2) near the height z (n): (highest surface there or nan, is it a lane)."""
        best, lane = np.full(len(q), np.nan), np.zeros(len(q), bool)
        for t, l, lo, hi in zip(self.t, self.lane, self.lo, self.hi):
            m = np.nonzero((q >= lo).all(1) & (q <= hi).all(1))[0]
            if not len(m):
                continue
            a, u, v = t[0], t[1] - t[0], t[2] - t[0]
            det = u[0] * v[1] - u[1] * v[0]
            if abs(det) < 1e-9:
                continue
            p = q[m] - a[:2]
            s, r = (p[:, 0] * v[1] - p[:, 1] * v[0]) / det, (u[0] * p[:, 1] - u[1] * p[:, 0]) / det
            h = a[2] + s * u[2] + r * v[2]
            ok = (s >= -1e-6) & (r >= -1e-6) & (s + r <= 1 + 1e-6) & (h > z[m] - down) & (h < z[m] + above) & ~(h < best[m])
            best[m[ok]], lane[m[ok]] = h[ok], l
        return best, lane


BESIDE = (.1, -.1, .2, -.2, .3, -.3)         # m from its line: an edge that carries a railing
OFFS = np.round(np.arange(-4.0, 4.01, .1), 2)


def judge(r, tops, ground):
    """Puts into r.at how far each point of the run has to go (to the right of its way), into r.keep which points stay."""
    nrm = normals(r.line)
    n = len(r.line)
    Q = (r.line[:, None, :2] + OFFS[None, :, None] * nrm[:, None, :]).reshape(-1, 2)
    near = tops.near(Q.min(0), Q.max(0))
    h, lane = near(Q, np.repeat(r.line[:, 2], len(OFFS)), 1.6, UP_M)
    lane, h = lane.reshape(n, -1), h.reshape(n, -1)
    r.road = bool((lane.any(1)).mean() > .5)
    if not r.road:
        return
    mid = len(OFFS) // 2
    r.near = np.array([np.abs(OFFS[row]).min() if row.any() else 9.0 for row in lane])
    deep = int(LANE_M * 10)
    inside = np.array([row[mid - deep:mid + deep + 1].all() for row in lane])
    r.lane = float(inside.sum() * STEP)
    r.at = np.zeros(n)
    r.keep = np.ones(n, bool)
    if inside.sum() >= 2:
        # the nearer edge, the same side for the whole run
        way = {}
        for side in (-1, 1):
            out = np.full(n, 9.0)
            for i in np.nonzero(inside)[0]:
                row = lane[i, mid::side]
                off = np.nonzero(~row)[0]
                out[i] = off[0] * .1 + MARGIN if len(off) else 9.0
            way[side] = out
        side = min(way, key=lambda s: np.median(way[s][inside]))
        # a run that has ground of its own for most of its way is only helped over a little; asphalt may lie under a pavement's railing
        far = SHIFT_M if inside.mean() > .3 else 1.2
        late = inside & (way[side] > far + MARGIN)
        r.keep &= ~late if late.sum() > 3 else True
        inside = inside & ~late
        go = np.where(inside & r.keep, side * way[side], 0.0)
        if (inside & r.keep).any():
            # its neighbours come along, no bend sharper than 1 to 6
            for i in np.nonzero(go)[0]:
                go = np.where(np.abs(go) < np.abs(go[i]) - np.abs(np.arange(n) - i) * STEP / 6,
                              np.sign(go[i]) * (np.abs(go[i]) - np.abs(np.arange(n) - i) * STEP / 6), go)
        r.at = go
    if ground is not None:
        p = r.line[:, :2] + r.at[:, None] * nrm
        # posts of a place may be sunk: what they come out of lies up to UP_M over their feet
        under, _ = near(p, r.line[:, 2], 3.0, UP_M)
        g = ground(np.column_stack([p, r.line[:, 2]]))
        r.under = np.fmax(under, np.where(g < r.line[:, 2] + UP_M, g, np.nan))
        # on the edge of a drop its line may already hang over what lies below: what carries it is then close beside its feet
        low = ~(r.line[:, 2] - r.under < .25)
        for o in BESIDE:
            if not low.any():
                break
            h, _ = near(p[low] + o * nrm[low], r.line[low, 2], .25, .3)
            i = np.nonzero(low)[0][np.isfinite(h)]
            r.under[i] = r.line[i, 2]                # it stays as high as it is
            low[i] = False
        gap = r.line[:, 2] - r.under
        air = gap > .35
        r.floating = float(air.sum() * STEP)
        r.air = air


def doubles(runs, rails):
    """Which points go because a better railing stands beside them. rails: lines of the map's own guard rails.
    Returns the metres, and for every own rail (its pieces) which go."""
    metres, gone = 0.0, [np.zeros(len(l), bool) for l in rails]
    score = lambda r: (RANK[r.kind], r.keep.sum())
    runs = [r for r in runs if r.road]
    for i, r in enumerate(runs):
        r.double = 0.0
    for i, r in enumerate(runs):
        for q in runs[i + 1:]:
            if r.keep.sum() < 2 or q.keep.sum() < 2:
                continue
            lose, win = (r, q) if score(r) < score(q) else (q, r)
            if not (lose.line[:, :2].min(0) - 2 < win.line[:, :2].max(0)).all() or not (win.line[:, :2].min(0) - 2 < lose.line[:, :2].max(0)).all():
                continue
            m = near_mask(lose.line, win.line, DOUBLE_M) & lose.keep
            if m.sum() > 2:
                lose.double += m.sum() * STEP
                metres += m.sum() * STEP
                lose.keep &= ~m
    for r in runs:
        for k, line in enumerate(rails):
            if r.keep.sum() < 2 or np.linalg.norm(line.mean(0)[:2] - r.line.mean(0)[:2]) > len(line) * 2 + len(r.line):
                continue
            if RANK[r.kind] > RANK["map"]:
                m = near_mask(line, r.line[r.keep], DOUBLE_M) & ~gone[k]
                gone[k] |= m
                metres += m.sum() * 2.8
            else:
                m = near_mask(r.line, resample(line), DOUBLE_M) & r.keep
                r.keep &= ~m
                r.double += m.sum() * STEP
                metres += m.sum() * STEP
    return metres, gone


def chains(xf):
    """The map's guard rail modules (x, y, z, way x, way y) as lines: [(indices)]; a module follows when its middle is about 2.8 m on."""
    if not len(xf):
        return []
    tree, nxt = cKDTree(xf[:, :2]), {}
    for i, p in enumerate(xf):
        for j in tree.query_ball_point(p[:2] + 2.8 * p[3:5], .5):
            if j != i and p[3:5] @ xf[j, 3:5] > .7 and abs(p[2] - xf[j, 2]) < 1:
                nxt[i] = j
    first = set(range(len(xf))) - set(nxt.values())
    out = []
    for i in sorted(first):
        c = [i]
        while c[-1] in nxt and nxt[c[-1]] not in c:
            c.append(nxt[c[-1]])
        out.append(c)
    return out


def pieces(r):
    """[(model, x, y, z, angle, slope)] for what is left of a run."""
    nrm = normals(r.line)
    line = np.column_stack([r.line[:, :2] + r.at[:, None] * nrm, r.line[:, 2]])
    if getattr(r, "under", None) is not None:
        gap = line[:, 2] - r.under
        line[:, 2] = np.where(np.isfinite(gap) & ((gap > .25) | (gap < -.06)) & (gap < 1.3), r.under, line[:, 2])
        r.keep = r.keep & ~(np.isfinite(gap) & (gap >= 1.3))
    out = []
    idx = np.nonzero(r.keep)[0]
    for part in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1) if len(idx) else []:
        if len(part) < 3:
            continue
        p = line[part]
        p[:, 2] = np.convolve(np.pad(p[:, 2], 2, "edge"), np.ones(5) / 5, "valid")
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
        step = PITCH[r.kind]
        n = max(1, math.ceil(s[-1] / step - .08))
        t = np.linspace(0, s[-1], n + 1) if s[-1] >= step else np.array([s[-1] / 2 - step / 2, s[-1] / 2 + step / 2])
        e = np.column_stack([np.interp(t, s, p[:, k]) for k in range(3)])
        if s[-1] < step:
            way = (p[-1] - p[0]) / s[-1]
            e = np.array([p.mean(0) - way * step / 2, p.mean(0) + way * step / 2])
        for a, b in zip(e[:-1], e[1:]):
            c, d = (a + b) / 2, b - a
            out.append((r.kind, *c, math.atan2(d[1], d[0]), math.atan2(d[2], np.hypot(*d[:2])), ""))
        if r.kind == "guardrail":
            for first, k in ((True, -n), (False, -1)):
                _, x, y, z, way, slope, _ = out[k]
                s = -1.5 if first else 1.5
                out.append((r.kind, x + s * math.cos(way), y + s * math.sin(way), z + s * math.tan(slope), way, slope, "first" if first else "last"))
    return out


def faces_road(r, tops):
    """The front of a beam looks to the lane: +1 when that is to the left of the run's way."""
    nrm = normals(r.line)
    tot = 0
    for o in (.8, 1.6, 2.4, 3.2):
        for side in (1, -1):
            q = r.line[:, :2] + side * o * nrm
            tot -= side * int(tops.near(q.min(0), q.max(0))(q, r.line[:, 2])[1].sum())
    return 1 if tot > 0 else -1


def work(groups, tops, rails, ground):
    """groups: [(P, F, src, tint)] of metal surfaces. Returns the runs beside a road and the numbers."""
    runs = []
    lie, up = {}, {}
    for P, F, src, tint in groups:
        a, b = bars_of(P, F, src)
        lie.setdefault((src[0], tint), []).extend(a)
        up.setdefault((src[0], tint), []).extend(b)
    for k in lie:
        runs += runs_of(lie[k], up[k], k[1])
    for r in runs:
        judge(r, tops, ground)
    runs = [r for r in runs if r.road]
    metres, gone = doubles(runs, rails)
    return runs, gone, {"runs": len(runs), "metres": round(sum(len(r.line) * STEP for r in runs), 1), "lane": round(sum(r.lane for r in runs), 1),
                  "double": round(float(metres), 1), "floating": round(sum(r.floating for r in runs), 1)}


# ---------------------------------------------------------------------------------------------- the package
class Package:
    def __init__(self, folder):
        self.dir = folder
        self.man = json.load(open(os.path.join(folder, "manifest.json")))
        self.mats = json.load(open(os.path.join(folder, "materials.json")))
        self.tiles, self.mesh = {}, {}
        for f in glob.glob(os.path.join(folder, "tiles", "*.json")):
            self.tiles[tuple(map(int, os.path.basename(f)[:-5].split("_")))] = json.load(open(f))

    def load(self, mesh):
        if mesh not in self.mesh:
            with open(os.path.join(self.dir, "mesh", mesh + ".tdm"), "rb") as f:
                self.mesh[mesh] = tdm.decode(f.read())
        return self.mesh[mesh]

    def grey(self, name):
        """Plain metal: no colour of its own."""
        m = self.mats[name]
        c = np.array(m["color"][:3], float)
        if m.get("albedo"):
            from PIL import Image
            im = Image.open(os.path.join(self.dir, m["albedo"])).convert("RGB")
            c = c * np.asarray(im.resize((16, 16)), float).mean((0, 1)) / 255
        return bool(np.ptp(c) < .12 and c.max() > .3)

    def read(self):
        groups, tris, lane, xf, self.at = [], [], [], [], {}
        boxes = []
        for t, tile in self.tiles.items():
            at = np.array([t[0] * 384.0, 0, -t[1] * 384.0])
            for o in tile["objects"]:
                if o["group"].startswith("props/") and "q" not in o and not o["mesh"].startswith("free.") and os.path.exists(os.path.join(self.dir, "mesh", o["mesh"] + ".tdm")):
                    with open(os.path.join(self.dir, "mesh", o["mesh"] + ".tdm"), "rb") as f:
                        b = f.read()
                    used = re.findall(r'"material":"([^"]+)"', b[8:8 + int.from_bytes(b[4:8], "little")].decode())
                    if not any(METAL.search(plain(m)) and not NOT_METAL.match(m) for m in used):
                        continue
                    self.mesh[o["mesh"]] = d = tdm.decode(b)
                    here = at + np.array(o["p"])
                    self.at[o["mesh"]] = here
                    for i, s in enumerate(d["lods"][0]["surfaces"]):
                        if METAL.search(plain(s["material"])) and not NOT_METAL.match(s["material"]):
                            P = s["pos"].astype(float) + here
                            groups.append((np.column_stack([P[:, 0], -P[:, 2], P[:, 1]]), s["index"].reshape(-1, 3).astype(int), (o["mesh"], i), self.grey(s["material"])))
                            boxes.append((groups[-1][0].min(0) - 6, groups[-1][0].max(0) + 6))
                    for s in d["lods"][0]["surfaces"]:                     # what the place itself has to stand on
                        if not METAL.search(plain(s["material"])):
                            P = s["pos"].astype(float) + here
                            T = np.column_stack([P[:, 0], -P[:, 2], P[:, 1]])[s["index"].reshape(-1, 3)]
                            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                            T = T[np.abs(n[:, 2]) > .7 * np.linalg.norm(n, axis=1)]
                            tris.append(T)
                            lane.append(np.zeros(len(T), bool))
            for g in tile["instances"]:
                if "guardrails_basic" in g["mesh"] and "_end_" not in g["mesh"]:
                    for k, x in enumerate(g["xf"]):
                        c = 1 - 2 * (x[4] ** 2 + x[5] ** 2), -(2 * (x[3] * x[5] - x[4] * x[6]))
                        n = math.hypot(*c)
                        xf.append((at[0] + x[0], -(at[2] + x[2]), x[1], c[0] / n, c[1] / n, t, tile["instances"].index(g), k))
        self.xf = xf
        lo, hi = np.array([b[0] for b in boxes]), np.array([b[1] for b in boxes])
        for t, tile in self.tiles.items():
            at = np.array([t[0] * 384.0, 0, -t[1] * 384.0])
            if not len(lo) or not ((lo[:, 0] < at[0] + 500) & (hi[:, 0] > at[0] - 120) & (lo[:, 1] < -at[2] + 500) & (hi[:, 1] > -at[2] - 120)).any():
                continue
            for o in tile["objects"]:
                if o["group"] == "walls":
                    pass
                elif not o["group"].startswith("roads/") or "marking" in o["group"] or "wear" in o["group"]:
                    continue
                here = at + np.array(o["p"])
                for s in self.load(o["mesh"])["lods"][0]["surfaces"]:
                    n = plain(s["material"])
                    if ROAD.match(n) or OVER.match(n) or n.endswith("_top") or "yard" in n or "path" in n:
                        P = s["pos"].astype(float) + here
                        T = np.column_stack([P[:, 0], -P[:, 2], P[:, 1]])[s["index"].reshape(-1, 3)]
                        a, b = T.min(1), T.max(1)
                        m = np.zeros(len(T), bool)
                        for l, h in zip(lo, hi):
                            m |= (a[:, :2] < h[:2]).all(1) & (b[:, :2] > l[:2]).all(1)
                        tris.append(T[m])
                        lane.append(np.full(m.sum(), bool(ROAD.match(n))))
        tops = Tops(np.concatenate(tris) if tris else np.zeros((0, 3, 3)), np.concatenate(lane) if lane else np.zeros(0, bool))
        return groups, tops

    def ground(self, p):
        q, n = self.man["square"], 257
        out = np.full(len(p), np.nan)
        for i, (x, y, _) in enumerate(p):
            t = int(x // 384), int(y // 384)
            path = os.path.join(self.dir, "terrain", "%d_%d.bin" % t)
            if t not in self.__dict__.setdefault("hf", {}):
                self.hf[t] = np.fromfile(path, "<u2", n * n).reshape(n, n) if os.path.exists(path) else None
            a = self.hf[t]
            if a is not None:
                u, v = (x - t[0] * 384) / q, (y - t[1] * 384) / q
                k, j = min(int(u), n - 2), min(int(v), n - 2)
                u, v = u - k, v - j
                out[i] = self.man["z0"] + self.man["max_height"] / 65535 * (
                    (a[j, k] * (1 - u) + a[j, k + 1] * u) * (1 - v) + (a[j + 1, k] * (1 - u) + a[j + 1, k + 1] * u) * v)
        return out


# ---------------------------------------------------------------------------------------------- the repair
class Away:
    """The room that the old runs take up: a part of a mesh or of the collision that lies wholly in it is theirs."""
    def __init__(self, runs, half=.22):
        self.P = np.concatenate([resample(r.line, .1) for r in runs]) if runs else np.zeros((0, 3))
        self.top = np.concatenate([np.full(len(resample(r.line, .1)), r.top) for r in runs]) if runs else np.zeros(0)
        self.half = half
        self.tree = cKDTree(self.P[:, :2]) if len(self.P) else None

    def box(self):
        return self.P.min(0) - 1, self.P.max(0) + 1

    def __call__(self, V):
        d, i = self.tree.query(V[:, :2], distance_upper_bound=self.half)
        ok = np.isfinite(d)
        h = np.full(len(V), 9.0)
        h[ok] = V[ok, 2] - self.P[i[ok], 2]
        return ok & (h > -1.7) & (h < self.top[np.minimum(i, len(self.top) - 1)] + 1.5), h

    def parts(self, P, F):
        """Triangles of the parts that lie in the room and rise over what a kerb or a foot of a wall does."""
        gone = np.zeros(len(F), bool)
        if self.tree is None or not len(F):
            return gone
        lo, hi = self.box()
        if (P.min(0) > hi).any() or (P.max(0) < lo).any():
            return gone
        k = parts_of(P, F)
        inside, h = self(P)
        bad = np.unique(k[~inside[F].all(1)])
        kk = np.setdiff1d(np.unique(k), bad)
        for q in kk:
            t = k == q
            z = h[np.unique(F[t])]
            gone |= t & (z.max() > .35)
        return gone


def without(s, gone):
    F = np.asarray(s["index"]).reshape(-1, 3)[~gone]
    if not len(F):
        return None
    use, ix = np.unique(F, return_inverse=True)
    return {**s, **{k: np.asarray(s[k])[use] for k in ("pos", "normal", "uv", "uv2", "color", "marks") if s.get(k) is not None}, "index": ix.reshape(-1).astype(np.uint32)}


def write(path, b):
    """a new file, so that a copy of the folder made with hard links stays as it was"""
    if os.path.exists(path):
        os.remove(path)
    with open(path, "wb") as f:
        f.write(b)
    return hashlib.sha256(b).hexdigest()


def quaternion(way, slope):
    """Of an instance: x along the way (an angle of the map) and up the slope, z to the right of it, where the road is."""
    c, s = math.cos(slope / 2), math.sin(slope / 2)
    a, b = math.cos(way / 2), math.sin(way / 2)              # about y, which is up in the package
    return [b * s, b * c, a * s, a * c]


def model_mesh(name):
    d = json.load(open(os.path.join(HERE, "..", "rails", "pack", name + "_1.json")))
    r = np.array(d["rows"], np.float32).reshape(-1, 9)
    c = np.column_stack([np.repeat((r[:, 8:] * 165).astype(np.uint8), 3, 1), np.full(len(r), 255, np.uint8)])
    return tdm.encode([{"end_m": 0, "surfaces": [{"material": "free_metal", "pos": r[:, :3], "normal": r[:, 3:6], "uv": r[:, 6:8], "uv2": None, "color": c,
                                                  "marks": None, "index": np.array(d["index"], np.uint32)}]}])


def survey(folder):
    """(package, the runs, which of the map's own rails go, their chains, the numbers, the ground)"""
    pk = Package(folder)
    groups, tops = pk.read()
    X = np.array([x[:5] for x in pk.xf]).reshape(-1, 5)
    ch = [c for c in chains(X) if len(c) > 1]
    runs, gone, n = work(groups, tops, [X[c][:, :3] for c in ch], pk.ground)
    return pk, runs, gone, ch, n, tops


def in_lane(new, tops):
    """Of pieces (n, [x, y, z, way]): which stand with asphalt on both sides."""
    x, y, z, way = new.T
    side = np.column_stack([np.sin(way), -np.cos(way)])
    q = np.concatenate([np.column_stack([x, y]) + o * side for o in (-LANE_M, 0, LANE_M)])
    return tops.near(q.min(0), q.max(0))(q, np.tile(z, 3), 1.6, .6)[1].reshape(3, -1).all(0)


def settled(r, tops):
    """The pieces of a run; one that still stands in the lane, where the edge bends away, is left out."""
    mine = pieces(r)
    new = np.array([p[1:5] for p in mine if not p[6]]).reshape(-1, 4)
    if len(new) and (bad := in_lane(new, tops)).any():
        mine = [p for p in mine if not any(math.hypot(p[1] - q[0], p[2] - q[1]) < 1.6 for q in new[bad])]
        new = new[~bad]
    return mine, new


def after(runs, tops, n):
    """The same two faults among the new pieces: metres in the lane, metres beside another row."""
    lane = double = 0
    for i, r in enumerate(runs):
        if not len(r.new):
            continue
        way = r.new[:, 3]
        side = np.column_stack([np.sin(way), -np.cos(way)])
        lane += in_lane(r.new, tops).sum() * PITCH[r.kind]
        for o in runs[i + 1:]:
            if len(o.new):
                d = np.linalg.norm(r.new[:, None, :2] - o.new[None, :, :2], axis=2)
                same = np.abs(np.cos(r.new[:, None, 3] - o.new[None, :, 3])) > .9
                off = np.abs(((o.new[None, :, :2] - r.new[:, None, :2]) * side[:, None]).sum(2))
                double += ((d < 2) & same & (off < DOUBLE_M) & (off > .15)).any(1).sum() * PITCH[r.kind]
    n["lane after"], n["double after"] = round(float(lane), 1), round(float(double), 1)


def repair(folder):
    pk, runs, gone, ch, n, tops = survey(folder)
    runs = [r for r in runs if r.tint or r.kind == "guardrail" or r.lane or r.double or r.floating > 1]
    away = Away(runs)
    # the old ones out of their meshes, all levels; what the finest level knows by name, the coarser by its room
    mine = {}
    for r in runs:
        for b in r.bars:
            mine.setdefault(b.src, []).append(b.tris)
    for mesh, at in pk.at.items():
        d, cut = pk.mesh[mesh], False
        for i, lod in enumerate(d["lods"]):
            keep = []
            for j, s in enumerate(lod["surfaces"]):
                if METAL.search(plain(s["material"])) and not NOT_METAL.match(s["material"]):
                    P = s["pos"].astype(float) + at
                    F = s["index"].reshape(-1, 3).astype(int)
                    g = away.parts(np.column_stack([P[:, 0], -P[:, 2], P[:, 1]]), F)
                    if i == 0 and (mesh, j) in mine:
                        g[np.concatenate(mine[mesh, j])] = True
                    if g.any():
                        cut, s = True, without(s, g)
                if s is not None:
                    keep.append(s)
            lod["surfaces"] = keep
        if cut and all(l["surfaces"] for l in d["lods"]):
            pk.man["meshes"][mesh] = write(os.path.join(folder, "mesh", mesh + ".tdm"), tdm.encode(d["lods"]))
    # and out of the collision
    cells = {(int(x // 64) + a, int(y // 64) + b) for x, y in away.P[::20, :2] for a in (-1, 0, 1) for b in (-1, 0, 1)}
    for i, j in sorted(cells):
        path = os.path.join(folder, "col", "c_%d_%d.bin" % (i, j))
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            old = collision.read_cell(f.read(), i * 64.0, j * 64.0)
        by, cut = {}, 0
        for t, P, T in old:
            by.setdefault(t, []).append((P, T))
        for t in by:
            off = np.cumsum([0] + [len(p) for p, _ in by[t]])[:-1]
            P = np.concatenate([p for p, _ in by[t]])
            T = np.concatenate([q + o for (_, q), o in zip(by[t], off)])
            g = away.parts(P, T)
            cut += g.sum()
            by[t] = [(P, T[~g])]
        if cut and any(len(v[0][1]) for v in by.values()):
            n["solid triangles"] = n.get("solid triangles", 0) + int(cut)
            tmp = path + ".new"
            collision.write_cell(tmp, i * 64.0, j * 64.0, {t: v for t, v in by.items() if len(v[0][1])}, list(range(collision.TYPE_BITS)))
            os.replace(tmp, path)
            with open(path, "rb") as f:
                pk.man["col"]["c_%d_%d" % (i, j)] = hashlib.sha256(f.read()).hexdigest()
    # the map's own guard rails that stand before a railing
    drop, changed = {}, set()
    for c, g in zip(ch, gone):
        for k in np.array(c)[g]:
            _, _, _, _, _, t, which, place = pk.xf[k]
            drop.setdefault((t, which), set()).add(place)
    for (t, which), places in drop.items():
        g = pk.tiles[t]["instances"][which]
        for k in ("xf", "ids"):
            if k in g:
                g[k] = [v for i, v in enumerate(g[k]) if i not in places]
        changed.add(t)
    # the new ones
    new, laid = {}, 0.0
    for r in runs:
        turn = math.pi if r.kind == "guardrail" and faces_road(r, tops) > 0 else 0.0
        mine, r.new = settled(r, tops)
        for model, x, y, z, way, slope, end in mine:
            t = int(x // 384), int(y // 384)
            if t not in pk.tiles:
                continue
            # turned round, the beginning of the run is the far end of its beam
            name = MESH[model] + ("" if not end else "_end_cw" if (end == "first") != bool(turn) else "_end_ccw")
            q = quaternion(way + turn, -slope if turn else slope)
            new.setdefault((t, name), []).append([round(float(v), 4) for v in (x - t[0] * 384, z, -(y - t[1] * 384), *q, 1.0)])
            laid += PITCH[model] if not end else 0
    for (t, name), xf in new.items():
        rows = pk.tiles[t]["instances"]
        g = next((g for g in rows if g["mesh"] == name and g["group"] == "forest"), None)
        if g is None:
            rows.append({"group": "forest", "mesh": name, "radius": 4, "xf": xf})
        else:
            if "ids" in g:
                g["ids"] += ["g:railing@%d,%d" % (v[0] * 100, v[2] * 100) for v in xf]
            g["xf"] += xf
        changed.add(t)
    for t in changed:
        tile = pk.tiles[t]
        tile["instances"] = [g for g in tile["instances"] if g["xf"]]
        key = "%d_%d" % t
        pk.man["tiles"][key]["objects"] = write(os.path.join(folder, "tiles", key + ".json"), json.dumps(tile, separators=(",", ":")).encode())
    with open(os.path.join(folder, "origins.json")) as f:
        origins = json.load(f)
    for name in {k[1] for k in new}:
        path = os.path.join(folder, "mesh", name + ".tdm")
        if not os.path.exists(path):
            kind = name[5:]
            if not kind.startswith("railing"):
                raise SystemExit(name + " is not in the package")
            pk.man["meshes"][name] = write(path, model_mesh(kind))
            origins["mesh/%s.tdm" % name] = "meshes/%s.tdm" % kind
    write(os.path.join(folder, "origins.json"), json.dumps(origins, separators=(",", ":")).encode())
    write(os.path.join(folder, "manifest.json"), json.dumps(pk.man, separators=(",", ":")).encode())
    after(runs, tops, n)
    n["laid"], n["guard rails gone"] = round(laid, 1), int(sum(len(v) for v in drop.values()))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--count", action="store_true")
    a = ap.parse_args()
    if not a.count:
        print("railings:", json.dumps(repair(a.folder)))
        return
    _, runs, _, _, n, _ = survey(a.folder)
    for r in sorted(runs, key=lambda r: -r.lane - r.double):
        c = r.line[len(r.line) // 2]
        print("%-34s %-13s grey %d  %.1f m top %.2f at %.1f %.1f %.1f  lane %.1f double %.1f air %.1f" % (
            r.bars[0].src[0][-34:] if r.bars else "?", r.kind, r.tint, len(r.line) * STEP, r.top, *c, r.lane, r.double, r.floating))
    print("railings:", json.dumps(n))


if __name__ == "__main__":
    main()
