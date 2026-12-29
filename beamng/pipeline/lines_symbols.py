"""The painted signs of the road, read in the 10 cm aerial photo: arrows, stop lines, give-way teeth and triangles, hatched areas.

lines_photo.py makes the canvas (brightness and quality of the photo) and the traces, lines_chain.py the long lines. Here clean
shapes with the measures of the real ones are looked for in the photo, laid where they fit best (to a few cm), and kept only where
the fit leaves no doubt: a missing arrow is better than a wrong one. The shapes were measured in the photo at Paradiso and Lugano Sud
(2024, 0.1 m), frame: u ahead in the driving direction from the tail, v to the left."""
import math
import numpy as np
import cv2
from scipy.spatial import cKDTree
import lines_photo as lp

PX = lp.PX
def _mirror(P):
    return [(u, -v) for u, v in P][::-1]


S = [(0, -.08), (5.15, -.08), (4.0, -.22), (4.0, -.38), (6.5, 0), (4.0, .38), (4.0, .22), (5.15, .08), (0, .08)]
LEFT = [(0, -.08), (3.87, -.08), (5.20, .24), (5.05, -.07), (5.34, -.35), (6.31, .59), (3.81, .61), (3.81, .45), (5.10, .44), (3.83, .08), (0, .08)]
BRANCH = [(.87, .06), (2.06, .77), (1.30, .66), (1.23, .80), (2.51, .96), (2.56, .24), (2.23, .30), (2.20, .62), (1.16, .06)]


def _with_branch(branch):
    from shapely.geometry import Polygon
    return [tuple(p) for p in np.asarray(Polygon(S).union(Polygon(branch)).exterior.coords)[:-1]]


ARROWS = {"straight": S, "left": LEFT, "right": _mirror(LEFT), "straight_left": _with_branch(BRANCH), "straight_right": _with_branch(_mirror(BRANCH))}
_B = [((4.1, .31), (4.75, .21)), ((4.1, -.31), (4.75, -.21))]
_L = [((3.9, .53), (4.7, .53)), ((5.25, -.17), (5.5, .02))]
BARBS = {"straight": _B, "straight_left": _B, "straight_right": _B, "left": _L, "right": [_mirror(q) for q in _L]}
# give-way sign 6.14: outline, the tip towards the driver who comes (here: tail), 3.65 m long and 1.22 m wide; as two halves
GIVE_L, GIVE_W = 3.65, 1.22
_HALF = [(0, 0), (GIVE_L, GIVE_W / 2), (GIVE_L, 0), (3.02, 0), (3.02, .32), (1.06, 0)]
GIVE = [_HALF, _mirror(_HALF)]
TOOTH = (.5, .65)                    # base, height of a give-way tooth
BAR = .5                             # m, stop line and bars of a hatched area
SCALES = (.82, .92, 1.0, 1.08)       # 5 m arrows in towns, 6 and 7 m ones on faster roads
FIT, HEAD = {"straight": .84, "left": .82, "right": .82, "straight_left": .79, "straight_right": .79}, .70                 # correlation with the photo: of the whole arrow, and of its head alone
LEAST = .10                          # log contrast of paint to the asphalt beside it


# ---------------------------------------------------------------------- templates
class Shape:
    """Soft picture of polygons (photo blur) at points every 0.1 m of their box, to correlate with the photo at any pose."""
    def __init__(self, polys, margin=.35, blur=.07, scale=1.0):
        P = [np.asarray(p, float) * scale for p in polys]
        A = np.concatenate(P)
        self.polys, self.scale = P, scale
        lo, hi = A.min(0) - margin, A.max(0) + margin
        n = np.ceil((hi - lo) / PX).astype(int)
        k = 5
        im = np.zeros((n[1] * k, n[0] * k), np.uint8)
        for p in P:
            cv2.fillPoly(im, [np.round((p - lo) / PX * k * 16 - 8).astype(np.int32)], 255, cv2.LINE_AA, 4)
        im = cv2.GaussianBlur(im.astype(np.float32) / 255, (0, 0), blur / PX * k)
        self.im = cv2.resize(im, (int(n[0]), int(n[1])), interpolation=cv2.INTER_AREA)
        u, v = np.meshgrid(lo[0] + (np.arange(n[0]) + .5) * PX, lo[1] + (np.arange(n[1]) + .5) * PX)
        self.u, self.v, self.t = u.ravel().astype(np.float32), v.ravel().astype(np.float32), self.im.ravel()
        self.lo = lo
        z = self.t - self.t.mean()
        self.z = z / np.sqrt(z @ z)                                      # ncc = a.z / |a - mean a|
        self.c = np.array([(A[:, 0].min() + A[:, 0].max()) / 2, 0.0])


def place(P, x, y, a):
    P = np.asarray(P, float)
    c, s = math.cos(a), math.sin(a)
    return np.column_stack([x + P[:, 0] * c - P[:, 1] * s, y + P[:, 0] * s + P[:, 1] * c])


def ncc(a, b):
    a, b = a - a.sum() / a.size, b - b.sum() / b.size
    return float(a @ b) / max(math.sqrt(float(a @ a) * float(b @ b)), 1e-9)


class Field:
    """Contrast of the photo to the asphalt round it, at any point; 0 where the photo shows something else than road paint."""
    def __init__(self, canvas):
        self.cv = canvas
        self.color = getattr(canvas, "color", None)          # optional uint8 layer: 1 yellow, 2 orange

    def window(self, c0, r0, c1, r1):
        """(contrast, usable, colour) of canvas pixels, zeros outside."""
        cv = self.cv
        a = np.zeros((r1 - r0, c1 - c0), np.uint8)
        b, k = a.copy(), a.copy()
        R0, R1, C0, C1 = max(r0, 0), min(r1, cv.h), max(c0, 0), min(c1, cv.w)
        if R0 < R1 and C0 < C1:
            t = np.s_[R0 - r0:R1 - r0, C0 - c0:C1 - c0]
            a[t], b[t] = cv.lg[R0:R1, C0:C1], cv.q[R0:R1, C0:C1]
            if self.color is not None:
                k[t] = self.color[R0:R1, C0:C1]
        return a, b, k

    def contrast(self, x, y, half):
        """Contrast raster (float, row 0 north) of the square round x, y with its origin (col, row on the canvas)."""
        c0, r0 = int((x - half - self.cv.x0) / PX), int((self.cv.y1 - y - half) / PX)
        n = int(2 * half / PX) + 1
        a, q, k = self.window(c0, r0, c0 + n, r0 + n)
        return contrast(a, q), q, k, c0, r0


def contrast(a, q):
    g = cv2.resize(a, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    bg = cv2.resize(cv2.medianBlur(g, 13), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
    d = (a.astype(np.float32) - bg.astype(np.float32)) / 45
    d[a == 0] = 0
    return np.clip(d, -.15, .5)


class Patch:
    """A piece of the contrast raster with bilinear access in level metres."""
    def __init__(self, field, x, y, half):
        self.d, self.q, self.k, c0, r0 = field.contrast(x, y, half)
        self.x0, self.y1 = field.cv.x0 + c0 * PX, field.cv.y1 - r0 * PX

    def at(self, X, Y, a=None):
        m1 = ((np.asarray(X) - self.x0) / PX - .5).astype(np.float32)
        m2 = ((self.y1 - np.asarray(Y)) / PX - .5).astype(np.float32)
        a = self.d if a is None else a
        return cv2.remap(a, m1.reshape(1, -1), m2.reshape(1, -1), cv2.INTER_LINEAR)[0] if m1.size < 32000 else \
            cv2.remap(a, m1.reshape(-1, 100), m2.reshape(-1, 100), cv2.INTER_LINEAR).ravel()

    def shape(self, sh, x, y, a):
        c, s = math.cos(a), math.sin(a)
        return self.at(x + sh.u * c - sh.v * s, y + sh.u * s + sh.v * c)

    def like(self, sh, x, y, a):
        e = self.shape(sh, x, y, a)
        m = float(e.sum()) / e.size
        return float(e @ sh.z) / math.sqrt(max(float(e @ e) - m * m * e.size, 1e-9))

    def fit(self, sh, x, y, a, steps=(.2, .1, .05, .025)):
        """(ncc, x, y, a) after climbing from the pose; turns go round the middle of the shape."""
        c, s = math.cos(a), math.sin(a)
        mx, my = x + sh.c[0] * c, y + sh.c[0] * s
        f = lambda p: self.like(sh, p[0] - sh.c[0] * math.cos(p[2]), p[1] - sh.c[0] * math.sin(p[2]), p[2])
        p = [mx, my, a]
        best = f(p)
        for h in steps:
            for _ in range(5):
                was = best
                c, s = math.cos(p[2]), math.sin(p[2])
                for d in ((c * h, s * h, 0), (-s * h, c * h, 0), (0, 0, h / sh.c[0] if sh.c[0] > .5 else h)):
                    for g in (1, -1):
                        while True:
                            q = [p[i] + g * d[i] for i in range(3)]
                            v = f(q)
                            if v <= best + 1e-4:
                                break
                            p, best = q, v
                if best < was + 1e-3:
                    break
        return best, p[0] - sh.c[0] * math.cos(p[2]), p[1] - sh.c[0] * math.sin(p[2]), p[2]


# ---------------------------------------------------------------------- arrows
def _strips(field, X, T, half, step=2 * PX):
    """Contrast along an axis (X, T every lc.STEP m): raster (offsets from left to right as rows, stations as columns) at 0.2 m."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(X, axis=0).T))]
    g = np.arange(0, s[-1], step)
    P = np.column_stack([np.interp(g, s, X[:, i]) for i in (0, 1)])
    D = np.column_stack([np.interp(g, s, T[:, i]) for i in (0, 1)])
    D /= np.maximum(np.hypot(*D.T), 1e-9)[:, None]
    t = np.arange(half, -half, -step)
    xs, ys = P[:, 0] - D[:, 1] * t[:, None], P[:, 1] + D[:, 0] * t[:, None]
    cv = field.cv
    i = np.stack([((xs - cv.x0) / PX).astype(np.int32), ((cv.y1 - ys) / PX).astype(np.int32)])
    ok = (i[0] >= 1) & (i[0] < cv.w - 1) & (i[1] >= 1) & (i[1] < cv.h - 1)
    if not ok.any():
        return None
    c, r = np.where(ok, i[0], 1), np.where(ok, i[1], 1)
    a = np.mean([cv.lg[r + v, c + u].astype(np.float32) for u in (0, 1) for v in (0, 1)], 0)
    road = (cv.q[r, c] > 127) & ok
    b = cv2.medianBlur(cv2.resize(a.round().astype(np.uint8), (max(a.shape[1] // 2, 1), max(a.shape[0] // 2, 1)), interpolation=cv2.INTER_AREA), 13)
    d = ((a - cv2.resize(b, (a.shape[1], a.shape[0])).astype(np.float32)) / 45).clip(-.1, .4)
    d[~road] = 0
    return d, P, D, t


def _coarse():
    """[(kind, scale, turn against the road, picture at 0.2 m, where the tail lies in it)]"""
    out = []
    for kind, P in ARROWS.items():
        for sc, turn in [(s, 0) for s in SCALES] + [(.92, -13), (.92, 13)]:
            for back in (0, 180):
                a = math.radians(turn + back)
                Q = place(np.asarray(P) * sc, 0, 0, a)
                sh = Shape([Q], margin=.3, blur=.10)
                w = cv2.resize(sh.im[::-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)      # rows from left to right
                out.append((kind, sc, a, w.astype(np.float32), (-sh.lo[0] / .2, (sh.im.shape[0] * PX + sh.lo[1]) / .2)))
    return out


def arrows(field, axes, half=2.0):
    """[(kind, scale, x, y, heading, score, yellow)]"""
    bank, cand = _coarse(), []
    plain = [cv2.resize(Shape([[(3 - n / 2, -.08), (3 + n / 2, -.08), (3 + n / 2, .08), (3 - n / 2, .08)], [(0, 0)] * 3, [(6.2, 0)] * 3], margin=.6, blur=.1).im,
                        None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for n in (3, 6, 12)]
    shapes = {(k, s): Shape([P], scale=s) for k, P in ARROWS.items() for s in SCALES}
    cuts = np.flatnonzero(np.r_[True, axes.road[1:] != axes.road[:-1], True])
    cv = field.cv
    for a, b in zip(cuts[:-1], cuts[1:]):
        X = axes.X[a:b]
        inside = (X[:, 0] > cv.x0 - 5) & (X[:, 0] < cv.x1 + 5) & (X[:, 1] > cv.y0 - 5) & (X[:, 1] < cv.y1 + 5)
        ed = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
        for i, j in zip(ed[::2], ed[1::2]):
            if j - i < 32:
                continue
            for m in range(i, j, 1600):                                   # pieces of 400 m
                r = _strips(field, X[m:min(m + 1640, j)], axes.T[a:b][m:min(m + 1640, j)], float(axes.half[a:b][m:m + 1640].max()) + half)
                if r is None or r[0].shape[1] < 40 or (r[0] > .1).sum() < 20:
                    continue
                d, P, D, t = r
                top = np.full(d.shape, -1, np.float32)
                who = np.zeros(d.shape, np.int16)
                for n, (kind, sc, turn, w, tail) in enumerate(bank):
                    if w.shape[0] >= d.shape[0] or w.shape[1] >= d.shape[1]:
                        continue
                    c = cv2.matchTemplate(d, w, cv2.TM_CCOEFF_NORMED)
                    c[~np.isfinite(c)] = -1
                    ty, tx = w.shape[0] // 2, w.shape[1] // 2             # score at the middle of the shape
                    z = top[ty:ty + c.shape[0], tx:tx + c.shape[1]]
                    u = c > z
                    z[u] = c[u]
                    who[ty:ty + c.shape[0], tx:tx + c.shape[1]][u] = n
                lin = np.full(d.shape, -1, np.float32)                       # what fits a plain line as well is one
                for w in plain:
                    if w.shape[0] < d.shape[0] and w.shape[1] < d.shape[1]:
                        c = cv2.matchTemplate(d, w, cv2.TM_CCOEFF_NORMED)
                        ty, tx = w.shape[0] // 2, w.shape[1] // 2
                        z = lin[ty:ty + c.shape[0], tx:tx + c.shape[1]]
                        np.maximum(z, np.where(np.isfinite(c), c, -1), out=z)
                top[cv2.dilate(lin, np.ones((3, 3))) > top - .04] = -1
                peak = (top > .55) & (top >= cv2.dilate(top, np.ones((9, 15))))
                for y, x in zip(*np.nonzero(peak)):
                    kind, sc, turn, w, tail = bank[who[y, x]]
                    c, rw = x - w.shape[1] // 2 + tail[0], y - w.shape[0] // 2 + tail[1]
                    k = int(np.clip(x, 0, len(P) - 1))
                    h = math.atan2(D[k, 1], D[k, 0])
                    off, al = t[0] - rw * .2, (c - x) * .2
                    q = P[k] + D[k] * al + np.array([-D[k, 1], D[k, 0]]) * off
                    cand.append((float(top[y, x]), q[0], q[1], h + turn, sc, kind))
    cand.sort(reverse=True)
    out, done = [], np.zeros((0, 4))
    for c0, x, y, h, sc, kind in cand:
        mx, my = x + 3 * math.cos(h), y + 3 * math.sin(h)
        e = done[(done[:, 0] - mx) ** 2 + (done[:, 1] - my) ** 2 < done[:, 3], 2]
        if (np.cos(e - h) > .9).any() or np.isnan(e).any():
            continue
        done = np.vstack([done, [mx, my, h, .5 ** 2]])                      # looked at, this way round
        r = _arrow(field, shapes, x, y, h, sc, kind)
        if r:
            mx, my = r[2] + 3 * math.cos(r[4]), r[3] + 3 * math.sin(r[4])
            if not np.isnan(done[(done[:, 0] - mx) ** 2 + (done[:, 1] - my) ** 2 < done[:, 3], 2]).any():
                out.append(r)
                done = np.vstack([done, [mx, my, np.nan, 2.2 ** 2]])            # taken
    return out


def _arrow(field, shapes, x, y, h, sc, kind):
    p = Patch(field, x + 3 * math.cos(h), y + 3 * math.sin(h), 7.0)
    sh = shapes[kind, sc]
    v, x, y, h = p.fit(sh, x, y, h, (.2, .1))
    head = sh.u > 3.7 * sc
    if v < .63 or ncc(p.shape(sh, x, y, h)[head], sh.t[head]) < HEAD - .2:       # a dash, mostly
        return None
    best = {}
    for o in ARROWS:
        best[o] = max((p.fit(shapes[o, s], x, y, h, (.1, .05)) + (s,) for s in SCALES if abs(s - sc) < .12), key=lambda r: r[0])
    kind = max(best, key=lambda k: best[k][0])
    r = best[kind]
    if r[0] < FIT[kind] - .08:
        return None
    # the length in small steps
    done = None
    for f in np.arange(-.06, .061, .02):
        sh = Shape([ARROWS[kind]], scale=max(r[4] + f, .8))
        q = p.fit(sh, *r[1:4], (.05, .025))
        if done is None or q[0] > done[0]:
            done = q + (r[4] + f, sh)
    v, x, y, a, sc, sh = done
    if v < FIT[kind]:
        return None
    e = p.shape(sh, x, y, a)
    head = sh.u > 3.7 * sc
    on, off = sh.t > .8, sh.t < .05
    color = Patch.at(p, x + sh.u[on] * math.cos(a) - sh.v[on] * math.sin(a), y + sh.u[on] * math.sin(a) + sh.v[on] * math.cos(a), p.k)
    if ncc(e[head], sh.t[head]) < HEAD or np.median(e[on]) - np.median(e[off]) < LEAST:
        return None
    base, level = float(np.median(e[off])), float(np.median(e[on]))
    line = np.clip((.13 - np.abs(sh.v)) / .1 + .5, 0, 1)
    if v < ncc(e, line) + .05:                                            # a dash fits as well
        return None
    barb = []
    for q in BARBS[kind]:                                                 # and it has no barbs
        q = place(np.asarray(q) * sc, x, y, a)
        q = q[0] + np.linspace(0, 1, 7)[:, None] * (q[1] - q[0])
        barb.append((np.median(p.at(*q.T)) - base) / (level - base))
    if min(barb) < .2 or np.mean(barb) < .55:
        return None
    if (p.at(x + sh.u * math.cos(a) - sh.v * math.sin(a), y + sh.u * math.sin(a) + sh.v * math.cos(a), p.q & 127) < 50).mean() > .15 and not color.any():
        return None                                                       # grass, deep shade, cars
    if (color > 1.5).mean() > .25:                                        # road works
        return None
    # painted all along: no quarter of the shape without paint
    q = np.array_split(np.argsort(sh.u[on]), 6)
    if min(np.median(e[on][i]) for i in q) < .3 * level:
        return None
    return kind, sc, x, y, a, v, bool((color > .5).mean() > .5)


# ---------------------------------------------------------------------- windows of the canvas with road
def windows(canvas, size=30.0, pad=2.0):
    n, p = int(size / PX), int(pad / PX)
    for r in range(0, canvas.h, n):
        for c in range(0, canvas.w, n):
            if (canvas.q[r:r + n:5, c:c + n:5] > 127).any():
                yield c, r, n, p


# ---------------------------------------------------------------------- give-way signs
def teeth(field, axes):
    """[(row points (n, 2), pointing direction (n, 2), score)] of the rows of teeth."""
    b, h = TOOTH
    tri = [(0, 0), (h, b / 2), (h, -b / 2)]                               # the tip points along -u
    bank, turns = [], 24
    n = 9
    g = (np.arange(n) - n // 2) * PX
    X, Y = np.meshgrid(g, -g)
    sh = Shape([tri], margin=.5, blur=.07)
    for k in range(turns):
        a = 2 * math.pi * k / turns
        c, s = math.cos(a), math.sin(a)
        u, v = X * c + Y * s + h * .6, -X * s + Y * c
        w = cv2.remap(sh.im, ((u - sh.lo[0]) / PX - .5).astype(np.float32), ((v - sh.lo[1]) / PX - .5).astype(np.float32), cv2.INTER_LINEAR)
        bank.append((a, w))
    pts = []
    for c, r, m, p in windows(field.cv):
        a, q, col = field.window(c - p, r - p, c + m + p, r + m + p)
        road = q > 127
        d = contrast(a, q)
        d[~road] = 0
        blob = (d > .12) & (col == 0)
        if blob.sum() < 40:
            continue
        top, who = np.full(d.shape, .0, np.float32), np.zeros(d.shape, np.int16)
        o = n // 2
        for k, (ang, w) in enumerate(bank):
            z = cv2.matchTemplate(d, w, cv2.TM_CCOEFF_NORMED)
            v = top[o:o + z.shape[0], o:o + z.shape[1]]
            u = z > v
            v[u] = z[u]
            who[o:o + z.shape[0], o:o + z.shape[1]][u] = k
        pk = (top > .62) & (top >= cv2.dilate(top, np.ones((5, 5)))) & blob
        for y, x in zip(*np.nonzero(pk)):
            if p <= x < p + m and p <= y < p + m and d[y, x] > .1:
                pts.append((field.cv.x0 + (c - p + x + .5) * PX, field.cv.y1 - (r - p + y + .5) * PX, bank[who[y, x]][0], top[y, x]))
    if len(pts) < 3:
        return []
    Q = np.array(pts)
    d, i = axes.kd.query(Q[:, :2])
    Q = Q[d < axes.half[i] + 3]                                            # not the sleepers of a railway
    if len(Q) < 3:
        return []
    near = cKDTree(Q[:, :2])
    link = [[] for _ in Q]
    for i, j in near.query_pairs(1.2):
        v = Q[j, :2] - Q[i, :2]
        L = math.hypot(*v)
        if L < .55:                                    # a tooth is nearly equilateral: its own direction tells little
            continue
        link[i].append((j, v / L, L))
        link[j].append((i, -v / L, L))
    used, rows = np.zeros(len(Q), bool), []
    for i in np.argsort(-Q[:, 3]):
        if used[i]:
            continue
        row = [i]
        for turn in (0, 1):
            while True:
                e = row[-1]
                d0 = None if len(row) < 2 else Q[e, :2] - Q[row[-2], :2]
                opt = [(abs(L - (np.hypot(*d0) if d0 is not None else .75)) + (0 if d0 is None else 1 - float(v @ d0 / np.hypot(*d0))), j)
                       for j, v, L in link[e] if j not in row and not used[j] and (d0 is None or v @ d0 / np.hypot(*d0) > .9)]
                if not opt:
                    break
                row.append(min(opt)[1])
            row = row[::-1]
        if len(row) < 3:
            continue
        row = _even(Q, row)
        if len(row) < 3:
            continue
        P = Q[row]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]
        pitch = np.median(np.diff(s))
        if np.abs(np.diff(s) - pitch).max() > .2 or pitch < .58:
            continue
        if len(row) < 5 and P[:, 3].min() < (.76 if len(row) < 4 else .68):
            continue
        used[row] = True
        used[near.query_ball_point(P[len(P) // 2, :2], .5)] = True
        rows.append((P, pitch))
    return [r for r in (_row(field, P) for P, _ in rows) if r]


def _tooth(lean):
    b, h = TOOTH
    return [(0, lean), (h, b / 2), (h, -b / 2)]


def _curve(X):
    k = np.arange(len(X))
    c = np.polyfit(k, X, 1 if len(X) < 5 else 2 if len(X) < 12 else 3)
    C = np.column_stack([np.polyval(c[:, i], k) for i in (0, 1)])
    D = np.gradient(C, axis=0)
    return C, D / np.hypot(*D.T)[:, None], float(np.sqrt(((C - X) ** 2).sum(1).mean()))


def _row(field, P):
    """(tips' foot points C, direction N from the tips to the base, score, along the row D, lean) of the row of teeth at P."""
    h = TOOTH[1]
    X = P[:, :2]
    C, D, _ = _curve(X)
    some = np.unique(np.linspace(0, len(X) - 1, 6).astype(int))
    patch = [Patch(field, *X[i], 3.0) for i in some]
    best = (0,)
    for lean in (0, -.2, .2, -.4, .4):                                    # the teeth of a skew row lean along the road
        sh = Shape([_tooth(lean)], margin=.18)
        for g in (1, -1):
            v = []
            for p, i in zip(patch, some):
                n = g * np.array([-D[i][1], D[i][0]])
                v.append(p.fit(sh, *(X[i] - n * h * .55), math.atan2(n[1], n[0]), (.1, .05))[0])
            if np.mean(v) > best[0] + (.02 if lean else 0):
                best = (float(np.mean(v)), lean, g, sh)
    if best[0] < .72:
        return None
    _, lean, g, sh = best
    F, score = [], []

    def lay(q, d):
        n = g * np.array([-d[1], d[0]])
        p = Patch(field, *q, 3.0)
        a = math.atan2(n[1], n[0])
        s, x, y, a2 = p.fit(sh, *(q - n * h * .5), a, (.1, .05, .025))
        c = np.array([x + math.cos(a2) * h * .5, y + math.sin(a2) * h * .5])
        ok = np.hypot(*(c - q)) < .25 and abs(math.sin(a2 - a)) < .35 and float(np.median(p.at(*(c + n * np.array([[.05], [.15]])).T))) > LEAST
        return s if ok else 0.0, c
    for i in range(len(X)):
        s, c = lay(X[i], D[i])
        F.append(c)
        score.append(s)
    if np.median(score) < .7:
        return None
    for turn in (0, 1):                                                    # the teeth that go on at its ends
        for _ in range(40):
            m = min(len(F), 4)
            v = (F[-1] - F[-m]) / (m - 1)
            # leaning and turn stay those of the row, whichever end it grows from
            s, c = lay(F[-1] + v, v / np.hypot(*v) * (1 if turn == 0 else -1))
            if s < .62:
                break
            F.append(c)
            score.append(s)
        F, score = F[::-1], score[::-1]
    C, D, stray = _curve(np.array(F))
    # the asphalt shows between the teeth at their tips, and they are all as bright as each other
    p = [(Patch(field, *c, 2.0), c, g * np.array([-d[1], d[0]])) for c, d in zip(C, D)]
    paint = np.array([np.median(q.at(*(c + n * np.array([[.05], [.15]])).T)) for q, c, n in p])
    gap = [float(np.mean(q.at(*(m - n * np.array([[.1], [.2]])).T))) for (q, _, n), m in zip(p, (C[1:] + C[:-1]) / 2)]
    if np.median(gap) > .4 * np.median(paint) or np.median(paint) < 1.5 * LEAST or \
            np.mean(score) < (.86 if len(F) < 4 else .68 if len(F) < 9 else .85):
        return None
    return None if stray > .1 else (C, g * np.column_stack([-D[:, 1], D[:, 0]]), float(np.mean(score)), D, lean)


def _even(Q, row):
    """The longest part of the row whose teeth stand at even distances, in one bend, and score well."""
    best = []
    for i in range(len(row)):
        for j in range(len(row), i + max(len(best), 2), -1):
            P = Q[row[i:j]]
            v = np.diff(P[:, :2], axis=0)
            L = np.hypot(*v.T)
            if np.ptp(L) < .22 and L.min() > .58 and P[:, 3].min() > (.62 if j - i > 4 else .68 if j - i > 3 else .76):
                best = row[i:j]
                break
    return best


def tooth_polys(row):
    C, N, _, D, lean = row
    b, h = TOOTH
    # the frame of _tooth: u along N, v to its left
    return [np.array([c - n * h / 2 + np.array([-n[1], n[0]]) * w, c + n * h / 2 + d * b / 2, c + n * h / 2 - d * b / 2]) for c, n, d, w in zip(C, N, D, [lean] * len(C))]


def triangles(field, axes, rows):
    """[(x, y, heading, scale, score)] of the give-way triangles 6.14: near a row of teeth, their tip away from it."""
    out = []
    bank = [Shape(GIVE, scale=s) for s in (.9, 1.0, 1.2, 1.5)]
    for C, N, *_ in rows:
        for mid, n in ((C[len(C) // 2], N[len(C) // 2]), (C[len(C) // 4], N[len(C) // 4]), (C[-1 - len(C) // 4], N[-1 - len(C) // 4])):
            p = Patch(field, *(mid - n * 5), 11.0)
            d = np.where(p.q > 127, p.d, 0).astype(np.float32)
            h0, found = math.atan2(n[1], n[0]), []
            for sh in bank:
                for da in np.radians(np.arange(-40, 41, 8)):
                    a = h0 + da
                    c, s = math.cos(a), math.sin(a)
                    H = int((sh.c[0] + .3) / PX)
                    g = np.arange(-H, H + 1) * PX
                    X, Y = np.meshgrid(g, -g)
                    u, v = X * c + Y * s + sh.c[0], -X * s + Y * c
                    mu, mv = ((u - sh.lo[0]) / PX - .5).astype(np.float32), ((v - sh.lo[1]) / PX - .5).astype(np.float32)
                    w = cv2.remap(sh.im, mu, mv, cv2.INTER_LINEAR)
                    k = (np.abs(v) < .9 * sh.scale) & (np.abs(u - sh.c[0]) < sh.c[0] + .3)
                    w = np.where(k, w - w[k].mean(), 0).astype(np.float32)               # beside its box nothing counts
                    z = cv2.filter2D(d, -1, w)
                    f = k.astype(np.float32)
                    m1, m2 = cv2.filter2D(d, -1, f) / k.sum(), cv2.filter2D(d * d, -1, f) / k.sum()
                    z /= np.sqrt(np.maximum(m2 - m1 * m1, 1e-5) * k.sum() * float((w * w).sum()))
                    pk = (z > .5) & (z >= cv2.dilate(z, np.ones((9, 9))))
                    for i, j in zip(*np.nonzero(pk)):
                        x, y = p.x0 + (j + .5) * PX, p.y1 - (i + .5) * PX
                        found.append((float(z[i, j]), x - sh.c[0] * c, y - sh.c[0] * s, a, sh))
            found.sort(key=lambda q: -q[0])
            tried = []
            for v, x, y, a, sh in found:
                if len(tried) > 5:
                    break
                mm = np.array([x + math.cos(a) * sh.c[0], y + math.sin(a) * sh.c[0]])
                if any(np.hypot(*(mm - o)) < 1.0 for o in tried):
                    continue
                tried.append(mm)
                r = p.fit(sh, x, y, a)
                for s in (.94, 1.06):
                    q = Shape(GIVE, scale=sh.scale * s)
                    f = p.fit(q, *r[1:4], (.05, .025))
                    if f[0] > r[0]:
                        r, sh = f, q
                e = p.shape(sh, *r[1:4])
                on = sh.t > .8
                if r[0] > .82 and np.median(e[on]) - np.median(e[sh.t < .05]) > LEAST and np.percentile(e[on], 20) > .3 * np.median(e[on]) \
                        and all(math.hypot(r[1] - o[0], r[2] - o[1]) > 1.2 for o in out):
                    out.append((*r[1:4], sh.scale, r[0]))
    return out


# ---------------------------------------------------------------------- bars
def _rect(m, d, L, w=BAR):
    n = np.array([-d[1], d[0]])
    return np.array([m - d * L / 2 - n * w / 2, m + d * L / 2 - n * w / 2, m + d * L / 2 + n * w / 2, m - d * L / 2 + n * w / 2])


def _bar(field, a, b, w=BAR):
    """(middle, direction, length, width, score) of the bar the trace a-b shows, its ends where the paint ends; None if it is no bar."""
    m, v = (a + b) / 2, b - a
    L = float(np.hypot(*v))
    p = Patch(field, *m, L / 2 + 5)
    h = math.atan2(v[1], v[0])
    sh = Shape([[(-L / 2, -w / 2), (L / 2, -w / 2), (L / 2, w / 2), (-L / 2, w / 2)]], margin=.3)
    sh.c = np.array([0.0, 0.0])
    r = p.fit(sh, m[0], m[1], h, (.1, .05, .025))
    d = np.array([math.cos(r[3]), math.sin(r[3])])
    n = np.array([-d[1], d[0]])
    m = np.array(r[1:3])
    s = np.arange(-L / 2 - 4, L / 2 + 4, .05)
    mid = np.mean([p.at(m[0] + d[0] * s + n[0] * t, m[1] + d[1] * s + n[1] * t) for t in (-.12, 0, .12)], 0)
    side = np.maximum(*[p.at(m[0] + d[0] * s + n[0] * t, m[1] + d[1] * s + n[1] * t) for t in (-.55, .55)])
    col = p.at(m[0] + d[0] * s, m[1] + d[1] * s, p.k)
    core = np.abs(s) < max(L / 2 - .2, .3)
    level = float(np.median(mid[core])) if core.any() else 0
    if level < LEAST or np.median(side[core]) > .45 * level or (col[core] > .3).mean() > .3:
        return None
    on = mid > .5 * level
    i = j = len(s) // 2
    while i > 0 and on[max(i - 5, 0):i].any():
        i -= 1
    while j < len(s) - 1 and on[j + 1:j + 6].any():
        j += 1
    m = m + d * (s[i] + s[j]) / 2
    o = np.linspace(-.5, .5, 40) * (s[j] - s[i])
    if (np.concatenate([p.at(m[0] + d[0] * o + n[0] * q, m[1] + d[1] * o + n[1] * q, p.k) for q in (-.4, 0, .4)]) > .5).mean() > .15:
        return None                                                       # yellow, or beside the orange line of road works
    t = np.arange(-.6, .61, .05)
    pr = np.median([p.at(m[0] + d[0] * u + n[0] * t, m[1] + d[1] * u + n[1] * t) for u in np.linspace(-.35, .35, 9) * (s[j] - s[i])], 0)
    pr = pr - min(np.median(pr[:4]), np.median(pr[-4:]))
    return m, d, float(s[j] - s[i]), float((pr.clip(0) / max(level, 1e-3)).clip(0, 1).sum() * .05), r[0], level


def _straight(Q):
    """[(from, to)] of the straight parts of a trace: a bent bar has two, and the ends of one may turn into an outline."""
    if len(Q) < 4:
        return []
    o = Q.mean(0)
    v = np.linalg.svd(Q - o, full_matrices=False)[2][0]
    e = Q - o
    if np.abs(e[:, 0] * v[1] - e[:, 1] * v[0]).max() < .15:
        a, b = o + v * (e @ v).min(), o + v * (e @ v).max()
        return [(a, b)] if .5 < np.hypot(*(b - a)) < 16 else []
    d = Q[-1] - Q[0]
    k = int(np.abs((Q[:, 0] - Q[0, 0]) * d[1] - (Q[:, 1] - Q[0, 1]) * d[0]).argmax())
    k = min(max(k, 2), len(Q) - 2)
    return _straight(Q[:k]) + _straight(Q[k:])


def bars(field, traces, axes, taken):
    """(stop lines, hatching bars): [corners (4, 2)] each. taken: places of other signs."""
    B = []
    for g, (w, warm, red, top, thing) in traces:
        if not .33 < w < .8 or thing > .5 or warm > .1 or top < .1:
            continue
        for a, b in _straight(g[:, :2]):
            r = _bar(field, a, b)
            if r and .34 < r[3] < .78 and r[4] > .6 and r[2] > .9:
                B.append(r)
    B.sort(key=lambda r: -r[2])
    keep = []
    for r in B:
        if not any(abs((r[0] - q[0]) @ np.array([-q[1][1], q[1][0]])) < .4 and abs((r[0] - q[0]) @ q[1]) < (r[2] + q[2]) / 2 and abs(r[1] @ q[1]) > .9 for q in keep):
            keep.append(r)
    if not keep:
        return [], []
    M, D, L = np.array([r[0] for r in keep]), np.array([r[1] for r in keep]), np.array([r[2] for r in keep])
    # bars side by side, evenly spaced and parallel: a hatched area
    group = [[] for _ in keep]
    for i, j in cKDTree(M).query_pairs(6.0):
        v = M[j] - M[i]
        c = abs(D[i] @ D[j])
        n = np.array([-D[i][1], D[i][0]])
        gap = abs(v @ n)
        if c > .985 and .8 < gap < 3.6 and abs(v @ D[i]) < .5 * (L[i] + L[j]) + 1.2 * gap:
            group[i].append(j)
            group[j].append(i)
    hatch, stops, seen = [], [], set()
    for i in range(len(keep)):
        if i in seen:
            continue
        todo, G = [i], []
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            G.append(k)
            todo += group[k]
        if len(G) >= 3:
            d = (D[G] * np.sign(D[G] @ D[G[0]])[:, None]).sum(0)
            d /= np.hypot(*d)
            n = np.array([-d[1], d[0]])
            off = np.sort((M[G] - M[G[0]]) @ n)
            gap = np.diff(off)
            gap = gap[gap > .4]
            if len(gap) >= 2 and np.std(gap / np.round(gap / np.median(gap)).clip(1)) < .18 * np.median(gap):
                hatch += [_rect(M[k], d, L[k]) for k in G]
            continue
        if len(G) > 1:
            continue
        near = axes.kd.query_ball_point(M[i], max(L[i] / 2, 2.5)) or axes.kd.query_ball_point(M[i], 7.0)
        if not near or np.abs(axes.T[near] @ D[i]).min() > .9 or not 2.4 < L[i] < 13 or keep[i][4] < .7 or not .4 < keep[i][3] < .72:
            continue
        if any(np.hypot(*(M[i] - t)) < 1.5 for t in taken):
            continue
        # asphalt on both sides, all along
        n = np.array([-D[i][1], D[i][0]])
        s = np.linspace(-.45, .45, 15) * L[i]
        ok = [field.cv.quality(*(M[i] + D[i] * s[:, None] + n * t).T) for t in (-1.0, 1.0)]
        if min((o & r).mean() for o, r in ok) < .75:
            continue
        stops.append(_rect(M[i], D[i], L[i]))
    return stops, hatch


# ----------------------------------------------------------------------
def symbols(canvas, traces, lines, axes):
    """The "polys" of the data file: [{"c", "t", "p"}]."""
    f = Field(canvas)
    A = arrows(f, axes)
    rows = teeth(f, axes)
    tri = triangles(f, axes, rows)
    taken = [np.array([a[2] + u * math.cos(a[4]), a[3] + u * math.sin(a[4])]) for a in A for u in (1, 3, 5)] + [np.array([t[0], t[1]]) for t in tri] + \
        [c for r in rows for c in r[0]]
    stops, hatch = bars(f, traces, axes, taken)
    out = []
    add = lambda t, P, c="w": out.append({"c": c, "t": t, "p": [[round(float(x), 2), round(float(y), 2)] for x, y in P]})
    for kind, sc, x, y, a, v, yellow in A:
        add("arrow", place(np.asarray(ARROWS[kind]) * sc, x, y, a), "y" if yellow else "w")
    for r in rows:
        for t in tooth_polys(r):
            add("tooth", t)
    for x, y, a, sc, v in tri:
        for h in GIVE:
            add("triangle", place(np.asarray(h) * sc, x, y, a))
    for t, S_ in (("stop", stops), ("hatch", hatch)):
        for p in S_:
            add(t, p)
    symbols.debug = {"arrows": A, "rows": rows, "triangles": tri, "stops": stops, "hatch": hatch}
    return out
