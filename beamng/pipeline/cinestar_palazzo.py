"""The Cinestar cinema of Lugano by hand: the old power station of cream plaster and grey stone, its tall west block, the
hall with the arched windows, the lodges, the escape stairs, the red sign (cinestar.py).

Frame F: u along the fronts to the east, v to Via Ciani (north). Heights below are over G, the ground at the foot of the
north front. The north front, the west one and most of the east one are read off photos; the south front, that no photo
shows whole, is the north one mirrored.
"""
import math

import cadenazzo_kit as k
import da_renato as dr
import numpy as np
import stazioni_kit as sk
import trevano_kit as t
from case_kit import INTER_B, font
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, box
from stazioni_kit import PLASTER, arch, pl, rect
from trevano_kit import FLAT_MAT, METAL, lati, rett

F = t.frame(246.0, -227.0, -18.4)
G = 298.95
WEST = rett(-19.05, -5.2, -13.85, 13.95)
EAST = rett(-5.2, 21.6, -12.5, 10.6)
LODGE_N, LODGE_S = rett(21.6, 23.4, 7.0, 10.6), rett(21.6, 23.4, -12.5, -8.9)
CREAM, CREAM_L, STONE, PLINTH = (229, 213, 168), (236, 223, 184), (176, 166, 146), (160, 154, 142)
JOINT = pl((184, 168, 128))
DARK, GALV = (44, 46, 50), (142, 148, 152)
ROOF = (118, 116, 112)
C, CL, ST = pl(CREAM), pl(CREAM_L), pl(STONE)


class Front:
    """A front in the making: openings and stone work are gathered, wall() cuts them all at once."""

    def __init__(self, m, d, A, s, z):
        self.m, self.d, self.A, self.s = m, d, A, s
        self.open = []
        self.low = min(z(*s.uv(x, 0.6)) for x in np.linspace(0.3, s.L - 0.3, 9)) - 1.0

    def cut(self, g, cell):
        self.open.append((self.up(g), cell))

    @staticmethod
    def up(g):
        import shapely
        return shapely.affinity.translate(g, 0, G)

    def box(self, a, b, z0, z1, col, o=0.1, o0=0.0, mat=PLASTER):
        self.s.box(self.m, a, b, G + z0, G + z1, col, o, o0, mat)

    def plate(self, g, col, o=0.1, o0=0.0):
        self.s.plate(self.m, self.up(g), col, o0, o)

    def wall(self, top, plinth, rustic=None, reveal=0.32):
        zones = [(self.low, G + plinth, PLINTH), (G + plinth, G + top, CREAM)]
        self.s.wall(self.m, self.d, self.A, zones, self.open, reveal=reveal, reveal_col=STONE)
        import shapely
        holes = shapely.union_all([g for g, _ in self.open]).buffer(0.3, join_style="mitre") if self.open else Polygon()
        self.box(0, self.s.L, plinth - 0.16, plinth, pl(PLINTH), 0.12) if not self.open else self.ledge(plinth, holes)
        if rustic:
            self.s.joints(self.m, G + plinth, G + rustic, 0.58, JOINT, holes, w=0.07)

    def ledge(self, z, holes):
        self.s.plate(self.m, box(0, G + z - 0.16, self.s.L, G + z).difference(holes), pl(PLINTH), 0, 0.12)

    def pipe(self, x, z0, z1, o=0.2):
        P = lambda zz: self.m.F.W(*self.s.P(x, G + zz, o))
        self.d.tube(METAL, [P(z0), P(z1)], 0.07, DARK, 6)


# ------------------------------------------------------------------ the west block, 18 m
def pilaster_w(f, x):
    f.box(x - 0.55, x + 0.55, 1.75, 5.3, C, 0.1)
    f.box(x - 0.56, x + 0.56, 5.6, 7.0, CL, 0.2)
    f.box(x - 0.5, x + 0.5, 7.0, 7.16, CL, 0.26)
    f.box(x - 0.46, x + 0.46, 7.0, 14.3, C, 0.1)
    f.box(x - 0.36, x + 0.36, 7.3, 14.0, CL, 0.18)
    f.box(x - 0.52, x + 0.52, 14.3, 14.45, CL, 0.24)
    f.box(x - 0.44, x + 0.44, 14.45, 15.0, CL, 0.2)
    f.box(x - 0.58, x + 0.58, 15.0, 15.2, CL, 0.32)
    f.box(x - 0.42, x + 0.42, 15.35, 15.95, CL, 0.14)


def narrow_w(f, x, ground="window"):
    """A narrow bay: what is on the ground floor, two windows with the stone spandrel between, a panel, the top window."""
    if ground == "door":
        f.cut(rect(x, 0.12, 1.24, 2.36), "porta")
        f.cut(arch(x, 2.62, 1.24, 1.5), "lunetta")
        f.box(x - 0.62, x + 0.62, 2.48, 2.62, ST, 0.02, -0.2)
        f.s.archivolt(f.m, x, G + 2.62, 1.24, 1.5, ST, 0.3, 0.1)
    elif ground == "window":
        f.cut(arch(x, 1.85, 1.35, 2.3), "arco_p")
        f.s.archivolt(f.m, x, G + 1.85, 1.35, 2.3, ST, 0.3, 0.1)
        f.box(x - 0.85, x + 0.85, 1.72, 1.85, ST, 0.18)
    f.cut(rect(x, 5.78, 1.12, 2.02), "fin")
    f.cut(rect(x, 8.75, 1.12, 1.95), "fin")
    f.box(x - 0.66, x + 0.66, 7.8, 8.75, ST, 0.06)
    f.plate(arch(x, 7.99, 0.56, 0.56).union(Polygon([(x + 0.28 * math.cos(a), 8.27 + 0.28 * math.sin(a)) for a in np.linspace(0, 6.2, 14)])), CL, 0.1)
    f.box(x - 0.62, x + 0.62, 11.2, 12.4, CL, 0.05)
    f.cut(rect(x, 12.9, 1.12, 1.55), "fin")
    f.box(x - 0.74, x + 0.74, 12.76, 12.9, ST, 0.16)


def big_w(f, x, ground="windows"):
    """A bay of the great arched window."""
    if ground == "portal":
        f.cut(rect(x, 0.12, 1.9, 3.3), "portone")
        f.s.frame(f.m, x, G + 0.12, 1.9, 3.3, ST, 0.32, 0.18, sill=False, pediment="tri")
        f.box(x - 0.55, x + 0.55, 4.55, 4.7, ST, 0.12)
    else:
        for q in (-1.25, 1.25):
            f.cut(rect(x + q, 1.85, 0.82, 2.3), "fin_alta")
        f.box(x - 1.95, x + 1.95, 4.2, 4.65, ST, 0.12)
        for q in (-1.82, -0.68, 0.68, 1.82):
            f.box(x + q - 0.13, x + q + 0.13, 1.75, 4.2, ST, 0.1)
        for a in (-1.35, -0.45, 0.45, 1.35):
            f.box(x + a - 0.3, x + a + 0.3, 4.7, 4.95, CL, 0.12)
        f.box(x - 0.45, x + 0.45, 2.0, 4.05, CL, 0.05)
    f.cut(arch(x, 5.62, 2.62, 5.6), "arcone")
    f.box(x - 1.31, x + 1.31, 7.8, 8.75, ST, -0.1, -0.31)
    for a in (-0.87, 0.0, 0.87):
        f.plate(Polygon([(x + a + 0.3 * math.cos(b), 8.27 + 0.3 * math.sin(b)) for b in np.linspace(0, 6.2, 14)]), CL, -0.05, -0.1)
    for a in (-0.44, 0.44):
        f.box(x + a - 0.09, x + a + 0.09, 5.62, 9.6, ST, -0.1, -0.31)
    f.box(x - 1.31, x + 1.31, 9.5, 9.66, ST, -0.1, -0.31)
    for q in (-1, 1):
        f.box(*sorted((x + q * 1.31, x + q * 1.6)), 5.62, 9.5, ST, 0.08)
        f.box(*sorted((x + q * 1.28, x + q * 2.0)), 9.5, 9.86, ST, 0.26)
        f.box(*sorted((x + q * 1.36, x + q * 1.86)), 9.12, 9.5, ST, 0.18)
    f.s.archivolt(f.m, x, G + 5.62, 2.62, 5.6, ST, 0.58, 0.14)
    f.box(x - 0.24, x + 0.24, 11.2, 12.2, ST, 0.36)
    for a in (-1.16, 0.0, 1.16):
        f.cut(rect(x + a, 12.85, 0.74, 1.75), "fin")
    for a in (-1.75, -0.58, 0.58, 1.75):
        f.box(x + a - 0.15, x + a + 0.15, 12.85, 14.6, ST, 0.1)
    f.box(x - 2.0, x + 2.0, 12.68, 12.85, ST, 0.2)
    f.box(x - 1.95, x + 1.95, 14.6, 14.8, ST, 0.14)


def west(m, d, A, z):
    S = lati(WEST)
    L = S["N"].L
    for n, door in (("N", 2.2), ("S", L - 2.2)):
        f = Front(m, d, A, S[n], z)
        narrow_w(f, door, "door")
        narrow_w(f, L - door)
        big_w(f, L / 2)
        for x in (0.62, 3.75, L - 3.75, L - 0.62):
            pilaster_w(f, x)
        f.wall(16.0, 1.75, 5.3)
        for x in (4.42, L - 4.42):
            f.pipe(x, 0.2, 17.0, 0.24)
    f = Front(m, d, A, S["W"], z)
    L = f.s.L
    for x in (2.2, L - 2.2):
        narrow_w(f, x)
    for x, what in ((7.0, "windows"), (L / 2, "portal"), (L - 7.0, "windows")):
        big_w(f, x, what)
    for x in (0.62, 3.75, 10.45, L - 10.45, L - 3.75, L - 0.62):
        pilaster_w(f, x)
    f.wall(16.0, 1.75, 5.3)
    for x in (4.42, L - 4.42):
        f.pipe(x, 0.2, 17.0, 0.24)
    f = Front(m, d, A, S["E"], z)                          # over the roof of the hall, and its two ends beside it
    for x in np.arange(4.5, L - 3, 4.7):
        f.box(x - 1.3, x + 1.3, 16.9 - 4.0, 14.6, CL, 0.05)
    f.wall(16.0, 1.75)
    sk.moulding(m, WEST, [(0, G + 5.28), (0.14, G + 5.3), (0.22, G + 5.42), (0.22, G + 5.58), (0, G + 5.64)], CL)
    sk.moulding(m, WEST, [(0, G + 15.98), (0.12, G + 16.0), (0.12, G + 16.35), (0.22, G + 16.42), (0.3, G + 16.75), (0.55, G + 17.25), (0.95, G + 17.6), (0.98, G + 17.8)], CL)
    eaves(m, WEST, 17.8, 18.0, 1.08, 18.3)
    t.tetto(m, WEST + 0, G + 18.42, ROOF, 0.4, CREAM, PLASTER, (120, 118, 114))
    crown(m, d, WEST, 18.05, {"N": (0.62, 3.75, 10.1, 13.23), "S": (0.62, 3.75, 10.1, 13.23), "W": (0.62, 3.75, 10.45, 17.35, 24.05, 27.18),
                              "E": (0.62, 27.18)})
    for u, v in ((-15.4, 9.6), (-12.2, 9.2), (-16.6, 3.0), (-16.2, -3.0), (-9.2, 11.4), (-16.3, -9.8), (-9.0, -11.9)):
        t.lucernario(m, u, v, G + 18.42, 1.5, 1.3)


def eaves(m, P, z0, z1, over, zr, closed=True):
    """The dark gutter board and the sheet metal behind it, up to the parapet."""
    sk.moulding(m, P, [(over - 0.1, G + z0), (over, G + z0), (over, G + z1), (over - 0.12, G + z1), (0, G + zr)], DARK, closed, METAL)


def block(m, s, x, z, h=1.35, w=0.78):
    """The square stone stumps along the eaves, over the pilasters."""
    s.box(m, x - w / 2, x + w / 2, G + z, G + z + h - 0.3, C, 0.62, -0.16)
    s.box(m, x - w / 2 - 0.1, x + w / 2 + 0.1, G + z + h - 0.3, G + z + h - 0.12, ST, 0.72, -0.26)
    s.box(m, x - w / 2 - 0.02, x + w / 2 + 0.02, G + z + h - 0.12, G + z + h, ST, 0.64, -0.18)
    s.box(m, x - w / 2 - 0.06, x + w / 2 + 0.06, G + z, G + z + 0.14, ST, 0.68, -0.2)


def crown(m, d, P, z, where):
    for n, xs in where.items():
        s = lati(P)[n]
        for x in xs:
            block(m, s, x, z)
        for a, b in zip(xs[:-1], xs[1:]):                  # the thin rail between them
            for h in (0.42, 0.72):
                s.box(d, a + 0.4, b - 0.4, G + z + h, G + z + h + 0.035, DARK, 0.6, 0.565, METAL)
            for x in np.linspace(a, b, max(2, int((b - a) / 1.7)) + 1)[1:-1]:
                s.box(d, x - 0.02, x + 0.02, G + z, G + z + 0.75, DARK, 0.6, 0.56, METAL)


# ------------------------------------------------------------------ the hall, 15 m
def pilaster_e(f, x, w=1.0):
    f.s.rustic(f.m, x - w / 2 - 0.08, x + w / 2 + 0.08, G + 1.95, G + 5.4, C, 0.16, 0.58)
    f.box(x - w / 2 - 0.1, x + w / 2 + 0.1, 5.4, 5.62, CL, 0.24)
    f.box(x - w / 2, x + w / 2, 5.62, 12.0, C, 0.12)
    f.box(x - w / 2 + 0.14, x + w / 2 - 0.14, 6.0, 11.7, CL, 0.17)
    f.box(x - w / 2 - 0.08, x + w / 2 + 0.08, 12.0, 12.16, CL, 0.24)
    f.box(x - w / 2, x + w / 2, 12.16, 12.55, CL, 0.2)
    f.box(x - w / 2 - 0.14, x + w / 2 + 0.14, 12.55, 12.74, CL, 0.32)


def pair_e(f, x):
    for a in (-0.62, 0.62):
        f.cut(rect(x + a, 9.95, 0.84, 1.95), "fin")
    for a in (-1.2, 0.0, 1.2):
        f.box(x + a - 0.16, x + a + 0.16, 9.95, 11.9, ST, 0.1)
    f.box(x - 1.5, x + 1.5, 9.78, 9.95, ST, 0.2)
    f.box(x - 1.45, x + 1.45, 11.9, 12.1, ST, 0.14)


def arch_e(f, x, w=2.7, z0=2.1, h=5.2, cell="arco_g", key=0.95, ring=0.5):
    f.cut(arch(x, z0, w, h), cell)
    zi = z0 + h - w / 2
    f.s.archivolt(f.m, x, G + z0, w, h, ST, ring, 0.14)
    f.box(x - 0.22, x + 0.22, z0 + h, z0 + h + key, ST, 0.32)
    for q in (-1, 1):
        f.box(*sorted((x + q * w / 2, x + q * (w / 2 + ring + 0.12))), zi - 0.3, zi, ST, 0.24)
    if z0 > 1:
        f.box(x - w / 2 - 0.2, x + w / 2 + 0.2, z0 - 0.14, z0, ST, 0.18)


def hall(m, d, A, z):
    S = lati(EAST)
    n_axes = [3.6 + 5.05 * i for i in range(5)]
    mid = [1.07] + [a + 2.525 for a in n_axes[:-1]] + [26.2]
    for n in "NS":
        f = Front(m, d, A, S[n], z)
        L = f.s.L
        at = (lambda x: x) if n == "N" else (lambda x: L - x)
        for i, x in enumerate(n_axes):
            arch_e(f, at(x), cell="arco_porta" if i == 0 else "arco_g")
            pair_e(f, at(x))
        for x in mid:
            pilaster_e(f, at(x), 0.9 if x in (mid[0], mid[-1]) else 1.0)
        f.wall(13.0, 1.9, 5.4)
        for x in (0.3, 8.65 + 2.525 + 0.75):
            f.pipe(at(x), 0.2, 14.0, 0.24)
        stairs(m, d, S[n], n == "S", z)
    f = Front(m, d, A, S["E"], z)
    L = f.s.L
    arch_e(f, L / 2, 3.0, 0.1, 9.1, "arcone_porta", 0.9, 0.56)
    f.s.frame(f.m, L / 2, G + 0.1, 2.0, 3.9, ST, 0.36, 0.12, sill=False, pediment="tri")
    for x in (3.9 + 1.3, L - 3.9 - 1.3):
        arch_e(f, x, 1.9, 2.1, 5.4)
        pair_e(f, x)
    for x in (0.62, 8.35, L - 8.35, L - 0.62):
        pilaster_e(f, x)
    f.wall(13.0, 1.9, 5.4)
    cartello(m, d, A, f.s, L / 2, 9.95)
    P = np.array([(-5.2, -12.5), (21.6, -12.5), (21.6, 10.6), (-5.2, 10.6)])
    sk.moulding(m, P, [(0, G + 12.95), (0.12, G + 13.0), (0.12, G + 13.45), (0.22, G + 13.5), (0.3, G + 13.85), (0.5, G + 14.3), (0.8, G + 14.62), (0.84, G + 14.8)], CL, closed=False)
    eaves(m, P, 14.8, 15.0, 0.92, 15.35, closed=False)
    t.m_flat(m, FLAT_MAT, Polygon(EAST), G + 15.35, t.tint((112, 110, 106), t.FLAT_MEAN), 4.0)
    crown(m, d, EAST, 15.05, {"N": (mid[0], *mid[1:-1]), "S": tuple(sorted(26.8 - x for x in mid[:-1])), "E": (0.9, 8.35, L - 8.35, L - 0.9)})
    up = rett(-5.2, 19.6, -10.5, 8.6)                     # the raised roof with the machines
    m.ring(METAL, up, G + 15.3, G + 16.5, (78, 80, 82))
    t.m_flat(m, FLAT_MAT, Polygon(up), G + 16.5, t.tint((126, 124, 118), t.FLAT_MEAN), 4.0)
    insegna(m, d, A, S["N"])


def machines(m, d, A, z):
    grey, pale = (188, 184, 174), (206, 208, 206)
    for u0, u1, v0, v1, z0, z1, c in (
            (-17.5, -6.4, -7.6, 6.6, 18.4, 19.5, grey), (-15.0, -8.5, -4.6, 5.0, 19.5, 20.1, (170, 166, 156)), (-12.0, -8.0, -9.5, -6.5, 18.4, 21.2, pale),
            (-6.4, 9.0, 3.6, 7.0, 16.5, 19.2, grey), (-6.4, 9.0, -8.0, -4.6, 16.5, 19.2, grey), (5.6, 9.0, -4.6, 3.6, 16.5, 19.2, grey),
            (-3.4, 3.6, -2.4, 1.6, 16.5, 18.6, (148, 146, 140)),
            (10.0, 16.0, 3.5, 6.5, 17.0, 18.4, pale), (10.0, 16.0, -2.5, 0.4, 17.0, 18.4, pale), (10.0, 16.0, -8.5, -5.5, 17.0, 18.4, pale)):
        m.box(METAL, u0, u1, v0, v1, G + z0, G + z1, c)
        for u in np.arange(u0 + 1.5, u1 - 0.5, 1.5):       # the seams of the sheet metal
            for v, q in ((v0, -1), (v1, 1)):
                m.box(METAL, u - 0.03, u + 0.03, *sorted((v, v + q * 0.04)), G + z0, G + z1, tuple(int(x * 0.86) for x in c), skip=("-z",))
    for v in (5.0, -1.0, -7.0):
        for u in (10.3, 12.9, 15.5):
            m.box(METAL, u, u + 0.2, v - 1.3, v + 1.3, G + 16.5, G + 17.0, DARK, skip=("-z", "+z"))
    for u, v in ((18.0, -2.0), (17.6, -8.6)):
        t.sfiato(m, u, v, G + 16.5, 0.45, 0.8)


def lodge(P):
    def draw(m, d, A, z):
        for n, s in lati(P).items():
            if n == "W":
                continue
            f = Front(m, d, A, s, z)
            f.cut(rect(s.L / 2, 2.6, min(1.0, s.L * 0.5), 1.9), "griglia")
            f.box(s.L / 2 - 0.75, s.L / 2 + 0.75, 2.44, 2.6, ST, 0.14)
            f.wall(5.4, 1.75, 5.0, 0.12)
        sk.cornice(m, P, G + 5.4, G + 6.1, 0.34, CL)
        t.m_flat(m, METAL, Polygon(P).buffer(0.3, join_style="mitre"), G + 6.12, (120, 118, 114))
    return draw


# ------------------------------------------------------------------ the escape stairs
def stairs(m, d, s, mirror, z):
    """Galvanised stairs before the two eastern arches: two lanes of flights, landings at both ends, the door in the first arch."""
    x = (lambda a: s.L - a) if mirror else (lambda a: a)

    def bx(mm, a, b, z0, z1, o0, o1, col=GALV):
        p, q = sorted((x(a), x(b)))
        s.box(mm, p, q, z0, z1, col, o1, o0, METAL)
    g = z(*s.uv(x(6.0), 1.8))
    lands = [(2.2, 4.4, G + 5.6, 0.0, 3.4), (7.4, 9.6, G + 4.2, 0.4, 3.4), (2.2, 4.4, G + 2.9, 0.4, 3.4), (7.4, 9.6, G + 1.6, 0.4, 3.4)]
    for a, b, h, o0, o1 in lands:
        bx(m, a, b, h - 0.08, h, o0, o1, (128, 134, 138))
        bx(m, a, b, h - 0.24, h - 0.08, o1 - 0.08, o1)
        ends = [(b if a > 5 else a)]
        for q in ends:
            rail_o(d, s, x(q), 0.45, o1, h)
        rail_s(d, s, x(a), x(b), o1 - 0.04, h, h)
    lane = ((2.0, 3.3), (0.5, 1.8))
    fl = [(4.4, 7.4, G + 5.6, G + 4.2), (7.4, 4.4, G + 4.2, G + 2.9), (4.4, 7.4, G + 2.9, G + 1.6), (7.4, 3.6, G + 1.6, g + 0.05)]
    for i, (a, b, za, zb) in enumerate(fl):
        o0, o1 = lane[i % 2]
        n = max(4, int(round((za - zb) / 0.175)))
        for j in range(1, n):
            u, h = a + (b - a) * (j - 0.5) / n, za - (za - zb) * j / n
            w = abs(b - a) / n * 0.55
            bx(d, u - w, u + w, h - 0.05, h, o0, o1, (128, 134, 138))
        for o in (o0, o1):                                 # the stringers, and the slope a car or the camera meets
            W = m.F.W
            P = [W(*s.P(x(a), za - 0.26, o)), W(*s.P(x(b), zb - 0.26, o)), W(*s.P(x(b), zb + 0.02, o)), W(*s.P(x(a), za + 0.02, o))]
            nn = np.cross(P[1] - P[0], P[2] - P[0])
            for q in (1, -1):
                m.quad(METAL, P, q * nn, [(0, 0)] * 4, GALV)
            rail_s(d, s, x(a), x(b), o, za, zb)
    for a in (2.25, 4.35, 7.45, 9.55):
        for o in (0.5, 3.35):
            top = 5.55 if a < 5 else 4.15
            bx(m, a - 0.07, a + 0.07, g - 0.3, G + top, o - 0.07, o + 0.07)


def rail_s(d, s, a, b, o, za, zb):
    """A railing along the front from a to b, its foot from za to zb; o_ rail_o(): one that stands out of it."""
    _rail(d, s, (a, o), (b, o), za, zb)


def rail_o(d, s, a, o0, o1, z):
    _rail(d, s, (a, o0), (a, o1), z, z)


def _rail(d, s, p, q, za, zb):
    W = d.F.W
    n = max(1, int(round(math.hypot(q[0] - p[0], q[1] - p[1]) / 1.1)))
    at = lambda f, h: W(*s.P(p[0] + (q[0] - p[0]) * f, za + (zb - za) * f + h, p[1] + (q[1] - p[1]) * f))
    for i in range(n + 1):
        d.tube(METAL, [at(i / n, 0), at(i / n, 1.05)], 0.022, GALV, 4)
    for h, r in ((1.05, 0.03), (0.8, 0.012), (0.6, 0.012), (0.4, 0.012), (0.2, 0.012)):
        d.tube(METAL, [at(0, h), at(1, h)], r, GALV, 4)


# ------------------------------------------------------------------ the signs
def letters(d, A, s, cell, geom, o, col=(120, 14, 44)):
    """Cut-out letters with a body: three darker layers behind the front."""
    for i in range(3):
        s.fill(d, A, cell, geom, o - 0.16 + 0.05 * i, sk.CUT, col)
    s.fill(d, A, cell, geom, o, sk.CUT)


def insegna(m, d, A, s):
    """The red writing across the pilasters of the north front (a parody of the name) and its grey tail."""
    x0, w, h = 4.35, 8.6, 2.8
    letters(d, A, s, "scritta", box(x0, G + 8.45, x0 + w, G + 8.45 + h), 0.55)
    letters(d, A, s, "coda", box(x0 + 6.2, G + 7.75, x0 + 8.6, G + 8.6), 0.5, (90, 92, 96))
    for x in np.linspace(x0 + 0.9, x0 + w - 0.9, 5):
        s.box(d, x - 0.03, x + 0.03, G + 9.2, G + 10.2, DARK, 0.38, 0.0, METAL)


def cartello(m, d, A, s, x, z0):
    s.box(m, x - 2.3, x + 2.3, G + z0, G + z0 + 1.9, (34, 34, 40), 0.42, 0.2, METAL)
    s.fill(d, A, "cartello", box(x - 2.24, G + z0 + 0.06, x + 2.24, G + z0 + 1.84), 0.435)


def roof_sign(m, d, A, z):
    s = lati(WEST)["W"]
    a = box(s.L / 2 - 3.2, G + 18.75, s.L / 2 + 3.2, G + 20.8)
    b = sk.Side(s.b, s.a)
    letters(d, A, s, "scritta", a, 0.25)
    b.fill(d, A, "scritta_r", box(b.L / 2 - 3.2, G + 18.75, b.L / 2 + 3.2, G + 20.8), -0.05, sk.CUT, (120, 14, 44))
    for x in (-2.4, -0.8, 0.8, 2.4):
        s.box(m, s.L / 2 + x - 0.04, s.L / 2 + x + 0.04, G + 18.3, G + 20.0, DARK, 0.06, -0.02, METAL)
    for h in (19.1, 19.9):
        s.box(m, s.L / 2 - 2.6, s.L / 2 + 2.6, G + h, G + h + 0.06, DARK, 0.08, 0.02, METAL)


# ------------------------------------------------------------------ pictures
def curve(P, n=14):
    """A Catmull-Rom line through the points."""
    P = np.array([P[0], *P, P[-1]], float)
    out = []
    for a, b, c, e in zip(P[:-3], P[1:-2], P[2:-1], P[3:]):
        for q in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * q + (2 * a - 5 * b + 4 * c - e) * q ** 2 + (3 * b - a - 3 * c + e) * q ** 3))
    return np.array([*out, P[-2]])


STROKES = [                                               # the writing "CineStur" by hand: (x, y) up, width of the pen
    ([(1.62, 1.55), (1.45, 1.85), (1.05, 1.88), (0.55, 1.45), (0.3, 0.8), (0.45, 0.25), (0.95, 0.1), (1.6, 0.4)], 0.2),
    ([(1.6, 0.4), (1.85, 0.75), (1.95, 0.95), (1.88, 0.45), (2.0, 0.22), (2.25, 0.4)], 0.17),
    ([(2.25, 0.4), (2.45, 0.9), (2.42, 0.25)], 0.17),
    ([(2.42, 0.25), (2.6, 0.75), (2.85, 0.95), (2.95, 0.8), (2.88, 0.4), (3.0, 0.22), (3.2, 0.35)], 0.17),
    ([(3.2, 0.35), (3.55, 0.6), (3.72, 0.85), (3.55, 0.98), (3.35, 0.75), (3.35, 0.4), (3.6, 0.2), (3.95, 0.35), (4.2, 0.6)], 0.17),
    ([(5.6, 1.7), (5.35, 1.98), (4.95, 1.95), (4.72, 1.6), (4.9, 1.25), (5.25, 1.0), (5.38, 0.65), (5.15, 0.25), (4.7, 0.15), (4.35, 0.42)], 0.23),
    ([(6.15, 1.75), (6.0, 1.1), (5.95, 0.5), (6.1, 0.22), (6.35, 0.35)], 0.18),
    ([(5.55, 1.18), (6.0, 1.25), (6.6, 1.36)], 0.13),
    ([(6.35, 0.35), (6.5, 0.7), (6.55, 0.95), (6.5, 0.45), (6.65, 0.22), (6.9, 0.32), (7.08, 0.65), (7.15, 0.98)], 0.17),
    ([(7.15, 0.98), (7.08, 0.45), (7.2, 0.22), (7.42, 0.4)], 0.17),
    ([(7.42, 0.4), (7.58, 0.95), (7.52, 0.22)], 0.17),
    ([(7.52, 0.3), (7.65, 0.72), (7.85, 0.95), (8.1, 0.92)], 0.17),
]
STAR = (2.12, 1.55)


def scritta(w=900, h=293, red=(206, 22, 66), white=(245, 244, 240)):
    """The writing with its star on nothing, rising to the right."""
    k_, S = 2, w * 2 / 8.7
    im = Image.new("RGBA", (w * k_, h * k_), red + (0,))
    d = ImageDraw.Draw(im)
    P = lambda p: (0.12 * S + p[0] * S, h * k_ - (0.1 + p[1] + 0.055 * p[0]) * S)
    for pts, b in STROKES:
        L = [P(p) for p in curve(pts)]
        r = b * S / 2
        for a, c in zip(L[:-1], L[1:]):
            for q in np.linspace(0, 1, max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 3))):
                x, y = a[0] + (c[0] - a[0]) * q, a[1] + (c[1] - a[1]) * q
                d.ellipse([x - r, y - r, x + r, y + r], fill=red + (255,))
    for R, c in ((0.36, red), (0.27, white)):
        d.polygon([P((STAR[0] + R * (1 if i % 2 == 0 else 0.45) * math.sin(i * math.pi / 5 + 0.2), STAR[1] + R * (1 if i % 2 == 0 else 0.45) * math.cos(i * math.pi / 5 + 0.2)))
                   for i in range(10)], fill=c + (255,))
    return im.resize((w, h), Image.LANCZOS)


def coda(w=260, h=92):
    im = Image.new("RGBA", (w, h), (214, 216, 218, 0))
    ImageDraw.Draw(im).text((w / 2 - 6, h / 2), "4DZ", fill=(214, 216, 218, 255), font=font(INTER_B, 84), anchor="mm")
    return im.transform((w, h), Image.AFFINE, (1, 0.18, -8, 0, 1, 0), Image.BILINEAR)


def vetri(w, h, rng, xs, ys, bar=5, frame=(38, 42, 46), base=(44, 56, 70)):
    """Dark blue glass in a grid of thin steel bars (fractions xs, ys)."""
    im = t.telaio(w, h, rng, 1, (), frame, bar + 3, base=base, sky=44)
    d = ImageDraw.Draw(im)
    for x in xs:
        d.line([(w * x, 0), (w * x, h)], fill=frame, width=bar)
    for y in ys:
        d.line([(0, h * y), (w, h * y)], fill=frame, width=bar)
    return im


def porta(w, h, col, panels=2):
    im = Image.new("RGB", (w, h), col)
    d = ImageDraw.Draw(im)
    dk, li = tuple(int(c * 0.6) for c in col), tuple(min(255, int(c * 1.3)) for c in col)
    for i in range(2):
        for j in range(panels):
            x0, x1 = w * i / 2 + w * 0.06, w * (i + 1) / 2 - w * 0.06
            y0, y1 = h * j / panels + h * 0.03, h * (j + 1) / panels - h * 0.03
            d.rectangle([x0, y0, x1, y1], outline=dk, width=4)
            d.line([(x0 + 4, y1 - 5), (x1 - 4, y1 - 5)], fill=li, width=2)
    d.line([(w // 2, 0), (w // 2, h)], fill=dk, width=4)
    return im.convert("RGBA")


def textures():
    rng = np.random.default_rng(1905)
    A = dr.Atlas()
    f = lambda n: [i / n for i in range(1, n)]
    s = scritta()
    A.put("scritta", s)
    A.put("scritta_r", s.transpose(Image.FLIP_LEFT_RIGHT).resize((450, 146)))
    A.put("coda", coda())
    A.put("arco_g", vetri(260, 500, rng, f(6), f(12), 4))
    im = vetri(260, 500, rng, f(6), f(12), 4)
    im.paste(porta(110, 150, (78, 82, 84)), (75, 200))     # the door onto the stairs, at their upper landing
    A.put("arco_porta", im)
    im = vetri(300, 640, rng, (1 / 3, 2 / 3), (0.13, 0.31, 0.7, 0.85), 5)
    A.put("arcone", im)
    im = vetri(240, 720, rng, f(6), f(16), 4)
    im.paste(porta(200, 300, (64, 50, 40), 3), (20, 420))
    A.put("arcone_porta", im)
    A.put("fin", vetri(120, 200, rng, (0.5,), (1 / 3, 2 / 3), 4))
    A.put("fin_alta", vetri(100, 260, rng, (0.5,), f(4), 4))
    A.put("arco_p", vetri(150, 250, rng, f(3), f(5), 4))
    A.put("lunetta", vetri(140, 170, rng, f(3), f(3), 4))
    A.put("porta", porta(140, 260, (70, 66, 60), 3))
    A.put("portone", porta(190, 330, (62, 48, 38), 3))
    A.put("griglia", sk.louvre(110, 200, (104, 106, 104), 10))
    c = Image.new("RGBA", (450, 180), (28, 28, 34, 255))
    b = scritta(400, 130, (228, 30, 76))
    c.alpha_composite(b, (12, 10))
    c.alpha_composite(coda(120, 42), (312, 128)) if False else ImageDraw.Draw(c).text((372, 154), "4DZ", fill=(220, 222, 224, 255), font=font(INTER_B, 34), anchor="mm")
    A.put("cartello", c)
    return t.files_of(A, rng), A


BUILDINGS = [
    t.edificio("Ovest", F, [WEST], 290.0, 325.0, west, cut=1.6),
    t.edificio("Sala", F, [EAST], 290.0, 325.0, hall, cut=1.6),
    t.edificio("LoggiaN", F, [LODGE_N], 290.0, 325.0, lodge(LODGE_N), cut=1.0),
    t.edificio("LoggiaS", F, [LODGE_S], 290.0, 325.0, lodge(LODGE_S), cut=1.0),
    t.edificio("Macchine", F, [rett(-17, 16, -9, 7)], 290.0, 325.0, machines),
    t.edificio("Tetto", F, [rett(-19.0, -18.0, -3, 3)], 290.0, 325.0, roof_sign),
]
GROUND_PARTS = []
__all__ = ["BUILDINGS", "EAST", "F", "G", "GROUND_PARTS", "ImageFilter", "WEST", "k", "textures"]
