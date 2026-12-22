"""The Kurhaus of Cademario and the Hotel Cacciatori below it, modelled by hand (v3.3, 2026-12-19, second round of
hand-made buildings). Names on the signs are look-alikes ("KURHAUS CADEMARIA", "HOTEL CACCIATORO"), as every
business of the map (michi, 2026-12-18).

No open street photo of either (the photo pack foto-giro2 has the SWISSIMAGE crops only): outlines and heights come
from the level's own swissBUILDINGS3D records (GWR 11134846 "Kurhaus Albergo Cademario", 11134825 / 191459050
"Hotel Cacciatori ristorante / albergo"), the look from the orthophoto (roofs, terraces, solar rows, the pool).

1. The Kurhaus (1914, on the ridge over the Malcantone): two long wings of six storeys under red hipped roofs that
   meet at a bend with the small octagonal turret and its green copper dome, the south front all balconies (white
   railings, french windows), the north front on the road with the porch roof over the entrance; a flat terrace on
   the lower floors at the west end. Warm white plaster, grey plinth, solar rows on the south slopes, roof lights.
2. The Cacciatori: the restaurant (a hipped two-storey house with a flat-roofed wing behind it, a low annex and a
   veranda on the garden side, the terrace under a white awning) and the hotel behind it (two storeys, flat roof
   with solar panels, balconies on the garden and pool side).

Frames: u along the wing / front, v out of the north (Kurhaus) or the north side (Cacciatori), z absolute.
A finishing step (after aranno); alone: python build_level.py --finish cademario. Not idempotent: it refuses a level
that has the shape already.
"""
import math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN

GROUP = "cademario"
WARM_WHITE = (240, 234, 220)
PLINTH = (168, 166, 160)
TILE_RED = (176, 92, 60)
COPPER = (112, 156, 140)
RAIL_WHITE = (236, 236, 232)
HOTEL_CREAM = (236, 226, 200)
HOTEL_OCHRE = (222, 196, 150)


def textures():
    rng = np.random.default_rng(3290)
    A = kit.dr.Atlas(2048)
    # Kurhaus: a tall window (1.2 x 1.9), a french window to the balcony (1.2 x 2.4), both white frames
    A.put("k_win", kit.window(120, 190, rng, frame=(244, 244, 240)))
    A.put("k_door", kit.window(120, 240, rng, frame=(244, 244, 240), panes=4))
    # the balcony railing (1.5 x 1.0): a white frame with thin bars, transparent between them
    im = Image.new("RGBA", (150, 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 149, 8], fill=RAIL_WHITE + (255,))
    d.rectangle([0, 90, 149, 99], fill=RAIL_WHITE + (255,))
    for x in range(4, 150, 10):
        d.line([(x, 0), (x, 99)], fill=RAIL_WHITE + (255,), width=3)
    A.put("rail", im)
    A.put("k_sign", kit.letters("KURHAUS CADEMARIA", 1400, 120, (0, 0, 0, 0), (52, 82, 64, 255), kit.SERIF, 88,
                                spacing=10))
    # the entrance: glazed double door (2.4 x 2.6)
    im = Image.new("RGBA", (240, 260), (60, 70, 64, 255))
    im.paste(kit.glass(104, 230, rng, base=(70, 76, 74)), (12, 16))
    im.paste(kit.glass(104, 230, rng, base=(70, 76, 74)), (124, 16))
    A.put("k_entry", im)
    # Cacciatori: a hotel window with brown shutters (1.0 x 1.4 -> 2.0 x 1.4), a balcony door, the restaurant window
    A.put("c_win", kit.shuttered(kit.window(100, 140, rng, frame=(236, 232, 222)), 50, (120, 80, 50)))
    A.put("c_door", kit.window(100, 230, rng, frame=(236, 232, 222), panes=4))
    A.put("c_rest", kit.curtain_cell(240, 180, rng, frame=(96, 70, 50), mull=3, trans=0.25, base=(60, 58, 52), sky=40))
    A.put("c_sign", kit.letters("HOTEL CACCIATORO", 1000, 110, (0, 0, 0, 0), (110, 40, 30, 255), kit.SERIF, 76,
                                spacing=6))
    A.put("c_sign2", kit.letters("RISTORANTE", 700, 90, (0, 0, 0, 0), (110, 40, 30, 255), kit.SERIF, 74, spacing=8))
    # a wooden entrance door (1.4 x 2.3)
    im = Image.new("RGBA", (140, 230), (104, 70, 44, 255))
    d = ImageDraw.Draw(im)
    im.paste(kit.glass(100, 120, rng), (20, 18))
    d.rectangle([20, 150, 119, 214], outline=(80, 52, 32), width=5)
    A.put("c_entry", im)
    # the white awning front (valance) 1 x 0.3 and its cloth
    im = Image.new("RGBA", (200, 60), (246, 246, 242, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 200, 20):
        d.pieslice([x, 30, x + 20, 70], 180, 360, fill=(220, 220, 214, 255))
    A.put("awning", im)
    files = kit.base_files(rng)
    return files, A


def box_uv(F, pts):
    u, v = F.uv(np.asarray(pts, float))
    return list(zip(u, v))


# ------------------------------------------------------------------ 1. the Kurhaus
class _Wing:
    """One wing: walls u 0..L, v 0.6..D (the roof rectangle 0..LR x 0..DR); south front = -v (balconies)."""
    FLOORS = [816.8 + 3.2 * k for k in range(7)]       # 816.8 ... 836.0
    EAVE, RIDGE = 840.1, 843.2
    ZLO, ZHI = 812.0, 851.0
    V0 = 0.6

    def outline(self):
        return shapely.box(-3.0, -10.0, self.LR + 0.6, self.DR + 6.0)

    def balconies(self, A, u0, u1):
        """Continuous balconies on the south front, floors 1 to 5, with french windows every 2.8 m."""
        m, d = self.m, self.d
        P = lambda c: tint(c, PLASTER_MEAN)
        for fl in self.FLOORS[1:6]:
            m.box(PLASTER, u0, u1, self.V0 - 1.5, self.V0, fl - 0.18, fl, P((232, 232, 228)), skip=("+v",))
            n = max(1, int((u1 - u0) / 1.5))
            w = (u1 - u0) / n
            for i in range(n):
                d.picture("mp_kit_cut", u0 + (i + 0.5) * w, self.V0 - 1.5, fl, w, 1.0, "-v", A, "rail", off=0.0)
            for u in np.arange(u0 + 1.4, u1 - 0.6, 2.8):
                d.picture("mp_kit_atlas", u, self.V0, fl + 0.1, 1.2, 2.4, "-v", A, "k_door")
        for u in np.arange(u0 + 1.4, u1 - 0.6, 2.8):                # the ground floor: windows only
            d.picture("mp_kit_atlas", u, self.V0, self.FLOORS[0] + 0.8, 1.2, 1.9, "-v", A, "k_win")

    def walls(self, A, g, u0, u1, ends=("-u", "+u")):
        m, d, F = self.m, self.d, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        D = self.D
        box = [(u0, self.V0), (u1, self.V0), (u1, D), (u0, D)]
        m.ring("mp_kit_stone", box, self.FLOORS[0] - 1.2, self.FLOORS[0] + 0.4, PLINTH)
        m.ring(PLASTER, box, self.FLOORS[0] + 0.4, self.EAVE - 0.3, P(WARM_WHITE), tile=2.0)
        m.box(PLASTER, u0 - 0.12, u1 + 0.12, self.V0 - 0.12, D + 0.12, self.EAVE - 0.3, self.EAVE - 0.12,
              P((236, 232, 222)), skip=("-z",))
        # north windows: every 2.8 m, floors where the wall stands over the ground (the road side is 6 m higher)
        for fl in self.FLOORS:
            for u in np.arange(u0 + 1.4, u1 - 0.6, 2.8):
                if fl + 0.8 > g(*F.W(u, D + 0.8, 0)[:2]) + 0.3:
                    d.picture("mp_kit_atlas", u, D, fl + 0.8, 1.2, 1.9, "+v", A, "k_win")
        for e in ends:
            u = u0 if e == "-u" else u1
            for fl in self.FLOORS:
                for v in (D * 0.3, D * 0.7):
                    if fl + 0.8 > g(*F.W(u, v, 0)[:2]) + 0.3:
                        d.picture("mp_kit_atlas", u, v, fl + 0.8, 1.2, 1.9, e, A, "k_win")
        self.balconies(A, u0, u1)

    def roof(self, pv=()):
        m = self.m
        m.hip_roof(0.0, self.LR, 0.0, self.DR, self.EAVE, self.RIDGE, tint(TILE_RED, TEGOLE_MEAN),
                   fascia_col=(238, 236, 230), soffit_col=(240, 238, 232))
        # solar rows on the south slope (pv: (u0, u1) runs), roof lights on the north slope
        F = self.F
        for a, b in pv:
            v0, v1 = 1.3, 5.6
            P = []
            for (u, v) in ((a, v0), (b, v0), (b, v1), (a, v1)):
                P.append(F.W(u, v, m.roof_z(0, self.LR, 0, self.DR, self.EAVE, self.RIDGE, u, v) + 0.12))
            n = np.cross(np.subtract(P[1], P[0]), np.subtract(P[2], P[0]))
            n = n if n[2] > 0 else -n
            m.quad("mp_kit_pv", P, n, [(0, 0), ((b - a) / 1.7, 0), ((b - a) / 1.7, 4), (0, 4)], (255, 255, 255))
        for u in np.arange(4.0, self.LR - 3.0, 5.6):
            v = self.DR - 3.0
            z = m.roof_z(0, self.LR, 0, self.DR, self.EAVE, self.RIDGE, u, v)
            m.box("mp_kit_metal", u - 0.4, u + 0.4, v - 0.5, v + 0.5, z - 0.2, z + 0.25, (90, 96, 104))


class KurhausWest(_Wing):
    F = Frame((1632.9, 3277.2), (1664.8, 3291.1))
    LR, DR = 34.8, 14.7
    D = 14.1

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        self.walls(A, g, 0.6, 34.8, ends=("-u",))
        self.roof(pv=((5.0, 16.0), (18.0, 27.0)))
        # the terrace on the lower floors at the west end (its top at the road level, 822.6, a glazed front)
        tz = 822.6
        ter = [(-1.0, -8.5), (21.0, -8.5), (21.0, self.V0 - 1.5), (-1.0, self.V0 - 1.5)]
        m.ring(PLASTER, ter, self.FLOORS[0] - 1.0, tz, P((232, 230, 222)), tile=2.0)
        m.poly_flat("mp_kit_stone", ter, tz, True, (182, 176, 166))
        m.curtain(A, "k_door", 0.0, 20.0, self.FLOORS[0] + 0.3, self.FLOORS[0] + 2.7, -8.5, "-v", bay=1.25, mat="mp_kit_atlas")
        m.curtain(A, "k_door", 0.0, 20.0, self.FLOORS[1] + 0.3, self.FLOORS[1] + 2.7, -8.5, "-v", bay=1.25, mat="mp_kit_atlas")
        for a, b in (((-1.0, -8.5), (21.0, -8.5)), ((-1.0, -8.5), (-1.0, -1.0))):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(L / 1.5))
            for i in range(n):
                t = (i + 0.5) / n
                cu, cv = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                f = "-v" if a[1] == b[1] else "-u"
                d.picture("mp_kit_cut", cu, cv, tz, L / n, 1.0, f, A, "rail", off=0.0)
        # parasols on the terrace
        rng = np.random.default_rng(5)
        for u, v in ((3.0, -5.0), (8.0, -5.5), (13.0, -5.0), (17.5, -5.5)):
            x, y = F.W(u, v, 0)[:2]
            m.tube("mp_kit_metal", [(x, y, tz), (x, y, tz + 2.3)], 0.03, (220, 220, 220), k=6)
            m.blob("mp_kit_stone", (x, y, tz + 2.35), (1.4, 1.4, 0.22), (240, 238, 230), rng, k=5)
        # the porch roof along the north front (entrance at the bend), on slim posts
        pz = 825.65
        m.box("mp_kit_metal", 12.0, 33.0, self.D, self.D + 4.6, pz - 0.25, pz, (226, 226, 222))
        for u in np.arange(12.4, 33.0, 4.1):
            x, y = F.W(u, self.D + 4.3, 0)[:2]
            m.tube("mp_kit_metal", [(x, y, g(x, y) - 0.2), (x, y, pz - 0.25)], 0.07, (220, 220, 216), k=6)
        d.picture("mp_kit_atlas", 30.0, self.D, 823.4, 2.4, 2.6, "+v", A, "k_entry")


class KurhausEast(_Wing):
    F = Frame((1659.8, 3289.2), (1690.5, 3292.1))
    LR, DR = 30.8, 14.8
    D = 14.2

    def outline(self):
        return shapely.box(0.5, -6.0, self.LR + 4.0, self.DR + 1.2)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        self.walls(A, g, 0.0, 30.2, ends=("+u",))
        self.roof(pv=((3.0, 24.0),))
        d.picture("mp_kit_cut", 15.0, self.D, 836.4, 12.0, 1.03, "+v", A, "k_sign", off=0.04)
        # the turret at the bend: an octagon from the roof up, its copper dome and a small lantern
        rng = np.random.default_rng(9)
        cx, cy = 1659.5, 3296.8
        R, z0, z1 = 2.4, 838.0, 845.0
        ring = [(cx + R * math.cos(math.pi / 8 + k * math.pi / 4), cy + R * math.sin(math.pi / 8 + k * math.pi / 4))
                for k in range(8)]
        uv = box_uv(F, ring)
        m.ring(PLASTER, uv, z0, z1, tint(WARM_WHITE, PLASTER_MEAN), tile=2.0)
        m.box(PLASTER, *self._bbox(uv, 0.15), z1, z1 + 0.25, tint((236, 232, 222), PLASTER_MEAN))
        for k in range(8):
            a = math.pi / 8 + (k + 0.5) * math.pi / 4
            u, v = F.uv(np.array([cx + R * 0.92 * math.cos(a), cy + R * 0.92 * math.sin(a)]))
            # a window on each face: a small quad facing out
            out = np.array([math.cos(a), math.sin(a)])
            P0 = np.array([cx, cy]) + out * (R * 0.93 + 0.03)
            side = np.array([-out[1], out[0]]) * 0.45
            Q = [np.r_[P0 - side, z1 - 2.6], np.r_[P0 + side, z1 - 2.6], np.r_[P0 + side, z1 - 0.6], np.r_[P0 - side, z1 - 0.6]]
            d.quad("mp_kit_atlas", Q, np.r_[out, 0], A.uv("k_win"), (255, 255, 255))
        # the dome: rings of quads
        n = 10
        for i in range(n):
            t0, t1 = i / n * math.pi / 2, (i + 1) / n * math.pi / 2
            r0, r1 = (R + 0.1) * math.cos(t0), (R + 0.1) * math.cos(t1)
            h0, h1 = z1 + 0.25 + 2.6 * math.sin(t0), z1 + 0.25 + 2.6 * math.sin(t1)
            for k in range(16):
                a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
                Q = [(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), h0), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), h0),
                     (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), h1), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), h1)]
                nn = np.array([math.cos((a0 + a1) / 2) * math.cos(t0), math.sin((a0 + a1) / 2) * math.cos(t0), math.sin(t0) + 0.2])
                m.quad("mp_kit_metal", Q, nn, [(k / 4, i / 4), ((k + 1) / 4, i / 4), ((k + 1) / 4, (i + 1) / 4), (k / 4, (i + 1) / 4)],
                       COPPER)
        m.tube("mp_kit_metal", [(cx, cy, z1 + 2.7), (cx, cy, z1 + 3.6)], 0.08, (90, 120, 110), k=8)
        m.blob("mp_kit_metal", (cx, cy, z1 + 3.7), (0.16, 0.16, 0.16), (200, 170, 70), rng, k=5)

    @staticmethod
    def _bbox(uv, pad):
        U = np.array(uv)
        return U[:, 0].min() - pad, U[:, 0].max() + pad, U[:, 1].min() - pad, U[:, 1].max() + pad


# ------------------------------------------------------------------ 2. the Cacciatori
_T = np.array([0.989, -0.145]) / np.hypot(0.989, 0.145)
_FC = Frame((1201.12, 3500.56), (1201.12 + _T[0], 3500.56 + _T[1]))


class Ristorante:
    """u east along the south front, v north. The hipped house u 8.3..20.6, v -1.6..11; the flat wing u 9..30.6,
    v 7.9..19.4 (and the stair bay to 21.3); the low annex u 0..8.2, v 0..10.8; the veranda u -3.1..9, v 18..21.9;
    the terrace with its awning u 21..30.6, v -1..7.9."""
    F = _FC
    G0 = 811.0
    ZLO, ZHI = 806.0, 826.0

    def outline(self):
        return shapely.Polygon([(-3.6, 17.5), (-0.6, 17.5), (-0.6, -0.6), (7.8, -0.6), (7.8, -2.2), (21.2, -2.6),
                                (21.2, -1.5), (31.1, -1.5), (31.1, 20.0), (18.9, 20.0), (18.9, 21.8), (9.5, 21.8),
                                (9.5, 22.4), (-3.6, 22.4)])

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        G0 = self.G0
        rng = np.random.default_rng(12)
        # the hipped house (two storeys, the restaurant downstairs)
        h = [(8.3, -1.6), (20.6, -1.6), (20.6, 11.0), (8.3, 11.0)]
        m.ring("mp_kit_stone", h, G0 - 1.0, G0 + 0.3, PLINTH)
        m.ring(PLASTER, h, G0 + 0.3, 819.6, P(HOTEL_OCHRE), tile=2.0)
        m.hip_roof(7.6, 21.3, -2.3, 11.7, 819.6, 823.0, tint((112, 84, 70), TEGOLE_MEAN), fascia_col=(120, 90, 60),
                   soffit_col=(150, 120, 90))
        # south front: the restaurant windows, the door, the sign; upper floor windows
        d.picture("mp_kit_atlas", 14.45, -1.6, G0 + 0.1, 1.4, 2.3, "-v", A, "c_entry")
        for u in (10.3, 12.3, 16.6, 18.6):
            d.picture("mp_kit_atlas", u, -1.6, G0 + 0.6, 1.8, 1.4, "-v", A, "c_rest")
        for u in (10.0, 13.0, 16.0, 19.0):
            d.picture("mp_kit_cut", u, -1.6, 815.3, 2.0, 1.4, "-v", A, "c_win")
        d.picture("mp_kit_cut", 14.45, -1.6, 813.65, 6.5, 0.72, "-v", A, "c_sign", off=0.06)
        for v in (2.0, 5.5, 9.0):
            d.picture("mp_kit_cut", 20.6, v, 815.3, 2.0, 1.4, "+u", A, "c_win")
        # the flat-roofed wing behind (three storeys of hotel rooms over the kitchen)
        wing = [(9.0, 7.9), (30.6, 7.9), (30.6, 19.4), (18.4, 19.4), (18.4, 21.3), (9.0, 21.3)]
        m.ring("mp_kit_stone", wing, G0 - 1.0, G0 + 0.3, PLINTH)
        m.ring(PLASTER, wing, G0 + 0.3, 819.3, P(HOTEL_CREAM), tile=2.0)
        m.flat_roof(wing, 819.3, (150, 146, 138), parapet=0.4, wall_col=HOTEL_CREAM)
        for fl in (813.9, 816.6):
            for u in np.arange(22.5, 30.0, 2.6):
                d.picture("mp_kit_cut", u, 7.9, fl + 0.6, 2.0, 1.4, "-v", A, "c_win")
            for v in np.arange(9.8, 19.0, 2.8):
                d.picture("mp_kit_cut", 30.6, v, fl + 0.6, 2.0, 1.4, "+u", A, "c_win")
            for u in np.arange(11.0, 30.0, 2.8):
                d.picture("mp_kit_cut", u, 19.4 if u > 18.4 else 21.3, fl + 0.6, 2.0, 1.4, "+v", A, "c_win")
        d.picture("mp_kit_cut", 30.6, 13.5, 818.15, 6.0, 0.66, "+u", A, "c_sign", off=0.06)
        for u in (23.0, 27.5):
            d.picture("mp_kit_atlas", u, 7.9, G0 + 0.1, 1.0, 2.3, "-v", A, "c_door")
        m.box("mp_kit_metal", 15.0, 16.6, 12.0, 13.4, 819.3, 820.6, (150, 150, 150))          # a vent on the roof
        # the low annex to the west (dining room), flat roof
        ann = [(0.0, 0.0), (8.3, 0.0), (8.3, 10.8), (0.0, 10.8)]
        m.ring("mp_kit_stone", ann, G0 - 1.0, G0 + 0.3, PLINTH)
        m.ring(PLASTER, ann, G0 + 0.3, 814.2, P(HOTEL_OCHRE), tile=2.0)
        m.flat_roof(ann, 814.2, (150, 146, 138), parapet=0.3, wall_col=HOTEL_OCHRE)
        m.curtain(A, "c_rest", 0.4, 7.9, G0 + 0.5, G0 + 2.6, 0.0, "-v", bay=1.9)
        m.curtain(A, "c_rest", 0.6, 10.2, G0 + 0.5, G0 + 2.6, 0.0, "-u", bay=1.9)
        # the veranda on the garden side: glass on a low wall, a flat roof
        ver = [(-3.1, 18.0), (9.0, 18.0), (9.0, 21.9), (-3.1, 21.9)]
        gv = g(*F.W(2.0, 20.0, 0)[:2])
        m.ring("mp_kit_stone", ver, gv - 0.6, gv + 0.6, PLINTH)
        m.box("mp_kit_metal", -3.3, 9.0, 17.8, 22.1, 813.25, 813.45, (210, 206, 196))
        m.curtain(A, "c_rest", -3.1, 9.0, gv + 0.6, 813.25, 21.9, "+v", bay=2.0)
        m.curtain(A, "c_rest", 18.0, 21.9, gv + 0.6, 813.25, -3.1, "-u", bay=2.0)
        # the terrace in front of the wing, under a white awning on posts
        tz = g(*F.W(25.5, 3.5, 0)[:2])
        m.box("mp_kit_stone", 21.0, 30.6, -1.0, 7.9, tz - 0.5, tz + 0.08, (176, 170, 160), skip=("+v",))
        az0, az1 = 813.9, 813.4
        Q = [F.W(21.0, 7.9, az0), F.W(30.6, 7.9, az0), F.W(30.6, -1.0, az1), F.W(21.0, -1.0, az1)]
        m.quad("mp_kit_cloth", Q, (0, 0, 1), A.uv("awning"), (255, 255, 255))
        m.quad("mp_kit_cloth", Q[::-1], (0, 0, -1), A.uv("awning"), (255, 255, 255))
        d.picture("mp_kit_cloth", 25.8, -1.0, az1 - 0.3, 9.6, 0.3, "-v", A, "awning", off=0.0)
        for u in (21.2, 25.8, 30.4):
            x, y = F.W(u, -0.9, 0)[:2]
            m.tube("mp_kit_metal", [(x, y, tz), (x, y, az1)], 0.04, (230, 230, 230), k=6)
        for u, v in ((23.0, 1.5), (26.5, 1.5), (23.0, 5.0), (26.5, 5.0), (29.0, 3.2)):
            x, y = F.W(u, v, 0)[:2]
            m.tube("mp_kit_metal", [(x, y, tz + 0.08), (x, y, tz + 0.75)], 0.03, (60, 60, 60), k=5)
            m.blob("mp_kit_stone", (x, y, tz + 0.76), (0.45, 0.45, 0.03), (236, 236, 230), rng, k=4)


class Albergo:
    """The hotel house north of the restaurant: two storeys, flat roof (solar panels), balconies on the west side
    to the garden and the pool. Frame of the restaurant."""
    F = _FC
    G0 = 813.0
    ZLO, ZHI = 808.0, 824.0
    MAIN = [(7.9, 28.7), (20.2, 28.6), (23.8, 34.6), (28.7, 34.6), (28.7, 46.9), (22.5, 46.9), (22.5, 48.1), (7.9, 48.1)]
    ANNEX = [(22.5, 46.9), (28.7, 46.9), (28.7, 50.6), (22.5, 50.6)]

    def outline(self):
        return shapely.Polygon(self.MAIN).union(shapely.Polygon(self.ANNEX)).buffer(0.7, join_style="mitre")

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        P = lambda c: tint(c, PLASTER_MEAN)
        G0 = self.G0
        m.ring("mp_kit_stone", self.MAIN, G0 - 1.2, G0 + 0.3, PLINTH)
        m.ring(PLASTER, self.MAIN, G0 + 0.3, 820.2, P(HOTEL_CREAM), tile=2.0)
        m.flat_roof(self.MAIN, 820.2, (148, 144, 136), parapet=0.45, wall_col=HOTEL_CREAM)
        m.pv_rows(9.5, 15.5, 36.0, 46.5, 820.2, 6, tilt=12.0, depth=1.0)
        m.box("mp_kit_metal", 16.5, 18.0, 38.5, 40.0, 820.2, 821.5, (140, 140, 140))
        m.ring("mp_kit_stone", self.ANNEX, G0 - 1.0, G0 + 0.3, PLINTH)
        m.ring(PLASTER, self.ANNEX, G0 + 0.3, 815.6, P(HOTEL_CREAM), tile=2.0)
        m.flat_roof(self.ANNEX, 815.6, (148, 144, 136), parapet=0.25, wall_col=HOTEL_CREAM)
        fls = (G0, 816.6)
        # the west front to the garden: balconies with french windows on the upper floor, doors below
        for v in np.arange(30.5, 47.0, 3.0):
            d.picture("mp_kit_atlas", 7.9, v, G0 + 0.1, 1.0, 2.3, "-u", A, "c_door")
            d.picture("mp_kit_atlas", 7.9, v, fls[1] + 0.1, 1.0, 2.3, "-u", A, "c_door")
        m.box(PLASTER, 6.5, 7.9, 29.2, 47.6, fls[1] - 0.18, fls[1], P((230, 228, 220)), skip=("+u",))
        for v in np.arange(29.2, 47.6, 1.5):
            d.picture("mp_kit_cut", 6.5, min(v + 0.75, 47.6 - 0.75), fls[1], 1.5, 1.0, "-u", A, "rail", off=0.0)
        # the other fronts: windows with shutters on both floors
        for fl in fls:
            for u in np.arange(10.0, 20.0, 3.0):
                d.picture("mp_kit_cut", u, 28.65, fl + 0.8, 2.0, 1.4, "-v", A, "c_win")
            for v in np.arange(36.5, 46.0, 3.0):
                d.picture("mp_kit_cut", 28.7, v, fl + 0.8, 2.0, 1.4, "+u", A, "c_win")
            for u in np.arange(10.0, 22.0, 3.0):
                d.picture("mp_kit_cut", u, 48.1, fl + 0.8, 2.0, 1.4, "+v", A, "c_win")
        d.picture("mp_kit_cut", 14.0, 28.65, 819.15, 7.0, 0.77, "-v", A, "c_sign", off=0.06)
        d.picture("mp_kit_atlas", 26.2, 34.6, G0 + 0.1, 1.4, 2.3, "-v", A, "c_entry")
        # the pool in the garden to the west (water + stone rim), loungers left to the game's clutter
        pz = g(*F.W(2.0, 40.0, 0)[:2])
        pool = [(-0.5, 34.0), (3.5, 34.0), (3.5, 45.0), (-0.5, 45.0)]
        m.ring("mp_kit_stone", [(-1.1, 33.4), (4.1, 33.4), (4.1, 45.6), (-1.1, 45.6)], pz - 0.4, pz + 0.12, (214, 210, 200))
        m.poly_flat("mp_kit_stone", [(-1.1, 33.4), (4.1, 33.4), (4.1, 34.0), (-1.1, 34.0)], pz + 0.12, True, (214, 210, 200))
        m.poly_flat("mp_kit_stone", [(-1.1, 45.0), (4.1, 45.0), (4.1, 45.6), (-1.1, 45.6)], pz + 0.12, True, (214, 210, 200))
        m.poly_flat("mp_kit_stone", [(-1.1, 34.0), (-0.5, 34.0), (-0.5, 45.0), (-1.1, 45.0)], pz + 0.12, True, (214, 210, 200))
        m.poly_flat("mp_kit_stone", [(3.5, 34.0), (4.1, 34.0), (4.1, 45.0), (3.5, 45.0)], pz + 0.12, True, (214, 210, 200))
        d.poly_flat("mp_kit_metal", pool, pz - 0.05, True, (70, 170, 200))


BUILDINGS = (KurhausWest, KurhausEast, Ristorante, Albergo)


def cademario_step(root, report=None):
    return kit.run_step(GROUP, BUILDINGS, textures, root, report)
