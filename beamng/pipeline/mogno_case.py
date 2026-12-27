"""The village of Mogno round Botta's church (step "mogno"): every house on its measured outline and under its measured roof of stone
slabs (dati/mogno_case.json, taken from the finished zone with airolo_misure.py). By hand come the walls: larch logs on a foot of stone,
the granary on its mushroom posts, the mill, the whitewashed and the plastered houses.

Seen on free photos (docs/mogno_foto.md): the numbers 12, 17, 19, 26, 29, 32, 36, 38, 39, 40, 41, 45. ASSUMED: the look of the others,
which no free photo shows from near: they are given the walls of their neighbours.
"""
import math

import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import STONE, box, rect
from airolo_kit import Casa as _Casa
from airolo_kit import Survey
from lavertezzo_kit import Casa as _Lav
from mogno_chiesa import beam
from mogno_kit import ASSI, CALCE, FULL, MOGNO, MURO, PIODE, TRONCHI
from PIL import Image, ImageDraw
from shapely.geometry import Polygon
from stazioni_kit import METAL, PLASTER

ROOF = (236, 234, 230)
OLD, RED, GREY, FRESH = (225, 222, 220), (255, 214, 190), (205, 214, 224), (255, 246, 230)      # how the logs have weathered
WIDE = {2: 4.4, 3: 4.6, 6: 4.2, 26: 3.4, 27: 3.2, 32: 2.6}        # m round these houses the survey has terraces and roofs on posts
KEPT = [((-16707.7, 48623.8), (-16712.3, 48629.9), (-16711.2, 48632.7), (-16706.7, 48636.1), (-16701.2, 48628.7))]      # the flat annex of number 5
LOG = 0.25                                 # one trunk
N, S, E, W = (0, 1), (0, -1), (1, 0), (-1, 0)
SW, SE, NW, NE = (-1, -1), (1, -1), (-1, 1), (1, 1)
BEIGE, WARM, WHITE, STUCCO = (226, 210, 188), (222, 196, 172), (232, 230, 222), (206, 200, 188)

# number: (kind, its front looks to, the rest). Kinds: log (logs on a foot `base` m high of `foot`), calce, muro, plaster (colour)
TABLE = {
    0: ("plaster", W, dict(col=STUCCO, flat=True, base=0.0)),
    1: ("muro", SW, {}), 2: ("plaster", S, dict(col=WHITE, balc=0.7, shut=(110, 66, 44))), 3: ("log", SW, dict(tone=OLD)),
    4: ("plaster", W, dict(col=WARM, balc=0.8, shut=(96, 62, 44))), 5: ("log", W, dict(tone=GREY)), 6: ("plaster", W, dict(col=BEIGE, balc=0.7, shut=(86, 98, 72))),
    7: ("log", W, dict(tone=OLD, foot=CALCE)), 8: ("log", S, dict(tone=RED)), 9: ("log", W, dict(tone=OLD)), 10: ("log", W, dict(tone=GREY)),
    11: ("plaster", W, dict(col=BEIGE, balc=0.6, shut=(104, 66, 46))), 12: ("log", SW, dict(tone=OLD, base=1.5, oven=True)), 13: ("log", W, dict(tone=RED, balc=0.7)),
    14: ("log", S, dict(tone=OLD)), 15: ("log", S, dict(tone=GREY)), 16: ("muro", W, {}), 17: ("log", W, dict(tone=OLD, foot=MURO, base=1.3, wood=True)),
    18: ("plaster", W, dict(col=WHITE, balc=0.8, shut=(120, 60, 44))), 19: ("log", W, dict(tone=OLD, foot=CALCE, base=2.3)), 20: ("muro", W, dict(small=True)),
    21: ("calce", S, dict(small=True)), 22: ("plaster", W, dict(col=WARM, balc=0.7, shut=(92, 70, 50))), 23: ("plaster", W, dict(col=WHITE, balc=0.8, shut=(112, 58, 40))),
    24: ("calce", W, dict(balc=0.6)), 25: ("log", W, dict(tone=OLD)), 26: ("plaster", NW, dict(col=(232, 208, 190), balc=0.55, shut=None, posts=True)),
    27: ("calce", W, dict(balc=0.6, shut=(110, 62, 44))), 28: ("muro", W, dict(small=True)), 29: ("calce", W, dict(mill=True, small=True)),
    30: ("log", W, dict(tone=GREY)), 31: ("log", W, dict(tone=OLD, balc=0.8)), 32: ("plaster", S, dict(col=BEIGE, balc=0.75, shut=None)),
    33: ("log", SW, dict(tone=OLD, foot=MURO)), 34: ("log", S, dict(tone=RED, balc=0.6)), 35: ("log", S, dict(tone=OLD)), 36: ("log", SE, dict(tone=OLD, base=1.0)),
    37: ("calce", W, {}), 38: ("log", E, dict(tone=OLD, base=0.7, glazed=True)), 40: ("log", W, dict(tone=RED, foot=MURO, base=2.4, balc=0.9, wood=True)),
    41: ("calce", E, dict(shut=(122, 56, 42), smooth=True)), 44: ("muro", W, {}), 45: ("muro", W, dict(foot=MURO)), 46: ("muro", W, {}),
}


def pictures(P, rng):
    wood = (98, 68, 46)
    P.put("f_legno", cz.finestra(120, 130, rng, frame=wood, leaves=2, curtain=0.22, trans=0.0, bar=9))
    P.put("f_legno_b", cz.finestra(120, 130, rng, frame=(150, 128, 104), leaves=2, trans=0.4, bar=9))
    P.put("f_casa", cz.finestra(130, 170, rng, frame=(120, 86, 60), leaves=2, trans=0.35, curtain=0.24, bar=9))
    P.put("f_vetrata", cz.finestra(420, 300, rng, frame=(54, 44, 38), leaves=5, trans=0.3, bar=8))
    d0 = Image.new("RGBA", (130, 250), (84, 58, 40, 255))
    d = ImageDraw.Draw(d0)
    for i in range(7):
        c = int(rng.integers(-14, 14))
        d.rectangle([i * 19, 0, i * 19 + 16, 250], fill=(98 + c, 68 + c, 48 + c, 255))
    for y in (40, 190):
        d.rectangle([6, y, 124, y + 16], fill=(74, 50, 34, 255))
    d.rectangle([108, 120, 116, 146], fill=(40, 40, 42, 255))
    P.put("p_legno", d0)
    g = Image.new("RGBA", (90, 90), (18, 18, 20, 255))
    d = ImageDraw.Draw(g)
    for q in (22, 45, 68):
        d.line([(q, 0), (q, 90)], fill=(70, 62, 58, 255), width=4)
        d.line([(0, q), (90, q)], fill=(70, 62, 58, 255), width=4)
    P.put("inferriata", g)
    w = Image.new("RGBA", (300, 200), (30, 24, 20, 255))                       # split wood, its ends outwards
    d = ImageDraw.Draw(w)
    for j in range(13):
        for i in range(19):
            x, y, r = i * 16 + (j % 2) * 8 + rng.integers(-2, 3), j * 16 + rng.integers(-2, 3), rng.integers(6, 9)
            c = int(rng.integers(-24, 24))
            d.regular_polygon((int(x), int(y), int(r)), int(rng.integers(3, 6)), rotation=int(rng.integers(0, 90)), fill=(172 + c, 134 + c, 92 + c, 255), outline=(96, 70, 46, 255))
    P.put("legna", w)
    m = Image.new("RGBA", (160, 160), (0, 0, 0, 0))                            # the millstone
    d = ImageDraw.Draw(m)
    d.ellipse([2, 2, 157, 157], fill=(142, 138, 130, 255))
    for a in np.arange(0, math.pi, math.pi / 8):
        d.line([(80 - 74 * math.cos(a), 80 - 74 * math.sin(a)), (80 + 74 * math.cos(a), 80 + 74 * math.sin(a))], fill=(116, 112, 104, 255), width=3)
    d.ellipse([62, 62, 98, 98], fill=(46, 42, 38, 255))
    P.put("macina", m)


def slopes(T):
    """The measured roof without the ridge cap and the bevelled edges the build adds (narrow steep strips a hand off the slopes)."""
    P = [Polygon(t[:, :2]) for t in T]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    keep, out = [], T.copy()
    for i, t in enumerate(T):
        c = t.mean(0)
        if P[i].area > 0.35 * max(np.hypot(*(t[k] - t[k - 1])[:2]) for k in range(3)):     # no narrow strip: a slope of the house
            keep.append(True)
            continue
        J = [j for j in range(len(T)) if j != i and P[j].area > 3 * P[i].area and P[j].distance(shapely.Point(c[:2])) < 0.05]
        on = lambda j, p: T[j, 0, 2] - ((p[:2] - T[j, 0, :2]) @ n[j][:2]) / n[j][2]
        d = {j: float(c[2] - on(j, c)) for j in J}
        keep.append(not any(0.01 < x < 0.4 for x in d.values()))
        low = [j for j in J if -0.4 < d[j] < -0.01]
        if keep[-1] and low:                                      # a bevel at the verge: up to the slope it belongs to
            out[i, :, 2] = [on(low[0], p) for p in t]
    return out[np.array(keep)]


def filled(T, P):
    """The roof T with what it leaves open over the outline P: there the nearest slope goes on (house 27, the corner of its porch)."""
    G = [Polygon(t[:, :2]) for t in T]
    open_ = Polygon(P).difference(shapely.unary_union([g.buffer(0.01) for g in G]))
    out = list(T)
    for p in sk._polys(open_.buffer(-0.05).buffer(0.05)):
        t = T[int(np.argmin([g.distance(p) - 1e-3 * g.area for g in G]))]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        for q in shapely.constrained_delaunay_triangles(p).geoms:
            c = np.array(q.exterior.coords)[:3]
            out.append(np.c_[c, t[0, 2] - ((c - t[0, :2]) @ n[:2]) / n[2]])
    return np.array(out)


class Tetto(Survey):
    """The measured roof, whose height the walls take from its slopes alone: a sliver of the survey is steeper than any slope, and
    a wall up to its plane stands as a spike through the roof (house 3)."""
    def __init__(self, *a):
        super().__init__(*a)
        L = np.hypot(*np.moveaxis(np.roll(self.T, -1, axis=1) - self.T, 2, 0)[:2]).max(1)
        G = [Polygon(t[:, :2]) for t in self.T]
        self.wide = [(g, p) for g, p, x in zip(G, self.pl, L) if g.area > 0.12 * x]

    def z(self, p, default=None):
        q = shapely.Point(*p[:2])
        d = [(g.distance(q), -(c[0] * p[0] + c[1] * p[1] + c[2])) for g, c in self.wide]
        if not d or min(d)[0] > 0.3:
            return super().z(p, default)
        return max(-z for x, z in d if x <= min(d)[0] + 0.005)


class Baita(_Casa):
    V, F = MOGNO, MOGNO.frame
    ZLO, ZHI = 1160.0, 1204.0
    OVER = 0.35
    HOUSES, YARDS, KEEP, SEED, FLOWERS = TABLE, WIDE, KEPT, 700, (32, 26, 11)      # another village has its own (foroglio_case.py)
    balcony, rail, flue = _Lav.balcony, _Lav.rail, _Lav.flue

    def __init__(self):
        self.kind, self.front, o = self.HOUSES.get(self.N, ("log", S, {}))
        self.o = dict(o)
        self.rng = np.random.default_rng(self.SEED + self.N)
        super().__init__()
        eaves = self.roof.eaves
        self.roof = Tetto(filled(slopes(self.roof.T), self.P), self.OVER, self.near)
        self.roof.eaves = eaves

    def outline(self):
        """The old house with what the level hangs on it (balconies, gutters, roofs on posts), 1.9 m round it or more; not the neighbours."""
        o = Polygon(self.P).buffer(self.YARDS.get(self.N, 1.9))
        near = [Polygon(self.V.uv(*q["poly"])) for k, q in self.V.data()["case"].items() if k != str(self.N) and int(k) not in self.V.made]
        near = [q.buffer(0.12) for q in near if q.distance(o) < 1.0]
        near += [Polygon(self.V.uv(*q)).difference(Polygon(self.P).buffer(0.3)) for q in self.KEEP]
        return o.difference(shapely.unary_union(near))

    # -------------------------------------------------------------- the house
    def draw(self, m, d, A):
        o, P = self.o, gk.ccw(self.P)
        self.P = P
        z0 = self.foot(P)
        Sd = [s for s in gk.sides(P) if s.L > 0.05]
        f = np.asarray(self.front, float) / np.hypot(*self.front)
        self.main = main = max(Sd, key=lambda s: s.L * (s.n @ f > 0.6) * (0.2 + self.free(s)))
        H = [min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92)) for s in Sd if s.L > 2]
        self.eaves = ev = float(np.median([h for h in H if h < 9e8]))
        high = max(self.low_side(s) for s in Sd if s.L > 2)
        low = min(self.low_side(s) for s in Sd if s.L > 2)
        front = self.low_side(main)
        log = self.kind == "log"
        wall = {"log": TRONCHI, "calce": CALCE, "muro": MURO, "plaster": PLASTER}[self.kind]
        foot = o.get("foot", MURO if self.N % 2 else CALCE)
        zb = min(max(front + o.get("base", 0.9), high + 0.25), ev - 0.9) if log else z0
        if not log and self.kind == "plaster" and o.get("base", 0.6):
            zb = front + 0.5
            foot = MURO
        self.zb = zb
        self.tone = {"log": o.get("tone", OLD), "calce": (238, 234, 228) if not o.get("smooth") else (244, 242, 238), "muro": (212, 210, 204), "plaster": o.get("col", WHITE)}[self.kind]
        fc = (206, 204, 198) if foot == MURO else FULL
        for s in Sd:
            shape = self.roof.under(s, z0)
            if not shape.is_valid:
                shape = shape.buffer(0)
            ops, shut = self.openings(s, shape, s is main, log)
            gk.wall(m, d, A, s, shape, ops, self.tone, wall, reveal=0.13, inside=(96, 72, 54) if log else None,
                    zones=self.zones(s, z0, zb, fc, foot), frame=((104, 76, 54), 0.09, ASSI) if log else None,
                    sills=None if log else (188, 184, 176))
            if shut and o.get("shut"):
                for g in shut:
                    _Lav.shutters(self, s, g, o["shut"])
        if log:
            self.corners(Sd)
        self.roof.build(m, PIODE, ROOF if not o.get("flat") else (214, 212, 208), trim=(84, 76, 68), soffit=(96, 74, 56), th=0.18)
        self.rafters(Sd)
        self.dormers(m, d, STONE)
        if not o.get("small") and not o.get("flat"):
            self.chimney()
        if o.get("balc"):
            self.gallery(main)
        self.more(m, d, A)

    def zones(self, s, z0, zb, fc, foot):
        """What of the wall s is not of the house's own stone: [(from, to, colour, material)]."""
        return [(z0, zb, fc, foot)] if zb > z0 + 0.05 else []

    def low_side(self, s):
        return max(self.g(*s.uv(x, 0.5)) for x in (0.4, s.L / 2, s.L - 0.4))

    def openings(self, s, shape, main, log):
        o = self.o
        ops, shut = [], []
        if s.L < 2.2 or not self.free(s):
            return ops, shut
        wall = shape.buffer(-0.22)
        gz = lambda x: max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5))
        top = min(self.roof.near(s, x * s.L) or 9e9 for x in (0.1, 0.9))
        w, h = (0.82, 0.88) if log else (0.9, 1.15)
        if o.get("small"):
            w, h = 0.55, 0.55
        cells = ["f_legno", "f_legno_b", "f_legno"] if log else ["f_casa", "f_legno", "f_casa"]
        if main:                                                  # the door; the ground may climb along the wall
            for x in (0.5, 0.35, 0.62, 0.22, 0.78, 0.12, 0.88):
                r = rect(x * s.L, gz(x * s.L) + 0.12, 1.0 if not o.get("small") else 0.85, 2.0 if not o.get("small") else 1.7)
                if shape.buffer(-0.12).intersection(r).area > 0.99 * r.area:
                    ops.append((r, "p_legno"))
                    break
        if o.get("glazed") and s.L > 3.5 and shape.bounds[3] > self.eaves + 1.2:     # a big window under the gable
            r = rect(s.L / 2, self.eaves - 1.5, min(3.4, s.L - 1.4), 2.1)
            if wall.contains(r):
                ops.append((r, "f_vetrata"))
        n = max(1, int(s.L / (2.6 if log else 2.5)))
        z = top - 0.42 - h
        row = 0
        while row < 4:
            for i in range(n):
                x = (i + 0.5) * s.L / n
                if z < gz(x) + 0.55:
                    continue
                if log and z < self.zb < z + h:                   # not across the edge between the stone and the logs
                    continue
                stone = log and z + h <= self.zb
                r = rect(x, z + (0.2 if stone else 0), *((0.55, 0.5) if stone or (self.kind == "muro" and row) else (w, h)))
                if not wall.contains(r) or any(r.buffer(0.25).intersects(q) for q, _ in ops) or self.rng.random() < (0.2 if main else 0.42):
                    continue
                c = "inferriata" if stone or (self.kind == "muro" and row) or o.get("small") else cells[(i + row + self.N) % 3]
                ops.append((r, c))
                if c != "inferriata":
                    shut.append(r)
            z -= 2.45
            row += 1
        if shape.bounds[3] > top + 1.5:                           # and one high under the gable
            x = shape.exterior.coords[int(np.argmax([p[1] for p in shape.exterior.coords]))][0]
            r = rect(x, shape.bounds[3] - 1.5, 0.6, 0.65)
            if wall.contains(r) and not any(r.buffer(0.25).intersects(q) for q, _ in ops):
                ops.append((r, cells[0]))
        return ops, shut

    def corners(self, Sd, zb=None, P=None):
        """The ends of the trunks that cross at every outer corner."""
        d, zb = self.d, zb or self.zb
        ends = tuple(int(c * k) for c, k in zip(self.tone, (0.62, 0.5, 0.4)))
        for a, b in zip(Sd, [*Sd[1:], Sd[0]]):
            if a.d[0] * b.d[1] - a.d[1] * b.d[0] < 0.5 or a.L < 1 or b.L < 1:
                continue
            zt = min(self.roof.near(a, a.L - 0.1) or -9e9, self.roof.near(b, 0.1) or -9e9) - 0.2
            for i, z in enumerate(np.arange(zb + LOG / 2, zt, LOG)):
                e, o = (a.d, a.n) if i % 2 else (-b.d, b.n)
                c = a.b - o * 0.11
                p, q = (self.F.W(*(c + e * x), z) for x in (-0.05, 0.24))
                d.tube(TRONCHI, [p, q], 0.115, self.tone, 6)
                t = np.array([-e[1], e[0]])
                k = [(c + e * 0.24 + t * 0.115 * math.cos(x), z + 0.115 * math.sin(x)) for x in np.arange(6) * math.pi / 3]
                for i0, i1 in ((1, 2), (2, 3), (3, 4), (4, 5)):
                    d.tri(METAL, [self.F.W(*k[j][0], k[j][1]) for j in (0, i0, i1)], (*e, 0), [(0, 0)] * 3, ends)

    def rafters(self, Sd):
        for s in Sd:
            if s.L < 2.5 or not self.free(s):
                continue
            z = [self.roof.near(s, x * s.L) for x in (0.1, 0.5, 0.9)]
            if None in z or np.ptp(z) > 0.25:                     # only under the eaves, not up the gables
                continue
            n = int(s.L / 0.95)
            for i in range(n + 1):
                x = 0.15 + i * (s.L - 0.3) / n
                zt = (self.roof.near(s, x) or z[1]) - 0.2
                s.box(self.d, x - 0.06, x + 0.06, zt - 0.16, zt, (92, 70, 52), self.OVER - 0.05, 0.0, METAL)

    def chimney(self):
        c = np.array(Polygon(self.P).centroid.coords[0])
        r = self.rng.uniform(-1, 1)
        p = c + 0.22 * r * self.main.d * self.main.L
        zr = self.roof.z(p)
        if zr is not None:
            self.flue(*p, zr - 0.5, max(zr + 0.95, self.roof.T[..., 2].max() + 0.35), 0.62)

    def gallery(self, s):
        """A wooden balcony before the upper storey of the front, where it is over the ground."""
        q = self.o["balc"]
        z = self.eaves - 2.25
        g = max(self.g(*s.uv(x * s.L, 0.6)) for x in (0.2, 0.5, 0.8))
        if z < g + 1.9 or s.L < 3:
            return
        a = s.L * (1 - q) / 2
        self.balcony(s, a, s.L - a, z, 0.95, (112, 78, 54), 0.95, posts=z + 1.9 if self.o.get("posts") else None, flowers=self.N in self.FLOWERS)

    def more(self, m, d, A):
        o, s = self.o, self.main
        if o.get("wood"):                                         # a stack of fire wood against a side wall
            w = max((x for x in gk.sides(self.P) if x is not s and self.free(x)), key=lambda x: x.L, default=None)
            if w is not None and w.L > 3:
                x0, x1 = 0.5, min(w.L - 0.5, 3.4)
                g = min(self.g(*w.uv(x, 0.3)) for x in (x0, x1))
                w.box(m, x0, x1, g - 0.2, g + 1.35, (120, 92, 64), 0.42, 0.02, METAL)
                w.fill(d, A, "legna", box(x0, g, x1, g + 1.33), 0.43)
        if o.get("oven"):                                         # the round-topped oven on the terrace before the house
            q = max(gk.sides(self.P), key=lambda x: -x.n[1])      # to the south: the lane runs close by the front
            p = q.uv(q.L * 0.4, 2.2)
            g = min(self.g(*(p + q)) for q in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
            m.box(MURO, p[0] - 1.0, p[0] + 1.0, p[1] - 0.8, p[1] + 0.8, g - 0.4, g + 1.0, (212, 210, 204), 2.6, skip=("-z",))
            m.box(gk.SMOOTH, p[0] - 1.12, p[0] + 1.12, p[1] - 0.92, p[1] + 0.92, g + 1.0, g + 1.1, gk.hue(gk.SMOOTH, (150, 146, 140)), 2.0)
        if o.get("mill"):
            g = self.g(*s.uv(0.55, 0.3))
            s.fill(d, A, "macina", box(0.05, g + 0.02, 1.05, g + 1.02), 0.16, sk.CUT)
            # the wheel on the side of the stream
            w = max((x for x in gk.sides(self.P) if x.n @ s.n < 0.5 and x.n[1] < 0.6), key=lambda x: x.L, default=None)
            if w is not None:
                c, z = w.uv(w.L * 0.45, 0.45), self.g(*w.uv(w.L * 0.45, 0.45)) + 0.85
                R = 0.95
                for k in range(12):
                    a0, a1 = (2 * math.pi * (k + q) / 12 for q in (0, 1))
                    pt = lambda a, r, y: (*(c + w.d * r * math.cos(a) + w.n * y), z + r * math.sin(a))
                    for y in (-0.22, 0.22):
                        beam(d, ASSI, pt(a0, R, y), pt(a1, R, y), 0.05, 0.12, FULL, (*w.n, 0))
                    beam(d, ASSI, pt(a0, R - 0.1, -0.22), pt(a0, R - 0.1, 0.22), 0.05, 0.22, FULL)
                    if k % 3 == 0:
                        beam(d, ASSI, pt(a0, 0.0, 0.0), pt(a0, R, 0.0), 0.07, 0.07, FULL, (*w.n, 0))
                beam(d, METAL, (*(c - w.n * 0.5), z), (*(c + w.n * 0.35), z), 0.1, 0.1, (60, 54, 48))


class Legnaia:
    """The low shed between the square and the bridge: boards on a foot of stone under rusty sheets, fire wood along its south side."""
    F = MOGNO.frame
    P = np.array(MOGNO.uv((-16677.5, 48543.1), (-16677.2, 48547.5), (-16683.2, 48547.8), (-16683.4, 48543.4)))
    ZLO, ZHI = 1174.0, 1190.0

    def outline(self):
        return Polygon(self.P).buffer(0.8)

    def build(self, A, g):
        m, d, P = self.m, self.d, gk.ccw(self.P)
        G = lambda p: g(p[0] + MOGNO.origin[0], p[1] + MOGNO.origin[1])
        lo, hi = min(map(G, P)), max(map(G, P))
        ze = max(hi + 1.9, 1182.1)
        roof = gk.gable(P, P[1] - P[2] if np.hypot(*(P[1] - P[2])) > np.hypot(*(P[0] - P[1])) else P[1] - P[0], ze, ze + 0.8, over=0.35)
        for s in gk.sides(P):
            zb = hi + 0.35
            ops = [(rect(s.L * 0.5, hi + 0.36, 1.5, 1.7), "p_legno")] if s.n[0] > 0.8 else []
            gk.wall(m, d, A, s, roof.under(s, lo - 0.6), ops, (225, 225, 228), ASSI, reveal=0.08, inside=(96, 72, 54), zones=[(lo - 0.6, zb, (206, 204, 198), MURO)])
            if s.n[1] < -0.8:
                z = min(G(s.uv(x, 0.5)) for x in (0.4, s.L - 0.4))
                s.box(m, 0.4, s.L - 0.8, z - 0.3, z + 1.5, (120, 92, 64), 0.7, 0.02, METAL)
                s.fill(d, A, "legna", box(0.4, z + 0.1, s.L / 2 - 0.2, z + 1.48), 0.71)
                s.fill(d, A, "legna", box(s.L / 2 - 0.2, z + 0.1, s.L - 0.8, z + 1.48), 0.71)
                s.box(m, 0.3, s.L - 0.7, z + 1.5, z + 1.55, (92, 158, 158), 0.8, 0.02, METAL)
        roof.build(m, gk.SHEET, (138, 104, 86), th=0.08, trim=(96, 76, 64), soffit=(110, 88, 70))


class Torba(Baita):
    """The granary beside the square: a whitewashed foot, a floor of trunks on it, short posts with round slabs against the mice, and
    over them the store of logs with a gallery of poles all round."""

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        self.P = P
        self.tone = OLD
        ev = 1185.05
        g = min(self.g(*p) for p in P)
        poly = Polygon(P)
        base, room, deck = (gk.ccw(poly.buffer(-x, join_style="mitre").exterior.coords[:-1]) for x in (0.95, 1.05, 0.15))
        zb = max(self.g(*p) for p in P) + 1.15
        self.main = max(gk.sides(base), key=lambda s: s.n @ np.array([0.98, 0.17]))
        for s in gk.sides(base):
            ops = [(rect(s.L * 0.35, self.g(*s.uv(s.L * 0.35, 0.3)) + 0.05, 0.8, 1.0), "p_legno")] if s is self.main else []
            gk.wall(m, d, A, s, box(0, g - 0.8, s.L, zb), ops, FULL, CALCE, reveal=0.15)
        m.poly_flat(CALCE, base, zb, True, (200, 198, 192), 3.0)
        t, n = self.main.d, self.main.n
        c = np.array(poly.centroid.coords[0])
        k = lambda s, y: c + s * t + y * n
        zc = zb + 1.02                                            # the floor of the store
        for y in (-1.15, 1.15):                                   # the two sleepers, the four posts with their slabs
            self.trunk([(*k(-1.75, y), zb + 0.13), (*k(1.75, y), zb + 0.13)], 0.15)
            for x in (-1.3, 1.3):
                p = k(x, y)
                m.tube(TRONCHI, [self.F.W(*p, zb + 0.2), self.F.W(*p, zb + 0.72)], 0.13, OLD, 8)
                a = np.linspace(0, 2 * math.pi, 11)[:-1]
                m.prism(MURO, p + 0.34 * np.stack([np.cos(a), np.sin(a)], -1), zb + 0.72, zb + 0.8, (196, 194, 188), 2.6, bottom=True)
        for y in np.linspace(-2.1, 2.1, 4):                       # the beams that carry the gallery
            self.trunk([(*k(-2.3, y), zc - 0.12), (*k(2.3, y), zc - 0.12)], 0.12)
        m.prism(ASSI, deck, zc - 0.02, zc + 0.05, FULL, 2.0, bottom=True)
        Sd = gk.sides(room)
        for s in Sd:
            shape = self.roof.under(s, zc + 0.05)
            ops = [(rect(s.L / 2, zc + 0.15, 0.8, 1.35), "p_legno")] if s.n @ self.main.n < -0.7 else []
            gk.wall(m, d, A, s, shape, ops, OLD, TRONCHI, reveal=0.1, inside=(96, 72, 54))
        self.zb = zc
        self.corners(Sd, zc + 0.05)
        for s in gk.sides(deck):                                  # the gallery: leaning poles and lying rails
            for x in np.linspace(0.05, s.L - 0.05, 5):
                zt = (self.roof.near(s, min(max(x, 0.1), s.L - 0.1)) or ev) - 0.2
                self.pole([(*s.uv(x, -0.02), zc), (*s.uv(x, 0.12), max(zt, zc + 0.8))], 0.045)
            for z in (0.32, 0.62, 0.92):
                self.pole([(*s.uv(-0.1, 0.05), zc + z), (*s.uv(s.L + 0.1, 0.05), zc + z)], 0.04)
        self.roof.build(m, PIODE, ROOF, trim=(84, 76, 68), soffit=(96, 74, 56), th=0.2)

    def trunk(self, P, r):
        self.m.tube(TRONCHI, [self.F.W(*p) for p in P], r, OLD, 8)
        a, b = (np.array(p, float) for p in P)
        e = (b - a) / np.linalg.norm(b - a)
        t = np.array([-e[1], e[0], 0])
        for c, q in ((a, -1), (b, 1)):
            k = [c + r * (t * math.cos(x) + np.array([0, 0, math.sin(x)])) for x in np.arange(8) * math.pi / 4]
            for i in range(1, 7):
                self.d.tri(METAL, [self.F.W(*k[j]) for j in (0, i, i + 1)], e * q, [(0, 0)] * 3, (150, 116, 84))

    def pole(self, P, r):
        self.d.tube(TRONCHI, [self.F.W(*p) for p in P], r, OLD, 5)


def _make(n):
    return type(f"Casa{n}", (Torba if n == 39 else Baita,), {"N": n})


CASE = [*(_make(int(n)) for n in MOGNO.data()["case"]), Legnaia]
MOGNO.made.update(int(n) for n in MOGNO.data()["case"])
