"""The passages for people under a station, with their stairs and ramps, to walk or drive through (michi 2026-12-25: "controlla i
tunnel e i sottopassaggi. Ad esempio sotto la stazione di Lugano ci dovrebbe essere un tunnel").

tunnels.py leaves the footways under a station out (a road's tube does not fit under platforms), and the stations by hand
had only a picture of steps on the platform. Here every passage is a set of cells drawn in the station's frame (u, v), z absolute:
a flat floor, a ramp or a flight of stairs, each with a ceiling or open to the sky (a well). Where two cells touch the way is
free, everywhere else a wall stands: up to the ceiling, or up to the ground round a well.

Where the measures come from (Lugano): the lines, the steps and their number from OpenStreetMap, whose passages carry a
level (level=-1, -2, step_count), the heights from swissTLM3D (floors 319.7 and 325.7 at the exits towards the town) and from
the steps between them and the platforms at 335.42. swissTLM3D alone gave 326.7 for the southern floor: 28 steps do not climb 8.7 m.

A finishing step of build_level.py (FINISH "passaggi", right after tunnels: it opens holes in the terrain, and no step after it
may read a terrain layer 255). The platforms of stazioni_ticino.py leave out the wells (wells()).
"""
import json
import math
import os
import numpy as np
import shapely
from PIL import Image
import bng
import case_kit as ck
import stazioni_kit as sk
import stazioni_sotto as sotto
import tunnels
from config import LEVEL_NAME
from stazioni_kit import METAL, STONE_M, Side, rail, two_faced

LAMP, WALLS, SLABS = "mp_kit_lamp", "mp_kit_panels", "mp_kit_slabs"
HEAD = 2.3              # m kept free over a flight of steps before its ceiling ends and the well begins
SOFFIT = 0.5            # m of slab between the ceiling over a flight and the platform
CLEAR = 2.75            # m, ceiling of a passage
UNDER = 0.35            # m a wall goes under the floor beside it
TOP_OVER = 0.3          # m of slab over a ceiling: ground lower than this over it is in the way
FLOOR, STEP, NOSE = (176, 172, 164), (166, 162, 154), (206, 202, 192)
WALL, PLINTH, CEIL, BAND = (222, 220, 212), (112, 110, 106), (232, 232, 228), (150, 40, 44)


class Cell:
    """A piece of a passage. poly: its outline in the frame; z(u, v): its floor; top(u, v): its ceiling, None for a well, whose walls
    end at sky (a height, or None: the ground of the level). steps: (a, b, width, n) of a flight going up from a to b."""

    clear = None                                         # m: an exit under the ground, what stands in it goes
    floor = None                                         # (material, colour, tile) of its floor, None: the granite slabs

    def __init__(self, poly, z, top=None, sky=None, steps=None, head=(), cut=None):
        self.poly = shapely.geometry.polygon.orient(poly)
        self.z, self.top, self.sky, self.steps, self.head = z, top, sky, steps, head
        self.cut = cut                                   # m over the floor up to which the old surfaces and walls go (an exit)

    @property
    def open(self):
        return self.top is None


def flat(z):
    return lambda u, v: np.full(np.shape(u), float(z))


def slope(a, b, za, zb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / ((b - a) @ (b - a))
    return lambda u, v: za + np.clip((np.asarray(u) - a[0]) * d[0] + (np.asarray(v) - a[1]) * d[1], 0, 1) * (zb - za)


def strip(a, b, w):
    """The rectangle w wide along a -> b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (b - a) / np.hypot(*(b - a))
    n = np.array([-t[1], t[0]]) * w / 2
    return shapely.Polygon([a - n, b - n, b + n, a + n])


def hall(poly, z, clear=CLEAR):
    return [Cell(poly, flat(z), flat(z + clear))]


def flight(a, b, w, za, zb, steps=0, sky=None, slab=None):
    """A flight of `steps` (0: a ramp) from a at za up to b at zb: under its slab as long as HEAD m are left over it, then open. sky:
    the height round the well. slab: the ceiling over the covered part (None: SOFFIT under the sky)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    slab = sky - SOFFIT if slab is None else slab
    t = float(np.clip((slab - HEAD - za) / (zb - za), 0, 1))
    m = a + t * (b - a)
    z = slope(a, b, za, zb)
    out = []
    n0 = int(round(t * steps))
    if steps and 0 < n0 < steps:                          # the edge of the slab stands on the nose of a step
        m = a + n0 / steps * (b - a)
    if t > 0.02:
        out.append(Cell(strip(a, m, w), z, flat(slab), steps=steps and (a, m, w, n0)))
    out.append(Cell(strip(m, b, w), z, None, sky, steps=steps and (m, b, w, steps - n0), head=(b,)))
    return out


# ------------------------------------------------------------------ Lugano
def floor_deck(poly, z):
    return sotto.Deck(poly, z)


class LuganoSotto:
    """Two passages. South (u -14): Piazzale Besso, stairs and long ramps to the platforms 2-4, the hall under the big canopy with
    its stairs between two escalators, the way out to the funicular and the town. North (u 96.6, "Tunnel pedonale di Besso"):
    stairs to all the platforms, 45 steps and two escalators further down, the way out under Via Basilea."""
    NAME = "lugano"
    ZP, SQUARE = 335.42, 335.42                             # the platforms; the floor under the big canopy (stazioni_ticino)
    S, N1, N2 = 330.85, 327.3, 319.7
    floors = old = ()

    def __init__(self):
        import stazioni_ticino
        self.F = stazioni_ticino.Lugano.F
        zp, S, N1, N2 = self.ZP, self.S, self.N1, self.N2
        box = shapely.box
        C = []
        # ---- south
        C += hall(box(-16.0, 14.0, -12.0, 63.0), S)
        for v in (32.9, 49.7):
            C += flight((-16.0, v), (-28.6, v), 2.4, S, zp, 28, zp)
            C += flight((-12.0, v), (24.3, v), 2.4, S, zp, 0, zp)
        # Piazzale Besso: the survey has a pit there (the stairs seen from the air); a paved floor over it, the court and the stairs in it
        paved = slope((0.0, 61.0), (0.0, 73.0), 334.72, 335.5)
        self.floors = [(box(-28.0, 61.0, -8.5, 73.0), paved)]
        C.append(Cell(box(-16.0, 63.0, -12.0, 69.2), flat(S), None, paved))
        head = float(paved(-25.0, 67.4))
        C.append(Cell(strip((-16.0, 67.4), (-25.0, 67.4), 3.6), slope((-16.0, 67.4), (-25.0, 67.4), S, head), None, paved,
                      steps=((-16.0, 67.4), (-25.0, 67.4), 3.6, 28), head=(np.array([-25.0, 67.4]),)))
        block = box(-18.6, 0.0, -9.6, 8.8)                                             # the stairs up to the square
        C += hall(box(-21.0, -9.0, -7.0, 14.0).difference(block), S, 3.0)
        self.square = flight((-14.1, 8.8), (-14.1, 0.0), 9.0, S, self.SQUARE, 28, self.SQUARE)
        C += self.square
        a, m, b, e = (-17.0, -9.0), (-22.0, -20.0), (-29.0, -35.6), (-30.3, -38.4)
        C += self.exit(a, m, 4.0, S, 327.3, 2.6, 22)                                   # down under Via Basilea (331.3)
        C += self.exit(m, b, 4.0, 327.3, 325.75, 2.6)
        C.append(self.outside(Cell(strip(b, e, 4.0), flat(325.75), None, head=(np.array(e),))))
        # ---- north
        C += hall(box(94.0, 10.2, 99.2, 50.8), N1)
        for v in (15.4, 32.5):
            C += hall(box(84.0, v - 1.5, 94.0, v + 1.5), N1)
            C += flight((84.0, v), (67.9, v), 2.6, N1, zp, 43, zp)
            C += hall(box(99.2, v - 1.5, 109.5, v + 1.5), N1)
            C += flight((109.5, v), (125.6, v), 2.6, N1, zp, 43, zp)
        C += hall(box(84.0, 47.9, 94.0, 50.7), N1)
        C += flight((84.0, 49.3), (67.9, 49.3), 2.4, N1, zp, 43, zp)
        C += flight((96.6, 50.8), (96.6, 66.6), 5.2, N1, 334.9, 44, 334.9)              # Besso
        w = slope((96.6, -4.7), (96.6, 10.2), N2, N1)
        C.append(Cell(box(92.6, -4.7, 100.6, 10.2), w, lambda u, v: w(u, v) + 3.0, steps=((96.6, -4.7), (96.6, 10.2), 8.0, 45)))
        C += hall(shapely.Polygon([(92.6, -4.7), (92.6, -8.0), (94.6, -10.5), (98.6, -10.5), (100.6, -8.0), (100.6, -4.7)]), N2, 3.0)
        C += self.exit((96.6, -10.5), (98.4, -29.5), 4.0, N2, N2, 2.7)
        C.append(self.outside(Cell(strip((98.4, -29.5), (99.6, -42.0), 4.0), slope((98.4, -29.5), (99.6, -42.0), N2, 314.9), None,
                                   steps=((99.6, -42.0), (98.4, -29.5), 4.0, 30), head=(np.array([99.6, -42.0]),))))
        # the steps of the survey, a heap of paving where this way comes out: gone up to under the road over them (326)
        self.old = [(strip((97.8, -23.5), (98.4, -29.5), 9.0), flat(N2), 5.2),
                    (strip((98.4, -29.5), (99.3, -39.0), 9.0), slope((98.4, -29.5), (99.6, -42.0), N2, 314.9), 5.5)]
        self.cells = C
        # what stands in the middle of a wide flight: [(a, b, half width of the side it takes)] the escalators
        self.escalators = [((-17.4, 8.8), (-17.4, 0.0), S, self.SQUARE), ((-10.8, 8.8), (-10.8, 0.0), S, self.SQUARE),
                           ((94.0, -4.7), (94.0, 10.2), N2, N1), ((99.2, -4.7), (99.2, 10.2), N2, N1)]
        # signs hung across the way: (picture, u, v, floor, axis of the plate)
        self.signs = [("track3", -15.0, 32.9, S), ("track4", -15.0, 49.7, S), ("name", -14.0, 24.0, S), ("name", -14.0, 42.0, S),
                      ("departures", -14.0, 12.6, S), ("track1", 93.2, 15.4, N1), ("track2", 93.2, 32.5, N1), ("track4", 93.2, 49.3, N1),
                      ("name", 96.6, 24.0, N1), ("name", 96.6, 41.0, N1), ("departures", 96.6, 11.6, N1)]
        self.posters = [(-16.0, v, "+u", S) for v in (18.0, 23.0, 28.0, 39.0, 44.0, 56.0, 60.0)] + [(-12.0, v, "-u", S) for v in (20.0, 26.0, 40.0, 45.0, 57.0)] + \
            [(94.0, v, "+u", N1) for v in (21.0, 27.0, 38.0, 43.0)] + [(99.2, v, "-u", N1) for v in (22.0, 28.0, 39.0, 44.0)]

    floor_deck = staticmethod(floor_deck)

    def outside(self, c, cut=6.0):
        """A well in the open ground: its walls end at the ground of the level."""
        c.sky, c.cut = None, cut
        return c

    def exit(self, a, b, w, za, zb, clear, steps=0):
        """A way that comes out of the slope, `clear` high all along: what the level has inside it goes."""
        z = slope(a, b, za, zb)
        c = Cell(strip(a, b, w), z, lambda u, v: z(u, v) + clear, steps=steps and (b, a, w, steps))
        c.clear = clear
        return [c]


PLACES = [LuganoSotto]


def of(name):
    return next((P() for P in PLACES if P.NAME == name), None)


def wells(name):
    """The openings in the floors of the station `name`, a polygon in its frame."""
    p = of(name)
    return shapely.unary_union([c.poly for c in p.cells if c.open]) if p else shapely.Polygon()


# ------------------------------------------------------------------ drawing
def _tris(poly):
    for t in shapely.constrained_delaunay_triangles(poly).geoms:
        yield np.array(t.exterior.coords)[:3]


def surface(m, mat, poly, z, col, up=True, tile=1.0, drop=0.0):
    for p in sk._polys(poly):
        for c in _tris(p):
            h = z(c[:, 0], c[:, 1]) + drop
            m.tri(mat, [m.F.W(q[0], q[1], k) for q, k in zip(c, h)], (0, 0, 1 if up else -1), [(q[0] / tile, q[1] / tile) for q in c], col)


def edges(cells):
    """[(k, a, b, j)]: the pieces of the outline of every cell k (counterclockwise) with the cell j on their other side (None: earth)."""
    out = []
    corners = np.concatenate([np.array(c.poly.exterior.coords)[:-1] for c in cells])
    grown = [c.poly.buffer(0.004) for c in cells]
    for k, c in enumerate(cells):
        P = np.array(c.poly.exterior.coords)
        for a, b in zip(P[:-1], P[1:]):
            L = float(np.hypot(*(b - a)))
            if L < 1e-3:
                continue
            t = (b - a) / L
            n = np.array([t[1], -t[0]])
            s, off = (corners - a) @ t, np.abs((corners - a) @ n)
            at = np.unique(np.round(np.r_[0.0, s[(off < 0.02) & (s > 0.01) & (s < L - 0.01)], L], 3))
            for s0, s1 in zip(at[:-1], at[1:]):
                q = shapely.Point(a + (s0 + s1) / 2 * t + 0.02 * n)
                j = next((i for i, g in enumerate(grown) if i != k and g.contains(q)), None)
                out.append((k, a + s0 * t, a + s1 * t, j))
    return out


def draw(m, d, A, place, ground):
    """The shell of the passage. ground(u, v): the level's ground, for the wells whose walls end there."""
    cells = place.cells
    end = lambda c, u, v: c.top(u, v) if c.top else np.maximum(ground(u, v), c.z(u, v)) if c.sky is None else c.sky(u, v) if callable(c.sky) else np.full(np.shape(u), c.sky)

    def strips(a, b, n0, lo, hi, col, mat=STONE_M, tile=1.0, to=None):
        """The wall a -> b between the heights lo(u, v) and hi(u, v), facing n0."""
        k = max(1, int(math.ceil(np.hypot(*(b - a)) / 2.0)))
        P = a + np.linspace(0, 1, k + 1)[:, None] * (b - a)
        z0, z1 = lo(P[:, 0], P[:, 1]), hi(P[:, 0], P[:, 1])
        for i in range(k):
            if max(z1[i] - z0[i], z1[i + 1] - z0[i + 1]) < 0.01:
                continue
            q = [(*P[i], z0[i]), (*P[i + 1], z0[i + 1]), (*P[i + 1], max(z1[i + 1], z0[i + 1])), (*P[i], max(z1[i], z0[i]))]
            (to or m).face(mat, *q, (*n0, 0), col, tile)
    for k, a, b, j in edges(cells):
        c = cells[k]
        t = (b - a) / np.hypot(*(b - a))
        inn = np.array([-t[1], t[0]])                                 # into the cell
        hi = lambda u, v: end(c, u, v)
        if j is None:
            if any(np.hypot(*((a + b) / 2 - h)) < 0.05 for h in c.head):
                continue                                              # the way out, the head of a flight
            strips(a, b, inn, lambda u, v: c.z(u, v) - UNDER, lambda u, v: np.minimum(c.z(u, v) + 0.16, hi(u, v)), PLINTH)
            strips(a, b, inn, lambda u, v: c.z(u, v) + 0.16, hi, WALL, WALLS, 1.2)
            if c.open:
                sky = lambda u, v: hi(u, v)
                strips(a, b, -inn, lambda u, v: sky(u, v) - 0.6, lambda u, v: sky(u, v) + 0.12, PLINTH)
                strips(a - 0.12 * inn, b - 0.12 * inn, inn, sky, lambda u, v: sky(u, v) + 0.12, PLINTH)
                p, q = (a, b)
                z = [float(np.atleast_1d(sky(*x))[0]) + 0.02 for x in (p, q)]
                deep = max(z) - min(float(np.atleast_1d(c.z(*x))[0]) for x in (p, q))
                if deep > 0.7:
                    handrail(m, d, A, p, q, z)
        elif cells[j].top is not None or c.top is not None:
            o = cells[j]                                              # the step between two ceilings: drawn from the higher side
            low = lambda u, v: end(o, u, v)
            strips(a, b, inn, low, hi, WALL, WALLS, 1.2)
            if c.open and o.top is not None:                          # over the edge of the slab: a kerb and the railing
                over = lambda u, v: hi(u, v) + 0.12
                strips(a, b, -inn, hi, over, PLINTH)
                strips(a - 0.12 * inn, b - 0.12 * inn, inn, hi, over, PLINTH)
                handrail(m, d, A, a, b, [float(np.atleast_1d(hi(*x))[0]) + 0.02 for x in (a, b)])
    for c in cells:
        if c.steps:
            stairs(m, c)
        else:
            mat, col, tile = c.floor or (SLABS, FLOOR, 1.2)
            surface(m, mat, c.poly, c.z, col, tile=tile)
        if c.top is not None:
            surface(m, STONE_M, c.poly, c.top, CEIL, up=False)


def handrail(m, d, A, a, b, z):
    """A glass railing between two points at the heights z = (za, zb)."""
    L = float(np.hypot(*(b - a)))
    if abs(z[1] - z[0]) < 0.05:
        rail(m, d, [tuple(a), tuple(b)], min(z), glass="railglass", A=A)
        return
    n = max(1, int(round(L / 1.8)))
    P = a + np.linspace(0, 1, n + 1)[:, None] * (b - a)
    Z = np.linspace(*z, n + 1)
    for (u, v), h in zip(P, Z):
        m.box(METAL, u - 0.025, u + 0.025, v - 0.025, v + 0.025, h, h + 1.05, (176, 180, 182), skip=("-z",))
    for q in (1.03, 0.68, 0.34):
        m.tube(METAL, [m.F.W(*a, z[0] + q), m.F.W(*b, z[1] + q)], 0.025, (176, 180, 182), 6)


def stairs(m, c):
    """A flight of steps in stone with a light nose, the wheel of a car and a foot on the steps themselves."""
    a, b, w, n = c.steps
    a, b = np.asarray(a, float), np.asarray(b, float)
    za, zb = (float(np.atleast_1d(c.z(*p))[0]) for p in (a, b))
    t = (b - a) / np.hypot(*(b - a))
    q = np.array([-t[1], t[0]]) * w / 2
    for i in range(n):
        p0, p1 = a + i / n * (b - a), a + (i + 1) / n * (b - a)
        z0, z1 = za + i * (zb - za) / n, za + (i + 1) * (zb - za) / n
        P = lambda p, z, s: (*(p + s * q), z)
        pn = p0 + 0.05 * t
        m.face(STONE_M, P(p0, z0, -1), P(p0, z0, 1), P(p0, z1, 1), P(p0, z1, -1), (*-t, 0), STEP)
        m.face(STONE_M, P(p0, z1, -1), P(p0, z1, 1), P(pn, z1, 1), P(pn, z1, -1), (0, 0, 1), NOSE)
        m.face(STONE_M, P(pn, z1, -1), P(pn, z1, 1), P(p1, z1, 1), P(p1, z1, -1), (0, 0, 1), STEP)


def escalator(m, a, b, za, zb, w=1.5):
    """An escalator on a flight: two balustrades with a black hand rail and the dark comb of steps between them."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (b - a) / np.hypot(*(b - a))
    q = np.array([-t[1], t[0]])
    up = 0.2
    P = lambda p, s, z: (*(p + s * q), z)
    for s in (-w / 2, w / 2):
        for e in (-0.08, 0.08):
            m.face(METAL, P(a, s + e, za - 0.1), P(b, s + e, zb - 0.1), P(b, s + e, zb + 1.0), P(a, s + e, za + 1.0), (*(np.sign(e) * q), 0), (186, 190, 192))
        m.face(METAL, P(a, s - 0.1, za + 1.0), P(b, s - 0.1, zb + 1.0), P(b, s + 0.1, zb + 1.0), P(a, s + 0.1, za + 1.0), (0, 0, 1), (30, 30, 32))
        m.face(METAL, P(a, s - 0.08, za - 0.1), P(a, s + 0.08, za - 0.1), P(a, s + 0.08, za + 1.0), P(a, s - 0.08, za + 1.0), (*-t, 0), (186, 190, 192))
        m.face(METAL, P(b, s - 0.08, zb - 0.1), P(b, s + 0.08, zb - 0.1), P(b, s + 0.08, zb + 1.0), P(b, s - 0.08, zb + 1.0), (*t, 0), (186, 190, 192))
    m.face(METAL, P(a, -w / 2, za + up), P(a, w / 2, za + up), P(b, w / 2, zb + up), P(b, -w / 2, zb + up), (0, 0, 1), (62, 64, 66))
    n = int(np.hypot(*(b - a)) / 0.4)
    for i in range(1, n):
        p, z = a + i / n * (b - a), za + i / n * (zb - za) + up + 0.006
        m.face(METAL, P(p, -w / 2 + 0.1, z), P(p, w / 2 - 0.1, z), P(p + 0.05 * t, w / 2 - 0.1, z + 0.03), P(p + 0.05 * t, -w / 2 + 0.1, z + 0.03), (0, 0, 1), (222, 190, 60))


def lamps(place, step=5.0, every=2):
    """[(u, v, z ceiling, along (2,), lit)]: the light tubes along the middle of the covered cells; every second one is a light too."""
    out = []
    for c in place.cells:
        if c.top is None:
            continue
        r = c.poly.minimum_rotated_rectangle
        P = np.array(r.exterior.coords)[:4]
        e = P[1] - P[0], P[2] - P[1]
        long_, wide = (e[0], e[1]) if np.hypot(*e[0]) >= np.hypot(*e[1]) else (e[1], e[0])
        mid, L = P.mean(0), float(np.hypot(*long_))
        t = long_ / L
        n = max(1, int(round(L / step)))
        rows = (-1, 1) if np.hypot(*wide) > 6.0 else (0,)
        for i in range(n):
            for s in rows:
                p = mid + ((i + 0.5) / n - 0.5) * L * t + s * 0.28 * wide
                if c.poly.buffer(-0.5).contains(shapely.Point(p)):
                    out.append((p[0], p[1], float(np.atleast_1d(c.top(*p))[0]), t, i % every == 0))
    return out


class Drawing:
    """The passage as a building of case_kit.run_step."""
    ZLO, ZHI = 0.0, 0.0                                       # cuts nothing by itself

    def __init__(self, place, ground):
        self.place, self.F, self.ground = place, place.F, ground

    def outline(self):
        return shapely.unary_union([c.poly for c in self.place.cells]).convex_hull

    def build(self, A, g):
        m, d, p = self.m, self.d, self.place
        draw(m, d, A, p, self.ground)
        for a, b, za, zb in p.escalators:
            escalator(m, a, b, za, zb)
        for poly, z in p.floors:                              # paved floors of its own, a skirt round them
            poly = shapely.geometry.polygon.orient(poly)
            top = poly.difference(wells(p.NAME))
            surface(m, SLABS, top, z, FLOOR, tile=1.2)
            sk.deck(m, poly, z)
            P = np.array(poly.exterior.coords)
            for a, b in zip(P[:-1], P[1:]):
                n = np.array([b[1] - a[1], a[0] - b[0]]) / np.hypot(*(b - a))
                za, zb = (float(z(*q)) for q in (a, b))
                m.face(STONE_M, (*a, za - 1.2), (*b, zb - 1.2), (*b, zb), (*a, za), (*n, 0), PLINTH)
        for u, v, z, t, _ in lamps(p):
            sd = Side((u - 0.75 * t[0], v - 0.75 * t[1]), (u + 0.75 * t[0], v + 0.75 * t[1]))
            sd.box(d, 0, 1.5, z - 0.07, z + 0.02, (255, 252, 240), 0.09, -0.09, LAMP)
        for cell, u, v, z in p.signs:
            wide = cell == "name"
            two_faced(m, d, A, cell, u, v, z + 2.12, 2.4 if wide else 1.0, 0.4 if wide else 0.5, axis="u")
        for u, v, way, z in p.posters:
            d.picture(sk.ATLAS, u, v, z + 0.75, 1.0, 1.42, way, A, "timetable", off=0.03)


# ------------------------------------------------------------------ the level
def open_ground(ter, F, cells):
    """(rows, columns) of the terrain squares that stand in a cell: their ground is over its floor and, under a ceiling, not over its slab."""
    out = set()
    for c in cells:
        P = F.W(*np.array(c.poly.exterior.coords).T, 0)[:, :2]
        lo, hi = P.min(0), P.max(0)
        c0, r0 = int((lo[0] - ter.x0) // ter.sq) - 1, int((lo[1] - ter.y0) // ter.sq) - 1
        c1, r1 = int((hi[0] - ter.x0) // ter.sq) + 2, int((hi[1] - ter.y0) // ter.sq) + 2
        R, C = (a.ravel() for a in np.mgrid[max(r0, 0):min(r1, ter.n - 1), max(c0, 0):min(c1, ter.n - 1)])
        for a in np.linspace(0.02, 0.98, 7):
            for b in np.linspace(0.02, 0.98, 7):
                xy = np.column_stack([ter.x0 + (C + a) * ter.sq, ter.y0 + (R + b) * ter.sq])
                u, v = F.uv(xy)
                k = shapely.contains_xy(c.poly, u, v)
                g = ter.sample(xy[:, 0], xy[:, 1])
                k &= g > c.z(u, v) - 0.05
                if c.top is not None:
                    k &= g < c.top(u, v) + TOP_OVER
                out |= set(zip(R[k].tolist(), C[k].tolist()))
    return sorted(out)


def rim(ter, F, cells, squares):
    """Triangles (k, 3, 3) in the level that close the open squares round the passage at the ground's own height."""
    plan = [c.poly for c in cells if c.open]
    T = []
    for r, c in squares:
        x, y = ter.x0 + c * ter.sq, ter.y0 + r * ter.sq
        q = [(x, y), (x + ter.sq, y), (x + ter.sq, y + ter.sq), (x, y + ter.sq)]
        for tri, lower in (((0, 1, 2), True), ((0, 2, 3), False)):
            uv = np.column_stack(F.uv(np.array([q[i] for i in tri])))
            g = shapely.Polygon(uv)
            for p in plan:
                g = g.difference(p)
            for cl in cells:                                         # a slope that dips into a covered way: gone over it, whole elsewhere
                if not cl.open and g.intersects(cl.poly):
                    q0 = g.intersection(cl.poly).representative_point().coords[0]
                    at = F.W(*q0, 0)
                    if ter.sample(at[:1], at[1:2])[0] < float(cl.top(*q0)) + 0.05:
                        g = g.difference(cl.poly)
            for p in sk._polys(g):
                for t in _tris(p):
                    xy = F.W(t[:, 0], t[:, 1], 0)[:, :2]
                    T.append(np.column_stack([xy, tunnels.square_height(ter, r, c, (xy[:, 0] - x) / ter.sq, (xy[:, 1] - y) / ter.sq)]))
    return tunnels.up(np.array(T)) if T else np.zeros((0, 3, 3))


def decks(cells, ground, old=()):
    """The old surfaces and walls that stood in the way (stazioni_sotto): round the wells at the level's ground, in an exit from its floor up."""
    out = []
    for c in cells:
        if c.clear:
            k = sotto.Deck(c.poly.buffer(-0.02), c.z)
            k.hi, k.lo, k.close, k.ceil = c.clear, 0.3, False, c.clear
        elif not c.open:
            continue
        elif c.cut:
            k = sotto.Deck(c.poly.buffer(1.2, join_style="mitre"), c.z)          # and the steps of the survey beside it
            k.hi, k.lo, k.close = c.cut, 0.3, False
        else:
            k = sotto.Deck(c.poly, c.sky if c.sky is not None else lambda u, v: ground(u, v))
        out.append(k)
        if c.open and callable(c.sky):                        # a court in a pit of the survey: its walls stood in it
            k = sotto.Deck(c.poly, c.z)
            k.hi, k.lo, k.close, k.ceil = 6.0, 0.3, False, 6.0
            out.append(k)
    for poly, z, hi in old:
        k = sotto.Deck(poly, z)
        k.hi, k.lo, k.close = hi, 1.5, False
        out.append(k)
    return out


def here(area=None):
    if area is None:
        import area
    if not area.ZONE:
        return []
    out = []
    for P in PLACES:
        p = P()
        xy = np.concatenate([p.F.W(*np.array(c.poly.exterior.coords).T, 0)[:, :2] for c in p.cells])
        if area.here(*xy.min(0), *xy.max(0)):
            out.append(p)
    return out


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return sk.materials(group, rel) + [bng.material(f"mp_{group}_panels", color_map=t + "panels.png", roughness=0.35, vert_color=True, ground_type="CONCRETE"),
                                       bng.material(f"mp_{group}_slabs", color_map=t + "slabs.png", roughness=0.6, vert_color=True, ground_type="CONCRETE"),
                                       bng.material(f"mp_{group}_lamp", base_color=[1.0, 0.98, 0.92, 1], roughness=0.4,
                                                    detail={"emissiveFactor": [1.0, 0.96, 0.88], "instanceEmissive": True})]


def panel_pictures(rng, n=256):
    """(the wall: glazed panels 1.2 m wide and 0.6 m high; the floor: granite slabs of 0.6 m), a tile of 1.2 m each."""
    out = []
    for cols, rows, joint, base, grain in ((1, 2, 118, 246, 3.0), (2, 2, 128, 226, 13.0)):
        g = base + rng.normal(0, grain, (n, n))
        for i in range(rows):
            for j in range(cols):
                g[i * n // rows:(i + 1) * n // rows, j * n // cols:(j + 1) * n // cols] += rng.normal(0, 5.0)
        for i in range(rows):
            g[i * n // rows:i * n // rows + 2] = joint
        for j in range(cols):
            g[:, j * n // cols:j * n // cols + 2] = joint
        out.append(Image.fromarray(np.repeat(np.clip(g, 0, 255).astype(np.uint8)[..., None], 3, -1)))
    return out


def textures(name):
    import stazioni_ticino
    make = next(t for C, t in stazioni_ticino.STATIONS if C.NAME == name)

    def both():
        files, A = make()
        files["panels"], files["slabs"] = panel_pictures(np.random.default_rng(2025))
        return files, A
    return both


def passaggi_step(root, report=None):
    lv = f"levels/{LEVEL_NAME}"
    todo = [p for p in here() if not os.path.isdir(os.path.join(root, lv, "art", "shapes", f"passaggi_{p.NAME}"))]
    if not todo:
        print("passaggi: no passage to build here, nothing done", flush=True)
        return 0
    for p in todo:
        put_down(root, p, f"passaggi_{p.NAME}", Drawing, textures(p.NAME), report and report.replace(".json", f"_{p.NAME}.json"))
    return 0


def put_down(root, p, group, drawing, textures, report=None):
    """The place p in the level: its shapes, the old surfaces and walls in the way cut, the terrain opened, its lights."""
    lv = f"levels/{LEVEL_NAME}"
    ter = tunnels.Terrain(os.path.join(root, lv))

    def ground(u, v, ter=ter, F=p.F):
        P = F.W(u, v, 0)
        return ter.sample(np.atleast_1d(P[..., 0]), np.atleast_1d(P[..., 1])).reshape(np.shape(u))
    dr = drawing(p, ground)
    squares = open_ground(ter, p.F, p.cells)
    T = rim(ter, p.F, p.cells, squares)
    build = dr.build

    def with_rim(A, g, dr=dr, T=T, build=build, ter=ter):
        build(A, g)
        base = tunnels.ground_colours(root, ter)
        for t in T:
            x, y = t[:, :2].mean(0)
            r, c = int((y - ter.y0) // ter.sq), int((x - ter.x0) // ter.sq)
            col = (150, 148, 142) if base is None else tuple(int(255 * k) for k in np.clip(base(np.array([ter.lay[r, c]]), np.array([r]), np.array([c]))[0], 0, 1))
            dr.m.tri(STONE_M, list(t), (0, 0, 1), [(q[0], q[1]) for q in t], col)
    dr.build = with_rim
    ck.run_step(group, [lambda dr=dr: dr], textures, root, report, near=0, mats=materials)
    sotto.clear(root, lv, p.F, [p.floor_deck(q, z) for q, z in p.floors] + decks(p.cells, ground, p.old), group)
    ter2 = tunnels.Terrain(os.path.join(root, lv))                # clear() wrote the heights
    for r, c in squares:
        ter2.lay[r, c] = 255
    ter2.save()
    f = os.path.join(root, lv, "main", "MissionGroup", "props", group, "items.level.json")
    rows = open(f, encoding="utf-8").read()
    n = 0
    for u, v, z, _, lit in lamps(p):
        if lit:
            q = p.F.W(u, v, z - 0.15)
            o = dict(tunnels.tunnel_light(q), range=9.0, intensity=700.0, color=[1.0, 0.95, 0.86, 1.0], __parent=group)
            rows += json.dumps(o, separators=(",", ":")) + "\n"
            n += 1
    sotto._replace(f, rows.encode("utf-8"))
    print(f"{group}: {len(p.cells)} cells, {len(squares)} terrain squares opened, {len(T)} triangles round them, {n} lights", flush=True)


if __name__ == "__main__":
    import sys
    sys.exit(passaggi_step(sys.argv[1]))
