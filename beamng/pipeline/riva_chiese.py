"""The two churches of Riva San Vitale (step "riva"): the parish church of San Vitale (1756-1759) with its neoclassical front on the street,
the bell tower, the aisle, the chapels and the sacristy round the choir; Santa Croce (1580-1594), the octagon over a Greek cross with its
copper dome, lantern and bell tower.
Measures from swisstopo's surface model (0.5 m), looks from the photos of docs/riva_foto.md.

Frames: San Vitale: the middle of the front, u along the nave (east), v to the north. Santa Croce: the middle of the dome, u to the portal
(east), v to the north. z absolute.
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
from airolo_kit import TILES, box, rect
from biasca_kit import frieze
from biasca_paese import band
from gottardo_kit import METAL, PLASTER, SHEET, SMOOTH, hue
from riva_kit import COPPI, CORSI, GNEISS, PIETRA, Casa, frame, ngon, tegole, turned
from shapely.geometry import Point, Polygon
from stazioni_kit import Side, arch, pl

ROOF, SOFFIT, TRIM = COPPI, (156, 136, 114), (120, 96, 80)
CREAM, LILAC, STONE = (234, 229, 216), (208, 207, 212), (176, 172, 164)
OCHRE, ROSE, GREY = (198, 170, 134), (214, 190, 172), (178, 176, 168)
RUBBLE = (188, 176, 156)
WHITE, YELLOW = (238, 236, 230), (242, 200, 120)
COPPER, OLD = (122, 168, 166), (112, 150, 142)
IRON = (52, 52, 54)


def croce(d, p, z, h=1.5):
    """A ball with an iron cross."""
    f = lambda a, b, c: d.F.W(p[0] + a, p[1] + b, c)
    d.tube(METAL, [f(0, 0, z), f(0, 0, z + h)], 0.03, IRON, 5)
    d.tube(METAL, [f(0, -0.3 * h, z + 0.72 * h), f(0, 0.3 * h, z + 0.72 * h)], 0.026, IRON, 5)
    turned(d, METAL, p, [(0.03, z - 0.02), (0.19, z + 0.1), (0.22, z + 0.22), (0.17, z + 0.36), (0.02, z + 0.44)], (150, 146, 120), 8)


class SanVitale(Casa):
    N = None
    F = frame((8053.5, -9548.65), -8.0)
    NAVE = [(0, -7.6), (8, -7.6), (8, -11.6), (18.6, -11.6), (18.6, -7.9), (24.4, -7.9), (24.4, 4.3), (18.6, 4.3), (18.6, 9.8), (8, 9.8), (8, 7.2), (0, 7.2)]
    AISLE = [(0.2, -14.6), (20.0, -14.6), (20.0, -11.55), (8.0, -11.55), (8.0, -7.55), (0.2, -7.55)]
    ROUND = ((24.2, -13.2), 4.7)
    P = NAVE

    def outline(self):
        c, r = self.ROUND
        g = [Polygon(self.NAVE), Polygon(self.AISLE), Point(c).buffer(r), Point(27.4, -0.9).buffer(5.2), box(19.2, 4.2, 24.8, 9.8), box(24, 3.4, 33, 9.3), box(32.8, -17.4, 38.6, 9.2),
             box(20.3, -20.2, 28.3, -15), box(24.2, -26, 30.6, -19.8), box(0.4, 7, 8.2, 10.1)]
        house = Polygon([self.F.uv(np.array([p[0], p[1], 0.0])) for p in self.V.data()["case"]["37"]["poly"]])
        return shapely.unary_union(g).buffer(0.9).difference(house.buffer(0.1)).union(box(31, -12, 33, 9))

    def draw(self, m, d, A):
        self.nave(m, d, A)
        self.front(m, d, A)
        self.south(m, d, A)
        self.choir(m, d, A)
        self.tower(m, d, A)
        self.sacristy(m, d, A)
        self.porch(m, d, A)

    def block(self, m, d, A, P, roof, col, mat=PLASTER, ops=(), skip=None, roofcol=ROOF, **kw):
        """Walls round P under a gk.Roof. ops: {(u, v) direction: f(side, ground) -> openings}; skip(side): no wall there."""
        for s in gk.sides(P):
            if skip and skip(s):
                continue
            g = max(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)) if s.L > 0.7 else self.g(*s.uv(s.L / 2))
            o = next((f(s, g) for k, f in dict(ops).items() if s.n @ np.asarray(k, float) > 0.9), [])
            gk.wall(m, d, A, s, roof.under(s, self.foot([s.a, s.b, s.uv(0.1, -0.5)], 1.0)), o, col, mat, reveal=0.26, **kw)
        roof.build(m, TILES, roofcol, trim=TRIM, soffit=SOFFIT)

    # ------------------------------------------------------------ the nave
    def nave(self, m, d, A):
        self.top = roof = gk.Roof(self.NAVE, [((0, -11.6), (1, -11.6), 288.6, 0.42), ((1, 9.8), (0, 9.8), 289.2, 0.42)], 0.5)
        for s in gk.sides(self.NAVE):
            if s.n[0] < -0.9 and s.a[0] < 0.1:
                continue                                          # the front
            z0 = self.foot([s.a, s.b, s.uv(0.1, -0.5)], 1.0)
            north, south, wide = s.n[1] > 0.9, s.n[1] < -0.9, abs(s.b[1] + 0.9) > 9
            ops = []
            x = s.L / 2
            if wide and (north or south):
                ops = [(arch(x, 285.2, 2.0, 2.9, rise=0.4), "vetrata_g")]
            elif (north or south) and s.L > 7:
                ops = [(rect(x, 285.6, 1.8, 2.5), "vetrata_g")]
            sh = roof.under(s, z0)
            yard = north and wide
            gk.wall(m, d, A, s, sh, ops, RUBBLE, PIETRA, reveal=0.35, frame=((206, 190, 164), 0.18, PLASTER))
            top = roof.z(s.uv(x, -0.05))
            if north or south:
                for h, o in ((0.62, 0.1), (0.36, 0.24)):
                    band(d, s, top - h, 0.24, (206, 176, 146), o)
            for a in (0.0, s.L - 0.75):                           # strips of brick at the corners
                s.plate(d, box(a, max(z0, 283.2 if not yard else z0), a + 0.75, min(roof.z(s.uv(a + 0.37, -0.05)) - 0.6, top + 2)).intersection(sh), hue(CORSI, (208, 178, 146)), 0.0, 0.1, CORSI, 3.0)
            if yard:                                              # the wall behind the baptistery with its big cross
                frieze(d, s, 284.5, 0.8, s.L - 0.8, (206, 182, 150), PLASTER, 0.55, 0.75, 0.1)
                s.box(d, 0, s.L, z0, 275.15, pl((158, 156, 150)), 0.09)
                s.box(d, 0, s.L, 275.15, 275.25, pl((138, 146, 118)), 0.14)
                c = 5.4
                wood = (72, 56, 46)
                s.box(d, c - 0.11, c + 0.11, 275.3, 280.0, wood, 0.34, 0.14, METAL)
                s.box(d, c - 1.15, c + 1.15, 278.75, 278.97, wood, 0.36, 0.16, METAL)
                s.box(d, c - 0.28, c + 0.28, 275.25, 276.0, wood, 0.42, 0.0, METAL)
                s.box(d, 6.7, 7.7, 274.35, 274.85, hue(SMOOTH, (196, 194, 186)), 0.12, 0.0, SMOOTH)
        roof.build(m, TILES, ROOF, trim=TRIM, soffit=SOFFIT)

    def front(self, m, d, A):
        """One order of four Ionic pilasters under a pediment."""
        s = Side((-0.2, 7.4), (-0.2, -7.8))
        L, x = s.L, 7.6
        g = min(self.g(*s.uv(q, 0.6)) for q in (0.3, x, L - 0.3))
        z0, ze, zt = g - 0.9, 287.9, 290.45                       # foot, under the entablature, under the pediment
        G = max(self.g(*s.uv(q, 0.8)) for q in (3, x, L - 3))
        k = 0.43
        gab = Polygon([(0, z0), (L, z0), (L, zt + 0.45), (x, zt + 0.45 + k * x), (0, zt + 0.45)])
        door, lun, ocu = rect(x, G + 0.42, 1.85, 4.15), arch(x, 285.0, 2.1, 1.15, rise=1.05), arch(x, zt + 1.55, 1.05, 0.95, rise=0.52)
        gk.wall(m, d, A, s, gab, [(door, "portone_v2"), (lun, "lunetta"), (ocu, "nero")], LILAC, reveal=0.35)
        w, gr = pl(CREAM), hue(SMOOTH, (178, 175, 170))
        X = [0.95, 4.15, L - 4.15, L - 0.95]
        for i, p in enumerate(X):
            h = 0.85 if i in (0, 3) else 0.62
            s.box(m, p - h - 0.12, p + h + 0.12, z0, G + 2.1, gr, 0.42, 0.0, SMOOTH)
            for a, b, o in ((G + 2.1, G + 2.3, 0.5), (G + 2.3, G + 2.55, 0.42), (G + 2.55, G + 2.7, 0.36)):
                s.box(d, p - h - o + 0.26, p + h + o - 0.26, a, b, gr, o, 0.0, SMOOTH)
            s.box(d, p - h, p + h, G + 2.7, ze - 0.75, w, 0.26)
            s.box(d, p - h - 0.05, p + h + 0.05, ze - 0.75, ze - 0.62, pl(STONE), 0.32)
            s.box(d, p - h - 0.1, p + h + 0.1, ze - 0.62, ze - 0.2, pl((206, 200, 186)), 0.36)
            for q in (p - h - 0.06, p + h + 0.06):                # the volutes
                a, b = (d.F.W(*s.uv(q, o), ze - 0.45) for o in (0.02, 0.42))
                d.tube(PLASTER, [a, b], 0.24, pl(STONE), 10)
                s.panel(d, PLASTER, Point(q, ze - 0.45).buffer(0.24, 5), pl((196, 190, 178)), 0.425)
            s.box(d, p - h - 0.16, p + h + 0.16, ze - 0.2, ze, w, 0.42)
        for z, h, o in ((ze, 0.4, 0.3), (ze + 0.4, 0.42, 0.36), (ze + 0.82, 0.14, 0.46), (ze + 0.96, 0.86, 0.28), (ze + 1.82, 0.2, 0.44), (ze + 2.02, 0.2, 0.62), (ze + 2.22, 0.33, 0.9)):
            s.box(m if o > 0.5 else d, -o * 0.5, L + o * 0.5, z, z + h, w, o)
        for q in np.arange(0.05, L, 0.38):                        # dentils
            s.box(d, q, q + 0.2, ze + 1.86, ze + 2.02, pl((214, 208, 194)), 0.58, 0.4)
        a, b, t = np.array([-0.5, zt]), np.array([L + 0.5, zt]), np.array([x, zt + k * (x + 0.5)])
        up = np.array([0, 1.0])
        for p in (a, b):
            s.plate(m, Polygon([p + up * 0.2, t + up * 0.2, t + up * 0.62, p + up * 0.62]), w, 0.0, 0.9)
            s.plate(d, Polygon([p + up * 0.05, t + up * 0.05, t + up * 0.22, p + up * 0.22]), w, 0.0, 0.6)
            e = (t - p) / np.hypot(*(t - p))
            for q in np.arange(0.9, np.hypot(*(t - p)) - 0.3, 0.42):
                c = p + e * q
                s.box(d, c[0] - 0.1, c[0] + 0.1, c[1] - 0.1, c[1] + 0.08, pl((214, 208, 194)), 0.48, 0.0)
            s.plate(m, Polygon([p + up * 0.62, t + up * 0.62, t + up * 0.72, p + up * 0.72]), hue(TILES, tegole((120, 100, 86))), -0.4, 0.98, TILES)
        s.archivolt(d, x, zt + 1.02, 1.05, 1.48, w, 0.22, 0.1, key=False)
        # the lunette, the relief of Saint Vitalis, the portal
        s.archivolt(d, x, 284.0, 2.1, 2.15, w, 0.3, 0.14, key=False)
        s.box(d, x - 1.5, x + 1.5, 284.75, 285.0, w, 0.2)
        r = box(x - 0.85, 280.35, x + 0.85, 283.35)
        s.plate(d, r.buffer(0.42, join_style="mitre").difference(r), w, 0.0, 0.2)
        s.fill(d, A, "vitale", r, 0.05)
        s.box(d, x - 1.75, x + 1.75, 279.45, 279.95, pl(STONE), 0.14)
        s.plate(d, door.buffer(0.34, join_style="mitre").difference(door).difference(box(0, z0, L, G + 0.4)), gr, 0.0, 0.2, SMOOTH)
        z = G + 0.42 + 4.15 + 0.34
        s.box(d, x - 1.35, x + 1.35, z, z + 0.32, gr, 0.16, 0.0, SMOOTH)
        for q in (x - 1.55, x + 1.55):                            # the brackets under the hood
            s.box(d, q - 0.15, q + 0.15, z - 0.75, z + 0.32, gr, 0.34, 0.0, SMOOTH)
            s.box(d, q - 0.12, q + 0.12, z - 1.15, z - 0.75, gr, 0.18, 0.0, SMOOTH)
        s.box(m, x - 1.95, x + 1.95, z + 0.32, z + 0.5, gr, 0.6, 0.0, SMOOTH)
        s.box(d, x - 1.85, x + 1.85, z + 0.5, z + 0.62, gr, 0.45, 0.0, SMOOTH)
        for i in range(3):
            s.box(m, x - 1.75 - 0.36 * i, x + 1.75 + 0.36 * i, G - 0.5, G + 0.42 - 0.14 * i, hue(SMOOTH, (188, 180, 164)), 0.85 + 0.36 * i, 0.0, SMOOTH)
        for q, e in ((Side((1.6, 7.42), (-0.2, 7.42)), 1), (Side((-0.2, -7.82), (1.6, -7.82)), 0)):       # the front turns round its corners
            q.box(d, 0, q.L, G + 2.7, zt + 0.35, w, 0.0, -0.3)
            q.box(d, 0, q.L, zt + 0.35, zt + 0.5, w, 0.4)
        croce(d, (-0.2, -0.2), zt + 0.7 + k * x, 1.4)

    # ------------------------------------------------------------ aisle and chapels to the south
    def south(self, m, d, A):
        roof = gk.Roof(self.AISLE, [((0, -14.6), (1, -14.6), 282.1, 0.42), ((0.2, 0), (0.2, -1), 282.3, 0.42)], 0.45)

        def west(s, g):
            return [(rect(s.L * 0.36, g + 0.15, 1.25, 2.7), "porta_v2"), (Point(s.L * 0.36, 278.9).buffer(0.34, 2), "nero")]
        self.block(m, d, A, self.AISLE, roof, OCHRE, ops={(0, -1): lambda s, g: [(rect(x, 278.6, 0.5, 0.75), "nero") for x in (6.0, 13.0)]},
                   skip=lambda s: s.n[1] > 0.9 or abs(s.n[0]) > 0.9)
        f = gk.sides(self.AISLE)[-1] if gk.sides(self.AISLE)[-1].n[0] < -0.9 else next(s for s in gk.sides(self.AISLE) if s.n[0] < -0.9 and s.a[0] < 1)
        gk.wall(m, d, A, f, roof.under(f, self.foot([f.a, f.b, f.uv(0.1, -0.5)], 1.0)), west(f, self.g(*f.uv(f.L * 0.36, 0.5))), ROSE, reveal=0.25, frame=((186, 178, 166), 0.16, SMOOTH))
        c, r = self.ROUND
        R = ngon(c, r, 16, 11.25)
        cone = gk.eaves(R, 285.45, 0.42, 0.45)
        for i, s in enumerate(gk.sides(R)):
            ops = [(arch(s.L / 2, 283.1, 1.15, 1.5, rise=0.45), "nicchia" if i % 4 else "vetrata_g")] if i % 2 == 0 and s.n[1] < 0.5 else []
            gk.wall(m, d, A, s, cone.under(s, 272.0), ops, (204, 176, 140), reveal=0.3)
            band(d, s, 284.75, 0.12, (196, 158, 122), 0.08)
            band(d, s, 285.1, 0.3, (206, 180, 146), 0.18)
        cone.build(m, TILES, ROOF, trim=TRIM, soffit=SOFFIT)
        for P, L in (([(20.0, -20.2), (28.3, -20.2), (28.3, -14.0), (20.0, -14.0)], [((0, -20.2), (1, -20.2), 282.3, 0.14)]),
                     ([(24.2, -26.0), (30.6, -26.0), (30.6, -19.0), (24.2, -19.0)], [((30.6, 0), (30.6, 1), 275.5, 0.2)])):
            self.block(m, d, A, P, gk.Roof(P, L, 0.35), OCHRE, ops={(1, 0): lambda s, g: [(rect(s.L * q, g + 1.0, 0.7, 1.1), "fin_g") for q in (0.3, 0.7)],
                                                                 (0, -1): lambda s, g: [(rect(s.L / 2, g + 1.0, 0.8, 1.2), "fin_g")]})

    # ------------------------------------------------------------ the choir
    def choir(self, m, d, A):
        c, r = (27.4, -0.9), 5.2
        t = np.linspace(-math.pi / 2, math.pi / 2, 10)
        R = [(24.3, c[1] - r)] + [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in t] + [(24.3, c[1] + r)]
        S = gk.sides(R)
        roof = gk.eaves(R, [289.2 if s.n[0] > -0.9 else None for s in S], 0.4, 0.45)
        for i, s in enumerate(S):
            if s.n[0] < -0.9:
                continue
            ops = [(arch(s.L / 2, 285.0, 1.1, 2.2), "vetrata_g")] if s.L > 1.5 and i in (3, 7) else []
            gk.wall(m, d, A, s, roof.under(s, 272.0), ops, RUBBLE, PIETRA, reveal=0.3)
            band(d, s, 288.5, 0.16, (204, 172, 140), 0.1)
            band(d, s, 288.8, 0.34, (206, 178, 148), 0.2)
        roof.build(m, TILES, ROOF, trim=TRIM, soffit=SOFFIT)

    # ------------------------------------------------------------ the bell tower
    def tower(self, m, d, A):
        c, h = np.array([22.0, 7.0]), 2.55
        P = [tuple(c + h * np.array(q)) for q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        z0, zb, ze = 271.3, 294.6, 300.9
        w, pale = pl((236, 232, 222)), (228, 226, 220)
        for s in gk.sides(P):
            x = s.L / 2
            bell = arch(x, 296.0, 2.0, 3.5)
            low = [(rect(x, 281.0, 0.3, 0.9), "nero")] if s.n[1] > 0.9 else []
            gk.wall(m, d, A, s, box(0, z0, s.L, ze), [(bell, "campana"), *low], pale, reveal=0.75)
            for a in (0.0, s.L - 0.62):
                s.box(d, a, a + 0.62, 279.4, zb - 0.2, w, 0.09)
                s.box(d, a, a + 0.62, zb + 0.4, ze - 0.9, w, 0.12)
                s.box(d, a - 0.05, a + 0.67, ze - 1.75, ze - 1.5, w, 0.24)
            for z, k, o in ((279.0, 0.4, 0.16), (287.0, 0.24, 0.12), (zb - 0.2, 0.25, 0.16), (zb + 0.05, 0.3, 0.3)):
                band(m if o > 0.2 else d, s, z, k, (236, 232, 222), o, -o, s.L + o)
            s.box(d, 0, s.L, z0, 273.6, pl((176, 176, 172)), 0.05)
            s.archivolt(d, x, 296.0, 2.0, 3.5, w, 0.3, 0.12)
            s.box(d, x - 1.0, x + 1.0, 296.7, 296.76, IRON, -0.05, -0.1, METAL)
            top = arch(x, ze - 1.0, s.L + 0.7, 1.75, rise=0.85)   # the cornice swings up over the arch
            s.plate(m, top.difference(box(-9, 0, 99, ze - 0.95)), w, -0.4, 0.42)
        for i, s in enumerate(gk.sides(P)):                       # and the tiles follow it
            e = arch(s.L / 2, ze - 1.0, s.L + 0.9, 1.85, rise=0.9).exterior.coords[1:-1]
            e = sorted((p for p in e if p[1] > ze - 0.96), key=lambda p: p[0])
            for a, b in zip(e[:-1], e[1:]):
                p, q = s.uv(a[0], 0.5), s.uv(b[0], 0.5)
                ca, cb = (np.array([*(c + (v - c) * 0.42), ze + 1.35]) for v in (p, q))
                m.face(TILES, (*p, a[1] + 0.02), (*q, b[1] + 0.02), cb, ca, (*(s.n * 0.6), 1), hue(TILES, ROOF), 3.0)
        O = ngon(c, 1.85)
        for s in gk.sides(O):
            x = s.L / 2
            gk.wall(m, d, A, s, box(0, ze - 0.2, s.L, 305.4), [(arch(x, 302.0, 0.5, 2.3), "nero")], pale, reveal=0.25)
            for a in (0.0, s.L - 0.3):
                s.box(d, a, a + 0.3, ze + 0.6, 304.7, w, 0.09)
            for z, k, o in ((301.4, 0.25, 0.14), (304.55, 0.3, 0.14), (304.85, 0.25, 0.26), (305.1, 0.3, 0.42)):
                s.box(m if o > 0.3 else d, -o * 0.4, s.L + o * 0.4, z, z + k, w, o)
        turned(m, TILES, c, [(2.3, 305.38), (1.85, 305.95), (1.75, 306.1), (1.35, 306.75), (0.7, 307.2), (0.05, 307.35)], tegole((146, 116, 96)), 16, 11.25)
        croce(d, c, 307.3, 1.9)

    # ------------------------------------------------------------ the sacristy and the wing beside the garden
    def sacristy(self, m, d, A):
        rough = (188, 160, 126)
        grate = lambda n, z: lambda s, g: [(rect((i + 0.5) * s.L / n, z, 0.95, 1.55), "grata") for i in range(n)]
        P = [(24.3, 3.4), (33.0, 3.4), (33.0, 9.3), (24.3, 9.3)]
        self.block(m, d, A, P, gk.Roof(P, [((33, 9.3), (24.3, 9.3), 277.7, 0.21)], 0.6), rough, ops={(0, 1): grate(3, 274.6)}, skip=lambda s: s.n[1] < -0.9, frame=((206, 198, 184), 0.1, PLASTER))
        P = [(32.9, -17.4), (38.6, -17.4), (38.6, 9.2), (32.9, 9.2)]
        self.block(m, d, A, P, gk.gable(P, (0, 1), 278.95, 279.75, 0.5), rough, frame=((206, 198, 184), 0.1, PLASTER),
                   ops={(1, 0): lambda s, g: [(rect((i + 0.5) * s.L / 7, g + 1.0, 0.9, 1.3), "fin_g") for i in range(7)] + [(rect((i + 0.5) * s.L / 7, g + 3.7, 0.9, 1.1), "fin_g") for i in range(7)],
                        (0, 1): grate(2, 274.6), (-1, 0): lambda s, g: [(rect(q, g + 1.0, 0.6, 1.0), "nero") for q in (14.0, 17.5, 21.0, 24.0)]})

    # ------------------------------------------------------------ between the church and the parish house
    def porch(self, m, d, A):
        P = [(0.5, 7.1), (5.2, 7.1), (5.2, 9.3), (0.5, 9.3)]
        roof = gk.Roof(P, [((0.5, 0), (0.5, -1), 282.3, 0.12)], 0.3)
        self.block(m, d, A, P, roof, ROSE, ops={(-1, 0): lambda s, g: [(rect(s.L * 0.6, g + 0.1, 0.95, 2.3), "porta_l"), (rect(s.L * 0.6, 279.4, 0.6, 0.85), "nero")]},
                   skip=lambda s: s.n[1] < -0.9)
        P = [(5.0, 7.1), (8.1, 7.1), (8.1, 10.1), (5.0, 10.1)]
        roof = gk.Roof(P, [((8.1, 10.1), (5.0, 10.1), 279.9, 0.38)], 0.55)
        s = next(q for q in gk.sides(P) if q.n[1] > 0.9)
        fl = 274.45
        hole = arch(s.L / 2, fl, 2.1, 3.7)
        gk.wall(m, d, A, s, roof.under(s, 272.0), [(hole, None)], (212, 200, 184), reveal=0.35, frame=((222, 214, 200), 0.24, PLASTER))
        back = Side((8.0, 7.45), (5.1, 7.45))
        gk.wall(m, d, A, back, box(0, 272.0, back.L, 280.6), [(rect(back.L / 2, fl, 1.2, 2.5), "porta_l")], (196, 186, 170), reveal=0.1)
        for q, n in ((8.05, -1), (5.05, 1)):
            t = Side((q, 7.4), (q, 10.0)) if n > 0 else Side((q, 10.0), (q, 7.4))
            t = Side(t.b, t.a)
            t.panel(m, PLASTER, box(0, 272.0, t.L, 280.6), pl((196, 186, 170)))
        for e in gk.sides(P):
            if e.n[0] < -0.9:
                e.panel(m, PLASTER, roof.under(e, 272.0), pl((212, 200, 184)))
        m.box(SMOOTH, 5.0, 8.1, 7.1, 10.1, 272.4, fl, hue(SMOOTH, GNEISS), 2.0, skip=("-z",))
        for i in range(5):
            s.box(m, 0.2 - 0.1 * i, s.L - 0.2 + 0.1 * i, 272.6, fl - 0.22 * (i + 1) + 0.0, hue(SMOOTH, GNEISS), 0.34 * (i + 1), 0.0, SMOOTH)
        roof.build(m, TILES, ROOF, trim=TRIM, soffit=SOFFIT)


class SantaCroce(Casa):
    N = None
    F = frame((7983.75, -9294.7), 6.2)
    BODY = [(-11.5, -8.6), (8.9, -8.6), (8.9, 9.0), (-11.5, 9.0)]
    G = 284.75
    ZF, ZC, ZR = 293.3, 295.75, 305.15          # the frieze's foot, the lower cornice, the drum's cornice
    P = BODY

    def outline(self):
        g = [Polygon(self.BODY).buffer(0.9), box(-4.4, 8, 4.2, 12.0).buffer(0.8), box(-4.2, -11.7, 3.9, -8).buffer(0.6), box(-14.6, -5.2, -11, 5.4).buffer(0.8), box(8, -4, 10.4, 4)]
        return shapely.unary_union(g).difference(box(-30, -30, -4.4, -9.15)).difference(box(4.1, -30, 30, -9.15))

    def draw(self, m, d, A):
        self.body(m, d, A)
        self.portal(m, d, A)
        self.drum(m, d, A)
        self.tower(m, d, A)

    def order(self, m, d, s, X, w=0.95, x0=0.0, x1=None, holes=None):
        """White pilasters at X, the entablature with triglyphs and discs over them."""
        x1 = s.L if x1 is None else x1
        c, G = pl(WHITE), self.G
        for x in X:
            s.box(d, x - w / 2 - 0.1, x + w / 2 + 0.1, G - 0.6, G + 0.75, hue(SMOOTH, (196, 194, 188)), 0.24, 0.0, SMOOTH)
            s.box(d, x - w / 2, x + w / 2, G + 0.75, self.ZF - 0.45, c, 0.16)
            for a, b, o in ((G + 0.75, G + 0.95, 0.24), (self.ZF - 0.62, self.ZF - 0.52, 0.22), (self.ZF - 0.4, self.ZF - 0.2, 0.26), (self.ZF - 0.2, self.ZF, 0.32)):
                s.box(d, x - w / 2 - o + 0.16, x + w / 2 + o - 0.16, a, b, c, o)
        for z, h, o in ((self.ZF, 0.5, 0.2), (self.ZF + 0.5, 0.1, 0.28), (self.ZF + 0.6, 0.85, 0.18), (self.ZF + 1.45, 0.16, 0.3), (self.ZF + 1.61, 0.2, 0.46), (self.ZF + 1.81, 0.36, 0.74), (self.ZF + 2.17, 0.24, 0.86)):
            s.box(m if o > 0.6 else d, x0 - o * (x0 == 0.0), x1 + o * (x1 == s.L), z, z + h, c, o)
        n = max(1, round((x1 - x0) / 1.5))
        for i in range(n + 1):
            x = x0 + 0.3 + (x1 - x0 - 0.6) * i / n
            for q in (-0.2, 0.0, 0.2):
                s.box(d, x + q - 0.07, x + q + 0.07, self.ZF + 0.62, self.ZF + 1.44, pl((226, 224, 218)), 0.25)
            if i < n:
                s.panel(d, PLASTER, Point(x + (x1 - x0 - 0.6) / n / 2, self.ZF + 1.03).buffer(0.26, 4), pl((206, 204, 196)), 0.195)

    def fields(self, d, s, x, w):
        """The sunken squares of the yellow walls: a dark upper edge, a light lower one."""
        for z in (self.G + 4.3, self.G + 6.5):
            q = box(x - w / 2, z, x + w / 2, z + 1.5)
            s.panel(d, PLASTER, q, pl((228, 190, 100)), 0.008)
            s.panel(d, PLASTER, box(x - w / 2, z + 1.38, x + w / 2, z + 1.5), pl((182, 142, 66)), 0.012)
            s.panel(d, PLASTER, box(x - w / 2, z, x - w / 2 + 0.1, z + 1.5), pl((196, 158, 78)), 0.012)

    def body(self, m, d, A):
        z0 = self.foot(self.BODY, 1.0)
        for s in gk.sides(self.BODY):
            ops, x = [], s.L / 2
            east, west = s.n[0] > 0.9, s.n[0] < -0.9
            if east:
                ops = [(rect(q, self.G + 0.15, 1.15, 2.4), "portone_c2") for q in (2.9, s.L - 2.9)]
            gk.wall(m, d, A, s, box(0, z0, s.L, self.ZC), ops, YELLOW, reveal=0.3, frame=((150, 146, 138), 0.2, SMOOTH))
            X = [0.55, 5.0, s.L - 5.0, s.L - 0.55] if not west else [0.55, 3.0, s.L - 3.0, s.L - 0.55]
            self.order(m, d, s, X)
            for q in ((0.55 + 5.0) / 2, s.L - (0.55 + 5.0) / 2):
                if not west:
                    self.fields(d, s, q, 1.7)
            if east:
                for q in (2.9, s.L - 2.9):
                    s.box(d, q - 1.05, q + 1.05, self.G + 2.78, self.G + 2.98, hue(SMOOTH, (138, 134, 126)), 0.3, 0.0, SMOOTH)
        r = gk.eaves(self.BODY, self.ZC, 0.19, 0.95)
        r.build(m, TILES, ROOF, trim=(212, 208, 200), soffit=(222, 220, 212))
        for P, along, ops in (([(-4.4, 8.9), (4.2, 8.9), (4.2, 11.8), (-4.4, 11.8)], (0, 1), "n"), ([(-4.2, -11.5), (3.9, -11.5), (3.9, -8.5), (-4.2, -8.5)], (0, 1), "s"),
                              ([(-14.4, -5.0), (-11.4, -5.0), (-11.4, 5.2), (-14.4, 5.2)], (1, 0), "w")):
            roof = gk.gable(P, along, self.ZC, self.ZC + (1.65 if ops != "w" else 0.9), 0.85)
            for s in gk.sides(P):
                n = {"n": (0, 1), "s": (0, -1), "w": (-1, 0)}[ops]
                f = s.n @ np.array(n)
                if f < -0.9:
                    continue
                front = f > 0.9
                x = s.L / 2
                w = [(arch(x, self.G + 4.7, 2.7, 1.4, rise=1.32), "lunetta")] if front and ops != "w" else []
                gk.wall(m, d, A, s, roof.under(s, z0), w, YELLOW, reveal=0.35)
                self.order(m, d, s, [0.6, s.L - 0.6] if s.L > 4 else [s.L - 0.6 if s.n @ np.array([-n[1], n[0]]) < 0 else 0.6])
                if w:
                    s.archivolt(d, x, self.G + 3.4, 2.7, 2.7, pl(WHITE), 0.34, 0.12)
                if front:                                         # the raking cornice of the gable
                    zt = self.ZC + (1.65 if ops != "w" else 0.9)
                    for a in (-0.8, s.L + 0.8):
                        s.plate(d, Polygon([(a, self.ZC - 0.3), (x, zt - 0.1), (x, zt + 0.16), (a, self.ZC - 0.04)]), pl(WHITE), 0.0, 0.8)
            roof.build(m, TILES, ROOF, trim=(212, 208, 200), soffit=(222, 220, 212))

    def portal(self, m, d, A):
        """The middle of the front: two columns, a broken entablature, the arched pediment with its volutes."""
        u, h, G = 9.5, 3.55, self.G
        s = Side((u, -h), (u, h))
        L, x, c = s.L, h, pl(WHITE)
        st = hue(SMOOTH, (150, 146, 138))
        door, lun = rect(x, G + 0.2, 2.0, 4.6), arch(x, G + 5.95, 2.9, 1.42, rise=1.4)
        gk.wall(m, d, A, s, box(0, G - 1.2, L, self.ZC), [(door, "portone_c"), (lun, "lunetta")], WHITE, reveal=0.4)
        for q in (Side((8.8, -h), (u, -h)), Side((u, h), (8.8, h))):
            q.panel(m, PLASTER, box(0, G - 1.2, q.L, self.ZC), c)
        s.plate(d, door.buffer(0.42, join_style="mitre").difference(door).difference(box(0, 0, L, G + 0.2)), st, 0.0, 0.2, SMOOTH)
        s.box(d, x - 1.5, x + 1.5, G + 5.22, G + 5.6, st, 0.16, 0.0, SMOOTH)
        s.box(m, x - 1.95, x + 1.95, G + 5.6, G + 5.8, st, 0.75, 0.0, SMOOTH)
        s.box(m, 0.2, L - 0.2, G - 0.5, G + 0.18, hue(SMOOTH, (170, 168, 160)), 1.0, 0.0, SMOOTH)
        s.plate(d, Polygon([(x - 0.75, self.ZF - 0.35), (x, self.ZF - 0.05), (x + 0.75, self.ZF - 0.35), (x, self.ZF - 0.75)]), pl((196, 164, 132)), 0.0, 0.16)      # the cherub
        for q in (0.75, L - 0.75):
            s.box(m, q - 0.72, q + 0.72, G - 0.5, G + 0.55, hue(SMOOTH, (196, 194, 188)), 1.3, 0.0, SMOOTH)
            P = lambda z: m.F.W(*s.uv(q, 0.62), z)
            m.tube(PLASTER, [P(G + 0.75), P(G + 3.4)], 0.6, c, 14)
            m.tube(PLASTER, [P(G + 3.4), P(self.ZF - 0.6)], 0.55, c, 14)
            for a, b, r in ((G + 0.55, G + 0.68, 0.72), (G + 0.68, G + 0.82, 0.66), (self.ZF - 0.72, self.ZF - 0.64, 0.56), (self.ZF - 0.5, self.ZF - 0.28, 0.64)):
                m.tube(PLASTER, [P(a), P(b)], r, c, 14)
            s.box(m, q - 0.7, q + 0.7, self.ZF - 0.28, self.ZF, c, 1.32)
            s.box(m, q - 0.6, q + 0.6, self.ZF, self.ZC - 0.6, c, 1.18)
            for k in (-0.3, -0.1, 0.1, 0.3):
                s.box(d, q + k - 0.06, q + k + 0.06, self.ZF + 0.62, self.ZF + 1.44, pl((224, 222, 216)), 1.24, 1.1)
        self.order(m, d, s, [])
        s.box(d, x - 0.34, x + 0.34, self.ZF + 0.3, self.ZC - 0.6, c, 0.62)
        for z, k, o in ((self.ZC - 0.65, 0.25, 1.3), (self.ZC - 0.4, 0.3, 1.6), (self.ZC - 0.1, 0.18, 1.72)):
            s.box(m, -o * 0.3, L + o * 0.3, z, z + k, c, o)
        W, f, z = L + 1.0, 2.35, self.ZC + 0.08                   # the arched pediment
        o = arch(x, z, W, f, rise=f, n=18)
        s.plate(m, o, pl((230, 228, 222)), -1.0, 0.55)
        Side(s.b - s.n, s.a - s.n).panel(m, PLASTER, shapely.affinity.scale(o, -1, 1, origin=(x, 0)), c)
        i = shapely.affinity.scale(o, (W - 0.9) / W, (f - 0.45) / f, origin=(x, z))
        s.plate(m, o.difference(i).difference(box(-9, 0, 99, z + 0.01)), c, 0.5, 1.7)
        s.plate(m, shapely.affinity.scale(o, (W + 0.16) / W, (f + 0.08) / f, origin=(x, z)).difference(o), hue(TILES, tegole((112, 100, 92))), -0.9, 1.75, TILES)
        for q in (-1, 1):                                         # the volutes and the garland
            e = [(x + q * (0.95 + 0.5 * (1 - t / 13) * math.cos(t * 0.75)), z + 0.95 + 0.5 * (1 - t / 13) * math.sin(t * 0.75)) for t in range(0, 12)]
            d.tube(PLASTER, [d.F.W(*s.uv(a, 0.75), b) for a, b in e], 0.11, c, 6)
            e = [(x + q * (0.2 + 1.1 * t), z + 0.32 - 0.5 * t * (1 - t)) for t in np.linspace(0, 1, 6)]
            d.tube(PLASTER, [d.F.W(*s.uv(a, 0.7), b) for a, b in e], 0.1, pl((222, 218, 208)), 6)
        s.plate(d, Point(x, z + 1.45).buffer(0.46, 6), c, 0.5, 0.95)
        s.plate(d, Point(x, z + 1.45).buffer(0.27, 6), pl((214, 210, 200)), 0.95, 1.08)
        s.plate(d, Point(x, z + 0.55).buffer(0.3, 5), pl((224, 220, 210)), 0.5, 0.92)

    def drum(self, m, d, A):
        ZR, z0 = self.ZR, self.ZC - 0.1
        c = pl(WHITE)
        for s in gk.sides(ngon((0, 0), 6.65)):
            x = s.L / 2
            w = rect(x, 299.45, 1.25, 2.25)
            gk.wall(m, d, A, s, box(0, z0, s.L, ZR), [(w, "fin_t2")], YELLOW, reveal=0.3)
            s.box(d, -0.1, s.L + 0.1, z0, 297.2, c, 0.2)
            for a in (0.0, s.L - 0.72):
                s.box(d, a, a + 0.72, 297.2, 303.2, c, 0.18)
                s.box(d, a - 0.06, a + 0.78, 302.75, 302.98, c, 0.28)
            s.box(d, 0.72, s.L - 0.72, 298.3, 298.5, c, 0.1)
            s.frame(d, x, 299.45, 1.25, 2.25, c, 0.22, 0.12, pediment="tri")
            for z, h, o in ((303.2, 0.45, 0.24), (303.65, 0.6, 0.18), (304.25, 0.2, 0.34), (304.45, 0.32, 0.58), (304.77, 0.38, 0.74)):
                s.box(m if o > 0.5 else d, -o * 0.42, s.L + o * 0.42, z, z + h, c, o)
        turned(m, SHEET, (0, 0), [(7.5, ZR), (6.7, ZR + 0.25), (6.62, 306.0), (6.25, 307.05), (5.55, 308.2), (4.5, 309.3), (3.1, 310.15), (1.4, 310.6)], COPPER, 16, 11.25, 4.0)
        for a in np.radians(np.arange(8) * 45 + 22.5):            # the ribs over the corners
            d.tube(SHEET, [d.F.W(r * math.cos(a), r * math.sin(a), z) for r, z in ((6.85, 305.5), (6.72, 306.05), (6.35, 307.1), (5.65, 308.25), (4.58, 309.35), (3.15, 310.2), (1.45, 310.65))],
                   0.1, hue(SHEET, OLD), 5)
        self.lantern(m, d, (0.0, 0.0), 310.4, 1.0, 317.9)

    def lantern(self, m, d, p, z, k, top):
        """A small temple of eight columns with its own dome; k: the scale."""
        c = pl(WHITE)
        turned(m, PLASTER, p, [(1.62 * k, z), (1.62 * k, z + 0.35 * k), (1.42 * k, z + 0.4 * k), (1.42 * k, z + 0.75 * k), (0.0, z + 0.76 * k)], WHITE, 8, 22.5, 4.0)
        turned(d, PLASTER, p, [(0.72 * k, z + 0.7 * k), (0.72 * k, z + 4.1 * k)], (196, 194, 186), 8, 0.0, 4.0)
        for x, y in ngon(p, 1.12 * k, 8, 22.5):
            d.tube(PLASTER, [d.F.W(x, y, z + 0.75 * k), d.F.W(x, y, z + 4.0 * k)], 0.17 * k, c, 7)
        for a in np.radians(np.arange(8) * 45):                   # the dark openings between them
            o = np.array([math.cos(a), math.sin(a)])
            t = np.array([-o[1], o[0]])
            q = np.array(p) + o * 0.73 * k
            e = t * 0.2 * k
            d.face(METAL, (*(q - e), z + 1.1 * k), (*(q + e), z + 1.1 * k), (*(q + e), z + 3.6 * k), (*(q - e), z + 3.6 * k), (*o, 0), (58, 62, 66))
        turned(m, PLASTER, p, [(0.7 * k, z + 3.9 * k), (1.36 * k, z + 3.95 * k), (1.36 * k, z + 4.35 * k), (1.62 * k, z + 4.45 * k), (1.62 * k, z + 4.65 * k)], WHITE, 8, 22.5, 4.0)
        y = z + 4.65 * k
        turned(m, SHEET, p, [(1.62 * k, y), (1.38 * k, y + 0.12 * k), (1.3 * k, y + 0.45 * k), (0.98 * k, y + 0.95 * k), (0.45 * k, y + 1.25 * k), (0.16 * k, y + 1.4 * k), (0.1 * k, y + 1.75 * k)], COPPER, 8, 22.5, 4.0)
        croce(d, p, y + 1.7 * k, max(1.1, top - y - 1.7 * k))

    def tower(self, m, d, A):
        c, h = np.array([-8.75, 5.4]), 2.6
        P = [tuple(c + h * np.array(q)) for q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        z0, ze = 283.4, 319.2
        w = pl(WHITE)
        for s in gk.sides(P):
            x = s.L / 2
            ops = [(arch(x, 312.6, 1.75, 4.2), "campana"), (rect(x, 306.6, 0.55, 1.3), "nero"), (rect(x, 299.6, 0.5, 1.1), "nero")]
            gk.wall(m, d, A, s, box(0, z0, s.L, ze), ops, (232, 230, 222), reveal=0.55)
            for a in (0.0, s.L - 0.75):
                s.box(d, a, a + 0.75, 297.4, 304.3, w, 0.1)
                s.box(d, a, a + 0.75, 305.0, 310.6, w, 0.1)
                s.box(d, a, a + 0.75, 311.6, 317.6, w, 0.14)
            for z, k, o in ((304.3, 0.7, 0.2), (310.6, 0.35, 0.18), (310.95, 0.4, 0.36), (317.6, 0.4, 0.2), (318.0, 0.55, 0.14), (318.55, 0.25, 0.36), (318.8, 0.4, 0.62)):
                band(m if o > 0.3 else d, s, z, k, WHITE, o, -o, s.L + o)
            s.archivolt(d, x, 312.6, 1.75, 4.2, w, 0.28, 0.12)
            s.box(d, x - 1.05, x + 1.05, 312.3, 312.6, w, 0.3)
            s.box(d, x - 0.87, x + 0.87, 313.4, 313.46, IRON, -0.05, -0.1, METAL)
        q = [np.array(p) for p in (c + (h + 0.62) * np.array(k) for k in ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        m.face(SMOOTH, *[(*p, ze) for p in q], (0, 0, 1), hue(SMOOTH, (170, 168, 160)), 2.0)
        self.lantern(m, d, tuple(c), ze, 1.05, 327.2)


CHIESE = [SanVitale, SantaCroce]
