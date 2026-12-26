"""The bus terminal of Lugano on Corso Pestalozzi by hand (2026-12-25, michi: "modellare manualmente la pensilina di
Lugano e dintorni"): Mario Botta's canopy of white steel and milky panels.

Shapes from the photos (docs/lugano_foto.md), sizes from swisstopo's surface model: a high nave 70 m long over the middle
bus lane, open at both ends and split along the ridge by a slot with cross girders; its two walls of milky panels hang
from the roof and stop three metres over the ground on box beams, whose ends are white louvres; outside each beam a lower
wing; four pairs of round columns carry it all. South of the second bus lane a lower canopy with the row of kiosks behind.
On the platforms: benches, bins, timetables, departure boards, clocks, ticket machines. Company names are parodies.

Frame: u along the canopy from its west end, v towards the south (the car park), z absolute. MODULE is the step of the
steel frames; the panels are a quarter of it.
"""
import glob, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import box
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as lr
import luoghi
import pensilina_case
from config import LEVEL_NAME
from lugano_lago import _replace

ORIGIN, AXIS = (6393.4385, 1717.1792), (0.96660, -0.25630)
FRAME = kit.Frame(ORIGIN, (ORIGIN[0] + AXIS[0], ORIGIN[1] + AXIS[1]), right=True)
L, MODULE = 70.56, 2.94
PANEL, SKY, SLAT = "mp_kit_parete", "mp_kit_soffitto", "mp_kit_lamelle"
METAL, STONE, ATLAS = "mp_kit_metal", "mp_kit_stone", "mp_kit_atlas"
STEEL, SHADE, CONCRETE, GREY = (232, 232, 224), (206, 204, 192), (150, 150, 146), (128, 126, 120)
ASPHALT, KERB, LINE = (84, 84, 86), (168, 164, 156), (226, 226, 222)
WHITE = (255, 255, 255)
LOW, WING, NAVE = 277.55, 279.56, 281.54            # the foot of the hanging walls, the wings' top, the nave's top
BEAMS = ((4.30, 5.05), (15.35, 16.10))              # the two box beams (v)
PAIRS = (14.0, 16.9, L - 16.9, L - 14.0)            # the columns under each beam (u)
SLOT = (9.85, 10.55)                                # the open slot along the ridge (v)
ISLANDS = ((-0.9, 71.4, 3.2, 8.2), (-0.4, 71.2, 12.7, 17.3))   # platforms: u0, u1, v0, v1; the southern one is the pavement of the level
SOUTH = (24.15, 28.50, 29.25)                       # the south canopy: its edge, and the box beam it hangs from
KIOSKS = ((1.8, 32.0, 277.74), (39.0, 69.2, 277.40))
KIOSK_V = (28.9, 34.0)
STEP = 0.14                                         # m: the platforms over the roadway


class Pensilina:
    F = FRAME
    ZLO, ZHI = 270.0, 284.5

    def outline(self):
        return box(-1.2, -0.6, L + 1.6, 35.2)

    # ------------------------------------------------------------ pieces
    def ground(self, u, v):
        return self.g(*self.F.W(u, v, 0)[:2])

    def panel(self, u0, u1, v, z0, z1, side, share=(0.0, 1.0)):
        """A wall of milky panels along u at v, its picture `share` of the height; side: +1 / -1 looks to +v / -v."""
        a, b = (u0, u1) if side < 0 else (u1, u0)
        self.m.face(PANEL, (a, v, z0), (b, v, z0), (b, v, z1), (a, v, z1), (0, side, 0), WHITE,
                    uvs=[(a / MODULE, share[0]), (b / MODULE, share[0]), (b / MODULE, share[1]), (a / MODULE, share[1])])

    def roof(self, v0, v1, z, wide=4.95):
        """A roof skin: milky from below, the same panels from above, white steel round it."""
        uv = lambda u, v: (u / MODULE, (v - v0) / wide)
        q = [(0, v0), (L, v0), (L, v1), (0, v1)]
        for up, zz in ((-1, z - 0.24), (1, z)):
            self.m.face(SKY, *[(u, v, zz) for u, v in q], (0, 0, up), WHITE, uvs=[uv(*p) for p in q])

    def edge(self, v0, v1, z, h=0.26, ends=True):
        """The white steel channel along the free edge of a roof and across its two ends."""
        for a, b in ((v0, v0 + 0.1), (v1 - 0.1, v1)):
            self.m.box(METAL, -0.05, L + 0.05, a, b, z - h, z + 0.03, STEEL)
            self.d.box(METAL, -0.05, L + 0.05, a - 0.05, b + 0.05, z - 0.02, z + 0.05, STEEL)
        if ends:
            for u, s in ((0.0, 1), (L, -1)):             # an I section: web, two flanges
                a, b = sorted((u, u + s * 0.04))
                self.m.box(METAL, a, b, v0, v1, z - h, z, STEEL)
                a, b = sorted((u - s * 0.07, u + s * 0.1))
                for zz in (z - h - 0.02, z - 0.01):
                    self.d.box(METAL, a, b, v0, v1, zz, zz + 0.045, STEEL)

    def beam(self, v0, v1, z1, out):
        """A box beam hung from the frames: panels on the side `out` looks to, metal below with its round lamps, louvres
        at the ends. The other side is the wall of the nave, or the one over the kiosks."""
        v = v0 if out < 0 else v1
        self.panel(0, L, v, LOW, z1, out, (0.0, 0.5))
        self.m.box(METAL, 0, L, v0, v1, LOW - 0.03, LOW, SHADE)
        for a in (v0, v1):
            self.d.box(METAL, -0.04, L + 0.04, a - 0.04, a + 0.04, LOW - 0.07, LOW + 0.04, STEEL)
        for u in np.arange(MODULE, L - 1, MODULE):
            self.d.box(METAL, u - 0.09, u + 0.09, (v0 + v1) / 2 - 0.09, (v0 + v1) / 2 + 0.09, LOW - 0.045, LOW - 0.03, (120, 116, 104))
        n = max(1, round((v1 - v0) / 0.75))
        for u, s in ((0.0, -1), (L, 1)):
            a, b = (v0, v1) if s > 0 else (v1, v0)
            self.m.face(SLAT, (u, a, LOW), (u, b, LOW), (u, b, z1), (u, a, z1), (s, 0, 0), WHITE,
                        uvs=[(0, 0), (n, 0), (n, (z1 - LOW) / 2), (0, (z1 - LOW) / 2)])
            for w in (v0 - 0.05, v1 - 0.05):
                self.d.box(METAL, u - 0.07, u + 0.07, w, w + 0.1, LOW - 0.05, z1 + 0.05, STEEL)

    def column(self, u, v):
        z = self.ground(u, v)
        self.m.tube(STONE, [self.F.W(u, v, z - 0.3), self.F.W(u, v, LOW)], 0.225, CONCRETE, k=14)

    def platform(self, u0, u1, v0, v1):
        """A platform with a pale kerb and a white line, following the ground."""
        us = np.linspace(u0, u1, int((u1 - u0) / 3) + 2)
        z = lambda u, v: self.ground(u, v) + STEP
        strips = ((v0, v0 + 0.28, KERB), (v0 + 0.28, v0 + 0.62, ASPHALT), (v0 + 0.62, v0 + 0.74, LINE), (v0 + 0.74, v1 - 0.74, ASPHALT),
                  (v1 - 0.74, v1 - 0.62, LINE), (v1 - 0.62, v1 - 0.28, ASPHALT), (v1 - 0.28, v1, KERB))
        for a, b in zip(us[:-1], us[1:]):
            for p, q, c in strips:
                self.m.face(STONE, (a, p, z(a, p)), (b, p, z(b, p)), (b, q, z(b, q)), (a, q, z(a, q)), (0, 0, 1), c, 2.0)
            for v, s in ((v0, -1), (v1, 1)):
                self.m.face(STONE, (a, v, z(a, v) - 0.6), (b, v, z(b, v) - 0.6), (b, v, z(b, v)), (a, v, z(a, v)), (0, s, 0), KERB, 2.0)
        m = (v0 + v1) / 2                                # the round heads
        for u, s in ((u0, -1), (u1, 1)):
            r = min(1.4, (v1 - v0) / 2)
            P = [(u + s * r * math.cos(t), m + (v1 - v0) / 2 * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 9)]
            for (a, p), (b, q) in zip(P[:-1], P[1:]):
                n = (s * math.cos((np.arctan2(p - m, 1) + np.arctan2(q - m, 1)) / 2), (p + q) / 2 - m, 0)
                self.m.face(STONE, (a, p, z(a, p) - 0.6), (b, q, z(b, q) - 0.6), (b, q, z(b, q)), (a, p, z(a, p)), n, KERB, 2.0)
                W = [self.F.W(x, y, z(x, y)) for x, y in ((u, m), (a, p), (b, q))]
                self.m.tri(STONE, W, (0, 0, 1), [(x / 2, y / 2) for x, y in ((u, m), (a, p), (b, q))], KERB)

    # ------------------------------------------------------------ furniture
    def bench(self, u, v, seats=3):
        """Two rows of grey perforated seats back to back between bent tubes."""
        z, W = self.ground(u, v) + STEP, self.F.W
        w = 0.62 * seats
        for s in (-1, 1):
            a, b = sorted((v + s * 0.08, v + s * 0.55))
            self.m.box(METAL, u - w / 2, u + w / 2, a, b, z + 0.42, z + 0.47, GREY)
            self.d.face("mp_kit_tenda", (u - w / 2, v + s * 0.10, z + 0.45), (u + w / 2, v + s * 0.10, z + 0.45),
                        (u + w / 2, v + s * 0.01, z + 0.86), (u - w / 2, v + s * 0.01, z + 0.86), (0, s, 0.2), GREY)
            for e in (-1, 1):
                x = u + e * (w / 2 + 0.06)
                self.d.tube(METAL, [W(x, v, z + 0.62), W(x, v + s * 0.56, z + 0.60), W(x, v + s * 0.56, z + 0.08), W(x, v + s * 0.1, z + 0.08)],
                            0.055, GREY, k=6)
        for i in range(1, seats):
            x = u - w / 2 + i * w / seats
            self.d.box(METAL, x - 0.015, x + 0.015, v - 0.55, v + 0.55, z + 0.47, z + 0.485, (90, 88, 84))

    def bin(self, u, v):
        z = self.ground(u, v) + STEP
        self.m.tube(METAL, [self.F.W(u, v, z), self.F.W(u, v, z + 0.95)], 0.21, (164, 160, 148), k=10)
        self.d.tube(METAL, [self.F.W(u, v, z + 0.95), self.F.W(u, v, z + 1.0)], 0.16, (60, 58, 54), k=10)

    def case(self, u, v, w, h, front, back, col=(172, 166, 148), foot=0.0, thick=0.16):
        """An upright case with a picture on both sides (timetable, poster, ticket machine)."""
        z = self.ground(u, v) + STEP
        self.m.box(METAL, u - w / 2, u + w / 2, v - thick, v + thick, z + foot, z + h, col)
        if foot:
            for s in (-1, 1):
                self.d.box(METAL, u + s * w * 0.4 - 0.03, u + s * w * 0.4 + 0.03, v - 0.03, v + 0.03, z, z + foot, col)
        for cell, f, o in ((front, "-v", -thick), (back, "+v", thick)):
            if cell:
                self.d.picture(ATLAS, u, v + o, z + foot + 0.12, w - 0.14, h - foot - 0.24, f, self.A, cell, off=0.012)

    def hung(self, u, v, z, w, h, cell, side, stand=0.35, col=(66, 66, 62), across=False):
        """A sign hung from the wall at v: flat along it, or across it so that the drivers read it."""
        if across:
            a, b = sorted((v + side * 0.12, v + side * (0.12 + w)))
            self.m.box(METAL, u - 0.09, u + 0.09, a, b, z, z + h, col)
            for f, o in (("+u", 0.09), ("-u", -0.09)):
                self.d.picture(ATLAS, u + o, (a + b) / 2, z + 0.03, w - 0.06, h - 0.06, f, self.A, cell, off=0.012)
        else:
            a, b = sorted((v + side * stand, v + side * (stand + 0.12)))
            self.m.box(METAL, u - w / 2, u + w / 2, a, b, z, z + h, col)
            for x in (u - w * 0.35, u + w * 0.35):
                p, q = sorted((v, v + side * stand))
                self.d.box(METAL, x - 0.03, x + 0.03, p, q, z + h * 0.6, z + h * 0.6 + 0.05, col)
            self.d.picture(ATLAS, u, v + side * (stand + 0.12), z + 0.03, w - 0.06, h - 0.06, "+v" if side > 0 else "-v", self.A, cell, off=0.012)

    def hoop(self, u, v, angle):
        """A brown steel hoop with red and white bands at the head of a platform."""
        z, W = self.ground(u, v), self.F.W
        c, s = math.cos(angle) * 0.75, math.sin(angle) * 0.75
        p = [W(u - c, v - s, z), W(u - c, v - s, z + 0.62), W(u + c, v + s, z + 0.62), W(u + c, v + s, z)]
        self.m.tube(METAL, p, 0.09, (104, 78, 66), k=8)
        for e in (-1, 1):
            for i, col in enumerate(((196, 40, 40), (238, 236, 230), (196, 40, 40))):
                a = W(u + e * c, v + e * s, z + 0.16 + 0.11 * i)
                self.d.tube(METAL, [a, a + (0, 0, 0.11)], 0.1, col, k=8)

    # ------------------------------------------------------------ the parts
    def nave(self):
        (a0, a1), (b0, b1) = BEAMS
        self.roof(a1, SLOT[0], NAVE)
        self.roof(SLOT[1], b0, NAVE)
        self.edge(a1 - 0.05, SLOT[0], NAVE)
        self.edge(SLOT[1], b0 + 0.05, NAVE)
        for u in np.arange(MODULE / 2, L, MODULE):       # the cross girders of the slot, plates with holes
            self.m.box(METAL, u - 0.04, u + 0.04, SLOT[0], SLOT[1], NAVE - 0.3, NAVE - 0.04, (92, 92, 90))
            for v in (SLOT[0] + 0.16, SLOT[0] + 0.35, SLOT[0] + 0.54):
                self.d.box(METAL, u - 0.045, u + 0.045, v - 0.05, v + 0.05, NAVE - 0.22, NAVE - 0.12, STEEL)
        for u in np.arange(0, L + 0.1, MODULE):          # the frames across the soffit
            for p, q in ((a1, SLOT[0]), (SLOT[1], b0)):
                self.d.box(METAL, u - 0.035, u + 0.035, p, q, NAVE - 0.31, NAVE - 0.23, (176, 176, 162), skip=("+z",))
        for v, s in ((a1, 1), (b0, -1)):                 # the walls: the whole height inside, over the wings outside
            self.panel(0, L, v, LOW, NAVE - 0.2, s, (0.0, 1.0))
            self.panel(0, L, v - s * 0.06, WING, NAVE - 0.02, -s, (0.5, 1.0))
            self.m.box(METAL, -0.06, L + 0.06, v - s * 0.06 - 0.06, v - s * 0.06 + 0.06, NAVE - 0.26, NAVE + 0.04, STEEL)
            for u in (0.0, L):
                self.m.box(METAL, u - 0.07, u + 0.07, v - 0.09, v + 0.09, LOW - 0.05, NAVE + 0.02, STEEL)
        self.beam(a0, a1, WING - 0.24, -1)
        self.beam(b0, b1, WING - 0.24, 1)
        for v0, v1 in ((0.95, a0 + 0.06), (b1 - 0.06, 19.45)):
            self.roof(v0, v1, WING)
            self.edge(v0, v1, WING)
        for v0, v1 in BEAMS:                             # the closed top of the beams
            self.m.box(METAL, 0, L, v0, v1, WING - 0.05, WING, SHADE)
            for u in PAIRS:
                self.column(u, (v0 + v1) / 2)

    def south(self):
        v0, b0, b1 = SOUTH
        self.roof(v0, b1, 279.53)
        self.edge(v0, b1, 279.53)
        self.beam(b0, b1, 279.29, -1)
        self.panel(0, L, b1, LOW, 279.29, 1, (0.0, 0.5))
        for u in np.arange(0, L + 0.1, MODULE):
            self.d.box(METAL, u - 0.035, u + 0.035, v0, b0, 279.22, 279.3, (176, 176, 162), skip=("+z",))

    def kiosks(self):
        """The two rows of glazed kiosks: white posts, a transom, glass to the platform and to the car park."""
        v0, v1 = KIOSK_V
        names = (("vetro", "vetro", "biglietti", "biglietti", "biglietti", "porta_k", "info", "info", "vetro", "caffe"),
                 ("chiosco", "chiosco", "porta_k", "vetro", "vetro", "gelati", "porta_k", "vetro", "caffe", "caffe"))
        heads = ((("insegna_tlp", 2.5), ("insegna_info", 7.0), ("insegna_caffe", 9.5)), (("insegna_chiosco", 1.0), ("insegna_gelati", 5.5), ("insegna_caffe", 9.0)))
        for (u0, u1, zt), row, signs in zip(KIOSKS, names, heads):
            w = (u1 - u0) / len(row)
            zf = max(self.ground(u, v) for u in (u0, (u0 + u1) / 2, u1) for v in (v0, v1)) + STEP
            head = LOW - 0.04 - 0.55
            self.m.box(STONE, u0, u1, v0, v1, zf - 0.9, zf + 0.06, KERB, 2.0)
            self.m.box(METAL, u0, u1, v0 + 0.06, v1 - 0.06, zf + 0.06, zt - 0.28, (70, 72, 72), skip=("+z", "-z"))
            self.m.box(METAL, u0 - 0.2, u1 + 0.2, v0 + 0.02, v1 + 0.45, zt - 0.28, zt, STEEL)
            self.m.box("mp_kit_gravel", u0, u1, v0 + 0.2, v1 + 0.25, zt, zt + 0.02, (196, 192, 184), 1.0, skip=("-z",))
            for i, cell in enumerate(row):
                u = u0 + (i + 0.5) * w
                for f, v, s, c in (("-v", v0, -1, cell), ("+v", v1, 1, "vetro" if i % 3 else "porta_k")):
                    self.d.picture(ATLAS, u, v - s * 0.06, zf + 0.08, w - 0.1, head - zf - 0.08, f, self.A, c, off=0.03)
            for f, u, s in (("-u", u0, -1), ("+u", u1, 1)):
                for v in (v0 + (v1 - v0) * 0.27, v0 + (v1 - v0) * 0.73):
                    self.d.picture(ATLAS, u, v, zf + 0.08, 2.3, head - zf - 0.08, f, self.A, "manifesto_a" if v < 31 else "manifesto_b", off=0.03)
                self.m.box(METAL, *sorted((u, u + s * 0.08)), v0, v1, head, zt - 0.28, STEEL)
                for v in (v0 + 0.08, (v0 + v1) / 2, v1 - 0.08):
                    self.m.box(METAL, *sorted((u, u + s * 0.08)), v - 0.08, v + 0.08, zf, zt - 0.2, STEEL)
            for v, s in ((v0, -1), (v1, 1)):
                p, q = sorted((v, v - s * 0.1))
                self.d.box(METAL, u0, u1, p, q, head, LOW + 0.05, STEEL)
                for i in range(len(row) + 1):
                    x = u0 + i * w
                    self.m.box(METAL, x - 0.07, x + 0.07, *sorted((v + s * 0.05, v - s * 0.1)), zf, LOW + 0.05, STEEL)
            for cell, i in signs:
                self.d.picture(ATLAS, u0 + i * w, v0, head + 0.06, 3.6 if cell != "insegna_tlp" else 4.4, 0.46, "-v", self.A, cell, off=0.08)

    def build(self, A, g):
        self.A, self.g = A, g
        self.nave()
        self.south()
        self.kiosks()
        for p in ISLANDS:
            self.platform(*p)
        for v in (5.9, 15.0):                            # the two platforms under the nave
            for u in (6.5, 11.0, 21.5, 27.0, 34.0, 41.0, 47.5, 60.0, 65.0):
                self.bench(u, v)
            for u in (13.0, 24.4, 44.5, 58.0):
                self.bin(u, v)
        for v in (4.68, 15.72):
            for u, front in ((15.45, "manifesto_a"), (L - 15.45, "manifesto_b"), (30.5, "orario"), (50.5, "orario")):
                self.case(u, v, 1.25, 2.1, front, "orario", foot=0.25, thick=0.09)
            self.case(19.4, v, 0.7, 1.75, "biglietteria", "biglietteria", thick=0.3)
            self.case(38.2, v, 0.7, 1.75, "biglietteria", "biglietteria", thick=0.3)
        for u in (10.0, 20.0, 36.0, 48.0, 58.0):
            self.bench(u, 26.9)
        for u in (15.0, 42.0, 64.0):
            self.bin(u, 27.1)
        self.case(29.5, 27.2, 1.25, 2.1, "orario", "manifesto_a", foot=0.25, thick=0.09)
        self.case(1.9, 7.2, 0.5, 1.15, "secondi", "secondi", col=(28, 92, 168), thick=0.2)
        self.case(67.5, 13.6, 0.5, 1.15, "secondi", "secondi", col=(28, 92, 168), thick=0.2)
        for u, v, k in ((-1.5, 7.0, 1.2), (0.4, 7.4, 0.1), (-1.1, 14.4, 1.4)):
            self.hoop(u, v, k)
        (a0, a1), (b0, b1) = BEAMS
        for u, i in ((9.0, 0), (57.0, 1)):               # the boards with the lines, the departures and the clocks
            for v, s in ((a1, 1), (b0, -1), (a0, -1), (b1, 1), (SOUTH[1], -1)):
                self.hung(u, v, 277.75, 0.95, 1.5, "linee_a" if (i + (s > 0)) % 2 else "linee_b", s, 0.25, col=(206, 206, 200))
        for u in (22.0, 46.0):
            for v, s in ((a1, 1), (b0, -1), (a0, -1), (b1, 1), (SOUTH[1], -1)):
                self.hung(u, v, 277.62, 1.7, 0.8, "partenze", s, across=True)
        for u in (24.2, 48.2):
            for v, s in ((a1, 1), (b0, -1), (SOUTH[1], -1)):
                W = self.F.W
                self.d.tube(METAL, [W(u - 0.07, v + s * 0.75, 278.0), W(u + 0.07, v + s * 0.75, 278.0)], 0.36, (70, 70, 68), k=16)
                self.d.box(METAL, u - 0.03, u + 0.03, *sorted((v, v + s * 0.4)), 277.97, 278.03, (70, 70, 68))
                for f, o in (("+u", 0.07), ("-u", -0.07)):
                    self.d.picture("mp_kit_cut", u + o, v + s * 0.75, 277.65, 0.7, 0.7, f, self.A, "orologio", off=0.012)


# ------------------------------------------------------------------ pictures
def _poly(n, col, seams, post, rng, bands=()):
    """Milky panels: soft light, dark thin seams, the shade of a frame behind them; bands: (place, width, strength)."""
    y, x = np.mgrid[0:n, 0:n] / n
    a = np.ones((n, n))
    for k in range(seams):
        d = np.abs((x - k / seams + 0.5) % 1 - 0.5) * n
        a *= 1 - 0.42 * np.exp(-(d / 1.6) ** 2) - 0.05 * np.exp(-(d / 14) ** 2)
    d = np.abs((x + 0.5) % 1 - 0.5) * n
    a *= 1 - post * np.exp(-(d / 13) ** 2)
    for at, wide, much in bands:
        a *= 1 - much * np.exp(-(np.abs(y - at) * n / wide) ** 2)
    low = np.asarray(Image.fromarray((rng.random((8, 8)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float) / 255
    a = a * (0.965 + 0.07 * low) + rng.normal(0, 0.006, (n, n))
    return np.clip(a[..., None] * np.asarray(col, float), 0, 255), y


def files(rng):
    out = fc.files(rng)
    n = 512
    p, y = _poly(n, (224, 222, 203), 4, 0.2, rng, ((0.5, 4, 0.16),))
    p *= (1.03 - 0.17 * np.clip(y * 1.15, 0, 1))[..., None]                # lighter at the top, under the roof
    out["parete"] = Image.fromarray(np.clip(p, 0, 255).astype(np.uint8))
    s, _ = _poly(n, (244, 244, 224), 4, 0.24, rng, ((0.25, 9, 0.1), (0.5, 9, 0.14), (0.75, 9, 0.1)))
    out["soffitto"] = Image.fromarray(s.astype(np.uint8))
    out["soffitto_e"] = Image.fromarray((s * 0.55).astype(np.uint8))
    y = np.mgrid[0:256, 0:64][0] % 16                                      # louvres: 16 in 2 m
    v = np.where(y < 3, 120, np.where(y < 5, 176, 236 - y * 1.5))
    out["lamelle"] = Image.fromarray(np.repeat(v[..., None], 3, -1).astype(np.uint8))
    return out


LINES = (("1", "P+R Fornaci", (0, 104, 180)), ("2", "Paradiso", (200, 30, 110)), ("3", "Breganzona", (236, 120, 30)), ("4", "Cornaredo", (90, 160, 60)),
         ("5", "Viganello", (30, 80, 170)), ("7", "Pregassona", (120, 70, 150)), ("11", "Ruvigliana", (130, 90, 60)), ("12", "Brè Paese", (40, 150, 150)))


def pictures(A, rng):
    f = kit.font
    for name, L4 in (("linee_a", LINES[:4]), ("linee_b", LINES[4:])):
        im = Image.new("RGBA", (190, 300), (238, 238, 232, 255))
        d = ImageDraw.Draw(im)
        d.text((12, 24), "Lugano Centro", font=f(kit.INTER_B, 19), fill=(50, 50, 50), anchor="lm")
        d.text((178, 46), "TLP", font=f(kit.INTER_BL, 24), fill=(30, 60, 140), anchor="rm")
        for i, (num, to, col) in enumerate(L4):
            y = 74 + i * 54
            d.rectangle([12, y, 46, y + 34], fill=col)
            d.text((29, y + 17), num, font=f(kit.INTER_B, 21), fill=WHITE, anchor="mm")
            d.text((54, y + 17), to, font=f(kit.INTER_B, 18), fill=(40, 40, 40), anchor="lm")
        A.put(name, im)
    im = Image.new("RGBA", (340, 160), (14, 13, 12, 255))
    d = ImageDraw.Draw(im)
    for i, (a, b, m) in enumerate((("2", "Paradiso", "1"), ("5", "Viganello", "3"), ("7", "Pregassona", "6"), ("11", "Ruvigliana", "9"))):
        for x, s, an in ((14, a, "lm"), (58, b, "lm"), (326, m, "rm")):
            d.text((x, 22 + i * 32), s, font=f(kit.INTER_B, 25), fill=(255, 146, 30), anchor=an)
    d.text((326, 146), "11:42", font=f(kit.INTER_B, 18), fill=(255, 146, 30), anchor="rm")
    A.put("partenze", im)
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 198, 198], fill=(246, 246, 240, 255), outline=(40, 40, 40, 255), width=7)
    for i in range(12):
        c, s = math.cos(i * math.pi / 6), math.sin(i * math.pi / 6)
        d.line([(100 + 70 * c, 100 + 70 * s), (100 + 86 * c, 100 + 86 * s)], fill=(20, 20, 20, 255), width=8 if i % 3 == 0 else 5)
    d.line([(100, 100), (100 - 42, 100 - 26)], fill=(20, 20, 20, 255), width=11)
    d.line([(100, 100), (100 + 68, 100 + 24)], fill=(20, 20, 20, 255), width=8)
    A.put("orologio", im)

    im = Image.new("RGBA", (200, 320), (232, 232, 226, 255))               # the timetable
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 200, 40], fill=(30, 60, 140))
    d.text((100, 20), "ORARIO  TLP", font=f(kit.INTER_B, 22), fill=WHITE, anchor="mm")
    for c in range(3):
        for r in range(25):
            d.line([(12 + c * 62, 54 + r * 10), (12 + c * 62 + int(rng.integers(28, 52)), 54 + r * 10)], fill=(110, 110, 110), width=3)
    A.put("orario", im)
    im = Image.new("RGBA", (200, 320), (96, 160, 206, 255))                # two posters: the lake with its hill, a concert
    d = ImageDraw.Draw(im)
    d.polygon([(0, 190), (60, 120), (112, 84), (160, 150), (200, 176), (200, 210), (0, 210)], fill=(54, 104, 62))
    d.rectangle([0, 206, 200, 270], fill=(44, 104, 150))
    d.rectangle([0, 270, 200, 320], fill=(250, 210, 40))
    d.text((100, 34), "Monte Brè...", font=f(kit.INTER_BL, 26), fill=WHITE, anchor="mm")
    d.text((100, 295), "in funicolare", font=f(kit.INTER_B, 22), fill=(160, 30, 30), anchor="mm")
    A.put("manifesto_a", im)
    im = Image.new("RGBA", (200, 320), (24, 24, 30, 255))
    d = ImageDraw.Draw(im)
    for i in range(6):
        d.arc([20 - i * 8, 110 - i * 8, 180 + i * 8, 270 + i * 8], 200, 340, fill=(230, 80 + i * 24, 60), width=5)
    d.text((100, 50), "ESTIVAL", font=f(kit.INTER_BL, 36), fill=(240, 220, 90), anchor="mm")
    d.text((100, 84), "in piazza", font=f(kit.INTER_B, 22), fill=WHITE, anchor="mm")
    A.put("manifesto_b", im)
    im = Image.new("RGBA", (160, 400), (190, 188, 178, 255))               # the ticket machine
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 160, 50], fill=(30, 60, 140))
    d.text((80, 25), "Biglietti", font=f(kit.INTER_B, 28), fill=WHITE, anchor="mm")
    d.rectangle([22, 76, 138, 166], fill=(40, 70, 90))
    for r in range(3):
        for c in range(3):
            d.rectangle([28 + c * 36, 186 + r * 22, 56 + c * 36, 202 + r * 22], fill=(110, 110, 106))
    d.rectangle([24, 280, 136, 322], fill=(40, 40, 40))
    A.put("biglietteria", im)
    im = Image.new("RGBA", (120, 240), (28, 92, 168, 255))                 # the box of the free newspaper
    d = ImageDraw.Draw(im)
    d.text((60, 46), "20", font=f(kit.INTER_BL, 62), fill=WHITE, anchor="mm")
    d.text((60, 92), "secondi", font=f(kit.INTER_B, 24), fill=WHITE, anchor="mm")
    d.rectangle([14, 120, 106, 200], fill=(220, 222, 224))
    A.put("secondi", im)

    def bay(name, inside=None, base=(52, 62, 66), mull=2, low=None, door=False):
        im = kit.curtain_cell(290, 230, rng, frame=(226, 226, 218), mull=mull, base=base, sky=40, inside=inside)
        d = ImageDraw.Draw(im)
        if low:
            d.rectangle([5, 160, 285, 226], fill=low)
        if door:
            d.rectangle([92, 0, 198, 230], outline=(226, 226, 218), width=7)
            d.rectangle([180, 110, 186, 150], fill=(150, 150, 146))
        A.put(name, im)

    bay("vetro", kit.office_inside)
    bay("porta_k", kit.shop_inside, mull=1, door=True)
    bay("biglietti", kit.office_inside, mull=3, low=(26, 44, 108))
    bay("info", kit.shop_inside, mull=3, low=(196, 60, 40))
    bay("chiosco", kit.shop_inside, mull=2, low=(214, 176, 40))
    bay("caffe", kit.shop_inside, base=(70, 52, 40), low=(112, 72, 46))
    bay("gelati", kit.shop_inside, base=(66, 70, 76), low=(226, 150, 170))
    T = lr.text
    T(A, "insegna_tlp", "TLP  Ufficio abbonamenti", 480, 50, WHITE, 34, bg=(30, 60, 140, 255))
    T(A, "insegna_info", "i  info escursioni", 400, 50, (250, 226, 90), 34, bg=(196, 60, 40, 255))
    T(A, "insegna_caffe", "Caffè alla Fermata", 400, 50, (250, 240, 220), 34, kit.SERIF, bg=(96, 60, 40, 255))
    T(A, "insegna_chiosco", "CHIOSCONE", 400, 50, (40, 40, 40), 38, bg=(244, 200, 40, 255))
    T(A, "insegna_gelati", "Gelati e panini", 400, 50, WHITE, 34, bg=(206, 92, 126, 255))


def textures():
    rng = np.random.default_rng(2002)
    return files(rng), lr.atlas(rng, pictures)


def materials(group, rel):
    base = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return fc.materials(group, rel) + [
        bng.material(f"mp_{group}_parete", color_map=base + "parete.png", roughness=0.55, vert_color=True, ground_type="METAL"),
        # the soffit lets the daylight through and is lit from inside at night: a faint light of its own at all hours
        bng.material(f"mp_{group}_soffitto", color_map=base + "soffitto.png", roughness=0.55, vert_color=True, ground_type="METAL",
                     detail={"emissiveMap": base + "soffitto_e.png", "emissiveFactor": [1.0, 0.98, 0.88]}),
        bng.material(f"mp_{group}_lamelle", color_map=base + "lamelle.png", roughness=0.5, vert_color=True, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ the step
CLEAR = ("prop_italy_city_busstop", "edge_", "prop_italy_clutter")


def clear_forest(root, area=(-2.5, L + 2.5, 0.5, 35.5)):
    """What the automatic steps planted where the terminal stands: bus shelters of the map, tufts along the old edges."""
    u0, u1, v0, v1 = area
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        if not os.path.basename(f).startswith(CLEAR):
            continue
        rows = [l for l in open(f).read().splitlines() if l.strip()]
        u, v = FRAME.uv(np.array([json.loads(l)["pos"] for l in rows]).reshape(-1, 3))
        bad = (u > u0) & (u < u1) & (v > v0) & (v < v1)
        if bad.any():
            _replace(f, "".join(l + "\n" for l, b in zip(rows, bad) if not b))
            n += int(bad.sum())
    print(f"pensilina: {n} pieces of the forest taken away", flush=True)
    return n


def move_lights(root):
    """The traffic lights the map puts inside the canopy (their arms would cross its beams) go to the heads of the
    platform, where the real ones stand."""
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "props", "traffic_lights", "items.level.json")
    if not os.path.exists(f):
        return 0
    rows, n = [json.loads(l) for l in open(f).read().splitlines() if l.strip()], 0
    for o in rows:
        if "trafficlight" not in o.get("shapeName", ""):
            continue
        u, v = (float(x) for x in FRAME.uv(np.asarray(o["position"], float)))
        if -0.5 < u < L + 0.5 and 0.5 < v < 19.5:
            x, y, _ = FRAME.W(-0.9 if u < L / 2 else L + 1.1, 3.6, 0.0)
            o["position"], n = [round(float(x), 3), round(float(y), 3), o["position"][2]], n + 1
    if n:
        _replace(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows))
    print(f"pensilina: {n} traffic lights moved to the heads of the platform", flush=True)
    return n


def lights_step(root, report=None):
    """After traffic_lights, which sets the lights up again from the map's points."""
    if luoghi.places("lugano"):
        move_lights(root)
    return 0


def pensilina_step(root, report=None):
    if not luoghi.places("lugano"):
        print("pensilina: not in this build, nothing done", flush=True)
        return 0
    kit.run_step("pensilina", (Pensilina,), textures, root, report, origin_z=275.0, near=80.0, mats=materials)
    clear_forest(root)
    move_lights(root)
    pensilina_case.case_step(root, report and str(report).replace(".json", "_case.json"))
    return 0


if __name__ == "__main__":
    sys.exit(pensilina_step(sys.argv[1]))
