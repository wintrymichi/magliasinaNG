"""Montebello, the middle castle of Bellinzona, by hand from free photos (2026-12-27): the ring of curtains with corbels and swallow-tailed
merlons between its two round towers, the keep with the row of openings under its roof, the gate house with the slots of the
drawbridge, the ravelin with its four blind arches and the outer gate, the palace, the long outer walls with their square merlons.

The survey (swissBUILDINGS3D) has every wall and roof in place, as bare blocks. The walls come back in the finer stone, stained dark
under the battlements as in the photos; the gate house and the north wall of the ravelin, which one walks through, are written
again. Photos: Wikimedia Commons, docs/castelli_bellinzona_foto.md.

Heights (m): inner court 312.3, wall walk 318.4, ravelin 311, eaves of the keep 333.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import bng
import castelli_kit as ck
import case_kit as kit
from castelli_kit import DAMP, FRAME, GREY, LIME, METAL, WALL, WOOD, Side
from case_kit import Frame
from castelli_sasso import board
from facciate import DEPTH, STONE, arch, around, rect
from locarno_castello import ogive
from lugano_riva import Extra, atlas

GROUP = "montebello"
BRIDGES = Polygon([(11768.0, 22403.5), (11768.0, 22406.5), (11780.0, 22409.0), (11782.5, 22405.0), (11777.0, 22403.5)]), Polygon([(11793.8, 22425.5), (11795.2, 22433.6), (11798.4, 22433.0), (11797.0, 22425.0)])
RAILS = [[(11773.3, 22404.1), (11775.1, 22404.1), (11777.3, 22404.35), (11779.4, 22405.15), (11781.2, 22405.85)], [(11773.3, 22405.8), (11774.9, 22405.8), (11776.8, 22406.1), (11778.7, 22406.75), (11780.65, 22407.45)],
         [(11794.95, 22429.0), (11795.4, 22430.75), (11795.95, 22433.0)], [(11796.6, 22428.7), (11797.15, 22430.45), (11797.65, 22432.6)]]
AREA = Polygon([(11611.05, 22310), (11640, 22440), (11640, 22560), (11700, 22560), (11812, 22440), (11832, 22440), (11832, 22426), (11810, 22370), (11780, 22310)])
GATEHOUSE = Polygon([(11761.3, 22402.6), (11761.3, 22411.6), (11769.4, 22412.4), (11770.2, 22409.0), (11773.2, 22408.2), (11773.6, 22400.2), (11766.3, 22399.7), (11766.2, 22402.0)])
OUTER = Polygon([(11777.3, 22424.0), (11777.3, 22429.4), (11804.9, 22427.6), (11802.6, 22424.9), (11798.8, 22423.8)])     # north wall of the ravelin
SLABS = [Polygon(p).buffer(0.8) for p in (                                # the roofs; every other slope of the survey is the top of a wall
    [(11756.4, 22411.1), (11752.4, 22423.7), (11758.8, 22424.4), (11761.6, 22414.3)],                 # keep
    [(11762.9, 22421.7), (11761.6, 22428.4), (11769, 22429.5), (11769.7, 22423.4)],                   # the tower with the gable
    [(11792.7, 22425.7), (11792.8, 22428.0), (11798.8, 22427.7), (11798.7, 22425.4)],                 # outer gate
    [(11778.1, 22395.5), (11775.0, 22399.6), (11778.2, 22402.8), (11783.2, 22402.5), (11783.6, 22397.9), (11781.1, 22395.4)])]        # turret

# the curtains of the ring, outside on the left: (points, top of the parapet)
NORTHWEST = [(11711.2, 22405.6), (11725.4, 22419.5), (11737.9, 22429.3), (11743.7, 22435.5)]
SOUTH = [(11766.4, 22401.35), (11746.3, 22396.4), (11712.7, 22396.9)]
NORTHEAST = [(11749.4, 22436.7), (11761.3, 22432.8), (11767.7, 22429.95)]
EAST = [(11769.6, 22424.4), (11770.7, 22417.7), (11769.8, 22410.2)]
WEST_TOWER = [(11712.6, 22396.9), (11710.4, 22395.9), (11707.8, 22396.0), (11705.2, 22398.0), (11704.7, 22399.9), (11704.9, 22401.6), (11705.5, 22403.2),
              (11707.8, 22405.2), (11709.3, 22405.5), (11711.3, 22405.3)]
NORTH_TOWER = [(11743.75, 22435.3), (11742.9, 22437.0), (11743.3, 22438.9), (11744.8, 22440.3), (11747.2, 22440.6), (11748.4, 22440.1), (11749.4, 22438.6), (11749.5, 22436.2)]
KEEP = [(11761.6, 22414.3), (11756.4, 22411.1), (11752.4, 22423.7), (11758.8, 22424.4)]
# the walls outside the ring: (points, swallow-tailed?)
ROWS = [([(11734.4, 22478.8), (11739.6, 22480.5), (11742.5, 22471.4), (11745.1, 22447.5)], True), ([(11732.3, 22470.3), (11730.9, 22476.1), (11734.6, 22477.3)], True),
        ([(11720.4, 22475.7), (11730.7, 22483.9), (11732.3, 22484.4), (11734.7, 22478.6)], False),
        ([(11646.1, 22386.6), (11646.2, 22391.8), (11651.2, 22391.9), (11665.9, 22408.9), (11664.8, 22410.4), (11665.5, 22412.5), (11667.5, 22413.3), (11669.4, 22411.7)], False),
        ([(11669.4, 22411.7), (11731.9, 22454.3), (11735.2, 22456.4), (11723.9, 22472.2)], False),
        ([(11772.0, 22395.9), (11744.0, 22384.4), (11705.5, 22368.9)], False), ([(11695.9, 22364.3), (11633.6, 22338.2)], False),
        ([(11705.4, 22367.3), (11697.0, 22362.4), (11694.7, 22368.3), (11703.0, 22372.6), (11705.4, 22367.3)], True),
        ([(11634.6, 22336.4), (11626.3, 22330.8), (11623.8, 22336.8), (11632.2, 22340.7), (11634.6, 22336.4)], True),
        ([(11712.6, 22483.2), (11688.6, 22509.6)], False), ([(11682.3, 22514.4), (11686.8, 22518.7), (11691.8, 22513.3), (11687.4, 22508.9), (11682.3, 22514.4)], True),
        ([(11658.2, 22544.8), (11672.7, 22526.9), (11683.8, 22515.8)], False),
        ([(11654.6, 22551.3), (11660.8, 22545.4), (11652.7, 22540.0), (11647.5, 22545.3), (11654.6, 22551.3)], True),
        ([(11804.2, 22426.8), (11782.8, 22401.7)], True)]
PASS = (11770.0, 22404.95)                                # a point on the axis of the way in through the gate house


def pairs(P):
    return list(zip(P[:-1], P[1:]))


class Montebello(Extra):
    F = Frame((11740.0, 22410.0), (11741.0, 22410.0))
    old, deck = {}, ()

    def build(self, A, g):
        self.A, self.g = A, g
        T = self.old.get(ck.OLD, np.zeros((0, 3, 3)))
        gone = shapely.union(GATEHOUSE, OUTER)
        C = T.mean(1) if len(T) else np.zeros((0, 3))
        self.T = T = T[~shapely.contains_xy(gone, C[:, 0], C[:, 1])]
        ck.again(self.m, T, self.shade)
        self.path = ck.Tops(np.concatenate([np.zeros((0, 3, 3)), *self.deck]))
        R = [self.old[k] for k in ck.ROOFS if k in self.old]
        R = np.concatenate(R) if R else np.zeros((0, 3, 3))
        C = R.mean(1) if len(R) else np.zeros((0, 3))
        k = np.any([shapely.contains_xy(p, C[:, 0], C[:, 1]) for p in SLABS], axis=0) & (C[:, 2] > 315)
        ck.slopes(self.m, R[k])
        k |= shapely.contains_xy(gone, C[:, 0], C[:, 1])
        ck.again(self.m, R[~k], self.shade)
        self.tops = ck.Tops(np.concatenate([T, R[~k]]))
        self.cortine()
        self.torri()
        self.mastio()
        self.palazzo()
        self.ponti()
        self.porta()
        self.rivellino()
        self.fuori()

    @staticmethod
    def shade(P, N):
        """Rain runs from the battlements down the walls: dark at the top of a face, pale at its foot."""
        z = P[:, 2].reshape(-1, 3)
        lo, hi = z.min(1), z.max(1)
        t = np.where((hi - lo)[:, None] > 3.0, (z - lo[:, None]) / np.maximum(hi - lo, 0.1)[:, None], 0.35).ravel()
        v = np.where(np.abs(N[:, 2]) > 0.7, 186.0, 236.0 - 62.0 * t)
        return v[:, None] * np.array([1.0, 0.985, 0.955])

    def side(self, p, q, z0=300.0, z1=330.0):
        return Side(self, self.A, p, q, z0, z1)

    def on(self, a, b, z0, z1):
        return self.side(*ck.on_wall(self.T, a, b, z0, z1), z0, z1)

    def at(self, x, y):
        return x - 11740.0, y - 22410.0

    # -------------------------------------------------------------- the ring
    def cortine(self):
        """Corbels, a parapet that stands out over them, merlons; slits and the holes of the scaffolds in the wall below."""
        rng = np.random.default_rng(2)
        for P, top in ((NORTHWEST, 319.9), (SOUTH, 320.2), (NORTHEAST, 319.9), (EAST, 320.2)):
            for k, (a, b) in enumerate(pairs(P)):
                a, b = ck.on_wall(self.T, a, b, 315.0, 319.0)
                with self.side(a, b) as f:
                    self.sporto(f, 0.0, f.L, top)
                    for u in np.arange(3.2, f.L - 1.5, 6.4):
                        ck.loop(f, u, top - 5.2 + rng.uniform(-0.5, 0.5), 0.16, 0.6)
                    ck.putlogs(f, top - 8.0, top - 3.4, rng, 0.14)
                    if P is NORTHWEST and k == 2:            # the one window of the long front, by the north tower
                        ck.framed(f, f.L - 3.2, top - 5.4, 0.8, 1.1, "buio", applied=True, w_frame=0.22, col=(214, 208, 194))
        rail = [(11712.8, 22404.8), (11720.5, 22412.3), (11723.1, 22415.4), (11738.6, 22427.5), (11744.7, 22434.0)]
        self.ringhiera(rail, 318.42)
        self.ringhiera([(11745.5, 22434.4), (11750.4, 22434.1), (11760.6, 22430.8), (11762.4, 22430.0)], 318.4)
        self.ringhiera([(11714.9, 22398.75), (11746.3, 22398.75), (11761.0, 22402.45)], 318.25)

    def sporto(self, f, u0, u1, top, out=0.42, pitch=2.15, w=1.22, h=1.4):
        ck.corbels(f, u0, u1, top - 2.45, 1.05, out, GREY, pitch=0.72)
        ck.crenels(f, u0, u1, top - 1.4, top, top + h, pitch, w, (188, 185, 178), v=DEPTH + out, thick=out + 0.32, loops=4)

    def ringhiera(self, P, z):
        """The steel railing on the inner edge of the wall walk."""
        for a, b in pairs(P):
            a, b = np.asarray(a), np.asarray(b)
            L = np.hypot(*(b - a))
            for h in (0.08, 0.55, 1.05):
                self.d.tube(METAL, [(*a, z + h), (*b, z + h)], 0.022, (120, 126, 130), k=4)
            for t in np.linspace(0, 1, max(2, int(L / 1.6))):
                p = a + (b - a) * t
                self.d.tube(METAL, [(*p, z), (*p, z + 1.05)], 0.028, (120, 126, 130), k=4)

    def torri(self):
        """The two round towers: a crown higher than the curtains, on corbels of its own."""
        for P, floor, gap in ((WEST_TOWER, 320.6, 322.8), (NORTH_TOWER, 320.3, 321.9)):
            c = np.mean(P, 0)
            for a, b in pairs(P):
                with self.side(a, b) as f:
                    if f.L < 1.0:
                        continue
                    ck.corbels(f, 0.0, f.L, gap - 3.0, 1.05, 0.45, GREY, pitch=0.68)
            Q = [tuple(c + (np.asarray(p) - c) * (1 + 0.45 / np.hypot(*(np.asarray(p) - c)))) for p in P]
            for i, (a, b) in enumerate(pairs(Q)):
                with self.side(a, b) as f:
                    ck.crenels(f, 0.0, f.L, gap - 1.95, gap, gap + 1.45, f.L if f.L < 3 else 2.2, min(1.25, f.L * 0.62), (194, 191, 184), thick=0.5)
            ck.floor(self.m, self.F, Q, floor)
        for a, b, zs in ((WEST_TOWER[4], WEST_TOWER[5], (312.5, 316.5)), (WEST_TOWER[6], WEST_TOWER[7], (314.0,)), (NORTH_TOWER[2], NORTH_TOWER[3], (309.0, 314.5)), (NORTH_TOWER[4], NORTH_TOWER[6], (312.0,))):
            with self.side(a, b) as f:
                for z in zs:
                    ck.loop(f, f.L / 2, z, 0.2, 0.55, v=DEPTH + 0.03)

    def mastio(self):
        """The keep: a row of square openings close under the slab roof, slits, two finials."""
        E = 333.0
        for k, (a, b) in enumerate(pairs([*KEEP, KEEP[0]])):
            with self.on(a, b, 326.0, 332.0) as f:
                n = {0: 2, 1: 5, 2: 2, 3: 4}[k]
                for i in range(n):
                    u = f.L * (i + 0.5) / n
                    f.d.picture("mp_kit_atlas", u, DEPTH, E - 1.75, 1.05, 1.3, "+v", self.A, "buio", off=0.02)
                    f.d.box(STONE, u - 0.62, u + 0.62, DEPTH, DEPTH + 0.05, E - 1.87, E - 1.75, FRAME, 2.0, skip=("-v",))
                for u, z in ((0.5, E - 5.0), (0.28, E - 8.2), (0.74, E - 8.2), (0.5, E - 12.0)):
                    ck.loop(f, f.L * u, z, 0.16, 0.65)
                ck.putlogs(f, E - 15.0, E - 3.0, np.random.default_rng(40 + k), 0.2)
        for x, y in ((11757.6, 22415.4), (11756.6, 22420.6)):
            u, v = self.at(x, y)
            bk.lathe(self.d, METAL, u, v, [(0.24, 334.9), (0.1, 335.7), (0.04, 336.2)], (130, 134, 128), 8)
            self.d.tube(METAL, [(x, y, 336.1), (x, y, 338.4)], 0.02, (90, 92, 94), k=4)
            self.d.blob(METAL, (x, y, 336.35), (0.13, 0.13, 0.13), (150, 140, 96), np.random.default_rng(1), k=5)

    def palazzo(self):
        """The palace round its own small court and the chapel house in the west corner: few framed windows, irons, slits."""
        def openings(a, b, z0, z1, L):
            with self.on(a, b, z0, z1) as f:
                for s, z, w, h, cell in L:
                    u = f.L * (1 - s)
                    if cell == "feritoia":
                        ck.loop(f, u, z, w, h)
                    elif cell == "portone":
                        f.d.picture("mp_kit_atlas", u, DEPTH, z, w, h, "+v", self.A, cell, off=0.02)
                        f.relief(around(rect(u, z, w, h), 0.2), DEPTH - 0.02, DEPTH + 0.07, FRAME)
                    else:
                        ck.framed(f, u, z, w, h, cell, applied=True)
        P, I = "f_pietra", "f_ferro"
        openings((11743.8, 22405.0), (11737.6, 22405.4), 312.0, 324.0, [(0.72, 314.3, 0.85, 1.05, I), (0.72, 317.6, 0.85, 1.1, P), (0.72, 320.9, 0.8, 1.0, P), (0.28, 318.0, 0.15, 0.8, "feritoia")])
        openings((11737.6, 22405.4), (11733.2, 22410.0), 312.0, 324.0, [(0.5, 315.4, 0.16, 0.8, "feritoia"), (0.4, 320.6, 0.6, 0.7, P)])
        openings((11731.3, 22414.4), (11735.6, 22416.7), 312.0, 323.0, [(0.5, 313.0, 1.1, 2.2, "portone"), (0.5, 318.6, 0.16, 0.7, "feritoia")])
        openings((11735.6, 22416.7), (11741.5, 22421.5), 312.0, 323.0, [(0.3, 316.0, 0.16, 0.7, "feritoia"), (0.7, 319.0, 0.16, 0.7, "feritoia")])
        openings((11741.5, 22421.5), (11748.5, 22423.6), 312.0, 323.0, [(0.5, 317.0, 0.55, 0.65, I), (0.8, 320.4, 0.16, 0.7, "feritoia")])
        openings((11749.3, 22408.9), (11745.8, 22406.5), 312.0, 324.0, [(0.5, 316.4, 0.7, 0.9, I), (0.5, 320.2, 0.8, 1.05, P)])
        openings((11723.8, 22402.2), (11719.8, 22404.6), 310.5, 319.0, [(0.45, 311.7, 1.0, 1.3, "buio"), (0.55, 314.6, 0.8, 0.95, P), (0.5, 317.2, 0.5, 0.6, P)])
        openings((11729.9, 22415.3), (11723.8, 22402.6), 310.5, 318.0, [(0.18, 312.6, 1.15, 2.2, "portone"), (0.45, 313.4, 0.8, 1.05, P), (0.75, 313.4, 0.8, 1.05, P), (0.6, 316.4, 0.7, 0.8, P)])
        for x, y, z in ((11745.0, 22409.2, 327.0), (11724.9, 22409.0, 322.6)):
            ck.chimney(self.d, *self.at(x, y), z - 2.6, z, 0.75)
        u, v = self.at(11731.5, 22403.4)                     # the dark board of the museum in the court
        z = self.g(11731.5, 22403.4)
        self.d.box(METAL, u - 0.75, u + 0.75, v - 0.05, v + 0.05, z, z + 1.9, (40, 40, 42))
        for face in ("+v", "-v"):
            self.d.picture("mp_kit_atlas", u, v + (0.05 if face == "+v" else -0.05), z + 0.15, 1.3, 1.6, face, self.A, "s_museo", off=0.012)
        # the finials and the vane of the small roofs
        for x, y, z in ((11769.4, 22404.1, 326.9), (11779.6, 22398.8, 320.8)):
            bk.lathe(self.d, METAL, *self.at(x, y), [(0.2, z), (0.09, z + 0.6), (0.03, z + 1.1)], (126, 132, 126), 8)
            self.d.tube(METAL, [(x, y, z + 1.0), (x, y, z + 2.2)], 0.018, (90, 92, 94), k=4)

    # -------------------------------------------------------------- the way in
    def porta(self):
        """The gate house at the south-east corner of the ring: the arch under the two slots of the drawbridge, a crown on corbels,
        and behind it the house over the passage, with its windows to the court."""
        G, E = 311.7, 324.7
        NE, SE, SW, NW = (11772.45, 22407.75), (11772.95, 22400.6), (11766.6, 22400.1), (11766.9, 22408.2)
        gate = lambda f, y: abs((y - f.m.F.O[1]) / f.m.F.T[1])            # u of the point of the wall at this y
        with self.side(NE, SE, 303.0, E) as f:
            u = gate(f, PASS[1])
            door = arch(u, G, 2.1, 3.0, 13)
            win = ck.framed(f, u + 2.4, 317.0, 0.8, 0.95)
            ck.wall(f, 303.0, 321.9, GREY, [(door, None), (win, "f_pietra")])
            f.relief(around(door, 0.42), DEPTH - 0.02, DEPTH + 0.06, FRAME)
            for s in (-0.95, 0.95):                          # the slots of the beams, the beams down, their chains
                f.d.picture("mp_kit_atlas", u + s, DEPTH, 314.9, 0.36, 5.4, "+v", self.A, "buio", off=0.02)
                f.d.box("mp_kit_legno", u + s - 0.12, u + s + 0.12, 0.0, DEPTH + 3.4, 314.75, 314.99, (120, 78, 56))
                f.d.tube(METAL, [f.d.F.W(u + s, DEPTH + 3.25, 314.8), f.d.F.W(u + s, DEPTH + 3.6, G + 0.1)], 0.025, (70, 68, 66), k=4)
            self.corona(f, E)
        with self.side(SE, SW, 303.0, E) as f:
            ck.wall(f, 303.0, 321.9, GREY)
            ck.loop(f, f.L * 0.5, 317.2, 0.2, 0.7)
            self.corona(f, E)
        with self.side(SW, NW, 311.0, E) as f:
            ck.wall(f, 311.0, E, GREY, [(arch(gate(f, PASS[1]), G + 0.5, 2.4, 2.9, 13), None)])
        with self.side(NW, NE, 303.0, E) as f:
            ck.wall(f, 303.0, 321.9, DAMP)
            ck.loop(f, f.L * 0.6, 316.0, 0.2, 0.7)
            self.corona(f, E)
        W, H = (11761.65, 22402.5), (11761.65, 22411.05)     # the house: to the court, to the north, to the east over the curtain
        with self.side(W, H, 311.0, 321.0) as f:
            u = gate(f, PASS[1])
            way = arch(u, G + 0.4, 2.4, 2.8, 13)
            up = [ck.framed(f, x, 318.0, 0.85, 1.15) for x in (1.5, 4.3, 7.0)]
            low = [ck.framed(f, x, 313.7, 0.8, 1.05) for x in (5.2, 7.4)]
            ck.wall(f, 311.0, 320.75, (240, 234, 220), [(way, None), *[(h, "f_pietra") for h in (*up, *low)]], LIME, bare=313.6)
        with self.side(H, (11769.6, 22412.1), 308.0, 322.4) as f:
            shape = Polygon([(0, 308), (f.L, 308), (f.L, 322.2), (0, 320.75)])
            bk.outline_wall(f, shape, [(ck.framed(f, f.L * 0.5, 317.6, 0.75, 1.0), "f_pietra")], GREY, WALL, tile=ck.WALL_TILE)
        with self.side((11769.6, 22412.1), (11770.0, 22408.0), 303.0, 322.0) as f:
            ck.wall(f, 303.0, 321.9, DAMP)
        with self.side((11766.3, 22400.3), W, 311.0, 324.0) as f:
            bk.outline_wall(f, Polygon([(0, 311), (f.L, 311), (f.L, 320.75), (0, 323.7)]), [], GREY, WALL, tile=ck.WALL_TILE)
        for y, z, s in ((PASS[1] - 1.25, 314.75, 1), (PASS[1] + 1.25, 314.75, -1)):          # the passage under a ceiling of beams
            a, b = ((11772.7, y), (11761.8, y)) if s < 0 else ((11761.8, y), (11772.7, y))
            with self.side(a, b, 309.5, z) as f:
                f.m.face(LIME, (0, DEPTH, 309.5), (f.L, DEPTH, 309.5), (f.L, DEPTH, z), (0, DEPTH, z), (0, 1, 0), (226, 218, 200), ck.LIME_TILE)
                f.d.picture("mp_kit_atlas", f.L * 0.6, DEPTH, 312.25, 1.0, 2.0, "+v", self.A, "portone", off=0.02)
        P = [self.at(x, y) for x, y in ((11761.8, 22403.7), (11772.7, 22403.7), (11772.7, 22406.2), (11761.8, 22406.2))]
        self.m.poly_flat("mp_kit_legno", P, 314.72, False, (170, 120, 84), 1.0)
        for x in np.arange(11762.6, 11772.5, 1.1):
            u, v = self.at(x, PASS[1])
            self.d.box("mp_kit_legno", u - 0.1, u + 0.1, v - 1.25, v + 1.25, 314.5, 314.73, (150, 104, 72))
        P = [self.at(x, y) for x, y in ((11769.6, 22403.7), (11772.9, 22403.7), (11772.9, 22406.2), (11769.6, 22406.2))]
        self.m.poly_flat(WALL, P, G - 0.06, True, (150, 146, 138), ck.WALL_TILE)

    def corona(self, f, E):
        """The top of the gate house, a little proud on corbels, two openings to a side."""
        o = 0.4
        ck.corbels(f, 0.0, f.L, 320.85, 1.05, o, GREY, pitch=0.8)
        holes = [rect(f.L * s, 323.1, 0.8, 1.0) for s in (0.3, 0.7)]
        body = box(-o, 321.9, f.L + o, E).difference(shapely.unary_union(holes))
        f.plate(f.m, WALL, body, DEPTH + o, (204, 200, 192), ck.WALL_TILE)
        for h in holes:
            f.rim(f.m, WALL, h.exterior.coords, DEPTH - 0.1, DEPTH + o, (204, 200, 192), inward=True)
            a, b, c, e = h.bounds
            f.d.picture("mp_kit_atlas", (a + c) / 2, DEPTH - 0.1, b, c - a, e - b, "+v", self.A, "buio", off=0.0)

    def ponti(self):
        """The path of the level crosses the two ditches on a deck with concrete kerbs: the same deck in planks, wooden rails."""
        for tri in self.deck:
            n = bng.flat_normals_soup(tri.reshape(-1, 3))
            P, N, T, C = self.m.parts.setdefault("mp_kit_legno", ([], [], [], []))
            P.extend(tri)
            N.extend((n * np.where(n[:, 2:] < 0, -1, 1)).reshape(-1, 3, 3))
            T.extend(tri[:, :, 1::-1] * 1.0)
            C.extend(np.tile(np.array([0.68, 0.54, 0.43, 1.0]), (len(tri), 3, 1)))
        for P in RAILS:
            Z = [self.path(*p) or self.g(*p) for p in P]
            for (a, za), (b, zb) in pairs(list(zip(P, Z))):
                F = Frame(a, b)
                L = float(np.hypot(*np.subtract(b, a)))
                m, d = kit.Mesh(F), kit.Mesh(F)
                for s in (-1, 1):
                    d.face("mp_kit_legno", (0, 0, za - 0.32), (L, 0, zb - 0.32), (L, 0, zb + 0.03), (0, 0, za + 0.03), (0, s, 0), (120, 88, 68), 1.0)
                m.box("mp_kit_legno", -0.05, 0.05, -0.05, 0.05, za - 0.3, za + 1.05, (128, 92, 70))
                for h in (0.55, 1.05):
                    d.tube(METAL, [F.W(0, 0, za + h), F.W(L, 0, zb + h)], 0.045, (118, 84, 64), k=5)
                bk.merge(self.m, m)
                bk.merge(self.d, d)
            self.m.box("mp_kit_legno", *np.add(self.at(*P[-1])[0], (-0.05, 0.05)), *np.add(self.at(*P[-1])[1], (-0.05, 0.05)), Z[-1] - 0.3, Z[-1] + 1.05, (128, 92, 70))

    def rivellino(self):
        """The north wall of the ravelin: the outer gate under its little house, corbels and merlons outside, four blind arches inside;
        the east wall gets its merlons with the other rows."""
        G, WALK, TOP = 310.72, 316.4, 318.1
        A_, B_ = (11777.6, 22428.8), (11804.2, 22426.8)
        x_of = lambda f, x: abs((x - f.m.F.O[0]) / f.m.F.T[0])
        with self.side(A_, B_, 303.5, TOP) as f:
            u, a, b = x_of(f, 11795.5), x_of(f, 11792.6), x_of(f, 11798.9)
            door = arch(u, G, 2.3, 3.25, 13)
            ck.wall(f, 303.5, 316.7, GREY, [(door, None)])
            f.relief(around(door, 0.45), DEPTH - 0.02, DEPTH + 0.07, (204, 202, 194))
            for u0, u1 in ((0.0, a), (b, f.L)):
                self.sporto(f, u0, u1, TOP, h=1.55)
            f.m.box(WALL, a, b, 0.0, DEPTH + 0.45, 316.7, 320.15, (204, 200, 192), ck.WALL_TILE, skip=("-v",))         # the house over the gate
            ck.corbels(f, a, b, 315.6, 1.1, 0.45, GREY, pitch=0.85)
            for x, w, h in ((a + 1.2, 0.5, 0.9), (u, 0.3, 0.9), (b - 1.2, 0.5, 0.9)):
                f.d.picture("mp_kit_atlas", x, DEPTH + 0.45, 318.5, w, h, "+v", self.A, "buio", off=0.015)
            for s in (-1.0, 1.0):
                f.d.picture("mp_kit_atlas", u + s, DEPTH + 0.45, 316.75, 0.32, 1.9, "+v", self.A, "buio", off=0.02)
                f.d.picture("mp_kit_atlas", u + s, DEPTH, 313.9, 0.32, 1.7, "+v", self.A, "buio", off=0.02)
                f.d.box("mp_kit_legno", u + s - 0.12, u + s + 0.12, 0.0, DEPTH + 3.0, 314.65, 314.9, (120, 78, 56))
            for s in (-1, 1):                                # the leaves stand open
                f.m.box("mp_kit_legno", u + s * 1.12 - 0.05, u + s * 1.12 + 0.05, -0.95, 0.1, G, G + 2.35, (150, 96, 60))
            for x in np.arange(2.4, a - 1.0, 4.6):
                ck.loop(f, x, 312.6, 0.16, 0.65)
            ck.putlogs(f, 309.8, 315.0, np.random.default_rng(6), 0.14, holes=[(door, 0)])
        with self.side((11799.0, 22424.35), (11777.9, 22425.75), 303.5, WALK) as f:          # the inner face
            u = x_of(f, 11795.5)
            door = arch(u, G - 0.2, 2.5, 3.5, 13)
            blind = [arch(x_of(f, x), 311.0, 2.35, 3.7, 13) for x in (11790.9, 11787.4, 11783.9, 11780.4)]
            body = box(0, 303.5, f.L, WALK).difference(shapely.unary_union([door, *blind]))
            f.plate(f.m, WALL, body, DEPTH, GREY, ck.WALL_TILE)
            for h in blind:                                  # niches 1.1 m deep
                f.rim(f.m, WALL, h.exterior.coords, DEPTH - 1.1, DEPTH, DAMP, inward=True, tile=ck.WALL_TILE)
                f.plate(f.m, WALL, h, DEPTH - 1.1, (150, 147, 141), ck.WALL_TILE)
            f.rim(f.m, WALL, door.exterior.coords, DEPTH - 0.6, DEPTH, DAMP, inward=True, tile=ck.WALL_TILE)
            f.m.box(WALL, x_of(f, 11798.9), x_of(f, 11792.6), -0.6, 0.0, WALK, 319.95, (204, 200, 192), ck.WALL_TILE, skip=("-z",))
            f.d.picture("mp_kit_atlas", x_of(f, 11794.2), 0.0, WALK, 0.95, 1.95, "+v", self.A, "portone", off=0.02)
            f.d.picture("mp_kit_atlas", x_of(f, 11797.0), 0.0, 317.5, 0.8, 1.2, "+v", self.A, "buio", off=0.02)
        for s in (-1, 1):                                    # the sides of the passage
            x0, x1 = 11795.55 + s * 1.2, 11795.45 + s * 1.3
            p, q = (x0, 22427.4), (x1, 22424.6)
            a, b = (p, q) if s > 0 else (q, p)
            F = Frame(p, q)
            m = kit.Mesh(F)
            m.face(WALL, (0, 0, 309.0), (2.9, 0, 309.0), (2.9, 0, 314.3), (0, 0, 314.3), (0, 1 if s > 0 else -1, 0), DAMP, ck.WALL_TILE)
            m.face(WALL, (0, 0, 309.0), (2.9, 0, 309.0), (2.9, 0, 314.3), (0, 0, 314.3), (0, -1 if s > 0 else 1, 0), DAMP, ck.WALL_TILE)
            bk.merge(self.m, m)
        self.m.poly_flat(WALL, [self.at(*p) for p in ((11794.0, 22424.5), (11797.0, 22424.3), (11797.0, 22427.4), (11794.0, 22427.6))], 313.95, False, DAMP, 4.0)
        with self.side((11778.0, 22425.6), (11777.65, 22428.75), 303.5, TOP) as f:           # its free end over the ditch
            ck.wall(f, 303.5, TOP, GREY)
        ck.floor(self.m, self.F, [(11777.9, 22425.75), (11777.7, 22428.5), (11804.0, 22426.5), (11802.0, 22424.2), (11799.0, 22424.35)], WALK)
        for x in (11792.75, 11798.75):                       # the gable ends of the house over the gate
            for s in (-1, 1):
                a, b = ((x, 22427.4), (x, 22424.95)) if s > 0 else ((x, 22424.95), (x, 22427.4))
                F = Frame(a, b)
                m = kit.Mesh(F)
                L = float(np.hypot(*np.subtract(a, b)))
                m.face(WALL, (0, 0, WALK), (L, 0, WALK), (L, 0, 320.4), (0, 0, 320.4), (0, 1, 0), (204, 200, 192), ck.WALL_TILE)
                bk.merge(self.m, m)
        for a, b in pairs([(11778.4, 22424.9), (11780.3, 22418.1), (11779.4, 22410.1)]):      # a rail on the low wall along the ditch
            self.d.tube(METAL, [(*a, 311.75), (*b, 311.75)], 0.03, (96, 98, 100), k=4)

    def fuori(self):
        """The walls outside the ring: merlons on the heights they have, corbels where the photos show them, floodlights."""
        for P, tail in ROWS:
            for a, b in pairs(P):
                L = float(np.hypot(*np.subtract(b, a)))
                if L < 1.2:
                    continue
                with self.side(a, b) as f:
                    ck.row(f, self.tops, tail, pitch=2.15 if tail else 2.3, w=1.2 if tail else 1.15, h=1.4 if tail else 1.2)
        for a, b, z in (((11734.4, 22478.8), (11739.6, 22480.5), 306.2), ((11739.6, 22480.5), (11742.5, 22471.4), 306.2), ((11742.5, 22471.4), (11745.1, 22447.5), 306.2),
                        ((11720.4, 22475.7), (11730.7, 22483.9), 294.4), ((11804.2, 22426.8), (11782.8, 22401.7), 316.2)):
            with self.on(a, b, z - 3.0, z + 1.0) as f:
                ck.corbels(f, 0.0, f.L, z, 0.9, 0.3, GREY, pitch=0.75)
        with self.on((11783.2, 22402.0), (11778.4, 22395.9), 308.0, 317.0) as f:
            ck.loop(f, f.L * 0.5, 314.0)
        with self.on((11761.6, 22428.4), (11769.0, 22429.5), 315.0, 319.5) as f:            # the tower with the gable, over the curtain
            ck.corbels(f, 0.0, f.L, 317.3, 1.0, 0.3, GREY, pitch=0.8)
            for u in (0.3, 0.7):
                f.d.picture("mp_kit_atlas", f.L * u, DEPTH, 318.7, 0.7, 0.9, "+v", self.A, "buio", off=0.02)
            ck.loop(f, f.L * 0.5, 313.2, 0.18, 0.6)
        with self.on((11769.0, 22429.5), (11769.7, 22423.4), 315.0, 319.5) as f:
            ck.corbels(f, 0.0, f.L, 317.3, 1.0, 0.3, GREY, pitch=0.8)
            f.d.picture("mp_kit_atlas", f.L * 0.4, DEPTH, 318.7, 0.9, 0.95, "+v", self.A, "buio", off=0.02)
        for x, y, s in ((11698.5, 22418.0, 1), (11722.5, 22433.0, 1), (11787.0, 22436.5, -1), (11757.0, 22444.5, -1), (11718.0, 22389.0, 1)):
            ck.flood(self.d, *self.at(x, y), self.g(x, y), 1.5, turn=s)


BUILDINGS = [Montebello]


# ------------------------------------------------------------------ pictures
def cells(A, rng):
    ck.base_cells(A, rng)
    im = ck.pane(110, 150, rng)
    d = ImageDraw.Draw(im)
    for x in range(12, 110, 21):
        d.line([(x, 0), (x, 150)], fill=(30, 28, 28, 255), width=4)
    for y in range(16, 150, 30):
        d.line([(0, y), (110, y)], fill=(30, 28, 28, 255), width=4)
    A.put("f_ferro", im)
    A.put("s_museo", board("Castello di Montebello", ["Museo civico", "archeologia", "", "10 - 18", "", "Burg · Château · Castle"], 300, 370))


def textures():
    rng = np.random.default_rng(1462)
    return ck.files(rng), atlas(rng, cells)


def montebello_step(root, report=None):
    if not bk.has(root, GROUP):
        Montebello.old = ck.take_stone(root, AREA)
        ground = shapely.union_all(BRIDGES)
        Montebello.deck = bk.take_ground(root, ground, ("mp_path_paved",), lift=0.0)
        bk.take_ground(root, ground, ("mp_bridge_parapet",))
    return bk.step(GROUP, BUILDINGS, textures, root, report, origin_z=310.0, mats=ck.materials)
