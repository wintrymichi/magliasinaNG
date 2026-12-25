"""The funicular of Monte Brè by hand from free photos (2026-12-25, michi's choice "6"): what stands round its track,
which the level has already (railway.py): the street station of Cassarate, the upper station of Suvigliana, the stops of
Albonago, Aldesago and Brè Villaggio, the station on the top with the osteria beside it, two cars on each of the two lines.

Photos (draft release foto-lugano-tre, never in git): Wikimedia Commons "Monte Brè funicular 01-12", "Lugano Funicolare
Monte Bre 19 22", "Osteria della Funicolare, Monte Brè 01-03", "Brè Bergastion Funicolare", Mapillary; volumes and roofs from the
survey, seen from above in the ortho. The three stops on the way have no free photo: plain steps with a sign. The heights
of the rails (Z of the points below) are those of the level's own track. Names are parodies.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
import shapely
from shapely.geometry import Polygon, box
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as riva
import lugano_tre as tre
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, Front, PLASTER, STONE, arch, rect
from lugano_riva import Extra

METAL, ATLAS, CUT = "mp_kit_metal", "mp_kit_atlas", "mp_kit_cut"
RED, CREAM, SLATE, BLUE = (150, 22, 34), (238, 224, 176), (66, 80, 92), (74, 88, 98)
ORANGE, CONCRETE, WHITE, PINK, YELLOW = (206, 74, 52), (178, 174, 164), (238, 237, 232), (222, 150, 126), (232, 200, 110)

# the lower and the upper end of a car on the rails: (x, y, z of the rail)
CASSARATE = ((7806.0, 1786.3, 286.55), (7813.0, 1789.0, 289.8))
SUVIGLIANA_LOW = ((7949.6, 1836.7, 370.55), (7956.0, 1839.8, 374.46))
SUVIGLIANA_UP = ((8024.0, 1883.6, 395.94), (8031.4, 1890.4, 400.0))
TOP = ((9026.2, 2130.7, 900.1), (9030.7, 2122.0, 904.95))
STOPS = {"Albonago": ((8166.5, 2016.6, 459.4), (8176.0, 2025.4, 463.6)), "Aldesago": ((8411.0, 2189.2, 557.1), (8424.6, 2193.2, 561.7)),
         "BreVillaggio": ((8922.4, 2301.5, 807.9), (8930.1, 2293.8, 813.28))}


def plate(mesh, mat, poly, v, s, col, tile=2.0):
    """A shape of the (u, z) plane at v, looking to +v (s = 1) or -v."""
    for t in shapely.constrained_delaunay_triangles(poly).geoms:
        P = np.array(t.exterior.coords)[:3]
        mesh.tri(mat, [mesh.F.W(p[0], v, p[1]) for p in P], (*(s * mesh.F.N), 0), [(p[0] / tile, p[1] / tile) for p in P], col)


def slope_slab(mesh, mat, u0, u1, v0, v1, z0, z1, h, col, edge=None, tile=2.0):
    """A slab whose top goes from z0 at u0 to z1 at u1, h thick, with an edge of another colour."""
    e = edge or col
    P = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    z = lambda u, k: (z0 if u == u0 else z1) - k
    s = (z1 - z0) / (u1 - u0)
    mesh.face(mat, *[(*p, z(p[0], 0)) for p in P], (-s, 0, 1), col, tile)
    mesh.face(mat, *[(*p, z(p[0], h)) for p in P[::-1]], (s, 0, -1), col, tile)
    for a, b, n in ((P[0], P[1], (0, -1, 0)), (P[1], P[2], (1, 0, 0)), (P[2], P[3], (0, 1, 0)), (P[3], P[0], (-1, 0, 0))):
        mesh.face(mat, (*a, z(a[0], h)), (*b, z(b[0], h)), (*b, z(b[0], 0)), (*a, z(a[0], 0)), n, e, tile)


def car(name, ends, parts, front):
    """A car of the funicular: `parts` compartments that go up in steps under one slanting roof."""
    (x0, y0, z0), (x1, y1, z1) = ends

    class Car(Extra):
        F = Frame((x0, y0), (x1, y1))
        L = math.dist((x0, y0), (x1, y1))

        def outline(self):
            return box(-0.01, -0.01, 0.01, 0.01)

        def build(self, A, g):
            m, d, L = self.m, self.d, self.L
            s = (z1 - z0) / L
            Z = lambda u, h: z0 + s * u + h
            lo, hi, w = 0.55, 3.35, 1.08
            body = Polygon([(0, Z(0, lo)), (L, Z(L, lo)), (L, Z(L, hi)), (0, Z(0, hi))])
            for k in (-1, 1):
                plate(m, METAL, body, k * w, k, RED)
            m.face(METAL, (0, -w, Z(0, lo)), (0, w, Z(0, lo)), (L, w, Z(L, lo)), (L, -w, Z(L, lo)), (s, 0, -1), (40, 42, 44))
            slope_slab(m, METAL, -0.22, L + 0.15, -w - 0.12, w + 0.12, Z(-0.22, hi + 0.1), Z(L + 0.15, hi + 0.1), 0.12, (206, 204, 196))
            for u, n, face in ((0, (-1, 0, 0), "-u"), (L, (1, 0, 0), "+u")):
                m.face(METAL, (u, -w, Z(u, lo)), (u, w, Z(u, lo)), (u, w, Z(u, hi)), (u, -w, Z(u, hi)), n, RED)
                d.picture(ATLAS, u, 0, Z(u, lo + 0.1), 2 * w - 0.06, hi - lo - 0.18, face, A, front, off=0.02)
                d.box(METAL, *sorted((u, u + n[0] * 0.14)), -w * 0.9, w * 0.9, Z(u, 0.4), Z(u, 0.62), (40, 66, 60))
            c = L / parts
            for i in range(parts):
                a, b = i * c + 0.12, (i + 1) * c - 0.12
                f = Z((i + 0.5) * c, 1.0)
                for k, face in ((-1, "-v"), (1, "+v")):
                    d.picture(ATLAS, (a + b) / 2, k * w, f + 0.12, b - a, 0.68, face, A, "cassa", off=0.015)
                    d.picture(ATLAS, (a + b) / 2, k * w, f + 0.84, b - a, 0.92, face, A, "finestrini", off=0.02)
            slope_slab(d, METAL, 0.4, L - 0.4, -0.62, 0.62, Z(0.4, 0.56), Z(L - 0.4, 0.56), 0.42, (34, 36, 38))
    Car.__name__ = name
    return Car


# ------------------------------------------------------------------ Cassarate
class Cassarate:
    """The street station: a concrete platform behind a glass railing, two red canopies, the stairs from the pavement."""
    F = Frame((7796.6, 1776.9), (7794.9, 1786.2))            # u to the north along the street, v out to it
    ZLO, ZHI = 279.0, 292.5

    def outline(self):
        track = [(7796.0, 1787.0), (7807.2, 1791.6), (7810.3, 1785.2), (7801.5, 1781.2), (7802.2, 1777.6), (7796.7, 1776.5)]
        return Polygon([tuple(np.ravel(self.F.uv(np.array([*p, 0.0])))) for p in track]).buffer(0.35)

    def build(self, A, g):
        m, d, W = self.m, self.d, self.F.W
        L, D, fl = 9.6, 5.6, 283.35
        low = min(g(*W(u, 0.4, 0)[:2]) for u in np.linspace(-1, L, 8)) - 0.6
        stairs = 4.2
        # the platform, with the well of the stairs at its south end on the street
        slab_ = [(stairs, 0), (L, 0), (L, -D), (0, -D), (0, -2.3), (stairs, -2.3)]
        m.prism(STONE, slab_, low, fl, CONCRETE, 2.0, top_col=(150, 148, 142))
        G = g(*W(-1.6, -1.1, 0)[:2])
        n = max(3, int(math.ceil((fl - G) / 0.17)))
        run = stairs / (n - 1) if n > 1 else 0.3
        for i in range(n - 1):
            m.box(STONE, i * run - 0.6, (i + 1) * run + (0.0 if i < n - 2 else 0.01) - 0.0, -2.3, -0.25, low, G + (i + 1) * (fl - G) / n,
                  (172, 168, 160), 2.0, skip=("-z",))
        wall = Polygon([(-0.6, low), (stairs, low), (stairs, fl), (0.0, G + 0.35), (-0.6, G + 0.3)])
        for v, s in ((0.0, 1), (-0.25, -1)):
            plate(m, STONE, wall, v, s, CONCRETE)
        m.face(STONE, (0, -0.25, G + 0.35), (stairs, -0.25, fl), (stairs, 0, fl), (0, 0, G + 0.35), (-0.4, 0, 1), CONCRETE, 2.0)
        self.d.box(METAL, stairs + 1.0, stairs + 2.4, 0, 0.03, low, G + 1.5, (110, 112, 112), skip=("-v",))
        # railings: bars on the stairs, glass on the platform
        for v in (-0.12, -2.2):
            tre.rail(d, [(-0.5, v), (stairs, v)], [G + 0.3, fl], h=1.0, col=SLATE, step=0.35, bars=(), r=0.02)
        k = 5
        for i in range(k):
            a, b = stairs + (L - stairs) * i / k, stairs + (L - stairs) * (i + 1) / k
            m.box(METAL, a + 0.04, b - 0.04, -0.1, -0.06, fl + 0.12, fl + 0.98, (150, 160, 164))
            d.box(METAL, a, b, -0.12, -0.04, fl + 1.0, fl + 1.08, SLATE)
            d.box(METAL, a - 0.03, a + 0.03, -0.12, -0.04, fl, fl + 1.0, SLATE)
        # the two canopies
        top = 287.5
        up = [(-0.4, 0.75), (L + 0.3, 0.75), (L + 0.3, -D), (-0.4, -D)]
        m.prism(METAL, up, top - 0.55, top, ORANGE, 2.0, top_col=(80, 82, 84))
        m.poly_flat(METAL, up, top - 0.55, False, (92, 96, 98), 2.0)
        lowc = [(-2.6, 0.9), (1.6, 0.9), (1.6, -3.4), (-2.6, -3.4)]
        zc = fl + 2.35
        m.prism(METAL, lowc, zc, zc + 0.5, ORANGE, 2.0, top_col=(80, 82, 84))
        m.poly_flat(METAL, lowc, zc, False, (188, 190, 190), 2.0)
        for u, v, z0, z1 in ((stairs, 0.0, fl, top - 0.55), (L, 0.0, low, top - 0.55), (stairs, -2.3, fl, top - 0.55), (L, -D + 0.2, fl, top - 0.55),
                             (0.1, -D + 0.2, fl, top - 0.55), (-0.5, 0.05, low, zc), (-0.5, -2.6, low, zc)):
            m.box(METAL, u - 0.09, u + 0.09, v - 0.09, v + 0.09, z0, z1, SLATE, skip=("-z", "+z"))
        d.picture(CUT, L / 2 - 0.1, 0.75, top - 0.5, 7.4, 0.46, "+v", A, "funicula", off=0.02)
        d.picture(CUT, -0.4, -D / 2 + 0.6, top - 0.5, 5.6, 0.36, "-u", A, "funicula", off=0.02)
        for v, s in ((-1.4, 1),):
            d.box(METAL, -0.62, -0.5, v - 1.35, v + 1.35, top - 1.25, top - 0.6, (240, 240, 238))
            d.picture(CUT, -0.62, v, top - 1.23, 2.5, 0.6, "-u", A, "partenza", off=0.02)
        d.picture(CUT, -0.5, 0.9, zc + 0.12, 3.4, 0.26, "+v", A, "entrata", off=0.02)
        d.picture(CUT, -2.6, -1.25, zc + 0.12, 3.4, 0.26, "-u", A, "entrata", off=0.02)
        # the back wall with the posters, the way to the car
        m.box(METAL, 0.0, 5.2, -D - 0.1, -D, fl, top - 0.55, (150, 36, 40), skip=("-z",))
        d.picture(ATLAS, 2.6, -D, fl + 0.4, 5.0, 2.5, "+v", A, "atrio", off=0.02)
        # the case with the timetable, the flag
        m.box(METAL, -3.0, -2.9, -1.7, -0.6, G + 0.5, G + 2.2, (150, 26, 36))
        d.picture(ATLAS, -3.0, -1.15, G + 0.62, 0.95, 1.45, "-u", A, "orario", off=0.02)
        for v in (-1.62, -0.68):
            m.box(METAL, -2.98, -2.92, v - 0.04, v + 0.04, G - 0.3, G + 0.5, SLATE, skip=("-z",))
        d.tube(METAL, [W(L - 0.3, 0.7, top - 1.6), W(L - 0.3, 2.6, top - 0.3)], 0.025, (220, 220, 220), k=5)
        d.face("mp_kit_cloth", (L - 0.3, 1.0, top - 2.8), (L - 0.3, 2.5, top - 1.9), (L - 0.3, 2.5, top - 0.4), (L - 0.3, 1.0, top - 1.4), (1, 0, 0),
               (255, 255, 255), uvs=A.uv("bandiera"))
        self.hall(g)

    def hall(self, g):
        """The slanting roof over the lower end of the track."""
        m, d, keep = self.m, self.d, self.F
        F = Frame((7800.2, 1784.1), (7809.4, 1787.7))
        m.F = d.F = F
        L = 9.9
        s = 0.42
        z = lambda u: 284.05 + s * u
        for v, k in ((-2.6, -1), (2.6, 1)):
            wall = Polygon([(0, 279.5), (L, 282.0), (L, z(L) + 1.0), (0, z(0) + 1.0)])
            plate(m, STONE, wall, v + k * 0.15, k, CONCRETE)
            plate(m, STONE, wall, v - k * 0.15, -k, CONCRETE)
            m.face(STONE, (0, v - 0.15, z(0) + 1.0), (L, v - 0.15, z(L) + 1.0), (L, v + 0.15, z(L) + 1.0), (0, v + 0.15, z(0) + 1.0), (-s, 0, 1), CONCRETE, 2.0)
            for u in (0.2, 3.4, 6.6, L - 0.2):
                m.box(METAL, u - 0.07, u + 0.07, v - 0.07, v + 0.07, z(u) + 0.8, z(u) + 4.0, SLATE, skip=("-z", "+z"))
        slope_slab(m, METAL, -0.4, L + 0.6, -3.2, 3.2, z(-0.4) + 4.3, z(L + 0.6) + 4.3, 0.35, (84, 80, 76), ORANGE)
        for u in range(9):                                   # the steps of the platform along the car
            m.box(STONE, u * 1.1, u * 1.1 + 1.1, 1.3, 2.45, 279.8, z(u * 1.1 + 0.55) + 0.55, (170, 168, 162), 2.0, skip=("-z",))
        m.F = d.F = keep


# ------------------------------------------------------------------ Suvigliana, the stops on the way
def hut(f):
    """The walls of the upper station of Suvigliana: cream, with a dark window band and a yellow foot."""
    n = max(1, int(f.L / 2.4))
    base = f.z0 + 1.0
    hs = [rect(f.L * (i + 0.5) / n, base + 1.1, 1.5, 1.5) for i in range(n)]
    f.wall(f.z0, base + 0.8, YELLOW, PLASTER, [])
    f.wall(base + 0.8, f.z1, WHITE, PLASTER, [(h, "finestra") for h in hs])
    for h in hs:
        f.surround(h, SLATE, 0.09, 0.05)
    f.band(base + 0.74, 0.12, 0.05, RED, 0.0, f.L)
    if f.L > 6:
        f.sign("suvigliana", f.L / 2, base + 3.0, min(5.4, f.L - 1.4), 0.5)


# the gables and the eaves of the wide roof, over the open part: [(x, y, z)] of each board
BOARDS = [[(8008.9, 1861.5, 392.75), (8008.9, 1861.5, 394.7), (8007.4, 1863.1, 397.1), (8005.0, 1865.8, 397.1), (8003.6, 1867.5, 394.7),
           (8003.6, 1867.5, 392.75)],
          [(8003.6, 1867.5, 392.75), (8003.6, 1867.5, 394.7), (8005.2, 1868.9, 394.7), (8005.2, 1868.9, 392.75)],
          [(8005.2, 1868.9, 393.45), (8005.2, 1868.9, 394.75), (8003.6, 1870.8, 395.3), (8003.6, 1870.8, 393.45)],
          [(8003.6, 1870.8, 393.45), (8003.6, 1870.8, 395.3), (8005.4, 1872.35, 398.0), (8007.1, 1873.8, 395.35), (8010.8, 1877.1, 395.35),
           (8010.8, 1877.1, 393.45)],
          [(8008.9, 1861.5, 392.75), (8008.9, 1861.5, 394.7), (8010.5, 1862.95, 394.7), (8011.3, 1863.7, 394.7), (8011.3, 1863.7, 392.75)]]


class Suvigliana(Extra):
    """The boards of the gables, the posts under the wide roof over the track, a railing, the sign on the road."""
    F = Frame((8003.6, 1867.6), (8008.7, 1861.8))

    def build(self, A, g):
        m, d, W = self.m, self.d, self.F.W
        for x, y in ((8004.2, 1867.6), (8006.6, 1864.8), (8008.9, 1862.2), (8004.3, 1870.7), (8007.2, 1873.3), (8010.2, 1876.0)):
            (u,), (v,) = self.F.uv(np.array([[x, y, 0]]))
            z = g(x, y)
            m.box(STONE, u - 0.2, u + 0.2, v - 0.2, v + 0.2, z - 0.5, z + 1.1, (150, 144, 134), 2.0, skip=("-z",))
            m.box("mp_kit_bark", u - 0.1, u + 0.1, v - 0.1, v + 0.1, z + 1.1, 393.9, (104, 76, 54), skip=("-z", "+z"))
        keep = m.F
        for B in BOARDS:                                     # the frame of each looks away from the middle of the roof
            a, b = np.array(B[0][:2]), np.array(B[-1][:2])
            F = Frame(tuple(a), tuple(b))
            if (F.N @ ((a + b) / 2 - (8012.0, 1870.0))) < 0:
                F = Frame(tuple(b), tuple(a))
            m.F = F
            ps = [(float(F.uv(np.array([[*q[:2], 0]]))[0][0]), q[2]) for q in B]
            plate(m, "mp_kit_bark", Polygon(ps), 0.07, 1, (112, 82, 58))
            (u0, z0), (u1, z1) = min(ps, key=lambda q: (q[0], q[1])), max(ps, key=lambda q: (q[0], -q[1]))
            m.box("mp_kit_bark", u0, u1, -0.02, 0.12, min(z0, z1) - 0.06, min(z0, z1) + 0.16, (88, 64, 46))
        m.F = keep
        x, y = 8001.8, 1864.6
        (u,), (v,) = self.F.uv(np.array([[x, y, 0]]))
        z = g(x, y)
        m.box(METAL, u - 0.45, u + 0.45, v - 0.07, v + 0.07, z - 0.3, z + 3.2, RED, skip=("-z",))
        for face in ("+v", "-v"):
            d.picture(ATLAS, u, v + (0.07 if face == "+v" else -0.07), z + 0.7, 0.86, 2.4, face, A, "palina", off=0.012)


def stop(name, ends, side, cell):
    """A stop on the way: a stepped platform along the track, a railing, the sign with the name, a bench."""
    (x0, y0, z0), (x1, y1, z1) = ends

    class Stop(Extra):
        F = Frame((x0, y0), (x1, y1))
        L = math.dist((x0, y0), (x1, y1))

        def build(self, A, g):
            m, d, L = self.m, self.d, self.L
            a, b = sorted((side * 1.35, side * 2.75))
            n = int(L / 0.8)
            z = lambda u: z0 + (z1 - z0) * u / L + 0.42
            for i in range(n):
                u = (i + 0.5) * L / n
                G = min(g(*self.F.W(u, v, 0)[:2]) for v in (a, b))
                m.box(STONE, i * L / n, (i + 1) * L / n, a, b, min(G - 0.4, z(u) - 0.5), z(u), (176, 174, 168), 2.0, skip=("-z",))
            e = side * 2.65
            tre.rail(d, [(0.1, e), (L - 0.1, e)], [z(0.4), z(L - 0.4)], h=1.05, col=RED, step=1.6)
            u = L * 0.72
            for x in (u - 1.05, u + 1.05):
                m.box(METAL, x - 0.04, x + 0.04, e - 0.04, e + 0.04, z(x) - 0.3, z(u) + 2.75, SLATE, skip=("-z",))
            m.box(METAL, u - 1.1, u + 1.1, e - 0.05, e + 0.05, z(u) + 2.15, z(u) + 2.7, RED)
            for face in ("+v", "-v"):
                d.picture(ATLAS, u, e + (0.05 if face == "+v" else -0.05), z(u) + 2.17, 2.1, 0.5, face, A, cell, off=0.012)
    Stop.__name__ = name
    return Stop


class BreShelter(Extra):
    """The posts and the back wall under the flat roof the survey has at Brè Villaggio."""
    F = Frame((8930.75, 2297.95), (8933.3, 2300.3))

    def build(self, A, g):
        m, d = self.m, self.d
        L, D = 3.45, 4.6
        z = min(g(*self.F.W(u, v, 0)[:2]) for u in (0, L) for v in (0.2, D)) - 0.4
        for u in (0.12, L - 0.12):
            for v in (0.12, D - 0.12):
                m.box("mp_kit_bark", u - 0.08, u + 0.08, v - 0.08, v + 0.08, z, 813.95, (104, 76, 54), skip=("-z", "+z"))
        m.box("mp_kit_bark", L - 0.16, L - 0.08, 0.1, D - 0.1, z, 813.0, (136, 100, 70), skip=("-z",))


# ------------------------------------------------------------------ the top
def top_front(gallery):
    def draw(f):
        n = max(1, int(f.L / 2.3))
        us = [f.L * (i + 0.5) / n for i in range(n)]
        upper = f.z1 - 3.4
        if upper - 3.6 > f.z0:
            f.wall(f.z0, upper - 3.6, (150, 146, 138), STONE, [])
        mid = [rect(u, upper - 2.6, 1.3, 1.7) for u in us]
        f.wall(upper - 3.6, upper, (204, 202, 194), PLASTER, [(h, "finestra") for h in mid])
        high = [rect(u, upper + 1.0, 1.25, 1.45) for u in us]
        f.wall(upper, f.z1, WHITE, PLASTER, [(h, "finestra") for h in high])
        for h in mid + high:
            f.surround(h, WHITE, 0.1, 0.04)
        f.cornice(f.z1 - 0.3, 0.3, 0.25, (176, 178, 178))
        if gallery:                                          # the wooden gallery round the middle floor
            wood, v1 = (112, 74, 52), DEPTH + 1.5
            z = upper - 3.4
            f.m.box("mp_kit_bark", 0, f.L, 0, v1, z - 0.2, z, wood, skip=("-v",))
            f.d.box("mp_kit_bark", 0, f.L, 0, v1 + 0.3, upper - 0.1, upper + 0.05, (90, 84, 80), skip=("-v",))
            for i in range(int(f.L / 0.16)):
                f.d.box("mp_kit_bark", i * 0.16 + 0.03, i * 0.16 + 0.12, v1 - 0.06, v1 - 0.02, z, z + 1.0, wood, skip=("-z", "+z", "-v"))
            f.d.box("mp_kit_bark", 0, f.L, v1 - 0.09, v1, z + 1.0, z + 1.07, wood)
            for u in np.linspace(0.08, f.L - 0.08, 4):
                f.m.box("mp_kit_bark", u - 0.07, u + 0.07, v1 - 0.12, v1, z, upper - 0.1, wood, skip=("-z", "+z"))
                f.m.box("mp_kit_bark", u - 0.07, u + 0.07, DEPTH, v1 - 0.1, z - 0.4, z - 0.2, wood, skip=("-v",))
        elif gallery is False:
            f.sign("vetta", f.L / 2, upper + 2.55, min(f.L - 1.0, 5.6), 0.55)
    return draw


class TopHall(Extra):
    """The walls and the white posts of the slanting roof over the upper end of the track."""
    F = Frame((9025.8, 2129.9), (9032.9, 2115.4))

    def build(self, A, g):
        m, d = self.m, self.d
        L = 15.6
        z = lambda u: 900.75 + 0.47 * u
        for v, k in ((-2.95, -1), (2.95, 1)):
            foot = min(min(g(*self.F.W(u, v, 0)[:2]) for u in (0, 5, 10, L)), z(0)) - 1.2
            wall = Polygon([(-0.3, foot), (L, foot), (L, z(L) + 1.5), (-0.3, z(-0.3) + 1.5)])
            plate(m, STONE, wall, v + k * 0.2, k, (164, 158, 146))
            plate(m, STONE, wall, v - k * 0.2, -k, (164, 158, 146))
            m.face(STONE, (-0.3, v - 0.2, z(-0.3) + 1.5), (L, v - 0.2, z(L) + 1.5), (L, v + 0.2, z(L) + 1.5), (-0.3, v + 0.2, z(-0.3) + 1.5), (-0.5, 0, 1), (164, 158, 146), 2.0)
            m.face(STONE, (-0.3, v - 0.2, foot), (-0.3, v + 0.2, foot), (-0.3, v + 0.2, z(-0.3) + 1.5), (-0.3, v - 0.2, z(-0.3) + 1.5), (-1, 0, 0), (164, 158, 146), 2.0)
            for u in np.linspace(0, L - 0.4, 7):
                m.box(STONE, u - 0.13, u + 0.13, v - 0.13, v + 0.13, z(u) + 1.4, 908.2 + 0.47 * u, WHITE, 2.0, skip=("-z", "+z"))
            for a, b in zip(np.linspace(0, L - 0.4, 7)[:-1], np.linspace(0, L - 0.4, 7)[1:]):
                d.face(METAL, (a + 0.13, v, z(a) + 1.6), (b - 0.13, v, z(b) + 1.6), (b - 0.13, v, z(b) + 2.3), (a + 0.13, v, z(a) + 2.3), (0, k, 0), RED)
        for i in range(12):                                  # the steps beside the car
            u = 0.4 + i * 1.2
            m.box(STONE, u, u + 1.2, 1.35, 2.75, z(u) - 1.0, z(u + 0.6) + 0.45, (174, 172, 166), 2.0, skip=("-z",))


OSTERIA = [(9062.8, 2105.2), (9057.0, 2096.7), (9055.0, 2096.2), (9052.7, 2097.6), (9052.0, 2099.7), (9058.2, 2108.9), (9060.8, 2106.8)]


def osteria(kind):
    """The osteria: a white ground floor with a red awning, pink floors between white strips, arches in pairs."""
    def draw(f):
        g0 = 911.3
        a, b = g0 + 3.9, g0 + 8.1
        if kind == "lungo":
            n = 4
            us = [f.L * (i + 0.5) / n for i in range(n)]
            f.wall(f.z0, a, WHITE, STONE, [(rect(u, g0 + 0.05, 1.7, 3.2), "porta_osteria") for u in us])
            pairs = [(arch(u + s, a + 1.0, 0.85, 2.2), "tapparella" if (i + (s > 0)) % 3 == 1 else "finestra") for i, u in enumerate(us) for s in (-0.5, 0.5)]
            f.wall(a, b, PINK, PLASTER, pairs)
            tops = [(rect(u, b + 0.9, 1.0, 1.5), "finestra") for u in us]
            f.wall(b, f.z1, PINK, PLASTER, tops)
            for h, _ in pairs:
                f.surround(h, WHITE, 0.1, 0.07, sill=0.1)
            for h, _ in tops:
                f.surround(h, WHITE, 0.12, 0.05)
            for i in range(n + 1):
                u = min(max(i * f.L / n, 0.2), f.L - 0.2)
                f.d.box(STONE, u - 0.2, u + 0.2, DEPTH, DEPTH + 0.08, a, f.z1, WHITE, 2.0, skip=("-v",))
            f.awning(f.L / 2, a - 0.45, f.L - 0.6, 1.2, (176, 30, 44), drop=0.4)
        else:
            u = f.L / 2
            w = min(1.0, f.L - 0.9)
            f.wall(f.z0, a, WHITE, STONE, [(rect(u, g0 + 0.05, w, 3.1), "porta_nome" if kind == "nome" else "porta_osteria")])
            hs = [(arch(u, a + 0.6, w * 0.9, 2.7), "tapparella")]
            f.wall(a, b, WHITE, PLASTER, hs)
            f.wall(b, f.z1, WHITE, PLASTER, [(rect(u, b + 0.35, w * 0.9, 2.2), "finestra")])
            f.surround(hs[0][0], PINK, 0.2, 0.05, sill=0.1)
            if kind == "nome":
                f.iron_balcony(u, b + 0.3, min(f.L - 0.2, 2.2), 0.8, slab=WHITE)
        f.band(a - 0.2, 0.35, 0.14, WHITE, 0.0, f.L)
        f.band(b - 0.1, 0.16, 0.06, WHITE, 0.0, f.L)
        f.band(f.z1 - 0.3, 0.3, 0.12, WHITE, 0.0, f.L)
    return draw


class Terrace(Extra):
    """Before the osteria: the boards with the menu on the railing, two tables with their benches."""
    F = Frame((9050.6, 2094.6), (9047.6, 2100.2))

    def build(self, A, g):
        m, d = self.m, self.d
        zs = [g(*self.F.W(u, 0, 0)[:2]) for u in (0, 6.3)]
        tre.rail(d, [(0, 0), (6.3, 0)], zs, h=1.0, col=SLATE, step=1.05)
        z = max(zs)
        for i in range(5):
            d.picture("mp_kit_cloth", 0.7 + i * 0.95, 0, z + 0.12, 0.85, 0.85, "+v", A, "menu", off=0.05)
        for u in (1.5, 4.6):
            z = g(*self.F.W(u, -2.6, 0)[:2])
            m.box("mp_kit_bark", u - 0.9, u + 0.9, -3.0, -2.2, z + 0.7, z + 0.76, (136, 98, 64))
            for v in (-3.45, -1.95):
                m.box("mp_kit_bark", u - 0.9, u + 0.9, v, v + 0.28, z + 0.42, z + 0.47, (136, 98, 64))
            for x in (u - 0.7, u + 0.7):
                m.box("mp_kit_bark", x - 0.05, x + 0.05, -3.4, -1.75, z + 0.32, z + 0.42, (96, 70, 48))
                m.box("mp_kit_bark", x - 0.05, x + 0.05, -2.65, -2.55, z - 0.1, z + 0.7, (96, 70, 48), skip=("-z",))


_k = ["lungo", "liscio", "nome", "angolo", "lungo", "liscio"]
# three shapes, one per place: one alone would be a kilometre long and always drawn whole
BASSO = [Cassarate, car("VetturaCassarate", CASSARATE, 3, "fronte_basso"), car("VetturaMezzo", SUVIGLIANA_LOW, 3, "fronte_basso"),
         car("VetturaSuvigliana", SUVIGLIANA_UP, 4, "fronte_alto"),
         fc.building("SuviglianaSE", (8018.4, 1867.1), (8012.8, 1862.0), 388.5, 396.2, hut),
         fc.building("SuviglianaSO", (8012.8, 1862.0), (8011.3, 1863.7), 388.5, 396.2, hut),
         fc.building("SuviglianaNO", (8011.3, 1863.7), (8017.4, 1869.1), 389.0, 392.9, hut),
         *[fc.building(f"Suvigliana{i}", a, b, 388.7, z, hut) for i, (a, b, z) in enumerate((
             ((8017.4, 1869.1), (8015.4, 1871.3), 393.4), ((8015.4, 1871.3), (8021.3, 1876.5), 394.4), ((8021.3, 1876.5), (8023.4, 1874.2), 394.2),
             ((8022.9, 1871.0), (8019.1, 1867.7), 394.0)))], Suvigliana]
MEDIO = [stop("Albonago", STOPS["Albonago"], -1, "f_albonago"), stop("Aldesago", STOPS["Aldesago"], -1, "f_aldesago")]
ALTO = [stop("BreVillaggio", STOPS["BreVillaggio"], 1, "f_bre"), BreShelter, car("VetturaVetta", TOP, 4, "fronte_alto"), TopHall,
        fc.building("VettaOvest", (9035.7, 2105.2), (9032.3, 2111.7), 904.5, 917.95, top_front(True)),
        fc.building("VettaSud", (9043.1, 2108.9), (9035.7, 2105.2), 907.5, 917.95, top_front(False)),
        fc.building("VettaNord", (9031.3, 2115.3), (9038.2, 2118.7), 910.3, 917.95, top_front(None)),
        fc.building("VettaOvest2", (9032.9, 2112.0), (9031.3, 2115.3), 904.5, 917.95, top_front(None)),
        fc.building("VettaEst2", (9038.2, 2118.7), (9039.6, 2115.9), 907.5, 917.95, top_front(None)),
        fc.building("VettaNord2", (9039.6, 2115.9), (9043.9, 2118.0), 907.5, 917.55, top_front(None)),
        fc.building("VettaSud2", (9046.3, 2113.2), (9044.3, 2112.2), 907.5, 917.55, top_front(None)),
        fc.building("VettaSud3", (9044.1, 2112.5), (9041.9, 2111.4), 907.5, 917.55, top_front(None)),
        fc.building("VettaEst", (9043.9, 2118.0), (9046.3, 2113.2), 907.5, 917.55, top_front(False)),
        *riva.wrap("Osteria", OSTERIA, 909.5, 922.5, [osteria(k) for k in _k]), Terrace]
PARTS = BASSO + MEDIO + ALTO
GROUPS = (("lugano_funi_basso", BASSO, 390.0), ("lugano_funi_medio", MEDIO, 510.0), ("lugano_funi_alto", ALTO, 900.0))


# ------------------------------------------------------------------ pictures
def red_panel(w, h, n):
    im = Image.new("RGBA", (w, h), RED + (255,))
    d = ImageDraw.Draw(im)
    for i in range(n):
        a = w * i // n
        d.rounded_rectangle([a + 8, 8, a + w // n - 8, h - 8], 8, outline=CREAM, width=4)
    return im


def car_front(rng, low):
    """The face of a car: two windows, the mountain on the red (lower line) or the monogram (upper line)."""
    im = Image.new("RGBA", (420, 540), RED + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 420, 250], fill=(CREAM if low else RED) + (255,))
    for a, b in ((22, 200), (220, 398)):
        im.paste(kit.glass(b - a, 200, rng, base=(58, 72, 80), sky=70), (a, 28))
        d.rectangle([a, 28, b, 228], outline=(60, 44, 40), width=6)
    if low:
        d.ellipse([170, 270, 250, 350], fill=(244, 240, 230))
        d.polygon([(90, 430), (200, 312), (250, 372), (290, 340), (350, 430)], fill=(34, 34, 40))
        d.rectangle([0, 430, 420, 540], fill=CREAM)
        d.rectangle([250, 396, 420, 430], fill=(60, 140, 200))
        kit.ctext(d, (0, 440, 420, 500), "LUGANA", kit.font(kit.INTER_B, 40), (150, 22, 34), spacing=6)
    else:
        d.rounded_rectangle([18, 268, 402, 520], 12, outline=CREAM, width=5)
        kit.ctext(d, (0, 300, 420, 400), "FMB", kit.font(kit.SERIF, 74), CREAM, spacing=10)
    for x in (60, 360):
        d.ellipse([x - 20, 462, x + 20, 502], fill=(250, 246, 214), outline=(90, 90, 90), width=4)
    return im


def pictures(A, rng):
    no = (0, 0, 0, 0)
    A.put("funicula", kit.letters("FUNICULÀ MONTE BRÈ", 1100, 68, no, (250, 246, 240, 255), kit.INTER_B, 58, spacing=6))
    A.put("partenza", kit.letters("PARTENZA", 500, 110, no, (176, 24, 40, 255), kit.INTER_B, 92, spacing=6))
    A.put("entrata", kit.letters("ENTRATA · ENTRÉE · EINGANG · ENTRY", 680, 48, no, (250, 246, 240, 255), kit.INTER_B, 30))
    A.put("fronte_basso", car_front(rng, True))
    A.put("fronte_alto", car_front(rng, False))
    A.put("cassa", red_panel(480, 136, 3))
    im = Image.new("RGBA", (480, 184), RED + (255,))
    for i in range(3):
        im.paste(kit.glass(142, 164, rng, base=(66, 74, 74), sky=60), (9 + i * 160, 10))
    A.put("finestrini", im)
    im = Image.new("RGBA", (420, 280), (150, 0, 20, 255))    # the flag
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 420, 280], fill=(206, 24, 36))
    d.rectangle([183, 60, 237, 220], fill=(250, 250, 250))
    d.rectangle([130, 113, 290, 167], fill=(250, 250, 250))
    A.put("bandiera", im)
    im = Image.new("RGBA", (1000, 500), (232, 230, 224, 255))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(((150, 26, 36), (244, 244, 240), (60, 120, 150), (244, 244, 240))):
        x = 30 + i * 244
        d.rectangle([x, 40, x + 214, 420], fill=c, outline=(80, 84, 88), width=5)
        if i % 2:
            d.rectangle([x + 5, 45, x + 209, 90], fill=(150, 26, 36))
            for y in range(110, 400, 14):
                d.line([(x + 20, y), (x + 190, y)], fill=(120, 124, 128), width=4)
        else:
            d.polygon([(x + 12, 400), (x + 90, 200), (x + 130, 270), (x + 165, 230), (x + 205, 400)], fill=(44, 60, 50) if i else (240, 236, 226))
            d.ellipse([x + 130, 90, x + 180, 140], fill=(250, 236, 170))
    A.put("atrio", im)
    im = Image.new("RGBA", (200, 300), (244, 244, 240, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 200, 40], fill=(150, 26, 36))
    for y in range(54, 290, 9):
        d.line([(14, y), (186, y)], fill=(130, 132, 134), width=3)
    A.put("orario", im)
    im = Image.new("RGBA", (180, 500), RED + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([16, 16, 164, 164], fill=(244, 242, 236))
    d.polygon([(30, 140), (150, 80), (150, 120), (30, 156)], fill=RED)
    im.paste(kit.letters("FUNICULÀ", 300, 60, RED + (255,), (244, 242, 236, 255), kit.INTER_B, 50).rotate(90, expand=True), (56, 182))
    A.put("palina", im)
    for k, s in (("f_albonago", "ALBONAGO"), ("f_aldesago", "ALDESAGO"), ("f_bre", "BRÈ VILLAGGIO")):
        A.put(k, kit.letters(s, 420, 100, RED + (255,), CREAM + (255,), kit.INTER_B, 46, spacing=3))
    A.put("suvigliana", kit.letters("SUVIGLIANA  m 390", 640, 60, no, (150, 22, 34, 255), kit.INTER_B, 52, spacing=4))
    A.put("vetta", kit.letters("MONTE BRÈ  m 925", 640, 62, no, (60, 62, 66, 255), kit.INTER_B, 54, spacing=4))
    A.put("ferro", fc.ironwork())
    A.put("finestra", fc.window(130, 190, rng, frame=(226, 226, 220), bars=1, sky=78))
    im = Image.new("RGBA", (100, 230), (214, 214, 208, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 230, 9):
        d.line([(0, y), (100, y)], fill=(170, 170, 166), width=2)
    A.put("tapparella", im)
    A.put("porta_osteria", kit.curtain_cell(170, 320, rng, frame=(64, 68, 74), mull=2, trans=0.24, base=(52, 50, 46), sky=30))
    im = kit.curtain_cell(120, 320, rng, frame=(64, 68, 74), mull=1, base=(40, 42, 44), sky=20)
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 120, 120, 145), "OSTERIA", kit.font(kit.SERIF, 22), (240, 240, 236))
    kit.ctext(d, (0, 146, 120, 170), "FUNICULINA", kit.font(kit.SERIF, 17), (240, 240, 236))
    A.put("porta_nome", im)
    im = Image.new("RGBA", (130, 130), (240, 238, 230, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 26, 122, 122], fill=(34, 34, 36))
    d.ellipse([40, 6, 90, 34], fill=(206, 120, 40))
    for y in range(42, 118, 9):
        d.line([(18, y), (112, y)], fill=(216, 216, 210), width=2)
    A.put("menu", im)


def textures():
    rng = np.random.default_rng(1912)
    A = tre.packed(rng, pictures)
    f = fc.files(rng)
    f.pop("fiori")
    f.pop("bugnato")
    return f, A


def materials(group, rel):
    return [m for m in fc.materials(group, rel) if not m["name"].endswith(("_fiori", "_bugnato"))]


def no_trees():
    """Trees out of the cars, the platforms and the new fronts."""
    out = [tre.area_of(Cassarate(), 0.5)]
    for (x0, y0, _), (x1, y1, _) in (CASSARATE, SUVIGLIANA_LOW, SUVIGLIANA_UP, TOP, *STOPS.values()):
        out.append(shapely.LineString([(x0, y0), (x1, y1)]).buffer(3.4))
    return out + [Polygon(OSTERIA).buffer(1.5), Polygon([(9031.3, 2115.3), (9038.2, 2118.7), (9046.3, 2113.2), (9035.7, 2105.2)]).buffer(1.8)]


def funicolare_step(root, report=None):
    for k, parts, z in GROUPS:
        kit.run_step(k, parts, textures, root, report and str(report).replace(".json", f"_{k[12:]}.json"), origin_z=z, near=45.0, mats=materials)
    return 0
