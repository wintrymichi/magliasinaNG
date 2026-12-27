"""The smaller Brissago island (Isolino di Sant'Apollinare) by hand (step "brissago"): the roofless church of the 12th century, the
custodian's house, the kitchen garden with its frames and sheds, the breakwater of timber. Measured on SWISSIMAGE and
swissSURFACE3D; look: free photos (docs/brissago_foto.md)."""
import math

import numpy as np
import shapely
from brissago_kit import (CUT, DRY, IRON, MASON, METAL, PALE, SMOOTH, WOOD, Polygon, Side, box, cespo, floor, framed, gk, hanging, hue, pl, sk, sv, wall_line)
from stazioni_kit import arch, rect

CC, CX, c_uv = framed((-10546.6, 15722.7), (-10536.6, 15728.5))        # u to the apse (north-east), v to the north-west
PIODE = "bld_roof_piode"
OLD_STONE = (156, 148, 134)


class Apollinare(CC):
    """The church: four walls of rubble under the open sky, the round apse under stone slabs, grass inside."""
    L, W, TH = 11.6, 8.0, 0.75
    P = [(0.0, 0.0), (11.6, 0.0), (11.6, 8.0), (0.0, 8.0)]
    MORE = ([(11.0, 1.2), (14.6, 1.6), (14.6, 6.4), (11.0, 6.8)], [(-2.0, 7.0), (1.0, 7.0), (1.0, 9.6), (-2.0, 9.6)])

    def draw(self, m, d, A):
        L, W, T = self.L, self.W, self.TH
        zg = max(self.g(u, v) for u in (1.5, 6, 10) for v in (1.5, 4, 6.5))
        zb = min(self.g(u, v) for u in (0, 6, L) for v in (0, W)) - 0.9
        rng = np.random.default_rng(1180)
        col, S = hue(MASON, OLD_STONE), gk.sides(self.P)
        holes = {0: [arch(3.0, zg + 1.7, 0.42, 1.25), arch(7.6, zg + 1.7, 0.42, 1.25)], 1: [arch(W / 2, zg - 0.02, 3.1, 3.6)],
                 2: [arch(L - 7.6, zg + 1.7, 0.42, 1.25)], 3: [arch(W / 2, zg - 0.02, 1.25, 2.35), box(W / 2 - 0.35, zg + 3.3, W / 2 + 0.35, zg + 3.85)]}
        base = {0: 4.55, 1: 4.95, 2: 4.75, 3: 5.0}
        corner = [zg + 4.7, zg + 4.75, zg + 4.9, zg + 4.85]
        for i, s in enumerate(S):                                         # the tops are worn, never level
            X = np.arange(0, s.L + 0.01, s.L / round(s.L / 0.7))
            Z = zg + base[i] + rng.uniform(-0.16, 0.16, len(X))
            Z[0], Z[-1] = corner[i], corner[(i + 1) % 4]
            g = Polygon([(0, zb), (s.L, zb), *list(zip(X, Z))[::-1]])
            hs = shapely.unary_union(holes[i])
            s.panel(m, MASON, g.difference(hs), col, 0.0, 3.0)
            r = Side(s.uv(s.L, -T), s.uv(0, -T))
            flip = lambda q, s=s: shapely.affinity.scale(q, -1, 1, origin=(s.L / 2, 0))
            r.panel(m, MASON, flip(g.difference(hs)).intersection(box(T, zg - 0.4, s.L - T, 999)), col, 0.0, 3.0)
            for h in holes[i]:
                s.rims(m, MASON, box(*h.buffer(1).bounds).difference(h), col, -T, 0.0, 3.0, holes_only=True)
                w0, z0, w1, z1 = h.bounds
                if w1 - w0 > 0.6:                                         # dressed stones round the doors
                    s.plate(d, h.buffer(0.22).difference(h).difference(box(-9, zb, 99, zg)), hue(SMOOTH, (170, 164, 152)), -0.02, 0.025, SMOOTH, 2.0)
            for a, b, za, zb_ in zip(X[:-1], X[1:], Z[:-1], Z[1:]):
                ia, ib = max(a, T) if a == 0 else a, min(b, s.L - T) if b == X[-1] else b
                m.face(SMOOTH, (*s.uv(a), za), (*s.uv(b), zb_), (*s.uv(ib, -T), zb_), (*s.uv(ia, -T), za), (0, 0, 1), hue(SMOOTH, (168, 164, 154)), 2.0)
        R = 2.35                                                          # the apse
        k = 12
        t = np.linspace(-math.pi / 2, math.pi / 2, k + 1)
        ring = lambda r: [(L + r * math.cos(x) * 1.02, W / 2 + r * math.sin(x)) for x in t]
        o, i_ = ring(R), ring(R - 0.6)
        ze, zc = zg + 3.0, zg + 4.35
        for a, b, c, e in zip(o[:-1], o[1:], i_[:-1], i_[1:]):
            q = Side(a, b)
            q.panel(m, MASON, box(0, zb, q.L, ze), col, 0.0, 3.0)
            r = Side(e, c)
            r.panel(m, MASON, box(0, zg - 0.3, r.L, ze + 0.9), hue(MASON, (170, 162, 150)), 0.0, 3.0)
            f0, f1 = np.array(a) + (np.array(a) - (L, W / 2)) * 0.1, np.array(b) + (np.array(b) - (L, W / 2)) * 0.1
            top = (L - 0.02, W / 2, zc)
            n = np.cross(np.subtract((*f1, ze), (*f0, ze)), np.subtract(top, (*f0, ze)))
            nn = np.array([*(n[0] * m.F.T + n[1] * m.F.N), n[2]])
            m.tri(PIODE, [m.F.W(*f0, ze), m.F.W(*f1, ze), m.F.W(*top)], nn, [(0, 0), (0.25, 0), (0.12, 0.9)], hue(PIODE, (150, 146, 138)))
            g = np.array(f1) - f0
            m.face(PIODE, (*f0, ze - 0.14), (*f1, ze - 0.14), (*f1, ze), (*f0, ze), (g[1], -g[0], 0), hue(PIODE, (130, 126, 118)), 3.0)
        for x in (math.pi * 0.25, -math.pi * 0.25):                       # two slits in it
            c = np.array((L + R * math.cos(x) * 1.02, W / 2 + R * math.sin(x)))
            e = np.array([-math.sin(x), math.cos(x)])
            Side(c - e * 0.14, c + e * 0.14).fill(d, A, "buio", box(0, zg + 1.2, 0.28, zg + 2.0), 0.06)
        m.box(MASON, -1.5, 0.05, W - 0.7, W, zb, zg + 1.9, col, 3.0, skip=("-z",))            # what is left of a buttress
        s = S[0]
        hanging(d, A, s, 8.4, 11.4, zg + 4.7, 2.6, "edera", 0.02, rng)
        hanging(d, A, S[2], 0.2, 3.6, zg + 4.9, 3.2, "edera", 0.02, rng)


HC, HX, h_uv = framed((-10539.5, 15755.0), (-10531.0, 15763.0))        # u along the house to the north-east, v to the lake (north-west)


class Custode(HC):
    """The custodian's house: two pale storeys, brown shutters, the hipped roof of stone slabs, a saint faded on the lake front."""
    P = [(0.5, 0.5), (11.2, 0.5), (11.2, 6.7), (0.5, 6.7)]
    GROW = 1.9
    OLD = [h_uv((-10549.0, 15759.5), (-10540.0, 15751.8), (-10534.5, 15756.0), (-10525.5, 15763.5), (-10536.0, 15773.5))]

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        zb = min(self.g(u, v) for u in (0.5, 6, 11) for v in (0.5, 6.7)) - 1.0
        fl = max(self.g(u, 0.0) for u in (1, 6, 11)) + 0.05
        ze = 204.35
        roof = gk.eaves(P, ze, 0.62, 0.62)
        cream, brown = (236, 212, 190), (134, 78, 52)
        S = gk.sides(P)
        for i, s in enumerate(S):
            L = s.L
            if i == 2:                                                    # the lake front, as the photo has it (its left is the north-east end)
                ops = [(rect(0.2 * L, 201.75, 0.95, 1.45), "cust_a"), (rect(0.83 * L, 201.75, 0.95, 1.45), "cust_a"), (rect(0.2 * L, 198.35, 1.0, 1.4), "cust_a"),
                       (rect(0.45 * L, 199.05, 0.75, 0.42), "cust_b"), (rect(0.8 * L, 199.4, 0.75, 0.42), "cust_b")]
            elif i == 0:
                ops = [(rect(x * L, 201.75, 0.95, 1.45), "cust_a") for x in (0.16, 0.5, 0.84)] + [(rect(0.5 * L, fl, 1.1, 2.15), "porta"), (rect(0.16 * L, 198.35, 0.95, 1.4), "cust_a"),
                                                                                                  (rect(0.84 * L, 198.35, 0.95, 1.4), "cust_a")]
            else:
                ops = [(rect(x * L, z, 0.9, 1.4), "cust_a") for x in (0.28, 0.74) for z in (201.75, 198.35)]
            gk.wall(m, d, A, s, roof.under(s, zb), ops, cream, zones=[(zb, 197.75, (150, 140, 126), MASON)], reveal=0.2)
            for g, c in ops:
                x0, z0, x1, z1 = g.bounds
                s.box(d, x0 - 0.12, x1 + 0.12, z0 - 0.1, z0, hue(SMOOTH, (196, 190, 178)), 0.09, 0.0, SMOOTH)
                if c == "cust_a":
                    w = (x1 - x0) / 2 + 0.03
                    for a in (x0 - w - 0.03, x1 + 0.03):
                        s.box(d, a, a + w, z0, z1, brown, 0.07, 0.03, METAL)
                        s.fill(d, A, "bruna", box(a, z0, a + w, z1), 0.075)
                elif c == "cust_b":
                    s.plate(d, g.buffer(0.12, join_style="mitre").difference(g), pl((246, 242, 232)), 0.0, 0.03)
            for a, b in ((0, 0.4), (L - 0.4, L)):
                s.box(d, a, b, 197.75, roof.z(s.uv(0.2)) - 0.1, pl((248, 240, 228)), 0.02)
            if i == 2:
                s.fill(d, A, "affresco", box(0.5 * L - 0.75, 201.0, 0.5 * L + 0.75, 203.3), 0.012, CUT)
        roof.build(m, PIODE, (142, 128, 112), th=0.14, trim=(110, 96, 80), soffit=(120, 100, 80))
        roof.ridges(d, PIODE, (130, 118, 104), 0.08)
        gk.chimney(m, 4.4, 4.9, 204.5, 207.0, 0.5, 0.5, (186, 132, 110))
        gk.chimney(m, 7.2, 4.6, 205.0, 207.1, 0.34, 0.34, (150, 140, 130))
        T = Polygon([(1.2, 0.5), (1.2, -3.6), (4.2, -4.4), (6.8, -3.2), (7.4, 0.5)])                 # the court of slabs before the door
        sk.m_flat(m, SMOOTH, T, fl, hue(SMOOTH, (178, 172, 162)), 2.0)
        m.ring(SMOOTH, gk.ccw(np.array(T.exterior.coords)[:-1]), fl - 0.8, fl, hue(SMOOTH, (150, 146, 138)), 2.0)


OC, OX, o_uv = framed((-10532.2, 15743.2), (-10523.6, 15751.4))        # u along the sheds to the north-east, v to the north-west


class Orto(OC):
    """The kitchen garden: a glasshouse and a tool shed side by side, seven raised beds, a small hut, a wire fence."""
    P = [(0.0, 0.0), (11.0, 0.0), (11.0, 6.4), (0.0, 6.4)]
    GROW = 1.6
    OLD = [o_uv((-10541.5, 15749.0), (-10531.0, 15739.0), (-10520.5, 15749.0), (-10528.5, 15760.0), (-10535.0, 15756.5))]
    MORE = (o_uv((-10553.0, 15741.2), (-10550.6, 15740.2), (-10548.8, 15742.4), (-10551.4, 15744.4)),)

    def draw(self, m, d, A):
        g0 = max(self.g(u, v) for u in (0.5, 5, 10) for v in (0.5, 3, 6)) + 0.04
        lo = g0 - 1.2
        a = [(0.0, 0.0), (9.6, 0.0), (9.6, 2.6), (0.0, 2.6)]                # the shed, sheet roof
        r = gk.gable(a, (1, 0), g0 + 1.95, g0 + 2.45, 0.25)
        for i, s in enumerate(gk.sides(a)):
            ops = [(rect(x, g0 + 0.02, 0.95, 1.8), "porta") for x in (2.0, 6.6)] if i == 0 else []
            gk.wall(m, d, A, s, r.under(s, lo), ops, (150, 126, 100), WOOD, reveal=0.06)
        r.build(m, gk.SHEET, (164, 160, 150), th=0.06, trim=(120, 112, 100), soffit=(140, 120, 98))
        b = [(1.0, 3.2), (9.8, 3.2), (9.8, 6.2), (1.0, 6.2)]                # the glasshouse
        r = gk.gable(b, (1, 0), g0 + 1.7, g0 + 2.6, 0.05)
        for s in gk.sides(b):
            shape = r.under(s, lo)
            s.panel(m, SMOOTH, shape.intersection(box(-1, lo, 99, g0 + 0.4)), hue(SMOOTH, (170, 164, 154)), 0.0, 2.0)
            n = max(1, round(s.L / 1.5))
            for j in range(n):
                p = shape.intersection(box(s.L * j / n, g0 + 0.4, s.L * (j + 1) / n, 999))
                s.fill(m, A, "serra", p, 0.0)
        for poly, (p, q, c, e, k) in r.faces():
            P = np.array(shapely.geometry.polygon.orient(poly).exterior.coords)[:-1]
            zz = lambda x, p=p, q=q, c=c: p * x[0] + q * x[1] + c
            if len(P) == 4:
                m.face("mp_kit_vetro", *[(*x, zz(x)) for x in P], (-p, -q, 1.0), (170, 184, 178))
        for u in np.arange(1.0, 9.9, 1.1):
            for v0, v1, z0, z1 in ((3.2, 4.7, g0 + 1.7, g0 + 2.6), (4.7, 6.2, g0 + 2.6, g0 + 1.7)):
                sv.beam(d, (u, v0, z0 + 0.03), (u, v1, z1 + 0.03), 0.05, 0.05, (206, 208, 202))
        rng = np.random.default_rng(8)
        beds = [(-10536.4, 15743.4), (-10534.4, 15741.6), (-10532.5, 15739.8), (-10530.7, 15738.0), (-10526.6, 15744.6)]
        t = np.array([0.72, 0.69])
        for i, c in enumerate(beds):                                      # raised beds under brown cloth, some with greens
            P = [o_uv(tuple(np.array(c) + t * x + np.array([-t[1], t[0]]) * y))[0] for x, y in ((-1.9, -0.62), (1.9, -0.62), (1.9, 0.62), (-1.9, 0.62))]
            z = self.g(*o_uv(c)[0])
            m.prism(WOOD, P, z - 0.5, z + 0.42, hue(WOOD, (132, 104, 78)), 2.0, top_mat=SMOOTH, top_col=hue(SMOOTH, (150, 124, 104) if i % 2 else (104, 82, 62)))
            if not i % 2:
                for k in range(6):
                    p = np.array(P[0]) + (np.array(P[1]) - P[0]) * (k + 0.5) / 6 + (np.array(P[3]) - P[0]) * 0.5
                    cespo(d, A, *p, z + 0.38, 0.3, 0.4, "cespuglio", rng, 2)
        h = self.MORE[0]                                                  # the hut in the grass
        z = max(self.g(*p) for p in h)
        r = gk.gable(h, np.subtract(h[1], h[0]), z + 1.9, z + 2.6, 0.2)
        for i, s in enumerate(gk.sides(h)):
            gk.wall(m, d, A, s, r.under(s, z - 0.8), [(rect(s.L / 2, z + 0.03, 0.8, 1.7), "porta")] if i == 1 else [], (168, 146, 118), WOOD, reveal=0.05)
        r.build(m, gk.SHEET, (190, 186, 176), th=0.06, trim=(150, 132, 108), soffit=(150, 132, 108))
        F = o_uv((-10537.6, 15741.8), (-10528.2, 15731.4), (-10526.0, 15733.4))
        sv.bars_rail(m, d, F, self.g, 1.1, (96, 104, 92), posts=2.0, k=5)


class Frangiflutti(OX):
    """The breakwater: old beams between piles, a little over the water; the small landing at its foot."""
    AT = o_uv((-10515.5, 15779.0))[0]

    def draw(self, m, d, A):
        a, b = o_uv((-10524.6, 15772.8), (-10507.8, 15784.8))
        s = Side(a, b)
        rng = np.random.default_rng(2)
        for k, z in enumerate((193.05, 193.35, 193.65, 193.95)):
            s.box(m, 0, s.L, z - 0.14, z + 0.13, hue(WOOD, (118 + 5 * k, 104 + 4 * k, 86 + 3 * k)), 0.13, -0.13, WOOD)
        for x in np.arange(0.3, s.L, 1.9):
            for o in (0.28, -0.28):
                p = m.F.W(*s.uv(x, o), 0)[:2]
                m.tube(WOOD, [(*p, 187.0), (*p, 194.3 + rng.uniform(0, 0.4))], 0.13, hue(WOOD, (110, 98, 84)), 6)
        P = o_uv((-10529.6, 15769.0), (-10526.6, 15771.8), (-10524.2, 15774.2), (-10527.0, 15775.6), (-10531.0, 15772.4))
        floor(m, Polygon(gk.ccw(P)), 194.75, 189.0, SMOOTH, (170, 164, 154), MASON, DRY, rim=0.35, rim_col=PALE)
        wall_line(m, [P[4], P[3]], 194.5, 195.1, 0.4, DRY)


ISOLINO = (Apollinare, Custode, Orto, Frangiflutti)
__all__ = ["IRON", "ISOLINO"]
