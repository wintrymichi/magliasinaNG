"""The lake side and the railway station of Paradiso by hand (step "paradiso"): the fountain with the kneeling figure, the
jet in the lake, the rowing boats hauled up along the promenade with the four jetties, the kiosk with the green roof, the
terrace with the chess board; platforms, stairs, lifts and shelters of the station under its footbridge.
Measured on the orthophoto and the survey; looks from free street photos (docs/paradiso_foto.md)."""
import math

import gandria_riva as gr
import gottardo_kit as gk
import numpy as np
import stazioni_kit as sk
from salvatore_kit import (ATLAS, CONCRETE, CUT, GLASS, METAL, SMOOTH, WOOD, LineString, Polygon, Side, bars_rail, beam, box, cz, gg, glass_rail, hue, place, rect, slab)

LAKE = 270.48
RC, RX, uv = place((6080.0, 190.0), 262.0, 290.0)

# the water side of the promenade's wall, from the kiosk to the round place (orthophoto)
SHORE = [(6031.5, 248.0), (6034.5, 240.0), (6041.0, 230.0), (6050.0, 217.5), (6060.0, 205.0), (6070.0, 194.0), (6080.0, 185.0), (6090.0, 177.0), (6099.0, 171.5)]
JETTIES = [((6034.0, 237.0), (6046.0, 243.0)), ((6048.0, 224.0), (6056.0, 229.0)), ((6060.0, 204.0), (6069.0, 213.0)), ((6073.0, 187.0), (6083.0, 197.0))]


class Fontana(RX):
    """The blue basin on the round place, a bronze figure kneeling on its rock, stone paving round it."""
    AT = (6116.0, 137.0)

    def draw(self, m, d, A):
        cx, cy = uv(self.AT)[0]
        ell = lambda a, b, n=40: [(cx + a * math.cos(t), cy + b * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n + 1)[:-1]]
        g = [self.g(*p) for p in ell(5.9, 7.3)]
        z, lo = max(g) + 0.02, min(g) - 0.5
        out, inn, grass = Polygon(ell(5.6, 7.0)), Polygon(ell(5.1, 6.5)), Polygon(ell(7.4, 8.8))
        slab(m, grass.difference(out), z + 0.06, z + 0.06 - lo, (150, 152, 150), SMOOTH, tile=2.0)
        slab(m, out.difference(inn), z + 0.5, z + 0.5 - lo, (206, 206, 200), SMOOTH, tile=2.0)
        sk.m_flat(m, GLASS, inn, z + 0.36, (72, 158, 196))
        rng = np.random.default_rng(3)
        W = m.F.W
        for x, y, r, h in ((0, 0, 1.0, 0.55), (0.7, 0.4, 0.7, 0.4), (-0.7, -0.3, 0.8, 0.42), (0.1, -0.8, 0.6, 0.35)):
            m.blob(SMOOTH, W(cx + x, cy + y, z + 0.35 + h * 0.4), (r, r * 0.8, h), hue(SMOOTH, (120, 116, 106)), rng, 8)
        still = np.random.default_rng(0)
        br = (70, 62, 46)
        F = lambda a, b, c: W(cx + a, cy + b, z + 0.85 + c)
        for c, r in (((0.05, 0, 0.32), (0.24, 0.2, 0.2)), ((-0.02, 0, 0.62), (0.17, 0.2, 0.32)), ((0.0, 0, 0.92), (0.15, 0.23, 0.16)), ((0.03, 0, 1.24), (0.12, 0.11, 0.15))):
            d.blob(METAL, F(*c), r, br, still, 9)
        for q in (-1, 1):                                          # the legs under it, the arms to the water
            d.tube(METAL, [F(0.05, 0.12 * q, 0.3), F(0.46, 0.17 * q, 0.2), F(-0.2, 0.18 * q, 0.02)], 0.1, br, 8)
            d.tube(METAL, [F(0.0, 0.22 * q, 0.95), F(0.24, 0.3 * q, 0.66), F(0.48, 0.12 * q, 0.6)], 0.055, br, 7)
        for i in range(10):
            t = 2 * math.pi * i / 10
            p, q = (cx + 4.7 * math.cos(t), cy + 6.0 * math.sin(t)), (cx + 2.6 * math.cos(t), cy + 3.4 * math.sin(t))
            pts = [W(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, z + 0.36 + 4.4 * k * (1 - k)) for k in np.linspace(0, 1, 7)]
            d.tube(GLASS, pts, 0.022, (226, 240, 246), 5)


class Getto(RX):
    """The jet out in the lake: a small raft, the white plume."""
    AT = (6148.0, 185.0)

    def draw(self, m, d, A):
        u, v = uv(self.AT)[0]
        m.box(METAL, u - 1.7, u + 1.7, v - 1.7, v + 1.7, LAKE - 0.3, LAKE + 0.28, (196, 198, 196), skip=("-z",))
        m.tube(METAL, [m.F.W(u, v, LAKE), m.F.W(u, v, LAKE + 0.7)], 0.09, (120, 124, 126), 8)
        for i in range(3):
            t = math.pi * i / 3
            e = np.array([math.cos(t), math.sin(t)]) * 2.4
            s = Side((u - e[0], v - e[1]), (u + e[0], v + e[1]))
            for r in (s, Side(s.b, s.a)):
                r.fill(d, A, "getto", box(0, LAKE + 0.25, s.L, LAKE + 13.0), 0.004, CUT)


class Barche(RX):
    """The boats along the promenade, most of them under a cover, the bow to the wall."""
    AT = (6060.0, 206.0)

    def draw(self, m, d, A):
        L = LineString(uv(*SHORE))
        J = [LineString(uv(*j)) for j in JETTIES]
        rng = np.random.default_rng(12)
        P = np.array(L.coords)
        inland = lambda p, q: np.array([-(q[1] - p[1]), q[0] - p[0]]) / np.hypot(*(q - p))
        s = 1.0
        cover = ((214, 214, 206), (188, 200, 204), (60, 92, 116), (226, 222, 206), (150, 160, 158))
        while s < L.length - 1:
            p, q = np.array(L.interpolate(s - 0.5).coords[0]), np.array(L.interpolate(s + 0.5).coords[0])
            n = inland(p, q)
            c = (p + q) / 2
            if (n @ (np.array(uv((6060.0, 170.0))[0]) - c)) > 0:       # out over the water
                n = -n
            ln = rng.uniform(4.6, 5.6)
            c = c + n * (ln / 2 + 0.9)
            if min(j.distance(LineString([c - n * ln / 2, c + n * ln / 2])) for j in J) > 1.3 and rng.random() > 0.07:
                a = math.atan2(-n[1], -n[0]) + rng.uniform(-0.12, 0.12)
                hi, lo = (max(self.g(*(c - n * ln * k)), LAKE - 0.18) for k in (0.38, -0.38))
                kind = "covered" if rng.random() < 0.72 else "open"
                gr.boat(d, *m.F.W(*c, 0)[:2], (hi + lo) / 2 + 0.05, a, ln, kind, cover[int(rng.integers(5))], (hi - lo) / (0.76 * ln))
            s += rng.uniform(1.95, 2.5)
        assert len(P)


class Pontili(RX):
    """Four plank jetties on posts."""
    AT = (6040.0, 240.0)

    def draw(self, m, d, A):
        for a, b in JETTIES:
            s = Side(*uv(a, b))
            z = 271.3
            s.box(m, -1.0, s.L, z - 0.07, z, hue(WOOD, (142, 116, 92)), 0.75, -0.75, WOOD)
            for x in np.arange(1.5, s.L + 0.1, 3.0):
                for o in (-0.7, 0.7):
                    p = s.uv(min(x, s.L - 0.1), o)
                    m.tube(METAL, [m.F.W(*p, z - 5.0), m.F.W(*p, z + 0.75)], 0.08, (104, 96, 86), 7)
                s.box(d, x - 0.06, x + 0.06, z - 0.25, z - 0.07, (120, 100, 82), 0.7, -0.7, METAL)
            p = s.uv(s.L - 0.3, 0.0)
            d.box(METAL, p[0] - 0.12, p[0] + 0.12, p[1] - 0.12, p[1] + 0.12, z, z + 0.5, (206, 60, 44), skip=("-z",))


class Chiosco(RC):
    """The kiosk: glass between posts under a wide green metal roof, the dark awning over its terrace."""
    P = uv((6010.0, 256.4), (6015.6, 257.6), (6012.0, 270.4), (6012.4, 273.2), (6009.8, 274.2), (6007.0, 272.6), (6005.0, 272.6), (6004.4, 270.6), (6006.4, 268.8))
    GROW = 0.6
    GREEN = (142, 176, 148)

    def draw(self, m, d, A):
        P = Polygon(gk.ccw(self.P)).buffer(-0.9, join_style="mitre")
        zt = 275.1
        for s in gk.sides(np.array(P.exterior.coords)[:-1]):
            gz = [self.g(*s.uv(q, 0.3)) for q in (0.1, s.L - 0.1)]
            n = max(1, int(round(s.L / 2.2)))
            ops = [(rect(s.L * (i + 0.5) / n, max(gz) + 0.12, s.L / n - 0.22, 2.4), "vetrina_a" if i % 3 else "vetrina_b") for i in range(n)]
            gk.wall(m, d, A, s, box(0, min(gz) - 0.9, s.L, zt - 0.35), ops, (206, 198, 180), reveal=0.12)
        R = Polygon(self.P).buffer(0.35)
        slab(m, R, zt, 0.32, self.GREEN, under=(222, 218, 206))
        slab(m, R.buffer(-0.9), zt + 0.16, 0.2, (156, 188, 160))
        a, b = np.array(uv((6012.8, 257.0))[0]), np.array(uv((6008.6, 271.6))[0])   # the seams of the sheets
        s = Side(a, b)
        for x in np.arange(0.4, s.L, 1.1):
            s.box(d, x - 0.03, x + 0.03, zt + 0.155, zt + 0.2, (120, 156, 128), 2.6, -2.3, METAL)
        Q = uv((6003.8, 274.0), (6010.4, 276.2), (6011.8, 279.6), (6004.6, 280.0))
        z = max(self.g(*p) for p in Q)
        for w in (1, -1):
            sk.m_flat(d, "mp_kit_tenda", Polygon(Q), z + 2.75, (58, 60, 66), up=w > 0)
        for p in Q:
            m.tube(METAL, [m.F.W(*p, self.g(*p) - 0.1), m.F.W(*p, z + 2.75)], 0.04, (70, 72, 76), 6)
        c = np.mean(Q, 0)
        for i, (x, y) in enumerate(((-2.0, 0.7), (0.2, 1.0), (2.2, 1.1), (-1.8, -1.0), (0.6, -0.9))):
            gg.table(d, c[0] + x, c[1] + y, self.g(c[0] + x, c[1] + y) + 0.02, 0.3 * i, (232, 232, 228), (92, 60, 48))
        for y in (262.0, 265.6, 269.0):
            u, v = uv((6016.4 - (y - 262.0) * 0.24, y))[0]
            gg.table(d, u + 0.6, v, self.g(u + 0.6, v) + 0.02, 0.4, (232, 232, 228), (92, 60, 48))
        s = [q for q in gk.sides(self.P) if q.n[0] > 0.9][0]
        cz.awning(d, s, 1.0, s.L - 1.0, 274.55, 2.1, 0.45, (236, 232, 220), 0.25)
        s.fill(d, A, "chiosco", box(s.L / 2 - 2.0, 274.82, s.L / 2 + 2.0, 275.08), 0.42)


class Scacchi(RX):
    """The terrace over the water beside the landing place: a big chess board, stone benches, the name for the boats."""
    AT = (6023.0, 271.0)

    def draw(self, m, d, A):
        Q = uv((6018.0, 276.6), (6020.4, 263.8), (6029.0, 266.4), (6025.8, 278.8))
        z = 271.78
        slab(m, Polygon(Q), z, 2.6, (168, 124, 108), SMOOTH, under=(120, 100, 92), tile=2.0)
        s = Side(Q[1], Q[2])
        o = np.array(uv((6022.6, 271.6))[0])
        e, f = s.d, s.n
        for i in range(8):
            for j in range(8):
                k = [o + e * (0.36 * (i + x - 4)) + f * (0.36 * (j + y - 4)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
                sk.m_flat(d, SMOOTH, Polygon(k), z + 0.012, hue(SMOOTH, (230, 228, 220) if (i + j) % 2 else (60, 58, 58)))
                if (j in (0, 1, 6, 7)) and i % 2 == j % 2:
                    c = np.mean(k, 0)
                    d.tube(METAL, [m.F.W(*c, z), m.F.W(*c, z + (0.55 if j in (0, 7) else 0.36))], 0.075, (236, 234, 226) if j < 4 else (40, 38, 38), 8)
        for a, b in ((Q[1], Q[2]), (Q[2], Q[3])):
            r = Side(a, b)
            for x in np.arange(0.4, r.L - 1.6, 2.5):
                r.box(m, x, x + 1.8, z, z + 0.45, hue(SMOOTH, (170, 170, 164)), -0.1, -0.55, SMOOTH)
        glass_rail(m, d, [Q[1], Q[2], Q[3]], z, 1.05, (160, 190, 196), (120, 124, 126), 2.4)
        p = np.array(Q[3]) + (-0.3, 0.2)
        u, v = p
        for q in (-1.5, 1.5):
            m.box(METAL, u + q - 0.05, u + q + 0.05, v - 0.05, v + 0.05, z - 1.0, z + 3.4, (90, 94, 98), skip=("-z",))
        sk.two_faced(m, d, A, "sbarco", u, v, z + 2.75, 3.1, 0.62, "v", 0.08, (28, 60, 110))


RIVA = [Fontana, Getto, Barche, Pontili, Chiosco, Scacchi]

# ================================================================== the station
SC, SX, suv = place((6020.0, -155.0), 285.0, 330.0)
# the outer rails of the two tracks as the level has them: x, y north, y south, z of the rail
RAILS = [(5943.0, -183.5, -189.0, 303.6), (5959.0, -176.8, -182.35, 303.36), (5975.0, -170.05, -175.4, 303.12), (5991.0, -162.9, -168.5, 302.91), (6007.0, -156.2, -161.6, 302.87),
         (6023.0, -149.4, -154.7, 302.65), (6039.0, -142.7, -148.35, 302.23), (6055.0, -136.85, -142.7, 301.74), (6071.0, -132.2, -137.6, 301.68), (6087.0, -128.3, -133.6, 301.63),
         (6103.0, -125.1, -130.2, 301.42)]
BLUE, STEEL, TURQ = (24, 44, 104), (128, 134, 138), (96, 178, 184)
OVER = (6049.5, 6066.5)                                     # the road under the tracks


def edge(north, x0, x1, step=4.0):
    """The points of the outer rail between x0 and x1, the unit vector away from the tracks and the platform's height."""
    R = np.array(RAILS)
    y = R[:, 1 if north else 2]
    X = np.linspace(x0, x1, int((x1 - x0) / step) + 1)
    k = np.gradient(np.interp(X, R[:, 0], y), X)
    k = np.convolve(np.pad(k, 2, mode="edge"), np.ones(5) / 5, "valid")
    n = np.stack([-k, np.ones(len(X))], 1) / np.hypot(k, 1)[:, None]
    P = np.stack([X - 6020.0, np.interp(X, R[:, 0], y) + 155.0], 1)
    return P, n if north else -n, np.interp(X, R[:, 0], R[:, 3]) + 0.55


class Marciapiede(SX):
    """One platform along the bend: it follows the rails in plan and height. Offsets are metres from the outer rail."""
    AT = (6020.0, -145.0)
    NORTH, X, WIDE = True, (5957.0, 6100.0), 4.3
    NEAR = 0.95

    def strip(self, m, mat, a, b, dz, col, tile=1.0):
        P, n, z = self.line
        a, b = np.minimum(a, self.wide)[:, None], np.minimum(b, self.wide)[:, None]
        if (b - a).max() < 0.02:
            return
        A_, B_ = P + n * a, P + n * b
        for i in range(len(P) - 1):
            q = [(*A_[i], z[i] + dz), (*A_[i + 1], z[i + 1] + dz), (*B_[i + 1], z[i + 1] + dz), (*B_[i], z[i] + dz)]
            m.face(mat, *q, (0, 0, 1), hue(mat, col), tile, uvs=[(p[0] / tile, p[1] / tile) for p in q])

    def skirt(self, m, o, out, deep):
        P, n, z = self.line
        Q = P + n * np.minimum(o, self.wide)[:, None]
        for i in range(len(P) - 1):
            x = P[i][0] + 6020.0
            low = 0.75 if OVER[0] - 3 < x < OVER[1] else deep
            m.face(CONCRETE, (*Q[i], z[i] - low), (*Q[i + 1], z[i + 1] - low), (*Q[i + 1], z[i + 1]), (*Q[i], z[i]), (*(n[i] * out), 0), hue(CONCRETE, (164, 162, 154)), 4.0)

    def lay(self, g):
        """The line of the platform and how wide it is: it ends where the bank rises over it."""
        self.line = P, n, z = edge(self.NORTH, *self.X)
        O = np.arange(self.NEAR + 1.5, self.NEAR + self.WIDE + 0.01, 0.2)
        w = np.array([max([O[0], *(o for o in O if max(g(*(p + e * q)) for q in O[O <= o]) < h - 0.03)]) for p, e, h in zip(P, n, z)])
        self.wide = np.minimum(np.minimum(w, np.roll(w, 1)), np.roll(w, -1))
        self.wide[[0, -1]] = w[[0, -1]]
        return self

    def at(self, x, o):
        """Frame point and height of the platform at the level's x, o metres from the rail, on the platform where it narrows."""
        P, n, z = self.line
        f = lambda c: float(np.interp(x - 6020.0, P[:, 0], c))
        if o < self.NEAR + self.WIDE:
            o = min(o, max(f(self.wide) - (self.NEAR + self.WIDE - o), self.NEAR + 0.9))
        return np.array([f(P[:, 0]) + f(n[:, 0]) * o, f(P[:, 1]) + f(n[:, 1]) * o]), f(z), np.array([f(n[:, 0]), f(n[:, 1])])

    def draw(self, m, d, A):
        self.lay(self.g)
        a, b = self.NEAR, self.NEAR + self.WIDE
        self.strip(m, SMOOTH, a, a + 0.5, 0.0, (196, 194, 186), 2.0)
        self.strip(m, "bld_roof_flat", a + 0.5, b, 0.0, (128, 128, 126), 4.0)
        for q in (1.0, 1.2, 1.4):
            self.strip(d, SMOOTH, a + q, a + q + 0.09, 0.012, (236, 236, 230))
        self.skirt(m, a, -1, 1.0)
        self.skirt(m, b, 1, 2.6)
        P, n, z = self.line
        under = [i for i in range(len(P) - 1) if OVER[0] - 3 < P[i][0] + 6020.0 < OVER[1]]
        for i in under:                                            # the soffit over the road
            q = [(*(P[j] + n[j] * o), z[j] - 0.75) for j, o in ((i, a), (i + 1, a), (i + 1, self.wide[i + 1]), (i, self.wide[i]))]
            m.face(CONCRETE, *q, (0, 0, -1), hue(CONCRETE, (150, 148, 142)), 4.0)
        for i, w in ((0, -1), (len(P) - 1, 1)):
            p, q = P[i] + n[i] * a, P[i] + n[i] * self.wide[i]
            t = np.array([n[i][1], -n[i][0]]) * (1 if self.NORTH else -1) * w
            m.face(CONCRETE, (*p, z[i] - 2.0), (*q, z[i] - 2.0), (*q, z[i]), (*p, z[i]), (*t, 0), hue(CONCRETE, (164, 162, 154)), 4.0)
        for x0, x1 in self.RAILING:
            X = np.linspace(x0, x1, max(2, int((x1 - x0) / 4.0) + 1))
            Q = [self.at(x, b - 0.12) for x in X]
            H = lambda u, v, xs=np.array([q[0][0] for q in Q]), zs=np.array([q[1] for q in Q]): float(np.interp(u, xs, zs))
            bars_rail(m, d, [q[0] for q in Q], H, 1.1, (150, 156, 158), 0.0, 2.0, 3)
        for i, x in enumerate(np.arange(self.X[0] + 9.0, self.X[1] - 4.0, 17.0)):
            p, zz, nn = self.at(x, b - 0.55)
            self.lamp(m, d, p, zz, nn)
            if i % 2 == 0:
                self.board(m, d, A, "nome", *self.at(x + 7.0, b - 0.35), 2.7, 0.46, 2.35)
            else:
                self.board(m, d, A, "orario", *self.at(x + 6.0, b - 0.3), 0.85, 1.2, 0.85)
        for x in self.BENCHES:
            p, zz, nn = self.at(x, b - 0.7)
            self.bench(d, p, zz, nn)

    @staticmethod
    def lamp(m, d, p, z, n):
        W = m.F.W
        m.tube(METAL, [W(*p, z), W(*p, z + 5.2)], 0.06, STEEL, 8)
        c = p - n * 0.45
        d.tube(METAL, [W(*p, z + 4.9), W(*c, z + 5.25)], 0.03, STEEL, 6)
        d.tube(METAL, [W(*c, z + 5.2), W(*c, z + 5.28)], 0.42, (206, 210, 212), 16)

    @staticmethod
    def board(m, d, A, cell, p, z, n, w, h, up):
        t = np.array([-n[1], n[0]])
        s = Side(p - t * w / 2, p + t * w / 2)
        for x in (0.12, w - 0.12):
            s.box(m, x - 0.03, x + 0.03, z, z + up + h, STEEL, 0.03, -0.03, METAL)
        s.box(m, 0, w, z + up, z + up + h, BLUE, 0.05, -0.05, METAL)
        for r in (s, Side(s.b, s.a)):
            r.fill(d, A, cell, box(0.02, z + up + 0.02, w - 0.02, z + up + h - 0.02), 0.056)

    @staticmethod
    def bench(d, p, z, n):
        t = np.array([-n[1], n[0]])
        s = Side(p - t * 0.95, p + t * 0.95)
        for x in (0.25, 1.65):
            s.box(d, x - 0.04, x + 0.04, z, z + 0.42, (90, 92, 94), 0.22, -0.22, METAL)
        s.box(d, 0, 1.9, z + 0.42, z + 0.47, hue(WOOD, (150, 110, 76)), 0.25, -0.25, WOOD)
        back = 0.25 if s.n @ n > 0 else -0.25
        s.box(d, 0, 1.9, z + 0.58, z + 0.86, hue(WOOD, (150, 110, 76)), max(back, back - 0.04), min(back, back - 0.04), WOOD)


class Nord(Marciapiede):
    RAILING = ((6026.0, 6100.0),)
    BENCHES = (6003.0, 6012.0, 6034.0, 6076.0)


class Sud(Marciapiede):
    AT = (6020.0, -160.0)
    NORTH, X, WIDE = False, (5948.0, 6098.0), 4.0
    RAILING = ((5948.0, 5980.0), (6046.0, 6098.0))
    BENCHES = (6018.0, 6030.0, 6074.0)


class Passerella(SX):
    """What stands on the level's footbridge: the sides of turquoise glass, the stairs down to the platforms, the glass
    lifts; shelters, ticket machines and the clock below."""
    AT = (5997.0, -168.0)
    WEST = suv((5989.7, -156.6), (6000.1, -181.3))
    EAST = suv((5994.5, -154.7), (6005.3, -179.9))

    def draw(self, m, d, A):
        self.line = None
        zb = lambda v: 311.05 + 0.5 * min(1.0, max(0.0, (-v - 1.0) / 14.0))
        gaps = {0: ((0.0, 3.0), (17.0, 20.2)), 1: ((0.0, 2.4), (18.4, 21.6))}
        for k, (a, b) in enumerate((self.WEST, self.EAST)):
            s = Side(a, b)
            side = 1 if s.n @ (np.array(self.WEST[0]) - self.EAST[0]) * (1 if k == 0 else -1) > 0 else -1
            X = np.arange(0.0, s.L - 0.5, s.L / 14)
            for x in X:
                x1 = x + s.L / 14
                if any(x1 > g0 + 0.2 and x < g1 - 0.2 for g0, g1 in gaps[k]):
                    continue
                z = zb(s.uv(x)[1])
                for r, o in ((s, 0.2 * side + 0.02), (Side(s.b, s.a), -0.2 * side + 0.02)):
                    q0, q1 = (x, x1) if r is s else (s.L - x1, s.L - x)
                    r.panel(m, GLASS, box(q0 + 0.05, z - 1.0, q1 - 0.05, z + 1.25), TURQ, o)
                for y in (x, x1):
                    s.box(m, y - 0.05, y + 0.05, z - 1.2, z + 1.4, STEEL, 0.2 * side + 0.06, 0.2 * side - 0.06, METAL)
                s.box(m, x, x1, z + 1.25, z + 1.35, STEEL, 0.2 * side + 0.07, 0.2 * side - 0.07, METAL)
        n, s_ = Nord(), Sud()
        for b in (n, s_):
            b.lay(self.g)
        # the stairs: down to the west along the tracks
        self.stair(m, d, suv((5990.6, -157.6))[0], 310.15, n.at(5975.4, 0.95 + 4.3 + 1.3), 2.2)
        self.stair(m, d, suv((5998.0, -176.6))[0], 310.6, s_.at(5982.0, 0.95 + 4.0 + 1.3), 2.2)
        self.lift(m, d, A, suv((5998.0, -157.0))[0], n.at(5998.0, 2.6)[1], 313.6)
        self.lift(m, d, A, suv((6005.6, -175.2))[0], s_.at(6003.0, 3.0)[1], 314.0)
        self.shelter(m, d, A, s_, 6013.0, 0.95 + 4.0 + 0.95, 9.5)
        self.shelter(m, d, A, s_, 6043.0, 0.95 + 4.0 - 0.3, 6.0)
        self.shelter(m, d, A, n, 6020.0, 0.95 + 4.3 + 0.2, 8.0)
        for b, x in ((n, 6000.0), (s_, 6022.0)):
            p, z, nn = b.at(x, 0.95 + b.WIDE - 0.5)
            t = np.array([-nn[1], nn[0]])
            r = Side(p - t * 0.42, p + t * 0.42)
            r.box(m, 0, 0.84, z, z + 1.9, (28, 48, 110), 0.3, -0.3, METAL)
            r = r if r.n @ nn < 0 else Side(r.b, r.a)
            r.fill(d, A, "biglietti", box(0.03, z + 0.05, 0.81, z + 1.85), 0.312)
            p, z, nn = b.at(x + 4.0, 0.95 + b.WIDE - 0.6)
            m.tube(METAL, [m.F.W(*p, z), m.F.W(*p, z + 3.3)], 0.05, STEEL, 8)
            sk.clock(m, d, A, p[0], p[1], z + 3.6, 0.42, "u")
        p, z, nn = n.at(5968.0, 0.95 + 4.3 + 3.0)                 # the blue sign at the forecourt
        z = self.g(*p)
        m.tube(METAL, [m.F.W(*p, z - 0.3), m.F.W(*p, z + 3.6)], 0.05, STEEL, 8)
        sk.two_faced(m, d, A, "ferrovia", p[0], p[1], z + 2.6, 2.6, 0.5, "v", 0.08, BLUE)

    def stair(self, m, d, top, zt, foot, w):
        """A concrete flight with one landing between two plan points, glass at both sides."""
        p, z0 = np.asarray(top), foot[1]
        q = np.asarray(foot[0])
        s = Side(p, q)
        n = int(round((zt - z0) / 0.165))
        land = 1.6
        tr = (s.L - land) / n
        x, pts = 0.0, [(0.0, zt)]
        for i in range(n):
            z = zt - (i + 1) * (zt - z0) / n
            if i == n // 2:
                x += land
                pts.append((x, z + (zt - z0) / n))
            s.box(m, x, x + tr, z - 0.32, z, hue(SMOOTH, (176, 174, 166)), w / 2, -w / 2, SMOOTH)
            x += tr
            pts.append((x, z))
            if i == n // 2 - 1:
                s.box(m, x, x + land, z - 0.32, z, hue(SMOOTH, (176, 174, 166)), w / 2, -w / 2, SMOOTH)
        for o in (-w / 2, w / 2):
            for (x0, a), (x1, b) in ((pts[0], pts[n // 2]), (pts[n // 2 + 1], pts[-1])):
                g = Polygon([(x0, a - 0.45), (x1, b - 0.45), (x1, b + 0.05), (x0, a + 0.05)])
                s.plate(m, g, hue(CONCRETE, (150, 148, 142)), o - 0.06, o + 0.06, CONCRETE)
                g = Polygon([(x0, a + 0.1), (x1, b + 0.1), (x1, b + 1.1), (x0, a + 1.1)])
                s.panel(m, GLASS, g, TURQ, o)
                r = Side(s.b, s.a)
                r.panel(m, GLASS, Polygon([(s.L - u, v) for u, v in g.exterior.coords[:-1]]), TURQ, -o + 0.01)
                beam(m, (*s.uv(x0, o), a + 1.12), (*s.uv(x1, o), b + 1.12), 0.06, 0.06, STEEL)
            for x0 in np.linspace(s.L * 0.25, s.L * 0.75, 2):
                zz = float(np.interp(x0, [c[0] for c in pts], [c[1] for c in pts]))
                r = s.uv(x0, o * 0.7)
                m.box(CONCRETE, r[0] - 0.14, r[0] + 0.14, r[1] - 0.14, r[1] + 0.14, z0 - 1.0, zz - 0.3, hue(CONCRETE, (160, 158, 150)), 4.0, skip=("-z", "+z"))

    def lift(self, m, d, A, c, z0, z1):
        """A glass tower in a steel frame."""
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            m.box(METAL, c[0] + x - 0.07, c[0] + x + 0.07, c[1] + y - 0.07, c[1] + y + 0.07, z0 - 1.5, z1, STEEL, skip=("-z",))
        Q = [(c[0] + x, c[1] + y) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for s in gk.sides(Q):
            s.panel(m, GLASS, box(0.05, z0 - 0.2, s.L - 0.05, z1 - 0.1), (138, 178, 184), 0.0)
            for z in np.arange(z0 + 0.1, z1, 2.7):
                s.box(d, 0, s.L, z, z + 0.1, STEEL, 0.05, -0.02, METAL)
        slab(m, Polygon(Q).buffer(0.15, join_style="mitre"), z1 + 0.12, 0.16, (170, 174, 176))
        s = [q for q in gk.sides(Q) if abs(q.n[1]) > 0.5][0]
        s.fill(d, A, "ascensore", box(0.55, z0 + 0.02, 1.45, z0 + 2.15), 0.03)

    def shelter(self, m, d, A, b, x, o, L):
        """A glass shelter with a flat roof, a bench in it; its back to the outside."""
        p, z, n = b.at(x, o)
        t = np.array([-n[1], n[0]])
        s = Side(p - t * L / 2, p + t * L / 2)
        s = s if s.n @ n > 0 else Side(s.b, s.a)
        s.box(m, -0.3, L + 0.3, z + 2.55, z + 2.7, (152, 158, 160), 0.35, -2.1, METAL)
        k = max(2, int(round(L / 2.2)))
        for i in range(k + 1):
            y = L * i / k
            s.box(m, y - 0.04, y + 0.04, z - 0.6, z + 2.55, STEEL, 0.04, -0.04, METAL)
        for r in (s, Side(s.b, s.a)):
            r.panel(m, GLASS, box(0.05, z + 0.15, L - 0.05, z + 2.4), (150, 186, 190), 0.012)
        q = p - n * 0.55
        for y in np.linspace(-L / 2 + 1.6, L / 2 - 1.6, 2):
            Marciapiede.bench(d, q + t * y, z, n)
        s.fill(d, A, "poster", box(L * 0.42, z + 0.7, L * 0.42 + 1.1, z + 2.1), 0.02)


STAZIONE = [Nord, Sud, Passerella]
__all__ = ["RIVA", "STAZIONE", "ATLAS"]
