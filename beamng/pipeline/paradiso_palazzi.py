"""The buildings of Paradiso's lake front by hand (step "paradiso"): the green glass block, the house with the arcade, the
old hotel with the red turret, the flats with the glass balconies, the two houses of the big hotel and the new block on
the water. Outlines and heights from the survey and the orthophoto, looks from free street photos (docs/paradiso_foto.md).
Every name on a sign is a parody."""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from salvatore_kit import (ATLAS, CONCRETE, CUT, METAL, PLASTER, SMOOTH, TILES, Polygon, Side, bars_rail, beam, box, gg, glass_rail, hue, pl, place, rect,
                           slab, windows)
from stazioni_kit import arch

G0 = 272.8                                                 # the lake road
WHITE, STONE = (238, 238, 234), (196, 194, 186)


def by(P, way):
    """The sides of the outline that look towards `way`."""
    w = np.asarray(way, float) / np.hypot(*way)
    return [s for s in gk.sides(P) if s.n @ w > 0.75]


def curtain(m, A, s, z0, z1, mod, cells, rng, a=0.0, b=None, o=0.0):
    """A glass front: one picture for each bay of about `mod` metres."""
    b = s.L if b is None else b
    n = max(1, int(round((b - a) / mod)))
    X = np.linspace(a, b, n + 1)
    for x0, x1 in zip(X[:-1], X[1:]):
        s.fill(m, A, cells[int(rng.integers(len(cells)))], box(x0, z0, x1, z1), o)


# ================================================================== the glass block
VC, _, vuv = place((5975.0, 225.0), 262.0, 316.0)


class Vetro(VC):
    """Ten floors of green glass between white slabs, the round corner to the north, four stacks of balconies on the lake side."""
    E0, E1 = 10.75, 7.9                                     # the front and the back of the balconies
    BAYS = ((11.8, 18.5), (-6.8, 2.3), (-23.4, -14.0), (-34.5, -30.0))
    CURVE = vuv((5985.75, 248.5), (5984.9, 252.0), (5983.0, 255.4), (5980.4, 258.2), (5977.2, 260.2), (5973.6, 261.0), (5970.4, 260.6), (5968.0, 259.7))
    WEST = vuv((5940.9, 249.4), (5944.5, 229.2), (5961.0, 235.6), (5963.2, 226.0), (5963.2, 190.5))
    P = vuv((5963.2, 190.5), (5987.1, 190.5), (5987.4, 249.0), (5986.0, 253.8), (5983.4, 258.4), (5979.4, 261.8), (5974.6, 263.6), (5970.0, 263.2), (5966.6, 262.0),
            (5939.8, 251.9), (5944.5, 229.0), (5961.0, 235.6), (5963.2, 226.0))
    MORE = (vuv((5983.0, 252.0), (5989.0, 252.0), (5989.0, 258.0), (5984.0, 261.0)),)
    GROW = 2.6

    def draw(self, m, d, A):
        rng = np.random.default_rng(5)
        cells = ("v_a", "v_b", "v_a", "v_c", "v_d")
        z0, zp, zt = G0 - 0.1, 283.6, 308.3
        # the lower part: shops behind white columns, two floors of glass over them
        for s in gk.sides(self.P):
            lake = s.n[0] > 0.3 or s.n[1] > 0.3
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.2, s.L / 2, s.L - 0.2)) - 0.8
            s.panel(m, PLASTER, box(0, low, s.L, z0 + 0.45), pl(STONE), 0.0)
            curtain(m, A, s, z0 + 0.45, 276.85, 3.4 if s.L > 4 else s.L, ("v_neg1", "v_neg2", "v_neg3"), rng) if lake else s.panel(m, PLASTER, box(0, z0 + 0.45, s.L, 276.85), pl(STONE))
            for z in (276.85, 280.2):
                curtain(m, A, s, z + 0.35, z + 3.35, 3.4 if s.L > 4 else s.L, cells, rng)
                s.box(m, -0.02, s.L + 0.02, z, z + 0.36, WHITE, 0.16, 0.0, METAL)
            s.box(m, -0.02, s.L + 0.02, zp - 0.05, zp + 0.35, WHITE, 0.2, 0.0, METAL)
            if lake and s.L > 6:
                for x in np.arange(1.7, s.L, 5.1):
                    p = s.uv(x, 0.35)
                    m.tube(METAL, [m.F.W(*p, low + 0.5), m.F.W(*p, 276.9)], 0.24, (226, 228, 226), 12)
        slab(m, Polygon(self.P), zp + 0.3, 0.3, (176, 178, 172))
        # the upper floors with the stacks cut in
        E = [(self.E0, -34.5)]
        for a, b in sorted(self.BAYS):
            E += [(self.E0, a), (self.E1, a), (self.E1, b), (self.E0, b)]
        E = [p for i, p in enumerate(E) if i == 0 or p != E[i - 1]][1:]
        U = [self.WEST[-1], *E, *self.CURVE, *self.WEST[:-1]]
        n = 7
        h = (zt - zp - 0.35) / n
        for s in gk.sides(U):
            if s.L < 0.05:
                continue
            for i in range(n):
                z = zp + 0.35 + i * h
                curtain(m, A, s, z + 0.34, z + h, 3.35 if s.L > 4 else s.L, cells, rng)
                s.box(m, -0.02, s.L + 0.02, z, z + 0.35, WHITE, 0.16, 0.0, METAL)
            s.box(m, -0.02, s.L + 0.02, zt, zt + 0.5, WHITE, 0.2, -0.3, METAL)
        top = Polygon(gk.ccw(U))
        sk.m_flat(m, "bld_roof_flat", top.buffer(-0.25), zt + 0.12, (150, 150, 146), 4.0)
        steel = (206, 212, 214)
        for a, b in self.BAYS:
            for i in range(n):
                z = zp + 0.35 + i * h
                m.box(METAL, self.E1, self.E0 + 0.55, a, b, z + 0.12, z + 0.34, (226, 228, 226))
                glass_rail(m, d, [(self.E0 + 0.5, a + 0.05), (self.E0 + 0.5, b - 0.05)], z + 0.34, 1.05, (150, 200, 194), steel)
            for v in (a + 0.06, (a + b) / 2, b - 0.06):
                m.box(METAL, self.E0 + 0.38, self.E0 + 0.52, v - 0.07, v + 0.07, zp + 0.3, zt + 2.6, steel, skip=("-z",))
                m.tube(METAL, [m.F.W(self.E0 + 0.45, v, zt + 2.6), m.F.W(self.E0 + 0.45, v, zt + 5.0)], 0.03, steel, 5)
                beam(m, (self.E0 + 0.45, v, zt + 2.55), (self.E1 - 1.5, v, zt + 2.55), 0.1, 0.14, steel)
            for z in (zt + 2.62,):
                slab(m, box(self.E1 - 1.5, a, self.E0 + 0.6, b), z + 0.06, 0.05, (128, 176, 190))
            for q in np.linspace(a, b, 5)[1:-1]:
                beam(d, (self.E0 + 0.55, q, zt + 2.7), (self.E1 - 1.5, q, zt + 2.7), 0.05, 0.05, steel)
        # the gardens and glass houses on the roof
        for u, v, a, b, k in ((-6, 20, 5, 7, 3.0), (-20, 16, 7, 5, 2.4), (-3, -8, 4, 5, 2.6), (-6, -26, 5, 4, 2.6)):
            m.box(PLASTER, u - a / 2, u + a / 2, v - b / 2, v + b / 2, zt + 0.1, zt + k, pl((206, 208, 204)), 4.0, skip=("-z",))
        for i in range(12):
            v = -31 + i * 4.6
            m.box("mp_kit_leaf", -10.6, -9.6, v, v + 3.2, zt + 0.1, zt + 1.0 + 0.4 * (i % 3), (64, 92, 50), skip=("-z",))


# ================================================================== the row on the road: arcade, old hotel, flats
RC, RX, ruv = place((6025.0, 160.0), 262.0, 312.0)
CREAMY, TRIM = (238, 210, 152), (226, 230, 234)


class Portici(RC):
    """The corner house: an arcade on round columns before the bank, its terrace with the iron railing over it, two floors,
    the attic with the small gable and the urns to the north."""
    DEEP = 2.0
    P = ruv((6006.2, 169.6), (6021.6, 173.0), (6008.9, 194.6), (6001.0, 191.6))
    GROW = 2.6

    def draw(self, m, d, A):
        P, fl = gk.ccw(self.P), 272.85
        ze = 286.4
        roof = gk.eaves(P, ze, 0.45, 0.85)
        for s in gk.sides(P):
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L / 2, s.L - 0.3)) - 0.9
            road, head, back = s.n[0] > 0.7, s.n[1] > 0.7, s.n[0] < -0.7
            n = max(1, int(round(s.L / 3.45)))
            ops, X = [], [s.L * (i + 0.5) / n for i in range(n)]
            if road or head:
                ops += [(rect(x, fl + 0.75, 1.9, 2.6), "vetrina_a" if i % 2 else "vetrina_b") for i, x in enumerate(X)] if road else [(rect(s.L / 2, fl + 0.02, 3.4, 3.3), "vetrina_b")]
            else:
                ops += windows(s, fl + 1.0, n, 1.2, 1.8, "pers_v")
            for z, h in ((278.15, 2.3), (281.75, 2.2)):
                ops += [(rect(x, z, 1.2, h), "fin_g" if (road or head) and k % 3 else "pers_g") for k, x in enumerate(X)]
            if not head:
                ops += [(rect(x, 285.05, 0.9, 0.75), "fin_c") for x in X]
            gk.wall(m, d, A, s, roof.under(s, low, 0.12), ops, CREAMY, PLASTER, reveal=0.24, zones=((low, 277.25, TRIM, PLASTER),))
            for g, _ in ops:
                x0, z0, x1, z1 = g.bounds
                if 277 < z0 < 285:
                    s.plate(d, box(x0 - 0.16, z0 - 0.05, x1 + 0.16, z1 + 0.16).difference(g), pl(TRIM), 0.0, 0.05)
                    s.box(d, x0 - 0.3, x1 + 0.3, z1 + 0.16, z1 + 0.3, pl(TRIM), 0.18, mat=PLASTER)
            if road or head:
                for q in np.arange(fl + 0.3, fl + 3.9, 0.84):     # grey stripes on the wall behind the columns
                    g = box(0, q, s.L, q + 0.42).difference(shapely.unary_union([o.buffer(0.08, join_style="mitre") for o, _ in ops if o.bounds[1] < 277]))
                    s.panel(m, PLASTER, g, pl((150, 156, 164)), 0.012)
                for i, x in enumerate(X):
                    if i % 2 == 0 or head:
                        iron_balcony(m, d, A, s, x - 1.05, x + 1.05, 281.7)
            if head:
                s.box(m, s.L / 2 - 2.0, s.L / 2 + 2.0, fl + 3.35, fl + 4.1, (34, 36, 40), 0.12, 0.0, METAL)
                s.fill(d, A, "banca", box(s.L / 2 - 1.8, fl + 3.42, s.L / 2 + 1.8, fl + 4.02), 0.13)
            for z, h, o in ((277.25, 0.22, 0.12), (281.25, 0.16, 0.08), (286.0, 0.35, 0.3)):
                s.box(m, -0.1, s.L + 0.1, z, z + h, pl(TRIM), o, mat=PLASTER)
            if head:
                self.attic(m, d, A, s)
        roof.build(m, TILES, (186, 118, 88), th=0.18, trim=(150, 146, 136), soffit=(206, 200, 186))
        s = by(P, (1, 0.4))[0]
        for q in (0.2, 0.38, 0.56, 0.74):
            gk.dormer(m, d, A, roof, s.uv(s.L * q, -1.4), s.n, 1.2, 1.15, "fin_c", 0.45, TILES, (186, 118, 88), "shed", cheek=(230, 222, 190))
        gk.chimney(m, -14.0, 17.5, 287.6, 290.4, 0.7, 0.7)
        self.arcade(m, d, A, P, fl)

    @staticmethod
    def attic(m, d, A, s):
        """The front over the eaves to the north: three windows under a small gable, an urn on each side."""
        c = s.L / 2
        g = Polygon([(c - 1.9, 286.4), (c + 1.9, 286.4), (c + 1.9, 288.5), (c, 289.5), (c - 1.9, 288.5)])
        gk.wall(m, d, A, s, g, [(rect(c + x, 286.95, 0.85, 1.35), "fin_g") for x in (-1.15, 0.0, 1.15)], TRIM, PLASTER, reveal=0.12, o=0.1)
        Side(s.b, s.a).panel(m, PLASTER, shapely.affinity.scale(g, -1, 1, origin=(c, 0)), pl(TRIM), 0.3)
        s.plate(m, Polygon([(c - 2.2, 288.4), (c + 2.2, 288.4), (c, 289.75)]).difference(Polygon([(c - 1.5, 288.55), (c + 1.5, 288.55), (c, 289.45)])), pl(TRIM), -0.35, 0.3)
        for a, b in ((0.1, c - 1.9), (c + 1.9, s.L - 0.1)):
            s.box(m, a, b, 286.4, 287.25, pl(TRIM), 0.1, -0.2, PLASTER)
        for x in (0.45, s.L - 0.45):
            for z, r in ((287.35, (0.16, 0.16, 0.14)), (287.75, (0.28, 0.28, 0.36)), (288.2, (0.13, 0.13, 0.16))):
                m.blob(SMOOTH, m.F.W(*s.uv(x, -0.05), z), r, hue(SMOOTH, STONE), np.random.default_rng(0), 8)

    def arcade(self, m, d, A, P, fl):
        """Flat round arches on columns along the road and round the head, the terrace on them."""
        R = [s for s in gk.sides(P) if s.n[0] > 0.7][0]
        H = [s for s in gk.sides(P) if s.n[1] > 0.7][0]
        Q = Polygon(P).buffer(self.DEEP, join_style="mitre")
        S = gk.sides(np.array(Q.exterior.coords)[:-1])
        r, h = [s for s in S if s.n @ R.n > 0.99][0], [s for s in S if s.n @ H.n > 0.99][0]
        # the outer line: from the south end of the road side round the corner to the west end of the head
        ends = [R.uv(0.0 if R.uv(0.0)[1] < R.uv(R.L)[1] else R.L, self.DEEP), max((r.a, r.b), key=lambda p: p[1]), H.uv(0.0 if H.uv(0.0)[0] < H.uv(H.L)[0] else H.L, self.DEEP)]
        zt = 277.35
        for a, b, w, n in ((ends[0], ends[1], R, 7), (ends[1], ends[2], H, 2)):
            s = Side(a, b)
            s = s if s.n @ w.n > 0 else Side(b, a)
            k = s.L / n
            holes = shapely.unary_union([arch(k * (i + 0.5), fl - 1.0, k - 0.36, 4.95, 1.15) for i in range(n)])
            g = box(0, fl + 2.55, s.L, zt).difference(holes)
            s.plate(m, g, pl(TRIM), -0.32, 0.0)
            Side(s.b, s.a).panel(m, PLASTER, shapely.affinity.scale(g, -1, 1, origin=(s.L / 2, 0)), pl(TRIM), 0.32)
            for i in range(n + 1):
                p = s.uv(min(max(k * i, 0.17), s.L - 0.17), -0.16)
                z = self.g(*p)
                W = m.F.W
                m.tube(SMOOTH, [W(*p, z - 0.4), W(*p, fl + 0.5)], 0.24, hue(SMOOTH, TRIM), 8)
                m.tube(SMOOTH, [W(*p, fl + 0.5), W(*p, fl + 2.45)], 0.15, hue(SMOOTH, TRIM), 10)
                m.box(SMOOTH, p[0] - 0.22, p[0] + 0.22, p[1] - 0.22, p[1] + 0.22, fl + 2.42, fl + 2.6, hue(SMOOTH, TRIM))
                if 0 < i < n:
                    d.blob(SMOOTH, W(*s.uv(k * i, 0.06), fl + 3.5), (0.2, 0.2, 0.26), hue(SMOOTH, TRIM), np.random.default_rng(0), 7)
            iron_rail(d, s, 0.0, s.L, zt)
        G = Q.intersection(Polygon([ends[0], ends[1], ends[2], H.uv(0.0 if H.uv(0.0)[0] < H.uv(H.L)[0] else H.L, 0), max((R.a, R.b), key=lambda p: p[1]), min((R.a, R.b), key=lambda p: p[1])]).buffer(0.02))
        slab(m, G.difference(Polygon(P)), zt, 0.18, TRIM, PLASTER, tile=4.0)


def iron_rail(d, s, a, b, z, col=(46, 48, 50)):
    """A wrought iron railing on the edge of a terrace."""
    for k in (0.08, 0.98):
        s.box(d, a, b, z + k, z + k + 0.035, col, -0.05, -0.08, METAL)
    for i, x in enumerate(np.arange(a, b, 0.2)):
        s.box(d, x - 0.009, x + 0.009, z + (0.0 if i % 8 == 0 else 0.08), z + 1.0, col, -0.055, -0.073, METAL)


def iron_balcony(m, d, A, s, a, b, z, out=0.95, col=(46, 48, 50)):
    s.box(m, a, b, z - 0.18, z - 0.02, pl((232, 230, 222)), out, mat=PLASTER)
    for x in (a + 0.15, b - 0.35):
        s.box(d, x, x + 0.2, z - 0.55, z - 0.18, pl((232, 230, 222)), out * 0.55, mat=PLASTER)
    Q = [s.uv(a + 0.04, 0.02), s.uv(a + 0.04, out - 0.05), s.uv(b - 0.04, out - 0.05), s.uv(b - 0.04, 0.02)]
    for p, q in zip(Q[:-1], Q[1:]):
        r = Side(p, q)
        for k in (0.05, 0.5, 0.98):
            r.box(d, 0, r.L, z + k, z + k + 0.035, col, 0.016, -0.016, METAL)
        for x in np.arange(0.0, r.L + 0.01, 0.13):
            r.box(d, x - 0.008, x + 0.008, z + 0.05, z + 1.0, col, 0.008, -0.008, METAL)


class Vittoria(RC):
    """The old grand hotel: yellow with white mouldings, a mansard with the red turret, the white pavilion on the road."""
    P = ruv((6007.0, 166.2), (6014.6, 139.4), (6029.6, 143.4), (6023.2, 170.4))
    MORE = (ruv((6023.6, 171.8), (6033.5, 171.8), (6043.0, 156.0), (6031.0, 143.6), (6029.0, 144.0)),)
    GROW = 2.6

    def draw(self, m, d, A):
        P, fl = gk.ccw(self.P), 273.1
        col = (242, 212, 144)
        z1, z2, zt = 277.6, 291.6, 295.3
        for s in gk.sides(P):
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L / 2, s.L - 0.3)) - 0.9
            lake = s.n[0] > 0.7
            n = max(2, int(round(s.L / 3.0)))
            X = [s.L * (i + 0.5) / n for i in range(n)]
            ops = [(rect(x, fl + 0.05 if lake else fl + 1.0, 1.7 if lake else 1.2, 3.1 if lake else 1.9), "vetrina_a" if lake else "fin_g") for x in X]
            for i in range(4):
                z = z1 + 0.55 + i * 3.45
                ops += [(arch(x, z, 1.1, 2.15, 0.25) if i == 0 else rect(x, z, 1.1, 2.1), "fin_g" if (j + i) % 4 else "pers_c") for j, x in enumerate(X)]
            gk.wall(m, d, A, s, box(0, low, s.L, z2), ops, col, PLASTER, reveal=0.24, zones=((low, z1, (240, 238, 228), PLASTER),))
            for g, _ in ops:
                x0, q0, x1, q1 = g.bounds
                if q0 > z1:
                    s.plate(d, box(x0 - 0.18, q0 - 0.05, x1 + 0.18, q1 + 0.18).difference(g), pl(TRIM), 0.0, 0.055)
                    s.box(d, x0 - 0.32, x1 + 0.32, q1 + 0.18, q1 + 0.34, pl(TRIM), 0.2, mat=PLASTER)
            for z, h, o in ((z1 - 0.1, 0.3, 0.16), (z1 + 3.5, 0.18, 0.1), (z2 - 0.6, 0.22, 0.12), (z2 - 0.2, 0.35, 0.5)):
                s.box(m, -0.1, s.L + 0.1, z, z + h, pl(TRIM), o, mat=PLASTER)
            for x in np.arange(0.4, s.L - 0.2, 0.75):
                s.box(d, x - 0.1, x + 0.1, z2 - 0.5, z2 - 0.2, pl(TRIM), 0.42, mat=PLASTER)
            for x in (0.0, s.L - 0.7):
                s.box(d, x, x + 0.7, z1 + 0.2, z2 - 0.6, pl(TRIM), 0.05, mat=PLASTER)
            if lake or s.n[1] > 0.7:
                for i in range(3):
                    z = z1 + 0.5 + i * 3.45
                    for j, x in enumerate(X):
                        if (j + i) % 2 == 0 or abs(j - (n - 1) / 2) < 0.6:
                            iron_balcony(m, d, A, s, x - 0.95, x + 0.95, z, 0.9)
        # the mansard: steep slate planes with windows, a flat top
        k = 3.7 / 1.3
        man = gk.Roof(P, [(q, r, z2 + 0.15, k) for q, r in zip(P, np.roll(P, -1, 0))] + [(P[0], P[1], zt, 0.0)], 0.0)
        man.build(m, "bld_roof_piode" if "bld_roof_piode" in gk.TILE else TILES, (150, 146, 140), th=0.2, trim=(196, 194, 186))
        for s in gk.sides(P):
            n = max(2, int(round(s.L / 3.0)))
            for i in range(n):
                p = s.uv(s.L * (i + 0.5) / n, -0.35)
                if abs(s.L * (i + 0.5) / n - s.L / 2) < 2.6 and s.n[0] > 0.7:
                    continue
                gk.dormer(m, d, A, man, p, s.n, 1.3, 1.75, "fin_g", k, col=(150, 146, 140), cheek=(228, 226, 216))
        s = by(P, (1, 0.2))[0]                                    # the bay with the gable and the turret over it
        c = s.L / 2
        g = box(c - 2.7, z2, c + 2.7, z2 + 3.2).union(arch(c, z2 + 2.6, 5.4, 2.4, 1.9))
        ops = [(rect(c + x, z2 + 0.8, 1.0, 1.9), "fin_g") for x in (-1.45, 0.0, 1.45)]
        gk.wall(m, d, A, s, g, ops, col, PLASTER, reveal=0.15, o=0.12)
        s.plate(m, g.difference(g.buffer(-0.3)), pl(TRIM), 0.12, 0.3)
        Side(s.b, s.a).panel(m, PLASTER, shapely.affinity.scale(g, -1, 1, origin=(c, 0)), pl((226, 224, 214)), 0.25)
        T = gk.ccw(ruv((6019.6, 153.2), (6026.0, 154.9), (6024.4, 162.0), (6018.0, 160.3)))    # the red pyramid, a board on its top
        E = list(zip(T, np.roll(T, -1, 0)))
        gk.Roof(T, [(p, q, 295.2, 1.55) for p, q in E] + [(T[0], T[1], 299.3, 0.0)], 0.1).build(m, TILES, (176, 62, 50), th=0.12, trim=(120, 60, 50))
        u, v = np.mean(T, 0)
        for x in (-2.2, 2.2):
            q = np.array((u, v)) + s.d * x
            m.box(METAL, q[0] - 0.05, q[0] + 0.05, q[1] - 0.05, q[1] + 0.05, 297.0, 300.9, (90, 92, 94), skip=("-z",))
        for r in (Side((u, v) - s.d * 2.7, (u, v) + s.d * 2.7), Side((u, v) + s.d * 2.7, (u, v) - s.d * 2.7)):
            r.box(m, 0, r.L, 299.7, 300.9, (238, 238, 234), 0.07, 0.0, METAL)
            r.fill(d, A, "tetto_v", box(0.1, 299.78, r.L - 0.1, 300.82), 0.085)
        s.fill(d, A, "vittoria", box(c - 4.6, z1 + 3.0, c + 4.6, z1 + 3.55), 0.13, CUT)
        self.pavilion(m, d, A, fl, z1)

    def pavilion(self, m, d, A, fl, z1):
        Q = gk.ccw(ruv((6024.0, 171.0), (6029.4, 171.0), (6036.4, 158.0), (6032.6, 147.0), (6029.6, 144.4)))
        for s in gk.sides(Q):
            if s.n[0] < -0.5:
                continue
            n = max(1, int(round(s.L / 2.9)))
            ops = [(rect(s.L * (i + 0.5) / n, fl + 0.05, 2.4, 3.0), "vetrina_b") for i in range(n)]
            gk.wall(m, d, A, s, box(0, fl - 1.0, s.L, z1 - 0.6), ops, (242, 240, 232), PLASTER, reveal=0.2)
            if s.n[0] > 0.2:                                      # the white awnings over the tables
                cz.awning(d, s, 0.2, s.L - 0.2, z1 - 0.7, 3.3, 0.9, (238, 236, 228), 0.35)
                for x in np.linspace(0.3, s.L - 0.3, max(2, int(s.L / 3.4) + 1)):
                    p = s.uv(x, 3.25)
                    m.tube(METAL, [m.F.W(*p, self.g(*p)), m.F.W(*p, z1 - 1.65)], 0.035, (226, 226, 222), 6)
                for i in range(int(s.L / 2.4)):
                    p = s.uv(1.2 + i * 2.4, 1.7)
                    gg.table(d, p[0], p[1], self.g(*p) + 0.02, 0.2 * i, (120, 96, 74), (62, 60, 58))
                a, b = s.uv(0.3, 3.9), s.uv(s.L - 0.3, 3.9)
                cz.hedge(d, [a, b], self.g, 0.9, np.random.default_rng(2), 0.6)
        slab(m, Polygon(Q).buffer(0.25, join_style="mitre"), z1 - 0.35, 0.28, (236, 234, 226), under=(226, 224, 216))
        glass_rail(m, d, [tuple(p) for p in Q[1:]] if False else [tuple(q) for q in Polygon(Q).buffer(0.05).simplify(0.2).exterior.coords], z1 - 0.35, 0.95, (222, 230, 230), (240, 240, 236))


class Terrazze(RC):
    """The flats with the long glass balconies: orange behind blue panes, the set-back attic, the low dancing club and
    pizzeria before them, the round shop on the back street."""
    P = ruv((6025.6, 129.8), (6033.6, 141.6), (6058.9, 121.4), (6049.6, 109.2))
    MORE = (ruv((6029.8, 143.0), (6040.2, 151.8), (6046.5, 144.8), (6055.0, 137.4), (6068.9, 128.6), (6058.9, 121.4), (6033.6, 141.6)),
            ruv((6015.6, 136.4), (6027.8, 139.6), (6032.8, 135.0), (6025.6, 129.8), (6035.2, 118.4), (6032.4, 116.8), (6028.5, 116.8), (6023.0, 119.0), (6019.0, 124.3)))
    GROW = 2.6
    ORANGE = (232, 158, 116)

    def draw(self, m, d, A):
        P, z0, n, h = gk.ccw(self.P), 277.9, 7, 3.27
        zt = z0 + n * h
        low = min(self.g(*p) for p in P) - 1.0
        for s in gk.sides(P):
            lake, back = s.n[1] > 0.5 and s.n[0] > 0.3, s.n[0] < -0.3 and s.n[1] < -0.3
            k = max(2, int(round(s.L / 3.6)))
            ops = []
            for i in range(n):
                z = z0 + i * h
                if lake:
                    ops += [(rect(s.L * (j + 0.5) / k, z + 0.08, 2.5, 2.35), "porta_f1" if (i + j) % 3 else "porta_f2") for j in range(k)]
                else:
                    ops += windows(s, z + 0.95, k if back else 2, 1.5 if back else 1.0, 1.4, ("fin_c", "pers_c"))
            gk.wall(m, d, A, s, box(0, low, s.L, zt), ops, self.ORANGE, PLASTER, reveal=0.18)
            if lake:
                for i in range(n + 1):
                    z = z0 + i * h
                    s.box(m, -0.9, s.L + 0.9, z - 0.2, z + 0.02, pl((226, 224, 218)), 1.75, mat=PLASTER)
                    if i < n:
                        Q = [s.uv(-0.85, 0.0), s.uv(-0.85, 1.68), s.uv(s.L + 0.85, 1.68), s.uv(s.L + 0.85, 0.0)]
                        glass_rail(m, d, Q, z + 0.02, 1.0, (134, 172, 196), (214, 216, 216), 2.4)
                        for j in range(1, k):                       # the partitions between the flats
                            if j % 2 == 0:
                                s.box(d, s.L * j / k - 0.05, s.L * j / k + 0.05, z, z + h - 0.2, pl((214, 206, 196)), 1.5, mat=PLASTER)
            elif back:
                for i in range(n):
                    z = z0 + i * h
                    for q in (0.2, 0.55, 0.85):
                        cz.balcony(m, d, A, s, s.L * q - 1.6, s.L * q + 1.6, z, 1.2, panel=(222, 206, 190))
        Q = Polygon(P)
        slab(m, Q.buffer(0.5, join_style="mitre"), zt + 0.25, 0.28, (232, 230, 224))
        sk.m_flat(m, "bld_roof_flat", Q.buffer(0.2, join_style="mitre"), zt + 0.255, (150, 148, 142), 4.0)
        glass_rail(m, d, [tuple(p) for p in Q.buffer(0.3, join_style="mitre").exterior.coords], zt + 0.25, 1.0, (134, 172, 196), (206, 208, 208), 3.0)
        for u, v, a in ((11.5, -31.0, 1.9), (17.5, -38.0, 2.2)):
            m.box(PLASTER, u - a, u + a, v - 1.6, v + 1.6, zt + 0.2, zt + 2.7, pl((206, 200, 190)), 4.0, skip=("-z",))
        self.club(m, d, A)
        self.drum(m, d, A)

    def club(self, m, d, A):
        Q = gk.ccw(ruv((6031.6, 142.8), (6038.0, 148.4), (6044.0, 141.8), (6052.6, 134.4), (6064.8, 126.4), (6058.9, 121.4), (6033.6, 141.6)))
        zt = 277.5
        S = [s for s in gk.sides(Q) if s.n[1] > 0.3 and s.n[0] > -0.2]
        for s in gk.sides(Q):
            gz = min(self.g(*s.uv(q, 0.4)) for q in (0.2, s.L - 0.2))
            front = any(s.a @ t.a == t.a @ t.a and s.L == t.L for t in S)
            n = max(1, int(s.L / 2.8))
            ops = [(rect(s.L * (i + 0.5) / n, gz + 0.25, 2.3, 2.5), "vetrina_a" if i % 2 else "vetrina_c") for i in range(n)] if front else []
            gk.wall(m, d, A, s, box(0, gz - 1.0, s.L, zt - 0.4), ops, (240, 238, 230), PLASTER, reveal=0.16)
        slab(m, Polygon(Q).buffer(0.9, join_style="mitre"), zt, 0.42, (236, 234, 228), under=(214, 210, 200))
        sk.m_flat(m, "bld_roof_flat", Polygon(Q).buffer(0.6, join_style="mitre"), zt + 0.005, (160, 158, 150), 4.0)
        L = sorted(S, key=lambda s: -s.L)
        s = L[0]
        s.fill(d, A, "pizzeria", box(1.0, zt - 0.4, min(9.0, s.L - 0.5), zt - 0.02), 0.93, CUT)
        s = L[1]                                                   # the striped awning of the pizzeria
        cz.awning(d, s, 0.3, s.L - 0.3, zt - 0.5, 2.6, 0.9, (236, 214, 150), 0.0)
        a, b = s.uv(0.3, 2.62), s.uv(s.L - 0.3, 2.62)
        r = Side(b, a) if Side(b, a).n @ s.n > 0 else Side(a, b)
        r.fill(d, A, "righe", box(0, zt - 1.95, r.L, zt - 1.3), 0.0)
        u, v = ruv((6050.8, 141.4))[0]                               # the tall sign of the club
        z = self.g(u, v)
        for q in (-0.7, 0.7):
            m.box(METAL, u + q - 0.06, u + q + 0.06, v - 0.06, v + 0.06, z - 0.3, z + 5.2, (232, 232, 230), skip=("-z",))
        sk.two_faced(m, d, A, "club", u, v, z + 2.6, 1.7, 3.0, "u", 0.24, (30, 30, 32))
        for i, p in enumerate(ruv((6047.0, 143.8), (6057.5, 135.4), (6062.0, 132.6), (6066.0, 130.0))):
            z = self.g(*p)
            sk.umbrella(m, *p, z, 1.6, (240, 238, 232))
            gg.table(d, p[0] + 0.7, p[1], z, 0.3 * i)

    def drum(self, m, d, A):
        Q = gk.ccw(ruv((6016.2, 136.0), (6027.4, 138.8), (6031.6, 134.8), (6026.2, 129.6), (6034.4, 119.6), (6031.8, 117.8), (6028.0, 117.6), (6023.8, 119.4), (6020.0, 124.2), (6017.4, 130.0)))
        for s in gk.sides(Q):
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.2, s.L - 0.2))
            n = max(1, int(s.L / 2.6))
            ops = []
            if s.n[0] < 0.3:
                ops = [(rect(s.L * (i + 0.5) / n, low + 0.1, 2.1, 2.8), "vetrina_c") for i in range(n)] + [(rect(s.L * (i + 0.5) / n, low + 4.4, 2.0, 1.7), "fin_c") for i in range(n)]
            gk.wall(m, d, A, s, box(0, low - 1.0, s.L, 282.4), ops, (222, 196, 172), PLASTER, reveal=0.18)
        slab(m, Polygon(Q).buffer(0.5, join_style="mitre"), 282.65, 0.3, (226, 222, 214))
        sk.m_flat(m, "bld_roof_flat", Polygon(Q).buffer(0.2), 282.655, (156, 152, 144), 4.0)


# ================================================================== the two houses of the big hotel
EC, EX, euv = place((6150.0, 85.0), 262.0, 306.0)
OCHRE, SLATE = (232, 188, 134), (176, 182, 180)
BROWN = (112, 48, 42)


class Eden(EC):
    """The long house of the Grand Hotel between the road and the water: ochre, a grey stone base, box balconies in the
    rhythm of the windows, the corner bar, the lake terraces. "EDEM" in letters on the roof."""
    P = euv((6132.7, 103.6), (6139.2, 111.6), (6194.4, 66.6), (6187.3, 58.4))
    MORE = (euv((6120.2, 113.6), (6127.2, 121.2), (6139.2, 111.6), (6132.7, 103.6)), euv((6127.0, 121.0), (6142.4, 134.0), (6162.2, 117.6), (6158.2, 112.2), (6172.8, 100.0), (6175.0, 95.2), (6201.0, 73.8), (6194.4, 66.6), (6139.2, 111.6)))
    GROW = 2.6

    def draw(self, m, d, A):
        P, zb, n, h = gk.ccw(self.P), 278.9, 5, 3.2
        zt = zb + n * h
        for s in gk.sides(P):
            low = min(self.g(*s.uv(q, 0.3)) for q in np.linspace(0.3, s.L - 0.3, 6)) - 1.0
            road, lake, head = s.n[1] < -0.5 and s.L > 30, s.n[1] > 0.5 and s.L > 30, s.n[0] < -0.5 and s.L < 30
            ops = []
            k = max(1, int(round(s.L / 3.55)))
            X = [s.L * (j + 0.5) / k for j in range(k)]
            for i in range(n):
                z = zb + i * h
                if road:
                    ops += [(rect(x, z + 0.75, 1.0, 1.65), "fin_v" if (i * 5 + j) % 6 else "pers_c") for j, x in enumerate(X) if j % 2]
                    ops += [(rect(x + 0.45, z + 0.06, 0.95, 2.3), "porta_f1") for j, x in enumerate(X) if j % 2 == 0]
                elif lake:
                    ops += [(rect(x, z + 0.06, 2.5, 2.4), "porta_f1" if (i + j) % 4 else "porta_f2") for j, x in enumerate(X)]
                else:
                    ops += [(rect(s.L * q, z + 0.06, 2.6, 2.4), "porta_f1") for q in (0.22, 0.5, 0.78)] if head else [(rect(s.L * q, z + 0.4, 0.9, 1.7), "fin_v") for q in (0.3, 0.7)]
            if road:
                ops += [(rect(s.L * q, self.g(*s.uv(s.L * q, 0.4)) + 0.05, 1.3, 2.5), "porta_g") for q in (0.2, 0.5, 0.82)]
            gk.wall(m, d, A, s, box(0, zb - 0.3, s.L, zt), [o for o in ops if o[0].bounds[1] > zb - 0.2], OCHRE, PLASTER, reveal=0.2)
            gk.wall(m, d, A, s, box(0, low, s.L, zb - 0.3), [o for o in ops if o[0].bounds[1] < zb - 0.2], (190, 194, 190), SMOOTH, reveal=0.3)
            if road:
                for x in np.arange(3.0, s.L - 1, 3.0):
                    s.box(d, x - 0.012, x + 0.012, low + 0.8, zb - 0.35, hue(SMOOTH, (120, 124, 122)), 0.006, mat=SMOOTH)
                for i in range(n):
                    for j, x in enumerate(X):
                        if j % 2 == 0:
                            self.boxy(m, s, x - 1.05, x + 1.05, zb + i * h)
            elif lake:
                for i in range(n):
                    z = zb + i * h
                    s.box(m, 0.0, s.L, z - 0.18, z + 0.02, pl((226, 206, 178)), 1.5, mat=PLASTER)
                    s.box(m, 0.0, s.L, z + 0.1, z + 0.85, pl((238, 202, 152)), 1.5, 1.4, mat=PLASTER)
                    for x in np.arange(0, s.L + 0.1, s.L / 10):
                        s.box(m, max(0, x - 0.08), min(s.L, x + 0.08), z, z + h - 0.18, pl(OCHRE), 1.4, mat=PLASTER)
            elif head:                                             # bands right round the head
                for i in range(n):
                    z = zb + i * h
                    s.box(m, -1.0, s.L + 0.9, z - 0.2, z + 0.02, pl((214, 186, 150)), 1.7, mat=PLASTER)
                    s.box(m, -1.0, s.L + 0.9, z + 0.02, z + 0.95, pl((232, 196, 150)), 1.7, 1.55, mat=PLASTER)
                    for x in (-1.0, s.L + 0.8):
                        s.box(m, x, x + 0.1, z + 0.02, z + 0.95, pl((232, 196, 150)), 1.7, 0.0, mat=PLASTER)
        Q = Polygon(P)
        slab(m, Q.buffer(0.95, join_style="mitre"), zt + 0.22, 0.24, (150, 92, 66), under=(226, 196, 156))
        sk.m_flat(m, "bld_roof_flat", Q.buffer(0.7, join_style="mitre"), zt + 0.225, (150, 148, 142), 4.0)
        for p, a, b, k in (((-5.0, 13.0), 3.4, 2.4, 2.3), ((16.0, -3.5), 2.2, 1.6, 1.9), ((36.5, -20.0), 1.8, 1.5, 1.6)):
            m.box(PLASTER, p[0] - a, p[0] + a, p[1] - b, p[1] + b, zt + 0.2, zt + k, pl((196, 192, 184)), 4.0, skip=("-z",))
        s = [q for q in gk.sides(P) if q.n[0] < -0.5 and q.L < 30][0]     # the letters over the head, on a rack
        for x in np.linspace(1.5, s.L - 1.5, 4):
            p = s.uv(x, 0.2)
            m.box(METAL, p[0] - 0.04, p[0] + 0.04, p[1] - 0.04, p[1] + 0.04, zt + 0.2, zt + 1.4, (120, 124, 126))
        for r, c in ((s, 1), (Side(s.b, s.a), -1)):
            r.fill(d, A, "edem_l", box(s.L / 2 - 3.6, zt + 0.55, s.L / 2 + 3.6, zt + 1.95), 0.3 if c > 0 else -0.24, CUT)
        self.bar(m, d, A)
        self.lake(m, d, A)

    @staticmethod
    def boxy(m, s, a, b, z, out=1.25):
        """A balcony like a box: a slab with closed cheeks."""
        s.box(m, a, b, z - 0.16, z + 0.04, pl((226, 196, 156)), out, mat=PLASTER)
        s.box(m, a, b, z + 0.04, z + 0.92, pl((240, 204, 158)), out, out - 0.1, mat=PLASTER)
        for x in (a, b - 0.1):
            s.box(m, x, x + 0.1, z + 0.04, z + 0.92, pl((236, 200, 154)), out - 0.1, mat=PLASTER)

    def bar(self, m, d, A):
        Q = gk.ccw(self.MORE[0])
        for s in gk.sides(Q):
            if s.n[0] > 0.5:
                continue
            gz = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L - 0.3))
            n = max(2, int(s.L / 2.6))
            ops = [(rect(s.L * (i + 0.5) / n, gz + 0.1, 2.1, 2.9), "vetrina_r") for i in range(n)]
            gk.wall(m, d, A, s, box(0, gz - 1.0, s.L, 277.2), ops, (196, 84, 60), PLASTER, reveal=0.2)
            s.box(m, -1.6, s.L + 1.6, 277.0, 278.2, pl((236, 196, 142)), 1.8, 1.65, mat=PLASTER)
        big = Polygon(Q).buffer(1.75, join_style="mitre")
        slab(m, big, 278.15, 0.2, (190, 170, 146), under=(226, 206, 176))
        s = [q for q in gk.sides(Q) if q.n[0] < -0.5][0]
        s.fill(d, A, "bar", box(s.L / 2 - 2.2, 277.25, s.L / 2 + 2.2, 277.95), 1.82, CUT)

    def lake(self, m, d, A):
        """The low rooms to the water: a brown flat roof, large panes under it, the long terrace."""
        a = gk.ccw(euv((6137.6, 114.0), (6130.6, 122.0), (6142.4, 133.2), (6161.6, 117.4), (6157.4, 112.0), (6172.0, 99.8), (6174.0, 95.2), (6170.4, 89.0)))
        for s in gk.sides(a):
            if s.n[1] < -0.5:
                continue
            gz = min(self.g(*s.uv(q, 0.4)) for q in np.linspace(0.2, s.L - 0.2, 4))
            n = max(1, int(s.L / 3.1))
            ops = [(rect(s.L * (i + 0.5) / n, 275.0, 2.7, 2.7), "porta_f1") for i in range(n)]
            gk.wall(m, d, A, s, box(0, gz - 1.5, s.L, 278.3), ops, (214, 190, 156), PLASTER, reveal=0.2, zones=((gz - 1.5, 274.9, SLATE, SMOOTH),))
        slab(m, Polygon(a).buffer(0.55, join_style="mitre"), 278.75, 0.35, (150, 112, 92), under=(226, 206, 176))
        b = gk.ccw(euv((6171.2, 88.2), (6175.0, 94.6), (6200.4, 73.6), (6194.6, 66.4)))
        for s in gk.sides(b):
            if s.n[1] < -0.5 or s.n[0] < -0.5:
                continue
            gz = min(self.g(*s.uv(q, 0.4)) for q in np.linspace(0.2, s.L - 0.2, 4))
            n = max(1, int(s.L / 3.4))
            ops = [(arch(s.L * (i + 0.5) / n, 272.9, 2.4, 3.2, 0.5), "porta_f1") for i in range(n)] if gz < 273.2 else []
            gk.wall(m, d, A, s, box(0, gz - 1.5, s.L, 277.0), ops, (206, 200, 186), SMOOTH, reveal=0.25)
        slab(m, Polygon(b).buffer(0.2, join_style="mitre"), 277.3, 0.3, (166, 128, 106))
        c = [tuple(p) for p in euv((6175.0, 94.6), (6200.4, 73.6), (6194.6, 66.4))]
        bars_rail(m, d, c, 277.3, 1.05, (206, 206, 202), 0.0, 2.4, 4)
        rng = np.random.default_rng(3)
        for i in range(8):
            u, v = np.array(c[0]) * (1 - (i + 0.5) / 8) + np.array(c[1]) * (i + 0.5) / 8 + (-1.9, -2.3)
            gg.table(d, u, v, 277.3, rng.uniform(0, 1), (150, 116, 84))
            if i % 2 == 0:
                sk.umbrella(m, u, v, 277.3, 1.5, (232, 196, 120))


class EdenCitta(EC):
    """The second house of the hotel over the road: pink slabs, balconies in saw-teeth with panes, a wing with a band of
    windows and the wide canopy with the name."""
    P = euv((6098.6, 58.2), (6119.8, 88.2), (6129.8, 80.6), (6122.2, 70.8), (6114.6, 61.4), (6106.4, 51.6))
    MORE = (euv((6122.4, 71.2), (6129.6, 80.6), (6146.0, 67.6), (6138.7, 58.6)), euv((6108.6, 82.2), (6116.0, 91.6), (6120.0, 88.2), (6114.0, 78.0)))
    GROW = 2.6
    PINK = (232, 184, 158)

    def draw(self, m, d, A):
        T = gk.ccw(euv((6112.8, 78.6), (6119.6, 88.0), (6129.5, 80.6), (6122.6, 71.4)))
        B = gk.ccw(euv((6098.8, 58.2), (6112.8, 78.6), (6122.6, 71.4), (6106.4, 51.8)))
        for P, zt, n in ((T, 295.2, 5), (B, 298.3, 6)):
            z0 = 278.3
            h = (zt - z0) / n
            for s in gk.sides(P):
                low = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L / 2, s.L - 0.3)) - 1.0
                if P is T and s.n[1] < -0.5 and s.n[0] < 0:
                    continue
                inner = P is B and s.n[1] > 0.5 and s.n[0] > 0
                teeth = (s.n[0] < -0.5 and s.n[1] > 0) or (P is T and s.n[1] > 0.5)
                k = max(2, int(round(s.L / 3.5)))
                ops = []
                for i in range(n):
                    z = z0 + i * h
                    if inner:
                        continue
                    ops += [(rect(s.L * (j + 0.5) / k, z + (0.08 if teeth else 0.7), 2.4 if teeth else 1.1, 2.3 if teeth else 1.6), "porta_r" if teeth else "fin_v") for j in range(k)]
                gk.wall(m, d, A, s, box(0, low, s.L, zt), ops, self.PINK, PLASTER, reveal=0.2, zones=((low, 277.6, (150, 66, 56), PLASTER),))
                if teeth:
                    for i in range(n):
                        z = z0 + i * h
                        w = s.L / k
                        for j in range(k):
                            a = j * w
                            Q = [s.uv(a, 0.0), s.uv(a, 0.6), s.uv(a + w * 0.55, 1.75), s.uv(a + w, 0.6), s.uv(a + w, 0.0)]
                            slab(m, Polygon(Q), z, 0.22, (224, 178, 154), PLASTER, tile=4.0)
                            for p, q in ((Q[1], Q[2]), (Q[2], Q[3])):
                                r = Side(p, q)
                                r = r if r.n @ s.n > 0 else Side(q, p)
                                r.box(m, 0, r.L, z, z + 0.42, pl((238, 196, 172)), 0.0, -0.1, mat=PLASTER)
                                for e, f in ((r, 0.01), (Side(r.b, r.a), 0.09)):
                                    e.panel(m, "mp_kit_vetro", box(0.02, z + 0.42, r.L - 0.02, z + 1.02), (124, 168, 204), f)
                                r.box(m, 0, r.L, z + 1.02, z + 1.08, (110, 56, 48), 0.03, -0.08, METAL)
            Q = Polygon(P)
            slab(m, Q.buffer(0.4, join_style="mitre"), zt + 0.2, 0.24, (150, 84, 70))
            sk.m_flat(m, "bld_roof_flat", Q.buffer(0.1), zt + 0.205, (160, 126, 110), 4.0)
            bars_rail(m, d, [tuple(p) for p in Q.buffer(0.25, join_style="mitre").exterior.coords], zt + 0.2, 1.0, (60, 62, 66), 0.0, 3.0, 2)
        c = Polygon(B).centroid
        m.box(PLASTER, c.x - 3.0, c.x + 3.0, c.y - 2.5, c.y + 2.5, 298.4, 300.4, pl((160, 90, 78)), 4.0, skip=("-z",))
        self.wing(m, d, A)

    def wing(self, m, d, A):
        W = gk.ccw(self.MORE[0])
        for s in gk.sides(W):
            if s.n[0] < -0.5:
                continue
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L - 0.3))
            road = s.n[1] > 0.5
            n = max(2, int(s.L / 1.75))
            ops = [(rect(s.L * (i + 0.5) / n, 277.9, 1.4, 1.8), "porta_r") for i in range(n)]
            if road:
                ops += [(rect(s.L * (i + 0.5) / 5, low + 0.1, 2.6, 2.7), "vetrina_r") for i in range(5)]
            gk.wall(m, d, A, s, box(0, low - 1.0, s.L, 280.7), ops, (236, 202, 172), PLASTER, reveal=0.2, zones=((low - 1.0, 276.9, (150, 66, 56), PLASTER),))
        slab(m, Polygon(W).buffer(0.25, join_style="mitre"), 280.95, 0.28, (206, 160, 134))
        N = gk.ccw(self.MORE[1])
        for s in gk.sides(N):
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L - 0.3))
            ops = [(rect(s.L * 0.5, 277.6, min(3.0, s.L - 0.8), 1.8), "porta_r")] if s.L > 2.5 and s.n[1] > -0.5 else []
            gk.wall(m, d, A, s, box(0, low - 1.0, s.L, 280.3), ops, (236, 202, 172), PLASTER, reveal=0.2)
        slab(m, Polygon(N).buffer(0.2, join_style="mitre"), 280.5, 0.25, (150, 160, 166))
        s = [q for q in gk.sides(W) if q.n[1] > 0.5][0]                    # the canopy with the letters
        s.box(m, s.L * 0.42, s.L + 4.5, 276.35, 277.25, BROWN, 4.6, 0.0, METAL)
        s.fill(d, A, "edem_t", box(s.L * 0.5, 276.42, s.L * 0.5 + 5.6, 277.18), 4.62)
        e = Side(s.uv(s.L + 4.5, 4.6), s.uv(s.L + 4.5, 0.0))
        e = e if e.n @ s.d > 0 else Side(e.b, e.a)
        e.fill(d, A, "edem_t", box(0.3, 276.42, 4.3, 277.18), 0.02)
        for x in (s.L * 0.45, s.L + 4.2):
            p = s.uv(x, 4.3)
            m.box(METAL, p[0] - 0.09, p[0] + 0.09, p[1] - 0.09, p[1] + 0.09, self.g(*p) - 0.3, 276.4, BROWN, skip=("-z",))


# ================================================================== the new block on the water
NC, _, nuv = place((6260.0, 28.0), 262.0, 306.0)


class Nuovo(NC):
    """Six floors in a grid of light concrete with bronze blinds, a canopy along the shops, the restaurant at the head,
    orange awnings over the terrace to the lake, solar panels on the roof."""
    P = nuv((6237.4, 30.2), (6244.2, 46.0), (6285.2, 27.6), (6278.1, 11.8))
    GROW = 2.6
    GRID, HEAD = (226, 206, 170), (188, 190, 184)

    def draw(self, m, d, A):
        rng = np.random.default_rng(9)
        P, zb, n = gk.ccw(self.P), 277.6, 6
        zt = 296.7
        h = (zt - 0.3 - zb) / n
        for s in gk.sides(P):
            low = min(self.g(*s.uv(q, 0.3)) for q in np.linspace(0.3, s.L - 0.3, 5)) - 1.2
            long, lake = s.L > 25, s.n[1] > 0.5
            col = self.GRID if long else self.HEAD
            k = int(round(s.L / 2.9))
            w = s.L / k
            cells = ("lam_a", "lam_b", "lam_c", "lam_a", "lam_d")
            ops, lod = [], []
            for i in range(n):
                z = zb + i * h
                for j in range(k):
                    if not long and s.n[0] > 0 and j > 0:              # the loggias at the head
                        lod.append((z, j * w + 0.3, (j + 1) * w - 0.05))
                    ops.append((box(j * w + 0.3, z + 0.3, (j + 1) * w - 0.05 if j + 1 < k else s.L - 0.3, z + h - 0.12), cells[int(rng.integers(5))]))
            gk.wall(m, d, A, s, box(0, zb, s.L, zt), ops, col, CONCRETE, reveal=0.42)
            q = 2 * int(k / 2)
            gz = max(self.g(*s.uv(x, 0.5)) for x in (0.5, s.L / 2, s.L - 0.5))
            shop = [(box(j * s.L / q + 0.2, gz + 0.1, (j + 1) * s.L / q - 0.2, 276.9), "vetrina_n" if j % 3 else "vetrina_c") for j in range(q)]
            gk.wall(m, d, A, s, box(0, low, s.L, zb), shop, self.HEAD, CONCRETE, reveal=0.35)
            if lake:
                for i in range(n):                                    # balconies along the water
                    z = zb + i * h
                    s.box(m, 0.0, s.L, z - 0.05, z + 0.17, hue(CONCRETE, col), 1.5, mat=CONCRETE)
                    glass_rail(m, d, [s.uv(0.0, 1.45), s.uv(s.L, 1.45)], z + 0.17, 1.0, (156, 186, 192), (150, 140, 124), 4.0)
                m.prism(CONCRETE, [tuple(s.uv(-0.6, 0)), tuple(s.uv(-0.6, 4.4)), tuple(s.uv(s.L + 9.5, 4.4)), tuple(s.uv(s.L + 9.5, 0))][::-1], 264.0, 273.35, hue(CONCRETE, (196, 194, 186)), bottom=False)
                glass_rail(m, d, [s.uv(-0.5, 4.3), s.uv(s.L + 9.4, 4.3)], 273.35, 1.05, (166, 196, 200), (190, 194, 196), 2.4)
                for j in range(12):
                    a = 2.2 + j * (s.L - 5) / 12
                    cz.awning(d, s, a, a + (s.L - 5) / 12 - 0.25, 276.7, 2.9, 0.75, (226, 96, 44), 0.25)
                    p = s.uv(a + 1.2, 2.5)
                    gg.table(d, p[0], p[1], 273.35, 0.1 * j, (206, 200, 190), (176, 150, 120))
                p = s.uv(s.L + 5.0, 1.8)
                m.tube(METAL, [m.F.W(*p, 273.3), m.F.W(*p, 276.4)], 0.05, (90, 92, 94), 6)
                sk.umbrella(m, *p, 273.35, 2.6, (246, 214, 60))
            else:
                a, b = (-0.3, s.L + 0.3) if long else (0.0, s.L)
                s.box(m, a, b, zb - 0.5, zb - 0.12, hue(CONCRETE, (150, 146, 136)), 2.5 if long else 1.6, mat=CONCRETE)
            for z, x0, x1 in lod:
                glass_rail(m, d, [s.uv(x0, 0.0), s.uv(x1, 0.0)], z + 0.3, 1.0, (166, 196, 200), (150, 140, 124))
            if not long and s.n[0] > 0:
                s.fill(d, A, "arrivo", box(0.8, zb - 1.05, s.L - 0.8, zb - 0.55), 0.03, CUT)
        Q = Polygon(P)
        sk.m_flat(m, "bld_roof_flat", Q.buffer(-0.3, join_style="mitre"), zt - 0.25, (172, 176, 172), 4.0)
        for a, r in ((Q, 0), (Q.buffer(-0.3, join_style="mitre"), 1)):
            m.ring(CONCRETE, np.array(shapely.geometry.polygon.orient(a).exterior.coords)[:-1], zt - 0.3, zt + 0.1, hue(CONCRETE, (206, 204, 196)), 4.0, inward=bool(r))
        sk.m_flat(m, METAL, Q.difference(Q.buffer(-0.3, join_style="mitre")), zt + 0.1, (196, 198, 194))
        s = [q for q in gk.sides(P) if q.n[1] > 0.5][0]
        for i in range(4):                                             # the four fields of panels
            c = s.uv(6.5 + i * 8.6, -6.2)
            for a in range(5):
                for b in range(3):
                    q = [c + s.d * (a * 1.05 + x) - s.n * (b * 1.75 + y) for x, y in ((0, 0), (1.0, 0), (1.0, 1.65), (0, 1.65))]
                    zz = (zt + 0.15, zt + 0.15, zt + 0.55, zt + 0.55)
                    m.face("mp_kit_pv", *[(*p, z) for p, z in zip(q, zz)], (0, 0, 1), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])


VETRO = [Vetro]
FILA = [Portici, Vittoria, Terrazze]
EDEN = [Eden, EdenCitta]
NUOVO = [Nuovo]
__all__ = ["VETRO", "FILA", "EDEN", "NUOVO", "ATLAS"]
