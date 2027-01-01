"""The white and yellow paint of the roads laid where the 10 cm aerial photo shows it (2026-12-30; a finishing step of build_level.py,
FINISH; alone: python lines_orto.py ROOT [REPORT] [DATA]). It works on a build (.dae) and on a finished level (.cdae).

michi, 2026-12-29, on the lines, arrows and stop lines the rules had made up: "prendile da swisstopo e disegnale bene". lines_photo.py,
lines_chain.py and lines_symbols.py measured them; dati/strisce_orto/<zone>.json.gz holds, in level coordinates, the lines (smooth
curves, and where along them there is paint), the other shapes (arrows, stop lines, teeth, hatching) and `seen`, the road surface the
photo shows. Here
1. the old paint goes wherever the photo sees the road, whether something new takes its place or not. It stays where the photo is
   blind: under trees, bridges and roofs, in tunnels, outside of the survey. Crossings (zebra_photo), words, bus stops and car parks stay;
2. an old line that is hidden in part is cut square; in a short hidden patch (PATCH) it stays only between two new ones, elsewhere the
   old layout would stand there alone; old arrows and bars stay only well inside a hidden area (BLIND). Where a new line ends the old
   one that goes on is led to it over BLEND m;
3. the new paint is laid on the topmost road faces. A line keeps to its level: one that runs along a bridge does not drop off it, one that
   goes on under a bridge goes under it. Where the kerb or the end of the asphalt of the level lies over a line it moves in by up to SHIFT m."""
import base64
import gzip
import json
import math
import os
import re
import sys
import time
import zlib

import bng
import marking_sense
import numpy as np
import shapely
import straight_lines as sl
import zebra_photo as zp
from config import LEVEL_NAME
from level_shapes import LevelShapes, Terrain, parts_of, plain, write_files
from markings_net import CARRIAGE_MATS, LIFT, ROAD_MATS
from markings_rules import runs
from road_mesh import TriSurface
from scipy.ndimage import binary_erosion, gaussian_filter1d, grey_dilation
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "strisce_orto")
YELLOW_MIN = 6.0       # m: a shorter continuous yellow line is the side of a parking box
WHITE, YELLOW = sl.WHITE, sl.YELLOW
STEP = 0.5             # m between the points of a laid line
SIDE = 0.6             # m beside a line the photo may show the road (a line lies at its edge)
OVER = 1.5             # m: something this far above the paint hides it from the photo
SEEN = 0.5             # of a shape that must be in sight for it to go
PATCH = 25.0           # m: in a hidden stretch shorter than this (cars, a tree, the shade of a house) an old line stays only where it joins
                       # new ones at both ends
STUB = 1.5             # m: under a bridge too a shorter piece goes
BLIND = 8.0            # m to the next place in sight: nearer to it an old arrow or bar goes
ASIDE = 2.0            # m beside a new line: an old one there belongs to another layout
BESIDE = 0.5           # m from a new line an old one is the same
BLEND = 12.0           # m over which an old line is led to the end of a new one
JUMP = 1.2             # m it may lie beside it there
REACH = 15.0           # m a continuous line is lengthened to meet it
ALONG = 0.94           # cosine between two lines that run the same way (the longest side of a triangle of a strip lies askew in it)
SHIFT = 0.6            # m a line may move sideways to lie on the asphalt of the level
LEAST = 0.4            # m, a shorter piece of a line is not laid
DECK = 0.4             # m between two points of a line: another level
CLIMB = 0.2            # m a road climbs over one metre, at most
CELL = 8.0             # m: road faces count only near paint


# ---------------------------------------------------------------------- the data
def load(level, folder=None):
    """The survey of the level (ti_1_0; the Malcantone: malcantone), or None."""
    for name in (level, "malcantone") if not level.startswith("ti_") else (level,):
        f = os.path.join(folder or FOLDER, f"{name}.json.gz")
        if os.path.exists(f):
            with gzip.open(f, "rt") as h:
                return json.load(h)
    return None


class Seen:
    """Where the photo shows the road."""
    def __init__(self, d):
        self.x0, self.y0, self.cell, self.w, self.h = float(d["x0"]), float(d["y0"]), float(d["cell"]), int(d["w"]), int(d["h"])
        b = np.frombuffer(zlib.decompress(base64.b64decode(d["bits"])), np.uint8)
        self.m = np.unpackbits(b)[:self.w * self.h].reshape(self.h, self.w).astype(bool)
        j, i = np.nonzero(self.m & ~binary_erosion(self.m))
        self.rim = cKDTree(np.column_stack([self.x0 + (i + .5) * self.cell, self.y0 + (j + .5) * self.cell])) if len(i) else None

    @staticmethod
    def pack(m, x0, y0, cell=1.0):
        """The entry `seen` of the data file from the mask m, row 0 = south."""
        return {"x0": x0, "y0": y0, "cell": cell, "w": int(m.shape[1]), "h": int(m.shape[0]),
                "bits": base64.b64encode(zlib.compress(np.packbits(m).tobytes(), 9)).decode()}

    def at(self, x, y):
        i, j = (np.floor((np.asarray(v) - o) / self.cell).astype(np.int64) for v, o in ((x, self.x0), (y, self.y0)))
        ok = (i >= 0) & (i < self.w) & (j >= 0) & (j < self.h)
        return ok & self.m[np.where(ok, j, 0), np.where(ok, i, 0)]

    def far(self, P):
        """How far the points P (n, 2) lie from the next place in sight; 0 in sight."""
        if self.rim is None:
            return np.full(len(P), np.inf)
        return np.where(self.at(P[:, 0], P[:, 1]), 0.0, self.rim.query(P)[0])


def stretches(line, step=STEP):
    """[(n, 2)] the painted stretches of a line of the data, points about `step` m apart."""
    P = np.asarray(line["p"], float)
    if len(P) < 2:
        return []
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    k = np.r_[True, np.diff(s) > 1e-6]
    P, s, out = P[k], s[k], []
    for a, b in line["on"]:
        a, b = max(a, 0.0), min(b, s[-1])
        if b - a >= LEAST:
            g = np.linspace(a, b, max(int(math.ceil((b - a) / step)), 1) + 1)
            out.append(np.column_stack([np.interp(g, s, P[:, i]) for i in (0, 1)]))
    return out


# ---------------------------------------------------------------------- the levels
class Ground:
    """The road faces of the level near the paint, what lies on top of them (kerbs, pavements, islands), and the terrain."""
    def __init__(self, paved, lids, terrain=None):
        self.S, self.lids = TriSurface(paved), TriSurface(lids) if len(lids) else None
        self.terrain = terrain

    def _buried(self, x, y, z):
        return self.terrain is not None and self.terrain.at(x, y) > z + OVER

    def top(self, x, y):
        """The height of the road the photo shows at x, y; nan: none, or the ground lies over it."""
        z = self.S.height(x, y, "high")
        return np.where(self._buried(x, y, np.nan_to_num(z, nan=1e9)), np.nan, z) if self.terrain is not None else z

    def hidden(self, x, y, z):
        """Is the paint at the height z under another road or in the ground?"""
        h = self.S.height(x, y, "high") > z + OVER
        return h | self._buried(x, y, z)

    def free(self, x, y, z):
        """Can paint lie there: a road face at about z, and no kerb or island on it?"""
        h = self.S.height(x, y, "near", z)
        ok = np.abs(h - z) < 0.5
        if self.lids is not None:
            c = self.lids.height(x, y, "near", z)
            ok &= ~((c > h + LIFT) & (c < h + 1.0))
        return ok


def normals(P):
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    return np.column_stack([-t[:, 1], t[:, 0]])


def level_path(hi, lo, near_deck, step=None):
    """The height of a line at each of its points from the highest and the lowest road there: the way that jumps least and lies on
    top where it can; nan where it lies on none. near_deck: another road lies above, less than 1 m beside the point. step (n - 1): m between the points: over
    the gap between two dashes a steep road climbs more than DECK."""
    n = len(hi)
    deck = np.full(n, DECK) if step is None else np.r_[DECK, DECK + CLIMB * np.maximum(np.asarray(step) - STEP, 0)]
    if np.isfinite(hi).all() and not near_deck.any() and (np.abs(np.diff(hi)) < deck[1:]).all():
        return hi
    Z = [[(0.0, hi[i]), (0.3, lo[i]), (1.0, math.nan)] for i in range(n)]
    cost, back = [0.0] * 3, []
    for i in range(n):
        new, frm = [], []
        for c, z in Z[i]:
            here = 1e9 if c < 1 and not math.isfinite(z) else c + (1.5 if near_deck[i] and math.isfinite(z) else 0)
            best = (1e18, 0)
            for k in range(3):
                if i == 0:
                    best = (0.0, k)
                    break
                q = Z[i - 1][k][1]
                a, b = math.isfinite(q), math.isfinite(z)
                go = cost[k] + (5.0 if a != b else 0.0 if not a or abs(q - z) < deck[i] else 10.0)
                if go < best[0]:
                    best = (go, k)
            new.append(best[0] + here)
            frm.append(best[1])
        cost, back = new, back + [frm]
    k, out = int(np.argmin(cost)), np.full(n, np.nan)
    for i in range(n - 1, -1, -1):
        out[i] = Z[i][k][1]
        k = back[i][k]
    return out


def on_roads(lines, G):
    """[(P, z, width)] of the pieces [(P, width, whole line it belongs to)] as they lie on the roads of the level, moved in from kerbs."""
    if not lines:
        return []
    P = np.concatenate([p for p, *_ in lines])
    N = np.concatenate([normals(p) for p, *_ in lines])
    W = np.concatenate([np.full(len(p), w) for p, w, _ in lines])
    at = np.r_[0, np.cumsum([len(p) for p, *_ in lines])]
    hi, lo = G.top(*P.T), G.S.height(*P.T, "low")
    side = np.stack([G.top(*(P + N * t).T) for t in (1.0, -1.0, 0.4, -0.4)])
    with np.errstate(invalid="ignore"):
        deck = (np.nan_to_num(side[:2], nan=-1e9) > np.nan_to_num(hi, nan=1e9) + 2.0).any(0)
    off = ~np.isfinite(hi)
    beside = np.where(np.isfinite(side[2]), side[2], side[3])
    hi, lo = np.where(off, beside, hi), np.where(off, beside, lo)
    z = np.full(len(P), np.nan)
    row = np.array([q for *_, q in lines])
    # the pieces of one line are judged together: a dash alone cannot know its level
    for a, b in (lambda c: zip(c[:-1], c[1:]))(np.r_[0, np.flatnonzero(np.diff(row)) + 1, len(row)]):
        s = slice(at[a], at[b])
        z[s] = level_path(hi[s], lo[s], deck[s], np.hypot(*np.diff(P[s], axis=0).T))
    good = np.isfinite(z)
    move, ok = np.zeros(len(P)), np.zeros(len(P), bool)
    todo = np.flatnonzero(good)
    for q in [0.0] + [s * k / 10 for k in range(1, int(SHIFT * 10) + 1) for s in (1, -1)]:
        if not len(todo):
            break
        fine = np.ones(len(todo), bool)
        for e in (1, -1):
            X = P[todo] + N[todo] * (q + e * (W[todo] / 2 + 0.03))[:, None]
            fine &= G.free(*X.T, z[todo])
        move[todo[fine]], ok[todo[fine]] = q, True
        todo = todo[~fine]
    out = []
    for i, (p, w, _) in enumerate(lines):
        s = slice(at[i], at[i + 1])
        o, m = ok[s], move[s]
        for a, b in runs(o):
            if b - a < 2 or np.hypot(*(p[b - 1] - p[a])) < LEAST:
                continue
            q, v = p[a:b], m[a:b]
            if v.any():
                sg = 1.0 if np.abs(v[v > 0]).sum() >= np.abs(v[v < 0]).sum() else -1.0
                v = np.maximum(v * sg, 0)
                k = min(3, len(v) // 4)
                if len(v) > 4:
                    v = np.maximum(gaussian_filter1d(grey_dilation(v, size=4 * k + 1, mode="nearest"), 1.5, mode="nearest"), v)
                q = q + N[s][a:b] * (sg * v)[:, None]
            out.append((q, z[s][a:b], w))
    return out


# ---------------------------------------------------------------------- the old paint
def samples(T, step=0.5):
    """(points (n, 3), triangle, weight) about `step` m apart along the longest side of every triangle."""
    e = np.stack([np.hypot(*(T[:, (i + 1) % 3, :2] - T[:, i, :2]).T) for i in range(3)], 1)
    k = e.argmax(1)
    r = np.arange(len(T))
    a, b = T[r, k], T[r, (k + 1) % 3]
    n = np.maximum(np.ceil(e[r, k] / step), 1).astype(int)
    i = np.repeat(r, n)
    f = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + 0.5) / n[i]
    c = T.mean(1)
    P = a[i] + f[:, None] * (b - a)[i]
    return P + 0.2 * (c[i] - P) * [1, 1, 0], i, (sl.area_of(T) / n)[i]


def middle(T, width):
    """The middle (n, 3) of the painted strip T (k, 3, 3), points STEP m apart, or None: no plain strip with two ends."""
    g = shapely.union_all(shapely.polygons(np.round(T[:, :, :2], 4)), grid_size=0.001)
    if g.geom_type != "Polygon" or len(g.interiors):
        return None
    R = shapely.get_coordinates(shapely.simplify(g, 0.003))[:-1]
    if len(R) < 4:
        return None
    E = np.roll(R, -1, 0) - R
    ln = np.hypot(*E.T)
    turn = lambda a, b: math.degrees(math.acos(float(np.clip(a @ b / max(np.hypot(*a) * np.hypot(*b), 1e-9), -1, 1))))
    n = len(R)
    end = [i for i in range(n) if 0.6 * width < ln[i] < 1.5 * width and turn(E[i - 1], E[i]) > 50 and turn(E[i], E[(i + 1) % n]) > 50]
    if len(end) != 2:
        return None
    i, j = end
    A, B = R[i + 1:j + 1], np.concatenate([R[j + 1:], R[:i + 1]])[::-1]
    if len(A) < 2 or len(B) < 2:
        return None
    L = shapely.length(shapely.linestrings(A))
    m = max(int(math.ceil(L / STEP)), 2) + 1
    f = np.linspace(0, 1, m)
    C = np.mean([shapely.get_coordinates(shapely.line_interpolate_point(shapely.linestrings(Q), f, normalized=True)) for Q in (A, B)], 0)
    V = T.reshape(-1, 3)
    d, q = cKDTree(V[:, :2]).query(C, k=min(4, len(V)))
    z = (V[q, 2] / np.maximum(d, .01)).sum(1) / (1 / np.maximum(d, .01)).sum(1)
    return np.column_stack([C, z])


def words(C, length, reach, area):
    """Which pieces belong to a painted word (ZONA, STOP) or the number beside it (30): three or more letters side by side. A letter
    is told by its outline, longer than that of a bar as long as it reaches."""
    like = np.flatnonzero((reach > 1.2) & (reach < 3.3) & (length > 1.15 * reach) & (area > 0.25) & (area < 1.7))
    out = np.zeros(len(area), bool)
    if len(like) < 3:
        return out
    kd = cKDTree(C[like])
    _, g = connected_components(kd.sparse_distance_matrix(kd, 1.3), directed=False)
    word = np.bincount(g)[g] >= 3
    if word.any():
        word |= cKDTree(C[like[word]]).query(C[like])[0] < 3.2
    out[like] = word
    return out


class NewLines:
    """The new lines as points with directions: which old ones are the same, and where new ones end."""
    def __init__(self, laid):
        self.n = len(laid)
        if not laid:
            return
        self.P = np.concatenate([p for p, *_ in laid])
        self.D = np.concatenate([normals(p) @ np.array([[0, -1], [1, 0]]) for p, *_ in laid])
        self.kd = cKDTree(self.P)
        self.ends = [(p[k], (p[k] - p[k2]) / max(np.hypot(*(p[k] - p[k2])), 1e-9), np.hypot(*(p[-1] - p[0])) > sl.SOLID)
                     for p, *_ in laid for k, k2 in ((0, min(4, len(p) - 1)), (-1, max(-5, -len(p))))]
        self.end_kd = cKDTree(np.array([e[0] for e in self.ends]))

    def same(self, X, D):
        """Which points X of old lines, running along D, lie on a new line."""
        if not self.n:
            return np.zeros(len(X), bool)
        d, i = self.kd.query(X, distance_upper_bound=BESIDE)
        ok = np.isfinite(d)
        i = np.where(ok, i, 0)
        return ok & (np.abs((self.D[i] * D).sum(1)) > ALONG)

    def aside(self, X, D):
        """Which points X of old lines, running along D, have a new line up to ASIDE m beside them."""
        if not self.n:
            return np.zeros(len(X), bool)
        out = np.zeros(len(X), bool)
        for k, near in enumerate(self.kd.query_ball_point(X, ASIDE)):
            if near:
                v = self.P[near] - X[k]
                out[k] = ((np.abs(self.D[near] @ D[k]) > ALONG) & (np.abs(v @ D[k]) < 0.6)).any()
        return out

    def joins(self, at, t, reach=5.0):
        """Does a new line end near the end `at` of an old one that points along t, in its course?"""
        if not self.n:
            return False
        for e in self.end_kd.query_ball_point(at, reach):
            p, d, _ = self.ends[e]
            v = p - at
            if d @ t < -ALONG and abs(v[0] * t[1] - v[1] * t[0]) < JUMP:
                return True
        return False

    def lead(self, C, old):
        """The middle C (n, 3) of an old line, led to the ends of the new ones. old: (KDTree, points, directions) of all old lines."""
        if not self.n:
            return C
        kd, X, D = old
        best = np.zeros((len(C), 2))
        near = set(i for q in self.end_kd.query_ball_point(C[:, :2], REACH + 1) for i in q)
        for e in near:
            at, t, solid = self.ends[e]
            n = np.array([-t[1], t[0]])
            i = np.array(kd.query_ball_point(at, JUMP + 1), int)
            if not len(i):
                continue
            v = X[i] - at
            ok = (np.abs(v @ t) < 1.0) & (np.abs(v @ n) < JUMP) & (np.abs(D[i] @ t) > ALONG)
            if not ok.any():
                continue
            lat = (v @ n)[ok]
            lat = float(lat[np.abs(lat).argmin()])
            w = C[:, :2] - at
            s, q = w @ t, w @ n
            on = (s > -1.5) & (s < BLEND) & (np.abs(q - lat) < 0.25 + s ** 2 / 120)
            f = np.clip(s / BLEND, 0, 1)
            go = np.where(on, -lat * (1 - f * f * (3 - 2 * f)), 0)[:, None] * n
            more = np.hypot(*go.T) > np.hypot(*best.T)
            best[more] = go[more]
            if solid:                                       # and it begins where the new one ends
                for k in (0, -1):
                    if 0.05 < s[k] < REACH and abs(q[k] - lat) < 0.2 + s[k] ** 2 / 400 and s[k] == s.min() and np.hypot(*(C[-1] - C[0])[:2]) > sl.SOLID:
                        E = np.array([[*at, C[k, 2]]])
                        C, best = (np.concatenate([E, C]), np.concatenate([[[0, 0]], best])) if k == 0 else \
                            (np.concatenate([C, E]), np.concatenate([best, [[0, 0]]]))
                        break
        out = C.copy()
        out[:, :2] += best
        return out


def keep_old(T, seen, G, new, S, keep=None):
    """The old paint T (k, 3, 3) that stays: (triangles, figures). keep(piece of every triangle, widths, lengths): pieces never touched."""
    lab, area, width, length, reach = sl.strips(T)
    n = len(area)
    P, i, w = samples(T)
    piece = lab[i]
    see = np.zeros(len(P), bool)
    for dx, dy in ((0, 0), (SIDE, 0), (-SIDE, 0), (0, SIDE), (0, -SIDE)):
        see |= seen.at(P[:, 0] + dx, P[:, 1] + dy)
    q = np.flatnonzero(see)
    see[q] = ~G.hidden(*P[q].T)
    share = np.bincount(piece, w * see, n) / np.maximum(np.bincount(piece, w, n), 1e-9)
    C = np.column_stack([np.bincount(piece, w * P[:, k], n) for k in (0, 1)]) / np.maximum(np.bincount(piece, w, n), 1e-9)[:, None]
    line = (width > sl.LINE_W[0]) & (width < sl.LINE_W[1])
    word = words(C, length, reach, area)
    if keep is not None:
        word |= keep(lab, width, length)
    order = np.argsort(lab, kind="stable")
    start = np.r_[0, np.cumsum(np.bincount(lab, minlength=n))]
    e = np.stack([T[i, (k + 1) % 3, :2] - T[i, k, :2] for k in range(3)], 1)
    D = e[np.arange(len(i)), np.hypot(e[:, :, 0], e[:, :, 1]).argmax(1)]
    D /= np.maximum(np.hypot(*D.T), 1e-9)[:, None]
    ol = line[piece]
    old = (cKDTree(P[ol, :2]), P[ol, :2], D[ol]) if ol.any() else None
    stay = np.zeros(n, bool)
    again, rep = [], {"old_shapes": n, "gone": 0, "kept": 0, "cut": 0, "led": 0}
    same = np.bincount(piece[ol], w[ol] * new.same(P[ol, :2], D[ol]), n) / np.maximum(np.bincount(piece, w, n), 1e-9) if ol.any() else np.zeros(n)
    ends = new.end_kd if new.n else None
    cover = np.bincount(piece, w * G.hidden(*P.T), n) / np.maximum(np.bincount(piece, w, n), 1e-9)
    far = seen.far(C)
    n_again = 0
    ahead = np.arange(1.0, PATCH + 1)[:, None]

    def gap(at, t):
        """m from the end `at` of an old line along t to the next place in sight, at most PATCH."""
        q = np.flatnonzero(seen.at(*(at + ahead * t).T))
        return float(ahead[q[0], 0]) if len(q) else PATCH
    for k in range(n):
        if word[k]:
            stay[k] = True
            continue
        if not line[k]:
            stay[k] = share[k] < 0.05 and (far[k] > BLIND or cover[k] > 0.5)
            continue
        if share[k] > 0.97 or same[k] > 0.9:
            continue
        by_end = ends is not None and bool(ends.query_ball_point(C[k], reach[k] / 2 + REACH + 1, return_length=True))
        if share[k] < 0.01 and same[k] < 0.05 and not by_end and far[k] > PATCH + reach[k]:
            stay[k] = True
            continue
        if length[k] <= sl.SOLID and (share[k] > 0.4 or same[k] > 0.4):
            continue
        M = middle(T[order[start[k]:start[k + 1]]], width[k])
        if M is None:
            stay[k] = share[k] < 0.05 and far[k] > BLIND
            continue
        N = normals(M[:, :2])
        D2 = np.column_stack([N[:, 1], -N[:, 0]])
        vis = np.zeros(len(M), bool)
        for t in (0, SIDE, -SIDE):
            vis |= seen.at(M[:, 0] + N[:, 0] * t, M[:, 1] + N[:, 1] * t)
        under = G.hidden(*M.T)
        vis &= ~under
        vis |= new.same(M[:, :2], D2)
        if not under.any():
            vis |= new.aside(M[:, :2], D2)
        step = length[k] / (len(M) - 1)
        if length[k] <= sl.SOLID:                          # a dash: whole or not at all
            if vis.mean() > 0.4:
                continue
            hid = [(0, len(M))]
        else:
            hid = [(p, q) for p, q in runs(~vis) if (q - p) * step > STUB]
        got = 0
        for p, q in hid:
            if q - p < 2:
                continue
            if under[p:q].mean() < 0.3:                    # how long is the hidden stretch the piece lies in?
                a, b = (gap(M[e, :2], sg * D2[e]) if e in (0, len(M) - 1) else 0.0 for e, sg in ((p, -1), (q - 1, 1)))
                if a + b + (q - p) * step < PATCH and not (new.joins(M[p, :2], -D2[p], 5 + a) and new.joins(M[q - 1, :2], D2[q - 1], 5 + b)):
                    continue
            Q = new.lead(M[p:q], old)
            got += Q.shape != M[p:q].shape or bool(np.abs(Q - M[p:q]).max() > 0.02)
            again.append((Q, width[k]))
        n_kept = len(again)
        if hid == [(0, len(M))] and not got and n_kept > n_again:
            stay[k] = True
            again.pop()
        elif n_kept > n_again:
            rep["cut"] += 1
            rep["led"] += got > 0
        n_again = len(again)
    rep["kept"], rep["gone"] = int(stay.sum()), int(n - stay.sum() - rep["cut"])
    tris = [sl.strip_tris(Q[:, :2], Q[:, 2] - LIFT, wd, S) for Q, wd in again]
    return np.concatenate([T[stay[lab]]] + tris), rep


# ---------------------------------------------------------------------- the new paint
def crossings_of(Y):
    """(which yellow triangles are bars of crossings, [outline of each crossing])."""
    lab, rows = zp.old_rows(Y)
    out = []
    for r in rows:
        v = r["way"] * r["length"] / 2
        out.append(zp.outline([(c - v, c + v) for c in r["c"]], 0.3))
    return lab, rows, out


def across(lines, past=0.8):
    """Numbers of the white lines that lie right across a longer one and go on at both sides of it: the beam of a sign gantry, its shadow,
    the joint of a bridge. Paint across a road (stop lines, bars) is a poly, and the line of a side road ends where it meets the other.
    The bar at the gate of a 30 zone goes with them."""
    P = [np.asarray(r["p"], float) for r in lines]
    n = [sum(b - a for a, b in r["on"]) for r in lines]
    W = [i for i, r in enumerate(lines) if r["c"] == "w" and len(P[i]) > 1]
    if not W:
        return set()
    S = shapely.linestrings(np.concatenate([P[i] for i in W]), indices=np.repeat(np.arange(len(W)), [len(P[i]) for i in W]))
    tree, out = shapely.STRtree(S), set()
    for k, i in enumerate(W):
        d = P[i][-1] - P[i][0]
        size = float(np.hypot(*d))
        if lines[i]["k"] != "solid" or not 4 < n[i] < 40 or size < 0.97 * shapely.length(S[k]):
            continue
        for q in tree.query(S[k], predicate="crosses"):
            j = W[q]
            c = shapely.get_coordinates(shapely.intersection(S[k], S[q]))
            if n[j] < 1.5 * n[i] or len(c) != 1:
                continue
            s, t = (float(shapely.line_locate_point(S[v], shapely.points(c[0]))) for v in (k, q))
            u = shapely.get_coordinates(shapely.line_interpolate_point(S[q], [max(t - 1, 0), t + 1]))
            u = u[1] - u[0]
            if past < s < size - past and past < t < shapely.length(S[q]) - past and abs(u @ d) < 0.35 * np.hypot(*u) * size:
                out.add(i)
                break
    return out


def even_hatch(polys, reach=9.0, most=4):
    """The bars a hatched area lacks between two that were read (worn, or under a car): bars are painted at one distance, so where two
    parallel neighbours stand 2 to `most` + 1 times that distance apart, the ones between them are drawn. New polys."""
    B = []
    for o in polys:
        if o["t"] not in ("hatch", "nose") or o["c"] != "w":
            continue
        R = shapely.get_coordinates(shapely.minimum_rotated_rectangle(shapely.polygons(o["p"])))[:4]
        if len(R) < 4:
            continue
        if np.hypot(*(R[1] - R[0])) < np.hypot(*(R[2] - R[1])):
            R = np.roll(R, 1, axis=0)
        a, b, w = (R[0] + R[3]) / 2, (R[1] + R[2]) / 2, float(np.hypot(*(R[3] - R[0])))
        n = float(np.hypot(*(b - a)))
        if 0.3 < w < 0.8 and n > 1.2 * w and n > 1 and shapely.area(shapely.polygons(o["p"])) > 0.7 * n * w:
            B.append((*a, *b, w, n))
    if len(B) < 3:
        return []
    B = np.array(B)
    a, b, w, n = B[:, :2], B[:, 2:4], B[:, 4], B[:, 5]
    flip = (b - a)[:, 0] < 0                                               # one way round, so that the ends match
    a, b = np.where(flip[:, None], b, a), np.where(flip[:, None], a, b)
    d, m = (b - a) / n[:, None], (a + b) / 2
    pairs = {}
    for i, j in cKDTree(m).query_pairs(reach):
        side = float(np.sign(d[i] @ d[j]))
        if abs(d[i] @ d[j]) < 0.985 or max(n[i], n[j]) > 2 * min(n[i], n[j]):
            continue
        u = d[i] + side * d[j]
        u /= np.hypot(*u)
        v = m[j] - m[i]
        gap, slip = float(v @ [-u[1], u[0]]), float(v @ u)
        if 0.7 < abs(gap) and abs(slip) < 1.5 * abs(gap) + 0.5:
            pairs[i, j] = abs(gap), slip / gap, float(np.hypot(*v)), side
    # the next bar on either side of each
    next_ = {}
    for (i, j), (gap, *_) in pairs.items():
        for p, q in ((i, j), (j, i)):
            k = p, bool((m[q] - m[p]) @ [-d[p][1], d[p][0]] > 0)
            if k not in next_ or pairs[tuple(sorted((p, next_[k])))][0] > gap:
                next_[k] = q
    near = {tuple(sorted((k[0], q))) for k, q in next_.items()}
    out = []
    for i, j in near:
        gap, lean, far, side = pairs[i, j]
        # the distance of the bars there: the least of neighbours that lean alike
        by = [pairs[p][0] for p in near if p != (i, j) and np.hypot(*(m[p[0]] - m[i])) < 15 and abs(pairs[p][1] - lean) < 0.35 and abs(d[p[0]] @ d[i]) > 0.985]
        if not by:
            continue
        pitch = min(by)
        pitch = float(np.mean([g / round(g / pitch) for g in by if abs(g / pitch - round(g / pitch)) < 0.2 and round(g / pitch) <= 2] or [pitch]))
        k = round(gap / pitch)
        if not 2 <= k <= most + 1 or abs(gap / pitch - k) > 0.12 * k + 0.08:
            continue
        aj, bj = (a[j], b[j]) if side > 0 else (b[j], a[j])
        for t in np.arange(1, k) / k:
            p, q, h = a[i] + t * (aj - a[i]), b[i] + t * (bj - b[i]), (w[i] + t * (w[j] - w[i])) / 2
            e = (q - p) / np.hypot(*(q - p))
            v = np.array([-e[1], e[0]]) * h
            out.append({"c": "w", "t": "hatch", "p": [list(map(float, x)) for x in (p - v, q - v, q + v, p + v)]})
    # not over anything that was read
    if out:
        G = [shapely.make_valid(shapely.Polygon(o["p"])) for o in polys if len(o["p"]) > 2]
        tree = shapely.STRtree(G)
        out = [o for o in out if not len(tree.query(shapely.Polygon(o["p"]), predicate="intersects"))]
    return out


def lay_new(data, G, crossings, bus):
    """({"w": triangles, "y": triangles}, the lines as laid [(P, z, width)], figures) of the paint in the data."""
    tree = shapely.STRtree(crossings) if crossings else None

    def clear(P):
        """Which points lie on no crossing."""
        ok = np.ones(len(P), bool)
        if tree is not None:
            for k in tree.query(shapely.linestrings(P) if len(P) > 1 else shapely.points(P[0])):
                shapely.prepare(crossings[k])
                ok &= ~shapely.contains_xy(crossings[k], P[:, 0], P[:, 1])
        return ok
    rep = {"lines": len(data["lines"]), "polys": len(data["polys"]), "poly_off_road": 0, "poly_on_crossing": 0}
    out, laid = {"w": [], "y": []}, []
    beams = across(data["lines"])
    rep["lines_across"] = len(beams)
    for c in ("w", "y"):
        todo = []
        for i, ln in enumerate(data["lines"]):
            if ln["c"] != c or i in beams or c == "y" and ln["k"] == "solid" and sum(b - a for a, b in ln["on"]) < YELLOW_MIN:      # the side of a parking box
                continue
            for p in stretches(ln):
                if c == "y" and bus is not None and np.isfinite(bus.query(p, distance_upper_bound=0.6)[0]).mean() > 0.5:
                    continue
                ok = clear(p)
                todo += [(p[a:b], float(ln["w"]), i) for a, b in runs(ok) if b - a > 1]
        got = on_roads(todo, G)
        laid += got
        out[c] += [sl.strip_tris(P, z, w, G.S) for P, z, w in got]
        rep[f"laid_{c}_m"] = round(sum(float(np.hypot(*np.diff(P, axis=0).T).sum()) for P, *_ in got))
        rep[f"asked_{c}_m"] = round(sum(float(np.hypot(*np.diff(P, axis=0).T).sum()) for P, *_ in todo))
    more = even_hatch(data["polys"])
    rep["bars_between"] = len(more)
    for o in data["polys"] + more:
        g = shapely.Polygon(o["p"])
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty:
            continue
        if tree is not None and any(g.intersection(crossings[k]).area > 0.3 * g.area for k in tree.query(g)):
            rep["poly_on_crossing"] += 1
            continue
        V = np.concatenate([shapely.get_coordinates(shapely.segmentize(g, 0.5)), shapely.get_coordinates(g.representative_point())])
        z = G.top(*V.T)
        if not np.isfinite(z).any():
            rep["poly_off_road"] += 1
            continue
        zh = float(np.nanmedian(z))
        if G.free(*V.T, np.full(len(V), zh)).mean() < (0.85 if o["t"] == "nose" else 0.6):      # half a nose beside an island is a shard
            rep["poly_off_road"] += 1
            continue
        out[o["c"]].append(sl.polygon_tris(g, zh, G.S))
    none = np.zeros((0, 3, 3))
    return {c: np.concatenate([none] + t) for c, t in out.items()}, laid, rep


def paint(W, Y, data, G, bus=None):
    """The white and the yellow paint of a level again: (white, yellow, figures)."""
    seen = Seen(data["seen"])
    lab, rows, outlines = crossings_of(Y)
    new, laid, rep = lay_new(data, G, outlines, bus)
    lines = NewLines(laid)
    W, more = keep_old(W, seen, G, lines, G.S)
    rep["white"] = more
    if len(Y):
        def bars(lab, width, length):
            k = width > 0.3                               # bars and waiting lines: only the thin yellow lines are the photo's
            k[[p for r in rows for p in r["pieces"]]] = True
            return k
        Y, rep["yellow"] = keep_old(Y, seen, G, lines, G.S, bars)
    return np.concatenate([W, new["w"]]), np.concatenate([Y, new["y"]]), rep


# ---------------------------------------------------------------------- the step
def near_paint(T, cells):
    """The triangles T that touch one of the CELL m cells."""
    lo, hi = (np.floor(f(T[:, :, :2], 1) / CELL).astype(np.int64) for f in (np.min, np.max))
    ok = np.zeros(len(T), bool)
    big = (hi - lo).max(1) > 1
    key = lambda x, y: (x + 2 ** 20) * 2 ** 22 + y + 2 ** 20
    for x in (lo[:, 0], hi[:, 0]):
        for y in (lo[:, 1], hi[:, 1]):
            ok |= np.isin(key(x, y), cells)
    return T[ok | big]


def cells_of(P):
    c = np.unique(np.floor(P / CELL).astype(np.int64), axis=0)
    c = np.unique(np.concatenate([c + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)]), axis=0)
    return (c[:, 0] + 2 ** 20) * 2 ** 22 + c[:, 1] + 2 ** 20


def lines_orto_step(root, report=None, data=None):
    t0 = time.time()
    if isinstance(data, str):
        data = json.load(gzip.open(data, "rt"))
    data = data or load(LEVEL_NAME)
    if data is None:
        print(f"lines_orto: no survey of {LEVEL_NAME} in dati/strisce_orto, the paint stays as it is", flush=True)
        return _done({"survey": False}, report, t0)
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    mine, net, names, signal, bus = [], {}, {}, {}, []
    for s in L.shapes:
        if s.group != sl.GROUP:
            continue
        is_net, is_signal = sl.NET_SHAPE.search(s.file), "/signal_lines" in s.file
        if not (is_net or is_signal or "/stop_paint" in s.file):
            continue
        names.update({plain(m): m for m, _, _ in parts_of(zi.read(s.file), s.file) if plain(m) in (WHITE, YELLOW) and (is_net or plain(m) not in names)})
        for m, T in L.tris(s):
            if is_net:
                net.setdefault(m, []).append(T)
            elif is_signal and m == WHITE:
                signal.setdefault(s.file, []).append(T)
            elif m == YELLOW:
                bus.append(T)
        if is_net:
            mine.append(s.file)
    net = {m: np.concatenate(T) for m, T in net.items()}
    none = np.zeros((0, 3, 3))
    W, Y = net.get(WHITE, none), net.get(YELLOW, none)
    if not len(W):
        print("lines_orto: no road paint here", flush=True)
        return _done({"survey": True, "paint": False}, report, t0)
    # the stop lines traffic_lights drew at its lights: like the other bars they stay only where the photo is blind
    see, gone, light = Seen(data["seen"]), [], [none]
    for f, T in signal.items():
        T = np.concatenate(T)
        lab = sl.strips(T)[0]
        C = np.column_stack([np.bincount(lab, T[:, :, i].mean(1)) / np.bincount(lab) for i in (0, 1)])
        go = see.far(C) < BLIND
        if go.any():
            light.append(T[~go[lab]])
            gone.append(f)
    at = [p for ln in data["lines"] for p in stretches(ln, 4.0)] + [np.asarray(o["p"], float) for o in data["polys"]]
    cells = cells_of(np.concatenate([W.reshape(-1, 3)[:, :2], Y.reshape(-1, 3)[:, :2]] + at))
    paved, lids = [], []
    for s in L.shapes:
        if s.group == "roads/surfaces":
            for m, T in L.tris(s, keep=lambda m: m in ROAD_MATS or m in CARRIAGE_MATS):
                T = near_paint(sl.flat_faces(T), cells)
                (lids if m in ("mp_sidewalk", "mp_island") else paved).append(T)
        elif s.group in ("roads/sidewalks", "roads/islands", "roads/roundabouts"):
            for m, T in L.tris(s):
                if m in CARRIAGE_MATS:
                    paved.append(near_paint(sl.flat_faces(T), cells))
                elif m.startswith(("mp_sidewalk", "mp_island_top", "mp_rb_")):
                    lids.append(near_paint(sl.flat_faces(T), cells))
    if not sum(len(t) for t in paved):
        print("lines_orto: no roads here", flush=True)
        return _done({"survey": True, "roads": False}, report, t0)
    G = Ground(np.concatenate(paved), np.concatenate([none] + lids), Terrain(zi, L.lv))
    del paved, lids
    B = cKDTree(samples(np.concatenate(bus))[0][:, :2]) if bus else None
    data, sense = marking_sense.tidy(data)
    sense.pop("where")
    W, Y, rep = paint(W, Y, data, G, B)
    W = np.concatenate([W] + light)
    rep = {"survey": True, "marking_shapes": len(mine), "signal_shapes": len(gone), "sense": sense, **rep}
    if len(Y) and YELLOW not in names:
        names[YELLOW] = YELLOW
        if names[WHITE] != WHITE:                           # (a zone names its materials with a hash: there is none to use)
            print("lines_orto: the level has no yellow paint, the yellow lines are left out", flush=True)
            Y = none
    rows_name = f"{L.lv}/main/MissionGroup/{sl.GROUP}/items.level.json"
    rows = [json.loads(ln) for ln in zi.read(rows_name).decode("utf-8").splitlines() if ln.strip()]
    old, keep = {}, []
    for o in rows:
        m = re.search(r"/roads/markings_net_([-+]\d+)_([-+]\d+)\.c?dae$", o.get("shapeName", ""))
        if m:
            old[int(m.group(1)), int(m.group(2))] = o
        elif o.get("shapeName", "").lstrip("/") not in mine + gone:
            keep.append(o)
    tris = {names[m]: T for m, T in {**net, WHITE: W, YELLOW: Y}.items() if len(T)}
    files, new = sl.shapes_of(L, zi, tris, all(f.endswith(".cdae") for f in mine), old)
    files = {f: fitting(f, b) for f, b in files.items()}
    parent = next((o["__parent"] for o in rows if "__parent" in o), "markings")
    for o in new:
        o["__parent"] = parent
    out = {f: None for f in mine + gone if f not in files}
    out.update(files)
    out[rows_name] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep + new) + "\n").encode("utf-8")
    if names.get(YELLOW) == YELLOW and len(Y):
        out.update(yellow_material(zi, L.lv))
    write_files(zi, out)
    rep["new_shapes"] = len(files)
    return _done(rep, report, t0)


def yellow_material(zi, lv):
    """{file: bytes} with the yellow paint beside the white, where a level that had no yellow line has no material for it."""
    white = None
    for n in sorted(n for n in zi.NameToInfo if n.startswith(lv + "/") and n.endswith("materials.json")):
        d = json.loads(zi.read(n))
        if YELLOW in d:
            return {}
        if WHITE in d:
            white = white or (n, d)
    if not white:
        raise ValueError(f"no material {WHITE} in {lv}")
    n, d = white
    new = bng.material(YELLOW, base_color=[0.88, 0.72, 0.12, 1], roughness=0.65)      # (as markings_net.paint_materials)
    return {n: json.dumps({**d, YELLOW: new}, indent=1).encode("utf-8")}


def fitting(name, data):
    """The compiled shape with no mesh over the 65,535 vertices of the game."""
    if not name.endswith(".cdae"):
        return data
    import cdae
    d = cdae.decode(data)
    return cdae.encode_raw(cdae.split_oversize(d)) if cdae.oversize(d) else data


def _done(rep, report, t0):
    rep["seconds"] = round(time.time() - t0)
    print("lines_orto:", json.dumps(rep), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    lines_orto_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None, sys.argv[3] if len(sys.argv) > 3 else None)
