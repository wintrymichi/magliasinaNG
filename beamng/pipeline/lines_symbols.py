"""The painted signs of the road, read in the 10 cm aerial photo: arrows, stop lines, give-way teeth and triangles, hatched areas.

lines_photo.py makes the canvas (brightness and quality of the photo) and the traces, lines_chain.py the long lines. Here clean
shapes with the measures of the real ones are looked for in the photo, laid where they fit best (to a few cm), and kept only where
the fit leaves no doubt: a missing arrow is better than a wrong one. The shapes were measured in the photo at Paradiso and Lugano Sud
(2024, 0.1 m), frame: u ahead in the driving direction from the tail, v to the left."""
import itertools
import math
from multiprocessing import get_context

import cv2
import lines_photo as lp
import numpy as np
from scipy.spatial import cKDTree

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
LONG = (1.3, 1.6)                    # the arrow of motorways: 8 m long, with a broader head
ARROWS["long"] = [(u * LONG[0], v * LONG[1]) for u, v in S]
BARBS = {"long": [tuple((u * LONG[0], v * LONG[1]) for u, v in q) for q in _B], "straight": _B, "straight_left": _B, "straight_right": _B, "left": _L, "right": [_mirror(q) for q in _L]}
# give-way sign 6.14: outline, the tip towards the driver who comes (here: tail), 3.65 m long and 1.22 m wide; as two halves
GIVE_L, GIVE_W = 3.65, 1.22
_HALF = [(0, 0), (GIVE_L, GIVE_W / 2), (GIVE_L, 0), (3.02, 0), (3.02, .32), (1.06, 0)]
GIVE = [_HALF, _mirror(_HALF)]
TOOTH = (.5, .65)                    # base, height of a give-way tooth
BAR = .5                             # m, stop line and bars of a hatched area
BROAD = .85                          # m, bars of the hatched areas between the lanes of main roads
SCALES = (.82, .92, 1.0, 1.08)       # 5 m arrows in towns, 6 and 7 m ones on faster roads
FIT, HEAD = {"straight": .86, "long": .86, "left": .82, "right": .82, "straight_left": .79, "straight_right": .79}, .70                 # correlation with the photo: of the whole arrow, and of its head alone
SURE = .90, .06                      # in the photo of 25 cm: of the whole arrow, and how much better than the best dash
DARK = 3.9                           # log brightness of asphalt in the shade: its noise looks like paint
SHARP, COARSE = .07, .17             # m the photo blurs, of 10 cm and of 25 cm (lines_photo.is_soft)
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
        return contrast(a, q), q, k, c0, r0, a


def contrast(a, q):
    g = cv2.resize(a, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    bg = cv2.resize(cv2.medianBlur(g, 13), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
    d = (a.astype(np.float32) - bg.astype(np.float32)) / 45
    d[a == 0] = 0
    return np.clip(d, -.15, .5)


def wide(a):
    """The contrast for paint up to 2 m wide: to the brightest asphalt that a disc of 2.4 m finds round it. A step of the brightness
    (a seam of the photo, the edge of a shadow) is no paint."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    g = cv2.medianBlur(a, 5)
    g = cv2.resize(g, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
    g = cv2.medianBlur(cv2.morphologyEx(cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), cv2.MORPH_OPEN, k), 5)
    d = (a.astype(np.float32) - cv2.resize(g, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)) / 45
    d[a == 0] = 0
    return np.clip(d, -.15, .5)


class Patch:
    """A piece of the contrast raster with bilinear access in level metres."""
    def __init__(self, field, x, y, half):
        self.d, self.q, self.k, c0, r0, self.raw = field.contrast(x, y, half)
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
    look = {b: {(k, s): Shape([P], scale=s, blur=b) for k, P in ARROWS.items() for s in SCALES} for b in ((SHARP, COARSE) if field.cv.soft.any() else (SHARP,))}
    for X, T, hw in _pieces(axes, field.cv):
        r = _strips(field, X, T, float(hw.max()) + half)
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
        peak = (top > .66) & (top >= cv2.dilate(top, np.ones((9, 15))))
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
        b = COARSE if field.cv.blur([mx], [my]) else SHARP
        r = _arrow(field, look[b], x, y, h, sc, kind, b)
        if r:
            mx, my = r[2] + 3 * math.cos(r[4]), r[3] + 3 * math.sin(r[4])
            if not np.isnan(done[(done[:, 0] - mx) ** 2 + (done[:, 1] - my) ** 2 < done[:, 3], 2]).any():
                out.append(r)
                done = np.vstack([done, [mx, my, np.nan, 2.2 ** 2]])            # taken
    return out


def _as_dash(sh, e):
    """How well the best dash fits what an arrow (Shape sh, contrast e at its points) was read in: of any width up to the blurred ones
    of the 25 cm photo, ending where it likes."""
    soft, top, best = lambda d: np.clip(d / .35 + .5, 0, 1), float(sh.u.max()), -1.0
    U = [soft(sh.u - a) * soft(b - sh.u) for a in (-1, 0, 1, 2) for b in (top + 1, top - .6, top - 1.6, top - 2.6)]
    for w in (.15, .3, .45):
        for o in (-.2, -.1, 0, .1, .2):
            V = soft(w / 2 - np.abs(sh.v - o))
            best = max(best, max(ncc(e, u * V) for u in U))
    return best


def _arrow(field, shapes, x, y, h, sc, kind, blur=SHARP):
    p = Patch(field, x + 3 * math.cos(h), y + 3 * math.sin(h), 7.0)
    sh = shapes[kind, sc]
    v, x, y, h = p.fit(sh, x, y, h, (.2, .1))
    head = sh.u > 3.7 * sc
    if v < .63 or ncc(p.shape(sh, x, y, h)[head], sh.t[head]) < HEAD - .2:       # a dash, mostly
        return None
    line = lambda sh: np.clip((.13 - np.abs(sh.v)) / (.1 if blur == SHARP else .3) + .5, 0, 1)
    if v < ncc(p.shape(sh, x, y, h), line(sh)) + .02:
        return None
    best = {}
    for o in {k for k, _ in shapes}:
        best[o] = max((p.fit(shapes[o, s], x, y, h, (.1, .05)) + (s,) for s in SCALES if abs(s - sc) < .12), key=lambda r: r[0])
    kind = max(best, key=lambda k: best[k][0])
    r = best[kind]
    if r[0] < FIT[kind] - .08:
        return None
    # the length in small steps
    done = None
    for f in np.arange(-.06, .061, .02):
        sh = Shape([ARROWS[kind]], scale=max(r[4] + f, .8), blur=blur)
        q = p.fit(sh, *r[1:4], (.05, .025))
        if done is None or q[0] > done[0]:
            done = q + (r[4] + f, sh)
    v, x, y, a, sc, sh = done
    if v < (FIT[kind] if blur == SHARP else SURE[0]):
        return None
    e = p.shape(sh, x, y, a)
    if blur != SHARP and v < _as_dash(sh, e) + SURE[1]:
        return None
    head = sh.u > 3.7 * sc
    on, off = sh.t > (.8 if blur == SHARP else .3), sh.t < .05
    color = Patch.at(p, x + sh.u[on] * math.cos(a) - sh.v[on] * math.sin(a), y + sh.u[on] * math.sin(a) + sh.v[on] * math.cos(a), p.k)
    if ncc(e[head], sh.t[head]) < HEAD or np.median(e[on]) - np.median(e[off]) < LEAST:
        return None
    base, level = float(np.median(e[off])), float(np.median(e[on]))
    if v < ncc(e, line(sh)) + .05:                                            # a dash fits as well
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
    # in deep shade the noise of the photo has rows of teeth, too
    if np.median([np.median(q.raw) for q, _, _ in p]) / 45 < DARK and np.mean(score) < .87:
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


# ---------------------------------------------------------------------- wide strokes
STROKES = 16           # directions of the search for wide strokes


def _stroke_bank(wide=BAR):
    """[(direction, picture at 0.2 m)] of a metre of a stroke `wide` with the asphalt on both sides; its ends are left open."""
    out, k = [], 4
    c = 4 if wide == BAR else 5
    g = (np.arange(-c * k, c * k + k) - k / 2 + .5) * .2 / k
    X, Y = np.meshgrid(g, -g)
    for i in range(STROKES):
        a = math.pi * i / STROKES
        u, v = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        on = np.clip((wide / 2 + .05 - np.abs(v)) / .1, 0, 1)
        w = np.where((np.abs(u) < .55) & (np.abs(v) < wide / 2 + .45), 1.0, 0.0)
        out.append((a, *(cv2.resize(q.astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) for q in (on, w))))
    return out


def segments(field, wide=BAR):
    """[(middle, direction, length, score, share painted)] of the strokes about `wide` wide, broken ones too."""
    bank, out = _stroke_bank(wide), []
    for c, r, m, p in windows(field.cv, 30.0, 6.0):
        a, q, col = field.window(c - p, r - p, c + m + p, r + m + p)
        d = contrast(a, q)
        d[(q < 128) | (col > 0)] = 0
        d = cv2.resize(d, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        if (d > .1).sum() < 8:
            continue
        S = np.zeros((STROKES, *d.shape), np.float32)
        for k, (_, on, w) in enumerate(bank):
            n = float(w.sum())
            z = on * w - float((on * w).sum()) / n * w
            m1, m2 = cv2.filter2D(d, -1, w) / n, cv2.filter2D(d * d, -1, w) / n
            S[k] = cv2.filter2D(d, -1, z) / np.sqrt(np.maximum(m2 - m1 * m1, 3e-4) * n * float((z * z).sum()))
        top, who = S.max(0), S.argmax(0)
        top[d < .08] = 0
        live = top > .72
        Y, X = np.nonzero(live)
        for i in np.argsort(-top[Y, X]):
            y, x = Y[i], X[i]
            if not live[y, x]:
                continue
            k, P = int(who[y, x]), np.array([x, y], float)
            for _ in range(2):                                            # the line through what continues the stroke
                b = math.pi * k / STROKES if isinstance(k, int) else k
                v = np.array([math.cos(b), -math.sin(b)])
                s = np.arange(-40, 41) * .75                              # 0.15 m
                w = np.array([v[1], -v[0]])
                o = np.arange(-1.5, 1.6, .5)
                n = int(round(b / math.pi * STROKES)) % STROKES
                F = np.maximum(S[n], .9 * np.maximum(S[n - 1], S[(n + 1) % STROKES]))
                G = P[None, None] + s[:, None, None] * v + o[None, :, None] * w
                e = cv2.remap(F, G[..., 0].astype(np.float32), G[..., 1].astype(np.float32), cv2.INTER_LINEAR)
                e *= cv2.remap(d, G[..., 0].astype(np.float32), G[..., 1].astype(np.float32), cv2.INTER_LINEAR) > .05
                on = e.max(1) > .5
                i0 = i1 = 40
                while i0 > 0 and on[max(i0 - 6, 0):i0].any():
                    i0 -= 1
                while i1 < 80 and on[i1 + 1:i1 + 7].any():
                    i1 += 1
                if i1 - i0 < 4:
                    break
                h = np.arange(i0, i1 + 1)
                h = h[on[h]]
                off = o[e[h].argmax(1)]
                if len(h) < 4:
                    break
                g = np.polyfit(s[h], off, 1, w=e[h].max(1)) if np.ptp(s[h]) > 8 else np.array([0, np.average(off)])
                mid = (s[i0] + s[i1]) / 2
                P = P + v * mid + w * (g[0] * mid + g[1])
                v = v + w * g[0]
                k = float(math.atan2(-v[1], v[0]) % math.pi)
            L = (s[i1] - s[i0]) * .2
            v = np.array([math.cos(k * math.pi / STROKES if isinstance(k, int) else k), math.sin(k * math.pi / STROKES if isinstance(k, int) else k)])
            e = P - np.column_stack([X, Y])
            near = np.abs(e @ np.array([v[1], v[0]])) < (1.6 if wide == BAR else 2.6)
            near &= np.abs(e @ np.array([v[0], -v[1]])) < L / .4 + 2
            live[Y[near], X[near]] = False
            live[y, x] = False
            px, py = c - p + (P[0] + .5) * 2, r - p + (P[1] + .5) * 2
            if L > .6 and c <= px < c + m and r <= py < r + m:
                h = np.arange(i0, i1 + 1)
                out.append((np.array([field.cv.x0 + px * PX, field.cv.y1 - py * PX]), v, float(L), float(top[y, x]), float(on[h].mean())))
    return out


def worn(field, axes, half=1.0):
    """[(middle, direction, length, share painted, contrast)] of the stop lines across the roads that tyres have broken up: a row of
    chunks, square to the road or a little askew, with the asphalt before and behind it."""
    out, cv = [], field.cv
    for X, T, hw in _pieces(axes, cv):
        r = _strips(field, X, T, float(hw.max()) + half)
        if r is None or r[0].shape[1] < 25 or r[0].shape[0] < 14:
            continue
        d, P, D, t = r
        i = ((P[:, 0] - D[:, 1] * t[:, None] - cv.x0) / PX).astype(int).clip(0, cv.w - 1)
        j = ((cv.y1 - P[:, 1] - D[:, 0] * t[:, None]) / PX).astype(int).clip(0, cv.h - 1)
        q = cv.q[j, i]
        bad = ((q & 127) < 50) & (d < .08) | (q < 128)
        if field.color is not None:
            c = field.color[j, i] > 0
            bad |= cv2.dilate(c.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        k = np.arange(d.shape[0]) - d.shape[0] // 2
        for skew in (0, -12, 12, -24, 24):
            sh = np.round(k * math.tan(math.radians(skew))).astype(int)
            col = (np.arange(d.shape[1]) + sh[:, None]).clip(0, d.shape[1] - 1)
            e = np.take_along_axis(d, col, 1)
            b = np.take_along_axis(bad, col, 1).astype(np.float32)
            m = cv2.blur(e, (3, 1))
            s = [np.roll(cv2.blur(e, (3, 1)), g, 1) for g in (5, -5)]
            R = m - np.maximum(*s)
            on = (cv2.dilate(R, np.ones((1, 3), np.uint8)) > .055).astype(np.float32) * (1 - b)
            n = 15                                                       # 3 m
            share = cv2.boxFilter(on, -1, (1, n), borderType=cv2.BORDER_CONSTANT)
            blind = cv2.boxFilter(cv2.blur(b, (9, 1)), -1, (1, n), borderType=cv2.BORDER_CONSTANT)
            val = np.where(blind < .12, share, 0) + .5 * cv2.boxFilter(R.clip(0, .2), -1, (1, n), borderType=cv2.BORDER_CONSTANT)
            pk = (share > .72) & (blind < .12) & (val >= cv2.dilate(val, np.ones((d.shape[0], 11), np.uint8)))
            for y, x in zip(*np.nonzero(pk)):
                a = z = y
                line = on[:, x]
                while a > 0 and line[max(a - 5, 0):a].any() and line[max(a - 8, 0):a].mean() > .4:
                    a -= 1
                while z < len(line) - 1 and line[z + 1:z + 6].any() and line[z + 1:z + 9].mean() > .4:
                    z += 1
                g = np.arange(a, z + 1)
                w = R[g, x].clip(0)
                if len(g) < 13 or line[g].mean() < .7:
                    continue
                E = [P[col[y2, x]] + np.array([-D[col[y2, x], 1], D[col[y2, x], 0]]) * t[y2] for y2 in (a, z)]
                v = E[1] - E[0]
                L = float(np.hypot(*v))
                out.append(((E[0] + E[1]) / 2, v / L, L, float(line[g].mean()), float(w.mean())))
    out.sort(key=lambda r: -r[3] * min(r[2], 6) * r[4])
    keep = []
    for r in out:
        if not any(np.hypot(*(r[0] - o[0])) < 2.5 for o in keep):
            r = _chunks(field, *r[:3])
            while r:                                                     # across the next lane as well
                more = [w for w in (_chunks(field, r[0], r[1], r[2] + g) for g in (2, 4, 7)) if w and w[2] > r[2] + .5]
                if not more or r[2] > 16:
                    break
                r = max(more, key=lambda w: w[2])
            # a real one is wide; teeth, dashes and seams of the asphalt in a row are not
            if r and r[4] > .2 and (r[5] > .5 or r[5] > .4 and r[3] > .8) and _across(axes, r[0], r[1], r[2]) and _junction(axes, r[0]) and _open_sides(field, *r[:3]):
                keep.append(r)
    return keep


def _across(axes, m, d, L):
    """The bar at m along d lies across the roads there, not along one of them as the outline of an island does."""
    near = axes.kd.query_ball_point(m, max(L / 2, 3.5)) or axes.kd.query_ball_point(m, 7.0)
    c = np.abs(axes.T[near] @ d) if near else np.ones(1)
    return c.min() < .45 and np.median(c) < .6 and abs(axes.T[axes.kd.query(m)[1]] @ d) < .8


def _clean(axes, m, d, L):
    """A good bar at a junction, where the nearest axis can be that of a turn along the bar: some road crosses it squarely."""
    near = axes.kd.query_ball_point(m, L / 2 + 4)
    return bool(near) and np.abs(axes.T[near] @ d).min() < .2


def _junction(axes, m, reach=25.0):
    """Another road meets this one near m."""
    near = np.array(axes.kd.query_ball_point(m, reach), int)
    if not len(near):
        return False
    k = near[np.argmin(((axes.X[near] - m) ** 2).sum(1))]
    return bool(((axes.road[near] != axes.road[k]) & (np.abs(axes.T[near] @ axes.T[k]) < .85)).any())


def _open_sides(field, m, d, L):
    """Asphalt before and behind the bar, all along."""
    n = np.array([-d[1], d[0]])
    s = np.linspace(-.45, .45, 15) * L
    ok = [field.cv.quality(*(m + d * s[:, None] + n * t).T) for t in (-1.0, 1.0)]
    return min((o & r).mean() for o, r in ok) >= .75


def _chunks(field, m, d, L):
    """The broken stop line at m along d, set right in the photo: (middle, direction, length, share, contrast), or None."""
    p = Patch(field, *m, L / 2 + 3)
    raw = p.raw.astype(np.float32) / 45
    s, t = np.arange(-L / 2 - .6, L / 2 + .61, .1), np.arange(-1.6, 1.61, .1)
    best = None
    for da in np.radians(np.arange(-14, 15, 2)):
        v = np.array([d[0] * math.cos(da) - d[1] * math.sin(da), d[0] * math.sin(da) + d[1] * math.cos(da)])
        n = np.array([-v[1], v[0]])
        X, Y = (m[k] + v[k] * s[:, None] + n[k] * t for k in (0, 1))
        e = cv2.remap(raw, ((X - p.x0) / PX - .5).astype(np.float32), ((p.y1 - Y) / PX - .5).astype(np.float32), cv2.INTER_LINEAR)
        core = np.abs(s) <= L / 2 - .1
        f = np.array([e[:, k:k + 5].mean(1) - np.maximum(e[:, k - 5:k - 2].mean(1), e[:, k + 7:k + 10].mean(1)) for k in range(6, 22)]).T
        z = np.clip(f[core], -.05, .2).mean(0)
        k = int(z.argmax())
        if best is None or z[k] > best[0]:
            best = (float(z[k]), v, n, t[k + 6 + 2], e, f[:, max(k - 3, 0):k + 4].max(1), k + 6)      # the chunks have slid a little
    z, v, n, off, e, f, k = best
    on = f > .055
    ok = np.flatnonzero(on & (np.abs(s) < L / 2 + .7))
    if z < .05 or len(ok) < 20:
        return None
    a, b = ok[0], ok[-1]
    while b - a > 24 and on[a:a + 18].mean() < .6:                       # specks beyond its ends
        a += 1 + int(on[a + 1:].argmax())
    while b - a > 24 and on[b - 17:b + 1].mean() < .6:
        b -= 1 + int(on[:b][::-1].argmax())
    side = [np.median(e[a:b + 1, max(k - 6, 0):k - 2], 1), np.median(e[a:b + 1, k + 7:k + 11], 1)]
    pr = np.median(e[a:b + 1][on[a:b + 1]], 0)
    pr = pr - (np.median(pr[max(k - 6, 0):k - 2]) + np.median(pr[k + 7:k + 11])) / 2
    level = float(pr[k:k + 5].max())
    wide = float((pr[k - 3:k + 8] / max(level, 1e-3)).clip(0, 1).sum() * .1)
    skew = abs(float(np.median(side[0]) - np.median(side[1])))            # the same asphalt before and behind: no shade, no patch
    rough = max(float(np.percentile(q, 85) - np.percentile(q, 15)) for q in side)
    if level < .09 or level > .6 or min(np.median(q) for q in side) < DARK or not .33 < wide < (.78 if on[a:b + 1].mean() > .95 else .92) or skew > .45 * level or rough > max(1.1 * level, .12) or on[a:b + 1].mean() < .62 or (b - a) * .1 < 2.4:
        return None
    return m + n * off + v * (s[a] + s[b]) / 2, v, float(s[b] - s[a] + .1), float(on[a:b + 1].mean()), level, wide


def _pieces(axes, cv, length=1600):
    """(X, T, half) of the AI roads inside the canvas, 400 m at a time."""
    cuts = np.flatnonzero(np.r_[True, axes.road[1:] != axes.road[:-1], True])
    for a, b in itertools.pairwise(cuts):
        X = axes.X[a:b]
        inside = (X[:, 0] > cv.x0 - 5) & (X[:, 0] < cv.x1 + 5) & (X[:, 1] > cv.y0 - 5) & (X[:, 1] < cv.y1 + 5)
        ed = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
        for i, j in zip(ed[::2], ed[1::2]):
            if j - i >= 32:
                for m in range(i, j, length):
                    e = min(m + length + 40, j)
                    yield X[m:e], axes.T[a:b][m:e], axes.half[a:b][m:e]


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
    side = np.maximum(*[p.at(m[0] + d[0] * s + n[0] * t, m[1] + d[1] * s + n[1] * t) for t in (-w / 2 - .3, w / 2 + .3)])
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
    if (np.concatenate([p.at(m[0] + d[0] * o + n[0] * q, m[1] + d[1] * o + n[1] * q, p.k) for q in (.15 - w / 2 - .3, 0, w / 2 + .15)]) > .5).mean() > .15:
        return None                                                       # yellow, or beside the orange line of road works
    t = np.arange(-w / 2 - .35, w / 2 + .36, .05)
    pr = np.median([p.at(m[0] + d[0] * u + n[0] * t, m[1] + d[1] * u + n[1] * t) for u in np.linspace(-.35, .35, 9) * (s[j] - s[i])], 0)
    pr = pr - min(np.median(pr[:4]), np.median(pr[-4:]))
    return m, d, float(s[j] - s[i]), float((pr.clip(0) / max(level, 1e-3)).clip(0, 1).sum() * .05) - field.cv.blur(m[:1], m[1:]), r[0], level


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


def _side_by_side(a, b, far=3.6):
    """Bars (middle, direction, length, ...) that can be neighbours in one hatched area: parallel, a gap apart, facing each other."""
    v = b[0] - a[0]
    gap = abs(v[1] * a[1][0] - v[0] * a[1][1])
    return abs(a[1] @ b[1]) > .975 and .8 < gap < far and abs(v @ a[1]) < .5 * (a[2] + b[2]) + 1.2 * gap


def _arms(a, b):
    """The two bars are the arms of a chevron: they meet at one end."""
    if abs(a[1] @ b[1]) > .85 or abs(a[1] @ b[1]) < .1 or np.hypot(*(a[0] - b[0])) > (a[2] + b[2]) / 2 + 1:
        return False
    e = [[r[0] + g * r[1] * r[2] / 2 for g in (1, -1)] for r in (a, b)]
    return min(np.hypot(*(p - q)) for p in e[0] for q in e[1]) < .9


def _chevron_like(a, others, axes):
    """The bar a and one of the others point along the road where they meet: a chevron, not a stop line that turns a corner."""
    t = axes.T[axes.kd.query(a[0])[1]]
    for b in others:
        p, q = min(((a[0] + g * a[1] * a[2] / 2, b[0] + k * b[1] * b[2] / 2) for g in (1, -1) for k in (1, -1)), key=lambda e: np.hypot(*(e[0] - e[1])))
        v = 2 * (p + q) / 2 - a[0] - b[0]
        if abs(v @ t) > .8 * np.hypot(*v):
            return True
    return False


def bars(field, traces, axes, taken):
    """(stop lines, hatching bars): [corners (4, 2)] each. taken: places of other signs."""
    B, T = [], np.array(taken).reshape(-1, 2)
    ends = [q for g, (w, warm, red, top, thing) in traces if .33 < w < .8 and thing <= .5 and warm <= .1 and top >= .1 for q in _straight(g[:, :2])]
    ends += [(m - v * L / 2, m + v * L / 2) for m, v, L, *_ in segments(field) if .6 < L < 9]
    for a, b in ends:
        r = _bar(field, a, b)
        if r and .34 < r[3] < .78 and r[4] > .6 and r[2] > .75:
            B.append(r)
    B.sort(key=lambda r: -r[2])
    keep = []
    for r in B:
        if not any(abs((r[0] - q[0]) @ np.array([-q[1][1], q[1][0]])) < .4 and abs((r[0] - q[0]) @ q[1]) < (r[2] + q[2]) / 2 and abs(r[1] @ q[1]) > .9 for q in keep):
            keep.append(r)
    free = lambda m, d: not len(T) or np.hypot(*(T - m).T).min() > d
    keep = [r for r in keep if free(r[0], .8)]
    bars.debug = keep
    group, arm = [[] for _ in keep], [[] for _ in keep]
    if len(keep) > 1:
        for i, j in cKDTree(np.array([r[0] for r in keep])).query_pairs(6.0):
            if _side_by_side(keep[i], keep[j]):
                group[i].append(j)
                group[j].append(i)
            elif _arms(keep[i], keep[j]):
                arm[i].append(j)
                arm[j].append(i)
    hatch, stops, seen, used = [], [], set(), []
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
        if len(G) >= 3 or len(G) == 2 and max(keep[k][2] for k in G) < 5 and any(b in group[a] for a in arm[G[0]] for b in arm[G[1]]):
            H = _hatched(field, [keep[k] for k in G], axes, min(len(G), 3))
            hatch += H
            used += [keep[k] for k in G] if H else []
            if H:
                continue
        if len(G) > 1:
            i = max(G, key=lambda k: keep[k][2])                         # a good bar with something beside it
            if keep[i][2] < 4:
                continue
        m, d, L, w, sc, level = keep[i]
        if arm[i] and max(keep[k][2] for k in arm[i]) > .6 * L and max(keep[k][5] for k in arm[i]) > .7 * level and _chevron_like(keep[i], [keep[k] for k in arm[i]], axes):
            continue
        if 2.4 < L < 13 and sc > .77 and level > .15 and .4 < w < .72 and (_across(axes, m, d, L) or L > 4 and sc > .8 and not arm[i] and _clean(axes, m, d, L)) and free(m, 1.5) and _open_sides(field, m, d, L) and _chunks(field, m, d, L):
            stops.append((m, d, L))
    old = list(stops)
    for m, d, L, share, *_ in worn(field, axes):
        on = m + d * np.linspace(-.5, .5, 9)[:, None] * L
        if any(_side_by_side((m, d, L), u) or np.hypot(*(on - u[0]).T).min() < .8 for u in used) or \
                len(T) and sum(np.hypot(*(T - q).T).min() < .9 for q in on) > 2:
            continue
        same = [u for u in old if abs(u[1] @ d) > .95 and np.hypot(*(on - u[0]).T).min() < 1.2]
        if same:
            if L < max(u[2] for u in same) + 2:
                continue
            stops = [u for u in stops if not any(u is v for v in same)]
        elif share > .97:                                                # whole, and yet no good bar: something else
            continue
        stops.append((m, d, L))
    return [_rect(*r) for r in stops], hatch


def broad(field, axes, known):
    """The bars of hatched areas about BROAD wide: [corners (4, 2)]. known: shapes that have been read already."""
    B = []
    for m, v, L, *_ in segments(field, BROAD):
        r = _bar(field, m - v * L / 2, m + v * L / 2, BROAD) if .8 < L < 12 else None
        if r and .7 < r[3] < 1.25 and r[4] > .68 and r[2] > max(1.0, 1.15 * r[3]):
            B.append(r)
    keep = []
    for r in sorted(B, key=lambda r: -r[2]):
        if not any(abs((r[0] - q[0]) @ np.array([-q[1][1], q[1][0]])) < .8 and abs((r[0] - q[0]) @ q[1]) < (r[2] + q[2]) / 2 for q in keep):
            keep.append(r)
    if len(keep) < 3:
        return []
    group = [[] for _ in keep]
    for i, j in cKDTree(np.array([r[0] for r in keep])).query_pairs(8.0):
        if _side_by_side(keep[i], keep[j], 4.8) and max(keep[i][2], keep[j][2]) < 2.2 * min(keep[i][2], keep[j][2]):
            group[i].append(j)
            group[j].append(i)
    out, seen = [], set()
    for i in range(len(keep)):
        todo, G = [i], []
        while todo:
            k = todo.pop()
            if k not in seen:
                seen.add(k)
                G.append(keep[k])
                todo += group[k]
        if len(G) >= 3:
            out += _hatched(field, G, axes, 3, float(np.clip(np.median([r[3] for r in G]), .7, 1.1)))
    return [p for p in out if not any(_overlap(p, k) > .15 for k in known)]


def _hatched(field, G, axes, least, w=BAR):
    """The hatched area of the bars G, [corners (4, 2)]. A long one bends with its road and its bars turn and close up on the way: it is
    read in pieces."""
    if len(G) < 9:
        return _hatched_piece(field, G, axes, least, w)
    d = sum(r[1] * np.sign(r[1] @ G[0][1]) * r[2] for r in G)
    G = sorted(G, key=lambda r: (r[0] - G[0][0]) @ np.array([-d[1], d[0]]))
    n = max(len(G) // 6, 1)
    got = [p for q in np.array_split(np.arange(len(G)), n) for p in _hatched_piece(field, [G[k] for k in q], axes, least, w)]
    m = np.array([r[0] for r in G])
    got.sort(key=lambda p: np.hypot(*(m - p.mean(0)).T).min() > .4)       # a bar that was seen before one a piece put on beyond its end
    out = []
    for p in got:
        if not any(np.hypot(*(p.mean(0) - q.mean(0))) < .8 or _overlap(p, q) > .1 for q in out):
            out.append(p)
    return out


def _hatched_piece(field, G, axes, least, w=BAR):
    """The bars G of a hatched area set in order: one direction, even gaps, their ends on a smooth outline; [] if they are none."""
    d = sum(r[1] * np.sign(r[1] @ G[0][1]) * r[2] for r in G)
    d /= np.hypot(*d)
    n = np.array([-d[1], d[0]])
    o = G[0][0]
    G = sorted(G, key=lambda r: (r[0] - o) @ n)
    off = np.array([(r[0] - o) @ n for r in G])
    gap = np.diff(off)
    if (gap < .4).any():                                                 # two on the same row: the longer one
        G = [r for k, r in enumerate(G) if not any(abs(off[k] - off[q]) < .4 and (G[q][2], q) > (r[2], k) for q in range(len(G)))]
        off = np.array([(r[0] - o) @ n for r in G])
        gap = np.diff(off)
    if len(G) < least:
        return []
    mid = np.concatenate([(a[0] + b[0]) / 2 + d * np.linspace(-.2, .2, 5)[:, None] * min(a[2], b[2]) for a, b in itertools.pairwise(G)])
    open_, road = field.cv.quality(*mid.T)
    if (open_ & road).mean() < .7:                                       # asphalt between them
        return []
    i = axes.kd.query(np.array([r[0] for r in G]))[1]
    if np.median(np.abs(axes.T[i] @ d)) > .965:                          # lane lines beside each other
        return []
    if np.median(field.cv.sample(field.cv.lg, *mid.T)) / 45 < DARK and np.median([r[4] for r in G]) < .85:
        return []
    if np.median([r[2] for r in G]) < 1.7:                               # short ones only between two outlines (else a bus or bicycle sign)
        hit = []
        for r in G:
            p = Patch(field, *r[0], 3.0)
            for g in (1, -1):
                e = [r[0] + g * d * (r[2] / 2 - .1 + t) + n * u for t in (-.15, 0, .15) for u in (w / 2 + .3, -w / 2 - .3)]
                hit.append(p.at(*np.array(e).T).max() > .5 * r[5])
        if np.mean(hit) < .5:
            return []
    if len(gap) >= 2:
        pitch = np.median(gap)
        for _ in range(3):
            i = np.r_[0, np.cumsum(np.round(gap / pitch).clip(1))]
            c = np.polyfit(i, off, 1)
            pitch = c[0]
        miss = off - np.polyval(c, i)
        if np.abs(miss).max() > .3 * pitch or np.sqrt((miss ** 2).mean()) > .16 * pitch:
            return []
        off = np.where(np.abs(miss) < .2, np.polyval(c, i), off)
    ends = np.array([[(r[0] - o) @ d - r[2] / 2, (r[0] - o) @ d + r[2] / 2] for r in G])
    if len(G) >= 4:
        for k in (0, 1):
            f = np.polyval(np.polyfit(off, ends[:, k], 1 if len(G) < 6 else 2), off)
            ends[:, k] = np.where(np.abs(f - ends[:, k]) < .25, f, ends[:, k])
    if len(G) >= 3:
        off, ends = _go_on(field, o, d, n, off, ends, float(pitch), float(np.median([r[5] for r in G])), w)
    return [_rect(o + n * a + d * e.mean(), d, float(np.ptp(e)), w) for a, e in zip(off, ends)]


def _go_on(field, o, d, n, off, ends, pitch, level, wide=BAR):
    """The hatched area (bars at off along n, their ends along d) with the bars missing in it and those that go on beyond it."""
    off, ends = list(off), [np.array(e) for e in ends]

    def at(a, e):
        """(ends of the paint, how much of it is there, share in sight) of the bar expected at a."""
        L = np.ptp(e)
        s = np.arange(e.min() - .8, e.max() + .81, .1)
        P = o + n * a + d * s[:, None]
        p = Patch(field, *(o + n * a + d * e.mean()), L / 2 + pitch + 2.5)
        core = (s > e.min() + .1) & (s < e.max() - .1)
        best = None
        for t in np.arange(-.3, .31, .1):
            mid = np.mean([p.at(*(P + n * (t + w)).T) for w in (-.1, 0, .1)], 0)
            if best is None or mid[core].mean() > best[1][core].mean():
                best = (t, mid)
        t, mid = best
        side = np.mean([p.at(*(P[core] + n * (t + w)).T).mean() for w in (-wide / 2 - .3, wide / 2 + .3)])
        see, road = field.cv.quality(*P[core].T)
        on = mid > .5 * level
        i = j = int(np.abs(s - e.mean()).argmin())
        while i > 0 and on[max(i - 3, 0):i].any():
            i -= 1
        while j < len(s) - 1 and on[j + 1:j + 4].any():
            j += 1
        return a + t, np.array([s[i], s[j]]), float(on[core].mean()), float(mid[core].mean() - side) / level, float((see & road).mean()), road.mean() > .8
    k = 0
    while k < len(off) - 1:                                              # inside it: also what a car or a tree hides
        m = round((off[k + 1] - off[k]) / pitch)
        if m > 1 and m < 5:
            a, e = off[k] + (off[k + 1] - off[k]) / m, ends[k] + (ends[k + 1] - ends[k]) / m
            r = at(a, e)
            if r[2] > .6 and r[3] > .35 or r[4] < .5 and r[5]:
                off.insert(k + 1, a)
                ends.insert(k + 1, e)
        k += 1
    for side in (-1, 0):                                                 # beyond its ends, as long as there is paint
        for _ in range(40):
            q = ends[side], ends[-3 if side else 2]
            e = q[0] + ((q[0] - q[1]) / 2).clip(-.4, .4)
            if e[1] - e[0] < .5:
                break
            a, e1, on, strong, _, road = at(off[side] + (pitch if side else -pitch), e)
            if on < .7 or strong < .5 or not road or np.abs(e1 - e).max() > .7 or np.ptp(e1) < .5:
                break
            off.insert(len(off) if side else 0, a)
            ends.insert(len(ends) if side else 0, (e + e1) / 2)
    return off, ends


# ---------------------------------------------------------------------- chevrons and noses
def _chevron(half, left, right, w=BAR):
    """The tip at 0, the arms back along -u, half the angle between them, their lengths along the middle of the bar."""
    c, s = math.cos(half), math.sin(half)
    k = w / 2 / s                                                        # the middles meet k behind the outer tip
    P = [(k, 0)]
    for L, g in ((left, 1), (right, -1)):
        e = np.array([-c, s * g]) * L
        q = np.array([s, c * g]) * w / 2
        P += [tuple(e + q), tuple(e - q)] if g == 1 else [tuple(e - q), tuple(e + q)]
        if g == 1:
            P.append((-k, 0))
    return P


HALVES = [math.radians(a) for a in (24, 31, 38, 46, 54)]


def _vee(field, shapes, x, y, a, halves, least=.66):
    """(x, y, heading, half angle, left arm, right arm, level, score) of the chevron near the pose, or None."""
    p = Patch(field, x, y, 6.0)
    v, x, y, a, h = max((p.fit(shapes[o], x, y, a, (.1, .05)) + (o,) for o in halves), key=lambda q: q[0])
    e = p.shape(shapes[h], x, y, a)
    on = shapes[h].t > .8
    level = float(np.median(e[on]))
    if v < least or level < LEAST or np.percentile(e[on], 15) < .3 * level:
        return None
    arm = []
    for g in (1, -1):                                                    # each arm as far as the paint goes
        u = np.array([math.cos(a + g * (math.pi - h)), math.sin(a + g * (math.pi - h))])
        s = np.arange(.2, 6, .1)
        z = p.at(*(np.array([x, y]) + u * s[:, None]).T) > .5 * level
        off = np.flatnonzero(~z & ~np.r_[z[1:], False])
        arm.append(float(s[off[0]] if len(off) else 6))
        s = np.arange(.5, max(min(arm[-1], 1.6), .8), .1)                # both arms are bars: not a bar and the thin outline
        z = [np.median(p.at(*(np.array([x, y]) + u * s[:, None] + np.array([-u[1], u[0]]) * w).T)) for w in (-.15, 0, .15)]
        if min(z) < .5 * level:
            return None
    if min(arm) < .6 or max(arm) > 5.5:
        return None
    return x, y, a, h, *arm, level, v


def chevrons(field, axes, taken):
    """[(chevrons of one area [(x, y, heading, half angle, left arm, right arm)], level)]: two at least, one behind the other."""
    shapes = {h: Shape([_chevron(h, 1.3, 1.3)], margin=.25) for h in HALVES}
    bank, cand = [], []
    for h in HALVES[::2]:
        for a in (0, .25, -.25, .5, -.5, *(math.pi + b for b in (0, .25, -.25, .5, -.5))):
            q = Shape([place(_chevron(h, 1.3, 1.3), 0, 0, a)], margin=.3, blur=.1)
            w = cv2.resize(q.im[::-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
            bank.append((h, a, w.astype(np.float32), (-q.lo[0] / .2, (q.im.shape[0] * PX + q.lo[1]) / .2)))
    for X, T, hw in _pieces(axes, field.cv):
        r = _strips(field, X, T, float(hw.max()) + 3)
        if r is None or r[0].shape[1] < 25 or (r[0] > .1).sum() < 20:
            continue
        d, P, D, t = r
        for h, turn, w, tail in bank:
            if w.shape[0] >= d.shape[0] or w.shape[1] >= d.shape[1]:
                continue
            c = cv2.matchTemplate(d, w, cv2.TM_CCOEFF_NORMED)
            c[~np.isfinite(c)] = -1
            for y, x in zip(*np.nonzero((c > .64) & (c >= cv2.dilate(c, np.ones((5, 5)))))):
                k = int(np.clip(x + tail[0], 0, len(P) - 1))
                a = math.atan2(D[k, 1], D[k, 0])
                off, al = t[0] - (y + tail[1]) * .2, (x + tail[0] - k) * .2
                q = P[k] + D[k] * al + np.array([-D[k, 1], D[k, 0]]) * off
                cand.append((float(c[y, x]), q[0], q[1], a + turn, h))
    cand.sort(reverse=True)
    good, tried = [], np.zeros((0, 3))
    for v, x, y, a, h in cand:
        if len(tried) and ((np.hypot(tried[:, 0] - x, tried[:, 1] - y) < .5) & (np.cos(tried[:, 2] - a) > .8)).any():
            continue
        tried = np.vstack([tried, [x, y, a]])
        if len(taken) and np.hypot(*(taken - [x, y]).T).min() < 1.0:
            continue
        g = _vee(field, shapes, x, y, a, HALVES)
        if g:
            good.append(g)
    chevrons.debug = good
    groups, used = [], set()
    good.sort(key=lambda g: -g[7])
    keep = []
    for g in good:
        if all(math.hypot(g[0] - k[0], g[1] - k[1]) > .7 for k in keep):
            keep.append(g)
    for i in range(len(keep)):
        if i in used:
            continue
        G, todo = [], [i]
        while todo:
            k = todo.pop()
            if k in used:
                continue
            used.add(k)
            G.append(k)
            for j in range(len(keep)):
                q, z = keep[k], keep[j]
                if j in used or math.cos(q[2] - z[2]) < .93:
                    continue
                v = np.array([z[0] - q[0], z[1] - q[1]])
                u = np.array([math.cos(q[2]), math.sin(q[2])])
                if .8 < abs(v @ u) < 5 and abs(v[0] * u[1] - v[1] * u[0]) < .22 * abs(v @ u) + .25:
                    todo.append(j)
        M = np.array([(np.array(keep[a][:2]) + keep[b][:2]) / 2 for a, b in itertools.pairwise(sorted(G, key=lambda k: keep[k][0] * math.cos(keep[i][2]) + keep[k][1] * math.sin(keep[i][2])))])
        if len(M):                                                       # on the asphalt of a road, not of a yard
            see, road = field.cv.quality(*np.concatenate([M + w for w in ((0, 0), (.2, .2), (-.2, .2), (.2, -.2), (-.2, -.2))]).T)
            far, k = axes.kd.query(M)
            if (see & road).mean() < .6 or (far > axes.half[k] + 1.5).any():
                continue
        if len(G) >= 2 and np.mean([keep[k][7] for k in G]) > .72 and max(keep[k][7] for k in G) > .76:
            u = np.array([math.cos(keep[i][2]), math.sin(keep[i][2])])
            G = sorted((keep[k] for k in G), key=lambda q: q[0] * u[0] + q[1] * u[1])
            half = float(np.median([q[3] for q in G]))
            near = min(HALVES, key=lambda o: abs(o - half))
            for turn in (-1, 0):                                         # the worn ones and those partly under a car
                for _ in range(20):
                    e, b = (G[-1], G[-2]) if turn else (G[0], G[1])
                    q = _vee(field, shapes, 2 * e[0] - b[0], 2 * e[1] - b[1], e[2], [near], .5)
                    if not q or math.hypot(2 * e[0] - b[0] - q[0], 2 * e[1] - b[1] - q[1]) > .6 or math.cos(q[2] - e[2]) < .95:
                        break
                    G.insert(len(G) if turn else 0, q)
            at = np.array([q[:2] for q in G]).T
            if field.cv.blur(*at) and (len(G) < 3 or np.median(field.cv.sample(field.cv.lg, *at)) / 45 < DARK + .3):
                continue                                                 # specks of light under trees, in the 25 cm photo
            groups.append(([(*q[:3], half, *q[4:6]) for q in G], float(np.median([q[6] for q in G]))))
    return groups


def nose(field, G, level):
    """The filled wedge ahead of the first chevron of an area, where its outlines meet: polygon, or None. It gets narrower all the way."""
    x, y, a = G[-1][:3]
    c, h = np.array([x, y]), a
    step, rows, blank = .2, [], 0
    p = Patch(field, x + 8 * math.cos(a), y + 8 * math.sin(a), 12.0)
    t = np.arange(-1.6, 1.61, .1)
    for k in range(80):
        u = np.array([math.cos(h), math.sin(h)])
        c = c + u * step
        n = np.array([-u[1], u[0]])
        on = p.at(*(c + n * t[:, None]).T) > .5 * level
        if not on[np.abs(t) < .45].any():
            blank += 1
            if rows and blank > 2:
                if len(rows) > 9 or k > 25:
                    break
                rows, h = [], a                                          # that was the tip of the chevron itself
            if not rows and k > 14:
                return None
            continue
        i = int(np.where(on, -np.abs(t), -9).argmax())
        lo = hi = i
        while lo > 0 and on[lo - 1]:
            lo -= 1
        while hi < len(t) - 1 and on[hi + 1]:
            hi += 1
        w = (hi - lo + 1) * .1
        if not rows and (w < .45 or w > 2.2):                            # the outlines have not met yet
            if k > 25:
                return None
            continue
        blank = 0
        o = (t[lo] + t[hi]) / 2
        rows.append((c + n * o, n, w))
        c = c + n * o * .3
        if len(rows) > 6:
            v = rows[-1][0] - rows[-7][0]
            h = math.atan2(v[1], v[0])
        if w < .2 and len(rows) > 5:
            break
    if rows:
        rows = rows[int(np.argmax([r[2] for r in rows])):]               # before it the outlines run together
    if len(rows) < 10:
        return None
    s = np.arange(len(rows)) * step
    w = np.array([r[2] for r in rows])
    f = np.polyfit(s, w, 1)
    if f[0] > -.02 or np.abs(np.polyval(f, s) - w).max() > .35 or w[-3:].mean() > .5 * w[:3].mean() + .05 or w.max() > 2.2:
        return None
    C = np.array([r[0] for r in rows])
    C = np.column_stack([np.polyval(np.polyfit(s, C[:, i], 2), s) for i in (0, 1)])
    D = np.gradient(C, axis=0)
    N = np.column_stack([-D[:, 1], D[:, 0]]) / np.hypot(*D.T)[:, None]
    W = np.polyval(f, s).clip(.12, None)[:, None] / 2
    k = np.unique(np.linspace(0, len(s) - 1, 6).astype(int))
    return np.concatenate([(C + N * W)[k], (C - N * W)[k][::-1]])


# ---------------------------------------------------------------------- filled areas
SUN = (222, 234.5, 10.5, 238.5, 247.5)  # canvas steps: asphalt around filled paint from, to, its spread, the paint from, to
THICK = (.21, .95)                   # m, half the width of a filled area where it is widest: more than a line, less than a car


def filled(field, axes, known):
    """[polygon] of the filled white areas that no other sign explains: the tips of islands and hatched areas, chevrons that run
    together, the wide bars at the edge of a roundabout. known: polygons of the signs found."""
    out, ball = [], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    boxes = np.array([[*q.min(0), *q.max(0)] for q in known]).reshape(-1, 4)
    for c, r, m, p in windows(field.cv, 30.0, 8.0):
        a, q, col = field.window(c - p, r - p, c + m + p, r + m + p)
        d = wide(a)
        x0, y1 = field.cv.x0 + (c - p) * PX, field.cv.y1 - (r - p) * PX
        pix = lambda P: np.round((np.asarray(P) - [x0, y1]) * [1 / PX, -1 / PX] * 16 - 8).astype(np.int32)
        on = ((d > .13) & (col == 0) & (q > 127)).astype(np.uint8)
        if on.sum() < 60:
            continue
        taken = np.zeros_like(on)
        n = len(on) * PX
        for k in np.flatnonzero((boxes[:, 0] < x0 + n) & (boxes[:, 2] > x0) & (boxes[:, 1] < y1) & (boxes[:, 3] > y1 - n)):
            cv2.fillPoly(taken, [pix(known[k])], 1, cv2.LINE_8, 4)
        taken = cv2.dilate(taken, ball)
        core = cv2.morphologyEx(on, cv2.MORPH_OPEN, ball) & ~taken
        core = cv2.morphologyEx(core, cv2.MORPH_OPEN, ball[1:4, 1:4])
        num, lab, st, mid = cv2.connectedComponentsWithStats(core, connectivity=4)
        _, whole = cv2.connectedComponents(on, connectivity=8)
        for k in range(1, num):
            u, v, w, h, area = st[k]
            if area < 50 or area > 1500 or not (p <= mid[k][0] < p + m and p <= mid[k][1] < p + m):
                continue
            s = np.s_[max(v - 12, 0):v + h + 12, max(u - 12, 0):u + w + 12]
            one = (lab[s] == k).astype(np.uint8)
            P = _outline(one, d[s], q[s], on[s], field.cv.blur([x0 + mid[k][0] * PX], [y1 - mid[k][1] * PX]))
            if P is not None:
                P = np.column_stack([x0 + (P[:, 0] + s[1].start) * PX, y1 - (P[:, 1] + s[0].start) * PX])
                t = _tied(lab == k, whole, on, d)
                out.append((P, *_paint(P, *t)))
    out = [o for o in out if (o[1] or o[2]) and _on_asphalt(field, o[0])]
    # an area without any other sign around is a bright patch of a yard, and the pieces of one sign vouch for each other
    apart = lambda P, Q: np.hypot(*(P[:, None] - Q[None]).reshape(-1, 2).T).min()
    good = [P for P, ok, maybe in out if ok and any(apart(P, np.asarray(Q)) < 19 for Q in known)]
    for P, ok, maybe in out:
        if maybe and any(0 < apart(P, Q) < .8 for Q in good):
            good.append(P)
    return good


def _on_asphalt(field, P):
    """The ground around the area is plain asphalt in the sun and the area is as bright as paint on it: not the edge of a shadow, a car,
    a roof seen between trees, a lamp base."""
    m = P.mean(0)
    n = int((np.ptp(P, axis=0).max() / 2 + 2) / PX)
    x, y = int((m[0] - field.cv.x0) / PX), int((field.cv.y1 - m[1]) / PX)
    a, q, col = field.window(x - n, y - n, x + n, y + n)
    k = np.zeros(q.shape, np.uint8)
    cv2.fillPoly(k, [np.round((P - m) * [1 / PX, -1 / PX] + n).astype(np.int32)], 1)
    ring = (cv2.dilate(k, np.ones((25, 25), np.uint8)) > 0) & (cv2.dilate(k, np.ones((7, 7), np.uint8)) == 0)
    thing = (q & 127) == 0
    ground = a[ring & (q > 127) & ~thing]
    if len(ground) < 40 or thing[ring].mean() > .24 or (col[ring] == 2).mean() > .04:
        return False
    lo, mid, hi = np.percentile(ground, (25, 50, 75))
    _, (w, h), _ = cv2.minAreaRect(P.astype(np.float32))
    full = cv2.contourArea(P.astype(np.float32)) / max(cv2.contourArea(cv2.convexHull(P.astype(np.float32))), .1)
    if full > .93 and max(w, h) < 1.5 * min(w, h):
        return False
    far = (cv2.dilate(k, np.ones((61, 61), np.uint8)) > 0) & (cv2.dilate(k, np.ones((9, 9), np.uint8)) == 0)
    if (q[k > 0] > 127).mean() < .95 or (a[far] > mid + 6).mean() > .24:  # over the kerb; a part of something bright and big
        return False
    return SUN[0] < mid < SUN[1] and hi - lo <= SUN[2] and SUN[3] < np.median(a[k > 0]) < SUN[4]


class _Wide(Field):
    """The field seen with `wide`."""
    def contrast(self, x, y, half):
        _, q, k, c0, r0, a = super().contrast(x, y, half + 3)
        d = wide(a)
        return d, q, k, c0, r0, a


def _overlap(P, Q):
    """Shared area over the area of both."""
    o = np.minimum(P.min(0), Q.min(0)) - .1
    im = [cv2.fillPoly(np.zeros((160, 160), np.uint8), [np.round((K - o) * 20).astype(np.int32)], 1) for K in (P, Q)]
    return (im[0] & im[1]).sum() / max((im[0] | im[1]).sum(), 1)


def _in_rows(field, N, known):
    """The filled areas N with the chevrons and the bars among them drawn as such, and their rows gone on with, step by step, as long as
    the next one is there: [polygon]."""
    f, out, vee, bar = _Wide(field.cv), [], [], []
    shapes = {h: Shape([_chevron(h, 1.0, 1.0)], margin=.25) for h in HALVES}
    for P in N:
        (_, (w, h), _), hull = cv2.minAreaRect(P.astype(np.float32)), cv2.contourArea(cv2.convexHull(P.astype(np.float32)))
        full = cv2.contourArea(P.astype(np.float32)) / hull
        if full < .93 and max(w, h) < 4.2:
            m = P.mean(0)
            q = []
            for a in np.arange(0, 2 * math.pi, math.pi / 8):
                p = Patch(f, *m, 4.0)
                b = max(((p.like(shapes[o], m[0] + .5 * math.cos(a), m[1] + .5 * math.sin(a), a), o) for o in HALVES[::2]))
                q.append((b[0], a))
            for _, a in sorted(q, reverse=True)[:4]:
                g = _vee(f, shapes, m[0] + .5 * math.cos(a), m[1] + .5 * math.sin(a), a, HALVES, .7)
                if g and _overlap(place(_chevron(*g[3:6]), *g[:3]), P) > .655:
                    vee.append(g)
                    break
            else:
                out.append(P)
        elif full >= .93 and 1.8 * min(w, h) < max(w, h) < 4.5 and .45 < min(w, h) < .9 and not _wedge(P):
            C = P - P.mean(0)
            v = np.linalg.svd(C)[2][0]
            g = _bar(f, P.mean(0) + v * (C @ v).min(), P.mean(0) + v * (C @ v).max())
            if g and g[4] > .55 and .3 < g[3] < .9:
                bar.append((*g, P))
            else:
                out.append(P)
        else:
            out.append(P)
    beside = lambda a, b: abs(a[1] @ b[1]) > .93 and 1 < abs((b[0] - a[0]) @ [-a[1][1], a[1][0]]) < 3.5 and abs((b[0] - a[0]) @ a[1]) < 1.6   # also a fan
    alone = [b for b in bar if not any(b is not o and beside(b, o) for o in bar)]
    out += [b[6] for b in alone]
    bar = [b[:6] for b in bar if not any(b is o for o in alone)]
    spots = [np.asarray(k).mean(0) for k in known]
    free = lambda x, y, r=.9: all(math.hypot(x - k[0], y - k[1]) > r for k in spots)
    for g in list(vee):                                                  # chevrons: the pitch is not known from one
        for sign in (1, -1):
            e, step = g, None
            for _ in range(12):
                u = np.array([math.cos(e[2]), math.sin(e[2])]) * sign
                got = None
                for t in ([step] if step else np.arange(1.6, 3.7, .3)):
                    q = _vee(f, shapes, e[0] + u[0] * t, e[1] + u[1] * t, e[2], HALVES, .68)
                    if q and math.cos(q[2] - e[2]) > .93 and abs(math.hypot(q[0] - e[0], q[1] - e[1]) - t) < .7 and (got is None or q[7] > got[7]):
                        got = q
                if not got or not free(*got[:2]) or any(math.hypot(got[0] - o[0], got[1] - o[1]) < .9 for o in vee) or \
                        abs((got[0] - e[0]) * u[1] - (got[1] - e[1]) * u[0]) > .7 or min(got[4:6]) < .5 * max(got[4:6]) or \
                        any(np.hypot(*(P - got[:2]).T).min() < .8 for P in out) or not _on_asphalt(field, place(_chevron(*got[3:6]), *got[:3])):
                    break
                step = math.hypot(got[0] - e[0], got[1] - e[1])
                e = got
                vee.append(got)
    bar.sort(key=lambda b: b[0][0])
    for i, j in itertools.permutations(range(len(bar)), 2):              # bars: from two of them on
        a, b = bar[i], bar[j]
        if not beside(a, b):
            continue
        for _ in range(20):
            turn = math.asin(float(np.clip(a[1][0] * b[1][1] - a[1][1] * b[1][0], -1, 1)))
            turn = math.atan(math.tan(turn)) if a[1] @ b[1] > 0 else -turn
            c, s = math.cos(turn), math.sin(turn)
            v = b[0] - a[0]
            m, d = b[0] + np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]]), np.array([c * b[1][0] - s * b[1][1], s * b[1][0] + c * b[1][1]])
            g = _bar(f, m - d * b[2] / 2, m + d * b[2] / 2) or _bar(f, m - d * b[2] / 2, m + d * b[2] / 2, .65)
            if not g or g[4] < .5 or not .3 < g[3] < .95 or np.hypot(*(g[0] - m)) > .7 or not .4 < g[2] / b[2] < 2 or not free(*g[0], .7) or \
                    any(np.hypot(*(g[0] - o[0])) < .7 for o in bar):
                break
            bar.append(g)
            a, b = b, g
    return out + [place(_chevron(*q[3:6]), *q[:3]) for q in vee] + [_rect(b[0], b[1], b[2], min(max(b[3], .4), .8)) for b in bar]


def _paint(P, tied, level, line, dark):
    """(it is paint, it may be if other paint is beside it): a filled area has the brightness of the lines and lines go out from it,
    or it is a wedge on open asphalt. A car has neither, but a shadow."""
    half = cv2.minAreaRect(P.astype(np.float32))[1]
    bright = level > .21 and level > .72 * min(line, .4)
    if not bright:
        return False, False
    if tied > (10 if dark < .2 else 15) and dark < .28 and (min(half) < 1.6 or tied > 18):
        return True, True
    return dark < .05 and _wedge(P), dark < .12


def _wedge(P):
    """The polygon runs out to a point: its width falls evenly along it."""
    v = np.linalg.svd(P - P.mean(0))[2][0]
    im = np.zeros((160, 400), np.uint8)
    q = P - P.mean(0)
    uv = np.column_stack([q @ v, q @ [-v[1], v[0]]])
    if np.ptp(uv[:, 0]) < 1.8 or np.ptp(uv[:, 0]) > 19:
        return False
    cv2.fillPoly(im, [np.round(uv * 20 + [200, 80]).astype(np.int32)], 1)
    w = im.sum(0) / 20
    w = w[np.flatnonzero(w)[0]:np.flatnonzero(w)[-1] + 1]
    n = len(w) // 4
    a, b = float(w[:n].mean()), float(w[-n:].mean())
    x = np.linspace(-1, 1, len(w))
    f = np.polyfit(x, w, 1)
    return min(a, b) < .62 * max(a, b) and np.abs(np.polyval(f, x) - w)[n // 2:-n // 2].max() < .4


def _tied(one, whole, on, d):
    """(m of thin line that goes on from the filled area, brightness against that line, share of dark ground beside it)."""
    k = np.bincount(whole[one]).argmax()
    fat = cv2.dilate(one.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    thin = (whole == k) & ~fat
    near = cv2.dilate(one.astype(np.uint8), np.ones((61, 61), np.uint8)) > 0
    thin &= near & (cv2.distanceTransform(on, cv2.DIST_L2, 3) < 2.6)
    ring = fat & ~(cv2.dilate(one.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) | cv2.dilate(fat.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    lines = near & (on > 0) & ~fat & (cv2.distanceTransform(on, cv2.DIST_L2, 3) >= 1)
    lev = np.percentile(d[lines], 75) if lines.sum() > 40 else 9
    return thin.sum() * PX * PX / .15, float(np.median(d[one])), float(lev), float((d[ring & ~one] < -.09).mean())


def _outline(one, d, q, on, blur=0.0):
    """The clean outline (pixels) of the filled area `one`, or None if it is no paint."""
    big = cv2.resize(one * 255, None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR)
    big = (cv2.GaussianBlur(big, (0, 0), 3) > 127).astype(np.uint8)
    half = float(cv2.distanceTransform(big, cv2.DIST_L2, 5).max()) / 4 * PX
    if not THICK[0] < half - blur / 2 < THICK[1]:
        return None
    C, _ = cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    C = max(C, key=cv2.contourArea)
    P = cv2.approxPolyDP(C, .13 / PX * 4, True)
    area = cv2.contourArea(P)
    if len(P) < 3 or area < 50 * 16 or not .85 < area / max(big.sum(), 1) < 1.15:
        return None
    (_, _), (w, h), _ = cv2.minAreaRect(P)
    if max(w, h) / 4 * PX < 1.2:
        return None
    level = float(np.median(d[one > 0]))
    ring = (cv2.dilate(one, np.ones((9, 9), np.uint8)) > 0) & (cv2.dilate(one, np.ones((5, 5), np.uint8)) == 0) & (on == 0)
    if level < .16 or float(np.std(d[one > 0])) > .35 * level or ring.sum() < 30 or np.median(d[ring]) > .3 * level or (q[ring] > 127).mean() < .6:
        return None
    if len(P) > 6 + area / 16 * PX * PX * 2.5:                              # ragged: worn paint, a stain
        return None
    return (P[:, 0].astype(float) + .5) / 4


# ----------------------------------------------------------------------
def sane(polys, lines, axes):
    """The polys without what the lines of the same place show to be something else: a sign gantry over a motorway (the lines run on
    under it) or a line along the road read as a stop line, a piece of an edge line read as a filled area."""
    D = []
    for r in lines:
        P = np.asarray(r["p"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.arange(0, L[-1], .25)
        if r["k"] == "solid" and len(s) > 20:
            Q = np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)])
            on = np.any([(s >= a) & (s <= b) for a, b in r["on"]], 0)
            D.append(np.column_stack([Q, np.gradient(Q, axis=0) / .25, np.full(len(s), len(D)), on]))
    D = np.concatenate(D) if D else np.zeros((0, 6))
    kd = cKDTree(D[:, :2]) if len(D) else None
    out = []
    for p in polys:
        P = np.asarray(p["p"], float)
        if p["t"] == "arrow" and kd is not None:             # between two lines no lane fits between: a bar of the hatching there
            m, d = P.mean(0), np.linalg.svd(P - P.mean(0), full_matrices=False)[2][0]
            q = D[kd.query_ball_point(m, 3)]
            q = q[(np.abs((q[:, :2] - m) @ d) < 1) & (q[:, 5] > 0) & (np.abs(q[:, 2:4] @ d) > .8)]
            v = (q[:, :2] - m) @ np.array([-d[1], d[0]])
            v = v[np.abs(v) > .45]                           # its own shaft can be read as a line
            if (v > 0).any() and (v <= 0).any() and v[v > 0].min() - v[v <= 0].max() < 2.2:
                continue
        if p["t"] in ("stop", "nose", "hatch"):
            m, (w, h), _ = cv2.minAreaRect((P - P.mean(0)).astype(np.float32))
            m, d, L = P.mean(0) + m, np.linalg.svd(P - P.mean(0), full_matrices=False)[2][0], max(w, h)
            if p["t"] == "stop":
                near = axes.kd.query_ball_point(m, max(L / 2, 6) + 6)
                if near and np.abs(axes.T[near] @ d).min() > .75:
                    continue
            if kd is not None:
                n = np.array([-d[1], d[0]])
                q = D[kd.query_ball_point(m, L / 2 + 5)]
                u, v, turn = (q[:, :2] - m) @ d, (q[:, :2] - m) @ n, np.abs(q[:, 2:4] @ d)
                if L > 2.5:
                    in_ = (np.abs(u) < L / 2 - .6) & (turn < .5) & (q[:, 5] > 0)
                    through = [k for k in np.unique(q[in_, 4]) if ((q[:, 4] == k) & in_ & (v > 1.5)).any() and ((q[:, 4] == k) & in_ & (v < -1.5)).any()]
                    if len(through) > 1:
                        continue
                if min(w, h) < .75 and L > 1.2:
                    in_ = (np.abs(u) < L / 2) & (np.abs(v) < .35) & (turn > .97) & (q[:, 5] > 0)
                    if in_.sum() * .25 > .6 * L:
                        continue
        out.append(p)
    return out


KINDS = ["arrow", "row", "triangle", "stop", "hatch", "nose"]
AREA, ROUND = 500.0, 25.0            # m: the canvas is read in squares of AREA, with ROUND of what lies about them


class _View:
    """A square of the canvas and the axes in it, with the same names as the whole ones."""
    def __init__(self, cv, axes, c0, r0, c1, r1):
        self.x0, self.y1 = cv.x0 + c0 * PX, cv.y1 - r0 * PX
        self.w, self.h = c1 - c0, r1 - r0
        self.x1, self.y0 = self.x0 + self.w * PX, self.y1 - self.h * PX
        t = np.s_[r0:r1, c0:c1]
        self.lg, self.q = np.array(cv.lg[t]), np.array(cv.q[t])
        color = getattr(cv, "color", None)
        self.color = None if color is None else np.array(color[t])
        self.soft = np.array(cv.soft[r0 // 10:r1 // 10 + 1, c0 // 10:c1 // 10 + 1]) if hasattr(cv, "soft") else np.zeros((1, 1), np.uint8)
        on = ((axes.X > [self.x0 - 10, self.y0 - 10]) & (axes.X < [self.x1 + 10, self.y1 + 10])).all(1)
        # a road that leaves the square and comes back counts as two
        run = np.flatnonzero(on)
        self.X, self.T, self.half = axes.X[on], axes.T[on], axes.half[on]
        self.road = np.r_[0, np.cumsum((np.diff(run) > 1) | (np.diff(axes.road[on]) != 0))] if len(run) else run
        self.name = axes.road[on]
        self.kd = cKDTree(self.X) if len(run) else None

    quality, sample, blur = lp.Canvas.quality, lp.Canvas.sample, lp.Canvas.blur


_G = {}


def _area(a):
    """What lies in the square a: [(kind of sign, data, middle)]."""
    c, r = a
    cv, axes, traces, at = _G["now"]
    n, p = int(AREA / PX), int(ROUND / PX)
    if not (cv.q[r:r + n:8, c:c + n:8] > 127).any():
        return []
    v = _View(cv, axes, max(c - p, 0), max(r - p, 0), min(c + n + p, cv.w), min(r + n + p, cv.h))
    if v.kd is None:
        return []
    near = ((at > [v.x0, v.y0]) & (at < [v.x1, v.y1])).all(1)
    out = _read(v, [traces[k] for k in np.flatnonzero(near)], v)
    x0, y1 = cv.x0 + c * PX, cv.y1 - r * PX
    return [o for o in out if x0 <= o[2][0] < x0 + AREA and y1 - AREA < o[2][1] <= y1]


def _read(canvas, traces, axes):
    f = Field(canvas)
    A = arrows(f, axes)
    rows = teeth(f, axes)
    tri = triangles(f, axes, rows)
    taken = [np.array([a[2] + u * math.cos(a[4]), a[3] + u * math.sin(a[4])]) for a in A for u in (1, 3, 5, 6)] + \
        [np.array([t[0] + u * math.cos(t[2]), t[1] + u * math.sin(t[2])]) for t in tri for u in (1, 2, 3.4)] + [c for r in rows for c in r[0]]
    V = chevrons(f, axes, np.array(taken).reshape(-1, 2))
    vee = [place(_chevron(*q[3:]), *q[:3]) for G, _ in V for q in G]
    noses = [q for q in (nose(f, G, level) for G, level in V) if q is not None]
    taken += [q for P in vee for q in (P[0], (P[1] + P[2]) / 2, (P[4] + P[5]) / 2)]
    stops, hatch = bars(f, traces, axes, taken)
    hatch += vee + noses
    hatch += broad(f, axes, hatch + [np.asarray(p) for p in stops] + [place(np.asarray(ARROWS[a[0]]) * a[1], *a[2:5]) for a in A])
    stops = [p for p in stops if all(np.hypot(*(p.mean(0) - t[:2])) > 5.5 for t in tri)]      # who gives way has no stop line
    stops = [p for p in stops if all(np.hypot(*(r[0] - (p[i] + p[j]) / 2).T).min() > 1.5 for r in rows for i, j in ((0, 3), (1, 2)))]      # nor goes a row of teeth on as one
    known = [place(np.asarray(ARROWS[a[0]]) * a[1], *a[2:5]) for a in A] + [np.asarray(t) for w in rows for t in tooth_polys(w)] + \
        [place(np.asarray(h) * t[3], *t[:3]) for t in tri for h in GIVE] + [np.asarray(p) for p in stops + hatch]
    N = _in_rows(f, filled(f, axes, known), known)
    return [("nose", p, p.mean(0)) for p in N] + [("arrow", a, a[2:4]) for a in A] + [("row", r, r[0].mean(0)) for r in rows] + [("triangle", t, t[:2]) for t in tri] + \
        [("stop", p, p.mean(0)) for p in stops] + [("hatch", p, p.mean(0)) for p in hatch]


def symbols(canvas, traces, lines, axes, procs=1):
    """The "polys" of the data file: [{"c", "t", "p"}]. procs: how many squares are read at the same time."""
    n = int(AREA / PX)
    todo = [(c, r) for r in range(0, canvas.h, n) for c in range(0, canvas.w, n)]
    _G["now"] = canvas, axes, traces, np.array([t[0][len(t[0]) // 2][:2] for t in traces]).reshape(-1, 2)
    if procs > 1 and len(todo) > 1:
        with get_context("fork").Pool(procs) as pool:
            found = pool.map(_area, todo, chunksize=1)
    else:
        found = [_area(a) for a in todo]
    _G.clear()
    out, was = [], []
    add = lambda t, P, c="w": out.append({"c": c, "t": t, "p": [[round(float(x), 2), round(float(y), 2)] for x, y in P]})
    for t, s, m in sorted(itertools.chain(*found), key=lambda o: KINDS.index(o[0])):
        if any(t == o and math.hypot(m[0] - p[0], m[1] - p[1]) < .4 for o, p in was[-400:]):      # seen from two squares
            continue
        was.append((t, m))
        if t == "arrow":
            kind, sc, x, y, a, _, yellow = s
            add(t, place(np.asarray(ARROWS[kind]) * sc, x, y, a), "y" if yellow else "w")
        elif t == "row":
            for q in tooth_polys(s):
                add("tooth", q)
        elif t == "triangle":
            for h in GIVE:
                add(t, place(np.asarray(h) * s[3], *s[:3]))
        else:
            add(t, s)
    symbols.debug = {k: [o[1] for o in itertools.chain(*found) if o[0] == k] for k in KINDS}
    return out
