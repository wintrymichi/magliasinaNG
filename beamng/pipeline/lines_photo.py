"""The white and yellow lines, arrows and bars on the roads as the 10 cm aerial photo shows them (2026-12-30): the measuring half;
lines_orto.py lays them. (work in progress)"""
import math
import numpy as np
import cv2
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

PX = 0.1               # m a pixel of the photo
TURNS = 32             # directions of the line filter
RIM = 15               # px, half the filter
FLANK = 4.2            # px from the middle of a line to the asphalt beside it
HI, LO = 0.085, 0.045    # contrast (log of the brightness) where a trace may begin, and where it may go on
GREY = 0.55            # both sides of a line must be asphalt


def _kernels(along):
    y, x = np.mgrid[-RIM:RIM + 1, -RIM:RIM + 1].astype(np.float32)
    out = []
    for k in range(TURNS):
        a = math.pi * k / TURNS
        u, v = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        w = np.exp(-.5 * (u / (along / 2.8)) ** 2)
        q = [w * np.exp(-.5 * ((v - c) / s) ** 2) for c, s in ((0, .6), (-FLANK, .9), (FLANK, .9))]
        out.append([(p / p.sum()).astype(np.float32) for p in q])
    return out


KERNELS = _kernels(16.)


class Photo:
    """What the measuring needs of a window of the photo (BGR, row 0 = north)."""
    def __init__(self, im):
        f = im.astype(np.float32)
        b, g, r = f[..., 0], f[..., 1], f[..., 2]
        self.L = L = f.mean(-1) + 6
        self.lg = np.log(L)
        self.sat = (f.max(-1) - f.min(-1)) / L
        self.grey = (np.clip(1 - (self.sat - .16) / .10, 0, 1) * np.clip(1 - (g - np.maximum(r, b) - 2) / 6, 0, 1)).astype(np.float32)
        self.warm = (np.minimum(r, g) - b) / L                 # yellow and orange paint
        self.red = (r - g) / L                                 # orange
        # the asphalt round a place: median over 5 m
        q = cv2.resize(self.lg, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
        q = cv2.medianBlur((q * 40).clip(0, 255).astype(np.uint8), 13).astype(np.float32) / 40
        self.bg = cv2.resize(q, (L.shape[1], L.shape[0]), interpolation=cv2.INTER_LINEAR)
        # cars, islands, trees: neither asphalt nor as thin as paint
        plain = (self.grey > .4) & (np.abs(cv2.blur(self.lg, (3, 3)) - self.bg) < .22)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (8, 8))
        self.thing = cv2.morphologyEx((~plain).astype(np.uint8), cv2.MORPH_OPEN, k) > 0


HARD = 0.55            # log: asphalt so much darker than the road round it lies in deep shade
WORKS = 25             # orange pixels within 12 m: road works, their lines are not the road's


def fuse(P, O, road):
    """P, the latest photo, with what the flight before it (O) shows where P sees no asphalt: under cars, in deep shade, and round
    road works, whose orange lines had covered the ones of the road."""
    def orange(Q):
        m = (Q.warm > .2) & (Q.red > .16) & road
        return cv2.boxFilter(m.astype(np.float32), -1, (241, 241), normalize=False)
    if not road.any():
        return P
    ref, was = (float(np.median(Q.lg[road])) for Q in (P, O))
    dark = lambda Q, m: cv2.blur(Q.lg, (7, 7)) < m - HARD
    k = np.ones((7, 7), np.uint8)
    hidden = cv2.dilate((P.thing | (cv2.blur(P.grey, (9, 9)) < .4) | dark(P, ref)).astype(np.uint8), k) > 0
    seen = ~(cv2.dilate((O.thing | (cv2.blur(O.grey, (9, 9)) < .4)).astype(np.uint8), k) > 0) & ~dark(O, was)
    a, b = orange(P), orange(O)
    use = ((hidden & seen) | ((a > WORKS) & (b < a / 3))) & (O.L > 8)
    for name in ("sat", "grey", "warm", "red", "thing"):
        setattr(P, name, np.where(use, getattr(O, name), getattr(P, name)))
    P.lg = np.where(use, O.lg + ref - was, P.lg).astype(np.float32)
    P.bg = np.where(use, O.bg + ref - was, P.bg).astype(np.float32)
    P.L = np.exp(P.lg)
    P.old = use
    return P


def ridges(P, where):
    """(contrast, direction index) of the best line through every pixel; -1 where its sides are not asphalt."""
    best, ang = np.full(P.L.shape, -9, np.float32), np.zeros(P.L.shape, np.int16)
    qual = np.zeros(P.L.shape, np.float32)
    for k, (c, l, r) in enumerate(KERNELS):
        a, b = cv2.filter2D(P.lg, -1, l), cv2.filter2D(P.lg, -1, r)
        d = cv2.filter2D(P.lg, -1, c) - np.maximum(a, b) - .35 * np.abs(a - b)
        u = d > best
        best[u], ang[u] = d[u], k
        qual[u] = np.minimum(cv2.filter2D(P.grey, -1, l), cv2.filter2D(P.grey, -1, r))[u]
    return np.where(where & (qual > GREY), best, -1), ang


def traces(b, ang):
    """[(n, 3) x, y (px), contrast] along the crests of b."""
    H, W = b.shape
    Y, X = np.mgrid[:H, :W].astype(np.float32)
    A = np.pi * ang / TURNS
    nx, ny = np.sin(A).astype(np.float32), np.cos(A).astype(np.float32)
    p, m = cv2.remap(b, X + nx, Y + ny, 1), cv2.remap(b, X - nx, Y - ny, 1)
    off = (.5 * (m - p) / np.minimum(m - 2 * b + p, -1e-6)).clip(-.75, .75)
    ok = (b >= p) & (b >= m) & (b > 0)
    px, py = X + off * nx, Y + off * ny
    cand, used, out = ok & (b > LO), np.zeros(b.shape, bool), []
    sy, sx = np.nonzero(ok & (b > HI))
    for y, x in (lambda o: zip(sy[o].tolist(), sx[o].tolist()))(np.argsort(-b[sy, sx])):
        if used[y, x]:
            continue
        side = []
        for sg in (1, -1):
            q, c = [], np.array([px[y, x], py[y, x]], float)
            d, miss = np.array([math.cos(A[y, x]), -math.sin(A[y, x])]) * sg, 0
            while len(q) < 3000:
                t = c + 2 * d
                ix, iy = int(round(t[0])), int(round(t[1]))
                if not (1 <= ix < W - 1 and 1 <= iy < H - 1):
                    break
                got, bs = None, 1e9
                for j in (iy - 1, iy, iy + 1):
                    for i in (ix - 1, ix, ix + 1):
                        if not cand[j, i]:
                            continue
                        e = np.array([math.cos(A[j, i]), -math.sin(A[j, i])])
                        cs = e @ d
                        r = (px[j, i] - c[0], py[j, i] - c[1])
                        if abs(cs) < .94 or r[0] * d[0] + r[1] * d[1] < .8:
                            continue
                        s = abs(r[0] * d[1] - r[1] * d[0]) + 2 * (1 - abs(cs)) - .5 * b[j, i]
                        if s < bs:
                            got, bs = (j, i, e * np.sign(cs)), s
                if got is None:
                    miss += 1
                    if miss > 1:
                        break
                    c = t
                    continue
                j, i, e = got
                if used[j, i]:
                    break
                miss, c = 0, np.array([px[j, i], py[j, i]], float)
                d = d * .6 + e * .4
                d /= np.hypot(*d)
                q.append((c[0], c[1], b[j, i]))
            side.append(q)
        T = np.array(side[1][::-1] + [(px[y, x], py[y, x], b[y, x])] + side[0], float)
        for cx, cy in np.round(T[:, :2]).astype(int):
            used[max(cy - 2, 0):cy + 3, max(cx - 2, 0):cx + 3] = True
        if len(T) >= 5:
            out.append(T)
    return out


def profile(P, T):
    """(width m, warm, red, excess, thing share) of the trace T from the photo across it."""
    d = np.gradient(T[:, :2], axis=0)
    d = cv2.blur(d.astype(np.float32), (1, 5)) if len(d) > 5 else d
    d = d / np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    t = np.arange(-9, 10) * .5
    X = (T[:, :1] - d[:, 1:] * t).astype(np.float32)
    Y = (T[:, 1:2] + d[:, :1] * t).astype(np.float32)
    v = np.median(cv2.remap(np.exp(P.lg), X, Y, 1), 0)
    base = min(np.median(v[:3]), np.median(v[-3:]))
    e = np.maximum(v - base, 0)
    top = max(e[7:12].max(), 1e-3)
    i = np.round(T[:, :2]).astype(int)
    c = tuple(np.clip(i[:, k], 0, s - 1) for k, s in ((1, P.L.shape[0]), (0, P.L.shape[1])))
    return (float(e.sum() * .5 * PX / top), float(np.median(P.warm[c])), float(np.median(P.red[c])), float(top / max(base, 1)),
            float(P.thing[c].mean()))


# ---------------------------------------------------------------------- the whole area
WIN, PAD = 100.0, 6.0          # m, a window and what is read round it


class Canvas:
    """The brightness and the quality (asphalt in sight) of the photo over an area, on disk, only where there are roads."""
    def __init__(self, box, folder):
        import os
        self.x0, self.y0, self.x1, self.y1 = box
        self.w, self.h = int(round((self.x1 - self.x0) / PX)), int(round((self.y1 - self.y0) / PX))
        self.lg = np.memmap(os.path.join(folder, "lg.bin"), np.uint8, "w+", shape=(self.h, self.w))
        self.q = np.memmap(os.path.join(folder, "q.bin"), np.uint8, "w+", shape=(self.h, self.w))

    def put(self, P, col, row, road):
        """The inner part of window P whose first pixel lies at (col, row)."""
        p = int(PAD / PX)
        h, w = P.L.shape
        s = np.s_[row + p:row + h - p, col + p:col + w - p]
        i = np.s_[p:h - p, p:w - p]
        self.lg[s] = (P.lg * 45)[i].clip(0, 255).astype(np.uint8)
        smooth = np.abs(P.lg - P.bg) < .7
        self.q[s] = (np.where(P.thing, 0, P.grey) * smooth * 120)[i].astype(np.uint8) + 128 * road[i].astype(np.uint8)

    def quality(self, X, Y):
        """(asphalt lies open, it is road) at the level points X, Y."""
        i = np.floor((np.asarray(X) - self.x0) / PX).astype(int).clip(0, self.w - 1)
        j = np.floor((self.y1 - np.asarray(Y)) / PX).astype(int).clip(0, self.h - 1)
        q = self.q[j, i]
        return (q & 127) > 70, q > 127

    def sample(self, a, X, Y):
        """Bilinear values of the layer a at the level points X, Y."""
        c, r = (np.asarray(X) - self.x0) / PX - .5, (self.y1 - np.asarray(Y)) / PX - .5
        c, r = c.clip(0, self.w - 2), r.clip(0, self.h - 2)
        i, j = np.floor(c).astype(int), np.floor(r).astype(int)
        u, v = c - i, r - j
        f = lambda dj, di: a[j + dj, i + di].astype(np.float32)
        return (f(0, 0) * (1 - u) + f(0, 1) * u) * (1 - v) + (f(1, 0) * (1 - u) + f(1, 1) * u) * v


def look(im, road, before=None):
    """(Photo, [(trace, profile)]) of one window; road: where paint may be; before: the window in the flight before."""
    P = Photo(im)
    if before is not None:
        P = fuse(P, Photo(before), road)
    b, a = ridges(P, road)
    return P, [(t, profile(P, t)) for t in traces(b, a)]
