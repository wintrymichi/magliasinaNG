"""The white and yellow lines, arrows and bars on the roads as the 10 cm aerial photo shows them (2026-12-30): the measuring half;
lines_orto.py lays them."""
import math

import cv2
import numpy as np

PX = 0.1               # m a pixel of the photo
TURNS = 32             # directions of the line filter
RIM = 15               # px, half the filter
NEAR, FAR = 3.1, 4.6   # px from the middle of a line to the asphalt beside it: of a thin one (a kerb can follow at once), of a bar
PAIR = 1.8             # px from the middle of a double line to each of its two
HI, LO = 0.085, 0.045    # contrast (log of the brightness) where a trace may begin, and where it may go on
SOFT, BLUR = 0.035, 0.19        # north of Biasca the 10 cm files hold a photo of 25 cm: below this share of fine detail; m its lines look wider
GREY = 0.55            # both sides of a line must be asphalt


def _kernels(along):
    y, x = np.mgrid[-RIM:RIM + 1, -RIM:RIM + 1].astype(np.float32)
    out = []
    for k in range(TURNS):
        a = math.pi * k / TURNS
        u, v = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        w = np.exp(-.5 * (u / (along / 2.8)) ** 2) * np.exp(-.5 * (v / .62) ** 2)
        out.append((w / w.sum()).astype(np.float32))
    return out


KERNELS = _kernels(16.)


def is_soft(L):
    """Whether the photo (brightness, 0.1 m a pixel) was enlarged from a coarser one: nothing in it is finer than 0.4 m."""
    h, w = L.shape
    if min(h, w) < 64:
        return False
    F = np.abs(np.fft.rfft2((L - L.mean()) * np.hanning(h)[:, None] * np.hanning(w))) ** 2
    f = np.hypot(np.fft.fftfreq(h, PX)[:, None], np.fft.rfftfreq(w, PX)[None])
    return bool(F[(f > 2.4) & (f < 4)].mean() < SOFT * F[(f > .8) & (f < 1.6)].mean())


class Photo:
    """What the measuring needs of a window of the photo (BGR, row 0 = north)."""
    def __init__(self, im, soft=None):
        f = im.astype(np.float32)
        self.L = L = f.mean(-1) + 6
        self.lg = np.log(L)
        self.soft = is_soft(L) if soft is None else soft
        # the colours of dark pixels are mostly noise: those of the place round them
        dim = np.clip((60 - cv2.blur(L, (5, 5))) / 25, 0, 1)[..., None]
        f = f + dim * (cv2.blur(f, (7, 7)) - f)
        b, g, r = f[..., 0], f[..., 1], f[..., 2]
        L = f.mean(-1) + 6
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


WHITE = 0.30           # log: paint is so much brighter than the road
HARD = 0.55            # log: asphalt so much darker than the road round it lies in deep shade
WORKS = 60             # pixels of thin orange line within 12 m: road works, their lines are not the road's
SAME = 0.25            # share of the paint both flights see that must lie in the same place


def is_orange(warm, red):
    """Yellow paint has as much green as red, the orange one of road works does not."""
    return (warm > .1) & (red > .1) & (red > .45 * warm)


def _thin(Q, open_):
    """Paint: as thin as a line and brighter than the asphalt beside it, on open asphalt."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    return (cv2.morphologyEx(Q.lg, cv2.MORPH_TOPHAT, k) > .14) & (Q.lg > Q.bg + .1) & open_


def fuse(P, O, road):
    """P, the latest photo, with what the flight before it (O) shows where P sees no asphalt: under cars, in deep shade, and round
    road works, whose orange lines had covered the ones of the road. Not where the paint round it was laid anew between the two."""
    P.old = np.zeros(P.L.shape, bool)
    if not road.any():
        return P
    size = (301, 301)
    box = lambda m: cv2.boxFilter(m.astype(np.float32), -1, size, normalize=False)
    ref, was = (float(np.median(Q.lg[road])) for Q in (P, O))
    dark = lambda Q, m: cv2.blur(Q.lg, (7, 7)) < m - HARD
    k = np.ones((7, 7), np.uint8)
    shut = lambda Q, m: cv2.dilate((Q.thing | (cv2.blur(Q.grey, (9, 9)) < .4) | dark(Q, m)).astype(np.uint8), k) > 0
    hidden, seen = shut(P, ref), ~shut(O, was) & (O.L > 8)
    a, b = _thin(P, ~hidden & road), _thin(O, seen & road)
    # the two photos can lie a few pixels apart
    A, B = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1), cv2.GaussianBlur(b.astype(np.float32), (0, 0), 1)
    r, best = 4, (0.0, 0, 0)
    h, w = a.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            v = float((A[r + dy:h - r + dy:2, r + dx:w - r + dx:2] * B[r:h - r:2, r:w - r:2]).sum())
            if v > best[0]:
                best = (v, dx, dy)
    _, dx, dy = best
    if dx or dy:
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        move = lambda q, fill: cv2.warpAffine(q.astype(np.float32), M, (w, h), flags=0, borderValue=fill)
        for name in ("lg", "bg", "sat", "grey", "warm", "red", "L"):
            setattr(O, name, move(getattr(O, name), 0))
        O.thing, seen, b = move(O.thing, 1) > .5, move(seen, 0) > .5, move(b, 0) > .5
    near = lambda m: cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    both = ~hidden & seen
    agree = box(a & both & near(b)) + box(b & both & near(a))
    there = box(a & both) + box(b & both)
    same = (agree > SAME * there) | (there < 60)
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    inner = cv2.erode(road.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0             # not the dry grass at the edge of the road
    orange = lambda Q: cv2.boxFilter((is_orange(Q.warm, Q.red) & inner & (cv2.blur(Q.grey, (17, 17)) > .55) & (cv2.morphologyEx(Q.red.astype(np.float32), cv2.MORPH_TOPHAT, disc) > .06)
                                      ).astype(np.float32), -1, (241, 241), normalize=False)
    c, d = orange(P), orange(O)
    works = (c > WORKS) & (d < c / 3)
    # where the paint round it agrees, or round most of the hidden spot
    k, spot = cv2.connectedComponents((hidden & seen).astype(np.uint8))
    share = np.bincount(spot.ravel(), same.ravel(), k) / np.maximum(np.bincount(spot.ravel(), minlength=k), 1)
    # wide white paint (noses, chevrons) looks like a van: white at the same place in both flights is paint, no car
    white = lambda Q, m: (cv2.blur(Q.lg, (3, 3)) > m + WHITE) & (Q.sat < .14)
    paint = cv2.morphologyEx((white(P, ref) & near(white(O, was))).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    paint = cv2.dilate(paint, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))) > 0
    use = seen & (works | hidden & ~paint & (same | (share[spot] > .5)))
    for name in ("sat", "grey", "warm", "red", "thing"):
        setattr(P, name, np.where(use, getattr(O, name), getattr(P, name)))
    P.lg = np.where(use, O.lg + ref - was, P.lg).astype(np.float32)
    P.bg = np.where(use, O.bg + ref - was, P.bg).astype(np.float32)
    P.L = np.exp(P.lg)
    P.old = use
    return P


def ridges(P, where, tile=260):
    """ridges_of, only where there are roads."""
    h, w = where.shape
    best, ang = np.full((h, w), -1, np.float32), np.zeros((h, w), np.int16)
    m = RIM + 6
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            r = where[y:y + tile, x:x + tile]
            if not r.any():
                continue
            j, i = np.flatnonzero(r.any(1)), np.flatnonzero(r.any(0))
            y0, y1, x0, x1 = y + j[0], y + j[-1] + 1, x + i[0], x + i[-1] + 1
            a, b, c, d = max(y0 - m, 0), min(y1 + m, h), max(x0 - m, 0), min(x1 + m, w)
            p, q = _ridges(P.lg[a:b, c:d], P.grey[a:b, c:d], where[a:b, c:d])
            s = np.s_[y0 - a:y1 - a, x0 - c:x1 - c]
            best[y0:y1, x0:x1], ang[y0:y1, x0:x1] = p[s], q[s]
    return best, ang


def _ridges(lg, grey, where):
    """(contrast, direction index) of the best line through every pixel; -1 where its sides are not asphalt. A line is thin with
    asphalt at once beside it, or a bar, or double."""
    best, ang = np.full(lg.shape, -1, np.float32), np.zeros(lg.shape, np.int16)
    h, w = best.shape
    for k, K in enumerate(KERNELS):
        a = math.pi * k / TURNS
        m, g = cv2.filter2D(lg, -1, K), cv2.filter2D(grey, -1, K)
        at = lambda q, t: cv2.warpAffine(q, np.float32([[1, 0, t * math.sin(a)], [0, 1, t * math.cos(a)]]), (w, h),
                                         flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

        def side(t):
            l, r = at(m, -t), at(m, t)
            return np.maximum(l, r) + .35 * np.abs(l - r), np.minimum(at(g, -t), at(g, t)) > GREY
        (n, gn), (f, gf) = side(NEAR), side(FAR)
        two = np.minimum(at(m, -PAIR), at(m, PAIR))
        d = np.maximum(np.where(gn, m - n, -1), np.where(gf, np.maximum(m, np.where(two > m + .02, two, -9)) - f, -1))
        u = d > best
        best[u], ang[u] = d[u], k
    return np.where(where, best, -1), ang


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
    # half as wide as the narrower side, twice: a kerb or a bar can touch the line on the other
    k = 7 + int(np.argmax(v[7:12]))
    half = []
    for q, x in ((v[k::-1], t[k::-1]), (v[k:], t[k:])):
        low = np.minimum.accumulate(q)[:9].min()
        j = int(np.argmax(q < (q[0] + low) / 2))
        half.append(abs(x[j - 1] - x[0]) + .5 * (q[j - 1] - (q[0] + low) / 2) / max(q[j - 1] - q[j], 1e-6) if j else 9.0)
    wide = min(float(e.sum() * .5 / top), 2 * min(half) + .4) * PX
    if P.soft:
        wide = max(wide - BLUR, .1)
    i = np.round(T[:, :2]).astype(int)
    c = tuple(np.clip(i[:, k], 0, s - 1) for k, s in ((1, P.L.shape[0]), (0, P.L.shape[1])))
    return (wide, float(np.median(P.warm[c])), float(np.median(P.red[c])), float(top / max(base, 1)),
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
        self.color = np.memmap(os.path.join(folder, "color.bin"), np.uint8, "w+", shape=(self.h, self.w))     # 1 yellow, 2 orange
        self.soft = np.memmap(os.path.join(folder, "soft.bin"), np.uint8, "w+", shape=(self.h // 10 + 1, self.w // 10 + 1))     # a square metre: see is_soft

    def put(self, P, col, row, road):
        """The inner part of window P whose first pixel lies at (col, row)."""
        p = int(PAD / PX)
        h, w = P.L.shape
        s = np.s_[row + p:row + h - p, col + p:col + w - p]
        i = np.s_[p:h - p, p:w - p]
        self.lg[s] = (P.lg * 45)[i].clip(0, 255).astype(np.uint8)
        smooth = np.abs(P.lg - P.bg) < .7
        self.q[s] = (np.where(P.thing, 0, P.grey) * smooth * 120)[i].astype(np.uint8) + 128 * road[i].astype(np.uint8)
        self.color[s] = np.where(P.warm > .13, np.where(P.red < .16, 1, 2), 0)[i].astype(np.uint8)

        self.soft[(row + p) // 10:(row + h - p + 9) // 10, (col + p) // 10:(col + w - p + 9) // 10] = P.soft

    def blur(self, X, Y):
        """How much wider (m) than on the road lines look in the photo at the level points X, Y."""
        i = ((np.asarray(X) - self.x0) / (10 * PX)).astype(int).clip(0, self.soft.shape[1] - 1)
        j = ((self.y1 - np.asarray(Y)) / (10 * PX)).astype(int).clip(0, self.soft.shape[0] - 1)
        return BLUR * float(np.median(self.soft[j, i]))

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


def look(im, road, before=None, soft=None):
    """(Photo, [(trace, profile)]) of one window; road: where paint may be; before: the window in the flight before;
    soft: is_soft of the place, where it is known."""
    P = Photo(im, soft)
    if before is not None:
        P = fuse(P, Photo(before, soft), road)
    b, a = ridges(P, road)
    return P, [(t, profile(P, t)) for t in traces(b, a)]
