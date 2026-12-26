"""The cathedral of San Lorenzo at Lugano by hand from free photos (2026-12-26, michi's list of 15 places: "vai tutti 5
alla volta"): the renaissance front of pale stone with its three portals and the round window, the bell tower with the
clock, the belfry, the drum and the green dome, the long wall to the south. The nave, its roofs and the white chapel are
the level's. Photos: docs/lugano_foto.md; every texture is drawn here.

Part of the finishing step "via_nassa" (via_nassa.py); a no-op outside the zone of Lugano.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from PIL import Image, ImageDraw
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import piazza_dante as pd
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, PLASTER, STONE, arch, rect

METAL, MARMO, PIETRA = "mp_kit_metal", "mp_kit_marmo", "mp_kit_pietra"
G = 303.5                                                    # the ground before the front
PALE, TRIM, SLATE = (232, 231, 225), (228, 225, 216), (96, 100, 106)


def disc(u, z, r, k=8):
    return Point(u, z).buffer(r, quad_segs=k)


def tondo(f, u, z, r, col, v=DEPTH, bust=True):
    """A round medallion: a ring, and a head with shoulders looking out of it."""
    d, W, rng = f.d, f.d.F.W, np.random.default_rng(3)
    f.relief(disc(u, z, r, 5).difference(disc(u, z, r * 0.74, 5)), v, v + 0.12, col)
    if bust:
        d.blob(STONE, W(u, v + 0.08, z + r * 0.2), (r * 0.26, 0.17, r * 0.32), col, rng, k=6)
        d.blob(STONE, W(u, v + 0.05, z - r * 0.38), (r * 0.5, 0.13, r * 0.28), col, rng, k=6)


# ------------------------------------------------------------------ the front
def front(f):
    """Two orders of pilasters in three bays. The viewer's left is the south."""
    L, W, d = f.L, f.d.F.W, f.d
    c = L / 2
    z1, z2, z3, top = G + 0.55, G + 8.7, G + 9.85, f.z1      # the plinth, the entablature between the orders, its top
    P = [f.x(s) for s in (0.045, 0.335, 0.665, 0.955)]
    door = arch(c, G + 0.62, 2.0, 4.1, 13)
    side = [rect(f.x(s), G + 0.62, 1.5, 3.1) for s in (0.19, 0.81)]
    rose = disc(c, G + 12.75, 1.55, 9)
    holes = [(door, None), *[(h, None) for h in side], (rose, None)]
    f.wall(f.z0, top, PALE, MARMO, holes)
    f.pane(door, "portone")
    for h in side:
        f.pane(h, "portoncino")
    f.pane(rose, "rosone")
    for u, s in ((0.0, -1), (L, 1)):                         # the ends of the wall, thicker than the new face
        f.m.face(MARMO, (u + s * 0.04, -1.25, f.z0), (u + s * 0.04, DEPTH, f.z0), (u + s * 0.04, DEPTH, top), (u + s * 0.04, -1.25, top), (s, 0, 0), PALE, 2.0)
    d.box(STONE, -0.1, L + 0.1, DEPTH, DEPTH + 0.22, f.z0, z1, TRIM, 2.0, skip=("-v",))
    for u in P:                                              # the lower order
        d.box(STONE, u - 0.78, u + 0.78, DEPTH, DEPTH + 0.42, z1, z1 + 0.25, TRIM, 2.0, skip=("-v",))
        sunk(f, u, z1 + 0.25, G + 4.6, 1.34, 0.26)
        d.box(STONE, u - 0.74, u + 0.74, DEPTH, DEPTH + 0.4, G + 4.6, G + 4.82, TRIM, 2.0, skip=("-v",))
        sunk(f, u, G + 4.82, z2 - 0.55, 1.34, 0.26, shell=True)
        trophy(f, u, G + 5.35)
        for k, (a, g) in enumerate(((0.55, 0.0), (0.36, 0.08), (0.17, 0.17))):
            d.box(STONE, u - 0.67 - g, u + 0.67 + g, DEPTH, DEPTH + 0.28 + g, z2 - a, z2 - a + 0.19, TRIM, 2.0, skip=("-v",))
    # the entablature: architrave, a frieze with heads in rings, the cornice; it steps forward over the pilasters
    f.band(z2, 0.28, 0.12, TRIM, 0.0, L)
    f.band(z2 + 0.28, 0.5, 0.05, PALE, 0.0, L, mat=MARMO)
    f.band(z2 + 0.78, 0.14, 0.26, TRIM, 0.0, L)
    f.band(z2 + 0.92, 0.23, 0.46, TRIM, None, None)
    for u in P:
        d.box(STONE, u - 0.74, u + 0.74, DEPTH, DEPTH + 0.36, z2, z2 + 0.78, TRIM, 2.0, skip=("-v",))
        d.box(STONE, u - 0.95, u + 0.95, DEPTH, DEPTH + 0.7, z2 + 0.78, z3, TRIM, 2.0, skip=("-v",))
    for a, b in zip(sorted(P)[:-1], sorted(P)[1:]):
        for q in (0.2, 0.4, 0.6, 0.8):
            tondo(f, a + (b - a) * q, z2 + 0.53, 0.23, TRIM, DEPTH + 0.05, bust=False)
    for u in P:                                              # the upper order
        d.box(STONE, u - 0.74, u + 0.74, DEPTH, DEPTH + 0.34, z3, z3 + 0.4, TRIM, 2.0, skip=("-v",))
        sunk(f, u, z3 + 0.4, top - 1.55, 1.24, 0.2)
        d.box(STONE, u - 0.72, u + 0.72, DEPTH, DEPTH + 0.3, top - 1.55, top - 1.3, TRIM, 2.0, skip=("-v",))
        d.box(STONE, u - 0.66, u + 0.66, DEPTH, DEPTH + 0.24, top - 1.3, top - 0.78, TRIM, 2.0, skip=("-v",))
    f.band(top - 1.05, 0.2, 0.1, TRIM, 0.0, L)
    f.band(top - 0.78, 0.2, 0.3, TRIM)
    f.band(top - 0.58, 0.34, 0.62, TRIM)
    d.box(METAL, -0.75, L + 0.75, -1.35, DEPTH + 0.72, top - 0.24, top + 0.06, SLATE, 2.0)
    # the round window in its square of carved mouldings
    sq = box(c - 2.5, G + 10.25, c + 2.5, G + 15.25)
    f.relief(sq.difference(sq.buffer(-0.2, join_style="mitre")), DEPTH, DEPTH + 0.1, TRIM)
    for r0, r1, out in ((2.28, 2.02, 0.12), (2.02, 1.8, 0.2), (1.8, 1.55, 0.07)):
        f.relief(disc(c, G + 12.75, r0, 9).difference(disc(c, G + 12.75, r1, 9)), DEPTH - 0.01, DEPTH + out, TRIM)
    rng = np.random.default_rng(5)
    for x in (-1, 1):
        for y in (-1, 1):
            d.blob(STONE, W(c + x * 2.02, DEPTH + 0.03, G + 12.75 + y * 2.02), (0.24, 0.12, 0.24), TRIM, rng, k=6)
    portal(f, c, door)
    for h in side:
        small_portal(f, h)
    for u in (c - 2.75, c + 2.75):                           # the two busts beside the great portal
        tondo(f, u, G + 3.75, 0.62, TRIM)
    stair(f, c, 5.3, 1.75)
    for h in side:
        stair(f, h.centroid.x, 3.9, 1.35)


def sunk(f, u, z0, z1, w, out, shell=False):
    """A pilaster whose face is a sunk panel; shell: its head is round, like a niche."""
    b = rect(u, z0, w, z1 - z0)
    p = arch(u, z0 + 0.2, w - 0.5, z1 - z0 - 0.4, 9) if shell else rect(u, z0 + 0.2, w - 0.5, z1 - z0 - 0.4)
    f.relief(b.difference(p), DEPTH, DEPTH + out, TRIM)
    f.plate(f.d, STONE, p, DEPTH + out - 0.1, PALE)


def trophy(f, u, z):
    """The carved piece half way up a pilaster: a small tablet on a ledge with leaves."""
    d, W, rng = f.d, f.d.F.W, np.random.default_rng(int(u * 10))
    d.box(STONE, u - 0.42, u + 0.42, DEPTH, DEPTH + 0.36, z - 0.42, z + 0.42, TRIM, 2.0, skip=("-v",))
    d.box(STONE, u - 0.55, u + 0.55, DEPTH, DEPTH + 0.46, z + 0.42, z + 0.54, TRIM, 2.0, skip=("-v",))
    for x in (-0.3, 0.0, 0.3):
        d.blob(STONE, W(u + x, DEPTH + 0.36, z + 0.72 - abs(x) * 0.5), (0.17, 0.09, 0.22), TRIM, rng, k=6)
    d.blob(STONE, W(u, DEPTH + 0.36, z), (0.24, 0.08, 0.28), TRIM, rng, k=6)


def portal(f, c, door):
    """The great portal: carved posts, columns on pedestals, an arch, and a beam with putti under a wide slab."""
    d, W, rng = f.d, f.d.F.W, np.random.default_rng(8)
    f.surround(door, TRIM, 0.34, 0.16, sill=0)
    f.relief(fc.around(door.buffer(0.34, join_style="mitre", quad_segs=4), 0.12), DEPTH, DEPTH + 0.26, TRIM)
    top = G + 5.6
    for x in (-1.85, 1.85):
        d.box(STONE, c + x - 0.36, c + x + 0.36, DEPTH, DEPTH + 0.18, G + 0.55, top, TRIM, 2.0, skip=("-v",))
        d.box(STONE, c + x - 0.34, c + x + 0.34, DEPTH, DEPTH + 0.68, G + 0.55, G + 1.65, TRIM, 2.0, skip=("-v",))
        d.box(STONE, c + x - 0.4, c + x + 0.4, DEPTH, DEPTH + 0.74, G + 1.65, G + 1.78, TRIM, 2.0, skip=("-v",))
        d.tube(STONE, [W(c + x, DEPTH + 0.4, G + 1.78), W(c + x, DEPTH + 0.4, G + 4.95)], 0.2, TRIM, k=12)
        d.tube(STONE, [W(c + x, DEPTH + 0.4, G + 3.1), W(c + x, DEPTH + 0.4, G + 3.24)], 0.26, TRIM, k=12)
        for k in range(3):
            d.box(STONE, c + x - 0.22 - 0.06 * k, c + x + 0.22 + 0.06 * k, DEPTH, DEPTH + 0.62 + 0.06 * k, G + 4.95 + 0.22 * k, G + 5.17 + 0.22 * k, TRIM, 2.0, skip=("-v",))
        d.blob(STONE, W(c + x * 0.56, DEPTH + 0.1, G + 4.9), (0.3, 0.14, 0.3), TRIM, rng, k=6)
    d.box(STONE, c - 2.32, c + 2.32, DEPTH, DEPTH + 0.62, top, top + 0.2, TRIM, 2.0, skip=("-v",))
    d.box(STONE, c - 2.2, c + 2.2, DEPTH, DEPTH + 0.5, top + 0.2, top + 0.85, PALE, 2.0, skip=("-v",))
    for i, x in enumerate(np.linspace(-1.85, 1.85, 9)):
        d.blob(STONE, W(c + x, DEPTH + 0.52, top + 0.5 + 0.05 * (i % 2)), (0.17, 0.09, 0.24), TRIM, rng, k=6)
    d.box(STONE, c - 2.42, c + 2.42, DEPTH, DEPTH + 0.72, top + 0.85, top + 1.0, TRIM, 2.0, skip=("-v",))
    d.box(METAL, c - 2.65, c + 2.65, DEPTH, DEPTH + 0.92, top + 1.0, top + 1.12, SLATE, 2.0, skip=("-v",))


def small_portal(f, h):
    """A side door: a moulded frame, a round pediment with a finial and a head on each side."""
    d, W, rng = f.d, f.d.F.W, np.random.default_rng(9)
    a, b, c, e = h.bounds
    m = (a + c) / 2
    f.surround(h, TRIM, 0.3, 0.16, sill=0)
    f.surround(h, TRIM, 0.14, 0.24, sill=0)
    d.box(STONE, m - 1.25, m + 1.25, DEPTH, DEPTH + 0.3, e + 0.3, e + 0.62, TRIM, 2.0, skip=("-v",))
    d.box(STONE, m - 1.4, m + 1.4, DEPTH, DEPTH + 0.48, e + 0.62, e + 0.76, TRIM, 2.0, skip=("-v",))
    t = np.linspace(-1, 1, 13)
    bow = Polygon([(m + x * 1.36, e + 0.76 + 0.78 * (1 - x * x)) for x in t])
    low = Polygon([(m + x * 1.12, e + 0.76 + 0.6 * (1 - x * x)) for x in t])
    f.relief(bow.difference(low), DEPTH, DEPTH + 0.46, TRIM)
    f.relief(low, DEPTH, DEPTH + 0.14, PALE)
    d.blob(STONE, W(m, DEPTH + 0.16, e + 1.0), (0.3, 0.12, 0.2), TRIM, rng, k=6)
    d.tube(STONE, [W(m, DEPTH + 0.24, e + 1.5), W(m, DEPTH + 0.24, e + 1.95)], 0.1, TRIM, k=6)
    d.blob(STONE, W(m, DEPTH + 0.24, e + 2.02), (0.17, 0.17, 0.2), TRIM, rng, k=6)
    for x in (-1.62, 1.62):
        d.blob(STONE, W(m + x, DEPTH + 0.1, e + 0.75), (0.26, 0.16, 0.42), TRIM, rng, k=6)


def stair(f, c, w, r):
    """Three steps with round ends before a door."""
    for i, (g, z) in enumerate(((1.0, 0.2), (0.7, 0.4), (0.4, 0.6))):
        rr = r * g + 0.1
        s = shapely.box(c - w / 2 * (0.76 + 0.24 * g) + rr, -1.0, c + w / 2 * (0.76 + 0.24 * g) - rr, 0.0).buffer(rr, quad_segs=5)
        s = s.intersection(box(c - w, 0.0, c + w, r + 1.0))
        P = np.array(s.exterior.coords)[:-1] + (0.0, DEPTH)
        f.m.prism(STONE, P, G - 0.4, G + z, (206, 202, 192), 2.0)


# ------------------------------------------------------------------ the bell tower
NW, NE, SE, SW = (6122.1, 1562.5), (6128.3, 1563.4), (6129.3, 1557.0), (6123.0, 1556.1)
ROUGH, T0, T1 = (172, 162, 150), 303.0, 339.9


class Campanile(pd.Open):
    """The shaft of rough stone, the clock towards the town, two rows of bells, the drum and the green dome. The shaft
    and the level's own lantern are taken out."""
    KEEP_WALLS = False
    LINE = [NW, NE, SE, SW, NW]
    ZLO, ZHI, Z0, Z1 = 304.0, 353.0, T0, T1

    def outline(self):
        return Polygon(self._uv([NW, NE, SE, SW])).buffer(0.75, join_style="mitre")

    shell_outline = outline

    def draw(self):
        for i, (a, b) in enumerate(zip(self.LINE[:-1], self.LINE[1:])):
            with self.on(a, b) as f:
                self.face(f, clock=i == 1)
        self.lantern(np.mean([NW, NE, SE, SW], 0))

    def face(self, f, clock):
        L, d = f.L, f.d
        c, v = L / 2, 0.0
        bells = [arch(c, T1 - 3.6, 1.5, 2.7, 9), arch(c, T1 - 7.6, 1.5, 2.7, 9)]
        slits = [rect(c, z, 0.36, 1.35) for z in ((T1 - 17.4, T1 - 21.5) if clock else (T1 - 12.0, T1 - 17.4, T1 - 21.5))]
        holes = bells + slits
        f.plate(f.m, PIETRA, box(0, T0, L, T1 - 0.9).difference(shapely.unary_union(holes)), v, ROUGH, 3.0)
        for h in holes:
            f.rim(f.m, STONE, h.exterior.coords, v - 0.5, v, (150, 146, 138), inward=True)
            f.d.picture("mp_kit_atlas", c, v - 0.5, h.bounds[1], h.bounds[2] - h.bounds[0], h.bounds[3] - h.bounds[1], "+v", self.A, "campana" if h in bells else "buio", off=0.0)
        for h in bells:
            f.relief(fc.around(h, 0.3), v, v + 0.1, TRIM)
            a, b, e, t = h.bounds
            d.box(STONE, a - 0.55, e + 0.55, v, v + 0.22, b - 0.22, b, TRIM, 2.0, skip=("-v",))
            d.box(STONE, a + 0.55, e - 0.55, v, v + 0.24, t - 0.05, t + 0.5, TRIM, 2.0, skip=("-v",))
        d.box(STONE, c - 1.3, c + 1.3, v, v + 0.2, T1 - 4.55, T1 - 4.33, TRIM, 2.0, skip=("-v",))
        for h in slits:
            f.relief(fc.around(h, 0.14, foot=True), v, v + 0.06, TRIM)
        if clock:
            s, z = L - 0.3, T1 - 8.1 - (L - 0.3)
            d.box(STONE, c - s / 2 - 0.08, c + s / 2 + 0.08, v, v + 0.1, z - 0.08, z + s + 0.08, TRIM, 2.0, skip=("-v",))
            d.picture("mp_kit_atlas", c, v + 0.1, z, s, s, "+v", self.A, "orologio", off=0.015)
        for z, h, out in ((T1 - 0.9, 0.3, 0.1), (T1 - 0.6, 0.35, 0.25), (T1 - 0.25, 0.35, 0.7)):
            f.m.box(STONE, -out, L + out, v - 0.6, v + out, z, z + h, TRIM, 2.0)

    def lantern(self, c):
        """The drum with eight arched windows, columns at its corners on scrolls, the ribbed dome, the ball."""
        d = self.d
        t = np.subtract(NE, NW) / np.hypot(*np.subtract(NE, NW))
        d.F = self.m.F = Frame(tuple(c), tuple(c + t))
        W, rng = d.F.W, np.random.default_rng(2)
        z0, z1, r = T1 + 0.1, 344.5, 2.45
        self.m.poly_flat(METAL, [(x * 3.85, y * 3.85) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z0, True, (150, 152, 152))
        ang = [math.pi / 8 + i * math.pi / 4 for i in range(8)]
        P = [(r * math.cos(a), r * math.sin(a)) for a in ang]
        for i in range(8):                                   # clockwise, so that the outside is on the left
            a, b = P[(i + 1) % 8], P[i]
            with self.on(W(*a, 0)[:2], W(*b, 0)[:2]) as f:
                h = arch(f.L / 2, z0 + 1.0, 0.95, 2.55, 9)
                f.plate(f.m, STONE, box(0, z0, f.L, z1).difference(h), 0.0, TRIM)
                f.rim(f.d, STONE, h.exterior.coords, -0.3, 0.0, TRIM, inward=True)
                f.d.picture("mp_kit_atlas", f.L / 2, -0.3, h.bounds[1], 0.95, 2.55, "+v", self.A, "buio", off=0.0)
                f.relief(fc.around(h, 0.12), 0.0, 0.06, (232, 230, 222))
        for (x, y), a in zip(P, ang):
            n, s = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            q = np.array([x, y]) + n * 0.2
            d.tube(STONE, [W(*q, z0 + 1.0), W(*q, z1 - 0.5)], 0.17, TRIM, k=8)
            for z, w, h in ((z0, 0.36, 1.0), (z1 - 0.5, 0.28, 0.5)):
                d.prism(STONE, [q - n * w - s * w, q + n * w - s * w, q + n * w + s * w, q - n * w + s * w], z, z + h, TRIM, 2.0)
            g = np.array([x, y])                             # the scroll that leans on the drum
            prof = [(0.4, 0.0), (1.25, 0.0), (1.3, 0.45), (0.95, 0.65), (0.75, 1.1), (0.45, 1.75), (0.4, 1.8)]
            if abs(math.cos(2 * a)) < 0.99:
                for e in (-1, 1):
                    pts = [g + n * p for p, _ in prof]
                    for j in range(1, len(prof) - 1):
                        d.tri(STONE, [W(*(pts[k] + s * 0.14 * e), z0 + prof[k][1]) for k in (0, j, j + 1)], (*d.F.W(*(s * e), 0)[:2] - np.array(d.F.W(0, 0, 0)[:2]), 0), [(0, 0), (1, 0), (1, 1)], TRIM)
                for j in range(1, len(prof) - 1):
                    A_, B_ = g + n * prof[j][0], g + n * prof[j + 1][0]
                    k = np.array(W(*n, 0)[:2]) - np.array(W(0, 0, 0)[:2])
                    d.quad(STONE, [W(*(A_ - s * 0.14), z0 + prof[j][1]), W(*(A_ + s * 0.14), z0 + prof[j][1]), W(*(B_ + s * 0.14), z0 + prof[j + 1][1]), W(*(B_ - s * 0.14), z0 + prof[j + 1][1])],
                           (*k, 0.4), [(0, 0), (1, 0), (1, 1), (0, 1)], TRIM)
        ring = lambda q: [(q * math.cos(a), q * math.sin(a)) for a in ang]
        d.prism(STONE, ring(r + 0.45), z1, z1 + 0.2, TRIM, 2.0, bottom=True)
        d.prism(STONE, ring(r + 0.75), z1 + 0.2, z1 + 0.4, TRIM, 2.0, bottom=True)
        self.dome(W, z1 + 0.4, 2.6, 3.3, rng)

    def dome(self, W, z, r, H, rng):
        d = self.d
        d.prism(STONE, [(r * 1.02 * math.cos(a), r * 1.02 * math.sin(a)) for a in np.arange(16) * math.pi / 8], z, z + 0.45, TRIM, 2.0)
        z += 0.45
        prof = [(r * math.cos(t) ** 0.72, z + H * math.sin(t)) for t in np.linspace(0, math.pi / 2 * 0.95, 9)]
        n = 24
        for j, ((r0, z0), (r1, z1)) in enumerate(zip(prof[:-1], prof[1:])):
            for i in range(n):
                a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                m = (a + b) / 2
                P = [W(r0 * math.cos(a), r0 * math.sin(a), z0), W(r0 * math.cos(b), r0 * math.sin(b), z0), W(r1 * math.cos(b), r1 * math.sin(b), z1), W(r1 * math.cos(a), r1 * math.sin(a), z1)]
                k = np.array(W(math.cos(m), math.sin(m), 0)[:2]) - np.array(W(0, 0, 0)[:2])
                s = 0.9 + 0.16 * rng.random()
                d.quad(METAL, P, (*(k * (z1 - z0)), max(r0 - r1, 0.02)), [(0, 0), (1, 0), (1, 1), (0, 1)], tuple(int(x * s) for x in (146, 184, 166)))
        for i in range(0, n, 3):                             # the ribs
            a = 2 * math.pi * i / n
            d.tube(METAL, [W((q + 0.02) * math.cos(a), (q + 0.02) * math.sin(a), zz) for q, zz in prof], 0.07, (112, 146, 130), k=4)
        zt = prof[-1][1]
        d.prism(STONE, [(0.45 * math.cos(a), 0.45 * math.sin(a)) for a in np.arange(8) * math.pi / 4], zt - 0.1, zt + 0.5, TRIM, 2.0)
        d.blob(METAL, W(0, 0, zt + 0.85), (0.3, 0.3, 0.34), (214, 172, 74), rng, k=8)
        d.tube(METAL, [W(0, 0, zt + 1.0), W(0, 0, zt + 2.6)], 0.045, (70, 74, 74), k=5)
        d.box(METAL, -0.45, 0.45, -0.035, 0.035, zt + 1.95, zt + 2.05, (70, 74, 74))


# ------------------------------------------------------------------ the long wall of the aisle
def aisle(f):
    """Plain old plaster with half round windows high up and flat piers."""
    L = f.L
    wins = [fc.lunette(L * s, G + 6.8, 1.0) for s in (0.14, 0.38, 0.62, 0.86)] if L > 9 else []
    f.wall(f.z0, f.z1, (206, 196, 176), PLASTER, [(w, "lunetta") for w in wins])
    for w in wins:
        f.surround(w, (188, 182, 170), 0.16, 0.05, sill=0.12)
    for s in ((0.02, 0.26, 0.5, 0.74, 0.98) if L > 9 else ()):
        f.d.box(PLASTER, L * s - 0.35, L * s + 0.35, DEPTH, DEPTH + 0.16, f.z0, f.z1 - 0.5, kit.tint((198, 188, 168), kit.PLASTER_MEAN), 2.0, skip=("-v",))
    f.band(f.z0, G + 0.9 - f.z0, 0.06, (150, 146, 138), 0.0, L)
    f.cornice(f.z1 - 0.45, 0.45, 0.3, (196, 188, 172), 0.0, L)


FACADES = (fc.building("Facciata", (6152.3, 1560.2), (6154.75, 1538.6), 302.6, 319.9, front, keep_above=-0.6), Campanile,
           *lr.wrap("Navata", [(6153.9, 1538.1), (6149.5, 1536.5), (6128.1, 1533.9)], 302.4, 313.9, [aisle, aisle]))


# ------------------------------------------------------------------ pictures
def clock(s=440):
    """The dial: red corners, a white disc, Roman figures standing on the rim, gilded hands."""
    im = Image.new("RGBA", (s, s), (198, 128, 116, 255))
    d = ImageDraw.Draw(im)
    c = s / 2
    d.rectangle([3, 3, s - 4, s - 4], outline=(226, 218, 204), width=8)
    d.ellipse([10, 10, s - 11, s - 11], fill=(228, 226, 222), outline=(120, 116, 112), width=4)
    d.ellipse([s * 0.19, s * 0.19, s * 0.81, s * 0.81], outline=(150, 146, 142), width=3)
    fnt = kit.font(kit.SERIF, int(s * 0.115))
    for i, n in enumerate("XII I II III IIII V VI VII VIII IX X XI".split()):
        t = Image.new("RGBA", (130, 70), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((65, 35), n, font=fnt, fill=(52, 50, 52, 255), anchor="mm")
        t = t.rotate(-30 * i, expand=True, resample=Image.BICUBIC)
        a = math.radians(30 * i)
        im.alpha_composite(t, (int(c + math.sin(a) * s * 0.395 - t.size[0] / 2), int(c - math.cos(a) * s * 0.395 - t.size[1] / 2)))
    for i in range(60):
        a = math.radians(6 * i)
        r = s * (0.3 if i % 5 else 0.285)
        d.line([(c + math.sin(a) * r, c - math.cos(a) * r), (c + math.sin(a) * s * 0.31, c - math.cos(a) * s * 0.31)], fill=(90, 86, 84), width=3)
    for deg, r, w in ((38, 0.26, 15), (205, 0.4, 11)):       # the hands
        a = math.radians(deg)
        x, y = math.sin(a), -math.cos(a)
        d.polygon([(c - x * 24 - y * w / 2, c - y * 24 + x * w / 2), (c - x * 24 + y * w / 2, c - y * 24 - x * w / 2), (c + x * r * s, c + y * r * s)], fill=(176, 116, 48))
    d.ellipse([c - 13, c - 13, c + 13, c + 13], fill=(196, 146, 62))
    return im


def pictures(A, rng):
    A.put("orologio", clock())
    A.put("portone", fc.panel_door(200, 410, (92, 50, 42)))
    A.put("portoncino", fc.panel_door(150, 310, (74, 48, 40)))
    im = kit.glass(230, 230, rng, base=(26, 30, 36), sky=30).convert("RGBA")
    d = ImageDraw.Draw(im)
    for r in (40, 78):
        d.ellipse([115 - r, 115 - r, 115 + r, 115 + r], outline=(62, 64, 66), width=5)
    for k in range(12):
        a = math.pi * k / 6
        d.line([(115 + 40 * math.cos(a), 115 + 40 * math.sin(a)), (115 + 114 * math.cos(a), 115 + 114 * math.sin(a))], fill=(62, 64, 66), width=4)
    A.put("rosone", im)
    im = Image.new("RGBA", (110, 200), (26, 26, 28, 255))    # a bell in the dark
    d = ImageDraw.Draw(im)
    d.rectangle([0, 34, 110, 44], fill=(70, 56, 44))
    d.polygon([(42, 52), (68, 52), (76, 96), (90, 124), (20, 124), (34, 96)], fill=(104, 88, 58))
    d.rectangle([16, 122, 94, 130], fill=(124, 106, 72))
    A.put("campana", im)
    A.put("buio", Image.new("RGBA", (40, 40), (24, 24, 26, 255)))
    A.put("lunetta", fc.fanlight(200, 100, rng, frame=(120, 116, 108)))


def blocks(rng, n, course, stone, joint, tone, noise, grey=0.7, base=226, cloud=0.12):
    """Courses of stones of uneven length, n px a side; course: px of a course; stone: (min, max) px of a stone."""
    s = np.zeros((n, n))
    j = np.zeros((n, n), bool)
    for y in range(0, n, course):
        x = -int(rng.integers(0, stone[0]))
        while x < n:
            w = int(rng.integers(*stone))
            w = n - x if n - x - w < stone[0] * 0.6 else w
            s[y:y + course, max(x, 0):x + w] = (rng.random() - 0.5) * tone
            j[y:y + course, max(x, 0):max(x, 0) + joint] = True
            x += w
        j[y:y + joint] = True
    big = np.asarray(Image.fromarray((rng.random((24, 24)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float)
    s = base + s + (big - 128) * cloud + rng.normal(0, noise, (n, n))
    s = np.where(j, s * grey, s)
    return Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))


def files(rng):
    out = pd.files(rng)
    out["marmo"] = blocks(rng, 512, 128, (150, 330), 2, 9, 1.5, 0.84, 240, 0.035)       # 2 m: slabs half a metre high, fine joints
    out["pietra"] = blocks(rng, 512, 64, (52, 130), 4, 62, 13.0, 0.62)      # 3 m: small rough blocks
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return pd.materials(group, rel) + [
        bng.material(f"mp_{group}_marmo", color_map=t("marmo"), roughness=0.65, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_pietra", color_map=t("pietra"), roughness=0.95, vert_color=True, ground_type="ASPHALT"),
    ]


def textures():
    rng = np.random.default_rng(1517)                        # the year on the front
    return files(rng), pd.packed(rng, pictures)


def lorenzo_step(root, report=None):
    return kit.run_step("san_lorenzo", FACADES, textures, root, report, origin_z=304.0, near=60.0, mats=materials)
