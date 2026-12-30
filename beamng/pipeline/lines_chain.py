"""From the pieces of paint seen in the photo (lines_photo.py) to the lines a painter laid: chains of pieces, one smooth curve
through each, and where along it there is paint: continuous, or dashes of one of the Swiss patterns."""
import math

import lines_photo as lp
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

STEP = 0.25            # m between the points of a curve
DS = 0.05              # m between the samples along it
GAP = 13.5             # m, the widest gap of a pattern (6/12) with some room
HIDDEN = 25.0          # m a line goes on under a car, a tree or a bridge
# dash, gap: SSV / VSS (dati/swiss_markings.json), 6.03 6.05 6.16, motorway
PATTERNS = ((6.0, 12.0), (3.0, 9.0), (3.0, 6.0), (3.0, 3.0), (4.0, 2.0), (2.0, 4.0), (1.0, 2.0), (1.0, 1.0), (0.5, 0.5))


def fair(P, w, lam):
    """The points P (n, 2), STEP m apart, with weights w, on a curve whose bend changes as little as possible."""
    n = len(P)
    if n < 5:
        return P
    D = sparse.diags([-1.0, 3.0, -3.0, 1.0], [0, 1, 2, 3], shape=(n - 3, n)) / STEP ** 3
    o = P.mean(0)                                          # the numbers stay small far from the middle of the map
    for low in (1e-6, 1e-4, 1e-2):                         # too few points seen leave the system singular: hold the others a little, too
        try:
            C = splu((lam ** 6 * (D.T @ D) + sparse.diags(w + low)).tocsc()).solve((P - o) * (w + low)[:, None]) + o
        except RuntimeError:
            continue
        if np.isfinite(C).all():
            return C
    return P


def curve(T):
    """(curve (n, 2), seen (n,), rms) through the chain T = [(k, 2)] of ordered pieces: as smooth as the pieces allow."""
    Q = np.concatenate(T)
    s = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(Q, axis=0).T), 1e-6))]
    n = max(int(math.ceil(s[-1] / STEP)) + 1, 5)
    g = np.linspace(0, s[-1], n)
    X = np.column_stack([np.interp(g, s, Q[:, i]) for i in (0, 1)])
    seen = np.zeros(n, bool)
    o = 0
    for t in T:
        seen |= (g >= s[o] - STEP) & (g <= s[o + len(t) - 1] + STEP)
        o += len(t)
    best, least = None, 1e9
    for lam in (12.0, 7.0, 4.0, 2.5, 1.5, 1.0):
        w = seen.astype(float)
        for _ in range(3):
            C = fair(X, w, lam)
            d = np.hypot(*(C - X).T)
            w = seen / (1 + (d / .08) ** 2)
        r = math.sqrt(float((d[seen] ** 2).mean()))
        if r < .75 * least:                                # a tighter bend only if the pieces need it
            best, least = (C, seen, r), r
        if r < .035 and np.percentile(d[seen], 97) < .09:
            break
    return best


def smooth(t):
    """A trace as a clean polyline (points STEP m apart), and how far the trace strays from it."""
    s = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(t, axis=0).T), 1e-6))]
    g = np.linspace(0, s[-1], max(int(round(s[-1] / STEP)) + 1, 3))
    if s[-1] < 40:
        L = s[-1]
        deg = 1 if L < 3.2 else 2 if L < 9 else 3 if L < 14 else 5 if L < 25 else 7
        c = np.polynomial.chebyshev.chebfit(2 * s / L - 1, t, deg)
        f, h = (np.polynomial.chebyshev.chebval(2 * q / L - 1, c).T for q in (g, s))
    else:
        from scipy.ndimage import gaussian_filter1d
        f = np.column_stack([gaussian_filter1d(np.interp(g, s, t[:, i]), 1.2 / STEP, mode="nearest") for i in (0, 1)])
        h = np.column_stack([np.interp(s, g, f[:, i]) for i in (0, 1)])
    d = np.gradient(h, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    e = t - h
    return f, float(np.sqrt(((e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]) ** 2).mean()))


def ends(t):
    """(2, 2) places and (2, 2) outward directions of the ends of a polyline."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(t, axis=0).T))]
    m = min(3.0, s[-1])
    i, j = np.searchsorted(s, m), np.searchsorted(s, s[-1] - m, "right") - 1
    a, b = t[0] - t[min(i, len(t) - 1)], t[-1] - t[max(j, 0)]
    return np.stack([t[0], t[-1]]), np.stack([a / max(np.hypot(*a), 1e-9), b / max(np.hypot(*b), 1e-9)])


class Axes:
    """The axes of the roads (X, T: points STEP apart and their directions): where a piece of paint lies along the nearest road."""
    def __init__(self, roads):
        self.X = np.concatenate([r["X"] for r in roads])
        self.T = np.concatenate([r["T"] for r in roads])
        self.s = np.concatenate([r["s"] for r in roads])
        self.half = np.concatenate([np.asarray(r["w"]) / 2 for r in roads])
        self.road = np.repeat(np.arange(len(roads)), [len(r["X"]) for r in roads])
        # a carriageway of a motorway: one way and wide; it has a line at both edges
        self.big = np.array([bool(r.get("one")) and float(np.median(r["w"])) > 7.4 for r in roads])
        self.kd = cKDTree(self.X)

    def edge(self, C, road):
        """How far (m, median) the curve C lies beyond the edge of the road; negative inside."""
        i = np.flatnonzero(self.road == road)
        d, k = cKDTree(self.X[i]).query(C[::20])
        return float(np.median(d - self.half[i[k]]))

    def place(self, t):
        """(road or -1, cosine to it, s and offset of the first and the last point) of the polyline t."""
        m = t[len(t) // 2]
        k = max(len(t) // 8, 1)
        d = t[min(len(t) // 2 + k, len(t) - 1)] - t[max(len(t) // 2 - k, 0)]          # a curve: its direction in the middle
        d = d / max(np.hypot(*d), 1e-9)
        i = np.array(self.kd.query_ball_point(m, 11.0), int)
        if not len(i):
            return -1, 0.0, 0, 0, 0, 0
        r, c = np.hypot(*(self.X[i] - m).T), np.abs(self.T[i] @ d)
        k = i[np.argmin(np.maximum(r - self.half[i], 0) + .1 * r + 12 * (1 - c))]
        q = np.flatnonzero(self.road[max(k - 400, 0):k + 400] == self.road[k]) + max(k - 400, 0)
        out = []
        for p in (t[0], t[-1]):
            j = q[np.argmin(((self.X[q] - p) ** 2).sum(1))]
            v, h = p - self.X[j], self.T[j]
            out += [self.s[j] + v @ h, h[0] * v[1] - h[1] * v[0]]
        return int(self.road[k]), float(abs(self.T[k] @ d)), *out


def join(T, F, open_road):
    """[[(piece, reversed)]]: the traces T that go on into each other. F: width and colour of each; open_road(p, q) says how
    much of the asphalt between two points lies open to the photo."""
    n = len(T)
    if not n:
        return []
    E, D = (np.concatenate(v) for v in zip(*[ends(t) for t in T]))
    L = np.array([np.hypot(*np.diff(t, axis=0).T).sum() for t in T])
    cand = []

    def bend(a, b, i, j, g):
        """How well (m) the dashes i and j lie on one arc of a tight bend or a roundabout, or None."""
        p, q = F[i], F[j]
        if not (2 < g < 10 and 1.2 < min(L[i], L[j]) and max(L[i], L[j]) < 4.8 and min(p["along"], q["along"]) > .94 and abs(p["w"] - q["w"]) < .08):
            return None
        if p["road"] == q["road"] >= 0 and abs(p["st"][2 * (a % 2) + 1] - q["st"][2 * (b % 2) + 1]) > 1.2:       # the kerb inside the bend
            return None
        v = E[b] - E[a]
        turn = lambda u, w: math.atan2(u[0] * w[1] - u[1] * w[0], u @ w)
        x, y = turn(D[a], v), turn(v, -D[b])
        if max(abs(x), abs(y)) > .62 or abs(x - y) > .17 or abs(x + y) / (g + 2) > .13:
            return None
        return abs(x - y) * g / 2
    for a, b in cKDTree(E).query_pairs(HIDDEN, output_type="ndarray"):
        i, j = a // 2, b // 2
        if i == j or F[i]["yellow"] != F[j]["yellow"]:
            continue
        v = E[b] - E[a]
        g = float(np.hypot(*v))
        arc = bend(a, b, i, j, g)
        if arc is not None:
            cand.append((g + 14 * arc, a, b))
            continue
        if -(D[a] @ D[b]) < math.cos(math.radians(min(4 + 1.6 * g, 22))):
            continue
        m = D[a] - D[b]
        m /= max(np.hypot(*m), 1e-9)
        if g > .3 and v @ m < .9 * g:
            continue
        lat = abs(v[0] * m[1] - v[1] * m[0])
        short = min(L[i], L[j])
        near = g < 4 and lat < .25 and max(F[i]["w"], F[j]["w"]) < .5       # one of the two lines of a double one can be worn
        if v @ m < -.6 or abs(F[i]["w"] - F[j]["w"]) > (.32 if near else .16):
            continue
        if F[i]["road"] == F[j]["road"] >= 0 and min(F[i]["along"], F[j]["along"]) > .985:      # beside the same road: along it
            beside = abs(F[i]["st"][2 * (a % 2) + 1] - F[j]["st"][2 * (b % 2) + 1])
            if beside > .6 + .04 * g:                      # straight on, but the road bends: that is its kerb
                continue
            lat = min(lat, beside)
        if lat > .12 + .016 * g * (1.5 if short < 1.5 else 1):
            continue
        if g > GAP or g > 3.2 * max(short, 1.0) + 1:
            if g > HIDDEN * min(1, short / 4) or open_road(E[a], E[b]) > .35:
                continue
        cand.append((g + 14 * lat, a, b))
    mate = {}
    for _, a, b in sorted(cand):
        if a not in mate and b not in mate:
            mate[a], mate[b] = b, a
    out, used = [], set()
    for i in range(n):
        if i in used:
            continue
        a, was = 2 * i, {i}
        while a in mate and mate[a] // 2 not in was:
            a = mate[a] ^ 1
            was.add(a // 2)
        row = []
        while a is not None and a // 2 not in used:
            used.add(a // 2)
            row.append((a // 2, a % 2 == 1))
            a = mate.get(a ^ 1)
        out.append(row)
    return out


TWIN = 0.175           # m from the middle of a double line to each of its two


def _across(C):
    """(s, points, normals) every DS m along the curve C."""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]
    s = np.arange(0, L[-1], DS)
    P = np.column_stack([np.interp(s, L, C[:, i]) for i in (0, 1)])
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    return s, P, np.column_stack([-d[:, 1], d[:, 0]])


def section(C, seen, canvas):
    """(offsets, brightness (log, over the asphalt beside it)) across the curve, the mean of all its seen points."""
    s, P, n = _across(C)
    m = seen[np.clip((s / STEP).astype(int), 0, len(seen) - 1)]
    if m.sum() < 5:
        m[:] = True
    P, n = P[m][::2], n[m][::2]
    t = np.arange(-.7, .701, .05)
    v = canvas.sample(canvas.lg, P[:, :1] + n[:, :1] * t, P[:, 1:] + n[:, 1:] * t) / 45
    return t, np.median(v, 0)


def lean(t, v):
    """How different the ground is on the two sides, as a share of the height of the line: a kerb lies between a road and a pavement."""
    l, r = (float(v[(k * t > .33) & (k * t < .62)].min()) for k in (-1, 1))
    return abs(l - r) / max(float(v[np.abs(t) < .13].max()) - min(l, r), .02)


def _two(t, v):
    """The offsets of the two lines of a double line in the section, or None."""
    i = np.flatnonzero((v[1:-1] >= v[:-2]) & (v[1:-1] > v[2:])) + 1
    base = max(v[np.abs(t + .55) < .08].min(), v[np.abs(t - .55) < .08].min())
    best = None
    for l in i[np.abs(t[i]) < .45]:
        for r in i[(t[i] - t[l] > .22) & (t[i] - t[l] < .52) & (np.abs(t[i] + t[l]) < .45)]:
            top, low = min(v[l], v[r]), v[l:r + 1].min()
            if top - low > .12 * (top - base) and top - base > .06 and abs(v[l] - v[r]) < .5 * (top - base) and (best is None or top > best[0]):
                best = (top, float(t[l]), float(t[r]))
    return best and best[1:]


def twin(t, v):
    """Half the distance of the two lines of a double line, or 0."""
    q = _two(t, v)
    return (q[1] - q[0]) / 2 if q else 0.0


def _middle(t, v):
    q = _two(t, v)
    return (q[1] + q[0]) / 2 if q else None


def broad(t, v):
    """Width at half the height of what lies in the middle of the section."""
    m = np.abs(t) < .25
    k = np.flatnonzero(m)[np.argmax(v[m])]
    out = 0.0
    for q in (v[k::-1], v[k:]):
        low = np.flatnonzero(q < (q[0] + q[:13].min()) / 2)
        # between the two lines of a double one it can go below: only what lies beyond counts
        out += (low[0] if len(low) else len(q)) * .05
    return out


def along(C, canvas, off=0.0):
    """(s, paint (n,), open (n,), within (n,), paint over the darker side (n,), open for that (n,), share of asphalt within 1 m on
    the worse side, how much darker it is 1 m to one side than to the other) every DS m along the curve C. Paint: how much brighter
    than the asphalt beside it; open: whether the asphalt beside it lies open; within: whether the road goes on 1 m to both sides. off: half the distance of the lines of a double one."""
    from scipy.ndimage import uniform_filter1d
    s, P, n = _across(C)
    at = lambda t: canvas.sample(canvas.lg, P[:, 0] + n[:, 0] * t, P[:, 1] + n[:, 1] * t) / 45
    mid = np.minimum(at(-off), at(off)) if off else np.mean([at(-.05), at(.05)], 0)
    side = [np.minimum(at(k * (off + .32)), np.mean([at(k * (off + t)) for t in (.42, .52)], 0)) for k in (1, -1)]
    q = [canvas.quality(P[:, 0] + n[:, 0] * t, P[:, 1] + n[:, 1] * t) for t in (.45, -.45, 1.0, -1.0)]
    base = uniform_filter1d(np.maximum(*side), 9)
    ok = uniform_filter1d((q[0][0] & q[1][0]).astype(np.float32), 9) > .6
    e = uniform_filter1d(mid, 3)
    room = min(np.mean([canvas.quality(P[:, 0] + n[:, 0] * k * t, P[:, 1] + n[:, 1] * k * t)[0].mean() for t in (.3, .5, .7, .9)]) for k in (1, -1))
    drop = abs(np.subtract(*[np.median([at(k * t) for t in (.75, .95, 1.15)]) for k in (1, -1)]))
    # a bar of a hatched area or a kerb touches the line: it cannot be told whether there is paint
    touch = (np.maximum(*side) - np.minimum(*side) > .12) & (e - np.minimum(*side) > .1)
    free = ok & ~uniform_filter1d(touch.astype(np.float32), 5).round().astype(bool)
    return s, e - base, free, q[2][1] & q[3][1], e - np.minimum(*side), ok, room, drop


def pattern(s, e, ok, level):
    """What is painted along a line: ("solid", [(a, b)]) or ((dash, gap), [(a, b)]), and how well it fits (0..1).
    e: the contrast, ok: where it counts, level: the contrast of the paint."""
    on = (e > .5 * level).astype(np.float32)
    n = len(s)
    w = ok.astype(np.float32)
    tot = max(w.sum(), 1)
    full = float((on * w).sum() / tot)
    best = (full if full > .6 else 0.0, None, 0.0, 0.0)
    v = (2 * on - 1) * w                                      # +1 paint, -1 none
    c = np.r_[0, np.cumsum(v)]
    for d, g in PATTERNS:
        if s[-1] < 1.7 * (d + g):
            continue
        for stretch in np.linspace(.94, 1.06, 13) if s[-1] > 3 * (d + g) else (1.0,):
            p = (d + g) * stretch
            ph = np.arange(0, p, max(DS, d / 12))
            a = ph[:, None] + p * np.arange(-1, int(s[-1] / p) + 2)[None]
            i, j = (np.round(q / DS).astype(int).clip(0, n) for q in (a, a + d * stretch))
            hit = (c[j] - c[i]).sum(1)                         # paint minus none inside the dashes
            score = (2 * hit - c[-1] + tot) / (2 * tot)        # share of the samples that agree
            k = int(score.argmax())
            if score[k] > best[0] + .02:
                best = (float(score[k]), (d, g), float(ph[k]), p)
    return best, full


SOLID = 7.0            # m: a longer piece is a continuous line (the dashes of a motorway are 6 m)
FIT = 0.80             # share of a stretch that must agree with a pattern


def clean(x, ok, seen, hole=1.6):
    """[(i, j)] of the painted runs: over hidden ground the paint goes on if it is there on both sides; a hole in a piece that was
    traced as one is wear, not a gap."""
    from markings_rules import runs
    x = x.copy()
    for want, most in ((False, .25), (True, .25)):
        for i, j in runs(x == want):
            if (j - i) * DS < most and 0 < i and j < len(x):
                x[i:j] = not want
    for i, j in runs(~x):
        if (j - i) * DS < hole and 0 < i and j < len(x) and seen[i:j].mean() > .8:
            x[i:j] = True
    for i, j in runs(~ok):
        x[i:j] = 0 < i and j < len(x) and x[i - 1] and x[j]
    return [(i, j) for i, j in runs(x) if (j - i) * DS >= .3]


def guide(e, ok, level):
    """(n,) where the line is a row of short dashes, 0.5 or 1 m with gaps as long, which are traced in one: their period stands out
    in the contrast."""
    out = np.zeros(len(e), bool)
    m = int(9 / DS)
    if len(e) < int(4 / DS):
        return out
    m = min(m, len(e))
    for i in sorted({*range(0, len(e) - m + 1, max(m // 2, 1)), len(e) - m}):
        w = ok[i:i + m]
        if w.mean() < .6:
            continue
        x = np.where(w, np.clip(e[i:i + m], -.5 * level, 1.5 * level), 0)
        x = np.where(w, x - x[w].mean(), 0)
        t = np.arange(m) * DS
        p = np.linspace(.85, 2.3, 60)
        z = np.abs(np.exp(-2j * np.pi * t[None] / p[:, None]) @ x) / m
        # a square wave as high as the paint has a first harmonic of 0.32 of its height; the photo blurs the short ones
        k = int(z.argmax())
        if z[k] > (.10 if p[k] < 1.3 else .2) * level and z[k] * m > .8 * math.sqrt(m / 2 * (x ** 2).sum()) * .8:
            out[i:i + m] = True
    return out


def painted(s, e, ok, seen, level, hole=1.6):
    """[(from, to, kind)] of what is painted along a line: kind None for a continuous piece, else (dash, gap). Dashes are laid
    evenly, as the pattern has them, also where a car hides one; not where the asphalt lies open without paint. seen: where the
    line was traced."""
    from scipy.ndimage import percentile_filter
    # the paint wears off differently along a line
    n = len(s)
    near = np.minimum(level, np.maximum(percentile_filter(np.where(ok, e, level * .8)[::8], 85, size=61, mode="nearest"), .06))
    near = np.interp(np.arange(n), np.arange(0, n, 8), near)
    short = guide(e, ok, level)
    if short.any():
        from scipy.ndimage import uniform_filter1d
        mid = uniform_filter1d(e, int(2 / DS), mode="nearest")
        seen = seen & ~short
    on = np.where(short, e > mid, (e > .5 * near) | (seen & (e > .3 * near))) if short.any() else (e > .5 * near) | (seen & (e > .3 * near))
    B = clean(on, ok, seen, hole)
    at = lambda i: s[min(i, n - 1)]
    long = [(i, j) for i, j in B if (j - i) * DS > SOLID]
    out = [(at(i), at(j), None) for i, j in long]
    x = np.zeros(n, bool)
    for i, j in B:
        x[i:j] = True
    v = np.where(x, 1.0, 0.0)

    def lay(b, depth=0):
        """Pieces for the runs b, neighbours of each other."""
        raw = [(at(i), at(j), None) for i, j in b if (j - i) * DS > .8]
        if len(b) < 2:
            return FIT, raw
        i, j = max(b[0][0] - 2, 0), min(b[-1][1] + 2, n)
        (score, kind, ph, per), _ = pattern(s[i:j] - s[i], v[i:j], ok[i:j], 1.0)
        if kind is not None and score >= FIT:
            d, got = kind[0] * per / sum(kind), []
            for k in range(-1, int((j - i) * DS / per) + 2):
                p = s[i] + ph + k * per
                a, z = (int(np.clip(round(q / DS), 0, n)) for q in (p, p + d))
                if z - a < .5 * d / DS or (ok[a:z].mean() > .6 and x[a:z][ok[a:z]].mean() < .35):
                    continue
                o = [(at(u), at(w)) for u, w in b if min(at(w), p + d) - max(at(u), p) > .5 * d and at(w) - at(u) < 1.6 * d]
                if o and ok[max(a - 8, 0):z + 8].all() and max(abs(o[0][0] - p), abs(o[0][1] - p - d)) > .4:
                    got.append((*o[0], kind))              # seen whole, and not quite where the pattern has it
                else:
                    got.append((p, p + d, kind))
            # what was seen stays, whether the pattern has it or not
            for p, q, _ in raw:
                if sum(max(min(q, z) - max(p, a), 0) for a, z, _ in got) < .4 * (q - p):
                    got.append((p, q, None))
            whole = (score, got)
        else:
            whole = (.6, raw)
        if len(b) > 3 and whole[0] < .92 and depth < 4:
            gaps = sorted(range(2, len(b) - 1), key=lambda m: -(b[m][0] - b[m - 1][1]))[:6]
            for m in gaps:
                l, r = lay(b[:m], depth + 1), lay(b[m:], depth + 1)
                sc = (l[0] * m + r[0] * (len(b) - m)) / len(b)
                if sc > whole[0] + .04:
                    whole = (sc, l[1] + r[1])
        return whole
    group = []
    for r in B + [None]:
        if r is None or r in long or (group and (r[0] - group[-1][1]) * DS > HIDDEN):
            if group:
                out += lay(group)[1]
            group = [r] if r is not None and r not in long else []
        else:
            group.append(r)
    out.sort(key=lambda p: p[:2])                          # two that begin and end alike: None and a pattern cannot be compared
    # pieces that touch are one
    res = []
    for a, b, k in out:
        if res and a - res[-1][1] < .25:
            res[-1] = (res[-1][0], max(b, res[-1][1]), None)
        else:
            res.append((a, b, k))
    return res


def trim(g):
    """The trace g without the faint ends, where it goes on beside the paint along a seam of the asphalt."""
    c = np.convolve(np.pad(g[:, 2], 1, mode="edge"), np.ones(3) / 3, "valid")
    ends = []
    for q in (c, c[::-1]):                                 # against the paint next to it: a line can go on into the shade
        k = 0
        for i in range(1, min(12, len(q) // 3)):
            if q[:i].mean() < .5 * np.median(q[i:i + 15]):
                k = i
        ends.append(k)
    return g[ends[0]:len(g) - ends[1]]


def pieces_of(traces, axes):
    """The traces [(pts (n, 3), profile)] that can be paint, cleaned: [polyline], [{w, yellow, orange, c}]."""
    T, F = [], []
    for g, (w, warm, red, top, thing) in traces:
        g = trim(g)
        L = float(np.hypot(*np.diff(g[:, :2], axis=0).T).sum())
        if warm < -.22 and top < .3:                          # the blue lines of a parking zone
            continue
        if thing > .35 or L < .5 or w > .75 or top < .07:
            continue
        f, stray = smooth(g[:, :2])
        if stray > .07:
            continue
        d = np.diff(f, axis=0)
        turn = np.abs(np.diff(np.unwrap(np.arctan2(d[:, 1], d[:, 0])))).sum()
        if turn / max(L, 1) > .35:                             # tighter than a radius of 3 m
            continue
        road, al, *st = axes.place(f)
        c = float(np.median(g[:, 2]))
        if al < .97 and (c < .12 or L < .8):
            continue
        T.append(f)
        F.append({"road": road, "along": al, "st": st, "w": w, "yellow": warm > .13 and not lp.is_orange(warm, red),
                  "orange": bool(lp.is_orange(warm, red)),
                  "c": c, "L": L})
    strokes = _letters(T, F)
    return tuple([v for k, v in enumerate(q) if k not in strokes] for q in (T, F))


def _letters(T, F):
    """Which of the pieces T are strokes of words, signs and zigzags on the road: short, with two or more like it close beside."""
    Y = [k for k, f in enumerate(F) if f["L"] < 5.2]
    if len(Y) < 3:
        return set()
    a, b = (np.array([T[k][i] for k in Y]) for i in (0, -1))
    m, d = (a + b) / 2, (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
    n, c = (np.array([F[k][q] for k in Y]) for q in ("L", "c"))
    out = set()
    for i, near in enumerate(cKDTree(m).query_ball_point(m, 4.0)):
        near = np.array([k for k in near if k != i], int)
        if len(near) < 2:
            continue
        v = m[near] - m[i]
        f, l = np.abs(v @ d[i]), np.abs(v[:, 0] * d[i][1] - v[:, 1] * d[i][0])
        same = (f < .4 * (n[near] + n[i])) & (l > .25) & (l < 1.5) & (np.abs(d[near] @ d[i]) > .94) & (c[near] > .5 * c[i])
        if len(set(np.round(l[same] * np.sign((v @ [d[i][1], -d[i][0]])[same]) / .4))) >= 2:
            out.add(Y[i])
    return out


def _single_double(C, seen, canvas, step=3.0):
    """[(i, j)] stretches of the curve C (point indices) that are one line, or a double one, all along."""
    w = int(step / STEP)
    n = max(len(C) // w, 1)
    if n < 3:
        return [(0, len(C), None)]
    edge = np.linspace(0, len(C), n + 1).astype(int)
    two = []
    for i, j in zip(edge[:-1], edge[1:]):
        i, j = max(i - 3, 0), min(j + 3, len(C))
        if not seen[i:j].any():
            two.append(-1)
            continue
        cut = section(C[i:j], seen[i:j], canvas)
        two.append(2 if twin(*cut) else 1 if broad(*cut) - canvas.blur(*C[i:j].T) > .33 else 0)
    two = np.array(two)
    if (two >= 0).any():                                   # hidden: as the nearest one that was seen
        k = np.flatnonzero(two >= 0)
        two = two[k[np.abs(np.arange(n)[:, None] - k).argmin(1)]]
    # only broad (blurred, in the shade): double if the two lines show elsewhere along it
    two = (two > (0 if (two == 2).sum() >= max(2, .5 * (two == 1).sum()) else 1)).astype(int)
    from scipy.ndimage import median_filter
    two = median_filter(two, 3, mode="nearest")
    cut = np.r_[0, np.flatnonzero(np.diff(two)) + 1, n]
    return [(edge[a], min(edge[b] + 1, len(C)), bool(two[a])) for a, b in zip(cut[:-1], cut[1:])]


def longer(C, seen, reach=3.0):
    """The curve C carried on by reach m at both ends, and seen for it: a trace stops early at a shadow or the edge of a window."""
    k = int(reach / STEP)

    def on(P):
        """k points beyond the end of P, bending on as its last metres do."""
        m = min(int(8 / STEP), len(P) - 1)
        d = P[-m:] - P[-m - 1:-1]
        b = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        q = np.arange(len(b)) - len(b) + 1
        bend, a = np.polyfit(q, b, 1) if m >= int(5 / STEP) else (0.0, float(np.median(b)))
        t = a + bend * np.arange(1, k + 1)
        return P[-1] + STEP * np.cumsum(np.column_stack([np.cos(t), np.sin(t)]), 0)
    return np.concatenate([on(C[::-1])[::-1], C, on(C)]), np.r_[np.zeros(k, bool), seen, np.zeros(k, bool)]


def centred(C, seen, canvas):
    """The curve C moved to the middle of the double line it follows: a trace can keep to one of the two."""
    w = int(4 / STEP)
    at, off = [], []
    for i in range(0, max(len(C) - w // 2, 1), w):
        j = min(i + w, len(C))
        if j - i < 5 or not seen[i:j].any():
            continue
        mid = _middle(*section(C[i:j], seen[i:j], canvas))
        if mid is not None:
            at.append((i + j) / 2)
            off.append(mid)
    if not at:
        return C
    from scipy.ndimage import gaussian_filter1d, median_filter
    v = np.interp(np.arange(len(C)), at, median_filter(np.array(off), 3, mode="nearest"))
    v = gaussian_filter1d(v, 4 / STEP, mode="nearest")
    d = np.gradient(C, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    return C + np.column_stack([-d[:, 1], d[:, 0]]) * v[:, None]


def _line(C, seen, canvas, F, Ls, two=None, ends=(True, True)):
    """The record of one line along C, from its traces F as long as Ls; None if there is no paint. ends: may it go on there."""
    if two:
        C = centred(C, seen, canvas)
    n0 = len(C)
    C, seen = longer(C, seen)
    k = (len(C) - n0) // 2
    C, seen = C[0 if ends[0] else k:len(C) if ends[1] else k + n0], seen[0 if ends[0] else k:len(C) if ends[1] else k + n0]
    cut = section(C, seen, canvas)
    off = 0.0 if two is False else twin(*cut) or (TWIN if two else 0.0)
    s, e, ok, within, high, bare, room, drop = along(C, canvas, off)
    if len(s) < 10:
        return None
    see = e[ok] if ok.sum() > 10 else high
    level = max(float(np.percentile(see, 80)), .10)
    P = painted(s, e, ok, seen[np.clip((s / STEP).astype(int), 0, len(seen) - 1)], level, 5.0 if off else 1.6)
    if not P:
        return None
    mean = lambda name: float(np.average([f[name] for f in F], weights=Ls))
    long = F[int(np.argmax(Ls))]
    return {"C": C, "L": float(s[-1]), "seen": float(Ls.sum()), "w": mean("w") if off else min(mean("w"), max(broad(*cut) - canvas.blur(*C.T), .1)), "c": mean("c"), "along": mean("along"),
            "yellow": long["yellow"], "orange": mean("orange") > .5, "road": long["road"], "level": level, "twin": off, "lean": lean(*cut),
            "pieces": P, "open": float(ok.mean()), "within": float(within.mean()), "clear": clearness(s, high, P, bare),
            "room": float(room), "drop": float(drop)}


def lines(traces, canvas, axes):
    """[{C curve, w, yellow, kind, runs [(a, b)] along it, ...}] of everything painted in long thin lines."""
    T, F = pieces_of(traces, axes)

    def open_road(p, q):
        n = max(int(np.hypot(*(q - p)) / .3), 2)
        X = p + np.linspace(0, 1, n)[:, None] * (q - p)
        return float(canvas.quality(X[:, 0], X[:, 1])[0].mean())
    def bent(C):
        """Does it turn by more than 70 degrees within 1 m: the pieces do not belong to each other."""
        d = C[4:] - C[:-4]
        a = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        return len(a) > 4 and np.abs(a[4:] - a[:-4]).max() > 1.2
    out = []
    todo = join(T, F, open_road)
    while todo:
        row = todo.pop()
        C, seen, rms = curve([T[i][::-1] if r else T[i] for i, r in row])
        k = [i for i, _ in row]
        Ls = np.array([F[i]["L"] for i in k])
        if len(C) < 3 or not np.isfinite(C).all():
            continue
        if len(row) > 1 and bent(C):
            todo += [[p] for p in row]
            continue
        k = [i for i, _ in row]
        Ls = np.array([F[i]["L"] for i in k])
        at = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(C, axis=0).T))])
        mid = np.array([at[np.argmin(((C - T[i][len(T[i]) // 2]) ** 2).sum(1))] for i in k])
        for i0, i1, two in _single_double(C, seen, canvas):
            q = np.flatnonzero((mid >= at[i0]) & (mid <= at[i1 - 1]))
            q = q if len(q) else np.array([np.abs(mid - (at[i0] + at[i1 - 1]) / 2).argmin()])
            r = _line(C[i0:i1], seen[i0:i1], canvas, [F[k[j]] for j in q], Ls[q], two, (i0 == 0, i1 == len(C)))
            if r:
                big = r["road"] >= 0 and bool(axes.big[r["road"]]) and r["L"] > 25
                out.append({**r, "rms": rms, "n": len(q), "edge": axes.edge(C[i0:i1], r["road"]) if big else None})
    return rings(out, canvas)


def clearness(s, e, P, ok):
    """How far the contrast in the pieces P stands out from that between and beside them, in units of its scatter."""
    m = np.zeros(len(s), bool)
    for a, b, _ in P:
        m[int(max(a, 0) / DS):int(b / DS) + 1] = True
    m &= ok
    return float(np.median(e[m]) / max(np.std(e[m]), .03)) if m.sum() > 5 else 0.0


# ---------------------------------------------------------------------- what goes to the level
RIM_STEP = 0.5         # m between the places along a road where its edge line is looked for
RIM_IN, RIM_OUT = 2.0, 1.2        # m inside and beyond the edge of the AI road
RIM = 0.07             # log: an edge line is so much brighter than what lies on both sides
RIM_WORN = 0.035       # log: between two clear stretches a worn one may be fainter
RIM_LANE = 0.12        # log: and than the lane beside it


def _rim_paint(C, side, canvas):
    """[(from, to, yellow)] point ranges of the curve C at an edge of a road that are paint. Paint is brighter than the lane beside it
    nearly everywhere the lane is in sight; a guard rail in its shadow and the sunny rim of a dark verge are not. No orange: road works."""
    from markings_rules import runs
    from scipy.ndimage import uniform_filter1d
    d = np.gradient(C, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    n = np.column_stack([d[:, 1], -d[:, 0]]) * side                    # into the road
    P = lambda o: (C[:, None] + n[:, None] * np.asarray(o)[None, :, None]).transpose(2, 0, 1)
    v = canvas.sample(canvas.lg, *P([-.05, 0, .05])).mean(1) - np.median(canvas.sample(canvas.lg, *P([.5, .6, .7, .8, .9, 1.0])), 1)
    v = v / 45
    ok = canvas.quality(*P([.5, .7, .9]))[0].mean(1) > .6
    near = lambda a: uniform_filter1d(a.astype(np.float64), int(8 / STEP), mode="constant")
    seen = np.maximum(near(ok), 1e-3)
    bad = (near(ok & (v > .5 * RIM_LANE)) / seen < .55) & (seen > .25)
    out = []
    for a, b in runs(~bad):
        o = ok[a:b]
        q = v[a:b][o]
        if (b - a) * STEP < 12 or len(q) * STEP < 8 or np.median(q) < .9 * RIM_LANE:
            continue
        c = canvas.sample(canvas.color, *P([0]))[a:b, 0][o]
        if (c > 1.5).mean() < .3:
            out.append((a, b, bool(((c > .5) & (c <= 1.5)).mean() > .4)))
    return out


def rims(canvas, axes, known=(), other=(), box=None):
    """The continuous lines at the edges of the roads: [{C, seen}]. Beside them lies grass or a wall, not asphalt, so the filter for
    thin lines on asphalt loses many. Along each side of a road the brightest narrow ridge is followed as one path; only where the
    ground beyond it is no asphalt (a kerb has a pavement behind it). known: points of continuous lines read already: the path takes
    them in, so that they and the stretches between them become one line. other: points of the dashed lines, never the edge. box: only the
    roads in it."""
    from markings_rules import runs
    from scipy.ndimage import uniform_filter1d
    off = np.arange(0, RIM_IN + RIM_OUT + .001, .05)
    kd = cKDTree(np.concatenate(known)) if len(known) else None
    no = cKDTree(np.concatenate(other)) if len(other) else None
    out = []
    x0, y0, x1, y1 = box or (canvas.x0, canvas.y0, canvas.x1, canvas.y1)
    here = (axes.X[:, 0] > max(x0, canvas.x0)) & (axes.X[:, 0] < min(x1, canvas.x1)) & (axes.X[:, 1] > max(y0, canvas.y0)) & (axes.X[:, 1] < min(y1, canvas.y1))
    for r in np.unique(axes.road[here]):
        i = np.flatnonzero(axes.road == r)
        s = axes.s[i]
        if len(i) < 5 or s[-1] - s[0] < 15:
            continue
        X0, T0, h0 = axes.X[i], axes.T[i], axes.half[i]
        inside = here[i]
        if np.median(h0) < 2.4:
            continue
        s0, s1 = s[inside][0], s[inside][-1]
        g = np.arange(s0, s1, RIM_STEP)
        if len(g) < 30:
            continue
        X = np.column_stack([np.interp(g, s, X0[:, k]) for k in (0, 1)])
        T = np.column_stack([np.interp(g, s, T0[:, k]) for k in (0, 1)])
        T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
        half = np.interp(g, s, h0)
        for side in (1, -1):
            N = np.column_stack([-T[:, 1], T[:, 0]]) * side
            t = half[:, None] - RIM_IN + off[None]
            px, py = X[:, :1] + N[:, :1] * t, X[:, 1:] + N[:, 1:] * t
            v = canvas.sample(canvas.lg, px, py) / 45
            open_, _ = canvas.quality(px, py)
            v = uniform_filter1d(uniform_filter1d(v, 3, axis=0), 3, axis=1)
            at = lambda a, m, fill: np.pad(a, ((0, 0), (20, 20)), constant_values=fill)[:, 20 + m:20 + m + a.shape[1]]
            ins = np.mean([at(v, -k, 9) for k in (6, 8, 10)], 0)
            outs = np.mean([at(v, k, 9) for k in (6, 8)], 0)
            grey_in = np.mean([at(open_.astype(np.float32), -k, 0) for k in (7, 10, 13, 16)], 0) > .7
            grey_out = np.mean([at(open_.astype(np.float32), k, 0) for k in (8, 12, 16, 20)], 0)
            e = np.where(grey_in, np.minimum(v - ins, v - outs), 0).clip(-.05, .35)
            e = np.where(grey_out > .6, np.minimum(e, 0), e)
            if kd is not None:
                near = kd.query(np.stack([px, py], -1).reshape(-1, 2), distance_upper_bound=.15)[0].reshape(px.shape)
                e = np.where(np.isfinite(near), np.maximum(e, .2 - .5 * np.where(np.isfinite(near), near, 0)), e)
            if no is not None:
                e = np.where(np.isfinite(no.query(np.stack([px, py], -1).reshape(-1, 2), distance_upper_bound=.5)[0].reshape(px.shape)), -.05, e)
            # one path along the road
            cost = -e + .02 * np.maximum(t - half[:, None], 0)
            n, m = e.shape
            D, back = np.zeros((n, m)), np.zeros((n, m), np.int8)
            D[0] = cost[0]
            step = np.array([-2, -1, 0, 1, 2])
            for k in range(1, n):
                c = np.stack([np.pad(D[k - 1], 2, constant_values=1e9)[2 + d:2 + d + m] + .02 * abs(d) for d in step])
                j = c.argmin(0)
                D[k], back[k] = c[j, np.arange(m)] + cost[k], step[j]
            p = np.zeros(n, int)
            p[-1] = D[-1].argmin()
            for k in range(n - 1, 0, -1):
                p[k - 1] = p[k] + back[k][p[k]]
            row = np.arange(n)
            got = e[row, p]
            blind = ~grey_in[row, p]
            sure = uniform_filter1d((got > RIM).astype(np.float32), 7) > .55
            hit = uniform_filter1d((got > RIM / 2).astype(np.float32), 7) > .55
            # over hidden or worn ground up to HIDDEN, over bare ground up to 2.5 m
            for a, b in runs(~hit):
                if 0 < a and b < n and ((b - a) * RIM_STEP <= 2.5 or (b - a) * RIM_STEP <= HIDDEN and (
                        blind[a:b].mean() > .5 or got[a:b][~blind[a:b]].mean() > RIM_WORN)):
                    hit[a:b] = True
            for a, b in runs(hit | sure):
                q = got[a:b] > RIM
                if (b - a) * RIM_STEP < 14 or q.sum() * RIM_STEP < 10 or q.mean() < .4:
                    continue
                w = q.astype(float)
                w[~q] = 1e-3
                P = np.column_stack([px[row, p], py[row, p]])[a:b]
                u = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(P, axis=0).T), 1e-6))]
                g2 = np.linspace(0, u[-1], max(int(u[-1] / STEP), 5) + 1)
                Z = np.column_stack([np.interp(g2, u, P[:, k]) for k in (0, 1)])
                ww = np.interp(g2, u, w)
                turn = np.convolve(np.hypot(*np.diff(np.vstack([T[a:b], T[b - 1:b]]), axis=0).T), np.ones(12) / 12 / RIM_STEP, "same").max()
                for lam in (3.0, 2.0, 1.3, .8, .5)[:5 if turn > .04 else 2]:     # a hairpin bends more than the stiff curve can
                    C = fair(Z, ww, lam)
                    for _ in range(2):
                        C = fair(Z, ww / (1 + (np.hypot(*(C - Z).T) / .08) ** 2), lam)
                    stray = np.percentile(np.hypot(*(C - Z).T)[ww > .5], 95)
                    if stray < .12:
                        break
                if stray > .25:
                    continue
                out += [{"C": C[i:j], "road": r, "yellow": y} for i, j, y in _rim_paint(C, side, canvas)]
    return out


def _simple(P, tol=.01):
    """The polyline P with fewer points, nowhere more than tol away (Douglas-Peucker)."""
    keep = np.zeros(len(P), bool)
    keep[[0, -1]] = True
    todo = [(0, len(P) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        d = P[j] - P[i]
        n = max(np.hypot(*d), 1e-9)
        q = P[i + 1:j] - P[i]
        e = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / n
        k = int(e.argmax())
        if e[k] > tol:
            keep[i + 1 + k] = True
            todo += [(i, i + 1 + k), (i + 1 + k, j)]
    return P[keep]


def _len(r):
    return sum(b - a for a, b, _ in r["pieces"])


def _points(r, step=.5):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(r["C"], axis=0).T))]
    s = np.concatenate([np.arange(a, b, step) for a, b, _ in r["pieces"]] + [[r["pieces"][-1][1]]])
    return np.column_stack([np.interp(s, L, r["C"][:, i]) for i in (0, 1)])


def _lane(r):
    """Is it lane dashes on open asphalt, even faint ones: as long as dashes are, two in a row, or one that is as clear as can be."""
    n = [b - a for a, b, _ in r["pieces"]]
    if r["yellow"] or r["orange"] or r["twin"] or r["road"] < 0 or not .14 < r["w"] < .27 or min(r["within"], r["room"]) < .93 or not all(1.3 < v < 6.8 for v in n):
        return False
    if len(n) > 1:
        return max(n) < 4.8 and r["along"] > .94 and r["clear"] > 2.8 and r["c"] > .07 and r["lean"] < .27
    return r["along"] > .985 and r["clear"] > 2.5 and r["lean"] < .2 and (r["c"] > .13 or r["c"] > .09 and r["clear"] > 4.5 and n[0] < 4.8)


def is_line(r):
    """Is it a painted line of the road: thin or double, clear, and not the edge of a kerb, a car or a shadow, nor a bar."""
    n, w, al, c = _len(r), r["w"], r["along"], r["c"]
    # the edge line of a motorway: long, white and thin, with the grass or the guard rail at once behind it
    if not r["orange"] and n > 40 and c > .155 and .14 < w < .275 and r["clear"] > 2.8 and r["within"] > .6 and r["room"] > .35 and al > .99 and r["lean"] < .7:
        return True
    if not r["orange"] and n > 25 and r["edge"] is not None and -2.8 < r["edge"] < .95 and c > .09 and w < (.33 if c > .14 else .285) and r["room"] > .47 and r["clear"] > 1.4 and al > .99 \
            and r["open"] > .3:
        return True
    if _lane(r):
        return True
    # the lines of motorways are 0.2 to 0.25 m wide and look wider still beside the dark drain or the guard rail
    if not r["orange"] and not r["twin"] and n > 15 and c > .2 and .14 < w < .42 and r["clear"] > 3 and min(r["within"], r["room"]) > (.6 if n > 60 else .75 if n > 30 and r["clear"] > 6 else .9) and al > .99 and r["lean"] < .28 and r["open"] > .4:
        return True
    if r["orange"] or n < 1 or r["road"] < 0 or r["room"] < .5 or r["clear"] < 1 and n < 12 or r["clear"] < .7:
        return False
    if n < 15 and r["open"] < .4 and r["within"] < .5 or n < 40 and r["open"] < .2:
        return False
    if r["yellow"] and n < 7:                              # a bar of a worn crossing, a stroke of a bus stop's zigzag
        return False
    # a kerb: road on one side, pavement or earth on the other
    if r["lean"] > (.45 if n < 40 or r["within"] < .8 else .3) or n < 40 and r["lean"] > .22 and c < .2:
        return False
    if r["lean"] > .25 and c < .14 and r["room"] < .65:
        return False
    if r["lean"] > .14 and c < .16 and n < 40 and len(r["pieces"]) < 5 and (r["clear"] < 2.2 or r["within"] < .6):
        return False
    if r["within"] < .05 and r["open"] < .5 and r["clear"] < 1.5:           # the kerb behind the line of the edge
        return False
    if r["drop"] > .35 and n < 45:                         # a guard rail with the dark behind it
        return False
    if r["twin"]:
        return n > 5 and al > .95 and r["within"] > .5
    if w > (.36 if c > .2 and r["lean"] < .12 and r["clear"] > 3 and n > 4 else .30 if c > .13 else .28) or w > .26 and n < 3 and c < .15:
        return False
    if al < .9:
        return n > 1.4 and c > .12 and (r["yellow"] or n > 5)
    return c > .055 and (c > .08 or n > 4) and (c > .13 or r["within"] > .3)


def _bars(R):
    """Which of R are the bars of a yellow crossing: short, with others like it at both sides or two at one."""
    Y = [k for k, r in enumerate(R) if r["yellow"] and r["L"] < 9]
    if len(Y) < 3:
        return set()
    m = np.array([R[k]["C"][len(R[k]["C"]) // 2] for k in Y])
    d = np.array([R[k]["C"][-1] - R[k]["C"][0] for k in Y])
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    out = set()
    for i, k in enumerate(Y):
        v = m - m[i]
        f, l = np.abs(v @ d[i]), np.abs(v[:, 0] * d[i][1] - v[:, 1] * d[i][0])
        if ((f < 1.6) & (l > .4) & (l < 3.4) & (np.abs(d @ d[i]) > .985)).sum() >= 2:
            out.add(k)
    return out


def rings(R, canvas):
    """R with the rings round the middle of the roundabouts whole: arcs of one small circle become the circle where the photo has
    paint, however faint, along most of it, and go where it has not."""
    arcs = []
    for k, r in enumerate(R):
        if r["yellow"] or r["orange"] or r["twin"] or _len(r) < max(5, .8 * (r["pieces"][-1][1] - r["pieces"][0][0])) or not .13 < r["w"] < .34:
            continue
        P = _points(r)
        (a, b, c), *_ = np.linalg.lstsq(np.column_stack([2 * P, np.ones(len(P))]), (P ** 2).sum(1), rcond=None)
        rad = math.sqrt(max(c + a * a + b * b, 0))
        if 3 < rad < 14 and np.abs(np.hypot(*(P - [a, b]).T) - rad).max() < .15 and _len(r) / rad > 1:
            arcs.append((k, a, b, rad, _len(r)))
    gone, new = set(), []
    for k, a, b, rad, _ in sorted(arcs, key=lambda v: -v[4]):
        if k in gone:
            continue
        n = max(int(2 * math.pi * rad / STEP), 12)
        t = np.linspace(0, 2 * math.pi, n + 1)
        C = np.column_stack([a + rad * np.cos(t), b + rad * np.sin(t)])
        # not quite round: follow the crest of the paint, up to 0.4 m from the circle
        u = np.column_stack([np.cos(t), np.sin(t)])
        off = np.arange(-.4, .41, .05)
        v = np.stack([canvas.sample(canvas.lg, *(C + u * o).T) - .5 * sum(canvas.sample(canvas.lg, *(C + u * (o + q)).T) for q in (-.4, .4)) for o in off]) / 45
        from scipy.ndimage import gaussian_filter1d, uniform_filter1d
        v = uniform_filter1d(v, int(2 / STEP), axis=1, mode="wrap") - .1 * np.abs(off)[:, None]
        C = C + u * gaussian_filter1d(off[v.argmax(0)], 1.5 / STEP, mode="wrap")[:, None]
        C[-1] = C[0]
        s, e, ok, *_ = along(C, canvas)
        there = float((e[ok] > .035).mean()) if ok.any() else 0
        mine = {q for q, x, y, z, _ in arcs if math.hypot(x - a, y - b) < 1.5 and abs(z - rad) < .8}
        gone |= mine
        if there > .62 and ok.mean() > .5:
            r = R[k]
            new.append({**r, "C": C, "L": float(s[-1]), "pieces": [(0.0, float(s[-1]), None)], "along": 1.0, "lean": 0.0, "within": 1.0, "ring": True})
    return [r for k, r in enumerate(R) if k not in gone] + new


def tidy(R):
    """The lines of R that go to the level: no second one on another, no short one alone (the shaft of an arrow, a scratch)."""
    bars = _bars(R)
    R = sorted((r for k, r in enumerate(R) if k not in bars and is_line(r)), key=lambda r: -min(_len(r), 30) * r["c"] * (.2 + r["room"]))
    out, X = [], []
    for r in R:
        p = _points(r)
        if X:
            d = cKDTree(np.concatenate(X)).query(p, distance_upper_bound=.7 if _len(r) < 4 or r["room"] < .5 else .5)[0]
            if np.isfinite(d).mean() > .5:
                continue
        out.append(r)
        X.append(p)
    if not out:
        return []
    P, who = np.concatenate(X), np.repeat(np.arange(len(X)), [len(x) for x in X])
    kd = cKDTree(P)
    keep = []
    for k, r in enumerate(out):
        if _len(r) < 7.5 and len(r["pieces"]) < 3 and not _lane(r):
            end = np.stack([X[k][0], X[k][-1]])
            if not any((who[np.array(i, int)] != k).any() for i in kd.query_ball_point(end, .9 if not r["yellow"] else 1.2) if i):
                continue
        keep.append(r)
    return keep


def export(R, canvas=None, axes=None, box=None):
    """The "lines" of the data file: [{c, w, k, p, on}]. With the canvas and the axes also the lines at the edges of the roads."""
    out = _export(R)
    if canvas is None:
        return out
    out = _no_noise(_no_tracks(out, axes), canvas)
    edge = []
    solid = [_dots(r) for r in out if r["c"] == "w" and r["k"] == "solid"]
    dash = [_dots(r) for r in out if r["c"] == "w" and r["k"] != "solid"]
    for r in rims(canvas, axes, [p for p in solid if len(p)], [p for p in dash if len(p)], box):
        L = float(np.hypot(*np.diff(r["C"], axis=0).T).sum())
        P = _simple(r["C"]).round(2)
        edge.append({"c": "y" if r["yellow"] else "w", "w": .15, "k": "solid", "p": P.tolist(), "on": [[0.0, round(min(L, float(np.hypot(*np.diff(P, axis=0).T).sum())), 2)]]})
    kept, kd = [], None
    for e in sorted(edge, key=lambda e: -e["on"][0][1]):                   # two roads that share an edge
        new = [e] if kd is None else [k for k in _off(e, kd, .6) if _painted(k) > 3]
        if new:
            kept += new
            kd = cKDTree(np.concatenate([_dots(k) for k in kept]))
    if kd is None:
        return out
    return [c for r in out for c in _off(r, kd)] + kept


def _dots(r, step=.1):
    """Points along the painted stretches of an exported line."""
    P = np.asarray(r["p"], float)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = np.concatenate([np.linspace(a, b, max(int((b - a) / step), 1) + 1) for a, b in r["on"]]) if r["on"] else np.zeros(0)
    return np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)])


def _no_tracks(out, axes, narrow=2.5, short=7.0):
    """Without the short bits on lanes of one track, far from any wider road: light between leaves and patches, nobody paints there."""
    if not len(axes.X):
        return out
    wide = axes.half >= narrow
    kd, big = cKDTree(axes.X), cKDTree(axes.X[wide]) if wide.any() else None
    half = axes.half[wide]
    keep = []
    for r in out:
        m = np.asarray(r["p"], float).mean(0)
        if _painted(r) < short and not wide[kd.query(m)[1]]:
            d, i = big.query(m) if big is not None else (np.inf, 0)
            if d > (half[i] if np.isfinite(d) else 0) + 3:
                continue
        keep.append(r)
    return keep


def _no_noise(out, canvas, dark=40, short=15.0):
    """Without the short bits in the deepest shade, where the photo is nearly black: noise makes them."""
    return [r for r in out if _painted(r) > short or not r["on"] or np.median(canvas.sample(canvas.lg, *_dots(r).T)) > 45 * np.log(dark)]


def _painted(r):
    return sum(b - a for a, b in r["on"])


def _off(r, kd, reach=.4):
    """[r] without what lies on the lines of kd."""
    P = np.asarray(r["p"], float)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    on = []
    for a, b in r["on"]:
        s = np.linspace(a, b, max(int((b - a) / .1), 1) + 1)
        far = ~np.isfinite(kd.query(np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)]), distance_upper_bound=reach)[0])
        e = np.flatnonzero(np.diff(np.r_[0, far.astype(int), 0]))
        whole = far.all()
        on += [[round(float(s[i]), 2), round(float(s[j - 1]), 2)] for i, j in zip(e[::2], e[1::2]) if whole or s[j - 1] - s[i] > 1.5]
    return [{**r, "on": on}] if on else []


def _export(R):
    out = []
    for r in tidy(R):
        C = r["C"]
        a0, b0 = max(r["pieces"][0][0], 0), r["pieces"][-1][1]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]
        b0 = min(b0, L[-1])
        s = np.r_[a0, L[(L > a0 + .02) & (L < b0 - .02)], b0]
        C = np.column_stack([np.interp(s, L, C[:, i]) for i in (0, 1)])
        d = np.gradient(C, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        n = np.column_stack([-d[:, 1], d[:, 0]])
        long = sum(b - a for a, b, k in r["pieces"] if k is None)
        broken = not r["yellow"] and (long <= .5 * _len(r) or sum(b - a < 9 for a, b, _ in r["pieces"]) > 1)
        # nobody paints two broken lines side by side: that is one broad one
        for off in ((-r["twin"], r["twin"]) if r["twin"] and not broken else (0.0,)):
            Q = C + n * off
            q = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]
            on = [[round(float(np.interp(max(v, a0), s, q)), 2) for v in (a, b)] for a, b, _ in r["pieces"]]
            out.append({"c": "y" if r["yellow"] else "w", "w": .15, "k": "solid" if long > .5 * _len(r) else "dash",
                        "p": _simple(Q).round(2).tolist(), "on": [v for v in on if v[1] - v[0] > .2]})
    return out


def without(lines, polys, reach=.3):
    """The exported lines without the stretches that run through the polygons polys (arrows, bars, teeth)."""
    from matplotlib.path import Path
    if not polys:
        return lines
    shapes = [np.asarray(p["p"], float) for p in polys]
    kd = cKDTree([s.mean(0) for s in shapes])
    size = np.array([np.hypot(*(s - s.mean(0)).T).max() for s in shapes])
    path = [Path(s) for s in shapes]
    out = []
    for r in lines:
        P = np.asarray(r["p"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        on = []
        for a, b in r["on"]:
            s = np.linspace(a, b, max(int((b - a) / .1), 2))
            X = np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)])
            hit, inside = np.zeros(len(s), bool), np.zeros(len(s), bool)
            for k in set(sum(kd.query_ball_point(X[::5], size.max() + reach), [])):
                near = np.hypot(*(X - shapes[k].mean(0)).T) < size[k] + reach
                if near.any():
                    v = path[k].contains_points(X[near], radius=reach) | path[k].contains_points(X[near], radius=-reach)
                    (hit if polys[k]["t"] == "arrow" else inside)[near] |= v
            if inside.mean() > .6:                         # a bar or the side of a tooth; an outline only touches its bars
                continue
            e = np.flatnonzero(np.diff(np.r_[0, inside.astype(int), 0]))
            for i, j in zip(e[::2], e[1::2], strict=True):              # along a row of teeth or a stop line
                if s[j - 1] - s[i] > 1.7:
                    hit[i:j] = True
            e = np.flatnonzero(np.diff(np.r_[0, (~hit).astype(int), 0]))
            on += [[round(float(s[i]), 2), round(float(s[j - 1]), 2)] for i, j in zip(e[::2], e[1::2]) if s[j - 1] - s[i] > .4]
        if on:
            out.append({**r, "on": on})
    return out
