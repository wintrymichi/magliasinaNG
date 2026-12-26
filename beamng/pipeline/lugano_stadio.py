"""The arena of Cornaredo in Lugano and the sports hall beside it, by hand (2026-12-25, michi's choice "6": the stadium,
the USI campus and the funicular of Monte Brè with what stands round them).

The survey has the arena as a ring of plastered houses with rows of windows round an empty yard. The real one opened in
the summer of 2026: a wide flat metal roof on slim columns, open to the sky over the pitch, a concrete plinth with outside
stairs, a skin of upright metal profiles one looks through on three sides, a closed front of metal and glass on the west
side, one ring of seats that goes down from the entrance level, a deeper stand and the lounge on the west side, two video
walls. The old stadium (the west grandstand and the north stand) came down from July 2026 on: it goes here too.

Sources: the survey of the volumes, the published descriptions and measures of the project; no photo of the finished arena is
free, so the details (colours of the seats, kiosks, benches) are an assumption. The real pitch lies 6.8 m under the entrance level; the
ground of the level is flat here, so the pitch lies on it and the entrance level stands 5 m over it, on the plinth. A
gate 6 m wide on the south side leads a car onto the pitch. Names are parodies.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
import shapely
from shapely.geometry import Polygon, box
import bng
import case_kit as kit
import facciate as fc
import lugano_tre as tre
from breno import Frame
from config import LEVEL_NAME
from facciate import Front, STONE, rect

METAL, GRASS, SEATS, RIBS = "mp_kit_metal", "mp_kit_erba", "mp_kit_sedili", "mp_kit_grecata"
CENTRE, NORTH = (7185.0, 3627.6), (7185.0 + 54.2, 3627.6 + 144.7)
U0, U1, V0, V1 = -77.3, 77.3, -54.7, 68.4        # the arena in its frame: u to the north, v to the west
HOLE_U, HOLE_V = 60.0, 40.6                      # half the opening of the roof
AU, AV, R0 = 50.0, 31.0, 7.0                     # half the straight sides of the first row of seats, its corner radius
ROWS, TREAD, RISER, WALL = 11, 0.8, 0.36, 1.0
GATE = (13.0, 19.0)                              # v of the way in for a car, in the south end
ROOF_H, ROOF_T = 6.4, 1.4                        # the roof over the entrance level, its thickness
BAY = 154.6 / 16                                 # m between two columns
CONCRETE, ZINC, DARK = (176, 174, 168), (182, 186, 190), (58, 62, 66)
SILVER = (196, 199, 203)
HALL = [(7267.8, 3687.7), (7159.1, 3729.1), (7179.1, 3781.8), (7192.6, 3776.6), (7189.8, 3768.9), (7285.0, 3732.7)]
OLD = [[(7031, 3680), (7012, 3683), (7030, 3748), (7046, 3762), (7055, 3754)],                      # the west grandstand
       [(7074, 3768), (7083, 3787), (7154, 3762), (7148, 3740)]]                                    # the north stand


def ring(r):
    """The line of a row of seats: a rectangle with round corners of radius r. (points, the length along it, a flag per
    piece: True where the gate goes through). The same number of points, and the same length, for every r."""
    P, S, gate, s = [], [], [], 0.0
    side = lambda a, b, n: [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
    turns = [(AU, -AV, -90), (AU, AV, 0), (-AU, AV, 90), (-AU, -AV, 180)]
    e = lambda c, d: (c[0] + r * math.cos(math.radians(d)), c[1] + r * math.sin(math.radians(d)))
    for i, c in enumerate(turns):
        arc = [e(c, c[2] + 90 * k / 6) for k in range(7)]
        n = turns[(i + 1) % 4]
        if i == 2:                                           # the south end, from the west corner to the east one
            u = arc[-1][0]
            line = [arc[-1], (u, GATE[1]), (u, GATE[0]), e(n, n[2])]
        else:
            line = side(arc[-1], e(n, n[2]), 1)
        for k, p in enumerate(arc):
            P.append(p)
            S.append(s + k * (math.pi / 2 * 11.0) / 6)
            gate.append(False)
        s = S[-1]
        for a, b in zip(line[:-1], line[1:]):
            s += math.dist(a, b)
            if b is not line[-1]:
                P.append(b)
                S.append(s)
                gate.append(False)
        if i == 2:
            gate[-2] = True
    P.append(P[0])
    S.append(s)
    return np.array(P), np.array(S), gate


class Arena:
    F = Frame(CENTRE, NORTH)
    ZLO, ZHI = 285.0, 325.0

    def outline(self):
        return box(U0 - 1.8, V0 - 1.8, U1 + 1.8, V1 + 1.8)

    def loft(self, mesh, mat, A, B, za, zb, n, col, uv):
        """The faces between two rows A and B (ring()), at the heights za and zb. n: the way they look, up or in."""
        for i, skip in enumerate(A[2]):
            if skip:
                continue
            a, b, c, d = A[0][i], A[0][i + 1], B[0][i + 1], B[0][i]
            m = -(a + b + c + d)
            m = m / max(np.hypot(*m), 1e-6)
            nf = (0, 0, 1) if n == "up" else (m[0], m[1], 0.25 if n == "back" else 0)
            s, t = A[1][i], A[1][i + 1]
            mesh.face(mat, (*a, za), (*b, za), (*c, zb), (*d, zb), nf, col, uvs=uv(s, t))

    def build(self, A, g):
        m, d = self.m, self.d
        inside = [g(*self.F.W(u, v, 0)[:2]) for u in range(-60, 61, 4) for v in range(-46, 47, 4)]
        self.P = P = max(inside) + 0.06
        self.C = C = P + WALL + RISER * ROWS
        self.pitch(P)
        self.bowl(C, P)
        self.gate(g, P, C)
        self.floor_and_roof(C, g)
        self.skin(A, g, C)
        self.west(A, g, C, P)
        self.things(A, g, C, P)

    # -------------------------------------------------------------- the pitch
    def pitch(self, P):
        m, d = self.m, self.d
        W = ring(R0)[0][:-1]
        field = Polygon(W)
        n = 14
        for i in range(-1, n + 1):                           # mown stripes across the pitch
            a, b = -52.5 + i * 105 / n, -52.5 + (i + 1) * 105 / n
            a, b = (-60 if i < 0 else a), (60 if i == n else b)
            tre.slab(m, GRASS, field.intersection(box(a, -40, b, 40)), P, (255, 255, 255) if i % 2 else (214, 222, 206), 4.0)
        z, w = P + 0.03, 0.12
        line = lambda poly: tre.slab(d, STONE, poly, z, (244, 246, 242), 2.0)
        frame = lambda u0, u1, v0, v1: line(box(u0, v0, u1, v1).difference(box(u0 + w, v0 + w, u1 - w, v1 - w)))
        frame(-52.5, 52.5, -34, 34)
        line(box(-w / 2, -34, w / 2, 34))
        circle = shapely.Point(0, 0).buffer(9.15, quad_segs=14)
        line(circle.difference(shapely.Point(0, 0).buffer(9.15 - w, quad_segs=14)))
        line(shapely.Point(0, 0).buffer(0.15))
        for s in (-1, 1):
            a = lambda k: sorted((s * 52.5, s * (52.5 - k)))
            frame(*a(16.5), -20.16, 20.16)
            frame(*a(5.5), -9.16, 9.16)
            c = shapely.Point(s * 41.5, 0)
            line(c.buffer(0.15))
            arc = c.buffer(9.15, quad_segs=14).difference(c.buffer(9.15 - w, quad_segs=14))
            line(arc.difference(box(*((36.0, -20, 60, 20) if s > 0 else (-60, -20, -36.0, 20)))))
            self.goal(s, P)

    def goal(self, s, P):
        d, W = self.d, self.F.W
        a, b, h = s * 52.5, s * 54.6, 2.44
        white = (244, 244, 244)
        for v in (-3.72, 3.72):
            d.tube(METAL, [W(a, v, P), W(a, v, P + h + 0.06)], 0.06, white, k=6)
            d.tube(METAL, [W(a, v, P + h), W(a + s * 0.9, v, P + h), W(b, v, P)], 0.03, white, k=4)
        d.tube(METAL, [W(a, -3.72, P + h), W(a, 3.72, P + h)], 0.06, white, k=6)
        for p, q in (((a + s * 0.9, h), (b, 0)), ((a, h), (a + s * 0.9, h))):
            d.face("mp_kit_rete", (p[0], -3.72, P + p[1]), (p[0], 3.72, P + p[1]), (q[0], 3.72, P + q[1]), (q[0], -3.72, P + q[1]),
                   (s, 0, 0.3), (255, 255, 255), uvs=[(0, 0), (3.7, 0), (3.7, 1.2), (0, 1.2)])
        for v in (-3.72, 3.72):
            d.face("mp_kit_rete", (a, v, P), (b, v, P), (a + s * 0.9, v, P + h), (a, v, P + h), (0, 1, 0), (255, 255, 255),
                   uvs=[(0, 0), (1, 0), (0.45, 1.2), (0, 1.2)])

    # -------------------------------------------------------------- the seats
    def bowl(self, C, P):
        m, d = self.m, self.d
        flat = lambda s, t: [(s / 2, 0), (t / 2, 0), (t / 2, 0.4), (s / 2, 0.4)]
        for k in range(ROWS):
            a, b = ring(R0 + TREAD * k), ring(R0 + TREAD * (k + 1))
            z = P + WALL + RISER * k
            self.loft(m, STONE, a, a, z - (RISER if k else WALL + 0.3), z, "in", CONCRETE, flat)
            self.loft(m, STONE, a, b, z, z, "up", (188, 186, 180), flat)
            v = (k % 4) / 4
            pan = lambda s, t: [(s / 16, v + 0.005), (t / 16, v + 0.005), (t / 16, v + 0.09), (s / 16, v + 0.09)]
            back = lambda s, t: [(s / 16, v + 0.1), (t / 16, v + 0.1), (t / 16, v + 0.245), (s / 16, v + 0.245)]
            p, q, r = (ring(R0 + TREAD * k + x) for x in (0.32, 0.68, 0.76))
            self.loft(d, SEATS, p, q, z + 0.42, z + 0.40, "up", (255, 255, 255), pan)
            self.loft(d, SEATS, q, r, z + 0.42, z + 0.84, "back", (255, 255, 255), back)
        e = ring(R0 + TREAD * ROWS)
        self.loft(m, STONE, e, e, C - RISER, C, "in", CONCRETE, flat)

    def gate(self, g, P, C):
        """The way in for a car: the floor from the ground outside to the pitch, two walls, the rail over it."""
        m, d = self.m, self.d
        us = [U0 - 5.0, U0 - 0.5, *np.linspace(U0 + 2, -57.0, 9)]
        out = max(g(*self.F.W(U0 - 5, v, 0)[:2]) for v in GATE)
        zs = []
        for u in us:
            t = (u - us[0]) / (us[-1] - us[0])
            low = max(g(*self.F.W(u + k, v, 0)[:2]) for v in np.linspace(*GATE, 5) for k in (-1.2, 0, 1.2))
            zs.append(max(out + 0.02 + (P - out - 0.02) * t, low + 0.04))
        zs[-1] = P
        for a, b, za, zb in zip(us[:-1], us[1:], zs[:-1], zs[1:]):
            m.face(STONE, (a, GATE[0], za), (b, GATE[0], zb), (b, GATE[1], zb), (a, GATE[1], za), (0, 0, 1), (128, 126, 122), 2.0)
        lo = min(zs) - 0.6
        for v, s in ((GATE[0], 1), (GATE[1], -1)):
            for k in range(ROWS):
                a, b = -57.0 - TREAD * (k + 1), -57.0 - TREAD * k
                m.wall(STONE, (a, v), (b, v), lo, P + WALL + RISER * k, (0, s), CONCRETE, 2.0)
            m.wall(STONE, (U0, v), (-57.0 - TREAD * ROWS, v), lo, C, (0, s), CONCRETE, 2.0)
            top = [(-57.0 - TREAD * (k + 0.5), P + WALL + RISER * k + 1.0) for k in range(ROWS)]
            W = self.F.W
            d.tube(METAL, [W(top[0][0], v, top[0][1]), W(top[-1][0], v, top[-1][1])], 0.03, SILVER, k=4)
            for u, z in top[::3]:
                d.tube(METAL, [W(u, v, z - 1.0), W(u, v, z)], 0.025, SILVER, k=4)
        x = -57.0 - TREAD * ROWS
        m.face(STONE, (x, GATE[0], C - 0.35), (x, GATE[1], C - 0.35), (x, GATE[1], C), (x, GATE[0], C), (1, 0, 0), CONCRETE, 2.0)
        m.face(STONE, (x, GATE[0], C - 0.35), (x, GATE[1], C - 0.35), (U0, GATE[1], C - 0.35), (U0, GATE[0], C - 0.35), (0, 0, -1), CONCRETE, 2.0)
        tre.rail(d, [(x - 0.1, GATE[0]), (x - 0.1, GATE[1])], C)

    # -------------------------------------------------------------- the entrance level, the roof
    def floor_and_roof(self, C, g):
        m, d = self.m, self.d
        shell = box(U0, V0, U1, V1)
        tre.slab(m, STONE, shell.difference(Polygon(ring(R0 + TREAD * ROWS)[0][:-1])), C, (170, 169, 166), 2.0)
        lo, hi = C + ROOF_H, C + ROOF_H + ROOF_T
        full = box(U0 - 1.2, V0 - 1.2, U1 + 1.2, V1 + 1.2)
        sky = box(-HOLE_U, -HOLE_V, HOLE_U, HOLE_V)
        roof = full.difference(sky)
        tre.slab(d, RIBS, roof, lo + 0.45, (214, 216, 218), 1.6, up=False)
        tre.slab(m, RIBS, roof, hi, ZINC, 1.6)
        for poly, inward in ((full, False), (sky, True)):
            pts = np.array(poly.exterior.coords)[:-1]
            m.ring(METAL, pts, lo + 0.45, hi + 0.12, ZINC, 2.0, inward=inward)
            d.ring(METAL, pts, lo + 0.45, lo + 0.62, DARK, 2.0, inward=inward)
        beam = (132, 136, 140)
        for i in range(17):                                  # the beams and the columns under them, east and west
            u = U0 + 0.6 + i * (U1 - U0 - 1.2) / 16
            for a, b in ((V0 - 0.9, -HOLE_V - 0.1), (HOLE_V + 0.1, V1 + 0.9)):
                d.box(METAL, u - 0.13, u + 0.13, a, b, lo, lo + 0.46, beam, skip=("+z",))
            for v in (V0 + 0.9, -48.6, 48.6):
                m.box(METAL, u - 0.12, u + 0.12, v - 0.12, v + 0.12, C, lo, SILVER, skip=("-z", "+z"))
        for i in range(1, 12):
            v = V0 + 0.6 + i * (V1 - V0 - 1.2) / 12
            for s in (-1, 1):
                if abs(v) < HOLE_V:
                    d.box(METAL, *sorted((s * (HOLE_U + 0.1), s * (U1 + 0.9))), v - 0.13, v + 0.13, lo, lo + 0.46, beam, skip=("+z",))
                for u in (s * (U1 - 0.9), s * 67.6):
                    m.box(METAL, u - 0.12, u + 0.12, v - 0.12, v + 0.12, C, lo, SILVER, skip=("-z", "+z"))
        for u in np.arange(-56, 57, 8.0):                    # the floodlights on the edge over the pitch
            for v in (-HOLE_V + 0.35, HOLE_V - 0.35):
                d.box(METAL, u - 1.3, u + 1.3, v - 0.18, v + 0.18, lo + 0.2, lo + 0.62, (240, 242, 238))
        for a, b in ((V0 + 1, -HOLE_V - 1.5), (HOLE_V + 1.5, V1 - 1)):
            for u0 in np.arange(U0 + 2, U1 - 12, 19.0):
                m.pv_rows(u0, u0 + 17.0, a, b, hi, int((b - a) / 1.75))
        for s in (-1, 1):
            for v0 in np.arange(-HOLE_V, HOLE_V - 14, 16.0):
                a, b = sorted((s * (HOLE_U + 1.5), s * (U1 - 1)))
                m.pv_rows(a, b, v0 + 1, v0 + 15, hi, 7)

    # -------------------------------------------------------------- the skin
    def stairs(self):
        """The outside stairs: (side, middle, width); side 's' and 'n' along v, 'w' and 'e' along u."""
        return [("s", -22.0, 22.0), ("w", -46.0, 16.0), ("w", 46.0, 16.0), ("n", 30.0, 14.0)]

    def frames(self):
        """The four fronts with the outside on the left: name -> (frame, length, a place along the side to u of its front)."""
        W = lambda u, v: tuple(self.F.W(u, v, 0)[:2])
        return {"w": (Frame(W(U0, V1), W(U1, V1)), U1 - U0, lambda x: x - U0), "n": (Frame(W(U1, V1), W(U1, V0)), V1 - V0, lambda x: V1 - x),
                "e": (Frame(W(U1, V0), W(U0, V0)), U1 - U0, lambda x: U1 - x), "s": (Frame(W(U0, V0), W(U0, V1)), V1 - V0, lambda x: x - V0)}

    def skin(self, A, g, C):
        m, d = self.m, self.d
        keep = m.F
        for name, (F, L, at) in self.frames().items():
            m.F = d.F = F
            low = min(g(*F.W(u, 1.0, 0)[:2]) for u in np.linspace(0, L, 24)) - 0.8
            cut = []
            if name == "s":
                a, b = at(GATE[0]), at(GATE[1])
                cut = [(a, b)]
                for p, q in ((0, a), (b, L)):
                    m.wall(STONE, (p, 0), (q, 0), low, C, (0, 1), CONCRETE, 2.0)
                m.wall(STONE, (a, 0), (b, 0), C - 0.5, C, (0, 1), CONCRETE, 2.0)
                d.box(METAL, a - 0.15, b + 0.15, 0, 0.12, C - 0.62, C - 0.45, DARK)
            else:
                m.wall(STONE, (0, 0), (L, 0), low, C, (0, 1), CONCRETE, 2.0)
            for z in np.arange(C - 1.0, low + 0.8, -1.0):    # the joints of the formwork
                for p, q in tre.gaps(0, L, cut):
                    d.box(STONE, p, q, 0, 0.012, z - 0.02, z, (128, 126, 120), 2.0, skip=("-v", "-z"))
            d.box(METAL, -0.1, L + 0.1, -0.3, 0.12, C - 0.02, C + 0.14, DARK, skip=("-z",)) if name != "w" else None
            doors = [(at(c) - w / 2 + 0.6, at(c) + w / 2 - 0.6) for s, c, w in self.stairs() if s == name]
            for s, c, w in self.stairs():
                if s == name:
                    tre.stair(m, d, at(c), w, 0.0, C, g)
            if name == "w":
                continue
            lo = C + ROOF_H + 0.45
            for p, q in tre.gaps(0, L, doors):
                for u in np.arange(p + 0.05, q, 0.6):        # the profiles, turned a little by turns
                    i = int(round(u / 0.6))
                    d.box(METAL, u - 0.04, u + 0.04, -0.28 if i % 3 else -0.42, 0.06, C + 0.1, lo, SILVER if i % 2 else (168, 172, 178),
                          skip=("-z", "+z"))
                m.box(METAL, p, q, -0.36, -0.3, C, C + 1.05, (120, 126, 130), skip=("-z",))
                d.box(METAL, p, q, -0.16, -0.08, C + 3.1, C + 3.2, DARK)
            for a, b in doors:
                for u in (a, b):
                    m.box(METAL, u - 0.15, u + 0.15, -0.5, 0.3, C, lo, DARK, skip=("-z", "+z"))
                d.box(METAL, a, b, -0.5, 0.3, C + 3.4, C + 3.7, DARK)
            f = Front(m, d, A, L, low, C)
            if name in "sn":
                f.sign("arena", at(-22.0 if name == "s" else -20.0), C + 4.0, 17.0, 1.7, v=0.1)
            if name == "e":                                  # doors of the stores in the plinth on Via Ciani
                for u in np.arange(12, L - 8, 19.3):
                    G = g(*F.W(u, 1.0, 0)[:2])
                    d.picture("mp_kit_atlas", u, 0, G + 0.02, 4.0, min(3.6, C - G - 0.6), "+v", A, "portone", off=0.03)
                f.sign("arena", L / 2, C - 2.6, 17.0, 1.7, v=0.02)
        m.F = d.F = keep

    def west(self, A, g, C, P):
        """The stand of the west side with the lounge over it and the closed front on the square."""
        m, d = self.m, self.d
        lo = C + ROOF_H + 0.45
        keep, w = m.F, 45.0
        z = C
        for k in range(5):                                   # the upper rows
            z = C + 0.9 + 0.42 * k
            a = 49.6 + 0.85 * k
            m.face(STONE, (-w, a, z - (0.42 if k else 0.9)), (w, a, z - (0.42 if k else 0.9)), (w, a, z), (-w, a, z), (0, -1, 0), CONCRETE, 2.0)
            m.face(STONE, (-w, a, z), (w, a, z), (w, a + 0.85, z), (-w, a + 0.85, z), (0, 0, 1), (188, 186, 180), 2.0)
            v = (k % 4) / 4
            for p, q, s, t, zz in ((a + 0.35, a + 0.72, 0.005, 0.09, (0.42, 0.40)), (a + 0.72, a + 0.8, 0.1, 0.245, (0.42, 0.88))):
                d.face(SEATS, (-w, p, z + zz[0]), (w, p, z + zz[0]), (w, q, z + zz[1]), (-w, q, z + zz[1]), (0, -1, 0.5), (255, 255, 255),
                       uvs=[(0, v + s), (w / 8, v + s), (w / 8, v + t), (0, v + t)])
        back = 49.6 + 0.85 * 5
        for u, s in ((-w, -1), (w, 1)):
            for k in range(5):
                m.wall(STONE, (u, 49.6 + 0.85 * k), (u, 49.6 + 0.85 * (k + 1)), C, C + 0.9 + 0.42 * k, (s, 0), CONCRETE, 2.0)
        m.wall(METAL, (w, back), (-w, back), C, z, (0, -1), DARK)
        m.curtain(A, "lounge", -w, w, z, lo, back, "-v", bay=3.0)
        for u, s in ((-60.0, -1), (60.0, 1)):                # the ends of the closed part
            m.wall(RIBS, (u, back), (u, V1), C, lo, (s, 0), SILVER, 1.6)
        for a, b in ((-60.0, -w), (w, 60.0)):
            m.curtain(A, "vetrata", a, b, C, C + 3.2, back, "-v", bay=3.0)
            m.wall(RIBS, (a, back), (b, back), C + 3.2, lo, (0, -1), SILVER, 1.6)
        F, L, at = self.frames()["w"]
        m.F = d.F = F
        f = Front(m, d, A, L, C, lo)
        doors = [(at(c) - 5.0, at(c) + 5.0) for s, c, _ in self.stairs() if s == "w"]
        n = 32
        mid = [(i + 0.5) * L / n for i in range(n)]
        low = [(rect(u, C + 0.05, L / n - 0.5, 2.8), "vetrata") for u in mid]
        high = [(rect(u, C + 3.7, L / n - 0.14, 1.9), "nastro") for u in mid]
        f.wall(C, lo, SILVER, RIBS, low + high, tile=1.6)
        for a, b in doors:                                   # the porches over the two entrances
            d.box(METAL, a, b, fc.DEPTH, fc.DEPTH + 2.2, C + 3.05, C + 3.3, DARK)
        for zz, h in ((C + 3.0, 0.18), (C + 5.75, 0.14)):
            d.box(METAL, 0, L, 0, fc.DEPTH + 0.1, zz, zz + h, DARK, skip=("-v",))
        for i in range(n + 1):
            d.box(METAL, i * L / n - 0.05, i * L / n + 0.05, fc.DEPTH, fc.DEPTH + 0.16, C + 3.6, C + 5.75, (150, 154, 158), skip=("-v",))
        f.sign("arena", L / 2, C - 3.1, 24.0, 2.4, v=0.03)
        m.F = d.F = keep

    # -------------------------------------------------------------- what stands in it
    def things(self, A, g, C, P):
        m, d = self.m, self.d
        ads = ["pub_%d" % i for i in range(8)]
        k = 0
        for v, side in ((35.8, "-v"), (-35.8, "+v")):        # the boards round the pitch
            for u in np.arange(-50, 50, 10.0):
                d.box(METAL, u, u + 9.96, v - 0.06, v + 0.06, P, P + 0.92, DARK, skip=("-z",))
                if not (v > 0 and abs(u + 5) < 16):
                    d.picture("mp_kit_atlas", u + 5, v + (0.06 if side == "+v" else -0.06), P + 0.04, 9.9, 0.84, side, A, ads[k % 8])
                k += 1
        for s in (-1, 1):
            for v in (-28.0, -18.0, 8.0, 22.0) if s > 0 else (-28.0, -18.0, 7.0, 25.0):
                d.box(METAL, *sorted((s * 55.6, s * 55.72)), v - 4.98, v + 4.98, P, P + 0.92, DARK, skip=("-z",))
                d.picture("mp_kit_atlas", s * 55.6, v, P + 0.04, 9.9, 0.84, "-u" if s > 0 else "+u", A, ads[k % 8])
                k += 1
            u = s * 9.0                                      # the benches of the two teams
            m.box(METAL, u - 4, u + 4, 37.35, 37.45, P, P + 2.1, (70, 76, 82), skip=("-z",))
            m.box(METAL, u - 4, u + 4, 36.2, 37.45, P + 2.1, P + 2.18, (210, 214, 218))
            d.box(METAL, u - 3.8, u + 3.8, 36.8, 37.3, P + 0.35, P + 0.5, (36, 38, 40))
            for x in (u - 4, u + 4):
                d.box(METAL, x - 0.03, x + 0.03, 36.25, 37.4, P, P + 2.1, (150, 160, 166))
            a = s * 67.0                                     # the video walls over the two ends
            m.box(METAL, *sorted((a, a + s * 0.5)), -7.2, 7.2, C + 2.2, C + 6.5, (30, 32, 34))
            d.picture("mp_kit_schermo", a, 0, C + 2.35, 14.0, 4.0, "-u" if s > 0 else "+u", A, "schermo", off=0.03)
            for v in (-7, 7):
                m.box(METAL, *sorted((a, a + s * 0.3)), v - 0.15, v + 0.15, C, C + 2.2, DARK, skip=("-z",))
        for i, (u0, v0) in enumerate([(73.2, -26), (73.2, -8), (73.2, 10), (-73.2, -44), (-73.2, 2), (-73.2, 38)]):
            s = 1 if u0 > 0 else -1                          # kiosks and toilets of the entrance level
            a, b = sorted((u0 - s * 1.6, u0 + s * 1.6))
            m.box(METAL, a, b, v0 - 4.5, v0 + 4.5, C, C + 3.0, (66, 70, 74), skip=("-z",))
            d.picture("mp_kit_atlas", a if s > 0 else b, v0, C + 0.05, 8.6, 2.85, "-u" if s > 0 else "+u", A, "chiosco_%d" % (i % 2), off=0.03)
        for u0 in (-50, -20, 20, 50):
            m.box(METAL, u0 - 4.5, u0 + 4.5, V0 + 1.3, V0 + 3.6, C, C + 3.0, (66, 70, 74), skip=("-z",))
            d.picture("mp_kit_atlas", u0, V0 + 3.6, C + 0.05, 8.6, 2.85, "+v", A, "chiosco_%d" % (u0 > 0), off=0.03)


class Hall:
    """The sports hall north of the arena: the same concrete, metal and glass, closed."""
    F = Frame(HALL[1], HALL[0])
    ZLO, ZHI = 285.0, 325.0

    def outline(self):
        return Polygon([tuple(np.ravel(self.F.uv(np.array([*p, 0.0])))) for p in HALL]).buffer(1.6, join_style="mitre")

    def build(self, A, g):
        m, d = self.m, self.d
        keep, top = self.F, 306.6
        ground = [g(*p) for p in HALL]
        G = max(ground)
        for k, (F, L) in enumerate(tre.sides(HALL)):
            m.F = d.F = F
            f = Front(m, d, A, L, min(ground) - 0.8, top)
            glazed = L > 40 or k == 1
            n = max(1, int((L - 3) / 5.2))
            us = [1.5 + (i + 0.5) * (L - 3) / n for i in range(n)]
            holes = [(rect(u, G + 0.5, 4.3, 3.0), "vetrata") for u in us] if glazed else []
            f.wall(f.z0, G + 4.0, CONCRETE, STONE, holes)
            strip = [(rect(u, top - 3.4, 4.9, 1.5), "nastro") for u in us] if glazed else []
            f.wall(G + 4.0, top, SILVER, RIBS, strip, tile=1.6)
            d.box(METAL, -0.1, L + 0.1, 0, fc.DEPTH + 0.12, G + 3.9, G + 4.1, DARK, skip=("-v",))
            d.box(METAL, -0.5, L + 0.5, 0, fc.DEPTH + 0.6, top - 0.1, top + 0.8, ZINC, skip=("-v",))
            if L > 100:
                f.sign("pala", f.x(0.5), G + 5.2, 22.0, 2.0, v=fc.DEPTH)
            if 50 < L < 60:
                f.sign("pala", f.x(0.5), G + 5.2, 22.0, 2.0, v=fc.DEPTH)
        m.F = d.F = keep
        P = [tuple(np.ravel(self.F.uv(np.array([*p, 0.0])))) for p in HALL]
        tre.slab(m, RIBS, Polygon(P), top + 0.55, ZINC, 1.6)
        for u0 in np.arange(8, 96, 19.0):
            m.pv_rows(u0, u0 + 17, 4, 40, top + 0.55, 18)


# ------------------------------------------------------------------ pictures
def seats(rng):
    """16 m of seats, four rows by turns: under each row its seats from above, over them the backs; the aisle is clear."""
    im = Image.new("RGBA", (2048, 256), (40, 42, 44, 0))
    d = ImageDraw.Draw(im)
    for r in range(4):
        y0 = 256 - 64 * (r + 1)
        n = 29
        for i in range(n):
            x = 90 + i * 66.2
            white = rng.random() < 0.3
            c = (222, 224, 224, 255) if white else (34, 36, 40, 255)
            e = tuple(int(k * 0.78) for k in c[:3]) + (255,)
            d.rounded_rectangle([x, y0 + 1, x + 58, y0 + 37], 9, fill=c, outline=e, width=3)
            d.rectangle([x, y0 + 40, x + 58, y0 + 63], fill=e)
    return im


def turf(rng):
    n = 512
    base = np.zeros((n, n, 3)) + (74, 116, 50)
    fine = rng.normal(0, 15, (n, n, 1))
    soft = np.asarray(Image.fromarray((rng.random((16, 16)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float)[..., None]
    return Image.fromarray(np.clip(base + fine + (soft - 128) * 0.09, 0, 255).astype(np.uint8))


def ribs():
    """1.6 m of box profile sheet, eight ribs, light from the left."""
    x = np.arange(512) % 64
    v = np.where(x < 24, 226, np.where(x < 32, 176, np.where(x < 56, 208, 248))).astype(np.uint8)
    return Image.fromarray(np.repeat(np.repeat(v[None, :, None], 64, 0), 3, 2))


def net():
    im = Image.new("RGBA", (256, 256), (236, 238, 238, 0))
    d = ImageDraw.Draw(im)
    for k in range(0, 256, 32):
        d.rectangle([k, 0, k + 4, 256], fill=(236, 238, 238, 255))
        d.rectangle([0, k, 256, k + 4], fill=(236, 238, 238, 255))
    return im


def pictures(A, rng):
    A.put("arena", kit.letters("AGLIO ARENA", 1400, 140, (0, 0, 0, 0), (250, 250, 250, 255), kit.INTER_BL, 132, spacing=14))
    A.put("vetrata", kit.curtain_cell(300, 200, rng, frame=(60, 64, 68), mull=3, base=(52, 66, 74), sky=44, inside=kit.office_inside))
    A.put("nastro", kit.curtain_cell(300, 120, rng, frame=(60, 64, 68), mull=2, base=(58, 76, 88), sky=56))
    A.put("pala", kit.letters("PALA RAIFFBEISEN", 1400, 127, (0, 0, 0, 0), (40, 44, 50, 255), kit.INTER_BL, 112, spacing=8))
    A.put("lounge", kit.curtain_cell(330, 380, rng, frame=(44, 48, 52), mull=2, trans=0.12, base=(70, 64, 56), sky=20, inside=kit.office_inside))
    boards = [("AGLIO", (232, 232, 226), (120, 40, 110)), ("MIGRUS", (238, 110, 24), (255, 255, 255)), ("coup", (244, 244, 244), (222, 70, 20)),
              ("RAIFFBEISEN", (206, 30, 34), (255, 255, 255)), ("SOKAR", (30, 60, 130), (255, 255, 255)), ("FLAP", (244, 244, 240), (30, 90, 60)),
              ("Gazzosa del Nonno", (250, 214, 60), (60, 60, 60)), ("KRAI", (228, 32, 36), (255, 255, 255))]
    for i, (s, bg, fg) in enumerate(boards):
        A.put("pub_%d" % i, kit.letters(s, 1000, 84, bg + (255,), fg + (255,), kit.INTER_BL, 66, spacing=6))
    im = Image.new("RGBA", (980, 280), (12, 16, 24, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 980, 60], fill=(120, 40, 110))
    kit.ctext(d, (0, 0, 980, 60), "AGLIO ARENA", kit.font(kit.INTER_BL, 40), (255, 255, 255), spacing=8)
    kit.ctext(d, (30, 70, 330, 270), "LUGANA", kit.font(kit.INTER_B, 56), (240, 240, 240))
    kit.ctext(d, (330, 70, 650, 270), "3 : 2", kit.font(kit.INTER_BL, 130), (255, 214, 60))
    kit.ctext(d, (650, 70, 950, 270), "OSPITI", kit.font(kit.INTER_B, 56), (240, 240, 240))
    A.put("schermo", im)
    for i, (name, c) in enumerate((("BRATWURSTEL", (214, 60, 40)), ("BIRRA & GAZZOSA", (40, 104, 84)))):
        im = Image.new("RGBA", (860, 285), (62, 66, 70, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 860, 66], fill=c)
        kit.ctext(d, (0, 0, 860, 66), name, kit.font(kit.INTER_BL, 46), (255, 255, 255), spacing=5)
        d.rectangle([30, 82, 830, 190], fill=(236, 214, 160))
        for k in range(14):
            x = int(rng.integers(40, 790))
            d.rectangle([x, 128 + int(rng.integers(0, 24)), x + 26, 190], fill=tuple(int(q) for q in rng.integers(60, 220, 3)))
        for x in (60, 330, 600):
            d.rectangle([x, 90, x + 200, 118], fill=(40, 42, 46))
        d.rectangle([20, 190, 840, 206], fill=(206, 208, 208))
        d.rectangle([20, 206, 840, 285], fill=(84, 88, 92))
        A.put("chiosco_%d" % i, im)
    im = Image.new("RGBA", (300, 270), (92, 98, 104, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 270, 27):
        d.rectangle([0, y, 300, y + 3], fill=(70, 74, 80))
    d.rectangle([0, 0, 299, 269], outline=(48, 50, 54), width=6)
    A.put("portone", im)


def textures():
    rng = np.random.default_rng(2026)
    A = tre.atlas(rng, pictures)
    f = fc.files(rng)
    f.pop("fiori")
    f.pop("bugnato")
    return {**f, "erba": turf(rng), "sedili": seats(rng), "grecata": ribs(), "rete": net()}, A


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    mat = lambda k, tex=None, **kw: bng.material(f"mp_{group}_{k}", color_map=t + (tex or k) + ".png", **kw)
    return [m for m in fc.materials(group, rel) if not m["name"].endswith(("_fiori", "_bugnato"))] + [
        mat("erba", roughness=0.95, vert_color=True, ground_type="GRASS"),
        mat("sedili", roughness=0.5, alpha_test=110, double_sided=True, ground_type="METAL"),
        mat("grecata", roughness=0.4, metallic=0.35, vert_color=True, ground_type="METAL"),
        mat("rete", roughness=0.8, alpha_test=90, double_sided=True, ground_type="METAL"),
        mat("schermo", "atlas", roughness=0.3, ground_type="METAL", detail=tre.glow(t + "atlas.png"))]


PARTS = [Arena, Hall, *[tre.clear(f"Vecchio{i}", P, 285.0, 325.0) for i, P in enumerate(OLD)]]


def stadio_step(root, report=None):
    return kit.run_step("lugano_stadio", PARTS, textures, root, report, origin_z=296.0, near=130.0, mats=materials)


def no_trees():
    F, a = Arena.F, []
    for u0, v0, u1, v1 in ((U0 - 16, GATE[0] - 2, U0, GATE[1] + 2), (U0 - 12, -35, U0, -9), (U1, 21, U1 + 12, 39), (-56, V1, -36, V1 + 12),
                           (36, V1, 56, V1 + 12)):           # before the gate, on the outside stairs
        a.append(Polygon([F.W(*p, 0)[:2] for p in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]))
    return [tre.area_of(Arena()), tre.area_of(Hall()), *a]
