"""The words painted on the road (PONTE TRESA, LUGANO, STOP, BUS, ZONA 30...), read in the 10 cm aerial photo (2026-12-30).

words(canvas, traces, axes, procs) returns polygons for the data file of lines_survey.py: clean letters where the photo shows the word. The
photo is turned along the road; where strokes stand side by side on open asphalt, every word of the dictionary is laid over the photo letter by
letter, each as wide as it fits best (fit). A word counts only when it fits well and clearly better than every
other one: what is not in WORDS stays unread."""
import math
from functools import lru_cache
from multiprocessing import get_context

import cv2
import lines_photo as lp
import numpy as np
from scipy.spatial import cKDTree

PX = lp.PX
WORDS = """STOP BUS TAXI ZONA ZONE SCUOLA POSTA LUGANO BELLINZONA LOCARNO CHIASSO MENDRISIO MILANO COMO VARESE AIROLO BIASCA GOTTARDO GOTTHARD
SAN BERNARDINO PONTE TRESA PURA CASLANO MAGLIASO AGNO BIOGGIO MANNO GRAVESANO BEDANO LAMONE CADEMPINO VEZIA TAVERNE TORRICELLA RIVERA CENERI
CADENAZZO GIUBIASCO QUARTINO TENERO GORDOLA MINUSIO MURALTO ASCONA LOSONE BRISSAGO ORSELINA COLLINA DORO CENTRO CITTA NORD SUD PARADISO MELIDE BISSONE MAROGGIA CAPOLAGO
RANCATE STABIO GAGGIOLO NOVAZZANO BALERNA COLDRERIO MORBIO CASTIONE ARBEDO LUZERN ZURICH BASEL
ITALIA SVIZZERA AEROPORTO STAZIONE OSPEDALE DOGANA SORENGO MASSAGNO SAVOSA CANOBBIO TESSERETE PREGASSONA VIGANELLO GANDRIA CORNAREDO NOVAGGIO
CURIO BREGANZONA CADEMARIO CAPRIASCA MUZZANO MONTAGNOLA GENTILINO NORANCO GRANCIA PAZZALLO CARONA MORCOTE FIGINO CAMORINO
SEMENTINA MONTECARASSO GUDO RIAZZINO MAPPO AVEGNO MAGGIA CENTOVALLI INTRAGNA VERZASCA VACALLO PEDRINATE""".split()
# not those of the north (Faido, Bodio, Quinto): the photo of 25 cm shows no letters there, and here they fit the wrong ones
LETTERS = list(dict.fromkeys(WORDS))
ZONES, SPEEDS = ("ZONA", "ZONE"), ["30", "20", "50"]      # one counts only beside the other
STEP = 3.0                                   # m between the places looked at along an axis
LONG, OUT = 4.0, 3.5                         # m seen before and behind it, m beside the road
BUSY = .075                                  # contrast of side by side strokes that may be letters
WIDE, HIGH, REACH, FAR = 2.2, 2.2, 10, 24             # m seen beside a place and before it; how far off it a word may stand, in pixels of 5 cm, at the first look FAR
HIGHS = (26, 30, 34, 38)                     # pixels of 5 cm a letter is high
TALL = (38, 42, 46)                          # the same of a number
SHORT = .3                                   # a short word fits by chance: this over its letters is taken off its agreement
RELIEF = .07                                 # spread of the brightness under a letter from which it counts whole
OPEN = .85                                   # share of the block that must lie open to the photo
FIT, LEAD, HINT, GATE = .67, .03, .62, (.52, .65)            # agreement of a word with the photo, how far the next best must stay behind, first look
TURNS = (-6, -4, -2, 0, 2, 4, 6)             # degrees a word may stand off the axis
ROUGH = (-4, 0, 4), (26, 32)
DARK, SURE = 3.9, .75                         # log brightness of deep shade, and the agreement a word needs there
AROUND = 15.0                                # m from an arrow or a stop line to its word
ROUND = 25.0                                 # m round a word in which the road it belongs to runs
NEXT = ((-2.4, 0), (-1.9, 0), (1.9, 0), (2.4, 0), (0, -2.9), (0, 2.9), (0, -4.2), (0, 4.2))      # m ahead and right to other words
CANVAS = 64                                  # px a glyph is drawn high


@lru_cache(None)
def layout(word):
    """[(letter, left, right, foot, top)] in a unit box, as the font sets the word."""
    from signs_ch import _font
    f = _font(CANVAS * 2)
    at, B = 0.0, []
    for ch in word:
        x0, y0, x1, y1 = f.getbbox(ch)
        B.append((ch, at + x0, at + x1, y0, y1))
        at += f.getlength(ch)
    x0, x1 = B[0][1], B[-1][2]
    y0, y1 = min(b[3] for b in B), max(b[4] for b in B)
    return [(c, (a - x0) / (x1 - x0), (b - x0) / (x1 - x0), (y1 - e) / (y1 - y0), (y1 - d) / (y1 - y0)) for c, a, b, d, e in B]


@lru_cache(None)
def letters(word):
    """[(n, 2)] simple rings of the word in the unit box, x to the right, y away from the reader."""
    from markings_rules import glyph_shape
    out = []
    for ch, a, b, f, t in layout(word):
        for g in glyph_shape(ch).geoms:
            q = np.asarray(g.exterior.coords)[:-1]
            out.append(np.column_stack([a + q[:, 0] * (b - a), f + q[:, 1] * (t - f)]))
    return out


@lru_cache(None)
def stamp(ch, w, h):
    """A letter w x h pixels of 5 cm as the photo would show it, 1 px of asphalt beside it, 3 px before and behind it."""
    from markings_rules import glyph_shape
    k = 6
    im = np.zeros(((h + 6) * k, (w + 2) * k), np.uint8)
    for g in glyph_shape(ch).geoms:
        q = np.asarray(g.exterior.coords)[:-1]
        p = np.column_stack([(1 + q[:, 0] * w) * k, (3 + (1 - q[:, 1]) * h) * k])
        cv2.fillPoly(im, [np.round(p * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    im = cv2.GaussianBlur(im.astype(np.float32) / 255, (0, 0), 1.4 * k)
    return cv2.resize(im, (w + 2, h + 6), interpolation=cv2.INTER_AREA)


def widths(ch):
    return range(10, 20, 2) if ch.isdigit() else (2, 3) if ch == "I" else range(5, 11)


def table(g, chars, h, ws=None):
    """{(letter, width): agreement with the photo, by the row and column of its top left corner} of a view g, 5 cm a pixel. Bare asphalt
    agrees with nothing."""
    out = {}
    n, m = g.shape
    flat = np.sqrt(np.maximum(cv2.blur(g * g, (9, h)) - cv2.blur(g, (9, h)) ** 2, 0))
    for c in chars:
        for w in ws or widths(c):
            t = stamp(c, w, h)
            v = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)
            i, j = t.shape[0] // 2, t.shape[1] // 2
            v = v * np.minimum(flat[i:i + v.shape[0], j:j + v.shape[1]] / RELIEF, 1)
            r = np.full((n, m), -1, np.float32)
            r[:v.shape[0], 1:1 + v.shape[1]] = cv2.dilate(v, np.ones((3, 1), np.uint8))      # a letter may stand 5 cm off the line: every other row is enough
            out[c, w] = r
    return out


def fit(T, word, rows, whole=False):
    """(agreement, row, last column) of the word where it fits best, its top in one of the rows: every letter in its best width.
    whole: the first column too."""
    R = {k: v[rows[0]:rows[1]:2] for k, v in T.items() if k[0] in word}
    V = np.zeros_like(next(iter(R.values())))
    n = V.shape[1]
    S = np.tile(np.arange(n), (len(V), 1)) if whole else None
    for i, c in enumerate(word):
        N, B = np.full_like(V, -9), S
        if whole:
            B = np.zeros_like(S)
        for w in widths(c):
            a = V + R[c, w]
            for gap in ((1, 2, 3, 4) if c.isdigit() else (1, 2, 3)) if i < len(word) - 1 else (0,):
                e = w + gap
                if whole:
                    B[:, e:] = np.where(a[:, :n - e] > N[:, e:], S[:, :n - e], B[:, e:])
                N[:, e:] = np.maximum(N[:, e:], a[:, :n - e])
        V, S = N, B
    j, i = np.unravel_index(V.argmax(), V.shape)
    return float(V[j, i]) / len(word), 2 * int(j) + rows[0], int(i), int(S[j, i]) if whole else None


def view(canvas, x, y, a, wide, long):
    """Contrast of the photo round (x, y), up = the direction a; and where asphalt or paint is in sight."""
    n, m = int(2 * long / PX), int(2 * wide / PX)
    u, v = np.meshgrid((np.arange(m) + .5) * PX - wide, long - (np.arange(n) + .5) * PX)
    X, Y = x + u * math.sin(a) + v * math.cos(a), y - u * math.cos(a) + v * math.sin(a)
    g = canvas.sample(canvas.lg, X, Y).astype(np.float32) / 45
    open_, road = canvas.quality(X, Y)
    return g - cv2.medianBlur((g * 40).clip(0, 255).astype(np.uint8), 21).astype(np.float32) / 40, open_ & road


def busy(g):
    """How much the brightness changes across the road, over 1.5 x 1.5 m."""
    dx = cv2.absdiff(g[:, 2:], g[:, :-2])
    dx = np.pad(np.minimum(dx, .5), ((0, 0), (1, 1)))
    return cv2.blur(dx, (15, 15))


def hope(T, rows):
    """The agreement of the best letters of a table over the width of a short word."""
    return cv2.blur(np.max(list(T.values()), 0)[rows], (34, 1))[:, 17:-17].max()


def read(canvas, x, y, a, turns, highs, words, reach=REACH, gate=None):
    """{word: (score, a, height, row, last column)}: the best place of every word whose middle lies within REACH before or behind (x, y).
    gate: a view where even the best letter for every column agrees less, over the width of a short word, is not read;
    a few letters in two widths are tried first."""
    best = {words[0]: (0,)}
    for d in turns:
        b = a + math.radians(d)
        g = strip(canvas, x, y, b)
        for h in highs:
            mid = g.shape[0] // 2 - h // 2 - 3
            rows = slice(max(mid - reach, 0), mid + reach + 1)
            if gate and hope(table(g, "EONASRTU", h, (6, 8)), rows) < gate[0]:
                continue
            T = table(g, set("".join(words)), h)
            if gate and hope(T, rows) < gate[1]:
                continue
            for w in words:
                s, j, i, _ = fit(T, w, (max(mid - reach, 0), mid + reach + 1))
                if s > best.get(w, (0,))[0]:
                    best[w] = s, b, h, j, i
    return best


def strip(canvas, x, y, a):
    g, _ = view(canvas, x, y, a, WIDE, HIGH)
    return cv2.resize(g.clip(-.12, .45), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)


def where(canvas, x, y, word, b, h, j):
    """(X, Y, width, height) in metres of a word found by read()."""
    g = strip(canvas, x, y, b)
    _, j, i1, i0 = fit(table(g, set(word), h), word, (j, j + 1), True)
    u, v = (i0 + i1) / 2 * PX / 2 - WIDE, HIGH - (j + 3 + h / 2) * PX / 2
    return x + u * math.sin(b) + v * math.cos(b), y - u * math.cos(b) + v * math.sin(b), (i1 - i0) * PX / 2, h * PX / 2


_G = {}


def spots(canvas, axes):
    """[(x, y, a, half)] of the places of the axes where strokes stand side by side."""
    out = []
    k = np.flatnonzero((axes.X[:, 0] > canvas.x0) & (axes.X[:, 0] < canvas.x1) & (axes.X[:, 1] > canvas.y0) & (axes.X[:, 1] < canvas.y1))
    was = {}
    for i in k:
        key = (axes.road[i], int(axes.s[i] // STEP))
        if key not in was:
            was[key] = i
    for i in was.values():
        out.append((*axes.X[i], math.atan2(axes.T[i, 1], axes.T[i, 0]), min(float(axes.half[i]), 9.0)))
    return out


def _spot(z):
    canvas = _G["canvas"]
    x, y, a, half = z
    wide = half + OUT
    g, road = view(canvas, x, y, a, wide, LONG)
    if road.mean() < .15:
        return []
    b = busy(g.clip(-.1, .4)) * (cv2.blur(road.astype(np.float32), (15, 15)) > .7)
    out = []
    lone, band = b.copy(), int(STEP / 2 / PX) + 3
    lone[:int(LONG / PX) - band] = lone[int(LONG / PX) + band + 1:] = 0
    for _ in range(8):                                     # the busiest places of the view
        _, v, _, (i, j) = cv2.minMaxLoc(lone)
        if v < BUSY:
            break
        lone[max(j - 12, 0):j + 13, max(i - 12, 0):i + 13] = 0
        u, w = (i + .5) * PX - wide, LONG - (j + .5) * PX
        out.append((v, x + u * math.sin(a) + w * math.cos(a), y - u * math.cos(a) + w * math.sin(a), a))
    return out


def ways(axes, x, y, a):
    """The directions a word at (x, y) may be read in: those of the roads round it, both ways."""
    d = np.hypot(axes.X[:, 0] - x, axes.X[:, 1] - y)
    out = [a % math.pi]
    for i in np.flatnonzero(d < ROUND)[np.argsort(d[d < ROUND])]:
        b = math.atan2(axes.T[i, 1], axes.T[i, 0]) % math.pi
        if all(abs((b - o + math.pi / 2) % math.pi - math.pi / 2) > math.radians(9) for o in out):
            out.append(b)
    return [b + t for b in out[:5] for t in (0, math.pi)]


def _word(z):
    """The word at a busy place, read from both sides: [(score, lead, word, x, y, a, w, h, yellow)], at most one."""
    canvas = _G["canvas"]
    _, x, y, a = z[:4]
    near = z[4] if len(z) > 4 else None                    # a word already read stands before or behind it, in the direction a
    _, ok = view(canvas, x, y, a, 1.0, .7)
    if ok.mean() < OPEN:
        return []
    if near:
        at = [(x, y, a)]
    else:
        at = []
        for b in ways(_G["axes"], x, y, a):
            v, w = max((v, w) for w, v in read(canvas, x, y, b, *ROUGH, LETTERS, FAR, GATE).items())
            if v[0] >= HINT:
                at.append((v[0], *where(canvas, x, y, w, *v[1:4])[:2], v[1]))
        at = [p[1:] for p in sorted(at, reverse=True)[:2]]
    R = {}
    for x, y, b in at:
        for hs, words in ((HIGHS, LETTERS), (TALL, SPEEDS))[:2 if near in ZONES else 1]:
            for w, v in read(canvas, x, y, b, TURNS, hs, words).items():
                if v[0] > R.get(w, (0,))[0]:
                    R[w] = (*v, x, y)
    if not R:
        return []
    L = sorted(((v[0] - (0 if w.isdigit() else SHORT / len(w)), w) for w, v in R.items()), reverse=True)
    (s, w), lead = L[0], L[0][0] - L[1][0]
    X, Y, W, H = where(canvas, *R[w][5:], w, *R[w][1:4])
    if _G.get("all"):
        print(f"{X:.1f} {Y:.1f} {W:.1f}x{H:.1f} {near or ''}", [(q, round(v, 2)) for v, q in L[:4]], flush=True)
    if R[w][2] == HIGHS[0] and w not in ZONES:             # only ZONA is painted as low as this: bars of zebras and grain, else
        return []
    if s < FIT or lead < LEAD or view(canvas, X, Y, R[w][1], W / 2 + .1, H / 2 + .1)[1].mean() < OPEN:
        return []
    c = colour(canvas, X, Y)                               # 2: orange, road works
    # deep shade is noise, a coarse photo shows no letters, and between the bars of a yellow crossing stands no word
    dark = float(np.median(canvas.sample(canvas.lg, *np.array([(X + i * .25, Y + j * .25) for i in range(-4, 5) for j in range(-4, 5)]).T))) / 45 < DARK
    if dark and s < SURE or canvas.blur([X], [Y]) or c == 0 and yellow(canvas, X, Y) > .08:
        return []
    return [(s, lead, w, X, Y, R[w][1], W, H, c == 1)] if c < 2 else []


def yellow(canvas, x, y, r=22):
    """The share of yellow within r pixels of (x, y)."""
    c = getattr(canvas, "color", None)
    if c is None:
        return 0.0
    i, j = int((x - canvas.x0) / PX), int((canvas.y1 - y) / PX)
    return float((np.asarray(c[max(j - r, 0):j + r + 1, max(i - r, 0):i + r + 1]) == 1).mean())


def colour(canvas, x, y):
    c = getattr(canvas, "color", None)
    if c is None:
        return 0
    i, j = int((x - canvas.x0) / PX), int((canvas.y1 - y) / PX)
    n = np.bincount(np.asarray(c[max(j - 7, 0):j + 8, max(i - 7, 0):i + 8]).ravel(), minlength=3)
    return 2 if n[2] > .15 * n.sum() else 1 if n[1] > .15 * n.sum() else 0


def place(word, x, y, a, w, h):
    """The rings of the word, w x h m, its middle at (x, y), read by who drives in the direction a."""
    r, f = np.array([math.sin(a), -math.cos(a)]), np.array([math.cos(a), math.sin(a)])
    return [np.array([x, y]) + (q[:, :1] - .5) * w * r + (q[:, 1:] - .5) * h * f for q in letters(word)]


def words(canvas, traces, axes, procs=1, near=None):
    """[{"c", "t": "word", "s", "p"}]: one entry a piece of a letter. traces: not needed.
    near: places (x, y) of arrows, stop lines and give-way signs: words are looked for only round them (AROUND), all roads take hours."""
    _G.update(canvas=canvas, axes=axes)
    P = spots(canvas, axes)
    if near is not None:
        kd = cKDTree(np.asarray(near, float).reshape(-1, 2)) if len(near) else None
        P = [p for p in P if kd is not None and kd.query(p[:2])[0] < AROUND]

    def run(f, Z):
        if procs > 1 and len(Z) > 8:
            with get_context("fork").Pool(procs) as pool:
                return pool.map(f, Z, chunksize=max(len(Z) // (procs * 16), 1))
        return [f(z) for z in Z]
    Z = []
    for z in sorted((z for r in run(_spot, P) for z in r), reverse=True):
        if all(math.hypot(z[1] - o[1], z[2] - o[2]) > .9 for o in Z):
            Z.append(z)
    got, new = [], run(_word, Z)
    while new:
        fresh = []
        for r in sorted((w for q in new for w in q), reverse=True):
            if all(math.hypot(r[3] - o[3], r[4] - o[4]) > 1.1 for o in got):
                got.append(r)
                fresh.append(r)
        new = run(_word, [(1, r[3] + d * math.cos(r[5]) + e * math.sin(r[5]), r[4] + d * math.sin(r[5]) - e * math.cos(r[5]), r[5], r[2])
                          for r in fresh for d, e in NEXT])
    got = [r for r in got if r[2] not in ZONES + tuple(SPEEDS) or
           any((r[2] in ZONES) != (o[2] in ZONES) and o[2] in ZONES + tuple(SPEEDS) and math.hypot(r[3] - o[3], r[4] - o[4]) < 3 for o in got)]
    words.debug = Z, got
    keep = _G.pop("all", None)
    _G.clear()
    if keep:
        _G["all"] = keep
    return [{"c": "y" if r[8] else "w", "t": "word", "s": r[2], "at": [round(r[3], 1), round(r[4], 1)], "p": q.round(2).tolist()} for r in got for q in place(r[2], *r[3:8])]
