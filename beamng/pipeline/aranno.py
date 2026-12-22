"""The municipio of Aranno, modelled by hand (v3.3, 2026-12-19, second round of hand-made buildings).

No open street photo of it (the photo pack foto-giro2 has only the SWISSIMAGE crop): the outline and the roof come from
the level's own swissBUILDINGS3D record (GWR egid 9062371, office building, 2 storeys over ground at the back), the
rest is a Ticino village town hall of its kind: pale ochre plaster on a granite plinth, granite corner quoins, a
string course and a moulded cornice under the hipped roof of brown tiles, green louvred shutters, the arched stone
portal on the road with MUNICIPIO and the commune's name over it, the two flags (Ticino, Switzerland) on poles by the
door, a stone bench and the notice board (albo comunale) beside it. The ground rises 4 m from the road to the back: the
road front has three storeys, the back two.

Frame: u from the south corner (71.56, 2822.44) north-west along the road front, v out of the front (south-west).

A finishing step (after breno); alone: python build_level.py --finish aranno. Not idempotent: it refuses a level that
has the shape already.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN

GROUP = "aranno"
OCHRE = (226, 204, 160)
QUOIN = (188, 182, 168)
GRANITE = (170, 166, 158)
SHUTTER = (70, 112, 74)
TILE = (128, 84, 66)


def textures():
    rng = np.random.default_rng(72)
    A = kit.dr.Atlas(2048)
    A.put("win", kit.shuttered(kit.window(110, 160, rng), 55, SHUTTER))            # 1.1 x 1.6 + shutters -> 2.2 x 1.6
    A.put("door_win", kit.shuttered(kit.window(110, 240, rng, panes=4), 55, SHUTTER))   # the balcony door 2.2 x 2.4
    A.put("win_small", kit.shuttered(kit.window(90, 120, rng, panes=2), 45, SHUTTER))
    # the arched portal: stone surround 0.3 m, door 1.6 x 2.9 m -> 2.2 x 3.2 m
    im = Image.new("RGBA", (220, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 110, 219, 319], fill=GRANITE + (255,))
    d.ellipse([0, 0, 219, 220], fill=GRANITE + (255,))
    for k in range(7):                                        # the voussoirs of the arch
        a = math.radians(180 + 30 * k)
        d.line([(110 + 80 * math.cos(a), 110 + 80 * math.sin(a)), (110 + 110 * math.cos(a), 110 + 110 * math.sin(a))],
               fill=(140, 136, 128, 255), width=3)
    d.rectangle([30, 110, 189, 319], fill=(84, 56, 36, 255))
    d.ellipse([30, 30, 189, 189], fill=(84, 56, 36, 255))
    fan = Image.new("L", (220, 320), 0)
    ImageDraw.Draw(fan).pieslice([36, 36, 183, 183], 180, 360, fill=255)
    im.paste(kit.glass(220, 320, rng), (0, 0), fan)
    d.rectangle([36, 108, 183, 114], fill=(70, 46, 30, 255))
    for x0 in (40, 112):
        for y0, y1 in ((124, 210), (220, 310)):
            d.rectangle([x0, y0, x0 + 66, y1], outline=(62, 40, 24, 255), width=5)
    d.line([(110, 114), (110, 319)], fill=(50, 32, 20, 255), width=5)
    d.ellipse([96, 214, 104, 222], fill=(190, 170, 90, 255))
    A.put("portal", im)
    A.put("text", kit.letters("MUNICIPIO", 700, 90, OCHRE + (255,), (96, 70, 40), kit.SERIF, 70, spacing=14))
    A.put("plaque", kit.letters("COMUNE DI ARANNO", 500, 70, (226, 222, 210, 255), (60, 60, 60), kit.SERIF, 40,
                                outline=(150, 146, 136)))
    # the notice board: a glazed wooden case with papers
    im = Image.new("RGBA", (240, 160), (96, 70, 46, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 229, 149], fill=(230, 230, 224))
    for i in range(6):
        x, y = int(rng.integers(16, 180)), int(rng.integers(16, 100))
        d.rectangle([x, y, x + 40, y + 50], fill=(250, 250, 246), outline=(180, 180, 180))
        for k in range(4):
            d.line([(x + 4, y + 8 + 9 * k), (x + 34, y + 8 + 9 * k)], fill=(90, 90, 90), width=2)
    A.put("albo", im)
    # flags 1.5 x 1.0
    im = Image.new("RGBA", (300, 200), (220, 30, 40, 255))
    ImageDraw.Draw(im).rectangle([150, 0, 299, 199], fill=(30, 70, 160, 255))
    A.put("flag_ti", im)
    im = Image.new("RGBA", (300, 200), (220, 30, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([125, 45, 175, 155], fill=(255, 255, 255, 255))
    d.rectangle([95, 75, 205, 125], fill=(255, 255, 255, 255))
    A.put("flag_ch", im)
    # a cellar door at the back (wooden boards), 1.2 x 2.1
    im = Image.new("RGBA", (120, 210), (110, 84, 60, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 120, 15):
        d.line([(x, 0), (x, 209)], fill=(86, 64, 44), width=3)
    A.put("door_back", im)
    files = kit.base_files(rng)
    return files, A


class Municipio:
    F = Frame((71.56, 2822.44), (63.64, 2832.82))
    U1, V1 = 13.06, -10.0
    FOOT = 727.3
    G0 = 728.9                  # the ground floor at the road (the road 728.7)
    FL = (728.9, 731.9, 734.9)  # floor levels (front)
    EAVE, RIDGE = 737.85, 740.65
    ZLO, ZHI = 724.0, 744.0

    def outline(self):
        return shapely_box(-0.9, self.V1 - 0.9, self.U1 + 0.9, 1.0)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        U1, V1 = self.U1, self.V1
        P = lambda c: tint(c, PLASTER_MEAN)
        rng = np.random.default_rng(2831)
        box = [(0, 0), (0, V1), (U1, V1), (U1, 0)]
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        # plinth of granite (0.6 m over the road, follows the slope on the sides), plaster above
        m.ring("mp_kit_stone", box, self.FOOT, self.G0 + 0.1, GRANITE)
        m.ring(PLASTER, box, self.G0 + 0.1, self.EAVE - 0.4, P(OCHRE), tile=2.0)
        # the string course over the ground floor, the cornice under the eaves (two steps out)
        m.box(PLASTER, -0.05, U1 + 0.05, V1 - 0.05, 0.05, self.FL[1] - 0.12, self.FL[1] + 0.06, P((236, 226, 200)), skip=("-z",))
        m.box(PLASTER, -0.1, U1 + 0.1, V1 - 0.1, 0.1, self.EAVE - 0.4, self.EAVE - 0.2, P((238, 230, 208)), skip=("-z",))
        m.box(PLASTER, -0.2, U1 + 0.2, V1 - 0.2, 0.2, self.EAVE - 0.2, self.EAVE, P((232, 224, 200)), skip=())
        # granite quoins at the four corners: alternating long and short blocks
        for (u, v, su, sv) in ((0, 0, 1, -1), (U1, 0, -1, -1), (0, V1, 1, 1), (U1, V1, -1, 1)):
            z = self.G0 + 0.1
            k = 0
            while z < self.EAVE - 0.45:
                h = 0.32
                L = 0.55 if k % 2 == 0 else 0.32
                u0, u1 = sorted((u, u + su * L))
                v0, v1 = sorted((v, v + sv * (0.32 if k % 2 == 0 else 0.55)))
                m.box("mp_kit_stone", u0 - 0.03, u1 + 0.03, v0 - 0.03, v1 + 0.03, z, z + h - 0.02,
                      tuple(int(c * (0.94 + 0.1 * rng.random())) for c in QUOIN), skip=("-z",))
                z += h
                k += 1
        # ---- the road front: portal in the middle, a window either side, four windows on each upper floor
        cu = U1 / 2
        d.picture("mp_kit_atlas", cu, 0.0, self.G0, 1.8, 2.6, "+v", A, "portal")
        d.picture("mp_kit_atlas", cu, 0.0, self.G0 + 2.62, 2.3, 0.3, "+v", A, "text", off=0.13)
        for u in (2.2, U1 - 2.2):
            d.picture("mp_kit_cut", u, 0.0, self.G0 + 0.9, 2.2, 1.6, "+v", A, "win")
            m.box("mp_kit_stone", u - 0.65, u + 0.65, 0.0, 0.1, self.G0 + 0.82, self.G0 + 0.9, GRANITE)
        for fl, us in ((self.FL[1], (1.9, 4.3, U1 - 4.3, U1 - 1.9)), (self.FL[2], (1.9, 5.0, U1 - 5.0, U1 - 1.9))):
            for u in us:
                d.picture("mp_kit_cut", u, 0.0, fl + 0.9, 2.2, 1.6, "+v", A, "win")
                m.box("mp_kit_stone", u - 0.65, u + 0.65, 0.0, 0.12, fl + 0.82, fl + 0.9, GRANITE)
        d.picture("mp_kit_cut", cu, 0.0, self.FL[1] + 0.12, 2.2, 2.4, "+v", A, "door_win")
        # the balcony over the portal: a granite slab on two brackets, iron railing
        m.box("mp_kit_stone", cu - 1.4, cu + 1.4, 0.0, 0.8, self.FL[1] - 0.05, self.FL[1] + 0.12, GRANITE)
        for u in (cu - 1.25, cu + 1.25):
            m.box("mp_kit_stone", u - 0.12, u + 0.12, 0.0, 0.7, self.FL[1] - 0.45, self.FL[1] - 0.05, GRANITE, skip=("-v",))
        W = lambda u, v, z: F.W(u, v, z)
        for u in np.linspace(cu - 1.25, cu + 1.25, 11):
            m.tube("mp_kit_metal", [W(u, 0.75, self.FL[1] + 0.12), W(u, 0.75, self.FL[1] + 1.05)], 0.012, (40, 40, 40), k=4)
        m.tube("mp_kit_metal", [W(cu - 1.25, 0.75, self.FL[1] + 1.05), W(cu + 1.25, 0.75, self.FL[1] + 1.05)], 0.025, (40, 40, 40), k=6)
        for s in (-1, 1):
            m.tube("mp_kit_metal", [W(cu + s * 1.25, 0.05, self.FL[1] + 1.05), W(cu + s * 1.25, 0.75, self.FL[1] + 1.05)],
                   0.02, (40, 40, 40), k=6)
        # the two steps up to the portal
        for i, (vo, z) in enumerate(((0.9, self.G0 - 0.15), (0.5, self.G0))):
            m.box("mp_kit_stone", cu - 1.4 - 0.2 * (1 - i), cu + 1.4 + 0.2 * (1 - i), 0.0, vo, self.FOOT + 0.8, z, GRANITE,
                  skip=("-v", "-z"))
        # ---- the sides: three windows a storey where the wall is over the ground
        for u, f in ((0.0, "-u"), (U1, "+u")):
            for vv in (-2.0, -5.0, -8.0):
                gz = zg(u, vv)
                for fl in self.FL:
                    if fl + 0.9 > gz + 0.5:
                        d.picture("mp_kit_cut", u, vv, fl + 0.9, 2.2 if fl > self.G0 else 1.8, 1.6 if fl > self.G0 else 1.2,
                                  f, A, "win" if fl > self.G0 else "win_small")
        # ---- the back (the ground 4 m higher): two floors of windows and a cellar door on the slope
        for fl in self.FL[1:]:
            for u in (2.2, U1 / 2, U1 - 2.2):
                d.picture("mp_kit_cut", u, V1, fl + 0.9, 2.2, 1.6, "-v", A, "win")
        d.picture("mp_kit_atlas", U1 - 4.0, V1, self.FL[1] - 0.1 if zg(U1 - 4.0, V1 - 0.5) < self.FL[1] else zg(U1 - 4, V1 - 0.5),
                  1.2, 2.1, "-v", A, "door_back")
        # ---- the roof
        m.hip_roof(-0.7, U1 + 0.7, V1 - 0.7, 0.7, self.EAVE, self.RIDGE, tint(TILE, TEGOLE_MEAN), fascia_col=(232, 224, 200),
                   soffit_col=(238, 232, 214))
        # a chimney on the back slope
        zc = m.roof_z(-0.7, U1 + 0.7, V1 - 0.7, 0.7, self.EAVE, self.RIDGE, 9.0, -6.5)
        m.box(PLASTER, 8.6, 9.4, -6.9, -6.1, zc - 0.5, zc + 1.1, P(OCHRE))
        m.box("mp_kit_stone", 8.5, 9.5, -7.0, -6.0, zc + 1.1, zc + 1.2, GRANITE)
        # ---- in front: flags, the plaque, the notice board, a bench
        for u, cell in ((cu - 2.6, "flag_ti"), (cu + 2.6, "flag_ch")):
            z0 = zg(u, 1.4) - 0.2
            m.tube("mp_kit_metal", [W(u, 1.4, z0), W(u, 1.4, z0 + 6.5)], 0.04, (232, 232, 232), k=8)
            m.blob("mp_kit_metal", W(u, 1.4, z0 + 6.55), (0.06, 0.06, 0.06), (210, 180, 60), rng, k=4)
            s = -1 if u < cu else 1
            for f in ("+v", "-v"):
                d.picture("mp_kit_cloth", u + s * 0.78, 1.4, z0 + 5.2, 1.5, 1.0, f, A, cell, off=0.004)
        d.picture("mp_kit_atlas", 4.45, 0.0, self.G0 + 1.3, 1.2, 0.17, "+v", A, "plaque", off=0.03)
        d.picture("mp_kit_atlas", 0.0, -1.6, self.G0 + 0.9, 1.2, 0.8, "-u", A, "albo", off=0.06)
        zb = zg(10.5, 1.0)
        m.box("mp_kit_stone", 9.6, 11.4, 0.6, 1.0, zb - 0.1, zb + 0.45, GRANITE)


def shapely_box(u0, v0, u1, v1):
    import shapely
    return shapely.box(u0, v0, u1, v1)


BUILDINGS = (Municipio,)


def aranno_step(root, report=None):
    return kit.run_step(GROUP, BUILDINGS, textures, root, report)
