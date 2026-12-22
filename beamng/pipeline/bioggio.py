"""The commercial strip of Bioggio on the Via Cantonale, modelled by hand (v3.3, 2026-12-19, second round of
hand-made buildings): the new Migros block (2025), the SOCAR fuel station with its migrolino shop, the Coop centre
and the Aldi / La Halle / Hilti building. Every company name is a parody (michi 2026-12-18): MIGRUS, Farmacia
FIORDALISA, SOKAR, migrulino, Coup, Tigatà, ALDA, La Hall, HILTY (the same parodies as shopfronts.BRANDS).

Sources: the level's swissBUILDINGS3D outlines and roof heights (probed on the v3.1.2 level), the GWR (the Migros block
egid 191798600: 4 storeys, 1,815 m2, built 2025; the level still has the old complex there), 40 Mapillary photos of
2016 / 2021 (foto_bioggio.zip on the draft release foto-giro2; they see the buildings from the roundabouts only, 50-150 m
away: rust-brown cladding and the dark La Halle panel of the Aldi building, the flat tan blocks round them), and the
SWISSIMAGE crop (roofs, the three skylight gables of the Coop, the canopy of the station).

Each building has its own frame (u along one side, v out of a face, z absolute). A finishing step (after aranno /
cademario); alone: python build_level.py --finish bioggio. Not idempotent: it refuses a level that has the shape.
"""
import math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN

GROUP = "bioggio"
WHITE = (238, 238, 234)
GREY = (200, 202, 204)
DARK = (62, 64, 68)
ORANGE = (255, 102, 0)
RUST = (150, 84, 54)
METAL = (176, 178, 180)
GRAVEL = (150, 148, 142)


def P(c):
    return tint(c, PLASTER_MEAN)


def textures():
    rng = np.random.default_rng(3432)
    A = kit.dr.Atlas(4096)
    A.put("shop", kit.curtain_cell(200, 300, rng, frame=(80, 82, 86), mull=2, trans=0.82, inside=kit.shop_inside))
    A.put("office", kit.curtain_cell(200, 160, rng, frame=(90, 92, 96), mull=2, inside=kit.office_inside))
    A.put("ribbon", kit.curtain_cell(300, 120, rng, frame=(70, 72, 76), mull=3, base=(58, 66, 76), sky=44))
    A.put("win", kit.window(120, 150, rng, frame=(90, 92, 96), panes=2, curtain=False))
    # an automatic sliding door (2.4 x 2.6)
    im = Image.new("RGBA", (240, 260), (90, 92, 96, 255))
    im.paste(kit.glass(110, 240, rng, base=(60, 70, 76)), (8, 12))
    im.paste(kit.glass(110, 240, rng, base=(60, 70, 76)), (122, 12))
    A.put("door", im)
    # a roller shutter (loading bay / garage, 4 x 3.5)
    im = Image.new("RGBA", (200, 175), (170, 172, 174, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 175, 6):
        d.line([(0, y), (199, y)], fill=(140, 142, 146, 255), width=2)
    d.rectangle([0, 0, 199, 8], fill=(110, 112, 116, 255))
    A.put("shutter", im)
    # a steel side door (1.0 x 2.1)
    im = Image.new("RGBA", (100, 210), (120, 124, 128, 255))
    ImageDraw.Draw(im).rectangle([80, 100, 88, 108], fill=(40, 40, 40, 255))
    A.put("sdoor", im)
    # the car park ramp opening (6 x 3)
    im = Image.new("RGBA", (300, 150), (24, 24, 26, 255))
    d = ImageDraw.Draw(im)
    for x in range(40, 300, 80):
        d.rectangle([x, 8, x + 30, 14], fill=(220, 220, 200, 255))
    d.rectangle([0, 0, 299, 4], fill=(240, 200, 0, 255))
    A.put("ramp", im)
    # signs
    A.put("migrus", kit.letters("MIGRUS", 1400, 300, (0, 0, 0, 0), ORANGE + (255,), kit.INTER_BL, 280, spacing=6))
    im = Image.new("RGBA", (300, 300), ORANGE + (255,))
    kit.ctext(ImageDraw.Draw(im), (0, 0, 300, 300), "M", kit.font(kit.INTER_BL, 250), (255, 255, 255))
    A.put("m_box", im)
    A.put("farm", kit.letters("FARMACIA FIORDALISA", 1300, 130, (0, 120, 60, 255), (255, 255, 255), kit.INTER_B, 92,
                              spacing=4))
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([66, 8, 133, 191], fill=(0, 170, 80, 255))
    d.rectangle([8, 66, 191, 133], fill=(0, 170, 80, 255))
    A.put("cross", im)
    A.put("parking", kit.letters("P", 160, 160, (20, 80, 170, 255), (255, 255, 255), kit.INTER_BL, 130))
    # SOKAR: white fascia with a blue band and a three-colour flame
    im = Image.new("RGBA", (1400, 140), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 104, 1399, 139], fill=(0, 82, 160, 255))
    kit.ctext(d, (0, 0, 1400, 104), "SOKAR", kit.font(kit.INTER_BL, 92), (0, 82, 160), spacing=10)
    for i, c in enumerate(((0, 160, 220), (230, 30, 40), (0, 160, 80))):
        d.polygon([(380 + 26 * i, 96), (392 + 26 * i, 20 + 10 * i), (404 + 26 * i, 96)], fill=c + (255,))
    A.put("sokar", im)
    # the price pylon (1.6 x 5): logo on top, three prices, blue foot
    im = Image.new("RGBA", (320, 1000), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 20, 320, 140), "SOKAR", kit.font(kit.INTER_BL, 66), (0, 82, 160))
    for i, (k, p) in enumerate((("95", "1.83"), ("98", "1.97"), ("D", "1.94"))):
        y = 200 + 150 * i
        d.rectangle([20, y, 300, y + 120], fill=(30, 30, 34))
        kit.ctext(d, (20, y, 110, y + 120), k, kit.font(kit.INTER_B, 52), (255, 255, 255))
        kit.ctext(d, (110, y, 300, y + 120), p, kit.font(kit.INTER_B, 64), (255, 190, 40))
    d.rectangle([0, 700, 319, 999], fill=(0, 82, 160))
    kit.ctext(d, (0, 720, 320, 820), "migrulino", kit.font(kit.INTER_B, 48), (255, 255, 255))
    A.put("pylon", im)
    # a pump (1.0 x 1.8), seen from both sides
    im = Image.new("RGBA", (100, 180), (240, 240, 240, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 99, 30], fill=(0, 82, 160, 255))
    d.rectangle([20, 48, 80, 80], fill=(30, 40, 40, 255))
    d.rectangle([10, 100, 90, 120], fill=(70, 70, 74, 255))
    for x, c in ((18, (0, 150, 70)), (48, (40, 40, 40)), (78, (220, 160, 0))):
        d.rectangle([x - 6, 128, x + 6, 170], fill=c + (255,))
    A.put("pump", im)
    A.put("migrulino", kit.letters("migrulino", 900, 140, (255, 255, 255, 255), ORANGE + (255,), kit.INTER_BL, 100))
    A.put("coup", kit.letters("Coup", 900, 300, (0, 0, 0, 0), (232, 96, 22, 255), kit.INTER_BL, 280, spacing=-8))
    A.put("tigata", kit.letters("Tigatà", 700, 150, (0, 150, 90, 255), (255, 255, 255), kit.INTER_B, 104))
    # ALDA: the blue box with orange stripes
    im = Image.new("RGBA", (400, 400), (0, 30, 95, 255))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(((255, 140, 0), (255, 190, 0), (60, 170, 220))):
        d.rectangle([40, 250 + 32 * i, 360, 270 + 32 * i], fill=c + (255,))
    kit.ctext(d, (0, 40, 400, 240), "ALDA", kit.font(kit.INTER_BL, 130), (255, 255, 255))
    A.put("alda", im)
    A.put("lahall", kit.letters("La Hall", 900, 220, (34, 40, 56, 255), (255, 255, 255), kit.SERIF, 150))
    A.put("hilty", kit.letters("HILTY", 700, 180, (210, 5, 30, 255), (255, 255, 255), kit.INTER_BL, 140, spacing=8))
    files = kit.base_files(rng)
    # brown-rust facade cassettes (the Aldi building), 4 m tile
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    c = np.zeros((n, n, 3), np.float32) + 200
    c += rng.normal(0, 6, (n, n, 1))
    c[(x % 128) < 3] = 120
    c[(y % 64) < 3] = 140
    files["cassette"] = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))
    return files, A


def gable_v(m, u0, u1, v0, v1, ze, zr, col, mat="mp_kit_metal", gable_mat="mp_kit_atlas", A=None, cell=None, over=0.3):
    """A pitched roof with its ridge along v at the middle of u0..u1; the gable ends glazed (an atlas cell)."""
    F = m.F
    um = (u0 + u1) / 2
    for us in (u0 - over, u1 + over):
        Pq = [F.W(us, v0 - over, ze), F.W(us, v1 + over, ze), F.W(um, v1 + over, zr), F.W(um, v0 - over, zr)]
        Pq = [np.asarray(p, float) for p in Pq]
        n = np.cross(Pq[1] - Pq[0], Pq[2] - Pq[0])
        n = n if n[2] > 0 else -n
        L = math.hypot(um - us, zr - ze)
        m.quad(mat, Pq, n, [(v0 / 2, 0), (v1 / 2, 0), (v1 / 2, L / 2), (v0 / 2, L / 2)], col)
    for v, s in ((v0, -1), (v1, 1)):
        Pt = [F.W(u0, v, ze), F.W(u1, v, ze), F.W(um, v, zr)]
        n = (s * F.N[0], s * F.N[1], 0)
        if A is not None:
            a, b, c, _ = A.uv(cell)
            m.tri(gable_mat, Pt, n, [a, b, ((a[0] + b[0]) / 2, c[1])], (255, 255, 255))
        else:
            m.tri(mat, Pt, n, [(0, 0), (1, 0), (0.5, 1)], col)


class _Block:
    """A flat-roofed block over a frame polygon; subclasses build the facades."""
    ZLO, ZHI = 278.0, 312.0

    def outline(self):
        return shapely.Polygon(self.PTS).buffer(self.PAD, join_style="mitre")

    PAD = 1.0


class Migros(_Block):
    """The new Migros block (2025): a glazed supermarket ground floor with the pharmacy at the east corner, three
    floors of offices / flats in white render with ribbon windows, the big orange letters on the top floor."""
    F = Frame((3407.7, 2888.1), (3465.0, 2870.9), right=True)
    U0, U1, V0, V1 = 0.8, 59.1, -32.9, -0.8
    G0 = 285.0
    FL = (285.0, 289.5, 292.9, 296.3)
    ROOF = 299.7
    PTS = [(0.8, -32.9), (59.1, -32.9), (59.1, -0.8), (0.8, -0.8)]
    PAD = 2.0

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        rng = np.random.default_rng(1)
        U0, U1, V0, V1, G0 = self.U0, self.U1, self.V0, self.V1, self.G0
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u in (U0, U1) for v in (V0, V1)) - 0.4
        # the ground floor: dark grey frame, recessed 1 m under the upper floors on the south (+v) front
        m.box(PLASTER, U0, U1, V0, V1 - 1.0, zb, self.FL[1], P(DARK), tile=2.0, skip=("+z",))
        m.box(PLASTER, U0, U1, V1 - 1.0, V1, self.FL[1] - 0.6, self.FL[1], P(DARK), tile=2.0, skip=("+z",))
        # columns along the arcade
        for u in np.linspace(U0 + 0.3, U1 - 0.3, 9):
            m.box(PLASTER, u - 0.25, u + 0.25, V1 - 0.5, V1, zb, self.FL[1] - 0.6, P(GREY), tile=2.0, skip=("+z", "-z"))
        # upper floors: white render, the top as one solid
        m.box(PLASTER, U0, U1, V0, V1, self.FL[1], self.ROOF, P(WHITE), tile=2.0, skip=("-z", "+z"))
        m.flat_roof([(U0, V0), (U1, V0), (U1, V1), (U0, V1)], self.ROOF, GRAVEL, parapet=0.6, wall_col=WHITE)
        # the shop front under the arcade: glass from u 3 to 49, the entrance at 24, the pharmacy 50..58
        vs = V1 - 1.0
        d.curtain(A, "shop", U0 + 2.0, 22.4, G0, G0 + 3.6, vs, "+v", bay=1.6)
        d.curtain(A, "shop", 26.0, 49.0, G0, G0 + 3.6, vs, "+v", bay=1.6)
        d.picture("mp_kit_atlas", 24.2, vs, G0, 3.4, 2.7, "+v", A, "door")
        d.curtain(A, "shop", 50.0, U1 - 2.4, G0, G0 + 3.6, vs, "+v", bay=1.6)
        d.picture("mp_kit_atlas", U1 - 1.4, vs, G0, 1.4, 2.6, "+v", A, "door")
        d.picture("mp_kit_atlas", 54.0, V1, self.FL[1] - 0.55, 6.6, 0.5, "+v", A, "farm", off=0.03)
        d.picture("mp_kit_cut", U1, -4.0, G0 + 3.2, 1.0, 1.0, "+u", A, "cross", off=0.35)
        m.box("mp_kit_metal", U1, U1 + 0.35, -4.06, -3.94, G0 + 3.6, G0 + 3.72, METAL)
        # the east and west ground floor: shop windows by the corners, then closed walls with doors
        for u, v, f in ((U1, -6.0, "+u"), (U1, -9.0, "+u"), (U0, -6.0, "-u"), (U0, -9.0, "-u")):
            d.picture("mp_kit_atlas", u, v, G0, 2.4, 3.4, f, A, "shop")
        d.picture("mp_kit_atlas", U1, -20.0, G0, 1.0, 2.1, "+u", A, "sdoor")
        d.picture("mp_kit_atlas", U1, -27.0, G0, 4.0, 3.5, "+u", A, "shutter")
        d.picture("mp_kit_atlas", U1, -31.0, G0, 1.0, 2.1, "+u", A, "sdoor")
        # the car park ramp in the west wall, the P sign beside it
        d.picture("mp_kit_atlas", U0, -22.0, G0, 6.0, 3.0, "-u", A, "ramp")
        d.picture("mp_kit_atlas", U0, -17.6, G0 + 2.4, 1.0, 1.0, "-u", A, "parking", off=0.05)
        # the north (back): loading bays and a few doors
        for u in (12.0, 17.0):
            d.picture("mp_kit_atlas", u, V0, G0, 4.0, 3.5, "-v", A, "shutter")
        d.picture("mp_kit_atlas", 30.0, V0, G0, 1.0, 2.1, "-v", A, "sdoor")
        d.picture("mp_kit_atlas", 45.0, V0, G0, 1.0, 2.1, "-v", A, "sdoor")
        # the upper floors: ribbon windows on all four sides, a band of render between them
        for fl in self.FL[1:]:
            z0 = fl + 0.9
            d.curtain(A, "ribbon", U0 + 1.2, U1 - 1.2, z0, z0 + 1.6, V1, "+v", bay=3.0)
            d.curtain(A, "ribbon", U0 + 1.2, U1 - 1.2, z0, z0 + 1.6, V0, "-v", bay=3.0)
            for u, f in ((U1, "+u"), (U0, "-u")):
                n = 9
                w = (V1 - V0 - 2.4) / n
                for i in range(n):
                    d.picture("mp_kit_atlas", u, V0 + 1.2 + (i + 0.5) * w, z0, w, 1.6, f, A, "ribbon")
        # the letters on the top floor over the entrance, the M box at the west corner, the letters again to the west
        d.picture("mp_kit_cut", 24.2, V1, self.ROOF - 3.1, 13.0, 2.79, "+v", A, "migrus", off=0.06)
        d.picture("mp_kit_atlas", U0 + 3.0, V1, self.ROOF - 3.3, 3.0, 3.0, "+v", A, "m_box", off=0.06)
        d.picture("mp_kit_cut", U0, -16.0, self.ROOF - 2.4, 9.0, 1.93, "-u", A, "migrus", off=0.06)
        # roof: solar rows and two plant boxes
        m.pv_rows(U0 + 3, U1 - 14, V0 + 3, V1 - 3, self.ROOF, 10)
        m.box("mp_kit_metal", U1 - 11, U1 - 4, V0 + 4, V0 + 10, self.ROOF, self.ROOF + 2.2, METAL)
        m.box("mp_kit_metal", U1 - 10, U1 - 5, V1 - 9, V1 - 5, self.ROOF, self.ROOF + 1.6, METAL)
        # trees and shrubs along the front
        for u in (6.0, 16.0, 34.0, 44.0):
            m.tree(u, V1 + 2.6, zf(u, V1 + 2.6), rng, h=6.5, r=2.2)


class SocarCanopy(_Block):
    """The SOKAR canopy: a white slab on four steel columns over two pump islands, the price pylon by the road."""
    F = Frame((3384.91, 2986.28), (3398.12, 2982.21))
    U1, V1 = 13.8, 12.2
    G0 = 286.2
    ZLO, ZHI = 283.0, 296.0
    PTS = [(0, 0), (13.8, 0), (13.8, 12.2), (0, 12.2)]
    PAD = 0.6

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        G0, U1, V1 = self.G0, self.U1, self.V1
        z0, z1 = 291.2, 292.3
        m.box("mp_kit_metal", 0, U1, 0, V1, z0, z1, P(WHITE), skip=("-u", "+u", "-v", "+v"))
        for f, (u, v, w) in (("-v", (U1 / 2, 0, U1)), ("+v", (U1 / 2, V1, U1)), ("-u", (0, V1 / 2, V1)),
                             ("+u", (U1, V1 / 2, V1))):
            d.picture("mp_kit_atlas", u, v, z0, w, z1 - z0, f, A, "sokar", off=0.0)
        # columns and islands (along v)
        for u in (3.6, 10.2):
            m.box("mp_kit_metal", u - 0.9, u + 0.9, 2.2, V1 - 2.2, G0 - 0.1, G0 + 0.18, (170, 170, 166))
            for v in (4.0, V1 - 4.0):
                m.box("mp_kit_metal", u - 0.18, u + 0.18, v - 0.18, v + 0.18, G0, z0, (210, 212, 214), skip=("+z",))
            m.box("mp_kit_metal", u - 0.3, u + 0.3, V1 / 2 - 0.5, V1 / 2 + 0.5, G0 + 0.18, G0 + 1.98, (240, 240, 240))
            for f in ("-u", "+u"):
                d.picture("mp_kit_atlas", u + (0.3 if f == "+u" else -0.3), V1 / 2, G0 + 0.18, 1.0, 1.8, f, A, "pump",
                          off=0.01)
        # lights under the slab
        for u in (2.0, 5.5, 8.5, 12.0):
            for v in (2.0, 6.1, 10.2):
                m.box("mp_kit_metal", u - 0.6, u + 0.6, v - 0.3, v + 0.3, z0 - 0.04, z0, (255, 255, 250), skip=("+z",))
        # the price pylon in the verge west of the canopy
        zp = g(*F.W(-3.0, 1.0, 0)[:2])
        m.box("mp_kit_metal", -3.8, -2.2, 0.85, 1.15, zp - 0.2, zp + 5.0, (240, 240, 240))
        for f in ("+v", "-v"):
            d.picture("mp_kit_atlas", -3.0, 1.0 + (0.15 if f == "+v" else -0.15), zp, 1.6, 5.0, f, A, "pylon", off=0.01)


class SocarShop(_Block):
    """The migrulino shop of the station: a white box with a glazed front to the pumps (north-east)."""
    F = Frame((3396.75, 2968.75), (3387.25, 2978.25), right=True)
    U1, V0 = 13.4, -12.4
    G0 = 286.3
    ROOF = 290.2
    ZLO, ZHI = 283.0, 296.0
    PTS = [(0, -12.4), (13.4, -12.4), (13.4, 0), (0, 0)]
    PAD = 0.6

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        G0, U1, V0 = self.G0, self.U1, self.V0
        zb = min(g(*F.W(u, v, 0)[:2]) for u in (0, U1) for v in (0, V0)) - 0.4
        m.box(PLASTER, 0, U1, V0, 0, zb, self.ROOF, P(WHITE), tile=2.0, skip=("+z",))
        m.flat_roof([(0, V0), (U1, V0), (U1, 0), (0, 0)], self.ROOF, GRAVEL, parapet=0.6, wall_col=WHITE)
        d.curtain(A, "shop", 1.0, 8.6, G0, G0 + 2.8, 0.0, "+v", bay=1.6)
        d.picture("mp_kit_atlas", 10.4, 0.0, G0, 2.4, 2.6, "+v", A, "door")
        d.picture("mp_kit_atlas", U1 / 2, 0.0, self.ROOF - 0.2, 5.6, 0.87, "+v", A, "migrulino", off=0.06)
        m.box(PLASTER, 0.0, U1, 0.0, 1.8, G0 + 3.0, G0 + 3.2, P(WHITE))        # a flat canopy over the front
        d.picture("mp_kit_atlas", 0.0, -3.0, G0, 2.4, 2.8, "-u", A, "shop")
        d.picture("mp_kit_atlas", 0.0, -9.5, G0, 1.0, 2.1, "-u", A, "sdoor")
        d.picture("mp_kit_atlas", U1, -3.0, G0, 2.4, 2.8, "+u", A, "shop")
        d.picture("mp_kit_atlas", 6.0, V0, max(G0, g(*F.W(6.0, V0, 0)[:2])), 1.0, 2.1, "-v", A, "sdoor")
        m.box("mp_kit_metal", 2.0, 4.0, V0 + 2.0, V0 + 4.0, self.ROOF, self.ROOF + 1.2, METAL)


class Coop(_Block):
    """The Coop centre: three floors, flat roof with the three glazed skylight gables over the mall, glazed shop
    fronts to the car park (east), the orange letters on the top floor, Tigatà beside the entrance."""
    F = Frame((3345.43, 2680.1), (3335.16, 2772.57), right=True)
    U0, U1, V0, V1 = 0.5, 92.5, -40.0, -3.0
    G0 = 288.4
    FL = (288.4, 292.4, 295.7)
    ROOF = 299.0
    PTS = [(0.5, -40.0), (92.5, -40.0), (92.5, -3.0), (0.5, -3.0)]
    PAD = 2.0

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        rng = np.random.default_rng(2)
        U0, U1, V0, V1, G0 = self.U0, self.U1, self.V0, self.V1, self.G0
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u in (U0, U1) for v in (V0, V1)) - 0.4
        m.box(PLASTER, U0, U1, V0, V1, zb, self.FL[1], P(GREY), tile=2.0, skip=("+z",))
        m.box(PLASTER, U0, U1, V0, V1, self.FL[1], self.ROOF, P((228, 222, 206)), tile=2.0, skip=("-z", "+z"))
        m.box(PLASTER, U0 - 0.05, U1 + 0.05, V0 - 0.05, V1 + 0.05, self.FL[1] - 0.1, self.FL[1] + 0.3, P(GREY),
              skip=("-z", "+z"))
        m.flat_roof([(U0, V0), (U1, V0), (U1, V1), (U0, V1)], self.ROOF, GRAVEL, parapet=0.6, wall_col=(228, 222, 206))
        # the three skylight gables (ridges along v), glass on their slopes' lower band shown by the gable ends
        for u0, u1 in ((8.0, 32.0), (35.0, 59.0), (62.0, 83.0)):
            m.box(PLASTER, u0, u1, -38.0, -8.0, self.ROOF, self.ROOF + 0.6, P((228, 222, 206)), skip=("-z", "+z"))
            gable_v(m, u0, u1, -38.0, -8.0, self.ROOF + 0.6, self.ROOF + 3.6, (190, 194, 198), A=A, cell="ribbon")
        # the east front: glass with the entrance in the middle and a second one north
        d.curtain(A, "shop", 6.0, 40.0, G0, G0 + 3.6, V1, "+v", bay=1.6)
        d.curtain(A, "shop", 46.0, 80.0, G0, G0 + 3.6, V1, "+v", bay=1.6)
        for u in (43.0, 83.5):
            d.picture("mp_kit_atlas", u, V1, G0, 3.4, 2.7, "+v", A, "door")
            m.box(PLASTER, u - 3.0, u + 3.0, V1, V1 + 3.0, G0 + 3.3, G0 + 3.6, P(WHITE))
        for u in (86.0, 89.5):
            d.picture("mp_kit_atlas", u, V1, G0, 2.4, 3.0, "+v", A, "shop")
        d.picture("mp_kit_atlas", 22.0, V1, G0 + 3.75, 4.6, 0.99, "+v", A, "tigata", off=0.04)
        # the upper floors: ribbon windows on the east and the two ends, the back closed but for a few windows
        for fl in self.FL[1:]:
            z0 = fl + 0.9
            d.curtain(A, "ribbon", U0 + 2.0, 34.0, z0, z0 + 1.5, V1, "+v", bay=3.0)
            d.curtain(A, "ribbon", 52.0, U1 - 2.0, z0, z0 + 1.5, V1, "+v", bay=3.0)
            for u, f in ((U1, "+u"), (U0, "-u")):
                for i in range(8):
                    d.picture("mp_kit_atlas", u, V0 + 3.0 + i * 4.4, z0, 3.0, 1.5, f, A, "ribbon")
            for u in np.arange(6.0, U1 - 4, 9.0):
                d.picture("mp_kit_atlas", u, V0, z0, 1.2, 1.5, "-v", A, "win")
        d.picture("mp_kit_cut", 43.0, V1, self.ROOF - 4.8, 13.0, 4.33, "+v", A, "coup", off=0.08)
        d.picture("mp_kit_cut", U1, -21.0, self.ROOF - 3.6, 9.0, 3.0, "+u", A, "coup", off=0.08)
        # loading bays at the back, the P sign at the south end
        for u in (20.0, 25.0, 60.0):
            d.picture("mp_kit_atlas", u, V0, max(G0, zf(u, V0) - 0.1), 4.0, 3.5, "-v", A, "shutter")
        d.picture("mp_kit_atlas", U0, -10.0, G0 + 2.0, 1.2, 1.2, "-u", A, "parking", off=0.05)
        m.box("mp_kit_metal", 70.0, 78.0, V0 + 3.0, V0 + 8.0, self.ROOF, self.ROOF + 2.0, METAL)
        for u in (3.0, 49.0, 89.0):
            m.tree(u, V1 + 4.5, zf(u, V1 + 4.5), rng, h=7.0, r=2.4)


class Aldi(_Block):
    """The Aldi / La Halle / Hilti building: two storeys in rust-brown cassettes on an L plan, ALDA's glazed entrance
    on the east car park, La Hall's dark panel at the north-west corner, HILTY on the north front."""
    F = Frame((3287.3, 2825.6), (3314.4, 2837.9))
    PTS = [(0.4, -16.6), (0.4, -0.4), (29.4, -0.4), (29.4, -39.8), (10.4, -39.8), (10.4, -16.6)]
    G0 = 287.4
    F1 = 292.2
    ROOF = 297.4
    PAD = 1.2

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        rng = np.random.default_rng(3)
        G0, F1, R = self.G0, self.F1, self.ROOF
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u, v in self.PTS) - 0.4
        cas = "mp_kit_cassette"
        m.ring(cas, self.PTS, zb, R, tint(RUST, (200, 200, 200)), tile=4.0)
        m.flat_roof(self.PTS, R, GRAVEL, parapet=0.4, wall_col=(110, 66, 44))
        # a dark band at the floor line
        m.ring("mp_kit_metal", [(u + 0.0, v) for u, v in self.PTS], F1 - 0.25, F1 + 0.15, (70, 60, 56))
        # ALDA on the east side: glazed front and the entrance, a canopy over it
        for i, v in enumerate(np.arange(-37.0, -18.0, 1.6)):
            d.picture("mp_kit_atlas", 29.4, v, G0, 1.6, 3.6, "+u", A, "shop")
        d.picture("mp_kit_atlas", 29.4, -14.0, G0, 3.4, 2.7, "+u", A, "door")
        m.box(PLASTER, 29.4, 32.2, -17.0, -11.0, G0 + 3.3, G0 + 3.6, P(WHITE))
        d.picture("mp_kit_atlas", 29.4, -6.0, F1 + 0.6, 3.6, 3.6, "+u", A, "alda", off=0.05)
        # the upper floor (La Hall, Hilty): ribbon windows on the east and north fronts
        for i in range(6):
            d.picture("mp_kit_atlas", 29.4, -38.0 + 3.4 * i, F1 + 1.0, 3.0, 1.6, "+u", A, "ribbon")
        for i in range(8):
            d.picture("mp_kit_atlas", 2.0 + 3.4 * i + 1.5, -0.4, F1 + 1.0, 3.0, 1.6, "+v", A, "ribbon")
        # north front, ground floor: HILTY's glazed store at the east half, the store's door
        zn = lambda u: max(G0, zf(u, -0.8) + 0.05)
        for u in np.arange(16.0, 28.0, 1.6):
            d.picture("mp_kit_atlas", u, -0.4, zn(u), 1.6, G0 + 3.6 - zn(u), "+v", A, "shop")
        d.picture("mp_kit_atlas", 13.6, -0.4, zn(13.6), 2.4, 2.6, "+v", A, "door")
        d.picture("mp_kit_atlas", 22.0, -0.4, G0 + 3.8, 4.2, 1.08, "+v", A, "hilty", off=0.05)
        # La Hall: the dark panel round the north-west corner, letters on both faces
        m.box("mp_kit_metal", 0.0, 6.6, -0.8, -0.3, F1 - 0.3, R + 0.4, (34, 40, 56))
        m.box("mp_kit_metal", -0.1, 0.4, -7.0, -0.3, F1 - 0.3, R + 0.4, (34, 40, 56))
        d.picture("mp_kit_atlas", 3.3, -0.3, F1 + 1.8, 5.8, 1.42, "+v", A, "lahall", off=0.03)
        d.picture("mp_kit_atlas", -0.1, -3.6, F1 + 1.8, 5.8, 1.42, "-u", A, "lahall", off=0.03)
        # the south and west sides: closed, a few doors and a loading bay
        d.picture("mp_kit_atlas", 20.0, -39.8, max(G0, zf(20.0, -40.4)), 4.0, 3.5, "-v", A, "shutter")
        d.picture("mp_kit_atlas", 14.0, -39.8, max(G0, zf(14.0, -40.4)), 1.0, 2.1, "-v", A, "sdoor")
        d.picture("mp_kit_atlas", 10.4, -28.0, max(G0, zf(9.8, -28.0)), 1.0, 2.1, "-u", A, "sdoor")
        # roof: plant and skylights
        for u, v in ((6.0, -8.0), (16.0, -12.0), (20.0, -26.0), (24.0, -8.0)):
            m.box("mp_kit_metal", u - 0.8, u + 0.8, v - 0.8, v + 0.8, R, R + 0.9, (220, 224, 228))
        m.box("mp_kit_metal", 13.0, 19.0, -34.0, -30.0, R, R + 1.8, METAL)


BUILDINGS = (Migros, SocarCanopy, SocarShop, Coop, Aldi)


def _materials(group, rel):
    import bng
    from config import LEVEL_NAME
    mats = kit.materials(group, rel)
    mats.append(bng.material(f"mp_{group}_cassette", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_cassette.png",
                             roughness=0.6, metallic=0.2, vert_color=True, ground_type="METAL"))
    return mats


def bioggio_step(root, report=None):
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, mats=_materials)
