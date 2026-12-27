"""The two medieval stone bridges of Giornico over the arms of the Ticino (step "giornico"): each one a steep humpback on a
single arch, dry walls of gneiss, a ring of thin dressed stones, low parapets, cobbles with a line of flagstones in the middle.
Lines, heights and feet from swisstopo's survey (0.5 m), widths and masonry from the federal inventory of historic roads (IVS TI
402.3), looks from free photos (docs/giornico_foto.md).

Frame of a bridge: u along its axis from the west end, v to the left (north), z absolute.
"""
import math

import numpy as np
import shapely
from breno import Frame
from giornico_kit import LASTRA, MURO, Casa, hue
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon

COBBLE = "mp_road_cobble"                   # the level's own
STONE = (156, 151, 141)
RING = (166, 161, 151)
T = 2.6                                     # m, the tile of the dry wall


class Ponte(Casa):
    """AT, AZ: the axis; DECK: heights of the paving along it; ARCHES: (middle, half span, springing, crown) of the
    openings; HALF: half the whole width; PAR: the parapets (from, to) on the right and on the left."""
    AT, AZ = (0.0, 0.0), 0.0
    DECK = ()
    ARCHES = ()
    HALF, WIDE, HIGH = 1.4, 0.32, 0.6       # half width, a parapet's width and height
    PAR = ((0.0, 30.0), (0.0, 30.0))
    CAP = "slabs"                           # or "edge": thin stones set on edge that stand out
    SPLAY = ()                              # (u, right, left): wider than HALF at the ends
    BED = 374.0
    ZLO, ZHI = 370.0, 392.0
    ROAD = True                             # the paving is ours

    @property
    def F(self):
        a = math.radians(self.AZ)
        return Frame(self.AT, (self.AT[0] + math.cos(a), self.AT[1] + math.sin(a)))

    @property
    def P(self):
        u0, u1 = self.DECK[0][0], self.DECK[-1][0]
        us = np.arange(u0, u1 + 0.01, 1.0)
        return [(u, -self.half(u, -1)) for u in us] + [(u, self.half(u, 1)) for u in us[::-1]]

    GROW = 0.35

    def half(self, u, q):
        if not self.SPLAY:
            return self.HALF
        x, r, lf = np.array(self.SPLAY).T
        return float(np.interp(u, x, r if q < 0 else lf))

    def z(self, u):
        x, z = np.array(self.DECK).T
        return PchipInterpolator(x, z)(u)

    @staticmethod
    def circle(a):
        """(middle, height of the centre, radius) of an arch."""
        s, w, z0, z1 = a
        f = z1 - z0
        R = (w * w + f * f) / (2 * f)
        return s, z1 - R, R

    def bow(self, a, r=0.0, deeper=0.0, n=36):
        """Points (u, z) at r outside the inner line of the arch, from foot to foot."""
        s, zc, R = self.circle(a)
        t = math.acos(max(-1.0, min(1.0, (a[2] - zc) / R))) + deeper
        t = np.linspace(-t, t, n + 1)
        return np.c_[s + (R + r) * np.sin(t), zc + (R + r) * np.cos(t)]

    def opening(self, a):
        p = self.bow(a)
        return Polygon([(p[0][0], self.BED - 9), *p, (p[-1][0], self.BED - 9)])

    # ------------------------------------------------------------ the pieces
    def draw(self, m, d, A):
        rng = np.random.default_rng(self.SEED)
        u0, u1 = self.DECK[0][0], self.DECK[-1][0]
        us = np.unique(np.r_[np.arange(u0, u1, 0.4), u1])
        deck = self.z(us)
        if self.ROAD:
            self.path(m, us, deck, rng)
        holes = shapely.unary_union([self.opening(a) for a in self.ARCHES])
        for q, (p0, p1) in zip((-1, 1), self.PAR):
            self.side(m, us, deck, holes, q, p0, p1)
            self.parapet(m, q, p0, p1, rng)
        for a in self.ARCHES:
            self.arch(m, a, rng)
        self.extra(m, d, A, rng)

    def extra(self, m, d, A, rng):
        pass

    def path(self, m, us, deck, rng):
        """Cobbles, a line of flagstones along the middle."""
        F = 0.42
        for i in range(len(us) - 1):
            a, b, za, zb = us[i], us[i + 1], deck[i], deck[i + 1]
            for q in (-1, 1):
                ha, hb = self.half(a, q) - 0.02, self.half(b, q) - 0.02
                P = [(a, q * F, za), (b, q * F, zb), (b, q * hb, zb), (a, q * ha, za)]
                m.face(COBBLE, *P, (0, 0, 1), (255, 255, 255), uvs=[(x / 2.0, y / 2.0) for x, y, _ in P])
        u = us[0]
        while u < us[-1] - 0.01:
            w = min(float(rng.uniform(0.5, 1.0)), us[-1] - u)
            c = hue(LASTRA, tuple(np.array([150, 146, 138]) * rng.uniform(0.84, 1.08)))
            v0 = float(rng.random())
            a, b = u + 0.012, u + w - 0.012
            P = [(a, -F, float(self.z(a)) + 0.012), (b, -F, float(self.z(b)) + 0.012), (b, F, float(self.z(b)) + 0.012), (a, F, float(self.z(a)) + 0.012)]
            m.face(LASTRA, *P, (0, 0, 1), c, uvs=[(v0, 0), (v0 + w / 2, 0), (v0 + w / 2, F), (v0, F)])
            u += w

    def side(self, m, us, deck, holes, q, p0, p1):
        """The wall of one side: from under the ground (or the bed) to the paving, or to the parapet's head."""
        H = [self.half(u, q) for u in us]
        up = np.where((us >= p0 - 1e-6) & (us <= p1 + 1e-6), self.HIGH - 0.1, 0.0)
        top = deck + up
        g = np.array([min(self.g(u, q * h), self.g(u, q * (h + 0.6))) for u, h in zip(us, H)]) - 0.9
        low = np.minimum(g, deck - 0.4)
        line = [(us[0], low[0])]
        body = Polygon([*zip(us, top), *zip(us[::-1], low[::-1])]).buffer(0).difference(holes)
        cuts = [p for p in us[1:-1][::4]]
        for a, b in zip([us[0], *cuts], [*cuts, us[-1]]):         # in strips: the wall follows a splay
            piece = body.intersection(shapely.box(a, 300, b, 500))
            for poly in getattr(piece, "geoms", [piece]):
                if poly.geom_type != "Polygon" or poly.area < 1e-4:
                    continue
                for t in shapely.constrained_delaunay_triangles(poly.segmentize(1.4)).geoms:
                    p = np.array(t.exterior.coords)[:3]
                    m.tri(MURO, [m.F.W(x, q * self.half(x, q), z) for x, z in p], self.dir(m, (0, q, 0)), [(q * x / T, z / T) for x, z in p], self.tone(p))
        return line

    def tone(self, p):
        """Darker and greener towards the water."""
        z = float(np.mean([x[1] for x in p]))
        t = float(np.clip((z - self.BED - 3.0) / 3.0, 0, 1))
        return hue(MURO, tuple(np.array([122, 122, 108]) * (1 - t) + np.array(STONE) * t))

    def dir(self, m, n):
        t = n[0] * m.F.T + n[1] * m.F.N
        return (*t, n[2])

    def parapet(self, m, q, p0, p1, rng):
        us = np.unique(np.r_[np.arange(p0, p1, 0.5), p1])
        z = self.z(us)
        inn = lambda u: q * (self.half(u, q) - self.WIDE)
        out = lambda u: q * self.half(u, q)
        h = self.HIGH - 0.1
        for i in range(len(us) - 1):
            a, b, za, zb = us[i], us[i + 1], z[i], z[i + 1]
            m.face(MURO, (a, inn(a), za - 0.05), (b, inn(b), zb - 0.05), (b, inn(b), zb + h), (a, inn(a), za + h), (0, -q, 0), hue(MURO, STONE),
                   uvs=[(a / T, za / T), (b / T, zb / T), (b / T, (zb + h) / T), (a / T, (za + h) / T)])
        for u, e in ((p0, -1), (p1, 1)):
            k = float(self.z(u))
            m.face(MURO, (u, inn(u), k - 0.1), (u, out(u), k - 0.1), (u, out(u), k + h), (u, inn(u), k + h), (e, 0, 0), hue(MURO, STONE),
                   uvs=[(0, 0), (0.12, 0), (0.12, 0.24), (0, 0.24)])
        u = p0 - 0.03
        while u < p1 - 0.02:
            slab = self.CAP == "slabs"
            w = min(float(rng.uniform(0.55, 1.25) if slab else rng.uniform(0.1, 0.24)), p1 + 0.03 - u)
            a, b = u + 0.008, u + w - 0.008
            j = float(rng.uniform(-0.012, 0.012) if slab else rng.uniform(-0.03, 0.05))
            o0, o1 = (0.05, 0.05) if slab else (float(rng.uniform(0.04, 0.12)), float(rng.uniform(0.0, 0.05)))
            c = hue(LASTRA, tuple(np.array(STONE) * rng.uniform(0.8, 1.12)))
            za, zb = float(self.z(a)) + h, float(self.z(b)) + h
            t = 0.1 + j
            A0, A1, B0, B1 = out(a) + q * o0, inn(a) - q * o1, out(b) + q * o0, inn(b) - q * o1
            r = float(rng.random())
            f = lambda *p, n: m.face(LASTRA, *p, n, c, uvs=[(r, 0), (r + w / 2, 0), (r + w / 2, 0.2), (r, 0.2)])
            f((a, A0, za - 0.02), (b, B0, zb - 0.02), (b, B0, zb + t), (a, A0, za + t), n=(0, q, 0))
            f((a, A1, za - 0.02), (b, B1, zb - 0.02), (b, B1, zb + t), (a, A1, za + t), n=(0, -q, 0))
            f((a, A0, za + t), (b, B0, zb + t), (b, B1, zb + t), (a, A1, za + t), n=(0, 0, 1))
            f((a, A0, za - 0.02), (b, B0, zb - 0.02), (b, out(b), zb - 0.02), (a, out(a), za - 0.02), n=(0, 0, -1))
            for x, y0, y1, k, e in ((a, A0, A1, za, -1), (b, B0, B1, zb, 1)):
                f((x, y0, k - 0.02), (x, y1, k - 0.02), (x, y1, k + t), (x, y0, k + t), n=(e, 0, 0))
            u += w

    def arch(self, m, a, rng):
        """The vault and its ring of thin dressed stones on both faces."""
        s, zc, R = self.circle(a)
        t1 = math.acos(max(-1.0, min(1.0, (a[2] - zc) / R)))
        big = R > 2.0
        n = max(9, int(2 * t1 * R / (0.21 if big else 0.16)))
        depth = 0.62 if big else 0.32
        t = np.linspace(-t1, t1, n + 1)
        out = 0.03
        p = lambda x, r: (s + (R + r) * math.sin(x), zc + (R + r) * math.cos(x))
        for i in range(n):
            wet = min(p(t[i], 0)[1], p(t[i + 1], 0)[1]) < self.BED + 4.4
            c = hue(LASTRA, tuple(np.array((126, 125, 112) if wet else RING) * rng.uniform(0.8, 1.1)))
            r1 = depth * rng.uniform(0.86, 1.1)
            g0, g1 = t[i] + 0.012 / R, t[i + 1] - 0.012 / R
            u = float(rng.random())
            mid = (t[i] + t[i + 1]) / 2
            Q = [p(g0, 0.0), p(g1, 0.0), p(g1, r1), p(g0, r1)]
            for q in (-1, 1):
                hw = self.half(s, q)
                o = q * (hw + out)
                m.face(LASTRA, *[(x, o, z) for x, z in Q], (0, q, 0), c, uvs=[(0, u), (0, u + 0.1), (r1 / 2, u + 0.1), (r1 / 2, u)])
                for (x0, z0), (x1, z1), e in ((Q[3], Q[2], (math.sin(mid), math.cos(mid))), (Q[0], Q[3], (-math.cos(mid), math.sin(mid))),
                                              (Q[1], Q[2], (math.cos(mid), -math.sin(mid)))):
                    m.face(LASTRA, (x0, q * hw, z0), (x1, q * hw, z1), (x1, o, z1), (x0, o, z0), (e[0], 0, e[1]), c, uvs=[(0, u), (0.1, u), (0.1, u + 0.02), (0, u + 0.02)])
            a0, a1 = p(t[i], 0.0), p(t[i + 1], 0.0)
            wr, wl = self.half(s, -1) + out, self.half(s, 1) + out
            m.face(LASTRA, (a0[0], -wr, a0[1]), (a1[0], -wr, a1[1]), (a1[0], wl, a1[1]), (a0[0], wl, a0[1]), (-math.sin(mid), 0, -math.cos(mid)),
                   tuple(int(x * 0.84) for x in c), uvs=[(0, u), (0, u + 0.1), (wr, u + 0.1), (wr, u)])
        for e in (-1, 1):                                         # the abutments under the springing
            x = s + R * math.sin(e * t1)
            wr, wl = self.half(s, -1), self.half(s, 1)
            z0 = self.BED - 1.0
            m.face(MURO, (x, -wr, z0), (x, wl, z0), (x, wl, a[2]), (x, -wr, a[2]), (-e, 0, 0), hue(MURO, (126, 125, 112)),
                   uvs=[(0, 0), ((wr + wl) / T, 0), ((wr + wl) / T, (a[2] - z0) / T), (0, (a[2] - z0) / T)])


class PontOvest(Ponte):
    """The narrow bridge from the west bank to the chapel."""
    AT, AZ, SEED = (-447.51, 45627.31), 35.5, 1102
    DECK = ((-0.5, 384.72), (0.6, 384.88), (2.0, 385.16), (4.0, 385.58), (6.0, 385.98), (8.0, 386.3), (10.0, 386.52), (11.2, 386.57), (13.0, 386.48), (15.0, 386.32),
            (17.0, 386.16), (20.0, 385.93), (23.0, 385.64), (26.0, 385.34), (28.5, 385.13), (30.0, 385.05))
    ARCHES = ((10.9, 6.6, 379.2, 385.75),)
    HALF = 1.36
    PAR = ((2.2, 28.8), (2.4, 28.8))
    CAP = "edge"


class PontEst(Ponte):
    """The wider bridge from the village to the island."""
    AT, AZ, SEED = (-374.03, 45617.85), 5.0, 1101
    DECK = ((1.0, 384.66), (4.0, 385.02), (8.0, 385.62), (12.0, 386.22), (16.0, 386.86), (18.0, 387.05), (20.0, 386.86), (22.0, 386.6), (25.0, 386.15), (28.0, 385.6),
            (31.0, 384.96), (34.0, 384.3), (37.4, 383.63))
    ARCHES = ((16.6, 7.9, 378.3, 386.2),)
    HALF = 1.46
    PAR = ((3.0, 33.5), (4.5, 33.5))


class PontStazione(Ponte):
    """The road bridge of Via Stazione, two wide stone arches: the level's paving and lanes stay, the walls, the vaults, the pier
    and the parapets are new."""
    AT, AZ, SEED = (-528.0, 45692.0), 26.0, 1103
    DECK = ((19.0, 398.68), (22.0, 398.66), (28.0, 398.6), (34.0, 398.57), (40.0, 398.58), (46.0, 398.62), (52.0, 398.66), (58.0, 398.71), (64.0, 398.75),
            (70.0, 398.78), (76.0, 398.81), (82.0, 398.81), (88.0, 398.79), (95.0, 398.75))
    SPLAY = ((19.0, 3.64, 2.4), (22.0, 3.74, 2.14), (28.0, 3.64, 2.14), (34.0, 3.4, 1.84), (46.0, 3.36, 1.82), (58.0, 3.44, 1.74), (70.0, 3.5, 1.66), (82.0, 3.54, 1.62), (95.0, 3.74, 1.64))
    ARCHES = ((41.0, 14.0, 388.0, 397.4), (73.5, 14.0, 388.0, 397.4))
    HIGH, WIDE = 1.0, 0.36
    PAR = ((19.0, 95.0), (19.0, 95.0))
    BED = 380.0
    ZLO, ZHI = 376.0, 402.0
    ROAD = False


PIECES = (PontOvest, PontEst, PontStazione)


def old_bridges(c, group):
    """The level's footbridges, their piers, railings and paint (centroids or vertices c)."""
    c = np.asarray(c)
    k = np.zeros(c.shape[:-1], bool)
    for B in PIECES:
        b = B()
        u, v = b.F.uv(c)
        u0, u1 = b.DECK[0][0], b.DECK[-1][0]
        if B.ROAD:
            k |= (u > u0) & (u < u1) & (np.abs(v) < 2.6) & (c[..., 2] < 388.0)
        else:                                                    # only what is under the paving and the parapets
            x, r, lf = np.array(B.SPLAY).T
            z = c[..., 2] - b.z(np.clip(u, u0, u1))
            k |= (u > u0) & (u < u1) & (v > -np.interp(u, x, r) - 0.5) & (v < np.interp(u, x, lf) + 0.5) & (c[..., 2] > 379.0) & ((z < -0.08) | (z > 0.1) & (z < 1.3))
    return k
