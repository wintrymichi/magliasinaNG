"""The church of San Giovanni Battista at Mogno (Mario Botta, 1996) with its court and its square, by hand (step "mogno").

Measured in the survey: the elliptic wall (5.5 x 7.43 m), the plane of the round glass roof that cuts it at 42 degrees, court, stairs and
square; the lines on the ground in the orthophoto. Seen on free photos (docs/mogno_foto.md): the courses of dark gneiss and white marble
that end in steps under the roof, the grooved marble over them, the steel ring, the bells, the two buttresses with the stone steps between
them, the basin at their foot, the round niche, the paving, the fountain. The inside is not made: glass and door show no room.

The church has its own frame: u up the slope of the roof (nearly east), v to the north; the ground round it the village's (mogno_kit.py).
"""
import math

import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from mogno_kit import CORSI, COURSE, FULL, GRANITO, LASTRE, MOGNO, PRATO, RIGATO, SCURO, STRISCE, VETRO, band, floor
from shapely.geometry import LineString, Point, Polygon, box
from stazioni_kit import ATLAS, METAL, STONE_M

CENTRE = (-16692.0, 48506.0)
TURN = math.radians(-11.5)
AXIS = np.array([math.cos(TURN), math.sin(TURN)])
A, B = 5.5, 7.43                         # the wall: half axes along and across the slope
RA, RB = 5.9, 7.93                       # the glass disc
Z0, RISE = 1193.02, 0.913                # its plane over the axis
COURT = 1181.40
STEEL, LEAD = (38, 36, 36), (74, 76, 78)
STONE, MARBLE = gk.SMOOTH, (240, 238, 232)
LIGHT = (196, 196, 192)


def plane(u):
    return Z0 + RISE * u


def crown(u):
    """The top of the wall at u: under the glass by the height of the steel ring, more on the high side."""
    return plane(u) - 0.24 - 0.36 * (u + A) / (2 * A)


def ellipse(a, b, n=96):
    t = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    return np.stack([a * np.cos(t), b * np.sin(t)], -1)


def beam(m, mat, a, b, w, h, col, up=(0.0, 0.0, 1.0)):
    """A straight bar w wide, h high between the frame points a, b (u, v, z)."""
    a, b, up = (np.asarray(x, float) for x in (a, b, up))
    e = (b - a) / np.linalg.norm(b - a)
    s = np.cross(e, up)
    s = s / np.linalg.norm(s) * w / 2
    t = np.cross(s, e)
    t = t / np.linalg.norm(t) * h / 2
    C = [[p + i * s + j * t for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in (a, b)]
    for i, n in enumerate((-t, s, t, -s)):
        j = (i + 1) % 4
        m.face(mat, C[0][i], C[1][i], C[1][j], C[0][j], n / np.linalg.norm(n), col, 1.0, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for q, n in ((C[0], -e), (C[1], e)):
        m.face(mat, *q, n, col, 1.0, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])


def extrude(m, mat, geom, v0, v1, col=FULL):
    """The upright plate `geom` (u, z) from v0 to v1."""
    T = gk.TILE[mat]
    x0, _, x1, _ = geom.bounds
    s = sk.Side((x0 - 1, v0), (x1 + 1, v0))                       # looks to -v
    g = shapely.affinity.translate(geom, 1 - x0)
    s.panel(m, mat, g, col, 0.0, T)
    s.rims(m, mat, g, col, v0 - v1, 0.0, T)
    r = sk.Side((x1 + 1, v1), (x0 - 1, v1))
    r.panel(m, mat, shapely.affinity.affine_transform(g, (-1, 0, 0, 1, r.L, 0)), col, 0.0, T)


class Chiesa:
    F = Frame(CENTRE, tuple(np.array(CENTRE) + AXIS))
    ZLO, ZHI = 1176.0, 1204.0

    def outline(self):
        return Polygon(ellipse(RA + 1.2, RB + 1.2)).union(box(-11.6, -2.2, -4, 2.2))

    def wall_outline(self):
        return self.outline()

    def build(self, atlas, g):
        self.atlas = atlas
        self.wall()
        self.roof()
        self.ring()
        self.buttresses()
        self.bells()

    # -------------------------------------------------------------- the wall
    def wall(self):
        """Course by course: under the steps of the dark stone the pattern, over them the grooved marble."""
        m = self.m
        margin = 0.62                                             # marble left over the last dark course, at least
        T = set(np.linspace(0, 2 * math.pi, 97)[:-1].round(6))
        n0, n1 = 0, int((crown(A) - COURT) / COURSE)
        for i in range(n0, n1 + 1):                               # where each course reaches the roof
            u = np.clip(self.at(COURT + i * COURSE + COURSE * 0.69 + margin) / A, -1, 1)
            if -1 < u < 1:
                t = math.acos(u)
                T |= {round(t, 6), round(2 * math.pi - t, 6)}
        T = np.array(sorted(T))
        T = np.append(T[np.append(np.diff(T) > 1e-4, True)], 2 * math.pi)
        s = 0.0
        out = np.zeros(2)
        for t0, t1 in zip(T[:-1], T[1:]):
            P = np.array([[A * math.cos(t), B * math.sin(t)] for t in (t0, t1)])
            tm = (t0 + t1) / 2
            k = math.floor((crown(A * math.cos(tm)) - margin - COURT - COURSE * 0.69) / COURSE + 1e-6) + 1
            zt = COURT + k * COURSE - COURSE * 0.31               # the top of the last dark course: the marble goes on from it
            tops = [crown(p[0]) for p in P]
            L = band(m, CORSI, P, COURT - 1.2, zt, s0=s, out=out, zero=COURT)
            band(m, RIGATO, P, zt, tops, s0=s, out=out, zero=COURT)
            s = L
        inner = ellipse(A - 0.8, B - 0.8)
        q = np.vstack([inner, inner[:1]])
        for a, b in zip(q[:-1], q[1:]):
            n = -(a + b) / np.hypot(*(a + b))
            m.face(STONE_M, (*a, COURT - 0.5), (*b, COURT - 0.5), (*b, crown(b[0])), (*a, crown(a[0])), (*n, 0), (70, 70, 72))
        top = Polygon(ellipse(A, B)).difference(Polygon(inner))
        floor(m, STONE, top, lambda u, v: crown(u), gk.hue(STONE, (206, 204, 198)), step=4.0)
        d = self.d                                                # the small cross under the ring, on the high side
        for u0, z0, z1, w in ((A, 1196.05, 1196.75, 0.03), (A, 1196.48, 1196.55, 0.2)):
            d.box(METAL, u0 + 0.01, u0 + 0.09, -w, w, z0, z1, STEEL)

    @staticmethod
    def at(z):
        """The u where the top of the wall has the height z."""
        k = 0.36 / (2 * A)
        return (z - Z0 + 0.24 + k * A) / (RISE - k)

    # -------------------------------------------------------------- the glass
    def roof(self):
        m, d = self.m, self.d
        rng = np.random.default_rng(1996)
        disc = Polygon(ellipse(RA, RB))
        gut = 0.17
        s = np.array([1.0, 1.05]) / math.hypot(1, 1.05)           # the glazing bars climb away from the middle
        n = np.array([-s[1], s[0]])
        w = 0.62
        f = math.hypot(1, RISE)
        N = np.array([-RISE, 0.0, 1.0]) / f
        for sg in (1, -1):
            half = disc.intersection(box(-9, gut, 9, 9) if sg > 0 else box(-9, -9, 9, -gut))
            q, r = s * (1, sg), n * (1, sg)
            for k in range(-20, 21):
                a, b = k * w * r, (k + 1) * w * r
                strip = Polygon([a - 30 * q, a + 30 * q, b + 30 * q, b - 30 * q]).intersection(half)
                if strip.is_empty:
                    continue
                c = np.array([58, 82, 112]) * rng.uniform(0.86, 1.12)
                floor(m, VETRO, strip, lambda u, v: plane(u), tuple(int(x) for x in c), step=30.0)
                ln = LineString([a - 30 * q, a + 30 * q]).intersection(half)
                if ln.length > 0.3:
                    P = [np.array([*p, plane(p[0]) + 0.05]) for p in ln.coords]
                    beam(d, METAL, *P, 0.055, 0.1, (128, 130, 130), N)
                    ends = [p for p in P if abs(p[1]) > gut + 0.05]
                    for p in ends:                                # the ends of the bars stand out over the rim a little
                        d.box(METAL, p[0] - 0.05, p[0] + 0.05, p[1] - 0.05, p[1] + 0.05, p[2] - 0.16, p[2] + 0.05, STEEL)
        floor(m, METAL, disc.intersection(box(-9, -gut, 9, gut)), lambda u, v: plane(u) + 0.02, LEAD, step=30.0)
        for v in (-gut, gut):
            beam(d, METAL, (-RA + 0.05, v, plane(-RA) + 0.06), (RA - 0.05, v, plane(RA) + 0.06), 0.05, 0.14, (100, 102, 102), N)
        floor(m, METAL, disc, lambda u, v: plane(u) - 0.1, (150, 164, 178), step=30.0, up=False)        # the sky through the glass
        P = np.vstack([ellipse(RA, RB), ellipse(RA, RB)[:1]])
        for a, b in zip(P[:-1], P[1:]):
            nn = (a + b) / np.hypot(*(a + b))
            m.face(METAL, (*a, plane(a[0]) - 0.13), (*b, plane(b[0]) - 0.13), (*b, plane(b[0]) + 0.05), (*a, plane(a[0]) + 0.05), (*nn, 0), STEEL)

    def ring(self):
        """The open steel frames between the wall and the glass."""
        d = self.d
        k = 1.012
        n = 56
        P = ellipse(A * k, B * k, n)
        Q = ellipse(A + 0.2, B + 0.24, n)
        lo = [np.array([*p, crown(p[0] / k) + 0.04]) for p in P]
        hi = [np.array([*q, plane(q[0]) - 0.17]) for q in Q]
        N = np.array([-RISE, 0.0, 1.0]) / math.hypot(1, RISE)
        for i in range(n):
            j = (i + 1) % n
            beam(d, METAL, lo[i], lo[j], 0.12, 0.08, STEEL, N)
            beam(d, METAL, hi[i], hi[j], 0.12, 0.1, STEEL, N)
            if np.linalg.norm(hi[i] - lo[i]) > 0.12:
                out = np.array([*(P[i] / np.hypot(*P[i])), 0.0])
                beam(d, METAL, lo[i], hi[i], 0.09, 0.16, STEEL, out)

    # -------------------------------------------------------------- the west front
    def buttresses(self):
        m, d, G = self.m, self.d, COURT
        foot, top = -9.75, 1185.72                                # the top line runs up like the roof
        t = np.linspace(0.0, 1.0, 9)
        arch = [(-5.35 - 2.35 * x, G + 3.0 * math.sqrt(max(0.0, 1 - x ** 2.4))) for x in t]          # the open arch before the door
        P = Polygon([(foot, G - 0.4), (foot, G + 0.62), (-5.3, top), *[(u, z) for u, z in arch[:-1]], (-7.7, G - 0.4)])
        for a, b in ((0.42, 1.18), (-1.18, -0.42)):
            extrude(m, GRANITO, P, a, b)
        n = 13                                                    # the steps nobody climbs: slabs from cheek to cheek
        for i in range(n):
            u, z = -8.35 + 2.75 * i / (n - 1), G + 1.18 + 2.6 * i / (n - 1)
            m.box(GRANITO, u - 0.17, u + 0.17, -0.44, 0.44, z - 0.08, z, (200, 200, 200), 3.0)
        m.box(STONE_M, -5.62, -5.4, -0.42, 0.42, G + 3.6, 1186.0, (92, 92, 94))
        # the basin: two blocks with sloping tops, a slit between them, water in the channel behind
        for q in (1, -1):
            v0, v1 = 0.05, 1.5
            z1, z2, uf, ub = G + 0.5, G + 0.92, -11.0, -9.6
            c = FULL
            uvs = lambda *p: [(x[0] / 3, x[1] / 3) for x in p]
            m.face(GRANITO, (uf, q * v0, G - 0.3), (uf, q * v1, G - 0.3), (uf, q * v1, z1), (uf, q * v0, z1), (-1, 0, 0), c, 3.0)
            m.face(GRANITO, (uf, q * v1, G - 0.3), (ub + 0.4, q * v1, G - 0.3), (ub + 0.4, q * v1, z1), (uf, q * v1, z1), (0, q, 0), c, 3.0)
            m.face(GRANITO, (ub + 0.4, q * 1.1, G - 0.3), (ub + 0.4, q * v1, G - 0.3), (ub + 0.4, q * v1, z1), (ub + 0.4, q * 1.1, z1), (1, 0, 0), c, 3.0)
            m.face(GRANITO, (uf, q * v0, z1), (uf, q * v1, z1), (ub, q * 1.15, z2), (ub, q * 0.5, z2), (-0.3, 0, 0.95), c, uvs=uvs((0, 0), (1.45, 0), (1.1, 1.5), (0.45, 1.5)))
            m.face(GRANITO, (uf, q * v1, z1), (ub + 0.4, q * v1, z1), (ub + 0.4, q * 1.15, z2), (ub, q * 1.15, z2), (0, q * 0.7, 0.7), c, uvs=uvs((0, 0), (1.8, 0), (1.8, 0.5), (1.4, 0.5)))
            m.face(GRANITO, (uf, q * v0, z1), (ub, q * 0.5, z2), (ub, q * 0.42, G), (uf, q * v0, G), (0, -q, 0.0), c, uvs=uvs((0, 0.5), (1.4, 0.9), (1.4, 0), (0, 0)))
        m.box(METAL, uf + 0.05, -5.5, -0.43, 0.43, G - 0.1, G + 0.14, (62, 74, 78), skip=("-z",))
        m.box(STONE_M, uf + 0.02, uf + 0.12, -0.06, 0.06, G - 0.1, G + 0.3, (30, 30, 32))
        # the door: dark glass behind the arches
        d.picture(ATLAS, -5.58, 0.0, G, 2.3, 2.75, "-u", self.atlas, "porta", off=0.0)
        m.box(STONE_M, -5.57, -5.2, -1.17, 1.17, G + 0.0, G + 2.82, (34, 35, 37))
        m.box(GRANITO, -7.7, -5.4, -1.3, 1.3, G - 0.3, G + 0.03, (190, 190, 190), 3.0, skip=("-z",))

    def bells(self):
        m, d = self.m, self.d
        u0, u1 = -6.45, -5.5
        levels = (1186.05, 1187.0, 1187.95)
        for v in (-0.42, 0.42):
            for u in (u0, u0 + 0.62):
                m.box(METAL, u - 0.045, u + 0.045, v - 0.045, v + 0.045, levels[0] - 0.12, levels[2] + 0.08, STEEL)
        for z in levels:
            for v in (-0.42, 0.42):
                m.box(METAL, u0 - 0.12, u1 + 0.1, v - 0.05, v + 0.05, z - 0.06, z + 0.06, STEEL)
            for u in (u0, u0 + 0.62):
                m.box(METAL, u - 0.05, u + 0.05, -0.78, 0.78, z - 0.06, z + 0.06, STEEL)
            for v in (-0.78, 0.78):                               # the ends turn down
                m.box(METAL, u0 - 0.05, u0 + 0.05, v - 0.05, v + 0.05, z - 0.18, z + 0.06, STEEL)
        BRONZE = (62, 58, 50)
        W = self.F.W
        for z, r in ((1186.95, 0.27), (1187.9, 0.31)):
            u = u0 + 0.31
            prof = [(0.0, 0.42), (0.1, 0.46), (0.3, 0.56), (0.48, 0.72), (0.6, 1.0)]
            for (h0, k0), (h1, k1) in zip(prof[:-1], prof[1:]):
                for i in range(12):
                    a, b = 2 * math.pi * i / 12, 2 * math.pi * (i + 1) / 12
                    p = lambda q, k, h: (u + r * k * math.cos(q), r * k * math.sin(q), z - 0.12 - h)
                    d.face(METAL, p(a, k1, h1), p(b, k1, h1), p(b, k0, h0), p(a, k0, h0), (math.cos((a + b) / 2), math.sin((a + b) / 2), 0.2), BRONZE)
            d.tube(METAL, [W(u, -0.4, z - 0.1), W(u, 0.4, z - 0.1)], 0.045, STEEL, 6)
            wheel = [W(u + 0.44 * math.cos(q), 0.33, z - 0.12 + 0.44 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 17)]
            d.tube(METAL, wheel, 0.022, STEEL, 5)
            for q in (0, math.pi / 2):
                d.tube(METAL, [W(u + 0.44 * math.cos(q + x), 0.33, z - 0.12 + 0.44 * math.sin(q + x)) for x in (0, math.pi)], 0.015, STEEL, 4)
        d.tube(METAL, [W(u0 + 0.1, 0.33, 1186.8), W(u0 - 0.2, 0.2, COURT + 1.7)], 0.012, (190, 186, 172), 4)


# ------------------------------------------------------------------ the ground round it, in the village's frame
uv = lambda *p: np.array(MOGNO.uv(*p))
W0, W1 = uv((-16699.85, 48514.9), (-16695.75, 48536.1))        # the outer edge of the square's walls: south-west, north-west,
N1 = uv((-16681.4, 48533.0))[0]                                # north-east
RUN = np.array([math.cos(math.radians(-13)), math.sin(math.radians(-13))])                     # the bands of the paving
UP = np.array([-RUN[1], RUN[0]])
ROUND, R_IN, R_OUT = uv((-16701.6, 48508.0))[0], 6.9, 7.35
WALL_TOP = 1183.45
NICHE, NR = uv((-16701.35, 48501.35))[0], 1.55
S0, S1 = uv((-16700.4, 48500.45), (-16691.2, 48496.75))        # the wall beside the southern stairs, its middle line
SD = (S1 - S0) / np.hypot(*(S1 - S0))
SN = np.array([-SD[1], SD[0]])
FOUNTAIN = uv((-16680.25, 48530.1))[0]
GN0 = uv((-16698.0, 48511.75))[0]                              # a point of the foot of the northern stairs


def half(p, n, r=60.0):
    """The half plane beyond p in the direction n, as a big square."""
    p, n = np.asarray(p, float), np.asarray(n, float) / np.hypot(*n)
    t = np.array([-n[1], n[0]])
    return Polygon([p + r * t, p - r * t, p - r * t + 2 * r * n, p + r * t + 2 * r * n])


def shapes():
    """The floors on plan: court, northern stairs, southern stairs, square."""
    q = np.array([[c[0] * AXIS[0] - c[1] * AXIS[1], c[0] * AXIS[1] + c[1] * AXIS[0]] for c in ellipse(A, B)])
    church = Polygon(q + uv(CENTRE)[0])
    wd = (W1 - W0) / np.hypot(*(W1 - W0))
    wn = np.array([wd[1], -wd[0]])                                # from the wall into the square
    inside = half(W0 + 0.45 * wn, wn)
    disc = Point(*ROUND).buffer(R_IN + 0.02, 48)
    near = church.buffer(1.3).union(Polygon([W0, uv((-16692, 48512))[0], uv((-16692, 48500))[0], S0]))
    south = half(S0 + 0.2 * SN, SN)
    court = disc.union(near.intersection(half(uv((-16694.0, 48505))[0], (-1, 0)))).difference(church)
    court = court.difference(half(GN0, UP).intersection(inside)).difference(half(NICHE, (1, 0)).difference(south))
    foot = S0 + 1.6 * SD
    passage = church.buffer(2.6).intersection(south).intersection(half(foot, SD)).intersection(half(uv((-16690.6, 48497))[0], -SD)).difference(church)
    passage = passage.intersection(half(uv(CENTRE)[0] - 3.5 * SN, -SN))
    court = court.difference(passage)
    n = 8
    stairs = half(GN0, UP).intersection(half(GN0 + n * 0.33 * UP, -UP)).intersection(inside).difference(church)
    stairs = stairs.intersection(half(uv((-16690.5, 48511))[0], (-1, 0)))
    P = Polygon([W0 + 0.45 * wn, W1 + 0.45 * wn, *uv((-16683.0, 48532.6), (-16680.95, 48529.2), (-16684.0, 48512.5), (-16685.05, 48504.7), (-16688, 48504))])
    square = P.intersection(inside).difference(church)
    square = square.difference(half(GN0 + n * 0.33 * UP, -UP).intersection(half(uv((-16690.5, 48511))[0], (-1, 0))))
    big = lambda g: max(sk._polys(g), key=lambda x: x.area).buffer(-0.001).buffer(0.001)
    return {"church": church, "court": big(court), "stairs": big(stairs), "passage": big(passage), "square": big(square)}


class Piazza:
    """Court, stairs, walls, niche, square, fountain. ROAD(x, y): the level's own ground at the square's eastern edge."""
    F = MOGNO.frame
    ZLO, ZHI = 1176.0, 1200.0
    ROAD = None
    TOP_S = 1184.5

    def outline(self):
        s = shapes()
        return shapely.unary_union([s["court"], s["stairs"], s["passage"], s["square"], Point(*ROUND).buffer(R_OUT + 0.3), Point(*NICHE).buffer(NR + 0.6)]).buffer(0.4)

    @classmethod
    def square_z(cls, u, v):
        """The square: measured heights, a plane that leans to the road; along the road the level's own ground."""
        x, y = np.asarray(u, float), np.asarray(v, float)
        z = 1182.78 + 0.028 * (x - 9.5) - 0.0135 * (y + 16) + 0.0006 * np.maximum(-16 - y, 0) ** 2
        return z

    def z(self, u, v):
        z = float(self.square_z(u, v))
        a, b = uv((-16680.95, 48529.2), (-16685.05, 48504.7))
        e = (b - a) / np.hypot(*(b - a))
        off = float((u - a[0]) * e[1] - (v - a[1]) * e[0])        # m inside the eastern edge
        t = float(np.clip(1 - abs(off) / 5.0, 0, 1))
        if t and self.ROAD is not None:
            s = np.clip((np.array([u, v]) - a) @ e, 0, np.hypot(*(b - a)))
            q = a + s * e
            z += (self.ROAD(q[0] + MOGNO.origin[0] + 0.3, q[1] + MOGNO.origin[1]) + 0.015 - float(self.square_z(*q))) * t * t * (3 - 2 * t)
        return z

    def build(self, atlas, g):
        self.atlas, self.s = atlas, shapes()
        self.g = lambda u, v: g(u + MOGNO.origin[0], v + MOGNO.origin[1])
        self.ground()
        self.steps()
        self.walls()
        self.niche()
        self.fountain()

    def ground(self):
        m, d, s = self.m, self.d, self.s
        floor(m, LASTRE, s["court"], COURT, axis=AXIS)
        c = uv(CENTRE)[0] - 10.95 * AXIS                         # the two light gutters from the basin to the wall
        for q in (1, -1):
            p = c + q * 1.5 * np.array([-AXIS[1], AXIS[0]])
            e = -0.42 * AXIS + q * 0.9 * np.array([-AXIS[1], AXIS[0]])
            strip = LineString([p, p + 9 * e]).buffer(0.09, cap_style="flat").intersection(s["court"])
            floor(d, STONE, strip, COURT + 0.006, gk.hue(STONE, (164, 164, 162)))
        o = GN0 + 8 * 0.33 * UP
        floor(m, STRISCE, s["square"], self.z, step=1.5, o=o - 0.44 * UP, axis=RUN)

    def steps(self):
        m, s = self.m, self.s
        n, t = 8, 0.33
        top = float(np.mean([self.z(*p) for p in self.stair_head()]))
        for i in range(n):
            g = s["stairs"].intersection(half(GN0 + i * t * UP, UP)).intersection(half(GN0 + (i + 1) * t * UP, -UP))
            z = COURT + (top - COURT) * (i + 1) / n
            self.step(g, z, COURT + (top - COURT) * i / n - 0.05)
        n = 17
        p = s["passage"]
        a = [np.array(c) @ SD for c in p.exterior.coords]
        a0, t = min(a), (max(a) - min(a)) / n
        for i in range(n):
            q = SD * (a0 + i * t)
            g = p.intersection(half(q, SD)).intersection(half(q + SD * t, -SD))
            self.step(g, COURT + (self.TOP_S - COURT) * (i + 1) / n, COURT + (self.TOP_S - COURT) * i / n - 0.05)

    def stair_head(self):
        g = self.s["stairs"].intersection(half(GN0 + 8 * 0.33 * UP - 0.02 * UP, UP))
        return np.array(g.exterior.coords)[:-1]

    def step(self, g, z, zb):
        for p in sk._polys(g):
            R = np.array(shapely.geometry.polygon.orient(p).exterior.coords)
            floor(self.m, LASTRE, p, z, (238, 238, 238), axis=RUN)
            band(self.m, GRANITO, R, zb, z, (190, 190, 190))

    # -------------------------------------------------------------- the walls
    def coped(self, P, th, zb, zt, cap=0.13, over=0.05):
        """A wall of dark stone with a granite coping: P its left face on plan, th its thickness to the right; its foot and its top."""
        P, m = np.asarray(P, float), self.m
        zt, zb = np.broadcast_to(np.asarray(zt, float), len(P)), np.broadcast_to(np.asarray(zb, float), len(P))
        for mat, lo, hi, o in ((SCURO, zb, zt - cap, 0.0), (GRANITO, zt - cap, zt, over)):
            L, R = (sk._offset(P, x, closed=False) for x in (-o, th + o))
            band(m, mat, L[::-1], lo[::-1], hi[::-1], zero=COURT)
            band(m, mat, R, lo, hi, zero=COURT)
            for i, away in ((0, P[1]), (-1, P[-2])):
                band(m, mat, [L[i], R[i]], [lo[i]] * 2, [hi[i]] * 2, out=away, zero=COURT)
        for i in range(len(P) - 1):
            m.face(GRANITO, (*L[i], zt[i]), (*L[i + 1], zt[i + 1]), (*R[i + 1], zt[i + 1]), (*R[i], zt[i]), (0, 0, 1), FULL, 3.0)

    def walls(self):
        m = self.m
        # round the court, from the square's corner by the west to the niche; the bench inside
        wd = (W1 - W0) / np.hypot(*(W1 - W0))
        wn = np.array([wd[1], -wd[0]])
        a0 = math.atan2(*(W0 - ROUND)[::-1])
        a1 = math.atan2(*(NICHE - ROUND)[::-1]) % (2 * math.pi) - 0.22
        t = np.linspace(a0 + 0.02, a1, 36)
        ring = lambda r, x=t: ROUND + r * np.stack([np.cos(x), np.sin(x)], -1)
        self.coped(ring(R_IN), R_OUT - R_IN, COURT - 1.7, WALL_TOP)
        b = t[(t > a0 + 0.35) & (t < a1 - 0.35)]
        I, O = ring(R_IN - 0.48, b), ring(R_IN, b)
        for i in range(len(b) - 1):
            for z, up in ((COURT + 0.46, 1), (COURT + 0.34, -1)):
                m.face(GRANITO, (*I[i], z), (*I[i + 1], z), (*O[i + 1], z), (*O[i], z), (0, 0, up), FULL, 3.0)
        band(m, GRANITO, I[::-1], COURT + 0.34, COURT + 0.46)
        for k in range(1, len(b), 5):
            p, e = ring(R_IN - 0.26, b)[k], np.array([math.cos(b[k]), math.sin(b[k])])
            q = np.array([-e[1], e[0]])
            c = [p + x * 0.2 * e + y * 0.12 * q for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            m.ring(GRANITO, c, COURT, COURT + 0.34, (180, 180, 180), 3.0)
        # beside the southern stairs
        X = np.linspace(0, 1, 7)
        P = np.array([S0 + x * (S1 - S0) for x in X]) + 0.2 * SN
        self.coped(P, 0.4, COURT - 1.2, 1184.95 + 0.5 * X)
        # the square: a pier at the head of the stairs, a stone beam on blocks to the west, a parapet to the north
        L = float(np.hypot(*(W1 - W0)))
        self.coped([W0 - 2.3 * wd, W0 + 0.4 * wd], 0.45, COURT - 1.6, WALL_TOP)
        X = np.arange(0.4, L + 0.01, (L - 0.4) / 9)
        P = np.array([W0 + x * wd for x in X])
        self.coped(P, 0.45, 1178.6, [self.z(*p) + 0.09 for p in P], over=0.03)
        for i in range(9):                                         # the beam
            a, b = (W0 + 0.95 * wn + x * wd for x in (X[i] + 0.02, X[i + 1] - 0.02))
            z = [self.z(*p) for p in (a, b)]
            beam(m, STONE_M, (*a, z[0] + 0.47), (*b, z[1] + 0.47), 0.42, 0.3, (158, 157, 153))
            for x in (0.16, 0.84):
                c = a + x * (b - a)
                zc = self.z(*c)
                q = [c + p * 0.24 * wd + r * 0.17 * wn for p, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                m.ring(GRANITO, q, zc - 0.05, zc + 0.33, (190, 190, 190), 3.0)
        N0 = W1
        X = np.linspace(0, 1, 6)
        P = np.array([N0 + x * (N1 - N0) for x in X])
        self.coped(P, 0.5, 1178.6 + 3.0 * X, [self.z(*p) + 0.72 for p in P])

    # -------------------------------------------------------------- the niche
    def niche(self):
        m = self.m
        zt = COURT + 4.3
        mid = math.radians(88)
        op = math.radians(43)
        t = np.linspace(mid + op, mid + 2 * math.pi - op, 33)
        ring = lambda r: NICHE + r * np.stack([np.cos(t), np.sin(t)], -1)
        band(m, CORSI, ring(NR), COURT - 1.2, zt, out=NICHE, zero=COURT)
        ri = NR - 0.42
        I = ring(ri)
        s = 0.0
        for a, b in zip(I[:-1], I[1:]):
            n = NICHE - (a + b) / 2
            L = float(np.hypot(*(b - a)))
            m.face(CORSI, (*a, COURT - 0.1), (*b, COURT - 0.1), (*b, zt), (*a, zt), (*(n / np.hypot(*n)), 0), (225, 225, 225),
                   uvs=[((s + x) / 4.0, (z - COURT) / 2.4) for x, z in ((0, COURT - 0.1), (L, COURT - 0.1), (L, zt), (0, zt))])
            s += L
        for i, q in ((0, -1), (-1, 1)):                           # the two ends of the wall
            e = np.array([-math.sin(t[i]), math.cos(t[i])]) * q
            band(m, CORSI, [ring(ri)[i], ring(NR)[i]], COURT - 0.1, zt, out=ring((ri + NR) / 2)[i] - e, zero=COURT)
        lid = NICHE + (NR + 0.14) * np.stack([np.cos(np.linspace(0, 2 * np.pi, 33)[:-1]), np.sin(np.linspace(0, 2 * np.pi, 33)[:-1])], -1)
        m.prism(STONE, lid, zt, zt + 0.24, gk.hue(STONE, (214, 212, 206)), 2.0, bottom=True)
        m.poly_flat(LASTRE, ring(ri + 0.2), COURT + 0.004, True, FULL, 4.0)
        p = NICHE + np.array([0, -0.62])                          # the seat
        m.box(GRANITO, p[0] - 0.95, p[0] + 0.95, p[1] - 0.45, p[1] + 0.12, COURT + 0.36, COURT + 0.48, FULL, 3.0)
        m.box(GRANITO, p[0] - 0.16, p[0] + 0.16, p[1] - 0.3, p[1] + 0.02, COURT, COURT + 0.36, FULL, 3.0)

    # -------------------------------------------------------------- the fountain
    def fountain(self):
        m, d = self.m, self.d
        c = FOUNTAIN
        z = self.z(*c)
        t = np.linspace(0, 2 * math.pi, 29)[:-1]
        ring = lambda r: c + r * np.stack([np.cos(t), np.sin(t)], -1)
        W = gk.hue(STONE, MARBLE)
        m.ring(STONE, ring(0.78), z - 0.5, z + 0.72, W, 2.0)
        m.ring(STONE, ring(0.62), z + 0.4, z + 0.72, W, 2.0, inward=True)
        for a, b in zip(range(28), [*range(1, 28), 0]):
            O, I = ring(0.78), ring(0.62)
            m.face(STONE, (*O[a], z + 0.72), (*O[b], z + 0.72), (*I[b], z + 0.72), (*I[a], z + 0.72), (0, 0, 1), W, 2.0)
        m.poly_flat(METAL, ring(0.62), z + 0.6, True, (96, 122, 126))
        # two upright slabs with a round eye, the pipe between them
        e = np.array([math.cos(math.radians(108)), math.sin(math.radians(108))])
        n = np.array([-e[1], e[0]])
        for k in (-1, 1):
            o = c + 0.72 * e + (0.09 * k + 0.0) * n
            g = Polygon([(-0.5, z - 0.4), (0.5, z - 0.4), (0.44, z + 2.05), (-0.4, z + 2.1)]).difference(Point(-0.02, z + 1.45).buffer(0.17, 5))
            a = sk.Side(o - 0.5 * n * 0 - 2 * e, o + 2 * e)
            g = shapely.affinity.translate(g, 2.0)
            a.panel(m, STONE, g, W, 0.06, 2.0)
            a.rims(m, STONE, g, W, -0.06, 0.06, 2.0)
            b = sk.Side(a.b, a.a)
            b.panel(m, STONE, shapely.affinity.affine_transform(g, (-1, 0, 0, 1, b.L, 0)), W, 0.06, 2.0)
        f = self.F.W
        d.tube(METAL, [f(*(c + 0.5 * e), z + 1.0), f(*(c + 0.12 * e), z + 0.96)], 0.025, (120, 116, 106), 6)


class Garage:
    """The garages in the bank across the road: the survey has the block of stone, here come its dark mouths and the grass on it."""
    F = MOGNO.frame
    ZLO, ZHI = 1e6, 1e6                                           # cuts nothing
    P = ((20.33, -32.4), (23.7, -22.85))

    def outline(self):
        return Point(22.0, -28.0).buffer(0.1)

    def build(self, atlas, g):
        m, d = self.m, self.d
        s = sk.Side(self.P[1], self.P[0])                         # looks west, to the church
        lo = min(g(p[0] + MOGNO.origin[0] - 0.6, p[1] + MOGNO.origin[1]) for p in self.P) - 0.1
        for a, b in ((0.9, 4.6), (5.3, 9.0)):
            s.fill(d, atlas, "rimessa", box(a, lo, b, 1186.0), 0.03)
            s.box(m, a - 0.25, b + 0.25, 1186.0, 1186.32, FULL, 0.09, -0.05, GRANITO)
            for x in (a - 0.12, b + 0.12):
                s.box(m, x - 0.13, x + 0.13, lo, 1186.0, (214, 214, 214), 0.07, -0.05, GRANITO)
        s.box(m, 0.0, s.L, 1186.98, 1187.12, FULL, 0.12, -0.35, GRANITO)
        floor(m, PRATO, Polygon([(20.5, -32.4), (23.8, -23.0), (28.4, -24.7), (25.9, -34.0), (22.9, -33.1)]), 1187.06)


PARTS = [Chiesa, Piazza, Garage]
