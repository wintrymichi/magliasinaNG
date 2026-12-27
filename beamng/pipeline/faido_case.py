"""The houses of Faido with a face of their own (step "faido"): Casa Selvini and the two other timber houses, the Oratorio Festivo, the
unfinished shell, the shop with the big letters, the villa, the Casa comunale, the bank and the café on Piazza Franscini, the
hotel, the Palazzo patriziale, the post office, the court and the supermarket; the monument to Stefano Franscini, the paving
and what stands on the squares. Looks from the photos of docs/faido_foto.md, every name of a company a parody."""
import biasca_paese as bp
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import METAL, PIODE, SLATE, STONE, TILES, Side, box, rect
from airolo_paese import IRON
from airolo_portale import BETON
from biasca_paese import band, bays, grooves
from faido_kit import ACCIOTTOLATO, FAIDO, LEGNO, Casa, drape, loft
from faido_paese import BROWN, GREEN, GREY, PALE, ROOFS, House, N, S
from gottardo_kit import RUBBLE, SMOOTH, hue
from shapely.geometry import Point, Polygon
from stazioni_kit import CUT, PLASTER, arch, pl

GRAN = (164, 158, 148)
WOOD, WOOD_D, WOOD_L = (72, 56, 45), (54, 42, 34), (142, 96, 62)


class Palazzo(bp.Palazzo):
    V, F = FAIDO, FAIDO.frame
    ZLO, ZHI = 690.0, 770.0
    ROOFS = ROOFS

    def street(self, s, code):
        return []


# ------------------------------------------------------------------ timber houses
class Legno(Palazzo):
    """A masonry foot of the height H, over it log walls that stand out by JET, more with every storey."""
    WALL, FRONT, H, JET = (206, 200, 188), S, 3.1, 0.28
    STOREY = 2.45
    OPT = dict(roof=(PIODE, (112, 106, 98)), over=1.0)
    ROWS = 3                    # storeys of logs
    FRAMES, LEAF = (196, 188, 172), WOOD_L

    def draw(self, m, d, A):
        self.low = max(self.g(*s.uv(x, 0.5)) for s in gk.sides(self.P) for x in (0.3, s.L / 2, s.L - 0.3) if self.look_(s) > 0.7) + self.H
        super().draw(m, d, A)

    def look_(self, s):
        return s.n @ np.asarray(self.FRONT, float) / np.hypot(*self.FRONT)

    def side(self, m, d, A, s, shape, main, mat, look):
        self.main, self.look = main, look
        g, low = max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)), self.low
        free = self.free(s)
        foot = shape.intersection(box(-9, 0, 99, low))
        ops = [q for q in (self.ground_openings(s, g) if free else []) if foot.buffer(-0.02).contains(q[0]) and self.over(s.uv(q[0].centroid.x, 0.4)) < q[0].bounds[1]]
        gk.wall(m, d, A, s, foot, ops, self.wall, PLASTER, reveal=0.25, frame=(GRAN, 0.14, SMOOTH) if main else None)
        self.stone(m, d, s, foot, ops, g)
        n = 0
        while low + n * self.STOREY < shape.bounds[3]:            # one ring of logs over the other
            z0, z1 = low + n * self.STOREY, low + (n + 1) * self.STOREY
            n += 1
            top = n >= self.ROWS
            o = self.JET * (min(n, 2) if free else 0) * (1.0 if main else 0.35)
            q = shape.intersection(box(-9, z0, 99, 9999 if top else z1))
            if q.is_empty:
                break
            w = [p for p in (self.windows(s, z0, n, main) if free else []) if shape.buffer(-0.12).contains(p[0]) and self.over(s.uv(p[0].centroid.x, 0.4)) < p[0].bounds[1]]
            gk.wall(m, d, A, s, q, w, WOOD, LEGNO, reveal=0.16, inside=WOOD_D, o=o)
            for p, c in w:
                self.window(d, A, s, p, c, o)
            if o:
                s.box(d, 0, s.L, z0 - 0.02, z0 + 0.24, hue(LEGNO, WOOD_D), o + 0.05, 0.0, LEGNO)
                for x in np.arange(0.35, s.L - 0.2, 0.62):        # the beams' ends under the jetty
                    s.box(d, x - 0.09, x + 0.09, z0 - 0.24, z0 - 0.02, hue(LEGNO, WOOD_D), o + 0.02, -0.02, LEGNO)
            if free and s.L > 4:                                  # the crossed ends of the logs
                k = min(z1 if not top else 9999, min(shape.exterior.interpolate(shape.exterior.project(Point(x, 9999))).y for x in (0.3, s.L - 0.3)), self.eaves + 0.2)
                for x in ([0.16, s.L - 0.16] + ([s.L / 2] if main else [])):
                    for z in np.arange(z0 + 0.1, k - 0.25, 0.4):
                        s.box(d, x - 0.11, x + 0.11, z, z + 0.2, hue(LEGNO, WOOD), o + 0.17, o - 0.02, LEGNO)
            if top:
                break
        if main:
            self.dress(m, d, A, s, shape, ops, g, main)

    def window(self, d, A, s, p, c, o):
        x0, z0, x1, z1 = p.bounds
        s.plate(d, p.buffer(0.09, join_style="mitre").difference(p), pl(self.FRAMES), o, o + 0.06)
        if self.LEAF and c != "fin_p":
            w = (x1 - x0) / 2 + 0.05
            for a in (x0 - 0.1 - w, x1 + 0.1):
                if 0.3 < a and a + w < s.L - 0.3:
                    s.box(d, a, a + w, z0 - 0.02, z1 + 0.02, self.LEAF, o + 0.09, o + 0.03, METAL)
                    s.fill(d, A, "anta", box(a, z0 - 0.02, a + w, z1 + 0.02), o + 0.096, "mp_kit_tinta", col=self.LEAF)

    def stone(self, m, d, s, foot, ops, g):
        pass

    def windows(self, s, z, n, main):
        if s.L < 2.5:
            return []
        k = max(1, int(s.L / 2.9))
        return [(rect(x, z + 0.75, 0.85, 1.15), "fin") for x in bays(s.L, k, 0.5)]

    def ground_openings(self, s, g):
        return []


class Selvini(Legno):
    """Casa Selvini (1582), Via San Gottardo 36: stone foot with the granite portal, three storeys of logs under the gable, the three
    reliefs of 1582 under the windows, the carved band."""
    N, FRONT, H, STOREY = 175, S, 3.3, 2.3
    WALL = (168, 160, 146)

    def ground_openings(self, s, g):
        if not self.main:
            return [(rect(x, g + 1.0, 0.8, 1.0), "persiana_b") for x in bays(s.L, max(1, int(s.L / 4.5)), 0.6)] if s.L > 3 else []
        L = s.L
        return [(arch(0.3 * L, g + 0.1, 1.15, 2.35), "porta_l"), (rect(0.12 * L, g + 1.0, 0.8, 1.05), "persiana_b"), (rect(0.52 * L, g + 1.0, 0.8, 1.1), "persiana_b"),
                (rect(0.7 * L, g + 0.95, 0.85, 1.15), "persiana_b"), (rect(0.87 * L, g + 0.95, 0.85, 1.15), "persiana_b")]

    def windows(self, s, z, n, main):
        if s.L < 2.5:
            return []
        if not main:
            return [(rect(x + q, z + 0.85, 0.62, 1.0), "fin") for x in bays(s.L, max(1, int(s.L / 4.6)), 0.4) for q in (-0.42, 0.42)]
        X = {1: (0.13, 0.38, 0.62, 0.87), 2: (0.13, 0.38, 0.62, 0.87), 3: (0.36, 0.64)}.get(n, ())
        out = [(rect(f * s.L + q, z + (0.85 if n < 3 else 0.6), 0.62, 1.0), "fin") for f in X for q in (-0.4, 0.4)]
        return out + ([(rect(s.L / 2, z + 2.25, 0.6, 0.75), "fin_p")] if n == 3 else [])

    def window(self, d, A, s, p, c, o):
        x0, z0, x1, z1 = p.bounds
        s.plate(d, p.buffer(0.07, join_style="mitre").difference(p), pl((186, 176, 158)), o, o + 0.05)
        if c == "fin":                                            # one leaf at the outer side of each pair
            x, w = (x0 + x1) / 2, 0.34
            pair = min((abs(x - q), q) for q in self.centres(s))[1]
            a = x0 - 0.08 - w if x < pair else x1 + 0.08
            s.box(d, a, a + w, z0, z1, (166, 104, 62), o + 0.08, o + 0.02, METAL)
            s.fill(d, A, "anta", box(a, z0, a + w, z1), o + 0.086, "mp_kit_tinta", col=(176, 110, 66))

    def centres(self, s):
        return [f * s.L for f in (0.13, 0.36, 0.38, 0.62, 0.64, 0.87)] if self.main else bays(s.L, max(1, int(s.L / 4.6)), 0.4)

    def stone(self, m, d, s, foot, ops, g):
        """The plaster has fallen from the lower half and from the corners."""
        q = Polygon([(0, 0), (s.L, 0), (s.L, g + 2.6), (0.93 * s.L, g + 1.7), (0.8 * s.L, g + 0.7), (0.55 * s.L, g + 0.95), (0.4 * s.L, g + 0.5), (0.2 * s.L, g + 1.1), (0.05 * s.L, g + 2.1), (0, g + 2.9)])
        q = q.intersection(foot).difference(shapely.unary_union([o.buffer(0.16) for o, _ in ops])) if ops else q.intersection(foot)
        s.plate(d, q, hue(RUBBLE, (134, 128, 116)), 0.0, 0.02, RUBBLE, 3.0)

    def dress(self, m, d, A, s, shape, ops, g, main):
        x, L = 0.3 * s.L, s.L
        s.archivolt(d, x, g + 0.1, 1.15, 2.35, hue(SMOOTH, GRAN), 0.24, 0.1, key=True, foot=1.75)
        o = self.JET + 0.03
        z = self.low + 0.27
        s.fill(d, A, "intaglio", box(0.3, z, L - 0.3, z + 0.3), o)      # the carved band
        for f, c in ((0.255, "magi"), (0.5, "crocifisso"), (0.745, "madonna")):
            r = box(f * L - 0.45, self.low + 0.95, f * L + 0.45, self.low + 1.75)
            s.plate(d, r.buffer(0.06, join_style="mitre"), hue(LEGNO, WOOD_D), self.JET, self.JET + 0.06, LEGNO)
            s.fill(d, A, c, r, self.JET + 0.07)
        s.fill(d, A, "san_martino", box(L / 2 - 0.4, self.low + 3.2, L / 2 + 0.4, self.low + 4.1), 2 * self.JET + 0.04)
        for f in (0.03, 0.27, 0.5, 0.73, 0.97):                   # the purlins that carry the roof
            t = f * L
            z = self.roof.near(s, min(max(t, 0.1), L - 0.1))
            d.tube(LEGNO, [d.F.W(*s.uv(t, 0.0), z - 0.34), d.F.W(*s.uv(t, 0.95), z - 0.3)], 0.13, hue(LEGNO, WOOD_D), 6)
            d.tube(LEGNO, [d.F.W(*s.uv(t, 0.3), z - 1.05), d.F.W(*s.uv(t, 0.85), z - 0.42)], 0.08, hue(LEGNO, WOOD_D), 5)
        c = Side(s.uv(L - 0.25, 0.1), s.uv(L - 0.25, 1.0))        # the green oval sign over the corner
        for r in (c, Side(c.b, c.a)):
            r.fill(d, A, "selvini", box(0, self.low - 0.75, 0.9, self.low - 0.15), 0.02, CUT)


class Fioriera(Legno):
    """Via San Gottardo 35: logs with green windows and flower boxes over a white foot with a garage, the long stone stairs."""
    N, FRONT, H, STOREY, ROWS, JET = 169, (0.2, 0.98), 3.0, 2.6, 2, 0.2
    WALL = (228, 224, 212)
    FRAMES, LEAF = (52, 112, 72), None

    def ground_openings(self, s, g):
        if s.L < 4:
            return []
        if self.main:
            return [(rect(0.2 * s.L, g + 0.05, 2.3, 2.1), "garage_b"), (rect(0.5 * s.L, g + 0.95, 0.9, 1.1), "fin"), (rect(0.82 * s.L, g + 0.95, 0.9, 1.1), "fin")]
        return [(rect(x, g + 1.0, 0.9, 1.1), "fin") for x in bays(s.L, max(1, int(s.L / 4)), 0.4)]

    def window(self, d, A, s, p, c, o):
        super().window(d, A, s, p, c, o)
        x0, z0, x1, _ = p.bounds
        s.box(d, x0 - 0.1, x1 + 0.1, z0 - 0.3, z0 - 0.1, (110, 66, 48), o + 0.24, o, METAL)
        s.fill(d, A, "fiori", box(x0 - 0.15, z0 - 0.32, x1 + 0.15, z0 + 0.16), o + 0.26, CUT)

    def dress(self, m, d, A, s, shape, ops, g, main):
        cz.balcony(m, d, A, s, 0.55 * s.L, 0.95 * s.L, self.low + 0.05, 1.0, 1.0, slab=(168, 164, 154), panel=IRON, rail=True)


class Bottega(Legno):
    """Via San Gottardo 12: the dark timber gable over a shop."""
    N, FRONT, H, STOREY, ROWS = 48, (-0.2, -0.98), 3.0, 2.5, 2
    WALL = (214, 204, 184)
    LEAF = (112, 72, 50)

    def ground_openings(self, s, g):
        if self.main:
            return [(rect(0.36 * s.L, g + 0.4, 0.5 * s.L, 2.0), "vetrina_l"), (rect(0.8 * s.L, g + 0.05, 1.05, 2.25), "porta_v")]
        return []

    def dress(self, m, d, A, s, shape, ops, g, main):
        cz.flat_sign(m, d, A, s, 0.4 * s.L, g + 2.46, 2.6, 0.42, "artigiano", 0.06)
        for z in (self.low + 0.05, self.low + 2.55):
            cz.balcony(m, d, A, s, 0.06 * s.L, 0.34 * s.L, z, 0.95, 0.95, slab=(110, 82, 62), panel=IRON, rail=True)


# ------------------------------------------------------------------ Via San Gottardo
class Oratorio(Palazzo):
    """The Oratorio Festivo (1928), Via San Gottardo 43: one storey in salmon with lined walls, a pediment over an arched door at both
    ends, shop windows between them on the raised terrace."""
    N, WALL, FRONT = 133, (226, 164, 116), (0.0, 1.0)
    OPT = dict(roof=(SLATE, (128, 96, 82)), over=0.75, cornice=(206, 178, 146))
    BAY = 4.4

    def openings(self, s, g, main):
        L = s.L
        if L < 5:
            return []
        if main:
            out = [(arch(x, g + 0.35, 2.3, 4.3), "arco_v") for x in (self.BAY / 2, L - self.BAY / 2)]
            X = bays(L - 2 * self.BAY - 0.8, 3)
            return out + [(rect(self.BAY + 0.4 + x, g + 0.8, 2.0, 2.6), "vetrina") for x in X]
        if L < 12:
            return [(arch(L / 2, g + 0.35, 2.2, 4.1), "arco_v")]
        return [(rect(x, g + 1.2, 1.5, 2.2), "fin_g") for x in bays(L, 6)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5:
            return
        white = pl((236, 214, 184))
        grooves(d, s, shape, ops, g + 0.4, 3.9, 0.48, (186, 126, 86), 0.012)
        self.base(d, s, shape, ops, 0.6, (170, 160, 146))
        for q, c in ops:
            if c == "arco_v":
                x0, z0, x1, z1 = q.bounds
                s.archivolt(d, (x0 + x1) / 2, z0, x1 - x0, z1 - z0, white, 0.3, 0.1, foot=0.3)
        B = self.BAY
        for x0 in ((0.0, s.L - B) if main else (s.L / 2 - B / 2,) if s.L < 12 else ()):
            z = self.eaves + 0.05
            for a in (x0, x0 + B - 0.5):
                s.box(d, a, a + 0.5, g - 0.3, z - 0.4, white, 0.16)
            s.box(m, x0 - 0.1, x0 + B + 0.1, z - 0.4, z, white, 0.35)
            t = 1.35
            tri = Polygon([(x0 - 0.1, z), (x0 + B + 0.1, z), (x0 + B / 2, z + t)])
            s.plate(m, tri, pl(self.wall), -1.2, 0.12)
            rim = tri.difference(shapely.affinity.scale(tri, 0.76, 0.7, origin=(x0 + B / 2, z + 0.12)))
            s.plate(d, rim, white, 0.1, 0.3)
            a, b, c = s.uv(x0 - 0.3, 0.45), s.uv(x0 + B + 0.3, 0.45), s.uv(x0 + B / 2, 0.45)
            k = -3.0 * s.n
            for p, sg in ((a, -1), (b, 1)):                       # the little roof behind it
                nn = np.array([*(sg * s.d * t), B / 2])
                m.face(TILES, (*p, z - 0.02), (*c, z + t + 0.12), (*(c + k), z + t + 0.12), (*(p + k), z - 0.02), nn, hue(TILES, (150, 104, 84)), 3.0)
        if main:
            cz.flat_sign(m, d, A, s, s.L / 2, g + 3.65, 4.6, 0.55, "festivo", 0.05)
            s.box(m, B + 0.3, s.L - B - 0.3, g + 3.42, g + 3.56, pl((92, 90, 88)), 0.9)


class Scheletro(Palazzo):
    """Via San Gottardo 32: the house nobody finished: empty windows, two wooden gates, white bricks between them."""
    N, WALL, FRONT = 401, (214, 200, 172), S
    OPT = dict(roof=(SLATE, (112, 98, 90)), over=0.75)

    def openings(self, s, g, main):
        L = s.L
        if L < 5:
            return []
        if not main:
            return [(rect(x, z, 1.5, 1.3), "nero") for x in bays(L, 3, 0.8) for z in (g + 4.3, g + 7.0)] if self.free(s) else []
        out = [(rect(x, z, 1.95, 1.3), "nero") for x in (0.23 * L, 0.55 * L, 0.84 * L) for z in (self.eaves - 1.75, self.eaves - 4.35)]
        return out + [(rect(0.25 * L, g + 0.05, 2.7, 2.35), "portone_v"), (rect(0.84 * L, g + 0.05, 2.3, 2.35), "portone_v")]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if main:
            q = box(0.4 * s.L, g - 0.2, 0.72 * s.L, g + 2.4).intersection(shape)
            s.plate(d, q, pl((206, 204, 194)), 0.0, 0.02)
            for i, z in enumerate(np.arange(g + 0.1, g + 2.35, 0.2)):
                s.panel(d, PLASTER, box(0.4 * s.L, z, 0.72 * s.L, z + 0.02), pl((150, 146, 138)), 0.026)
                for x in np.arange(0.4 * s.L + (0.2 if i % 2 else 0.4), 0.72 * s.L, 0.4):
                    s.panel(d, PLASTER, box(x, z, x + 0.02, min(z + 0.2, g + 2.4)), pl((150, 146, 138)), 0.026)


class Eterea(Palazzo):
    """Via San Gottardo 26: about 1960, grey, loggias with yellow parapets at the left, letters over the green shop."""
    N, WALL, FRONT = 281, (196, 188, 174), (-0.3, -0.95)
    OPT = dict(roof=(SLATE, (112, 106, 100)), over=0.8)

    def openings(self, s, g, main):
        L = s.L
        if L < 4:
            return []
        Z = (self.eaves - 1.95, self.eaves - 4.6)
        if not main:
            return [(rect(x, z, 1.3, 1.4), "fin_b") for x in bays(L, max(1, int(L / 4)), 0.4) for z in Z]
        out = [(box(0.25, z - 0.75, 0.31 * L, z + 1.5), "loggia_s") for z in Z]
        out += [(rect(f * L, z, 1.75, 1.35), "tapparella_b") for f in (0.5, 0.82) for z in Z]
        return out + [(rect(0.16 * L, g + 0.05, 1.5, 2.2), "porta_v"), (rect(0.67 * L, g + 0.12, 0.52 * L, 2.35), "vetrina_v")]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 4:
            return
        q = box(-1, g - 2, s.L + 1, g + 2.75).intersection(shape).difference(shapely.unary_union([o for o, _ in ops]) if ops else Polygon())
        s.plate(d, q, hue(gk.ASHLAR, (126, 122, 114)), 0.0, 0.05, gk.ASHLAR, 3.5)
        if main:
            L = s.L
            for z in (self.eaves - 1.95, self.eaves - 4.6):
                s.box(m, 0.0, 0.33 * L, z - 0.95, z - 0.75, pl((206, 202, 192)), 0.35)
                s.box(d, 0.05, 0.32 * L, z - 0.7, z + 0.1, pl((216, 208, 118)), 0.33, 0.27)
            cz.letters3d(d, A, s, 0.68 * L, g + 2.98, 3.3, 0.44, "eterea", 0.06)
            cz.awning(d, s, 0.4 * L, 0.96 * L, g + 2.72, 0.9, 0.35, (24, 128, 96))


class Villa(Palazzo):
    """Via San Gottardo 1 (about 1890): arched ground floor, framed panels between grey-brown pilasters, the balcony in the middle,
    a front garden behind iron and granite posts."""
    N, WALL, FRONT = 39, (232, 216, 180), (0.35, 0.94)
    SHUT, FRAME = (104, 82, 64), ((206, 192, 164), 0.12, PLASTER)
    OPT = dict(roof=(SLATE, (112, 100, 92)), over=0.85, cornice=(206, 192, 166))

    def openings(self, s, g, main):
        if s.L < 5:
            return []
        n = 3 if main else 4
        g = max(g, self.gmax if hasattr(self, "gmax") else g)
        z = self.eaves
        X = bays(s.L, n, 0.9)
        out = [(arch(x, g + 0.75, 1.35, 2.45), "arco_v") for x in X]
        out += [(rect(x, z - 6.35, 1.05, 1.95), "fin") if not (main and i == 1) else (rect(x, z - 6.95, 1.1, 2.55), "portafin") for i, x in enumerate(X)]
        return out + [(rect(x, z - 2.75, 1.05, 1.75), "fin") for x in X]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5:
            return
        g = max(g, self.gmax)
        light, dark = (236, 224, 196), (190, 164, 124)
        holes = shapely.unary_union([q.buffer(0.62) for q, _ in ops])
        grooves(d, s, shape, ops, g + 0.6, 3.1, 0.46, (196, 178, 142), 0.012)
        self.base(d, s, shape, ops, 0.55, (164, 156, 142))
        z0, z1 = self.eaves - 7.35, self.eaves - 0.35
        band(d, s, z0, 0.22, light, 0.14)
        n = 3 if main else 4
        for i in range(n + 1):                                    # the painted strips
            x = 0.9 + i * (s.L - 1.8) / n
            x = min(max(x, 0.5), s.L - 0.5)
            q = box(x - 0.36, z0 + 0.25, x + 0.36, z1).difference(holes)
            s.plate(d, q, pl(dark), 0.0, 0.02)
            for a, b in ((z0 + 0.6, z0 + 3.1), (z0 + 4.1, z1 - 0.4)):
                s.panel(d, PLASTER, box(x - 0.2, a, x + 0.2, b).buffer(0.0).difference(holes), pl(light), 0.03)
            s.panel(d, PLASTER, Point(x, z0 + 3.6).buffer(0.2, 6).difference(holes), pl(light), 0.03)
        for q, c in ops:
            x0, a, x1, b = q.bounds
            if c in ("fin", "portafin") and b < self.eaves - 3:
                s.box(d, x0 - 0.3, x1 + 0.3, b + 0.2, b + 0.36, pl(light), 0.2)
        if main:
            cz.balcony(m, d, A, s, s.L / 2 - 1.5, s.L / 2 + 1.5, self.eaves - 7.0, 1.1, 1.0, slab=GRAN, panel=IRON, rail=True)


class Patriziale(Palazzo):
    """The Palazzo patriziale, Via San Gottardo 2 (1908), behind its yard: glazed loggias of three bays between two pilasters, two garages."""
    N, WALL, FRONT = 49, (222, 212, 188), (-0.2, -0.98)
    SHUT, FRAME = (110, 86, 66), ((206, 196, 172), 0.14, PLASTER)
    OPT = dict(roof=(TILES, (150, 104, 84)), over=0.8, cornice=(206, 196, 174))

    def openings(self, s, g, main):
        L = s.L
        if L < 5:
            return []
        Z = (self.eaves - 2.4, self.eaves - 5.1)
        if not main:
            return [(rect(x, z, 1.0, 1.6), "fin") for x in bays(L, max(1, int(L / 3.2)), 0.4) for z in Z]
        out = [(rect(f * L, z, 1.05, 1.6), "fin") for f in (0.13, 0.87) for z in Z]
        out += [(rect((0.5 + q) * L, z - 0.25, 0.145 * L, 1.95), "vetrata_b") for q in (-0.157, 0, 0.157) for z in Z]
        return out + [(rect(f * L, g + 0.05, 0.21 * L, 2.15), "garage_b") for f in (0.385, 0.615)] + [(rect(f * L, g + 0.1, 1.0, 2.0), "porta_l") for f in (0.13, 0.87)]

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 5:
            return
        band(d, s, self.eaves - 5.55, 0.18, (206, 196, 172), 0.12)
        band(d, s, self.eaves - 2.8, 0.14, (206, 196, 172), 0.1)
        self.base(d, s, shape, ops, 0.6, (160, 152, 138))
        if main:
            for f in (0.25, 0.75):
                s.box(d, f * s.L - 0.22, f * s.L + 0.22, g, self.eaves - 0.2, pl((206, 196, 172)), 0.12)


# ------------------------------------------------------------------ Piazza Franscini
class Comunale(Palazzo):
    """The Casa patriziale e comunale (1855, 1947): five bays, rustic ground floor with arched windows, blind arches over the first floor,
    the gable with its arched window in the middle of the roof."""
    N, WALL, FRONT = 300, (228, 206, 166), N
    SHUT, FRAME = (176, 186, 184), ((226, 220, 204), 0.12, PLASTER)
    OPT = dict(roof=(TILES, (150, 108, 90)), over=0.75, cornice=(214, 204, 182))

    def openings(self, s, g, main):
        L = s.L
        if L < 4:
            return []
        n = 5 if main else max(1, round(L / 3.6))
        X = bays(L, n, 0.5 if n > 1 else 0.0)
        g = self.gmax if main else max(g, self.gmax - 1.2)
        out = [(arch(x, g + 1.05, 1.1, 1.95), "arco_b") for i, x in enumerate(X) if not (main and i == 2)]
        out += [(rect(x, g + 4.75, 1.1, 1.85), "fin") for x in X] + [(rect(x, self.eaves - 2.45, 1.1, 1.65), "fin_t") for x in X]
        return out + ([(arch(X[2], g + 0.3, 1.5, 2.95), "porta_n")] if main else [])

    SHUTTERED = ("fin", "fin_t")

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 4:
            return
        g = self.gmax if main else max(g, self.gmax - 1.2)
        stone, light = (196, 186, 164), (238, 230, 210)
        holes = shapely.unary_union([q.buffer(0.02) for q, _ in ops])
        s.plate(d, box(0, 0, s.L, g + 3.75).intersection(shape).difference(holes), pl(stone), 0.0, 0.05)
        grooves(d, s, shape, ops, g + 0.55, 3.0, 0.42, (150, 140, 120), 0.056)
        for z, h in ((g + 3.75, 0.2), (self.eaves - 2.95, 0.12)):
            band(d, s, z, h, light, 0.14)
        for q, c in ops:
            x0, z0, x1, z1 = q.bounds
            x = (x0 + x1) / 2
            if c == "fin":                                        # the blind arch over the first floor
                s.plate(d, sk.head_ring(x, z1 - 0.6, 2.3, 1.95, 0.16, 12, 0.0), pl(light), 0.0, 0.07)
                s.panel(d, PLASTER, box(x - 0.2, z1 + 0.35, x + 0.2, z1 + 0.85), pl((206, 190, 158)), 0.02)
            elif c == "arco_b":
                s.archivolt(d, x, z0, x1 - x0, z1 - z0, pl(light), 0.16, 0.08, foot=0.0)
        for a in (0.0, s.L - 0.55):                               # corner strips
            s.box(d, a, a + 0.55, g + 3.95, self.eaves - 0.3, pl(light), 0.05)
        if not main:
            return
        x = s.L / 2
        self.steps(m, s, x, 2.0, g + 0.3, g, 2)
        cz.flat_sign(m, d, A, s, x, g + 3.32, 3.4, 0.34, "comunale", 0.07)
        self.flags(d, A, s, x, g + 4.6, ("bandiera_ti", "bandiera_ch"), 2.5)
        w, z = 4.3, self.eaves - 0.1                              # the gable in the middle
        zt = z + 2.35
        tri = Polygon([(x - w / 2, z), (x + w / 2, z), (x + w / 2, zt), (x, zt + 1.1), (x - w / 2, zt)])
        a = arch(x, z + 0.45, 1.3, 1.75)
        r = Point(x, zt + 0.42).buffer(0.26, 6)
        k = Side(s.uv(0, -0.02), s.uv(s.L, -0.02))
        gk.wall(m, d, A, k, tri, [(a, "arco_b"), (r, "nero")], self.wall, PLASTER, reveal=0.16)
        k.archivolt(d, x, z + 0.45, 1.3, 1.75, pl(light), 0.16, 0.07, foot=0.4)
        k.box(d, x - w / 2 - 0.12, x + w / 2 + 0.12, zt - 0.16, zt, pl(light), 0.2)
        P = [k.uv(x - w / 2, 0.0), k.uv(x - w / 2, -4.6), k.uv(x + w / 2, -4.6), k.uv(x + w / 2, 0.0)]
        for i, q in ((0, -1), (1, 1)):
            e = x + q * w / 2
            m.face(PLASTER, (*k.uv(e, 0.0), z - 0.3), (*k.uv(e, -4.6), z - 0.3), (*k.uv(e, -4.6), zt), (*k.uv(e, 0.0), zt), (*(q * k.d), 0), pl(self.wall), 4.0)
        gk.gable(P, k.n, zt - 0.02, zt + 1.12, 0.35).build(m, TILES, (150, 108, 90), trim=(214, 204, 182), soffit=(196, 186, 166))


class Banca(Palazzo):
    """The bank in the old Albergo Centrale: over the stairs and the canopy three rows of four tall windows, the long curved side along the road."""
    N, WALL, FRONT = 22, (232, 224, 204), (0.35, -0.94)
    OPT = dict(roof=(SLATE, (112, 98, 90)), over=0.95)
    FRAME = ((210, 200, 180), 0.08, PLASTER)

    def openings(self, s, g, main):
        L, z = s.L, self.eaves
        if L < 1.6:
            return []
        if main:
            m = L / 2
            out = [(rect(m + (i - 1.5) * 1.12, z - q, 0.78, h), "fin_g") for i in range(4) for q, h in ((2.0, 1.35), (5.3, 2.1), (8.6, 2.1))]
            return out + [(rect(m, self.gmax + 0.75, 3.6, 2.3), "vetrina_l")]
        n = max(1, int(L / 2.5))
        return [(rect(x, z - q, min(1.25, L - 0.7), 1.4), "fin_g") for x in bays(L, n) for q in (2.1, 5.1, 8.1)] + ([(rect(x, g + 0.5, 1.4, 2.1), "vetrina") for x in bays(L, n)] if L > 3 else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 0.6 if not main else 0.75, (150, 146, 140))
        band(d, s, self.eaves - 3.0, 0.14, (206, 196, 176), 0.1)
        if main:
            x, g = s.L / 2, self.gmax
            cz.flat_sign(m, d, A, s, x, self.eaves - 3.72, 3.6, 0.5, "statto", 0.06)
            s.box(m, x - 2.5, x + 2.5, g + 3.2, g + 3.42, METALLO, 1.5, 0.0, METAL)
            self.steps(m, s, x, 3.8, g + 0.75, g, 5)


METALLO = (74, 78, 82)


class Pedrini(Palazzo):
    """The café on the square: wide windows between light shutters, the long awning over the tables, its name on the board."""
    N, WALL, FRONT = 23, (236, 220, 178), (0.97, -0.25)
    SHUT, FRAME = (214, 216, 208), ((226, 218, 196), 0.09, PLASTER)
    OPT = dict(roof=(SLATE, (112, 98, 90)), over=0.85)
    SHUTTERED = ("fin", "fin_g")

    def openings(self, s, g, main):
        L = s.L
        if L < 3:
            return []
        Z = (self.eaves - 2.2, self.eaves - 4.95)
        if main:
            out = [(rect(f * L, z, w, 1.45), c) for f, w, c in ((0.14, 1.0, "fin"), (0.39, 1.8, "fin_g"), (0.64, 1.8, "fin_g"), (0.87, 1.0, "fin")) for z in Z]
            return out + [(rect(f * L, self.gmax + 0.15, 2.5, 2.35), "vetrina") for f in (0.17, 0.42, 0.83)] + [(rect(0.62 * L, self.gmax + 0.08, 1.3, 2.4), "porta_v")]
        X = bays(L, max(1, int(L / 2.9)), 0.4)
        return [(rect(x, z, 0.95, 1.4), "fin") for x in X for z in Z] + [(rect(x, g + 1.0, 0.95, 1.4), "fin") for x in X]

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 0.6, (168, 160, 146))
        if main:
            g = self.gmax
            cz.flat_sign(m, d, A, s, s.L / 2, g + 2.95, 6.4, 0.5, "pedroni", 0.3)
            cz.awning(d, s, 0.15, s.L - 0.15, g + 2.9, 2.9, 0.45, (238, 196, 42))


class Albergo(Palazzo):
    """The hotel at the corner of Via Ospedale: white, four storeys, balconies on the corner, shops below."""
    N, WALL, FRONT = 390, (236, 230, 214), (-0.68, -0.73)
    OPT = dict(roof=(TILES, (150, 100, 80)), over=0.8, balc=[])
    SHUT = (150, 158, 152)

    def openings(self, s, g, main):
        L = s.L
        if L < 4:
            return []
        Z = [self.eaves - 2.1 - i * 2.75 for i in range(3)]
        X = bays(L, 6 if main else max(1, int(L / 2.7)), 0.5)
        out = [(rect(x, z, 1.0, 1.45), "fin") if not (i in self.french(main) and k < 3) else (rect(x, z - 0.85, 1.05, 2.3), "portafin") for i, x in enumerate(X) for k, z in enumerate(Z)]
        if main:
            out += [(rect(x, self.gmax + 0.25, 2.2, 2.3), "vetrina") for i, x in enumerate(bays(L, 6, 0.4)) if i != 3] + [(rect(bays(L, 6, 0.4)[3], self.gmax + 0.06, 1.4, 2.5), "porta_v")]
        elif self.look(s, (-0.6, 0.8)) > 0.8:
            out += [(rect(x, g + 0.4, 1.9, 2.1), "vetrina") for x in bays(L, 2, 0.4)]
        return out

    @staticmethod
    def french(main):
        return (0, 1) if main else (0,)

    def dress(self, m, d, A, s, shape, ops, g, main):
        if s.L < 4:
            return
        g = self.gmax if main else g
        q = box(0, 0, s.L, self.gmax + 2.95).intersection(shape).difference(shapely.unary_union([o for o, _ in ops]) if ops else Polygon())
        s.plate(d, q, pl((188, 178, 160)), 0.0, 0.035)
        if main:
            X = bays(s.L, 6, 0.5)
            for k in range(3):
                cz.balcony(m, d, A, s, X[0] - 1.1, X[1] + 0.9, self.eaves - 2.1 - k * 2.75 - 0.9, 1.0, 1.0, slab=(206, 200, 188), panel=IRON, rail=True)
            cz.flat_sign(m, d, A, s, 0.6 * s.L, self.gmax + 2.98, 6.2, 0.6, "albergo", 0.08)
            cz.awning(d, s, 0.66 * s.L, 0.97 * s.L, self.gmax + 2.75, 0.9, 0.4, (62, 104, 84))


class Posta(Palazzo):
    """The post office (about 1955): two rows of wide windows with blinds over a long flat canopy."""
    N, WALL, FRONT = 15, (234, 214, 176), (-0.7, 0.72)
    OPT = dict(roof=(SLATE, (118, 104, 96)), over=0.8)
    FRAME = ((224, 214, 192), 0.08, PLASTER)

    def openings(self, s, g, main):
        L = s.L
        if L < 4:
            return []
        X = bays(L, max(1, int(L / 2.9)), 0.4)
        Z = (self.eaves - 2.0, self.eaves - 4.7)
        up = [(rect(x, z, 1.7, 1.4), "fin_r" if (i + k) % 3 else "fin_r2") for i, x in enumerate(X) for k, z in enumerate(Z) if z > g + 3.2]
        if main:
            return up + [(rect(x, self.gmax + 0.2, 2.3, 2.4), "vetrina" if i != len(X) // 2 else "porta_v") for i, x in enumerate(X)]
        return up + ([(rect(x, g + 0.5, 1.8, 2.0), "vetrina") for x in X] if self.look(s, (0.72, 0.7)) > 0.8 else [])

    def dress(self, m, d, A, s, shape, ops, g, main):
        self.base(d, s, shape, ops, 0.6, (160, 152, 140))
        if main:
            g = self.gmax
            s.box(m, 0.0, s.L, g + 2.95, g + 3.2, pl((226, 220, 206)), 2.0)
            for x in np.linspace(0.5, s.L - 0.5, 5):
                p = s.uv(x, 1.8)
                d.tube(METAL, [d.F.W(*p, self.g(*p) - 0.1), d.F.W(*p, g + 2.96)], 0.05, (196, 196, 192), 8)
            r = Side(s.uv(0, 2.0), s.uv(s.L, 2.0))
            r.fill(d, A, "posta", box(0.4, g + 2.96, 2.0, g + 3.19), 0.012)
            cz.flat_sign(m, d, A, s, 0.75 * s.L, g + 3.3, 2.6, 0.55, "posta", 0.08)


class Pretura(Palazzo):
    """Piazza Franscini 3 (1980s): a white block with two rows of small square windows, glass on the ground floor."""
    N, WALL, FRONT = 16, (236, 236, 230), (0.66, 0.75)
    OPT = dict(roof=(SLATE, (128, 122, 114)), over=0.25)

    def openings(self, s, g, main):
        L = s.L
        if L < 4:
            return []
        n = max(2, int((L - 1) / 1.85))
        z = self.eaves
        out = [(rect(x, z - q, 0.95, 1.05), "fin_g") for x in bays(L, n, 0.7) for q in (1.75, 4.45) if z - q > g + 1]
        if self.look(s, (0.66, 0.75)) > 0.8 and z - g > 7.2:
            out += [(rect(x, self.gz(s, x) + 0.15, 2.0, 2.3), "vetrina") for x in bays(L, max(1, int(L / 2.6)), 0.6)]
        return out

    def gz(self, s, x):
        return max(self.g(*s.uv(min(max(x + q, 0.1), s.L - 0.1), 0.5)) for q in (-1, 0, 1))

    def dress(self, m, d, A, s, shape, ops, g, main):
        if main:
            self.flags(d, A, s, s.L * 0.6, self.gmax + 3.0, ("bandiera_ti", "bandiera_ch"), 1.6)
            cz.flat_sign(m, d, A, s, s.L * 0.3, self.gmax + 2.75, 3.4, 0.42, "pretura", 0.05)


class Migros(Palazzo):
    """The supermarket block (1970s): bands of red brick and of white concrete, turquoise shop fronts."""
    N, WALL, FRONT = 14, (228, 226, 218), (0.05, -1.0)
    OPT = dict(roof=(PLASTER, (140, 138, 132)), over=0.1, cornice=(226, 224, 216))

    def rows(self, shape, g):
        return [z for z in np.arange(self.zero(), shape.bounds[3] - 2.3, 3.2)]

    def zero(self):
        return self.g(*Polygon(self.P).centroid.coords[0]) + 0.2

    def openings(self, s, g, main):
        L = s.L
        if L < 3.5:
            return []
        out = []
        for z in np.arange(g + 4.4, self.top_, 3.2):
            out += [(box(a + 0.35, z, b - 0.35, z + 1.35), "nastro") for a, b in zip(np.linspace(0, L, max(1, round(L / 5)) + 1)[:-1], np.linspace(0, L, max(1, round(L / 5)) + 1)[1:])]
        if self.look(s, (0.05, -1.0)) > 0.8 or self.look(s, (-0.05, 1.0)) > 0.8:
            out += [(rect(x, g + 0.1, 3.3, 2.7), "vetrina_t") for x in bays(L, max(1, int(L / 4)), 0.3)]
        return out

    def side(self, m, d, A, s, shape, main, mat, look):
        self.top_ = shape.bounds[3] - 2.0
        super().side(m, d, A, s, shape, main, mat, look)

    def dress(self, m, d, A, s, shape, ops, g, main):
        holes = shapely.unary_union([q for q, _ in ops]) if ops else Polygon()
        for z in np.arange(g + 3.4, shape.bounds[3], 3.2):        # brick under and between the windows
            q = box(0, z, s.L, z + 2.35).intersection(shape).difference(holes)
            s.plate(d, q, pl((156, 84, 62)), 0.0, 0.03)
        if main and s.L > 8:
            cz.flat_sign(m, d, A, s, s.L * 0.5, g + 2.86, 5.2, 0.9, "migrus", 0.12)


# ------------------------------------------------------------------ the squares
class Piazza(Casa):
    """The island of Piazza Franscini: setts, the monument to Stefano Franscini (1896), planters, benches; the café's tables."""
    P = [(90.9, 11.6), (103.0, 6.4), (106.3, 7.0), (91.4, -6.6), (100, -7.2)]
    OLD = []
    ISLAND = [(-6208.9, 53960.6), (-6209.6, 53956.0), (-6209.9, 53952.0), (-6209.4, 53949.0), (-6207.6, 53946.4), (-6204.6, 53944.2), (-6200.6, 53942.9), (-6194.0, 53943.6),
              (-6191.6, 53944.6), (-6191.2, 53945.8), (-6192.6, 53947.2), (-6198.4, 53952.8), (-6203.8, 53957.8)]
    WHERE = (-6205.0, 53946.9)
    PLANTERS = [(-6207.4, 53959.0), (-6203.6, 53955.0), (-6207.0, 53950.8), (-6198.0, 53949.2), (-6201.0, 53945.2), (-6193.4, 53945.0)]

    def outline(self):
        return Polygon(FAIDO.uv(*self.ISLAND)).buffer(0.55, join_style="round", quad_segs=2)

    def build(self, A, g):
        self.g = lambda u, v: g(*self.F.W(u, v, 0.0)[:2])
        self.draw(self.m, self.d, A)

    def draw(self, m, d, A):
        rng = np.random.default_rng(1896)
        drape(m, self.outline(), self.g, (150, 142, 130), up=0.05, kerb=GRAN)
        (u, v), = FAIDO.uv(self.WHERE)
        self.monument(m, d, A, u, v, self.g(u, v))
        for p in FAIDO.uv(*self.PLANTERS):
            z = self.g(*p) + 0.05
            loft(m, SMOOTH, [(*p, z, 0.5, 0.5), (*p, z + 0.5, 0.62, 0.62)], hue(SMOOTH, GRAN), 12)
            m.blob("mp_kit_leaf", m.F.W(*p, z + 0.85), (0.6, 0.6, 0.6), (62, 98, 50), rng, k=6)
        for p, e in (((-6200.4, 53951.0), (0.72, -0.7)), ((-6195.4, 53946.4), (0.72, -0.7))):
            (a, b), = FAIDO.uv(p)
            bench(m, (a, b), e, self.g(a, b) + 0.05)

    def monument(self, m, d, A, u, v, z):
        stone = (214, 210, 200)
        c = hue(SMOOTH, stone)
        ang = np.radians(-28)                                     # he looks down the valley, south-east
        t, n = np.array([np.cos(ang), np.sin(ang)]), np.array([np.sin(ang), -np.cos(ang)])
        z -= 0.25
        for h0, h1, w0, w1 in ((0, 0.45, 1.45, 1.45), (0.45, 0.72, 1.2, 1.2), (0.72, 0.95, 1.0, 1.0), (0.95, 1.35, 0.86, 0.8), (1.35, 1.5, 0.74, 0.68), (1.5, 2.85, 0.6, 0.55),
                               (2.85, 2.98, 0.66, 0.72), (2.98, 3.16, 0.76, 0.68)):
            q = lambda w: [np.array([u, v]) + a * w * t + b * w * n for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for i in range(4):
                a, b, e, f = q(w0)[i], q(w0)[(i + 1) % 4], q(w1)[(i + 1) % 4], q(w1)[i]
                o = (a + b) / 2 - (u, v)
                m.face(SMOOTH, (*a, z + h0), (*b, z + h0), (*e, z + h1), (*f, z + h1), (*(o / np.hypot(*o)), 0.05), c, 2.0)
            r = q(w1)
            m.face(SMOOTH, *[(*p, z + h1) for p in r], (0, 0, 1), c, 2.0)
        s = Side(np.array([u, v]) - 0.62 * n + 0.52 * t, np.array([u, v]) - 0.62 * n - 0.52 * t)
        s = Side(s.a, s.b) if s.n @ -n > 0 else Side(s.b, s.a)
        s.fill(d, A, "lapide", box(0.02, z + 1.62, s.L - 0.02, z + 2.72), 0.005, CUT)
        k = Side(np.array([u, v]) + 0.62 * n - 0.52 * t, np.array([u, v]) + 0.62 * n + 0.52 * t)
        k = k if k.n @ n > 0 else Side(k.b, k.a)
        k.fill(d, A, "lapide", box(0.02, z + 1.62, k.L - 0.02, z + 2.72), 0.005, CUT)
        self.statue(m, u, v, z + 3.16, t, n)

    def statue(self, m, u, v, z, t, n):
        """Bronze: legs, the long open coat, the arm with the scroll, the head with its thick hair."""
        B, D = (104, 88, 70), (72, 62, 52)
        at = lambda a, b: (u + a * t[0] + b * n[0], v + a * t[1] + b * n[1])
        k = 1.22
        for a in (-0.12, 0.12):
            loft(m, METAL, [(*at(a * k, 0.06), z, 0.12 * k, 0.15 * k), (*at(a * k, 0.02), z + 0.1 * k, 0.09 * k, 0.1 * k), (*at(a * k, 0), z + 0.75 * k, 0.11 * k, 0.12 * k)], D, 8)
        loft(m, METAL, [(*at(0, -0.02), z + 0.5 * k, 0.31 * k, 0.24 * k), (*at(0, -0.02), z + 0.95 * k, 0.25 * k, 0.2 * k), (*at(0, 0), z + 1.25 * k, 0.24 * k, 0.17 * k),
                        (*at(0, 0), z + 1.46 * k, 0.26 * k, 0.16 * k), (*at(0, 0), z + 1.56 * k, 0.1 * k, 0.1 * k)], B, 12)
        loft(m, METAL, [(*at(0, 0), z + 1.53 * k, 0.07 * k, 0.07 * k), (*at(0, 0.01), z + 1.63 * k, 0.09 * k, 0.1 * k), (*at(0, 0.02), z + 1.74 * k, 0.115 * k, 0.12 * k),
                        (*at(0, 0), z + 1.84 * k, 0.1 * k, 0.11 * k), (*at(0, 0), z + 1.9 * k, 0.04 * k, 0.04 * k)], B, 10)
        W = m.F.W
        for q, pts in ((1, [(0.26, 0, 1.42), (0.34, 0.02, 1.12), (0.22, 0.3, 1.06)]), (-1, [(-0.26, 0, 1.42), (-0.36, -0.02, 1.1), (-0.34, 0.04, 0.82)])):
            m.tube(METAL, [W(*at(a * k, b * k), z + h * k) for a, b, h in pts], 0.075 * k, B, 8)
        m.tube(METAL, [W(*at(0.06 * k, 0.36 * k), z + 1.05 * k), W(*at(0.36 * k, 0.34 * k), z + 1.1 * k)], 0.045 * k, (122, 106, 86), 8)
        for a in (-0.07, 0.07):                                   # the open front of the coat
            m.tube(METAL, [W(*at(a * k, 0.2 * k), z + 0.55 * k), W(*at(a * k, 0.18 * k), z + 1.4 * k)], 0.03 * k, D, 6)


def bench(m, p, e, z, col=(126, 84, 56)):
    e = np.asarray(e, float) / np.hypot(*e)
    s = Side(np.asarray(p) - 0.9 * e, np.asarray(p) + 0.9 * e)
    for x in (0.2, 1.5):
        cz.bx(m, s, x, x + 0.08, z, z + 0.42, (70, 72, 74), 0.2, -0.2)
    for o in (-0.2, -0.02, 0.16):
        cz.bx(m, s, 0, 1.8, z + 0.42, z + 0.46, col, o + 0.15, o, LEGNO)
    for h in (0.6, 0.76):
        cz.bx(m, s, 0, 1.8, z + h, z + h + 0.11, col, -0.2, -0.24, LEGNO)


class Tavolini(Casa):
    """The two gazebos with the orange chairs before Via San Gottardo 22; the tables of the café on the square."""
    P = [(-172.5, 101.0), (-164.0, 98.0), (-164.0, 94.0), (-172.5, 97.0)]

    def outline(self):
        return Point(*FAIDO.uv((-6469.3, 54045.6))[0]).buffer(0.3)      # nothing of the level stands there

    def draw(self, m, d, A):
        for c, w, col in (((-6469.3, 54046.6), 1.7, (206, 40, 46)), ((-6473.4, 54048.4), 1.3, (242, 206, 52))):
            (u, v), = FAIDO.uv(c)
            t, n = np.array([0.95, -0.31]), np.array([0.31, 0.95])
            z = max(self.g(u + a, v + b) for a in (-w, w) for b in (-w, w))
            q = [np.array([u, v]) + (a * t + b * n) * w for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for p in q:
                m.tube(METAL, [m.F.W(*p, self.g(*p) - 0.1), m.F.W(*p, z + 2.35)], 0.03, (90, 130, 190), 6)
            for i in range(4):
                a, b = q[i], q[(i + 1) % 4]
                o = (a + b) / 2 - (u, v)
                d.tri("mp_kit_tenda", [d.F.W(*a, z + 2.35), d.F.W(*b, z + 2.35), d.F.W(u, v, z + 3.25)], (*o, w), [(0, 0), (1, 0), (.5, 1)], col)
                d.face("mp_kit_tenda", (*a, z + 2.12), (*b, z + 2.12), (*b, z + 2.35), (*a, z + 2.35), (*o, 0), col)
            for a, b in ((-0.5, -0.4), (0.5, 0.4)) if w > 1.5 else ((0, 0),):
                table(m, np.array([u, v]) + (a * t + b * n) * w, self.g, (236, 112, 34))
        for c in ((-6223.6, 53966.4), (-6224.6, 53963.0), (-6225.4, 53959.6)):
            (u, v), = FAIDO.uv(c)
            table(m, np.array([u, v]), self.g, (178, 140, 96))


def table(m, p, g, col):
    z = g(*p)
    m.tube(METAL, [m.F.W(*p, z), m.F.W(*p, z + 0.72)], 0.03, (90, 92, 94), 6)
    loft(m, METAL, [(*p, z + 0.71, 0.38, 0.38), (*p, z + 0.74, 0.38, 0.38)], (226, 224, 216), 12)
    for a in np.radians((20, 110, 200, 290)):
        q = p + 0.72 * np.array([np.cos(a), np.sin(a)])
        e = np.array([-np.sin(a), np.cos(a)])
        s = Side(q - 0.21 * e, q + 0.21 * e)
        k = 1 if s.n @ (q - p) > 0 else -1
        cz.bx(m, s, 0, 0.42, z + 0.42, z + 0.46, col, 0.2, -0.2)
        cz.bx(m, s, 0, 0.42, z + 0.46, z + 0.86, col, 0.2 * k + 0.02, 0.2 * k - 0.02)
        for x in (0.02, 0.36):
            for o in (-0.18, 0.15):
                cz.bx(m, s, x, x + 0.03, z, z + 0.42, (200, 200, 198), o + 0.03, o)


CASE = [Selvini, Fioriera, Bottega, Oratorio, Scheletro, Eterea, Villa, Patriziale, Comunale, Banca, Pedrini, Albergo, Posta, Pretura, Migros]
PROPS = [Piazza, Tavolini]
__all__ = ["BETON", "ACCIOTTOLATO", "CASE", "PROPS", "BROWN", "GREEN", "GREY", "PALE", "STONE"]
