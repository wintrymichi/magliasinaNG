"""From the pieces of paint seen in the photo (lines_photo.py) to the lines a painter laid: chains of pieces, one smooth curve
through each, and where along it there is paint: continuous, or dashes of one of the Swiss patterns. (work in progress)"""
import math
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
import lines_photo as lp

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
    return splu((lam ** 6 * (D.T @ D) + sparse.diags(w + 1e-6)).tocsc()).solve(P * w[:, None])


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
    best = None
    for lam in (12.0, 7.0, 4.0, 2.5, 1.5, 1.0):
        w = seen.astype(float)
        for _ in range(3):
            C = fair(X, w, lam)
            d = np.hypot(*(C - X).T)
            w = seen / (1 + (d / .08) ** 2)
        r = math.sqrt(float((d[seen] ** 2).mean()))
        best = (C, seen, r)
        if r < .035 and np.percentile(d[seen], 97) < .09:
            break
    return best


def smooth(t):
    """A trace as a clean polyline (points STEP m apart), and how far the trace strays from it."""
    s = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(t, axis=0).T), 1e-6))]
    g = np.linspace(0, s[-1], max(int(round(s[-1] / STEP)) + 1, 3))
    if s[-1] < 40:
        L = s[-1]
        deg = 1 if L < 1.6 else 2 if L < 6 else 3 if L < 12 else 5 if L < 25 else 7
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
        self.kd = cKDTree(self.X)

    def place(self, t):
        """(road or -1, cosine to it, s and offset of the first and the last point) of the polyline t."""
        m = t[len(t) // 2]
        d = t[-1] - t[0]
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
    for a, b in cKDTree(E).query_pairs(HIDDEN, output_type="ndarray"):
        i, j = a // 2, b // 2
        if i == j or F[i]["yellow"] != F[j]["yellow"]:
            continue
        v = E[b] - E[a]
        g = float(np.hypot(*v))
        if -(D[a] @ D[b]) < math.cos(math.radians(min(4 + 1.6 * g, 22))):
            continue
        m = D[a] - D[b]
        m /= max(np.hypot(*m), 1e-9)
        if g > .3 and v @ m < .9 * g:
            continue
        lat = abs(v[0] * m[1] - v[1] * m[0])
        short = min(L[i], L[j])
        if v @ m < -.6 or abs(F[i]["w"] - F[j]["w"]) > .16:
            continue
        if F[i]["road"] == F[j]["road"] >= 0 and min(F[i]["along"], F[j]["along"]) > .985:      # beside the same road: along it
            lat = min(lat, abs(F[i]["st"][2 * (a % 2) + 1] - F[j]["st"][2 * (b % 2) + 1]))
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


def along(C, canvas):
    """(s, paint (n,), open (n,), within (n,)) every DS m along the curve C: how much brighter than the asphalt beside it, whether the
    asphalt beside it lies open, and whether the road goes on 1 m to both sides."""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]
    s = np.arange(0, L[-1], DS)
    P = np.column_stack([np.interp(s, L, C[:, i]) for i in (0, 1)])
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    n = np.column_stack([-d[:, 1], d[:, 0]])
    at = lambda a, t: canvas.sample(a, P[:, 0] + n[:, 0] * t, P[:, 1] + n[:, 1] * t)
    mid = np.mean([at(canvas.lg, t) for t in (-.05, .05)], 0) / 45
    side = [np.mean([at(canvas.lg, k * t) for t in (.35, .45, .55)], 0) / 45 for k in (1, -1)]
    from scipy.ndimage import uniform_filter1d
    q = [canvas.quality(P[:, 0] + n[:, 0] * t, P[:, 1] + n[:, 1] * t) for t in (.45, -.45, 1.0, -1.0)]
    base = uniform_filter1d(np.maximum(*side), 9)
    ok = uniform_filter1d((q[0][0] & q[1][0]).astype(np.float32), 9) > .6
    return s, uniform_filter1d(mid, 3) - base, ok, (q[2][1] & q[3][1])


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
FIT = 0.74             # share of a stretch that must agree with a pattern


def bits(on, ok):
    """[(i, j)] of the painted runs of a line, holes and specks shorter than 0.25 m away, over hidden ground kept as it is round it."""
    from markings_rules import runs
    x = on.copy()
    for want in (False, True):                             # close holes, drop specks
        for i, j in runs(x == want):
            if (j - i) * DS < .25 and 0 < i and j < len(x):
                x[i:j] = not want
    for i, j in runs(~ok):                                 # hidden: paint goes on if it is there on both sides
        x[i:j] = 0 < i and j < len(x) and x[i - 1] and x[j]
    return [(i, j) for i, j in runs(x) if (j - i) * DS >= .3]


def painted(s, e, ok, level):
    """[(from, to, kind)] of what is painted along a line: kind None for a continuous piece, else (dash, gap). Dashes are laid
    evenly, as the pattern has them, also where a car hides one; not where the asphalt lies open without paint."""
    on = e > .5 * level
    B = [(i, j) for i, j in bits(on, ok)]
    solid = [(i, j) for i, j in B if (j - i) * DS > SOLID]
    out = [(s[i], s[min(j, len(s) - 1)], None) for i, j in solid]
    free, at = [], 0
    for i, j in solid + [(len(s), len(s))]:
        if (i - at) * DS > .4:
            free.append((at, i))
        at = j

    def lay(i, j, depth=0):
        """(share that agrees, pieces) of the stretch i..j between continuous lines."""
        b = [(max(p, i), min(q, j)) for p, q in B if q > i and p < j]
        if not b:
            return 0.5, []
        i, j = max(b[0][0] - 2, 0), min(b[-1][1] + 2, len(s))
        raw = [(s[p], s[min(q, len(s) - 1)], None) for p, q in b if (q - p) * DS > .8]
        if len(b) < 2 or (j - i) * DS < 2.5:
            return FIT, raw
        (score, kind, ph, per), full = pattern(s[i:j] - s[i], e[i:j], ok[i:j], level)
        got = raw
        if kind is None and score > .8:
            got = [(s[i], s[j - 1], None)]
        elif kind is not None and score >= FIT:
            d, got = kind[0] * per / sum(kind), []
            for k in range(-1, int((j - i) * DS / per) + 2):
                p, q = s[i] + ph + k * per, s[i] + ph + k * per + d
                u, v = (int(np.clip(round(z / DS), 0, len(s))) for z in (p, q))
                if v - u < .5 * d / DS:
                    continue
                seen = ok[u:v]
                if seen.mean() > .6 and on[u:v][seen].mean() < .35:
                    continue
                got.append((p, q, kind))
        if (j - i) * DS > 24 and score < .9 and depth < 3:
            best = (score + .04, None)
            for m in np.linspace(i, j, 9)[2:-2].astype(int):
                l, r = lay(i, m, depth + 1), lay(m, j, depth + 1)
                sc = (l[0] * (m - i) + r[0] * (j - m)) / (j - i)
                if sc > best[0]:
                    best = (sc, l[1] + r[1])
            if best[1] is not None:
                return best
        return max(score, .5), got
    for i, j in free:
        out += lay(i, j)[1]
    return sorted(out)


def pieces_of(traces, axes):
    """The traces [(pts (n, 3), profile)] that can be paint, cleaned: [polyline], [{w, yellow, orange, c}]."""
    T, F = [], []
    for g, (w, warm, red, top, thing) in traces:
        L = float(np.hypot(*np.diff(g[:, :2], axis=0).T).sum())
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
        F.append({"road": road, "along": al, "st": st, "w": w, "yellow": warm > .13 and red < .16, "orange": warm > .13 and red >= .16, "c": float(np.median(g[:, 2])), "L": L})
    return T, F


def lines(traces, canvas, axes):
    """[{C curve, w, yellow, kind, runs [(a, b)] along it, ...}] of everything painted in long thin lines."""
    T, F = pieces_of(traces, axes)

    def open_road(p, q):
        n = max(int(np.hypot(*(q - p)) / .3), 2)
        X = p + np.linspace(0, 1, n)[:, None] * (q - p)
        return float(canvas.quality(X[:, 0], X[:, 1])[0].mean())
    out = []
    for row in join(T, F, open_road):
        C, seen, rms = curve([T[i][::-1] if r else T[i] for i, r in row])
        k = [i for i, _ in row]
        Ls = np.array([F[i]["L"] for i in k])
        s, e, ok, within = along(C, canvas)
        if len(s) < 10:
            continue
        see = e[ok] if ok.sum() > 10 else e
        level = max(float(np.percentile(see, 80)), .10)
        P = painted(s, e, ok, level)
        if not P:
            continue
        mean = lambda name: float(np.average([F[i][name] for i in k], weights=Ls))
        out.append({"C": C, "rms": rms, "n": len(k), "L": float(s[-1]), "seen": float(Ls.sum()), "w": mean("w"), "c": mean("c"), "along": mean("along"),
                    "yellow": F[k[0]]["yellow"], "orange": mean("orange") > .5, "road": F[k[int(np.argmax(Ls))]]["road"], "level": level,
                    "pieces": P, "open": float(ok.mean()), "within": float(within.mean()), "clear": clearness(s, e, P, ok)})
    return out


def clearness(s, e, P, ok):
    """How far the contrast in the pieces P stands out from that between and beside them, in units of its scatter."""
    m = np.zeros(len(s), bool)
    for a, b, _ in P:
        m[int(max(a, 0) / DS):int(b / DS) + 1] = True
    m &= ok
    return float(np.median(e[m]) / max(np.std(e[m]), .03)) if m.sum() > 5 else 0.0
