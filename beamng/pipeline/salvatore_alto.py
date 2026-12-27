"""The upper half of Monte San Salvatore by hand (step "san_salvatore"): the change of cars at Pazzallo and the summit with
its station, the restaurant, the hall and the mast of the transmitter, the church with the roof terrace, the railings.
Places from the orthophoto and the survey, looks from free photos (docs/paradiso_foto.md). Names on signs are parodies."""
import json
import math
import os

import bng
import gottardo_kit as gk
import numpy as np
import salvatore_figure as figure
import shapely
import stazioni_kit as sk
from breno import Frame
from case_kit import Ground, Mesh
from config import LEVEL_NAME
from salvatore_basso import carrozza
from salvatore_kit import (ATLAS, CONCRETE, CUT, GLASS, LINE2, MASON, METAL, PAVE, PLASTER, SHEET, SMOOTH, TILES, WOOD, LineString, Polygon, Side, bars_rail, beam, box,
                           flat_block, gg, glass_rail, hue, on_line, pl, place, rect, shutters, slab, steps, windows)
from stazioni_kit import arch

WHITE, CREAM, RED, BROWN = (240, 238, 232), (236, 226, 186), (186, 36, 42), (74, 54, 46)
GREEN, YELLOW, GREY = (36, 60, 50), (232, 190, 40), (150, 146, 138)
GALV = (182, 188, 192)


def rail(m, d, pts, z, h=1.1, step=0.0, k=2, posts=2.0):
    """The railing of the funicular: green posts and bars under a yellow hand rail."""
    zf = z if callable(z) else (lambda u, v: z)
    bars_rail(m, d, pts, lambda u, v: zf(u, v), h - 0.09, GREEN, step, posts, k)
    for a, b in zip(pts[:-1], pts[1:]):
        L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        n = max(1, int(round(L / posts)))
        for i in range(n):
            p, q = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (i / n, (i + 1) / n)]
            beam(m, (*p, zf(*p) + h - 0.04), (*q, zf(*q) + h - 0.04), 0.09, 0.09, YELLOW)


def turned(base, a, b):
    """The base class with its own frame along a -> b (level coordinates)."""
    F_ = Frame(a, b)

    class Turned(base):
        F = F_

        def build(self, A, g):
            self.g = lambda u, v: g(*F_.W(u, v, 0)[:2])
            self.world, self.A = g, A
            self.draw(self.m, self.d, A)
    return Turned


# ================================================================== Pazzallo
PAZ = (5975.0, -830.0)
PCasa, PCosa, puv = place(PAZ, 480.0, 507.0)


class CasaPazzallo(PCasa):
    """The white house with the red shutters over the track."""
    P = puv((5981.7, -821.4), (5984.5, -810.6), (5990.6, -812.1), (5987.7, -823.0))
    GROW = 0.7

    def draw(self, m, d, A):
        P = gk.ccw(self.P)
        roof = gk.gable(P, np.subtract(self.P[1], self.P[0]), 495.7, 498.3, 0.55)
        S = gk.sides(P)
        ops, sh = {}, []
        for i, s in enumerate(S):
            gz = max(self.g(*s.uv(x, 0.5)) for x in (0.4, s.L / 2, s.L - 0.4))
            if s.L > 9 and s.n[0] < 0:                                # the front over the track
                o = windows(s, 493.15, 3, 0.95, 1.45, "p_fin") + [(rect(s.L * 0.5, 489.95, 1.0, 2.1), "p_scuro"), (rect(s.L * 0.18, 490.3, 0.95, 1.4), "p_fin"), (rect(s.L * 0.82, 490.3, 0.95, 1.4), "p_fin")]
            elif s.L > 9:
                o = [q for q in windows(s, 493.3, 3, 0.9, 1.3, "p_fin") if 493.0 > gz]
            else:
                o = [(rect(s.L * 0.5, 493.2, 0.95, 1.4), "p_fin")] if gz < 492.8 else []
            ops[i] = o
            sh.append((s, o))
        gk.house(m, d, A, P, min(self.g(*q) for q in P) - 1.0, roof, WHITE, ops, reveal=0.18, sills=(206, 202, 192))
        for s, o in sh:
            shutters(d, s, o, RED, ("p_fin",))
        roof.build(m, TILES, (190, 128, 104), th=0.16, trim=(110, 80, 66), soffit=(200, 190, 176))
        c = Polygon(P).centroid
        gk.chimney(m, c.x + 0.6, c.y + 1.4, 497.2, 499.3, 0.6, 0.6)


# the four steps of the canopy: (south edge, north edge, height of the plate)
STEPS = ((-824.6, -820.9, 494.55), (-828.9, -824.6, 495.75), (-833.2, -828.9, 497.2), (-837.9, -833.2, 498.55))


class Tettoia(PCasa):
    """The canopy over the two tracks: four plates of corrugated sheet, a green lattice beam on each edge, and under it the
    platforms in steps between the tracks."""
    P = puv((5972.3, -820.9), (5986.3, -820.9), (5985.6, -837.9), (5973.0, -837.9))
    GROW = 0.8

    def draw(self, m, d, A):
        for y0, y1, z in STEPS:
            v0, v1 = y0 + 830.0, y1 + 830.0
            slab(m, box(-2.6, v0, 11.0, v1 + 0.25), z, 0.09, (206, 206, 198), under=(168, 170, 166))
            for u in np.arange(-2.55, 11.0, 0.32):                    # the ribs of the sheet, seen from the slope above
                d.box(METAL, u, u + 0.1, v0, v1 + 0.25, z, z + 0.035, (190, 190, 182), skip=("-z",))
            h, zt = 0.95 if v1 > 5 else 0.6, z - 0.1
            for q in (zt - 0.06, zt - h):
                beam(m, (-2.5, v1, q), (10.9, v1, q), 0.12, 0.12, GREEN)
            X = np.linspace(-2.5, 10.9, 11)
            for i, x in enumerate(X):
                beam(d, (x, v1, zt - h), (x, v1, zt), 0.07, 0.07, GREEN)
                if i < 10:
                    a, b = (zt - h, zt) if i % 2 else (zt, zt - h)
                    beam(d, (x, v1, a), (X[i + 1], v1, b), 0.07, 0.07, GREEN)
            for u in (-2.3, 10.8):
                g = self.g(u, v1)
                m.box(METAL, u - 0.09, u + 0.09, v1 - 0.09, v1 + 0.09, g - 0.5, z - 0.05, GREEN, skip=("-z", "+z"))
        # the platforms between the tracks: landings that climb with the cars
        zp = lambda y: 488.75 + (-822.0 - y) * 0.31 + 0.85
        Y = np.linspace(-821.6, -837.2, 8)
        for a, b in zip(Y[:-1], Y[1:]):
            z = round(zp((a + b) / 2) / 0.17) * 0.17
            u0, u1 = 1.75, on_line(b, LINE2)[0] - 5975.0 - 1.4
            P = [(u0, b + 830.0), (u1, b + 830.0), (u1, a + 830.0), (u0, a + 830.0)]
            m.prism(CONCRETE, P, z - 2.6, z, hue(CONCRETE, (222, 220, 212)), bottom=False)
            for u, w in ((u0, 0.12), (u1 - 0.12, 0.12)):               # the yellow edges
                m.box(METAL, u, u + w, b + 830.0, a + 830.0, z, z + 0.012, YELLOW, skip=("-z",))
            m.box(METAL, u0, u1, a + 829.88, a + 830.0, z, z + 0.012, YELLOW, skip=("-z",))
            zn = round(zp((a + b) / 2 + (b - a)) / 0.17) * 0.17
            for i in range(1, 4):                                       # three steps up to the next landing
                y = b + 830.0 + 0.3 * (4 - i)
                m.box(CONCRETE, u0 + 0.9, u1 - 0.9, b + 830.0, y, z, z + (zn - z) * i / 4, hue(CONCRETE, (196, 192, 182)), 4.0, skip=("-z",))
            for u in (u0 + 0.75, u1 - 0.75):
                rail(m, d, [(u, a + 829.75), (u, b + 830.2)], z, 1.0, k=1, posts=1.0)
        s = Side((8.6, 9.2), (3.6, 9.2))                              # the name on the beam
        s.box(m, 0, s.L, 493.62, 494.3, GREEN, 0.03, 0.0, METAL)
        s.fill(d, A, "p_nome", box(0.1, 493.66, s.L - 0.1, 494.26), 0.04)


class SalaPazzallo(PCasa):
    """The hall with the old machine room: cream below, dark boards above, the flat gravel roof; the shed beside it."""
    P = puv((5966.4, -838.3), (5977.6, -837.9), (5977.9, -851.2), (5967.2, -851.2))
    MORE = (puv((5960.2, -838.0), (5966.4, -838.0), (5967.2, -851.2), (5960.6, -849.6)),)
    GROW = 0.8

    def draw(self, m, d, A):
        S = gk.sides(self.P)
        ze, zm = 500.75, 497.1
        for s in S:
            low = min(self.g(*s.uv(x, 0.5)) for x in (0.3, s.L / 2, s.L - 0.3)) - 1.0
            lo, up = [], []
            if s.n[1] > 0.7:                                          # the front to the station
                lo = [(rect(s.L - 2.4, 493.35, 2.1, 2.55), "p_vano"), (rect(s.L - 6.0, 493.4, 1.5, 2.2), "p_vetri"), (rect(s.L - 9.0, 494.3, 1.05, 1.1), "p_fin")]
                up = [(rect(s.L * 0.5, 498.1, 1.0, 1.5), "p_fin")]
            elif s.n[0] < -0.7:
                up = windows(s, 498.3, 3, 0.9, 1.2, "p_fin")
            gk.wall(m, d, A, s, box(0, low, s.L, zm), lo, CREAM, PLASTER, reveal=0.2)
            gk.wall(m, d, A, s, box(0, zm, s.L, ze), up, BROWN, WOOD, reveal=0.12, inside=(60, 44, 38))
            s.box(m, -0.05, s.L + 0.05, zm - 0.08, zm + 0.08, hue(WOOD, (58, 42, 36)), 0.08, mat=WOOD)
            shutters(d, s, up, RED, ("p_fin",))
            for g, _ in lo + up:
                x0, z0, x1, z1 = g.bounds
                s.plate(d, g.buffer(0.09, join_style="mitre").difference(g), pl((250, 248, 240)), 0.0, 0.04)
        Q = Polygon(self.P).buffer(0.75, join_style="mitre")
        slab(m, Q, ze + 0.22, 0.24, (76, 72, 66), under=(120, 100, 84))
        sk.m_flat(m, "bld_roof_flat", Q.buffer(-0.12), ze + 0.225, (150, 148, 140), 4.0)
        # the shed of dark boards on the slope
        W = gk.ccw(self.MORE[0])
        for s in gk.sides(W):
            if s.n[0] > 0.8:
                continue
            low = min(self.g(*s.uv(x, 0.4)) for x in (0.3, s.L - 0.3)) - 0.6
            zt = lambda x: 496.75 + max(0.0, s.uv(x)[0] + 14.8) * 0.1
            g = Polygon([(0, low), (s.L, low), (s.L, zt(s.L)), (0, zt(0))])
            s.panel(m, WOOD, g, hue(WOOD, (72, 66, 62)), 0.0, 2.0)
        roof = gk.Roof(W, [((-14.9, -8.0), (-14.9, -21.0), 496.9, 0.1)], 0.35)
        roof.build(m, SHEET, (196, 194, 186), th=0.08, trim=(120, 116, 108), soffit=(90, 80, 72), trim_mat=METAL)


class MuroPazzallo(PCosa):
    """The lamp post of wood beside the first track, the railings of the way down."""
    AT = (5968.0, -816.0)

    def draw(self, m, d, A):
        u, v = -7.6, 14.0
        z = self.g(u, v)
        m.tube(WOOD, [m.F.W(u, v, z - 0.5), m.F.W(u, v, z + 8.2)], 0.11, hue(WOOD, (120, 104, 84)), 8)
        beam(m, (u, v, z + 8.0), (u + 1.5, v, z + 8.3), 0.06, 0.06, GALV)
        m.box(METAL, u + 1.2, u + 1.9, v - 0.14, v + 0.14, z + 8.2, z + 8.34, (222, 224, 222))
        s = [(-9.5, -7.0), (-3.0, -7.0)]
        rail(m, d, s, lambda a, b: self.g(a, b), 1.1)


# ================================================================== the summit
TOP = (6000.0, -1550.0)
Casa, Cosa, uv = place(TOP, 866.0, 903.0)


class StazioneVetta(Casa):
    """The upper station: a tiled roof that climbs over the car between two flights of yellow edged steps, the hall with
    its white booth at the head of the track."""
    P = uv((5999.6, -1534.2), (6008.2, -1534.2), (6008.2, -1555.4), (5996.8, -1555.4), (5996.8, -1547.7), (5999.6, -1547.7))
    GROW = 0.5
    K = 0.555

    def draw(self, m, d, A):
        zr = lambda v: 886.3 - (v - 2.3) * 0.6                          # the climbing roof
        P = uv((5999.6, -1534.2), (6008.2, -1534.2), (6008.2, -1547.9), (5999.6, -1547.9))
        r = gk.Roof(P, [((8.2, 15.8), (-0.4, 15.8), zr(15.8), 0.6)], 0.0)
        r.build(m, TILES, (112, 92, 82), th=0.18, trim=GREEN, soffit=(214, 206, 186), trim_mat=METAL)
        x = lambda v: on_line(v - 1550.0, LINE2)[0] - 6000.0
        zt = lambda v: on_line(v - 1550.0, LINE2)[1]
        for v in (15.2, 11.2, 7.2, 3.2):                               # the green frames
            z = zr(v) - 0.2
            for u in (0.0, 7.85):
                m.box(METAL, u - 0.08, u + 0.08, v - 0.08, v + 0.08, min(self.g(u, v), zt(v)) - 1.0, z, GREEN, skip=("-z", "+z"))
            beam(m, (-0.1, v, z - 0.14), (7.95, v, z - 0.14), 0.12, 0.24, GREEN)
        # the steps on both sides, the low walls outside them
        n = 74
        V = np.linspace(15.6, 1.9, n + 1)
        for a, b in zip(V[:-1], V[1:]):
            z = zt((a + b) / 2) + 0.62
            for u0, u1 in ((0.12, x(a) - 1.32), (x(a) + 1.32, 7.7)):
                m.face(CONCRETE, (u0, b, z), (u1, b, z), (u1, a, z), (u0, a, z), (0, 0, 1), hue(CONCRETE, GREY), 4.0)
                m.face(CONCRETE, (u1, a, z - 0.2), (u0, a, z - 0.2), (u0, a, z), (u1, a, z), (0, 1, 0), hue(CONCRETE, GREY), 4.0)
                d.face(METAL, (u0, a - 0.05, z + 0.006), (u1, a - 0.05, z + 0.006), (u1, a, z + 0.006), (u0, a, z + 0.006), (0, 0, 1), YELLOW)
                d.face(METAL, (u1, a + 0.004, z - 0.05), (u0, a + 0.004, z - 0.05), (u0, a + 0.004, z), (u1, a + 0.004, z), (0, 1, 0), YELLOW)
        C = np.linspace(15.6, 1.9, 8)
        for a, b in zip(C[:-1], C[1:]):
            for u, q in ((x(a) - 1.32, 1), (x(a) + 1.32, -1)):          # the cheeks along the car
                m.face(CONCRETE, (u, a, zt(a) - 0.9), (u, b, zt(b) - 0.9), (u, b, zt(b) + 0.62), (u, a, zt(a) + 0.62), (q, 0, 0), hue(CONCRETE, (128, 124, 116)), 4.0)
            for u0, u1 in ((-0.05, 0.12), (7.7, 7.87)):
                for u, q in ((u0, -1), (u1, 1)):
                    lo = lambda v: min(self.g(u, v), zt(v)) - 1.0
                    m.face(PLASTER, (u, a, lo(a)), (u, b, lo(b)), (u, b, zt(b) + 1.5), (u, a, zt(a) + 1.5), (q, 0, 0), pl(CREAM), 4.0)
                m.face(PLASTER, (u0, a, zt(a) + 1.5), (u0, b, zt(b) + 1.5), (u1, b, zt(b) + 1.5), (u1, a, zt(a) + 1.5), (0, 0.5, 1), pl(CREAM), 4.0)
        for u in (0.05, 7.75):
            beam(m, (u, 15.4, zt(15.4) + 2.0), (u, 2.2, zt(2.2) + 2.0), 0.07, 0.07, YELLOW)
        self.hall(m, d, A, zt(1.9) + 0.62)

    def hall(self, m, d, A, zc):
        fl = 883.35
        P = uv((5996.8, -1555.4), (6008.2, -1555.4), (6008.2, -1547.7), (5996.8, -1547.7))
        roof = gk.gable(P, (1, 0), 886.05, 887.75, 0.25)
        roof.build(m, TILES, (150, 116, 100), th=0.16, trim=(66, 58, 50), soffit=(204, 196, 180))
        # the floor with its steps up to the platforms
        m.prism(PAVE, [(1.3, -5.6), (8.2, -5.6), (8.2, 2.0), (1.3, 2.0)], fl - 1.2, fl, hue(PAVE, (150, 150, 148)), bottom=False)
        for u0, u1 in ((1.3, 2.75), (5.5, 7.8)):
            k = max(1, int(round((zc - fl) / 0.17)))
            for i in range(k):
                m.box(CONCRETE, u0, u1, 1.9 - 0.3 * (k - i), 1.95, fl, fl + (i + 1) * (zc - fl) / k, hue(CONCRETE, GREY), 4.0, skip=("-z",))
                m.box(METAL, u0, u1, 1.9 - 0.3 * (k - i), 1.95 - 0.3 * (k - i), fl + (i + 1) * (zc - fl) / k - 0.04, fl + (i + 1) * (zc - fl) / k + 0.01, YELLOW)
        booth = uv((5997.3, -1553.9), (6001.3, -1553.9), (6001.3, -1548.0), (5997.3, -1548.0))
        for s in gk.sides(booth):
            ops = [(rect(s.L * 0.55, fl + 1.0, 0.95, 1.25), "p_fin")] if s.n[1] < -0.7 else [(rect(s.L * 0.4, fl + 0.02, 0.95, 2.1), "p_porta"), (rect(s.L * 0.78, fl + 1.0, 1.0, 0.9), "p_vetri")] if s.n[0] > 0.7 else []
            low = min(self.g(*s.uv(q, 0.3)) for q in (0.2, s.L - 0.2)) - 1.0
            gk.wall(m, d, A, s, roof.under(s, low, 0.14), ops, WHITE, PLASTER, reveal=0.16, sills=(190, 186, 178))
            shutters(d, s, ops, RED, ("p_fin",))
            if s.n[1] < -0.7:
                s.fill(d, A, "avviso", box(0.15, fl + 0.7, 1.1, fl + 1.75), 0.03)
        for u in (-2.9, 1.7, 5.0, 7.9):
            z = min(self.g(u, -5.2), fl) - 0.4
            m.box(METAL, u - 0.08, u + 0.08, -5.28, -5.12, z, 886.05, GREEN, skip=("-z", "+z"))
        beam(m, (-3.1, -5.2, 885.95), (8.1, -5.2, 885.95), 0.14, 0.2, GREEN)
        s = Side((1.4, -5.1), (8.0, -5.1))                             # the board over the way in, the gates
        s.box(m, 0.3, 6.3, 885.2, 885.8, (52, 58, 50), 0.05, 0.0, METAL)
        s.fill(d, A, "saluti", box(0.35, 885.23, 6.25, 885.77), 0.06)
        rail(m, d, [(2.9, 1.2), (5.4, 1.2)], fl, 1.1, k=1)
        rail(m, d, [(4.1, -3.4), (4.1, 0.0)], fl, 1.0, k=1)
        rail(m, d, [(-3.2, -6.6), (1.4, -6.6), (1.4, -5.4)], lambda a, b: self.g(a, b), 1.1)
        p = (4.6, -3.9)
        m.tube(METAL, [m.F.W(*p, fl), m.F.W(*p, fl + 0.85)], 0.2, (164, 168, 170), 12)
        sk.bench(m, -0.9, -5.1, fl, 1.5, "u", (52, 140, 80))


CARRO2 = carrozza("VetturaVetta", -1535.0, -1548.2, LINE2, Cosa, "fronte")


class Ristorante(turned(Casa, (5974.0, -1584.3), (5992.05, -1580.2))):
    """The old hotel: three white floors with moulded frames, a brown roof full of solar panels, a tower at the corner,
    awnings over the south terrace, a glass porch and white umbrellas to the west."""
    P = [(0.55, 0.6), (18.0, 0.6), (18.0, 13.05), (0.55, 13.05)]
    MORE = ([(11.2, 11.0), (18.4, 11.0), (18.4, 18.6), (11.2, 18.6)],)
    GROW = 1.35
    PORCH = [(-2.6, 0.2), (0.55, 0.2), (0.55, 13.0), (-2.6, 13.0)]

    def draw(self, m, d, A):
        P, fl = gk.ccw(self.P), 882.35
        roof = gk.gable(P, (1, 0), 891.35, 893.85, 0.6)
        S = gk.sides(P)
        frame = (214, 208, 194)
        for s in S:
            low = min(self.g(*s.uv(q, 0.4)) for q in (0.3, s.L / 2, s.L - 0.3)) - 1.5
            ops = []
            n = 6 if s.L > 14 else 4
            for z, h in ((885.45, 1.75), (888.45, 1.6)):
                ops += windows(s, z, n, 1.05, h, ("p_grande", "p_persiana"))
            south = s.n @ np.array([0, -1.0]) > 0.7
            if south:
                ops += windows(s, fl + 0.05, 5, 2.2, 2.45, "p_porta3")
            elif s.n[1] > 0.7:
                ops += [(rect(s.L * q, fl + 0.05, 1.2, 2.3), "p_porta") for q in (0.8,)] + windows(s, fl + 0.9, 3, 1.1, 1.5, "p_grande", 0.2, 0.72)
                ops = [o for o in ops if not (o[0].bounds[0] < 6.9)]     # behind the tower
            elif s.n[0] > 0.7:
                ops += windows(s, fl + 0.9, 3, 1.1, 1.5, "p_grande")
            else:
                ops += [(rect(s.L * q, fl + 0.05, 1.3, 2.3), "p_porta3") for q in (0.3, 0.7)]
            wall = roof.under(s, low, 0.16)
            gk.wall(m, d, A, s, wall, ops, WHITE, PLASTER, reveal=0.2, frame=None, zones=((low, fl + 0.35, (178, 172, 160), PLASTER),))
            for g, _ in ops:
                x0, z0, x1, z1 = g.bounds
                if z0 < fl + 0.5:
                    continue
                s.plate(d, box(x0 - 0.17, z0 - 0.06, x1 + 0.17, z1 + 0.17).difference(g), pl(frame), 0.0, 0.05)
                s.box(d, x0 - 0.3, x1 + 0.3, z1 + 0.17, z1 + 0.3, pl(frame), 0.16, mat=PLASTER)
                s.box(d, x0 - 0.26, x1 + 0.26, z0 - 0.17, z0 - 0.05, pl(frame), 0.14, mat=PLASTER)
            s.box(m, -0.05, s.L + 0.05, 885.0, 885.14, pl(frame), 0.08, mat=PLASTER)
            for x in (0.0, s.L - 0.55):                                  # the corners
                s.box(d, x, x + 0.55, fl + 0.35, 891.0, pl(frame), 0.035, mat=PLASTER)
        roof.build(m, TILES, (104, 90, 82), th=0.18, trim=(74, 60, 52), soffit=(206, 200, 188))
        z = lambda u, v: roof.z((u, v)) + 0.09                          # the panels on the south slope
        for i in range(16):
            for j in range(4):
                u, v = 0.9 + i * 1.04, 0.35 + j * 1.5
                if (i in (2, 9) and j == 2) or (i == 14 and j > 1):
                    continue
                m.face("mp_kit_pv", (u, v, z(u, v)), (u + 0.98, v, z(u, v)), (u + 0.98, v + 1.44, z(u, v + 1.44)), (u, v + 1.44, z(u, v + 1.44)), (0, -0.4, 1), (255, 255, 255), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        gk.chimney(m, 9.8, 9.6, 892.0, 895.4, 0.7, 0.7)
        self.tower(m, d, A, frame)
        self.south(m, d, A, fl)
        self.west(m, d, A, fl)

    def tower(self, m, d, A, frame):
        P = [(11.7, 11.6), (18.0, 11.6), (18.0, 18.0), (11.7, 18.0)]
        roof = gk.eaves(P, 895.35, 0.6, 0.55)
        for s in gk.sides(P):
            low = min(self.g(*s.uv(q, 0.4)) for q in (0.3, s.L - 0.3)) - 1.2
            south = s.n[1] < -0.7
            fl = 882.4
            ops = windows(s, 892.6 if not south else 893.9, 3, 0.8, 1.5 if not south else 1.0, "p_grande")
            if not south:
                for z in (885.45, 888.45):
                    ops += windows(s, z, 2, 1.0, 1.65, ("p_grande", "p_persiana"))
                if s.n[1] > 0.7:
                    ops += [(arch(s.L / 2, fl + 0.02, 1.5, 2.45, 0.3), "p_porta")]
                else:
                    ops += windows(s, fl + 0.95, 2, 0.95, 1.4, "p_grande")
            gk.wall(m, d, A, s, box(0, low if not south else 890.0, s.L, 895.2), ops, WHITE, PLASTER, reveal=0.2, zones=((low, fl + 0.35, (178, 172, 160), PLASTER),))
            for g, _ in ops:
                x0, z0, x1, z1 = g.bounds
                if z0 > fl + 0.5:
                    s.plate(d, box(x0 - 0.15, z0 - 0.06, x1 + 0.15, z1 + 0.15).difference(g), pl(frame), 0.0, 0.05)
                    s.box(d, x0 - 0.24, x1 + 0.24, z0 - 0.17, z0 - 0.05, pl(frame), 0.13, mat=PLASTER)
            for z, h in ((885.0, 0.14), (891.6, 0.22), (894.95, 0.25)):
                if not south or z > 891:
                    s.box(m, -0.08, s.L + 0.08, z, z + h, pl(frame), 0.12, mat=PLASTER)
            if s.n[1] > 0.7:
                s.fill(d, A, "vettina2", box(s.L / 2 - 1.3, 887.25, s.L / 2 + 1.3, 888.1), 0.05, CUT)
        roof.build(m, TILES, (104, 90, 82), th=0.18, trim=(74, 60, 52), soffit=(206, 200, 188))
        gk.chimney(m, 14.0, 15.4, 896.0, 898.6, 0.6, 0.6)
        steps(m, Side((18.0, 18.0), (11.7, 18.0)), 2.1, 4.2, 882.42, 2, 0.16, 0.34)

    def south(self, m, d, A, fl):
        """The dining terrace under its awnings, on a stone base over the slope."""
        x0, x1, o = -1.8, 19.3, 4.1
        low = min(self.g(u, -o - 0.5) for u in np.linspace(x0, x1, 8)) - 1.5
        m.prism(MASON, [(x0, -o), (x1, -o), (x1, 0.62), (x0, 0.62)], low, fl - 0.12, hue(MASON, (150, 146, 136)), bottom=False)
        m.prism(PAVE, [(x0, -o - 0.1), (x1, -o - 0.1), (x1, 0.62), (x0, 0.62)], fl - 0.12, fl, hue(PAVE, (176, 170, 160)), bottom=False)
        glass_rail(m, d, [(x0, 0.2), (x0, -o), (x1, -o), (x1, 0.2)], fl, 1.05, post=2.1)
        n = 5
        w = (x1 - x0) / n
        za, zb = 885.35, 884.65
        for i in range(n + 1):
            u = x0 + i * w
            q = min(max(u, x0 + 0.08), x1 - 0.08)
            m.box(METAL, q - 0.07, q + 0.07, -o + 0.05, -o + 0.19, fl, zb, (240, 240, 236), skip=("-z",))
            beam(m, (q, -o + 0.1, zb - 0.02), (q, 0.6, za - 0.02), 0.12, 0.18, (240, 240, 236))
        for i in range(n):
            a, b = x0 + i * w + 0.1, x0 + (i + 1) * w - 0.1
            col = ((244, 206, 116), (244, 206, 116), (240, 210, 134), (236, 218, 170), (232, 218, 180))[i]
            for up, c in ((1, col), (-1, tuple(int(q * 0.9) for q in col))):
                h = 0.05 if up > 0 else 0.03
                m.face(METAL, (a, -o - 0.1, zb + h), (b, -o - 0.1, zb + h), (b, 0.55, za + h), (a, 0.55, za + h), (0, 0, up), c)
            m.box(METAL, a, b, -o - 0.16, -o - 0.08, zb - 0.22, zb + 0.06, col)
        for i in range(8):
            gg.table(d, x0 + 1.5 + i * 2.55, -2.3, fl, 0.1 * i, (150, 116, 84), (96, 80, 66))

    def west(self, m, d, A, fl):
        """The glass porch along the house and the terrace of the white umbrellas."""
        Q = self.PORCH
        zt, zl = 886.75, 884.75
        for s in (Side(Q[1], Q[0]), Side(Q[0], Q[3]), Side(Q[3], Q[2])):
            s = s if (np.array(s.uv(s.L / 2, 1.0)) - (-1.0, 6.0)) @ s.n > (np.array(s.uv(s.L / 2)) - (-1.0, 6.0)) @ s.n and not Polygon(Q).contains(shapely.Point(s.uv(s.L / 2, 0.2))) else Side(s.b, s.a)
            zz = lambda x: zl + (s.uv(x)[0] + 2.6) / 3.15 * (zt - zl)
            low = min(self.g(*s.uv(q, 0.4)) for q in (0.2, s.L - 0.2)) - 1.0
            s.panel(m, PLASTER, box(0, low, s.L, fl + 0.5), pl((206, 202, 192)), 0.0)
            g = Polygon([(0, fl + 0.5), (s.L, fl + 0.5), (s.L, zz(s.L)), (0, zz(0))])
            s.panel(m, GLASS, g, (120, 150, 168), 0.0)
            for x in np.linspace(0, s.L, max(2, int(s.L / 1.25) + 1)):
                s.box(m, max(0, x - 0.05), min(s.L, x + 0.05), fl + 0.5, zz(x), (92, 112, 130), 0.05, 0.0, METAL)
            s.box(m, 0, s.L, fl + 0.46, fl + 0.56, (92, 112, 130), 0.07, 0.0, METAL)
        for up in (1, -1):
            m.face(GLASS, (-2.75, 0.1, zl - 0.02), (0.55, 0.1, zt), (0.55, 13.1, zt), (-2.75, 13.1, zl - 0.02), (-0.5 * up, 0, up), (112, 140, 160))
        for v in np.linspace(0.1, 13.1, 12):
            beam(m, (-2.75, v, zl + 0.03), (0.55, v, zt + 0.05), 0.07, 0.09, (92, 112, 130))
        rng = np.random.default_rng(4)
        T = [(-5.6, 12.6), (-9.2, 12.4), (-4.9, 9.0), (-8.4, 9.0), (-11.4, 9.3), (-4.7, 5.4), (-8.0, 5.6), (-11.0, 5.8), (-4.6, 1.8), (-7.8, 2.2), (-10.6, 2.6)]
        for i, (u, v) in enumerate(T):
            z = self.g(u, v)
            sk.umbrella(m, u, v, z, 1.75, (240, 240, 236))
            for q in (-0.95, 0.95):
                gg.table(d, u + q, v + 0.5 * q, z, rng.uniform(0, 1), (170, 140, 104), (110, 96, 82))
        for u, v in ((21.2, 3.2), (23.4, 1.6)):
            z = self.g(u, v)
            sk.umbrella(m, u, v, z, 1.9, (176, 140, 140))
            gg.table(d, u + 0.8, v, z, 0.3)


class Trasmettitore(Casa):
    """The long hall of the transmitter: grey concrete with a band of narrow windows, the white dish on the roof."""
    P = uv((6011.9, -1540.9), (6022.0, -1514.9), (6035.4, -1519.4), (6027.6, -1544.6))
    GROW = 1.0

    def draw(self, m, d, A):
        S = gk.sides(self.P)
        ops = {}
        for i, s in enumerate(S):
            gz = max(self.g(*s.uv(q, 0.5)) for q in (0.5, s.L / 2, s.L - 0.5))
            o = []
            if s.L > 20:
                o = [w for w in windows(s, 886.0, int(s.L / 2.6), 1.7, 0.95, "p_nastro") if gz < 885.6]
                if s.n[0] < 0:
                    o += [(rect(s.L * 0.86, self.g(*s.uv(s.L * 0.86, 0.5)) + 0.05, 1.8, 2.3), "p_porta3")]
            else:
                o = [(rect(s.L * 0.3, max(gz, 883.0) + 0.05, 1.1, 2.1), "p_porta")] if gz < 885.0 else []
            ops[i] = o
        low = min(self.g(*q) for q in self.P) - 1.5
        flat_block(m, d, A, self.P, low, 888.2, (164, 160, 150), ops, CONCRETE, (150, 150, 146), 0.4, (182, 182, 176), 0.16)
        for s in S:
            for x in np.arange(2.6, s.L - 1.0, 2.6):
                s.box(d, x - 0.09, x + 0.09, low + 1.0, 887.7, hue(CONCRETE, (150, 146, 136)), 0.07, mat=CONCRETE)
        m.box(METAL, 24.2, 26.0, 28.0, 30.4, 887.8, 889.0, (170, 172, 170), skip=("-z",))       # cooler, box, the dish
        m.box(CONCRETE, 20.4, 23.6, 8.5, 12.0, 887.8, 890.3, hue(CONCRETE, (158, 154, 146)), 4.0, skip=("-z",))
        dish(m, (22.8, 33.6, 890.6), (0.5, 0.85, 0.12), 1.9)
        m.tube(METAL, [m.F.W(22.8, 33.2, 887.6), m.F.W(22.8, 33.2, 890.6)], 0.14, GALV, 10)
        for u, v, h in ((21.0, 33.4, 5.0), (25.6, 32.6, 3.5)):
            m.tube(METAL, [m.F.W(u, v, 887.6), m.F.W(u, v, 887.6 + h)], 0.06, GALV, 8)


def dish(m, c, n, r, col=(232, 234, 232), back=(190, 194, 194)):
    """A round dish of a radio link at c, looking to n."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, (0, 0, 1.0))
    a = a / np.linalg.norm(a)
    b = np.cross(a, n)
    c = np.asarray(c, float)
    T = np.linspace(0, 2 * math.pi, 15)
    R = [c + n * r * 0.32 + r * (a * math.cos(t) + b * math.sin(t)) for t in T]
    W = m.F.W
    w = lambda q: tuple(q[0] * m.F.T + q[1] * m.F.N) + (q[2],)
    for p, q in zip(R[:-1], R[1:]):
        m.tri(METAL, [W(*p), W(*q), W(*(c + n * r * 0.36))], w(n), [(0, 0), (1, 0), (0, 1)], col)
        o = (p + q) / 2 - c
        m.tri(METAL, [W(*p), W(*q), W(*(c - n * r * 0.1))], w(o - n * r), [(0, 0), (1, 0), (0, 1)], back)


class Passeggio(Cosa):
    """The railings of the ways between the station, the restaurant and the mast, benches, bins, the yellow signpost."""
    AT = (6005.0, -1562.0)

    def draw(self, m, d, A):
        z = lambda u, v: self.g(u, v)
        for line in (uv((5990.5, -1560.8), (5996.0, -1560.9), (6000.4, -1557.0)), uv((6012.8, -1553.0), (6010.0, -1556.0), (6005.6, -1562.0)),
                     uv((5984.4, -1586.8), (5988.0, -1590.8), (5991.4, -1591.0), (5996.0, -1583.6), (5996.6, -1578.5))):
            rail(m, d, line, z, 1.1)
        for p, ax in ((uv((5976.5, -1562.0))[0], "u"), (uv((5982.0, -1561.6))[0], "u"), (uv((5999.0, -1561.8))[0], "u")):
            sk.bench(m, *p, z(*p), 1.9, ax, (170, 60, 44))
        p = uv((6001.6, -1558.6))[0]
        q = z(*p)
        m.tube(METAL, [m.F.W(*p, q - 0.3), m.F.W(*p, q + 2.9)], 0.045, (70, 110, 80), 8)
        for i, (c, t) in enumerate((("cart_a", 0.3), ("cart_b", 2.2), ("cart_a", 1.1))):
            e = (math.cos(t), math.sin(t))
            for k in (1, -1):
                s = Side(*(((p[0], p[1]), (p[0] + e[0] * 1.05, p[1] + e[1] * 1.05))[::k]))
                s.fill(d, A, c, box(0, q + 2.55 - 0.24 * i, s.L, q + 2.76 - 0.24 * i), 0.012, CUT)


# ================================================================== the church
CH = (6090.0, -1524.0)
CCasa, CCosa, cuv = place(CH, 895.0, 930.0)


class Chiesa(CCasa):
    """San Salvatore: the nave with its pediment to the north, the lean-to, and the block whose roof is the view point."""
    P = cuv((6086.3, -1513.9), (6097.8, -1518.4), (6096.6, -1522.2), (6097.0, -1522.6), (6093.0, -1527.0), (6092.1, -1526.4), (6090.6, -1532.6), (6085.0, -1530.6), (6080.2, -1528.9), (6082.5, -1521.3), (6082.9, -1518.4), (6085.0, -1518.2))
    MORE = (cuv((6090.0, -1513.0), (6095.6, -1515.2), (6095.0, -1518.0), (6089.0, -1516.0)),)
    GROW = 1.7
    STONE, QUOIN = (190, 184, 166), (226, 224, 214)

    def draw(self, m, d, A):
        self.nave(m, d, A)
        self.block(m, d, A)

    def corners(self, d, s, z0, z1, ends=(0, 1), w=0.5):
        """Quoins of light stone at the ends of a wall."""
        n = max(2, int((z1 - z0) / 0.42))
        h = (z1 - z0) / n
        for i in range(n):
            q = w if i % 2 else w * 0.66
            if 0 in ends:
                s.box(d, 0.0, q, z0 + i * h + 0.015, z0 + (i + 1) * h - 0.015, hue(SMOOTH, self.QUOIN), 0.035, mat=SMOOTH)
            if 1 in ends:
                s.box(d, s.L - q, s.L, z0 + i * h + 0.015, z0 + (i + 1) * h - 0.015, hue(SMOOTH, self.QUOIN), 0.035, mat=SMOOTH)

    def nave(self, m, d, A):
        P = cuv((6086.3, -1513.9), (6083.2, -1521.6), (6094.5, -1526.0), (6097.7, -1518.4))
        a, b = np.array(P[0]), np.array(P[3])
        e = (b - a) / np.hypot(*(b - a))
        n = np.array([-e[1], e[0]])                                      # north, out of the facade
        roof = gk.gable(P, n, 919.7, 922.0, 0.0)
        for s in gk.sides(P):
            front = s.n @ n > 0.8
            gz = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L / 2, s.L - 0.3))
            wall = roof.under(s, gz - 1.2, 0.05)
            ops = []
            if front:
                c = s.L / 2
                ops = [(arch(c, gz + 0.35, 1.5, 2.9, 0.75), "ch_porta"), (arch(c - 2.9, gz + 2.0, 0.8, 2.0, 0.4), "ch_fin"), (arch(c + 2.9, gz + 2.0, 0.8, 2.0, 0.4), "ch_fin")]
            elif abs(s.n @ n) < 0.5:
                ops = [(arch(s.L * q, 915.6, 0.85, 2.1, 0.42), "ch_fin") for q in ((0.24,) if s.n[0] > 0 else (0.5,))]
            gk.wall(m, d, A, s, wall, ops, self.STONE, PLASTER, reveal=0.3, zones=((gz - 1.2, 913.7, (150, 146, 134), PLASTER),))
            for g, cell in ops:
                x0, z0, x1, z1 = g.bounds
                s.plate(d, g.buffer(0.18, join_style="mitre").difference(g).difference(box(-99, -99, 999, z0)), hue(SMOOTH, self.QUOIN), 0.0, 0.05, SMOOTH)
            self.corners(d, s, 913.7, 919.2)
            if front:
                self.pediment(m, d, s, roof)
                p = s.uv(s.L / 2, -0.25)
                cross(m, p, 922.05, e)
                steps(m, s, s.L / 2 - 1.2, s.L / 2 + 1.2, gz + 0.33, 2, 0.16, 0.34)
                q = Side(s.uv(s.L / 2 - 1.6, 1.4), s.uv(s.L / 2 + 1.6, 1.4))   # the small roof over the door
                zq = gz + 3.75
                for x in (0.12, 3.08):
                    m.box(SMOOTH, *sorted((q.uv(x)[0] - 0.13, q.uv(x)[0] + 0.13)), *sorted((q.uv(x)[1] - 0.13, q.uv(x)[1] + 0.13)), gz, zq, hue(SMOOTH, self.QUOIN))
                slab(m, Polygon([s.uv(s.L / 2 - 1.85, 0), s.uv(s.L / 2 + 1.85, 0), s.uv(s.L / 2 + 1.85, 1.75), s.uv(s.L / 2 - 1.85, 1.75)]), zq + 0.16, 0.18, (204, 200, 188), SMOOTH)
            elif s.n[0] > 0.5:                                            # the big cross of wrought stone on the lake side
                x, z = s.L * 0.6, 916.9
                col = hue(SMOOTH, (122, 118, 108))
                s.box(d, x - 0.17, x + 0.17, z - 2.5, z + 1.7, col, 0.1, mat=SMOOTH)
                s.box(d, x - 1.5, x + 1.5, z + 0.05, z + 0.39, col, 0.1, mat=SMOOTH)
                ring = shapely.Point(x, z + 0.22).buffer(0.75, 5)
                s.plate(d, ring.difference(ring.buffer(-0.28)), col, 0.0, 0.12, SMOOTH)
                for dx, dz in ((0, 1.75), (-1.55, 0.22), (1.55, 0.22), (0, -2.5)):
                    q = shapely.Point(x + dx, z + dz).buffer(0.3, 3)
                    s.plate(d, q, col, 0.0, 0.12, SMOOTH)
        roof.build(m, TILES, (168, 124, 108), th=0.2, trim=(196, 192, 180), soffit=(180, 176, 164))
        # the round chapel to the lake with its own lower roof
        Q = cuv((6094.2, -1522.4), (6096.7, -1522.8), (6096.4, -1524.6), (6093.6, -1527.2), (6092.4, -1526.6))
        r2 = gk.eaves(Q, 917.9, 0.55, 0.12)
        for s in gk.sides(Q):
            gz = self.g(*s.uv(s.L / 2, 0.3))
            o = [(arch(s.L / 2, 914.6, 0.6, 1.6, 0.3), "ch_fin")] if s.n[0] > 0.3 and s.L > 1.6 else []
            gk.wall(m, d, A, s, r2.under(s, gz - 1.2, 0.05), o, self.STONE, PLASTER, reveal=0.25)
        r2.build(m, TILES, (168, 124, 108), th=0.16, trim=(196, 192, 180), soffit=(180, 176, 164))
        # the west part under a lean-to
        W = cuv((6083.0, -1518.5), (6085.0, -1518.0), (6084.2, -1521.5), (6082.4, -1521.6))
        for s in gk.sides(W):
            gz = self.g(*s.uv(s.L / 2, 0.3))
            s.panel(m, PLASTER, box(0, gz - 1.2, s.L, 919.5), pl(self.STONE), 0.0)
        slab(m, Polygon(gk.ccw(W)).buffer(0.2, join_style="mitre"), 919.75, 0.25, (150, 106, 90), TILES, under=(150, 106, 90), tile=3.0)

    def pediment(self, m, d, s, roof):
        """The mouldings of the gable front."""
        c = hue(SMOOTH, self.QUOIN)
        L = s.L
        s.box(m, -0.12, L + 0.12, 919.2, 919.5, c, 0.28, mat=SMOOTH)
        zz = lambda x: roof.z(s.uv(x, -0.1))
        for x0, x1 in ((-0.2, L / 2), (L / 2, L + 0.2)):
            a, b = max(x0, 0), min(x1, L)
            g = Polygon([(a, zz(a) - 0.3), (b, zz(b) - 0.3), (b, zz(b) + 0.1), (a, zz(a) + 0.1)])
            s.plate(m, g, c, -0.3, 0.3, SMOOTH)
        s.box(d, 0.0, L, 913.6, 913.75, c, 0.07, mat=SMOOTH)

    def block(self, m, d, A):
        T = cuv((6087.1, -1522.0), (6092.6, -1524.2), (6090.7, -1532.7), (6085.0, -1530.6))
        zt = 924.2
        top = zt + 0.25
        for s in gk.sides(T):
            gz = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L / 2, s.L - 0.3))
            ops = []
            if s.n[0] > 0.5:
                ops = [(rect(s.L * q, 919.3, 1.0, 1.7), "ch_fin2") for q in (0.35, 0.72)] + [(rect(s.L * 0.72, 914.6, 1.0, 1.7), "ch_fin2")]
            elif s.n[1] < -0.5:
                ops = [(rect(s.L * 0.3, 920.0, 1.0, 1.6), "ch_fin2"), (rect(s.L * 0.55, 914.4, 1.1, 1.7), "ch_fin2")]
            elif s.n[0] < -0.5:
                ops = [(rect(s.L * q, 922.2, 0.8, 1.0), "ch_fin2") for q in (0.35, 0.7)]
            gk.wall(m, d, A, s, box(0, gz - 1.2, s.L, zt), ops, (196, 190, 174), PLASTER, reveal=0.25, zones=((gz - 1.2, 913.7, (150, 146, 134), PLASTER),))
            for g, _ in ops:
                s.plate(d, g.buffer(0.16, join_style="mitre").difference(g), hue(SMOOTH, self.QUOIN), 0.0, 0.045, SMOOTH)
            self.corners(d, s, 913.7, 923.6, w=0.7)
            s.box(m, -0.14, s.L + 0.14, 923.75, zt, hue(SMOOTH, self.QUOIN), 0.22, mat=SMOOTH)
            s.box(m, -0.05, s.L + 0.05, 918.75, 918.95, hue(SMOOTH, self.QUOIN), 0.07, mat=SMOOTH)
        slab(m, Polygon(T).buffer(0.3, join_style="mitre"), top, 0.25, (188, 180, 160), SMOOTH)
        S = gk.sides(T)
        for i, s in enumerate(S):                                           # stone posts and iron panels with rings
            n = max(1, int(round(s.L / 2.7)))
            X = np.linspace(0.05, s.L - 0.05, n + 1)
            gate = s.n[1] < -0.5
            for x in X:
                p = s.uv(x, 0.02)
                m.box(SMOOTH, p[0] - 0.2, p[0] + 0.2, p[1] - 0.2, p[1] + 0.2, top, top + 0.95, hue(SMOOTH, (150, 142, 126)), 1.0, skip=("-z",))
                m.box(SMOOTH, p[0] - 0.27, p[0] + 0.27, p[1] - 0.27, p[1] + 0.27, top + 0.95, top + 1.07, hue(SMOOTH, (164, 156, 140)))
            for j, (a, b) in enumerate(zip(X[:-1], X[1:])):
                if gate and j == n - 1:
                    continue
                iron(d, s, a + 0.2, b - 0.2, top)
        c = Polygon(T).centroid                                            # a bench, the lightning rod, the panorama table
        m.tube(METAL, [m.F.W(c.x - 1.9, c.y + 3.0, top), m.F.W(c.x - 1.9, c.y + 3.0, top + 5.5)], 0.035, (70, 74, 76), 6)
        m.tube(SMOOTH, [m.F.W(c.x + 1.0, c.y - 2.6, top), m.F.W(c.x + 1.0, c.y - 2.6, top + 1.0)], 0.2, hue(SMOOTH, (150, 142, 126)), 10)
        m.tube(METAL, [m.F.W(c.x + 1.0, c.y - 2.6, top + 1.0), m.F.W(c.x + 1.0, c.y - 2.6, top + 1.05)], 0.55, (176, 182, 184), 16)
        sk.bench(m, c.x - 0.2, c.y - 0.2, top, 1.9, "u", (150, 130, 104))
        # the lean-to with the way up on the south side
        W = cuv((6082.6, -1521.4), (6086.9, -1522.6), (6085.0, -1530.5), (6080.4, -1528.8))
        a, b = np.array(W[0]), np.array(W[3])
        roof = gk.Roof(W, [(a, b, 920.7, 0.24)], 0.0)
        for s in gk.sides(W):
            if s.n[0] > 0.6:
                continue
            gz = min(self.g(*s.uv(q, 0.3)) for q in (0.3, s.L - 0.3))
            o = [(rect(s.L * q, z, 0.85, 1.35), "ch_fin2") for q in (0.25, 0.72) for z in (915.0, 918.2)] if s.L > 5.5 else [(rect(s.L * 0.4, z, 0.85, 1.35), "ch_fin2") for z in (915.0, 918.2)] if s.n[1] < 0 else []
            gk.wall(m, d, A, s, roof.under(s, gz - 1.2, 0.05), o, (196, 190, 174), PLASTER, reveal=0.2, zones=((gz - 1.2, 913.7, (150, 146, 134), PLASTER),))
            for g, _ in o:
                s.plate(d, g.buffer(0.13, join_style="mitre").difference(g), hue(SMOOTH, self.QUOIN), 0.0, 0.045, SMOOTH)
            self.corners(d, s, 913.7, 920.2)
        roof.build(m, TILES, (150, 108, 92), th=0.18, trim=(110, 84, 74), soffit=(170, 160, 146))
        self.stairs(m, d, [s for s in S if s.n[1] < -0.5][0], [s for s in gk.sides(W) if s.n[1] < -0.5][0], top)

    def stairs(self, m, d, s, w, top):
        """The flight with the iron railing outside: from a door of the lean-to along the block up to its roof."""
        x0, z0, n = w.L * 0.72, 919.35, 26
        door = rect(w.L * 0.86, z0, 0.85, 2.0)
        w.plate(d, door.buffer(0.1, join_style="mitre"), hue(SMOOTH, self.QUOIN), 0.0, 0.04, SMOOTH)
        w.fill(d, self.A, "ch_porta", box(*door.bounds), 0.05)
        run = [(np.array(w.uv(x)), w) for x in (x0, w.L)] + [(np.array(s.uv(s.L * 0.93 * i / n)), s) for i in range(n + 1)]
        Z = [z0, z0] + [z0 + (top - z0) * i / n for i in range(n + 1)]
        for i, ((p, _), (q, k)) in enumerate(zip(run[:-1], run[1:])):
            if np.hypot(*(q - p)) < 0.02:
                continue
            P = [p, q, q + k.n * 0.95, p + k.n * 0.95]
            m.prism(SMOOTH, [tuple(x) for x in P], Z[i + 1] - 0.16, Z[i + 1], hue(SMOOTH, (176, 170, 154)))
        o = [tuple(p + k.n * 0.93) for p, k in run]
        for i in [0] + list(range(1, len(o) - 1, 3)):
            j = 1 if i == 0 else min(i + 3, len(o) - 1)
            col = (48, 58, 52)
            beam(m, (*o[i], Z[i] + 1.1), (*o[j], Z[j] + 1.1), 0.05, 0.05, col)
            beam(d, (*o[i], Z[i] + 0.55), (*o[j], Z[j] + 0.55), 0.03, 0.03, col)
            beam(d, (*o[i], Z[i] + 0.1), (*o[j], Z[j] + 1.05), 0.025, 0.025, col)
            beam(m, (*o[i], Z[i] - 0.1), (*o[i], Z[i] + 1.12), 0.05, 0.05, col)
            p, k = run[i]
            beam(d, (*(p + k.n * 0.02), Z[i] - 0.9), (*(p + k.n * 0.9), Z[i] - 0.1), 0.07, 0.09, col)


def iron(d, s, a, b, z, col=(48, 58, 52)):
    """A panel of the old iron railing: two rails, a ring in the middle with rays to the corners."""
    s.box(d, a, b, z + 0.92, z + 0.98, col, 0.03, -0.02, METAL)
    s.box(d, a, b, z + 0.1, z + 0.14, col, 0.02, -0.01, METAL)
    c = ((a + b) / 2, z + 0.52)
    r = shapely.Point(*c).buffer(0.24, 4)
    s.plate(d, r.difference(r.buffer(-0.045)), col, 0.0, 0.02, METAL)
    for x, q in ((a, z + 0.12), (b, z + 0.12), (a, z + 0.92), (b, z + 0.92)):
        e = np.array([c[0] - x, c[1] - q])
        L = np.hypot(*e)
        e = e / L
        p1 = np.array(c) - e * 0.23
        t = np.array([-e[1], e[0]]) * 0.02
        s.plate(d, Polygon([(x - t[0], q - t[1]), tuple(p1 - t), tuple(p1 + t), (x + t[0], q + t[1])]), col, 0.0, 0.018, METAL)


def cross(m, p, z, e):
    """The stone cross on its ball over the pediment."""
    c = hue(SMOOTH, (196, 188, 168))
    m.box(SMOOTH, p[0] - 0.3, p[0] + 0.3, p[1] - 0.3, p[1] + 0.3, z - 0.3, z + 0.35, c)
    m.blob(SMOOTH, m.F.W(*p, z + 0.62), (0.34, 0.34, 0.32), c, np.random.default_rng(1), 8)
    s = Side((p[0] - e[0] * 0.55, p[1] - e[1] * 0.55), (p[0] + e[0] * 0.55, p[1] + e[1] * 0.55))
    s.box(m, 0.43, 0.67, z + 0.9, z + 2.3, c, 0.1, -0.1, SMOOTH)
    s.box(m, 0.05, 1.05, z + 1.55, z + 1.79, c, 0.1, -0.1, SMOOTH)


class Belvedere(CCosa):
    """The railings round the church's terrace, its benches, the panorama boards, the telescope."""
    AT = (6108.0, -1505.0)

    def draw(self, m, d, A):
        z = lambda u, v: self.g(u, v)
        ring = cuv((6100.6, -1495.6), (6106.0, -1497.6), (6111.6, -1500.6), (6116.6, -1504.0), (6119.6, -1508.0), (6120.4, -1512.0), (6118.6, -1514.8), (6115.4, -1514.8), (6111.6, -1512.4),
                   (6107.6, -1511.2), (6104.0, -1511.6), (6101.4, -1513.4), (6099.9, -1517.0), (6099.6, -1524.0), (6098.8, -1531.6), (6097.0, -1535.4), (6093.6, -1537.0), (6088.0, -1537.0),
                   (6082.4, -1537.6), (6079.8, -1535.6), (6079.2, -1531.4))
        rail(m, d, ring, z, 1.1, posts=2.4)
        for p, ax in (((6107.5, -1501.8), "u"), ((6111.0, -1503.6), "u"), ((6114.6, -1506.6), "u"), ((6110.5, -1507.8), "u"), ((6086.5, -1535.6), "u"), ((6092.0, -1535.2), "u")):
            q = cuv(p)[0]
            sk.bench(m, *q, z(*q), 1.9, ax, (160, 66, 48))
        for a, b in (((6114.6, -1512.8), (6112.4, -1511.6)), ((6097.9, -1527.0), (6097.5, -1529.4)), ((6093.0, -1536.0), (6090.6, -1536.2))):
            (u0, v0), (u1, v1) = cuv(a, b)                                  # the sloping boards with the names of the peaks
            s = Side((u0, v0), (u1, v1))
            g = z(u0, v0)
            for x in (0.25, s.L - 0.25):
                p = s.uv(x)
                m.box(WOOD, p[0] - 0.05, p[0] + 0.05, p[1] - 0.05, p[1] + 0.05, g - 0.3, g + 1.05, hue(WOOD, (128, 96, 70)))
            f = s.n * 0.32
            P = [(u0 + f[0], v0 + f[1], g + 0.98), (u1 + f[0], v1 + f[1], g + 0.98), (u1 - f[0], v1 - f[1], g + 1.16), (u0 - f[0], v0 - f[1], g + 1.16)]
            t = A.uv("cime")
            m.face(ATLAS, *P, (0, 0, 1), (255, 255, 255), uvs=[t[0], t[1], t[2], t[3]])
            m.face(METAL, *[(x, y, q - 0.03) for x, y, q in P], (0, 0, -1), (120, 124, 126))
        for p in ((6118.2, -1510.4), (6095.4, -1536.0)):                    # the coin telescopes
            u, v = cuv(p)[0]
            g = z(u, v)
            m.tube(METAL, [m.F.W(u, v, g - 0.2), m.F.W(u, v, g + 1.25)], 0.06, GREEN, 8)
            m.tube(METAL, [m.F.W(u - 0.2, v - 0.05, g + 1.32), m.F.W(u + 0.3, v + 0.05, g + 1.4)], 0.11, (70, 96, 120), 10)
        for p in ((6101.8, -1503.4), (6097.2, -1520.0)):
            u, v = cuv(p)[0]
            g = z(u, v)
            m.tube(METAL, [m.F.W(u, v, g), m.F.W(u, v, g + 0.85)], 0.2, (60, 116, 84), 12)


PAZZALLO = [CasaPazzallo, Tettoia, SalaPazzallo, MuroPazzallo]
VETTA = [StazioneVetta, CARRO2, Ristorante, Trasmettitore, Passeggio]
CHIESA = [Chiesa, Belvedere]
# the survey's own walls where the platforms and the new terrace stand
OLD_WALLS = {"salvatore_pazzallo": shapely.union_all([Polygon([(5976.0, -820.0), (5986.0, -820.0), (5983.4, -838.0), (5976.0, -838.0)]), box(5959.5, -852.0, 5978.4, -837.5)]),
             "salvatore_vetta": shapely.union_all([box(5996.5, -1556.0, 6008.5, -1533.5), Polygon([(5972.6, -1588.6), (5994.2, -1584.2), (5994.6, -1567.0), (5968.0, -1570.4)])]),
             "salvatore_chiesa": Polygon([(6086.0, -1512.8), (6099.0, -1518.0), (6096.0, -1526.0), (6091.4, -1534.4), (6079.6, -1530.0), (6082.0, -1517.0)])}


# ================================================================== the mast
MAST = (6048.6, -1534.2)


def antenna(root):
    """The transmitter's mast, 79 m: it goes to the "landmarks" group, which the streaming level keeps whole and shows from
    afar (as rivera_linea does with the gondola). Lattice, dishes, the red and white cylinder at the top."""
    lv = f"levels/{LEVEL_NAME}"
    rel = "art/shapes/landmarks/salvatore_antenna"
    out = os.path.join(root, *lv.split("/"), *rel.split("/"))
    if os.path.isdir(out):
        return 0
    zi = bng.LevelFiles(root)
    g = Ground(root, lv)
    F_ = Frame(MAST, (MAST[0] + 0.97, MAST[1] + 0.24))
    m, d = Mesh(F_), Mesh(F_)
    z0 = min(g(*F_.W(a, b, 0)[:2]) for a in (-5, 5) for b in (-5, 5))
    zb = 903.0
    half = lambda h: 4.7 + (1.05 - 4.7) * min(h / 35.5, 1.0)
    H = [0.0, 6.0, 11.0, 15.5, 19.5, 23.0, 26.2, 29.2, 32.0, 35.5, 38.5, 41.5, 44.5, 47.5, 50.5, 53.5, 56.8, 60.2]
    K = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    at = lambda k, h: (k[0] * half(h), k[1] * half(h), zb + h)
    for k in K:
        beam(m, (*at(k, 0)[:2], z0 - 1.0), at(k, 35.5), 0.34, 0.34, GALV)
        beam(m, at(k, 35.5), at(k, 60.2), 0.2, 0.2, GALV)
        m.box(METAL, k[0] * 4.7 - 0.8, k[0] * 4.7 + 0.8, k[1] * 4.7 - 0.8, k[1] * 4.7 + 0.8, z0 - 2.0, zb + 0.3, (164, 160, 150), skip=("-z",))
    for i, (a, b) in enumerate(zip(H[:-1], H[1:])):
        w = 0.14 if a < 35 else 0.09
        for j in range(4):
            p, q = K[j], K[(j + 1) % 4]
            beam(m, at(p, b), at(q, b), w, w, GALV)
            mid = tuple((np.array(at(p, b)) + np.array(at(q, b))) / 2)
            if a < 20:                                                  # K bracing below, crosses above
                beam(m, at(p, a), mid, w, w, GALV)
                beam(m, at(q, a), mid, w, w, GALV)
            else:
                beam(m, at(p, a), at(q, b), w, w, GALV)
                beam(m, at(q, a), at(p, b), w, w, GALV)
    for h in (6.0, 15.5, 19.5, 23.0, 29.2, 35.5, 47.5):                   # the platforms with their railings
        r = half(h) + 0.55
        slab(m, box(-r, -r, r, r).difference(box(-0.7, -0.7, 0.7, 0.7)), zb + h + 0.05, 0.08, (150, 156, 158))
        Q = [(-r, -r), (r, -r), (r, r), (-r, r), (-r, -r)]
        for p, q in zip(Q[:-1], Q[1:]):
            for t in (0.55, 1.05):
                beam(m, (*p, zb + h + t), (*q, zb + h + t), 0.05, 0.05, GALV)
    beam(m, (0.4, 0.0, z0), (0.4, 0.0, zb + 60.0), 0.5, 0.35, (120, 126, 130))   # the cables and the ladder
    beam(m, (-0.4, 0.25, z0), (-0.4, 0.25, zb + 60.0), 0.28, 0.28, (176, 180, 182))
    rng = np.random.default_rng(8)
    for h, a, r in ((13.0, 200, 1.3), (16.6, 40, 0.8), (17.4, 300, 0.9), (20.6, 120, 0.7), (21.0, 250, 0.9), (24.4, 20, 0.7), (24.6, 170, 0.6), (30.2, 290, 0.6), (30.6, 80, 0.6), (7.6, 330, 1.0), (8.4, 100, 0.8)):
        e = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        k = (half(h) + 0.75) / max(abs(e))
        dish(m, (*(e * k), zb + h), (*e, 0.03), r)
    for h in np.arange(37.0, 59.5, 2.2):                                   # the dipoles of the broadcast bands
        for j in range(4):
            e = np.array([(1, 0), (0, 1), (-1, 0), (0, -1)][j], float)
            p = e * (1.05 if h > 35.5 else half(h))
            beam(m, (*p, zb + h), (*(p + e * 1.1), zb + h), 0.07, 0.07, (206, 210, 212))
            t = np.array([-e[1], e[0]])
            for q in (0.55, 1.1):
                beam(m, (*(p + e * q - t * 0.7), zb + h), (*(p + e * q + t * 0.7), zb + h), 0.045, 0.045, (206, 210, 212))
    for i in range(6):                                                      # the cylinder: red and white bands
        c = ((206, 60, 44), (238, 236, 230))[i % 2]
        a, b = 60.2 + 2.1 * i, 60.2 + 2.1 * (i + 1)
        m.tube(METAL, [m.F.W(0, 0, zb + a), m.F.W(0, 0, zb + b)], 0.85, c, 14)
    slab(m, shapely.Point(0, 0).buffer(0.85, 4), zb + 72.8, 0.05, (206, 60, 44))
    m.tube(METAL, [m.F.W(0, 0, zb + 72.8), m.F.W(0, 0, zb + 79.0)], 0.07, GALV, 6)
    m.box(METAL, -4.2, -0.6, -4.4, -1.4, z0 - 1.0, zb + 2.6, (196, 198, 196), skip=("-z",))    # the cabins at its foot
    m.box(METAL, 1.0, 4.2, 0.8, 4.0, z0 - 1.0, zb + 2.4, (206, 208, 206), skip=("-z",))
    os.makedirs(out)
    mat = "mp_salvatore_antenna_metal"
    for k in list(m.parts):
        if k != mat:
            m.parts.setdefault(mat, ([], [], [], []))
            for i in range(4):
                m.parts[mat][i].extend(m.parts[k][i])
            del m.parts[k]
    o = np.array([*MAST, zb])
    mb = m.builder(o)
    mb.write_dae(os.path.join(out, "salvatore_antenna.dae"), name="salvatore_antenna", origin=o, detail=2, orient=False)
    t = bng.tsstatic(f"/{lv}/{rel}/salvatore_antenna.dae", o, collision=True)
    t["__parent"] = "landmarks"
    bng.write_materials(os.path.join(out, "main.materials.json"), [bng.material(mat, base_color=(1, 1, 1, 1), roughness=0.5, metallic=0.2, vert_color=True, ground_type="METAL")])
    top, own = f"{lv}/main/MissionGroup/items.level.json", f"{lv}/main/MissionGroup/landmarks/items.level.json"
    rows = lambda f: [json.loads(q) for q in zi.read(f).decode("utf-8").splitlines() if q.strip()] if f in zi.NameToInfo else []
    groups, new = rows(top), {}
    if "landmarks" not in {x.get("name") for x in groups}:
        new[top] = groups + [{"name": "landmarks", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "MissionGroup"}]
    new[own] = rows(own) + [t]
    for f, R in new.items():
        p = os.path.join(root, *f.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p):
            os.remove(p)                                                    # the level can be a hard-linked copy
        with open(p, "w", encoding="utf-8", newline="\n") as h:
            h.write("\n".join(json.dumps(x, separators=(",", ":")) for x in R) + "\n")
    return mb.triangle_count()


__all__ = ["PAZZALLO", "VETTA", "CHIESA", "OLD_WALLS", "MAST", "antenna", "figure", "LineString", "ATLAS"]
