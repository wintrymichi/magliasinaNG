"""What stands beside the lanes of Via Zurigo and the lower Via San Gottardo (step "via_zurigo"): the city's railings where the ground falls behind the
pavement, the iron fence of the palazzo at number 9, the hedge of number 13, the gantry with the lane signs before the tunnel, posters, totems, cabinets.
The points are level metres on the outer edge of the pavement, with the height of its surface (measured on the zone's own meshes, not on the terrain, which
lies up to 4 m lower there). Nothing stands on a carriageway: tests/test_via_zurigo.py."""
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
from airolo_kit import METAL, box
from gottardo_kit import ASHLAR, SMOOTH, hue
from shapely.geometry import LineString, Point, Polygon
from stazioni_kit import Side, m_flat
from via_zurigo_kit import GREY, IRON, ZURIGO, Floors, along, railing, uv

RAILINGS = {
    "curva": [[(6389.74, 2359.72, 287.05), (6376.54, 2342.12, 288.44), (6372.04, 2335.42, 288.91)],
              [(6360.71, 2316.67, 290.23), (6357.51, 2309.37, 290.67), (6355.01, 2301.76, 291.26), (6351.61, 2288.07, 292.14), (6345.82, 2261.78, 293.76), (6344.32, 2255.88, 294.09), (6341.82, 2248.28, 294.53)]],
    "sud": [[(6083.5, 1922.0, 314.5), (6078.3, 1920.6, 314.8), (6074.4, 1918.9, 315.05), (6070.5, 1916.9, 315.2), (6066.5, 1914.2, 315.5), (6062.5, 1910.4, 316.0), (6058.3, 1905.3, 316.35)],
            [(6030.33, 1848.8, 320.48), (6026.83, 1843.9, 320.81), (6023.64, 1840.32, 321.15), (6019.28, 1836.06, 321.65), (6008.3, 1826.6, 322.6)]],
}
FENCE = [(6110.7, 1924.77, 313.64), (6096.51, 1922.48, 314.11), (6092.5, 1921.47, 314.57)]                 # number 9
HEDGE = [(6529.72, 2355.1, 280.62), (6518.6, 2361.95, 280.66)], [(6514.8, 2364.3, 280.7), (6506.5, 2369.45, 280.76)]     # number 13, a gate between
GANTRY = dict(p=(6054.4, 1916.9), heading=221.0, right=(12.0, 316.8), left=(-11.9, 315.3), road=315.6)     # its posts: m to the right of p, their feet
# cell, w, h, foot of the board over the ground, place, heading of who reads it
BOARDS = [("cart_a", 2.75, 1.9, 0.9, (6239.6, 2069.0, 306.3), 200.0), ("cart_d", 2.75, 1.9, 0.9, (6507.6, 2399.6, 281.4), 300.0)]
TOTEMS = [("totem_b", 1.5, 4.2, (6233.6, 2049.8, 307.1), 200.0), ("totem_m", 1.5, 4.2, (6062.0, 1901.0, 316.6), 221.0), ("totem_bus", 0.9, 2.1, (6149.0, 1973.1, 311.35), 224.0)]
POLES = [(("s_park2", 1.7, 1.08), ("f_staz", 1.3, 0.25), (6427.9, 2418.2, 283.5), 260.0), (("s_park", 1.5, 0.65), ("f_osp", 1.3, 0.25), (6139.2, 1942.6, 312.0), 222.0),
         (("f_mil", 1.5, 0.28), ("f_var", 1.5, 0.28), (6009.0, 1827.3, 322.55), 222.0)]
CABINETS = [(6369.3, 2352.8, 288.3, 0.9), (6119.0, 1945.6, 312.9, 1.4)]


LEVEL = {}                                                   # {(x, y): height}, read from the level by measure(); else the tables' own


def h(p):
    return LEVEL.get((p[0], p[1]), p[2])


def points():
    """Every point of the tables (x, y, height)."""
    return [*(p for K in RAILINGS.values() for P in K for p in P), *FENCE, *(p for P in HEDGE for p in P), *(b[4] for b in BOARDS), *(t[3] for t in TOTEMS), *(q[-2] for q in POLES), *(c[:3] for c in CABINETS), (*GANTRY["p"], GANTRY["road"])]


def measure(root):
    """The heights as this level has them: its roads may have been built again since the tables were written."""
    P = np.array(points())
    fl = Floors(root, (*(P.min(0)[:2] - 2), *(P.max(0)[:2] + 2)))
    LEVEL.clear()
    LEVEL.update({(p[0], p[1]): fl.near(*p) for p in points()})
    return max(abs(LEVEL[p[0], p[1]] - p[2]) for p in points())


class Pezzo:
    """Something that replaces nothing: its outline is a speck in the air."""
    F, ZLO, ZHI, N = ZURIGO.frame, 900.0, 901.0, None
    AT = (0.0, 0.0)

    def outline(self):
        u, v = uv(self.AT)[0]
        return Polygon([(u, v), (u + 0.1, v), (u, v + 0.1)])

    def build(self, A, g):
        self.draw(self.m, self.d, A)

    @staticmethod
    def line(P):
        """(points of the frame, the surface's height at a point of the line)."""
        L = LineString([p[:2] for p in P])
        x = [L.project(Point(p[:2])) for p in P]
        o = ZURIGO.origin
        return [tuple(q) for q in uv(*[p[:2] for p in P])], lambda u, v: float(np.interp(L.project(Point(u + o[0], v + o[1])), x, [h(p) for p in P]))


class Ringhiere(Pezzo):
    KEY = "curva"
    AT = (6360.7, 2316.7)

    def draw(self, m, d, A):
        for P in RAILINGS[self.KEY]:
            pts, z = self.line(P)
            railing(m, d, pts, z, 1.0, GREY)


class RinghiereSud(Ringhiere):
    KEY = "sud"
    AT = (6062.5, 1908.7)


class Cancellata(Pezzo):
    """Number 9, Via San Gottardo: wrought iron on a low stone wall between stone posts with ball tops, the gate in the middle."""
    AT = (6100.0, 1923.0)

    def draw(self, m, d, A):
        pts, z = self.line(FENCE)
        Q = along(pts, 3.6)
        stone, rng = hue(ASHLAR, (172, 162, 146)), np.random.default_rng(96)
        for i, (a, b) in enumerate(zip(Q[:-1], Q[1:])):
            s = Side(a, b)
            za, zb = z(*a), z(*b)
            if i != len(Q) // 2 - 1:                              # not in the gate
                gk.low_wall(m, [a, b], z, 0.55, 0.36, (172, 162, 146), ASHLAR, step=9.0)
                foot = 0.55
            else:
                foot = 0.06
            top = min(za, zb) + 1.75
            for y in (top - 0.05, max(za, zb) + foot + 0.1):
                s.box(m, 0.2, s.L - 0.2, y, y + 0.04, IRON, 0.02, -0.02, METAL)
            n = max(2, round(s.L / 0.15))
            for q in (s, Side(b, a)):
                for k in range(1, n):
                    x = k * s.L / n
                    q.panel(d, METAL, box(x - 0.011, max(za, zb) + foot, x + 0.011, top + (0.12 if k % 2 else 0.2)), IRON, 0.003)
        for p in Q:
            zp = z(*p)
            m.box(ASHLAR, p[0] - 0.24, p[0] + 0.24, p[1] - 0.24, p[1] + 0.24, zp - 0.3, zp + 1.9, stone, skip=("-z",))
            m.box(SMOOTH, p[0] - 0.31, p[0] + 0.31, p[1] - 0.31, p[1] + 0.31, zp + 1.9, zp + 2.02, hue(SMOOTH, (186, 178, 162)))
            m.blob(SMOOTH, m.F.W(p[0], p[1], zp + 2.18), (0.19, 0.19, 0.19), hue(SMOOTH, (186, 178, 162)), rng, k=8)


class Siepe(Pezzo):
    """Number 13, Via Zurigo: the tall hedge on a low wall, stone posts at the gate."""
    AT = (6518.0, 2362.0)

    def draw(self, m, d, A):
        rng = np.random.default_rng(13)
        for P in HEDGE:
            pts, z = self.line(P)
            s = Side(*pts)
            s = s if s.n @ np.array((0.5, 0.85)) < 0 else Side(pts[1], pts[0])             # out: away from the road
            q = [tuple(s.uv(x, 0.3)) for x in (0.2, s.L - 0.2)]
            gk.low_wall(m, q, z, 0.6, 0.25, (176, 170, 158), SMOOTH, step=9.0)
            cz.hedge(m, [tuple(s.uv(x, 0.95)) for x in (0.3, s.L - 0.3)], z, 2.1, rng, 1.0, (56, 84, 42), 0.7)
        for P in (HEDGE[0][1], HEDGE[1][0]):
            u, v = uv(P[:2])[0]
            m.box(SMOOTH, u - 0.22, u + 0.22, v - 0.22, v + 0.22, h(P) - 0.3, h(P) + 1.7, hue(SMOOTH, (186, 178, 162)), skip=("-z",))


class Portale(Pezzo):
    """The gantry before the tunnel: three blue boards, each with its arrow, the motorway's green one over the third."""
    AT = GANTRY["p"]

    def draw(self, m, d, A):
        w = cz.Way(uv(GANTRY["p"])[0], GANTRY["heading"])
        (r1, z1), (r0, z0), zr = GANTRY["right"], GANTRY["left"], GANTRY["road"]
        dz = h((*GANTRY["p"], zr)) - zr                        # the road built again: the posts with it
        z1, z0, zr = z1 + dz, z0 + dz, zr + dz
        top = zr + 6.9
        s = w.side(0.0, r0 - 1.0, r1 + 1.0)
        X = lambda r: r - r0 + 1.0
        c = (150, 154, 156)
        for r, z in ((r0, z0), (r1, z1)):
            cz.bx(m, s, X(r) - 0.17, X(r) + 0.17, z - 0.4, top, c, 0.17, -0.17, METAL)
            cz.bx(m, s, X(r) - 0.34, X(r) + 0.34, z - 0.1, z + 0.06, (124, 126, 126), 0.34, -0.34, METAL)
        for y in (top - 0.2, top - 1.15):                         # two booms, struts between them
            cz.bx(m, s, X(r0), X(r1), y, y + 0.18, c, 0.09, -0.09, METAL)
        n = 12
        P = [(X(r0) + (X(r1) - X(r0)) * i / n, top - (0.1 if i % 2 else 1.06)) for i in range(n + 1)]
        for (a, za), (b, zb) in zip(P[:-1], P[1:]):
            m.tube(METAL, [m.F.W(*s.P(a, za)), m.F.W(*s.P(b, zb))], 0.035, c, 6)
        for cell, r, bw, bh in (("s_pon", 0.6, 2.3, 2.3), ("s_mil", -3.4, 2.3, 2.3), ("s_got", -7.9, 3.5, 2.4)):
            zb = top - 1.75
            cz.plate_sign(m, d, A, s, X(r), zb, bw, bh, cell, 0.16)
            b = Side(s.b, s.a)
            for i in range(int(bw / 0.3)):                        # the ribs of the back
                x = s.L - X(r) - bw / 2 + 0.15 + 0.3 * i
                cz.bx(d, b, x - 0.02, x + 0.02, zb + 0.05, zb + bh - 0.05, (128, 131, 134), 0.0, -0.12, METAL)
            if cell == "s_got":
                cz.plate_sign(m, d, A, s, X(r), zb + bh + 0.06, bw, 0.5, "s_a2", 0.16)


class Tabelle(Pezzo):
    """Posters, the shops' totems, the bus stop's, posts with signs, the electricity cabinets."""
    AT = (6233.0, 2050.0)
    HERE = (6200.0, 6331.0)                                       # the part of the road (level x) this one draws

    def mine(self, p):
        return self.HERE[0] <= p[0] < self.HERE[1]

    def draw(self, m, d, A):
        for cell, w, hh, foot, p, a in BOARDS:
            if self.mine(p):
                cz.billboard(m, d, A, *uv(p[:2])[0], h(p), a, cell, w, hh, foot)
        for cell, w, hh, p, a in TOTEMS:
            if self.mine(p):
                z, s = h(p), cz.Way(uv(p[:2])[0], a).side(0.0, -w / 2, w / 2)
                s.box(m, 0, w, z - 0.3, z + 0.25, (92, 94, 96), 0.13, -0.13, METAL)
                s.box(m, 0, w, z + 0.25, z + 0.25 + hh, (206, 208, 208), 0.11, -0.11, METAL)
                Side(s.b, s.a).panel(m, METAL, box(0, z - 0.3, w, z + 0.25 + hh), (206, 208, 208), 0.11)
                m_flat(m, METAL, Polygon([s.uv(0, 0.11), s.uv(w, 0.11), s.uv(w, -0.11), s.uv(0, -0.11)]), z + 0.25 + hh, (206, 208, 208), 1.0)
                for q in (s, Side(s.b, s.a)):
                    q.fill(d, A, cell, box(0.05, z + 0.3, w - 0.05, z + 0.2 + hh), 0.122)
        for *items, p, a in POLES:
            if self.mine(p):
                cz.pole(m, d, A, cz.Way(uv(p[:2])[0], a), lambda u, v, p=p: h(p), items, 3.7, r=0.045)
        for x, y, z, w in CABINETS:
            if self.mine((x, y)):
                u, v = uv((x, y))[0]
                z = h((x, y, z))
                m.box(METAL, u - w / 2, u + w / 2, v - 0.2, v + 0.2, z - 0.2, z + 1.25, (168, 172, 166), skip=("-z",))


class TabelleEst(Tabelle):
    AT, HERE = (6427.0, 2418.0), (6331.0, 7000.0)


class TabelleSud(Tabelle):
    AT, HERE = (6055.0, 1897.0), (0.0, 6200.0)


STREET = {"via_zurigo": [Ringhiere, Siepe, TabelleEst], "via_zurigo_mezzo": [Tabelle], "via_zurigo_sud": [RinghiereSud, Cancellata, Portale, TabelleSud]}
__all__ = ["BOARDS", "CABINETS", "FENCE", "GANTRY", "HEDGE", "POLES", "RAILINGS", "STREET", "TOTEMS"]
