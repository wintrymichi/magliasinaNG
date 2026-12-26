"""Piazza Dante at Lugano by hand from michi's picture and free photos (2026-12-25, michi: "puoi modellare manualmente la
manor di lugano e li edifici che si vedono attorno").

This module has the two houses that are built anew from the pavement to the roof line, because their ground floor is open:
- the department store (parody: MINOR): a curved screen of pale glass in front of the upper floors, with the name written
  upwards and a big poster, a floor of clear green glass under it, the arcade on green glass pillars, the glass bridge over
  the side street;
- the grey office house opposite (parody: TERRAVECCHIA): deep bays of dark metal with sloping sills and white windows, the
  glass attic under a wide flat roof, the arcade with the bar.
piazza_dante_case.py has the houses round them. Photos: docs/lugano_foto.md; every texture is drawn here.

A finishing step of build_level.py (FINISH "piazza_dante", after "lugano_riva"); a no-op outside the zone of Lugano.
"""
import sys
from contextlib import contextmanager
import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from PIL import Image, ImageDraw
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import luoghi
from breno import Frame
from config import LEVEL_NAME
from facciate import STONE

METAL, VETRO, LASTRE, MATTONI = "mp_kit_metal", "mp_kit_vetro", "mp_kit_lastre", "mp_kit_mattoni"
G = 274.35                                                   # the pavement of the square


# ------------------------------------------------------------------ pieces along a line of walls
def arc(a, b, c, n):
    """n + 1 points of the circle through a, b, c, from a to c."""
    a, b, c = (np.asarray(p, float) for p in (a, b, c))
    M = 2 * np.array([b - a, c - a])
    o = np.linalg.solve(M, [b @ b - a @ a, c @ c - a @ a])
    t = np.unwrap([np.arctan2(*(p - o)[::-1]) for p in (a, b, c)])
    r = np.hypot(*(a - o))
    return [tuple(o + r * np.array([np.cos(s), np.sin(s)])) for s in np.linspace(t[0], t[2], n + 1)]


def shifted(line, d):
    """The line moved by d m to its left (outwards), the corners kept sharp."""
    return [tuple(p) for p in LineString(line).offset_curve(d, join_style="mitre", mitre_limit=6).coords] if d else list(line)


def facets(line, w):
    """[(a, b)]: the pieces of a line, about w m long each."""
    out = []
    for a, b in zip(line[:-1], line[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(1, int(round(np.hypot(*(b - a)) / w)))
        out += [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n)]
    return out


def flat(mesh, mat, pts, z, up, col, tile=2.0):
    """A level face over a polygon of level coordinates."""
    poly = Polygon(pts)
    for g in getattr(poly.buffer(0), "geoms", [poly.buffer(0)]):
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            P = np.array(t.exterior.coords)[:3]
            mesh.tri(mat, [(p[0], p[1], z) for p in P], (0, 0, 1 if up else -1), [(p[0] / tile, p[1] / tile) for p in P], col)


class Open:
    """A house whose street walls are taken out of the level (its roof and its party walls stay) and drawn anew."""
    KEEP_WALLS = True
    LINE, CUT, Z0, Z1 = (), (), 270.0, 296.0                 # the walls, the outside on the left; more areas to cut
    ZLO, ZHI = 268.0, 296.0

    def __init__(self):
        self.F = Frame(self.LINE[0], self.LINE[1])

    def _uv(self, pts):
        P = np.array([(*p, 0.0) for p in pts], float)
        return np.c_[self.F.uv(P)]

    def _strip(self, inside, out):
        line = LineString(self._uv(self.LINE))
        parts = [line.buffer(out, single_sided=True, join_style="mitre"), line.buffer(-inside, single_sided=True, join_style="mitre")]
        return shapely.unary_union(parts + [Polygon(self._uv(c)) for c in self.CUT]).buffer(0.02)

    def outline(self):
        return self._strip(0.5, 2.2)

    def shell_outline(self):
        return self._strip(0.35, 1.6)

    @contextmanager
    def on(self, a, b):
        """A Front in the frame of the wall from a to b."""
        old = self.m.F, self.d.F
        self.m.F = self.d.F = Frame(tuple(a), tuple(b))
        try:
            yield fc.Front(self.m, self.d, self.A, float(np.hypot(*np.subtract(b, a))), self.Z0, self.Z1)
        finally:
            self.m.F, self.d.F = old

    def build(self, A, g):
        self.A = A
        self.draw()

    def ceiling(self, outer, inner, z, col):
        flat(self.m, STONE, list(outer) + list(inner)[::-1], z, False, col)

    def deck(self, outer, inner, z, col):
        flat(self.m, STONE, list(outer) + list(inner)[::-1], z, True, col)

    def shops(self, line, z0, z1, w, cells, wall=(60, 60, 62), mat=STONE):
        """The back wall of an arcade: shop windows along a line; cells: the atlas cells in turn, None for plain wall."""
        for i, (a, b) in enumerate(facets(line, w)):
            with self.on(a, b) as f:
                f.m.face(mat, (0, 0, z0 - 1), (f.L, 0, z0 - 1), (f.L, 0, z1), (0, 0, z1), (0, 1, 0), wall, 2.0)
                c = cells[i % len(cells)]
                if c:
                    f.d.picture("mp_kit_atlas", f.L / 2, 0, z0 + 0.12, f.L - 0.25, min(3.0, z1 - z0 - 0.35), "+v", self.A, c, off=0.03)


def part(f, cell, s0, s1, t0, t1, z, h, v, mat=VETRO):
    """The part s0..s1 (from the viewer's left), t0..t1 (from the bottom) of an atlas picture over the whole front."""
    x0, y0, x1, y1 = f.A.cells[cell]
    X, Y = (x0 + (x1 - x0) * s0, x0 + (x1 - x0) * s1), (y0 + (y1 - y0) * t0, y0 + (y1 - y0) * t1)
    f.d.face(mat, (f.L, v, z), (0, v, z), (0, v, z + h), (f.L, v, z + h), (0, 1, 0), (255, 255, 255),
             uvs=[(X[0], Y[0]), (X[1], Y[0]), (X[1], Y[1]), (X[0], Y[1])])


# ------------------------------------------------------------------ the department store
NE, MID, SE = (6297.7, 1615.3), (6297.7, 1598.3), (6294.9, 1581.5)
NW = (6258.75, 1612.8)
EAST = arc(NE, MID, SE, 14)                                  # the arcade
COLS = arc(NE, MID, SE, 10)                                  # the columns of panes, 3.4 m wide
Z_ARC, Z_GLASS, Z_SCREEN, Z_TOP = 277.55, 277.85, 281.75, 297.0
ROWS = 8
FRAME, GREEN = (148, 164, 166), (74, 104, 94)


class Minor(Open):
    LINE = [NW, *EAST]
    # the old bridge of three floors; the set back ground floor along the side street
    CUT = [[(6265.0, 1613.0), (6269.35, 1613.2), (6269.35, 1620.85), (6265.0, 1620.65)],
           [(6258.8, 1611.7), (6296.4, 1614.0), (6297.6, 1614.0), (6297.6, 1615.3), (6258.8, 1612.8)]]
    ZHI = 296.4
    Z1 = Z_TOP

    def draw(self):
        m, d = self.m, self.d
        n = np.array(NE)
        north, east = facets([NW, NE], 3.4), list(zip(COLS[:-1], COLS[1:]))
        cols = [(a, b, "n", k, len(north)) for k, (a, b) in enumerate(north)] + [(a, b, "e", k, len(east)) for k, (a, b) in enumerate(east)]
        # the arcade: 3.2 m deep on the square, the wall along the side street stands 1.2 m back
        deep = shifted(EAST, -3.2)
        back = [(NW[0] + 0.08, NW[1] - 1.2), (deep[0][0] - 1.4, n[1] - 1.38), *deep[1:]]
        back.insert(2, (deep[1][0], deep[1][1] + 0.6))
        self.ceiling(self.LINE, back, Z_ARC, (112, 104, 98))
        self.shops(back[:2], 274.9, Z_ARC, 3.6, ["nero", "minora", "nero", "vetrina_b", "nero", "nero", "minora", "nero", "vetrina_b", "minora"], (34, 34, 36))
        self.shops(back[1:3], G, Z_ARC, 3.2, ["bar"], (52, 48, 46))
        self.shops(back[2:], G, Z_ARC, 3.1, ["vetrina", "libri", "ingresso", "ingresso", "moda", "vetrina_b", "libri"], (52, 48, 46))
        for i in (3, 7, 12, 16):                             # small lamps in the ceiling
            for k in range(3):
                a, b = np.array(cols[(i + k) % len(cols)][0]), np.array(cols[(i + k) % len(cols)][1])
                p = (a + b) / 2 + (np.array(back[-1]) - np.array(EAST[-1])) * 0.4
                flat(d, METAL, [p + q for q in ((-0.12, -0.12), (0.12, -0.12), (0.12, 0.12), (-0.12, 0.12))], Z_ARC - 0.02, False, (255, 248, 226))
        for a, b, side, k, cnt in cols:
            left = cnt - 1 - k                               # the column seen from the street, from the left
            with self.on(a, b) as f:
                L = f.L
                f.m.box(METAL, -0.02, L + 0.02, -0.12, 0.1, Z_ARC, Z_GLASS, GREEN, 2.0)
                for i in (0, 1):
                    f.d.picture(VETRO, L * (0.25 + 0.5 * i), 0.0, Z_GLASS, L / 2, Z_SCREEN - 0.25 - Z_GLASS, "+v", self.A, "piano1_" + "abc"[(k * 2 + i + k // 3) % 3])
                    f.d.box(METAL, L * i / 2 - 0.03, L * i / 2 + 0.03, 0.0, 0.07, Z_GLASS, Z_SCREEN - 0.25, (60, 78, 74), skip=("-v",))
                f.m.box(METAL, -0.02, L + 0.02, -0.12, 0.3, Z_SCREEN - 0.25, Z_SCREEN, (92, 108, 108), 2.0)
                self.screen(f, side, left, k)
        for k in range(2, 14, 2):                            # the pillars, clad in green glass
            with self.on(EAST[k], EAST[k + 1]) as f:
                self.pillar(f, 0.0)
        with self.on(EAST[-2], EAST[-1]) as f:
            self.pillar(f, f.L - 0.5)
            f.m.box(METAL, f.L, f.L + 0.3, -3.3, 0.38, 272.5, Z_TOP, (58, 64, 66), 2.0)      # the dark joint to the yellow house
        a, b = np.array(back[-1]) + (0, 0.22), np.array(SE) + (0.1, 0.12)       # over the wall of the yellow house
        with self.on(a, b) as f:
            f.m.face(STONE, (0, 0, 272.5), (f.L, 0, 272.5), (f.L, 0, Z_ARC), (0, 0, Z_ARC), (0, 1, 0), (52, 48, 46), 2.0)
        e, w = NE[0], NE[1]                                  # the corner of the screen, where the two sides meet
        self.m.prism(METAL, self._uv([(e - 0.02, w - 0.02), (e + 0.36, w - 0.02), (e + 0.36, w + 0.36), (e - 0.02, w + 0.36)]),
                     Z_SCREEN - 0.25, Z_TOP, FRAME, 2.0, bottom=True)
        with self.on(north[-1][0], north[-1][1]) as f:       # the sign of the snack bar at the corner
            f.m.box(METAL, f.L - 0.95, f.L - 0.35, -1.0, -0.4, 272.5, Z_ARC, (34, 34, 36), 2.0)
            f.d.picture("mp_kit_atlas", f.L - 0.65, -0.4, 274.6, 0.56, 2.8, "+v", self.A, "spuntino", off=0.02)
        with self.on(EAST[0], EAST[1]) as f:
            f.d.picture("mp_kit_atlas", 0.7, -0.35, 274.6, 0.56, 2.8, "+v", self.A, "spuntino", off=0.02)
        with self.on(EAST[7], EAST[8]) as f:                 # the name over the doors, hung in the arcade
            f.d.picture("mp_kit_cut", f.L / 2, -0.9, Z_ARC - 0.72, 2.3, 0.6, "+v", self.A, "minor", off=0.0)
        self.name()
        self.roof()
        self.bridge()

    def pillar(self, f, u):
        f.m.box(METAL, u - 0.5, u + 0.5, -0.95, -0.12, 272.5, Z_ARC, (98, 140, 126), 2.0)
        f.d.picture("mp_kit_atlas", u, -0.12, G + 0.05, 0.96, Z_ARC - G - 0.05, "+v", self.A, "pilastro", off=0.015)

    def screen(self, f, side, left, k):
        """One column of the glass screen, 25 cm before the floors."""
        h, v, L = (Z_TOP - Z_SCREEN) / ROWS, 0.3, f.L
        for r in range(ROWS):
            z, top = Z_SCREEN + r * h, ROWS - 1 - r
            if side == "e" and 3 <= left < 6 and 2 <= top < 6:
                part(f, "manifesto", (left - 3) / 3, (left - 2) / 3, (5 - top) / 4, (6 - top) / 4, z, h, v)
            else:
                dots = r % 3 == 1 or (r % 3 == 2 and (left + r) % 4 == 0)
                f.d.picture(VETRO, L / 2, v, z, L, h, "+v", self.A, ("punti_a", "punti_b")[(left + r) % 2] if dots else ("lisci_a", "lisci_b", "lisci_c")[(left * 2 + r) % 3], off=0.0)
            f.d.box(METAL, 0, L, v, v + 0.04, z - 0.02, z + 0.02, FRAME, skip=("-v",))
            for zz in (z + 0.1, z + h - 0.1):                # the point fixings beside the joint
                f.d.box(METAL, -0.13, 0.13, v, v + 0.07, zz - 0.02, zz + 0.02, (188, 196, 196), skip=("-v",))
        f.m.box(METAL, -0.035 if k % 2 else -0.05, 0.035 if k % 2 else 0.05, v, v + (0.05 if k % 2 else 0.11), Z_SCREEN, Z_TOP, FRAME, skip=("-v",))

    def name(self):
        """The name written upwards over the second column from the left."""
        with self.on(COLS[8], COLS[9]) as f:
            f.d.picture("mp_kit_cut", f.L / 2, 0.0, Z_SCREEN + 0.5, 2.45, 12.0, "+v", self.A, "minor_alto", off=0.47)
            f.d.picture("mp_kit_cut", f.L / 2 - 0.75, 0.0, Z_SCREEN + 12.75, 1.05, 1.05, "+v", self.A, "fiore", off=0.47)

    def roof(self):
        edge, inner = shifted(self.LINE, 0.42), shifted(self.LINE, -0.6)
        flat(self.m, METAL, edge + inner[::-1], Z_TOP + 0.12, True, (150, 156, 158))
        for a, b in zip(edge[:-1], edge[1:]):
            with self.on(a, b) as f:
                f.m.face(METAL, (0, 0, Z_TOP - 0.1), (f.L, 0, Z_TOP - 0.1), (f.L, 0, Z_TOP + 0.12), (0, 0, Z_TOP + 0.12), (0, 1, 0), (150, 156, 158))
        for a, b in zip(inner[:-1], inner[1:]):
            with self.on(a, b) as f:
                f.m.face(METAL, (0, 0, 296.4), (f.L, 0, 296.4), (f.L, 0, Z_TOP + 0.12), (0, 0, Z_TOP + 0.12), (0, -1, 0), (150, 156, 158))
        for a, b in facets(shifted(self.LINE, -0.2)[1:], 2.45):       # the railing and the flood lights
            with self.on(a, b) as f:
                f.d.tube(METAL, [f.d.F.W(0, 0, Z_TOP + 0.1), f.d.F.W(0, 0, Z_TOP + 0.95)], 0.025, (196, 200, 200), k=4)
                for z in (0.55, 0.95):
                    f.d.tube(METAL, [f.d.F.W(0, 0, Z_TOP + z), f.d.F.W(f.L, 0, Z_TOP + z)], 0.02, (196, 200, 200), k=4)
        for a, b in list(zip(EAST[:-1], EAST[1:]))[1::4]:
            with self.on(a, b) as f:
                f.d.box(METAL, 0.8, 1.2, -0.1, 0.35, Z_TOP + 0.3, Z_TOP + 0.6, (52, 54, 56))

    def bridge(self):
        """The glass bridge to the house over the street."""
        x0, x1, z0, z1 = 6265.4, 6268.9, 280.0, 283.5
        a0, a1, b0, b1 = (x0, 1613.4), (x1, 1613.65), (x0, 1620.85), (x1, 1621.05)
        for z, up in ((z0, False), (z1, True)):
            flat(self.m, METAL, [a0, a1, b1, b0], z, up, (120, 128, 128))
        for p, q in ((b0, a0), (a1, b1)):                    # west side seen from the west, east side from the east
            with self.on(q, p) as f:
                for i in range(3):
                    f.d.picture(VETRO, f.L * (i + 0.5) / 3, 0.0, z0 + 0.35, f.L / 3 - 0.06, z1 - z0 - 0.65, "+v", self.A, "ponte", off=0.0)
                f.m.box(METAL, 0, f.L, -0.1, 0.05, z0, z0 + 0.35, (150, 158, 158), 2.0)
                f.m.box(METAL, 0, f.L, -0.1, 0.05, z1 - 0.3, z1, (150, 158, 158), 2.0)
                for i in range(4):
                    f.m.box(METAL, f.L * i / 3 - 0.04, f.L * i / 3 + 0.04, -0.06, 0.04, z0 + 0.35, z1 - 0.3, FRAME)
        with self.on((x1, 1616.2), (x1, 1618.6)) as f:       # the hanging sign under it
            f.d.box(METAL, 0, 2.4, -0.2, 0.0, z0 - 0.75, z0 - 0.1, (36, 38, 40))
            f.d.picture("mp_kit_cut", 1.2, 0.0, z0 - 0.7, 2.1, 0.55, "+v", self.A, "minor_bianco", off=0.02)


# ------------------------------------------------------------------ the grey office house
TA, TB, TC, TD = (6336.0, 1612.4), (6336.6, 1608.5), (6304.7, 1606.5), (6303.7, 1625.9)
DARK, SILL, LIGHT, BRONZE = (104, 107, 112), (142, 145, 150), (196, 198, 202), (146, 130, 112)
T_ARC, T_FLOOR, T_H, T_ROWS, T_ROOF = 277.9, 278.5, 3.08, 5, 296.58


class Terravecchia(Open):
    LINE = [TA, TB, TC, TD]
    CUT = [[(6316.0, 1607.0), (6316.45, 1607.0), (6316.5, 1613.0), (6316.0, 1613.0)]]      # the party wall inside the arcade
    ZHI = 296.3
    Z1 = T_ROOF

    def draw(self):
        L_W = 15.7                                           # the arcade ends before the tobacconist
        t = (np.array(TD) - np.array(TC)) / np.hypot(*np.subtract(TD, TC))
        K = tuple(np.array(TC) + t * L_W)
        outer = [TA, TB, TC, K]
        back = shifted(outer, -3.3)
        back = [(TA[0] - 0.4, TA[1] - 0.2), *back[1:]]
        # the corner at the east end is open: the back wall starts where the neighbour does
        back[1] = (TB[0] - 0.9, back[1][1])
        self.ceiling(outer, back, T_ARC, (176, 174, 168))
        self.shops([back[0], back[1]], 273.8, T_ARC, 9, [None], (150, 148, 142), LASTRE)
        self.shops([back[1], back[2]], 273.9, T_ARC, 3.9, ["scuro", "caffe", "caffe", "caffe", "caffe", "ingresso_t", "moda", "moda"], (58, 54, 52))
        self.shops([back[2], back[3]], G, T_ARC, 3.9, ["moda", "moda", "moda", "scuro"], (58, 54, 52))
        self.shops([back[3], K], G, T_ARC, 9, [None], (92, 90, 88))
        # the wall over the hall that the cut took: it closes the floors between the two halves
        for s in (1, -1):
            self.m.quad(STONE, [(6316.2, 1607.3, 296.2), (6316.2, 1616.0, 296.2), (6316.2, 1616.0, 299.2), (6316.2, 1607.3, 299.2)], (s, 0, 0), [(0, 0), (4, 0), (4, 1.5), (0, 1.5)], (170, 168, 164))
        with self.on(TB, TC) as f:
            self.bays(f, 8, 0.0, f.L)
            f.d.picture("mp_kit_cut", f.L * 0.69, -3.2, 277.05, 3.4, 0.62, "+v", self.A, "terravecchia", off=0.05)
            w = f.L / 8
            for i in range(5):                               # the blinds of the bar
                f.awning(w * (i + 0.5), 277.85, w - 0.12, 2.9, (150, 138, 124), 0.85, "vanoni" if i in (0, 3) else None, v=0.5)
            self.letters(f, 8, 0, 1, "TERRAVECCHIA", 1.05)
            self.letters(f, 8, 1, 1, "TEMPORALE STORE", 0.75)
        with self.on(TC, K) as f:
            self.bays(f, 4, 0.0, f.L)
        with self.on(TA, TB) as f:
            self.side(f)
        with self.on(K, TD) as f:
            self.tobacco(f)
        self.attic()

    def bays(self, f, n, u0, u1):
        w = (u1 - u0) / n
        zt = T_FLOOR + T_ROWS * T_H
        f.m.box(METAL, u0 - 0.6, u1 + 0.0, -0.1, 0.62, T_ARC, T_FLOOR - 0.12, DARK, 2.0)
        for i in range(n + 1):
            u = min(max(u0 + i * w, 0.38), f.L - 0.2)
            f.m.box(METAL, u - 0.38, u + 0.38, -0.95, -0.05, 272.4, T_ARC, BRONZE, 2.0)
            u = u0 + i * w                                   # the fin, narrower towards the street
            f.m.box(METAL, u - 0.2, u + 0.2, -0.05, 0.3, T_FLOOR - 0.12, zt, DARK, 2.0)
            f.m.box(METAL, u - 0.12, u + 0.12, 0.3, 0.6, T_FLOOR - 0.12, zt, SILL, 2.0)
        for r in range(T_ROWS):
            z = T_FLOOR + r * T_H
            f.m.box(METAL, u0, u1, 0.0, 0.64, z - 0.12, z + 0.1, SILL, 2.0)
            f.m.face(METAL, (u0, 0.6, z + 0.1), (u1, 0.6, z + 0.1), (u1, 0.06, z + 0.72), (u0, 0.06, z + 0.72), (0, 0.75, 0.65), (156, 159, 164))
            for i in range(n):
                f.d.picture("mp_kit_atlas", u0 + (i + 0.5) * w, 0.0, z + 0.7, w - 0.4, T_H - 0.8, "+v", self.A, ("f_tre", "f_tre_b", "f_tre", "f_tre_c")[(i * 3 + r * 2) % 4], off=0.05)
            f.m.box(METAL, u0, u1, 0.0, 0.3, z + T_H - 0.22, z + T_H - 0.12, DARK, 2.0)
        f.m.box(METAL, u0 - 0.6, u1, -0.05, 0.64, zt - 0.12, zt + 0.12, SILL, 2.0)

    def letters(self, f, n, row, first, text, h):
        """White letters on the panes, one a pane, from the viewer's left."""
        w = f.L / n
        z = T_FLOOR + row * T_H + 0.7 + (T_H - 0.8) * 0.3 + 0.1
        for i, c in enumerate(text):
            if c == " ":
                continue
            j = i + 3 * first
            u = f.L - (j // 3) * w - w / 2 + (1 - j % 3) * (w - 0.4) / 3
            f.d.picture("mp_kit_cut", u, 0.0, z, h * 0.78, h, "+v", self.A, "l_" + c, off=0.09)

    def side(self, f):
        """The narrow end: white panels with two windows a floor over the open corner."""
        L = f.L
        zt = T_FLOOR + T_ROWS * T_H
        holes = [(fc.rect(L * s, T_FLOOR + r * T_H + 0.75, 1.55, 2.05), "f_uno") for r in range(T_ROWS) for s in (0.27, 0.73)]
        f.wall(T_FLOOR - 0.6, zt + 0.12, LIGHT, METAL, holes)
        for r in range(T_ROWS):
            f.d.box(METAL, 0, L, fc.DEPTH, fc.DEPTH + 0.02, T_FLOOR + r * T_H + 0.1, T_FLOOR + r * T_H + 0.13, (120, 122, 126), skip=("-v",))
        f.m.box(LASTRE, 0.0, 0.85, -0.9, 0.3, 272.4, T_ARC, (168, 164, 156), 2.0)
        f.m.box(METAL, 0.0, L + 0.5, 0.0, 0.62, T_ARC, T_FLOOR - 0.1, DARK, 2.0)

    def tobacco(self, f):
        L = f.L
        zt = T_FLOOR + T_ROWS * T_H
        holes = [(fc.rect(L * s, T_FLOOR + r * T_H + 0.6, 1.4, 2.2), "f_uno") for r in range(T_ROWS) for s in (0.28, 0.72)]
        f.wall(272.4, zt + 0.12, LIGHT, METAL, [(fc.rect(L / 2, G + 0.15, L - 0.8, 2.55), "tabacchi"), *holes])
        f.d.box(METAL, 0.3, L - 0.3, fc.DEPTH, fc.DEPTH + 0.12, 277.15, 277.9, (206, 34, 42), skip=("-v",))
        f.sign("tabaccone", L / 2, 277.25, 2.7, 0.52, fc.DEPTH + 0.12)

    def attic(self):
        """The set back glass floor under the wide roof."""
        zt = T_FLOOR + T_ROWS * T_H + 0.1
        # the underside of the wide roof
        self.ceiling(shifted(self.LINE, 1.95), shifted(self.LINE, -1.4), T_ROOF - 0.03, (206, 212, 206))
        inner = shifted(self.LINE, -1.3)
        inner = [(TA[0] - 1.3, TA[1]), *inner[1:-1], tuple(np.array(TD) + (np.array(inner[-1]) - np.array(TD)))]
        self.deck(self.LINE, inner, zt, (150, 150, 148))
        for a, b in facets(inner, 2.6):
            with self.on(a, b) as f:
                f.d.picture(VETRO, f.L / 2, 0.0, zt, f.L, T_ROOF - zt + 0.05, "+v", self.A, "attico", off=0.0)
                f.m.face(METAL, (0, -0.02, zt), (f.L, -0.02, zt), (f.L, -0.02, T_ROOF + 0.05), (0, -0.02, T_ROOF + 0.05), (0, 1, 0), (60, 70, 72))


class Attic(lr.Extra):
    """The set back top of the department store: metal louvres over the shell's windows, the automatic shutters go."""
    ZLO, ZHI = 296.9, 301.5
    LINE = [(6266.6, 1611.5), (6291.9, 1612.9), (6292.1, 1606.3), (6292.1, 1597.7), (6290.4, 1582.7)]
    F = Frame(NW, NE)

    def outline(self):
        return Polygon(np.c_[self.F.uv(np.array([(*p, 0.0) for p in (NW, *EAST, (6282.0, 1576.0), (6256.0, 1590.0))]))])

    def build(self, A, g):
        for a, b in facets(shifted(self.LINE, 0.16), 2.4):
            self.m.F = self.d.F = Frame(tuple(a), tuple(b))
            L = float(np.hypot(*(b - a)))
            self.m.face(METAL, (0, 0, 296.4), (L, 0, 296.4), (L, 0, 300.12), (0, 0, 300.12), (0, 1, 0), (158, 163, 164), 2.0)
            self.d.box(METAL, -0.04, 0.04, 0.0, 0.07, 296.6, 300.12, (128, 133, 135), skip=("-v",))
            for z in np.arange(297.2, 299.9, 0.55):
                self.d.box(METAL, 0.0, L, 0.0, 0.06, z, z + 0.08, (134, 139, 141), skip=("-v",))


FACADES = (Minor, Attic, Terravecchia)


# ------------------------------------------------------------------ pictures
def pane(w, h, top, low, rng, edge=(196, 214, 214)):
    """A sheet of glass: a soft change of tone from the top to the foot, slanting reflections, a pale edge."""
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(h - 1, 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, low)))
    lay = im.copy()
    k = ImageDraw.Draw(lay)
    for _ in range(3):
        x, b = int(rng.integers(-w // 2, w)), int(rng.integers(w // 8, w // 3))
        k.polygon([(x, h), (x + b, h), (x + b + h // 2, 0), (x + h // 2, 0)], fill=tuple(min(255, c + 26) for c in top))
    im = Image.blend(im, lay, 0.55)
    ImageDraw.Draw(im).rectangle([0, 0, w - 1, h - 1], outline=edge)
    return im.convert("RGBA")


def screens(A, rng):
    """The panes of the screen: clear ones, and the ones printed with squares."""
    for k, (a, b) in enumerate((((182, 216, 222), (158, 198, 204)), ((172, 208, 216), (164, 202, 208)), ((192, 222, 226), (162, 200, 206)))):
        im = pane(200, 112, a, b, rng)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 50 + 6 * k, 200, 53 + 6 * k], fill=tuple(int(c * 0.93) for c in b))
        A.put("lisci_" + "abc"[k], im)
    for k in range(2):
        im = pane(200, 112, (160, 200, 206), (146, 188, 194), rng)
        d = ImageDraw.Draw(im)
        for y in range(6, 104, 12):
            for x in range(5, 194, 12):
                d.rectangle([x, y, x + 6, y + 6], fill=(112, 154, 160) if k == 0 or (x // 12 + y // 12) % 5 else (178, 212, 216))
        A.put("punti_" + "ab"[k], im)


def first_floor(A, rng):
    """The clear green glass of the first floor: lamps, a ceiling, figures behind, the green parapet at its foot."""
    for k in range(3):
        w, h = 156, 238
        im = pane(w, h, (70, 110, 98), (104, 156, 132), rng, (128, 172, 156))
        d = ImageDraw.Draw(im)
        d.rectangle([3, 8, w - 4, 26], fill=(92, 122, 108))
        for x in range(14, w, 34):
            d.ellipse([x, 14, x + 9, 21], fill=(255, 246, 210))
        for i in range(5):                                   # rails of clothes, a dummy between them
            x = 16 + i * 31 + int(rng.integers(-4, 4))
            if (i + k) % 3 == 1:
                c = ((214, 206, 188), (52, 60, 72), (150, 78, 66), (224, 224, 214))[int(rng.integers(0, 4))]
                d.ellipse([x - 4, 112, x + 4, 122], fill=(190, 178, 156))
                d.polygon([(x - 9, 125), (x + 9, 125), (x + 6, 153), (x + 8, 170), (x - 8, 170), (x - 6, 153)], fill=c)
                d.line([(x, 170), (x, 192)], fill=(58, 60, 58), width=3)
                continue
            d.line([(x - 12, 138), (x + 12, 138)], fill=(176, 190, 180), width=2)
            for j in range(-11, 12, 4):
                g = int(rng.integers(40, 170))
                d.rectangle([x + j, 140, x + j + 2, 176], fill=(g, int(g * rng.uniform(0.8, 1.1)), int(g * rng.uniform(0.75, 1.05))))
        if k == 1:
            d.rectangle([8, 60, 62, 186], fill=(98, 132, 114))
            d.rectangle([70, 40, 74, 192], fill=(112, 150, 138))
        d.rectangle([2, 192, w - 3, h - 3], fill=(66, 124, 96))
        d.line([(2, 192), (w - 3, 192)], fill=(168, 206, 186), width=3)
        A.put("piano1_" + "abc"[k], im)


def poster(w=640, h=484):
    """The summer poster: a meadow, a far hill, a parasol and a deck chair, the name in the corner."""
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(120 + 70 * t), int(156 + 44 * t), int(168 + 20 * t)))
    d.polygon([(0, 210), (120, 130), (270, 186), (430, 104), (560, 170), (w, 140), (w, h), (0, h)], fill=(74, 110, 104))
    d.polygon([(0, 262), (230, 230), (450, 252), (w, 222), (w, h), (0, h)], fill=(92, 128, 92))
    d.rectangle([0, 326, w, h], fill=(108, 142, 96))
    d.polygon([(150, 392), (330, 392), (430, 262), (408, 254), (312, 370), (150, 370)], fill=(230, 234, 230))       # the deck chair
    for x0, x1 in ((172, 158), (300, 326)):
        d.line([(x0, 392), (x1, 436)], fill=(120, 92, 64), width=9)
    d.line([(478, 130), (478, 440)], fill=(236, 236, 230), width=9)
    for k in range(4):
        d.pieslice([330, 62, 626, 250], 180 + 45 * k, 225 + 45 * k, fill=(214, 226, 226) if k % 2 else (196, 58, 74))
    d.rectangle([520, 396, 572, 436], fill=(196, 58, 74))
    d.text((26, 40), "minor", font=kit.font(kit.INTER_B, 44), fill=(250, 250, 248), anchor="lm")
    d.ellipse([160, 26, 186, 52], fill=(212, 40, 66))
    d.text((26, 456), "ESTATE IN PIAZZA", font=kit.font(kit.INTER_B, 34), fill=(250, 250, 248), anchor="lm")
    return Image.blend(im, Image.new("RGB", (w, h), (170, 206, 210)), 0.24).convert("RGBA")


def triple(w, h, rng, n=3, frame=(232, 234, 236), glass=((70, 128, 122), (34, 66, 52))):
    """The window of a bay: n panes with white frames and a transom."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    d = ImageDraw.Draw(im)
    pw = w / n
    y = int(h * 0.64)
    for i in range(n):
        for y0, y1 in ((6, y - 4), (y + 4, h - 6)):
            x0, x1 = int(i * pw + 7), int((i + 1) * pw - 7)
            g = pane(x1 - x0, y1 - y0, *glass, rng, (40, 60, 56))
            im.paste(g, (x0, y0))
            if rng.random() < 0.3 and y0 == 6:
                d.rectangle([x0 + 1, y0 + 1, x1 - 2, y0 + int((y1 - y0) * rng.uniform(0.2, 0.7))], fill=(170, 194, 188))
    return im


def shop_dark(w, h, rng, kind):
    im = Image.new("RGBA", (w, h), (28, 28, 30, 255))
    d = ImageDraw.Draw(im)
    if kind == "nero":
        d.rectangle([4, 4, w - 5, h - 5], outline=(52, 54, 56), width=2)
        return im
    for y in range(8, h - 6):
        t = 1 - y / h
        d.line([(8, y), (w - 9, y)], fill=(int(46 + 74 * t), int(36 + 50 * t), int(28 + 34 * t)))
    if kind == "bar":                                        # a counter, bottles and lamps
        d.rectangle([8, h * 0.62, w - 9, h - 8], fill=(66, 46, 36))
        for r in (0.26, 0.4):
            d.rectangle([20, h * r + 26, w - 20, h * r + 30], fill=(150, 128, 96))
            for x in range(24, w - 26, 11):
                c = tuple(int(v) for v in rng.integers(60, 220, 3))
                d.rectangle([x, h * r, x + 5, h * r + 26], fill=c)
        for x in range(30, w, 62):
            d.ellipse([x, 18, x + 16, 34], fill=(255, 226, 160))
    if kind == "moda":
        d.rectangle([8, 8, w - 9, h - 8], fill=(196, 178, 142))
        d.rectangle([8, h - 40, w - 9, h - 8], fill=(226, 224, 218))
        for i, c in enumerate(((40, 44, 58), (128, 40, 44), (208, 204, 194), (52, 78, 92))):
            x = int(w * (0.16 + i * 0.22))
            d.ellipse([x - 9, 74, x + 9, 96], fill=(206, 186, 164))
            d.polygon([(x - 22, 102), (x + 22, 102), (x + 15, 168), (x + 17, 176), (x - 17, 176), (x - 15, 168)], fill=c)
            d.rectangle([x - 13, 176, x - 3, h - 42], fill=(54, 60, 84))
            d.rectangle([x + 3, 176, x + 13, h - 42], fill=(54, 60, 84))
        lay = pane(w - 17, h - 16, (90, 110, 112), (60, 72, 74), rng)
        im.paste(Image.blend(im.crop((8, 8, w - 9, h - 8)), lay, 0.22), (8, 8))
    if kind in ("tavoli", "libri"):                          # a bright shop with tables, a warm one with full shelves
        warm = kind == "libri"
        d.rectangle([8, 8, w - 9, h - 8], fill=(178, 150, 112) if warm else (214, 216, 214))
        d.rectangle([8, 8, w - 9, 30], fill=(236, 230, 214))
        for r in range(4 if warm else 2):
            y = 44 + r * (44 if warm else 58)
            for x in range(18, w - 20, 9 if warm else 34):
                c = tuple(int(rng.integers(70, 200) * 0.5 + v) for v in ((60, 40, 26) if warm else (52, 56, 60)))
                d.rectangle([x, y, x + (6 if warm else 24), y + (34 if warm else 40)], fill=c)
            d.rectangle([12, y + 34 if warm else y + 44, w - 13, y + 38 if warm else y + 47], fill=(120, 92, 62) if warm else (160, 164, 164))
        for x in (0.1, 0.56):
            d.rectangle([w * x, h * 0.74, w * (x + 0.34), h * 0.78], fill=(238, 236, 230))
            d.rectangle([w * x + 8, h * 0.78, w * (x + 0.34) - 8, h - 10], fill=(140, 120, 96) if warm else (176, 178, 178))
        lay = pane(w - 17, h - 16, (84, 100, 104), (44, 54, 56), rng)
        im.paste(Image.blend(im.crop((8, 8, w - 9, h - 8)), lay, 0.34), (8, 8))
        d.rectangle([w // 2 - 3, 8, w // 2 + 3, h - 8], fill=(40, 42, 44))
    if kind == "ingresso":
        for x0, x1 in ((0.04, 0.3), (0.7, 0.96)):
            d.rectangle([w * x0, 14, w * x1, h - 8], fill=(150, 52, 50))
            d.rectangle([w * x0 + 10, 60, w * x1 - 10, h * 0.62], fill=(226, 210, 184))
        d.rectangle([w * 0.33, 14, w * 0.67, h - 8], fill=(120, 104, 84))
        for x in np.linspace(0.36, 0.62, 5):
            d.ellipse([w * x, 26, w * x + 9, 35], fill=(255, 244, 214))
        d.line([(w * 0.5, 40), (w * 0.5, h - 8)], fill=(70, 74, 76), width=5)
    return im


def pictures(A, rng):
    screens(A, rng)
    first_floor(A, rng)
    A.put("manifesto", poster())
    T = lr.text
    A.put("vetrina", lr.boutique(300, 330, rng, (92, 88, 82)))
    A.put("vetrina_b", lr.boutique(300, 330, rng, (28, 28, 30)))
    for k in ("bar", "moda", "ingresso", "nero", "libri"):
        A.put(k, shop_dark(300, 260, rng, k))
    A.put("ingresso_t", shop_dark(300, 260, rng, "ingresso"))
    A.put("caffe", shop_dark(300, 260, rng, "bar"))
    A.put("scuro", lr.dark(220, 260, rng))
    im = shop_dark(340, 260, rng, "nero")
    d = ImageDraw.Draw(im)
    d.text((206, 110), "MINORA", font=kit.font(kit.INTER_B, 56), fill=(244, 244, 240), anchor="mm")
    d.text((204, 158), "Ristorante", font=kit.font(kit.INTER_B, 30), fill=(244, 244, 240), anchor="mm")
    for k in range(6):
        x, y = 48 + 14 * np.cos(k * np.pi / 3), 112 + 14 * np.sin(k * np.pi / 3)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(244, 244, 240))
    A.put("minora", im)
    A.put("f_tre", triple(270, 172, rng))
    A.put("f_tre_b", triple(270, 172, rng))
    A.put("f_tre_c", triple(270, 172, rng))
    A.put("f_uno", triple(120, 172, rng, n=1))
    im = pane(170, 172, (96, 150, 146), (60, 104, 98), rng)
    A.put("attico", im)
    im = pane(200, 200, (166, 196, 200), (120, 150, 152), rng)
    ImageDraw.Draw(im).rectangle([0, 120, 200, 126], fill=(200, 210, 208))
    A.put("ponte", im)
    im = pane(70, 230, (128, 178, 164), (104, 152, 138), rng, (176, 208, 198))
    d = ImageDraw.Draw(im)
    d.rectangle([18, 92, 52, 132], fill=(236, 236, 230))
    d.rectangle([22, 96, 48, 122], fill=(120, 124, 126))
    A.put("pilastro", im)
    im = kit.letters("SPUNTINO", 290, 58, (34, 34, 36, 255), (240, 240, 236, 255), kit.INTER_B, 40, spacing=3)
    A.put("spuntino", im.transpose(Image.ROTATE_90))
    im = kit.letters("MINOR", 900, 170, (0, 0, 0, 0), (52, 62, 70, 255), kit.INTER_B, 196, spacing=44)
    A.put("minor_alto", im.transpose(Image.ROTATE_90))
    T(A, "minor", "MINOR", 330, 84, (238, 240, 240), 74, sp=6)
    T(A, "minor_bianco", "MINOR", 330, 84, (238, 240, 240), 74, sp=6)
    im = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(6):
        x, y = 36 + 21 * np.cos(k * np.pi / 3), 36 + 21 * np.sin(k * np.pi / 3)
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=(206, 34, 60, 255))
    A.put("fiore", im)
    T(A, "terravecchia", "TERRAVECCHIA", 420, 76, (240, 240, 238), 52, sp=2)
    T(A, "vanoni", "V A N O N I", 420, 34, (96, 74, 58), 28, kit.SERIF)
    T(A, "tabaccone", "IL TABACCONE", 400, 76, (250, 250, 248), 54)
    im = kit.curtain_cell(330, 250, rng, frame=(70, 72, 74), mull=1, base=(48, 52, 54), sky=30, inside=kit.shop_inside)
    ImageDraw.Draw(im).rectangle([4, 200, 326, 246], fill=(196, 40, 46))
    A.put("tabacchi", im)
    for c in sorted(set("TERRAVECCHIATEMPORALESTORE")):
        A.put("l_" + c, kit.letters(c, 78, 100, (0, 0, 0, 0), (240, 244, 242, 255), kit.INTER_B, 118))


def files(rng):
    """The kit's small textures, slabs of stone and old brick."""
    out = fc.files(rng)
    n = 512                                                  # 2 x 2 m: slabs of 1 x 0.5 m, joint on joint
    yy, xx = np.mgrid[0:n, 0:n]
    s = np.full((n, n), 226.0) + rng.normal(0, 7.0, (n, n))
    s += ((rng.random((4, 2)) - 0.5) * 44)[yy // 128, xx // 256]
    s = np.where((xx % 256 < 3) | (yy % 128 < 3), s * 0.62, s)
    out["lastre"] = Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))
    row = yy // 16                                           # 2 x 2 m: courses of 6 cm, bricks of 25 cm
    x = (xx + (row % 2) * 32) % n
    tone = rng.random((32, 8))[row, x // 64]
    old = rng.random((32, 8))[row, x // 64] < 0.07           # a pale stone here and there
    c = np.stack([150 + 44 * tone, 104 + 36 * tone, 84 + 30 * tone], -1)
    c[old] = (196, 186, 168)
    c[(x % 64 < 4) | (yy % 16 < 3)] = (156, 142, 126)
    out["mattoni"] = Image.fromarray(np.clip(c + rng.normal(0, 8, (n, n, 1)), 0, 255).astype(np.uint8))
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return fc.materials(group, rel) + [
        bng.material(f"mp_{group}_vetro", color_map=t("atlas"), roughness=0.12, metallic=0.15, ground_type="METAL"),
        bng.material(f"mp_{group}_lastre", color_map=t("lastre"), roughness=0.7, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_mattoni", color_map=t("mattoni"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
    ]


class Pile:
    """Takes the pictures of an atlas in any order: they go on it by height, so that its rows leave little empty."""

    def __init__(self):
        self.pics = {}

    def put(self, name, im):
        self.pics[name] = im


def packed(rng, *fill):
    pile = Pile()
    for f in fill:
        f(pile, rng)
    order = sorted(pile.pics, key=lambda k: (-pile.pics[k].size[1], k))
    return lr.atlas(rng, lambda A, _: [A.put(k, pile.pics[k]) for k in order])


def textures():
    rng = np.random.default_rng(1265)
    return files(rng), packed(rng, pictures)


def dante_step(root, report=None):
    if not luoghi.places("lugano"):
        print("piazza_dante: not in this build, nothing done", flush=True)
        return 0
    import piazza_dante_case as case
    part_ = lambda k: report and str(report).replace(".json", f"_{k}.json")
    kit.run_step("piazza_dante", FACADES, textures, root, part_("minor"), origin_z=G, near=60.0, mats=materials)
    case.case_step(root, part_("case"))
    lr.clear_trees(root, case.FACADES)
    return 0


if __name__ == "__main__":
    sys.exit(dante_step(sys.argv[1]))
