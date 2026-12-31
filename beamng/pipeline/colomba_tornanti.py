"""The first stretch of the Cantonale from Magliaso up to Pura, modelled by hand from michi's motorbike photos (v3.3,
2026-12-19, photos 4-6 of "da Magliaso a Beride", all taken at 17:22):

1. ~60 m up from the junction on the lake road (photo 4): the white house with the osteria (yellow ground-floor block
   with two roller doors, the loggia on its roof behind a dark green railing with the sign "OSTERIA OC COLOMBA",
   the second-floor terrace on columns under an awning, brown shutters, a grey striped awning on the left), the red
   house behind it (three storeys, white frames, dark shutters, small arched attic vents), the house on the right in
   scaffolding (yellow "Swizz" boards, a white sheet on the corner) with its building site (mesh fence panels on
   feet, the builder's tarp "SO.GA.COS", cones, bare earth, a big wisteria), the old pipe railing along the left
   pavement and the box hedge behind it.
2. The first hairpin (photo 5): the festival banners tied to the outer guard rail (La Festa dal Pan, Novaggio Festa
   di Primavera, Grest Castelrotto, Caslano Piazza Food) and on the bank the blue banner "MONTE LEMMA - Siamo
   aperti!" on two posts beside the old board shed.
3. The second hairpin (photo 6): the yellow house on its outside (hip roof, white frames, a balcony), the palm, the
   dark hedge.

All business names are parodies (michi, 2026-12-18). Outlines and heights are the level's swissBUILDINGS3D records
(roof rectangles shrunk by the eaves), the guard rail is the level's own (forest items).

Frames: every building's frame has u along its road front and v out of it (the building at v < 0).

A finishing step (after croce_bedigliora); alone: python build_level.py --finish colomba_tornanti. Not idempotent: it
refuses a level that has the shape already.
"""
import json, math, os
import numpy as np
import shapely
from PIL import Image, ImageDraw
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, TEGOLE_MEAN
from config import LEVEL_NAME

GROUP = "colomba"
WHITE_P = (238, 236, 228)
YELLOW_GF = (232, 214, 150)       # the osteria's ground-floor block
RED_P = (170, 58, 44)
YELLOW_H = (246, 236, 128)        # the house at the second hairpin
BROWN = (92, 58, 40)              # shutters, doors
DARK_BROWN = (70, 44, 32)
TILE = (104, 70, 58)
GREEN_RAIL = (44, 70, 62)
IRON = (52, 52, 50)
RAIL_OLD = (132, 134, 120)        # the old pipe railing, weathered paint
HEDGE = (78, 120, 46)
DARK_HEDGE = (46, 74, 40)
SCAFF = (176, 178, 180)
SCAFF_YELLOW = (236, 196, 40)


def rect_frame(f0, f1, b0, over=0.6):
    """The frame of a building from its roof rectangle: f0 -> f1 the front (u), b0 the back corner behind f0; the
    walls are the roof shrunk by `over`. v (out of the front) is to the left of f0 -> f1. Returns (F, L, D)."""
    f0, f1, b0 = (np.asarray(p, float) for p in (f0, f1, b0))
    T = (f1 - f0) / np.linalg.norm(f1 - f0)
    N = np.array([-T[1], T[0]])
    if np.dot(b0 - f0, N) > 0:
        raise ValueError("the back must be to the right of the front")
    O = f0 + over * T - over * N
    L = np.linalg.norm(f1 - f0) - 2 * over
    D = np.linalg.norm(b0 - f0) - 2 * over
    return Frame(O, O + T), L, D


# ------------------------------------------------------------------ textures
def _roller(w, h, col=(104, 66, 44)):
    im = Image.new("RGBA", (w, h), col + (255,))
    d = ImageDraw.Draw(im)
    dark = tuple(int(c * 0.7) for c in col)
    for y in range(0, h, 7):
        d.line([(0, y), (w, y)], fill=dark, width=2)
    d.rectangle([0, 0, w - 1, h - 1], outline=(60, 40, 28), width=6)
    d.rectangle([w // 2 - 14, h - 22, w // 2 + 14, h - 14], fill=(50, 34, 24))
    return im


def _door(w, h, col=BROWN, arch=False, glass_top=False, rng=None):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dark = tuple(int(c * 0.7) for c in col)
    if arch:
        d.rectangle([0, w // 2, w - 1, h - 1], fill=(200, 196, 186, 255))
        d.ellipse([0, 0, w - 1, w], fill=(200, 196, 186, 255))
        d.rectangle([10, w // 2, w - 11, h - 1], fill=col + (255,))
        d.ellipse([10, 10, w - 11, w - 10], fill=col + (255,))
    else:
        d.rectangle([0, 0, w - 1, h - 1], fill=col + (255,), outline=dark, width=6)
    for x in range(14, w - 10, 12):
        d.line([(x, w // 2 + 10 if arch else 10), (x, h - 8)], fill=dark, width=2)
    if glass_top and rng is not None:
        im.paste(kit.glass(w - 30, h // 3, rng), (15, 15))
    d.ellipse([w - 30, h // 2, w - 20, h // 2 + 10], fill=(190, 170, 90, 255))
    return im


def _loggia(w, h, rng):
    """The dark glazed back of the loggia: two French windows with brown frames in the shade."""
    im = Image.new("RGBA", (w, h), (196, 188, 170, 255))
    d = ImageDraw.Draw(im)
    for x0 in (int(w * 0.08), int(w * 0.56)):
        ww = int(w * 0.36)
        d.rectangle([x0, int(h * 0.12), x0 + ww, h - 1], fill=(72, 48, 34, 255))
        im.paste(kit.glass(ww - 20, int(h * 0.88) - 20, rng, base=(30, 32, 34), sky=14), (x0 + 10, int(h * 0.12) + 10))
        d.line([(x0 + ww // 2, int(h * 0.12)), (x0 + ww // 2, h)], fill=(72, 48, 34), width=6)
    return im


def _shed_boards(w, h, rng):
    im = Image.new("RGBA", (w, h), (120, 108, 92, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 16):
        c = int(rng.integers(92, 140))
        d.rectangle([x, 0, x + 14, h], fill=(c, int(c * 0.92), int(c * 0.8)))
        d.line([(x + 15, 0), (x + 15, h)], fill=(50, 44, 38), width=2)
    for y in (int(h * 0.1), int(h * 0.88)):
        d.rectangle([0, y, w, y + 12], fill=(96, 86, 72))
    d.rectangle([int(w * 0.18), int(h * 0.55), int(w * 0.34), int(h * 0.62)], fill=(236, 216, 40))   # the sticker
    return im


def _banner(w, h, bg, lines, border=None):
    """A printed PVC banner: background, lines (text, font, size px, colour, y fraction), eyelets at the corners."""
    im = Image.new("RGBA", (w, h), bg + (255,))
    d = ImageDraw.Draw(im)
    if border:
        d.rectangle([0, 0, w - 1, h - 1], outline=border, width=10)
    for text, fnt, size, col, y in lines:
        kit.ctext(d, (0, int(h * y) - size, w, int(h * y) + size), text, kit.font(fnt, size), col)
    for x, y in ((14, 14), (w - 14, 14), (14, h - 14), (w - 14, h - 14)):
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(180, 180, 176), outline=(90, 90, 90))
    return im


def textures():
    rng = np.random.default_rng(1722)
    A = kit.dr.Atlas(4096)
    win = lambda w, h, **k: kit.window(w, h, rng, **k)
    A.put("w_brown", kit.shuttered(win(100, 140), 50, BROWN))                      # 2.0 x 1.4
    A.put("w_brown_door", kit.shuttered(win(100, 220, panes=4), 50, BROWN))        # 2.0 x 2.2
    A.put("w_red", kit.shuttered(win(90, 140, frame=(240, 240, 236)), 45, (78, 54, 40)))   # 1.8 x 1.4
    A.put("w_red_open", win(90, 140, frame=(240, 240, 236), curtain=False))
    A.put("w_attic", win(80, 60, panes=1, mullion=False))
    A.put("w_white", win(110, 130, frame=(244, 244, 242)))                         # the yellow house
    A.put("w_white_wide", win(160, 130, frame=(244, 244, 242)))
    A.put("w_new", win(120, 150, frame=(70, 72, 76), curtain=False))               # the house in scaffolding
    # the arched attic vent of the red house (a grille)
    im = Image.new("RGBA", (70, 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 18, 69, 49], fill=(236, 232, 222, 255))
    d.ellipse([0, 0, 69, 36], fill=(236, 232, 222, 255))
    d.rectangle([7, 22, 62, 46], fill=(40, 34, 30, 255))
    d.ellipse([7, 7, 62, 34], fill=(40, 34, 30, 255))
    for x in range(12, 60, 9):
        d.line([(x, 8), (x, 46)], fill=(150, 150, 146), width=2)
    A.put("vent", im)
    A.put("roller", _roller(260, 250))
    A.put("door_brown", _door(110, 220))
    A.put("door_arch", _door(140, 250, col=(112, 64, 46), arch=True))
    A.put("door_glass", _door(120, 230, col=(60, 62, 66), glass_top=True, rng=rng))
    A.put("garage_red", _roller(240, 230, col=(128, 70, 52)))
    A.put("loggia", _loggia(800, 260, rng))
    # the green panel railing of the loggia (slats)
    im = Image.new("RGBA", (400, 100), GREEN_RAIL + (255,))
    d = ImageDraw.Draw(im)
    for x in range(0, 400, 20):
        d.line([(x, 0), (x, 100)], fill=(30, 50, 44), width=3)
    d.rectangle([0, 0, 399, 8], fill=(36, 58, 52))
    A.put("green_rail", im)
    # the osteria sign: white board, blue thin letters, the OC ring logo
    im = Image.new("RGBA", (900, 150), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (20, 0, 360, 150), "OSTERIA", kit.font(kit.INTER_B, 54), (60, 110, 170), spacing=10)
    d.ellipse([385, 18, 495, 128], outline=(40, 150, 210), width=16)
    d.rectangle([470, 50, 500, 96], fill=(250, 250, 248))
    d.arc([470, 18, 580, 128], 40, 320, fill=(40, 150, 210), width=16)
    kit.ctext(d, (590, 0, 890, 150), "COLOMBA", kit.font(kit.INTER_B, 54), (60, 110, 170), spacing=10)
    d.rectangle([820, 112, 860, 118], fill=(220, 40, 60))
    A.put("sign_oc", im)
    im = Image.new("RGBA", (160, 160), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 159, 159], outline=(60, 60, 60), width=6)
    d.ellipse([22, 22, 82, 82], outline=(40, 150, 210), width=10)
    d.arc([70, 22, 130, 82], 40, 320, fill=(40, 150, 210), width=10)
    kit.ctext(d, (0, 96, 160, 140), "COLOMBA", kit.font(kit.INTER_B, 22), (60, 110, 170))
    A.put("sign_oc_sq", im)
    # striped awning (grey and white) and the plain white terrace awning
    im = Image.new("RGBA", (300, 120), (236, 236, 232, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 300, 40):
        d.rectangle([x, 0, x + 19, 120], fill=(118, 122, 126))
    A.put("awning_grey", im)
    im = Image.new("RGBA", (300, 120), (240, 238, 230, 255))
    ImageDraw.Draw(im).rectangle([0, 100, 300, 120], fill=(200, 196, 186))
    A.put("awning_white", im)
    # the scaffold toe board with the hire firm's name
    im = Image.new("RGBA", (400, 40), SCAFF_YELLOW + (255,))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 0, 400, 40), "Swizz", kit.font(kit.INTER_BL, 30), (200, 40, 40))
    A.put("toe", im)
    # builder's tarp on the fence
    im = Image.new("RGBA", (360, 200), (244, 244, 240, 255))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 40, 360, 120), "SO.GA.COS", kit.font(kit.INTER_BL, 60), (60, 120, 70))
    kit.ctext(d, (0, 120, 360, 160), "Società Generala di Costruzioni", kit.font(kit.INTER_B, 17), (90, 120, 90))
    A.put("tarp", im)
    # site fence mesh (cut-out)
    im = Image.new("RGBA", (350, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in range(0, 350, 12):
        d.line([(x, 0), (x, 200)], fill=(170, 174, 176, 255), width=2)
    for y in range(0, 200, 28):
        d.line([(0, y), (350, y)], fill=(170, 174, 176, 255), width=2)
    d.rectangle([0, 0, 349, 199], outline=(186, 190, 192, 255), width=6)
    A.put("mesh", im)
    A.put("shed", _shed_boards(260, 160, rng))
    # the white sheet on the scaffold's corner
    im = Image.new("RGBA", (100, 400), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 400, 30):
        d.line([(0, y), (100, y + 8)], fill=(222, 222, 218), width=4)
    A.put("sheet", im)
    # ---- banners (100 px/m)
    im = _banner(220, 110, (250, 232, 120), [("La Festa", kit.SERIF, 22, (40, 70, 160), 0.2),
                                             ("dal Pan", kit.SERIF, 22, (40, 70, 160), 0.45),
                                             ("2-3 maggio 2026", kit.INTER_B, 11, (40, 40, 40), 0.85)])
    d = ImageDraw.Draw(im)
    d.ellipse([150, 30, 205, 85], fill=(255, 255, 255), outline=(30, 30, 30), width=3)    # the cartoon cow
    d.ellipse([162, 40, 180, 56], fill=(30, 30, 30))
    d.ellipse([168, 62, 196, 80], fill=(240, 160, 170), outline=(30, 30, 30), width=2)
    d.rectangle([120, 50, 145, 72], fill=(220, 160, 60))                                    # a beer
    A.put("b_pan", im)
    A.put("b_novaggio", _banner(200, 110, (250, 250, 246), [
        ("NOVAGGIO", kit.INTER_B, 16, (200, 30, 40), 0.17), ("FESTA DI PRIMAVERA", kit.INTER_B, 14, (40, 130, 60), 0.42),
        ("26 APRILE 2026", kit.INTER_B, 13, (200, 30, 40), 0.66), ("dalle 10 alle 16", kit.INTER_B, 11, (40, 40, 40), 0.86)],
        border=(220, 220, 214)))
    im = _banner(210, 110, (240, 240, 236), [])
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 210, 24], fill=(236, 120, 150))
    kit.ctext(d, (0, 0, 170, 24), "GREST CASTELROTTO", kit.font(kit.INTER_B, 12), (255, 255, 255))
    kit.ctext(d, (160, 0, 210, 24), "2026", kit.font(kit.INTER_B, 12), (40, 40, 40))
    d.rectangle([4, 28, 60, 106], fill=(60, 180, 190))
    d.rectangle([64, 28, 142, 106], fill=(240, 200, 60))
    d.rectangle([146, 28, 206, 66], fill=(240, 110, 90))
    d.rectangle([146, 70, 206, 106], fill=(70, 170, 160))
    kit.ctext(d, (64, 40, 142, 90), "GIOCHI", kit.font(kit.INTER_B, 14), (120, 60, 20))
    A.put("b_grest", im)
    im = _banner(330, 140, (244, 120, 30), [("PIAZZA", kit.INTER_BL, 22, (40, 30, 30), 0.28),
                                            ("FOOD", kit.INTER_BL, 30, (40, 30, 30), 0.52),
                                            ("09.5 MUSICA DAL VIVO  10.5 DJ SET", kit.INTER_B, 10, (255, 255, 255), 0.8)])
    d = ImageDraw.Draw(im)
    d.rectangle([12, 14, 86, 90], fill=(255, 255, 255))
    kit.ctext(d, (12, 14, 86, 52), "DAL 09.5", kit.font(kit.INTER_B, 13), (220, 30, 40))
    kit.ctext(d, (12, 52, 86, 90), "AL 10.5", kit.font(kit.INTER_B, 13), (220, 30, 40))
    kit.ctext(d, (90, 6, 250, 30), "CASLANO Piazza Lago", kit.font(kit.INTER_B, 11), (40, 30, 30))
    d.rectangle([270, 0, 330, 140], fill=(250, 250, 250))
    kit.ctext(d, (270, 30, 330, 60), "PRO", kit.font(kit.INTER_B, 12), (60, 140, 60))
    kit.ctext(d, (270, 60, 330, 90), "Caslano", kit.font(kit.INTER_B, 11), (60, 140, 60))
    d.polygon([(270, 140), (330, 100), (330, 140)], fill=(90, 170, 220))
    A.put("b_food", im)
    A.put("b_lema", _banner(240, 90, (36, 54, 120), [("MONTE LEMMA", kit.INTER_B, 16, (255, 255, 255), 0.22),
                                                     ("Siamo aperti!", kit.INTER_B, 24, (255, 255, 255), 0.55),
                                                     ("• • • • • • • • •", kit.INTER_B, 10, (220, 220, 230), 0.86)]))
    files = kit.base_files(rng)
    files["earth"] = Image.fromarray(np.clip(np.stack([150 + rng.normal(0, 16, (256, 256))] * 3, -1)
                                             * [1.0, 0.82, 0.62], 0, 255).astype(np.uint8))
    assert min(v0 for (_, v0, _, _) in A.cells.values()) >= 0, "atlas overflow"
    return files, A


def materials(group, rel):
    import bng
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return kit.materials(group, rel) + [
        bng.material(f"mp_{group}_earth", color_map=f"{L}/t_{group}_earth.png", roughness=0.95, vert_color=True,
                     ground_type="DIRT"),
    ]


# ------------------------------------------------------------------ helpers
def rails(m, F, a, b, z, posts=2.0, heights=(1.0, 0.55), col=RAIL_OLD, r=0.024, mat="mp_kit_metal"):
    """A pipe railing in frame coordinates from a to b (u, v), standing on z(u, v): posts and horizontal pipes."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(1, int(round(L / posts)))
    P = [a + (b - a) * i / n for i in range(n + 1)]
    for p in P:
        zz = z(*p)
        m.tube(mat, [F.W(p[0], p[1], zz - 0.1), F.W(p[0], p[1], zz + max(heights) + 0.03)], r * 1.3, col, k=6)
    for h in heights:
        m.tube(mat, [F.W(p[0], p[1], z(*p) + h) for p in P], r, col, k=6)


def scaffold(m, d, F, A, u0, u1, v, z0, z1, facing, lift=2.0, bay=2.5, depth=0.9):
    """Tube-and-board scaffolding along a wall: v = the wall line, the outer standards `depth` further out (facing
    '+v' or '-u'... given as the outward sign s of v or u). Planks at every lift, yellow toe boards, braces."""
    s = 1 if facing in ("+v", "+u") else -1
    along_u = facing in ("+v", "-v")
    n = max(1, int(round((u1 - u0) / bay)))
    us = np.linspace(u0, u1, n + 1)

    def P(u, off, z):
        return F.W(u, v + s * off, z) if along_u else F.W(v + s * off, u, z)

    for u in us:
        for off in (0.25, 0.25 + depth):
            m.tube("mp_kit_metal", [P(u, off, z0 - 0.1), P(u, off, z1 + 1.0)], 0.024, SCAFF, k=5)
    zs = np.arange(z0 + lift, z1 + 0.01, lift)
    for zl in zs:
        for off in (0.25, 0.25 + depth):
            m.tube("mp_kit_metal", [P(us[0], off, zl), P(us[-1], off, zl)], 0.024, SCAFF, k=5)
            m.tube("mp_kit_metal", [P(us[0], off, zl + 1.0), P(us[-1], off, zl + 1.0)], 0.02, SCAFF, k=5)
        for u in us:
            m.tube("mp_kit_metal", [P(u, 0.25, zl), P(u, 0.25 + depth, zl)], 0.02, SCAFF, k=5)
        # the planks (one box per bay) and the toe board with the firm's name
        for k in range(n):
            ua, ub = us[k], us[k + 1]
            if along_u:
                vv = sorted((v + s * 0.3, v + s * (0.2 + depth)))
                m.box("mp_kit_metal", ua, ub, vv[0], vv[1], zl + 0.02, zl + 0.07, (150, 128, 96))
                d.picture("mp_kit_atlas", (ua + ub) / 2, v + s * (0.27 + depth), zl + 0.07, ub - ua, 0.2, facing, A, "toe",
                          off=0.0)
            else:
                vv = sorted((v + s * 0.3, v + s * (0.2 + depth)))
                m.box("mp_kit_metal", vv[0], vv[1], ua, ub, zl + 0.02, zl + 0.07, (150, 128, 96))
                d.picture("mp_kit_atlas", v + s * (0.27 + depth), (ua + ub) / 2, zl + 0.07, ub - ua, 0.2, facing, A, "toe",
                          off=0.0)
    for k in range(n):                              # one brace a bay on the outer face
        m.tube("mp_kit_metal", [P(us[k], 0.25 + depth, z0), P(us[k + 1], 0.25 + depth, min(z1, z0 + (us[k + 1] - us[k])))],
               0.02, SCAFF, k=5)


# ------------------------------------------------------------------ 1a. the white house with the osteria
class Osteria:
    F, L, D = rect_frame((674.0, -1030.6), (661.2, -1042.5), (668.4, -1024.5))
    G0 = 305.7
    FL = (305.7, 308.9, 311.9)
    EAVE, RIDGE = 315.6, 317.9
    AU0, AU1, AV = 0.05, 8.3, 3.9         # the ground-floor block in front (u range, depth)
    ZLO, ZHI = 300.0, 322.0

    def outline(self):
        return shapely.box(-0.9, -self.D - 0.9, self.L + 0.9, self.AV + 1.2)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        rng = np.random.default_rng(1)
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        foot = min(zg(0, 0), zg(L, 0), zg(0, -D), zg(L, -D), zg(0, self.AV), zg(self.AU1, self.AV)) - 0.4
        box = [(0, 0), (0, -D), (L, -D), (L, 0)]
        W = lambda c: tint(c, PLASTER_MEAN)
        m.ring(PLASTER, box, foot, self.EAVE, W(WHITE_P), tile=2.0)
        m.ring(PLASTER, box, foot, self.G0 + 0.35, W((206, 200, 186)), tile=2.0)       # a grey plinth
        m.gable_roof(0, L, -D, 0, self.EAVE, self.RIDGE, TILE, over=0.6, gable_col=WHITE_P)
        # chimney on the back slope, a TV mast
        zc = self.EAVE + (self.RIDGE - self.EAVE) * 0.45
        m.box(PLASTER, L - 3.2, L - 2.6, -D + 1.6, -D + 2.2, zc - 0.6, zc + 1.3, W((220, 216, 208)))
        m.box("mp_kit_stone", L - 3.3, L - 2.5, -D + 1.5, -D + 2.3, zc + 1.3, zc + 1.42, (120, 116, 110))
        m.tube("mp_kit_metal", [F.W(6.0, -D / 2, self.RIDGE - 0.1), F.W(6.0, -D / 2, self.RIDGE + 2.6)], 0.025, (150, 150, 150))
        m.tube("mp_kit_metal", [F.W(5.2, -D / 2, self.RIDGE + 2.2), F.W(6.8, -D / 2, self.RIDGE + 2.2)], 0.012, (150, 150, 150))
        # ---- the yellow ground-floor block in front of the right part
        u0, u1, V = self.AU0, self.AU1, self.AV
        gb = [(u0, 0), (u0, V), (u1, V), (u1, 0)]
        m.ring(PLASTER, [(u0, -0.02), (u1, -0.02), (u1, V), (u0, V)][::-1], foot, self.FL[1] + 0.35, W(YELLOW_GF), tile=2.0)
        m.box(PLASTER, u0 - 0.06, u1 + 0.06, -0.02, V + 0.06, self.FL[1] + 0.2, self.FL[1] + 0.42, W((236, 232, 220)), skip=("-v",))
        m.poly_flat("bld_roof_flat", [(u0, 0), (u1, 0), (u1, V), (u0, V)], self.FL[1] + 0.43, True, tint((170, 166, 158), kit.FLAT_MEAN), tile=4.0)
        for uc in (2.3, 6.1):
            d.picture("mp_kit_atlas", uc, V, self.G0, 2.6, 2.5, "+v", A, "roller")
        d.picture("mp_kit_atlas", u0, 1.9, self.G0, 1.1, 2.2, "-u", A, "door_brown")
        d.picture("mp_kit_atlas", u0, 3.0, self.G0 + 2.3, 0.6, 0.6, "-u", A, "sign_oc_sq", off=0.05)
        # the green railing round the loggia terrace and the sign on it
        zt = self.FL[1] + 0.43
        for (a, b, f) in (((u0, V), (u1, V), "+v"), ((u0, 0.1), (u0, V), "-u"), ((u1, 0.1), (u1, V), "+u")):
            c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            w = math.hypot(b[0] - a[0], b[1] - a[1])
            for ff in (f, {"+v": "-v", "-u": "+u", "+u": "-u"}[f]):
                d.picture("mp_kit_cut", c[0], c[1], zt, w, 1.0, ff, A, "green_rail", off=0.01 if ff == f else -0.01)
        d.picture("mp_kit_atlas", 3.4, V, zt + 0.1, 4.6, 0.77, "+v", A, "sign_oc", off=0.05)
        d.picture("mp_kit_atlas", 0.05, V - 0.1, zt + 0.2, 0.6, 0.6, "-u", A, "sign_oc_sq", off=0.05)
        # the loggia: its glazed back wall, the columns, the second-floor terrace slab with its iron railing
        d.picture("mp_kit_atlas", (u0 + u1) / 2, 0.0, zt, u1 - u0 - 0.6, 2.6, "+v", A, "loggia")
        zs = self.FL[2] + 0.05
        for uc in (0.45, 4.2, 7.9):
            m.box(PLASTER, uc - 0.16, uc + 0.16, V - 0.45, V - 0.13, zt, zs, W((232, 228, 216)))
        m.box(PLASTER, u0, u1, 0.0, V - 0.05, zs, zs + 0.2, W((236, 232, 222)), skip=("-v",))
        for (a, b) in (((u0 + 0.05, V - 0.1), (u1 - 0.05, V - 0.1)), ((u0 + 0.05, 0.05), (u0 + 0.05, V - 0.1)),
                       ((u1 - 0.05, 0.05), (u1 - 0.05, V - 0.1))):
            rails(m, F, a, b, lambda u, v: zs + 0.2, posts=1.2, heights=(1.0, 0.12), col=IRON, r=0.02)
            n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.13))
            for i in range(n + 1):
                p = np.add(a, np.subtract(b, a) * i / n)
                m.tube("mp_kit_metal", [F.W(p[0], p[1], zs + 0.32), F.W(p[0], p[1], zs + 1.2)], 0.008, IRON, k=3)
        # tables and chairs on the terrace
        for uc in (2.0, 3.4, 5.5):
            p = F.W(uc, 1.6, zs + 0.2)
            m.tube("mp_kit_metal", [p, p + [0, 0, 0.72]], 0.03, (90, 90, 88))
            m.blob("mp_kit_metal", p + [0, 0, 0.74], (0.4, 0.4, 0.03), (220, 220, 214), rng, k=5)
        # the white awning over the terrace (rolled out from under the eaves)
        F2 = F
        aw = [F2.W(u0 + 0.6, 0.0, self.EAVE - 0.55), F2.W(u1 - 0.4, 0.0, self.EAVE - 0.55),
              F2.W(u1 - 0.4, 2.4, self.EAVE - 1.15), F2.W(u0 + 0.6, 2.4, self.EAVE - 1.15)]
        uvs = A.uv("awning_white")
        for tri, uu in (((0, 1, 2), (0, 1, 2)), ((0, 2, 3), (0, 2, 3))):
            for sgn in (1, -1):
                self.d.tri("mp_kit_cloth", [aw[i] for i in tri], (0, 0, sgn), [uvs[i] for i in uu], (255, 255, 255))
        m.box("mp_kit_metal", u0 + 0.6, u1 - 0.4, -0.02, 0.18, self.EAVE - 0.62, self.EAVE - 0.45, (226, 226, 222))
        # ---- the front: right part over the loggia, left part plain
        for uc in (1.6, 4.2, 6.8):
            d.picture("mp_kit_cut", uc, 0.0, zs + 0.2, 2.0, 2.2, "+v", A, "w_brown_door")
        for uc in (2.4, 6.0):
            d.picture("mp_kit_atlas", uc, 0.0, self.EAVE - 1.25, 0.8, 0.6, "+v", A, "w_attic")
        d.picture("mp_kit_atlas", 5.2, 0.05, self.FL[2] + 1.95, 0.3, 0.3, "+v", A, "sign_oc_sq", off=0.02, col=(200, 190, 150))
        m.blob("mp_kit_metal", F.W(7.6, 0.35, self.FL[2] + 2.3), (0.32, 0.06, 0.32), (226, 226, 226), rng, k=5)   # dish
        for uc in (10.9, 14.1):
            for fl in self.FL[1:]:
                d.picture("mp_kit_cut", uc, 0.0, fl + 0.85, 2.0, 1.4, "+v", A, "w_brown")
            d.picture("mp_kit_atlas", uc, 0.0, self.EAVE - 1.25, 0.8, 0.6, "+v", A, "w_attic")
        d.picture("mp_kit_atlas", 10.2, 0.0, self.G0, 1.1, 2.2, "+v", A, "door_brown")
        d.picture("mp_kit_cut", 12.6, 0.0, self.G0 + 0.85, 2.0, 1.4, "+v", A, "w_brown")
        # the grey striped awning over the ground floor on the left
        aw = [F.W(9.4, 0.0, self.G0 + 2.75), F.W(13.8, 0.0, self.G0 + 2.75), F.W(13.8, 1.5, self.G0 + 2.2), F.W(9.4, 1.5, self.G0 + 2.2)]
        uvs = A.uv("awning_grey")
        for tri in ((0, 1, 2), (0, 2, 3)):
            for sgn in (1, -1):
                self.d.tri("mp_kit_cloth", [aw[i] for i in tri], (0, 0, sgn), [uvs[i] for i in tri], (255, 255, 255))
        for uc in (9.45, 13.75):
            m.tube("mp_kit_metal", [F.W(uc, 0.0, self.G0 + 2.75), F.W(uc, 1.5, self.G0 + 2.2)], 0.02, (120, 120, 120), k=4)
        # a drain pipe at the right corner
        m.tube("mp_kit_metal", [F.W(0.15, 0.1, foot + 0.3), F.W(0.15, 0.1, self.EAVE - 0.1)], 0.05, (150, 150, 146), k=6)
        # ---- the sides and the back: windows with brown shutters
        for fl in self.FL:
            for vv in (-2.0, -5.2):
                if fl + 0.85 > zg(L, vv) + 0.4:
                    d.picture("mp_kit_cut", L, vv, fl + 0.85, 2.0, 1.4, "+u", A, "w_brown")
                if fl > self.G0 and fl + 0.85 > zg(0, vv) + 0.4:
                    d.picture("mp_kit_cut", 0.0, vv, fl + 0.85, 2.0, 1.4, "-u", A, "w_brown")
            for uc in (2.5, 6.5, 10.5, 14.0):
                if fl + 0.85 > zg(uc, -D) + 0.4:
                    d.picture("mp_kit_cut", uc, -D, fl + 0.85, 2.0, 1.4, "-v", A, "w_brown")


# ------------------------------------------------------------------ 1b. the red house behind it
class RedHouse:
    F, L, D = rect_frame((674.1, -1012.7), (670.4, -1028.0), (666.8, -1010.9))
    G0 = 306.2
    FL = (306.2, 309.4, 312.4)
    EAVE, RIDGE = 315.7, 317.5
    ZLO, ZHI = 300.0, 322.0

    def outline(self):
        return shapely.box(-0.9, -self.D - 0.9, self.L + 0.9, 0.9)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        foot = min(zg(0, 0), zg(L, 0), zg(0, -D), zg(L, -D)) - 0.4
        box = [(0, 0), (0, -D), (L, -D), (L, 0)]
        m.ring(PLASTER, box, foot, self.EAVE, tint(RED_P, PLASTER_MEAN), tile=2.0)
        m.ring(PLASTER, box, foot, self.G0 + 0.3, tint((120, 60, 50), PLASTER_MEAN), tile=2.0)
        m.gable_roof(0, L, -D, 0, self.EAVE, self.RIDGE, (96, 88, 84), over=0.5, gable_col=RED_P)
        for uc in (3.0, L - 3.5):
            zc = self.EAVE + (self.RIDGE - self.EAVE) * 0.6
            m.box(PLASTER, uc - 0.3, uc + 0.3, -D * 0.38 - 0.3, -D * 0.38 + 0.3, zc - 0.6, zc + 1.4, tint((150, 70, 56), PLASTER_MEAN))
            m.tube("mp_kit_metal", [F.W(uc, -D * 0.38, zc + 1.4), F.W(uc, -D * 0.38, zc + 1.9)], 0.08, (90, 90, 90), k=6)
        # the front (east, on the road) and the south end (seen from the road below)
        cols = (2.4, 5.6, 8.8, 12.0)
        for i, uc in enumerate(cols):
            for fl in self.FL[1:]:
                d.picture("mp_kit_cut", uc, 0.0, fl + 0.85, 1.8, 1.4, "+v", A, "w_red" if (i + int(fl)) % 3 else "w_red_open")
            d.picture("mp_kit_cut", uc, 0.0, self.EAVE - 0.95, 0.7, 0.5, "+v", A, "vent")
        d.picture("mp_kit_atlas", 3.0, 0.0, self.G0, 1.4, 2.5, "+v", A, "door_arch")
        d.picture("mp_kit_atlas", 6.6, 0.0, self.G0, 2.4, 2.3, "+v", A, "garage_red")
        d.picture("mp_kit_cut", 10.4, 0.0, self.G0 + 0.9, 1.8, 1.4, "+v", A, "w_red")
        for vv in (-1.9, -D + 1.9):
            for fl in self.FL:
                if fl + 0.85 > zg(L, vv) + 0.4:
                    d.picture("mp_kit_cut", L, vv, fl + 0.85, 1.8, 1.4, "+u", A, "w_red")
                if fl + 0.85 > zg(0, vv) + 0.4:
                    d.picture("mp_kit_cut", 0.0, vv, fl + 0.85, 1.8, 1.4, "-u", A, "w_red")
            d.picture("mp_kit_cut", L, vv, self.EAVE - 0.95, 0.7, 0.5, "+u", A, "vent")
        for uc in cols:
            for fl in self.FL[1:]:
                d.picture("mp_kit_cut", uc, -D, fl + 0.85, 1.8, 1.4, "-v", A, "w_red")
        # the low lean-to by the door (photo: a small roof on posts at the south end)
        zr = self.G0 + 2.6
        m.box("mp_kit_metal", L - 0.2, L + 2.2, -D + 0.6, -1.2, zr, zr + 0.12, (90, 70, 56))
        for vv in (-D + 0.8, -1.4):
            m.tube("mp_kit_metal", [F.W(L + 2.0, vv, zg(L + 2.0, vv) - 0.1), F.W(L + 2.0, vv, zr)], 0.05, (80, 64, 50), k=6)


# ------------------------------------------------------------------ 1c. the house in scaffolding and its site
class Cantiere:
    F, L, D = rect_frame((687.4, -1038.8), (683.8, -1018.1), (695.0, -1037.5))
    G0 = 302.9
    FL = (302.9, 305.8)
    EAVE, RIDGE = 308.7, 311.6
    ZLO, ZHI = 298.0, 316.0

    def outline(self):
        return shapely.box(-0.9, -self.D - 0.9, self.L + 0.9, 0.9)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        rng = np.random.default_rng(3)
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        foot = min(zg(0, 0), zg(L, 0), zg(0, -D), zg(L, -D)) - 0.4
        box = [(0, 0), (0, -D), (L, -D), (L, 0)]
        m.ring(PLASTER, box, foot, self.EAVE, tint((242, 242, 238), PLASTER_MEAN), tile=2.0)
        m.ring(PLASTER, box, foot, self.G0 + 0.25, tint((150, 150, 146), PLASTER_MEAN), tile=2.0)
        m.gable_roof(0, L, -D, 0, self.EAVE, self.RIDGE, (120, 112, 106), over=0.6, gable_col=(242, 242, 238))
        # wooden rafters under the eaves of the gable (new roof): the barge boards
        for s in (0, 1):
            vv0, vv1 = -D - 0.6, 0.6
            vm = -D / 2
            for u in (-0.6, L + 0.6):
                a, b = F.W(u, vv0 if s == 0 else vv1, self.EAVE - 0.05), F.W(u, vm, self.RIDGE)
                m.tube("mp_kit_metal", [a, b], 0.09, (236, 232, 222), k=4)
        # windows: big dark ones on the south gable, a row on the road front
        d.picture("mp_kit_atlas", 0.0, -D / 2, self.FL[1] + 0.5, 1.2, 1.5, "-u", A, "w_new")
        d.picture("mp_kit_atlas", 0.0, -D / 2 - 1.6, self.G0, 1.2, 2.3, "-u", A, "door_glass")
        d.picture("mp_kit_atlas", 0.0, -D / 2 + 1.6, self.G0 + 0.8, 1.2, 1.5, "-u", A, "w_new")
        for uc in (3.0, 7.0, 11.0, 15.0):
            if uc < L - 1:
                for fl in self.FL:
                    d.picture("mp_kit_atlas", uc, 0.0, fl + 0.8, 1.2, 1.5, "+v", A, "w_new")
                d.picture("mp_kit_atlas", uc, -D, self.FL[1] + 0.8, 1.2, 1.5, "-v", A, "w_new")
        # scaffolding on the south gable and on the road front's south half
        scaffold(m, d, F, A, -D - 0.4, 0.4, 0.0, self.G0, self.EAVE + 0.8, "-u")
        scaffold(m, d, F, A, 0.6, 8.6, 0.0, self.G0, self.EAVE - 0.6, "+v")
        # the white sheet hanging from the corner of the scaffold
        P = [F.W(-1.2, 1.25, self.EAVE + 0.7), F.W(-1.2, 1.25, self.G0 + 0.5), F.W(-0.2, 1.6, self.G0 + 0.3)]
        uvs = A.uv("sheet")
        for sgn in (1, -1):
            d.tri("mp_kit_cloth", P, (sgn, 0, 0), [uvs[3], uvs[0], uvs[1]], (255, 255, 255))
        # the building site south of the house: bare earth, mesh fence panels on feet, the builder's tarp, cones
        # (photo 4: the tarp under the gable, the fence panels on to the east, the bare yard east of the house)
        site = shapely.Polygon([(-2.4, -1.0), (-2.4, -16.0), (8.0, -16.0), (8.0, -D - 0.8), (-1.0, -D - 0.8), (-1.0, -1.0)])
        self.earth(site, g, rng)
        fence = [(-2.6, -1.0), (-2.8, -4.5), (-3.0, -8.0), (-3.2, -11.5), (-3.4, -15.0)]
        for k in range(len(fence) - 1):
            a, b = np.array(fence[k]), np.array(fence[k + 1])
            c = (a + b) / 2
            Fp = Frame(F.W(a[0], a[1], 0)[:2], F.W(b[0], b[1], 0)[:2])
            w = float(np.linalg.norm(b - a))
            z = min(zg(*a), zg(*b))
            cell = "tarp" if k == 0 else "mesh"
            Fp_m = kit.Mesh(Fp)
            for e in (0.0, w):
                Fp_m.box("mp_kit_stone", e - 0.3, e + 0.3, -0.12, 0.12, z - 0.05, z + 0.12, (200, 60, 50))
                Fp_m.tube("mp_kit_metal", [Fp.W(e, 0.0, z + 0.12), Fp.W(e, 0.0, z + 2.12)], 0.022, (180, 184, 186), k=5)
            Fp_m.tube("mp_kit_metal", [Fp.W(0, 0, z + 2.12), Fp.W(w, 0, z + 2.12)], 0.022, (180, 184, 186), k=5)
            self._merge(m, Fp_m)
            if cell == "mesh":
                Fd = kit.Mesh(Fp)
                for f in ("+v", "-v"):
                    Fd.picture("mp_kit_cut", w / 2, 0.0, z + 0.12, w, 2.0, f, A, "mesh", off=0.005 if f == "+v" else -0.005)
                self._merge(d, Fd)
            else:
                Fd = kit.Mesh(Fp)
                for f in ("+v", "-v"):
                    Fd.picture("mp_kit_cloth", w / 2, 0.0, z + 0.12, w, 2.0, f, A, "tarp", off=0.01 if f == "+v" else -0.01)
                self._merge(d, Fd)
        # a dark green panel beside the tarp, cones, a ladder lying on the earth
        for (u, v) in ((-4.0, -2.0), (-3.8, -13.0), (-4.2, -14.2)):
            z = zg(u, v)
            m.tube("mp_kit_metal", [F.W(u, v, z), F.W(u, v, z + 0.5)], 0.11, (236, 90, 40), k=8)
            m.box("mp_kit_metal", u - 0.18, u + 0.18, v - 0.18, v + 0.18, z, z + 0.04, (40, 40, 40))
            m.tube("mp_kit_metal", [F.W(u, v, z + 0.22), F.W(u, v, z + 0.34)], 0.1, (240, 240, 240), k=8)
        for s in (-0.25, 0.25):
            a = F.W(2.0, -9.0 + s, zg(2.0, -9.0) + 0.1)
            b = F.W(5.5, -9.5 + s, zg(5.5, -9.5) + 0.1)
            m.tube("mp_kit_metal", [a, b], 0.03, (170, 172, 176), k=4)
        # the wisteria in front of the scaffold (a big lilac-green mound)
        for (u, v, r, h) in ((-1.2, -5.0, 2.0, 3.6), (0.9, -7.6, 1.8, 3.0), (-1.6, -7.8, 1.4, 2.2)):
            x, y = F.W(u, v, 0)[:2]
            z = g(x, y)
            m.blob("mp_kit_leaf", (x, y, z + h * 0.55), (r, r * 0.9, h * 0.6), (84, 112, 62), rng)
            m.tube("mp_kit_bark", [(x, y, z - 0.2), (x, y, z + h * 0.5)], 0.08, (90, 76, 60), k=5)

    def earth(self, poly, g, rng):
        """Bare earth over the terrain inside a frame polygon (a grid of 1 m, 4 cm over the ground)."""
        F, m = self.F, self.m
        u0, v0, u1, v1 = poly.bounds
        us = np.arange(u0, u1 + 0.01, 1.0)
        vs = np.arange(v0, v1 + 0.01, 1.0)
        Z = np.array([[g(*F.W(u, v, 0)[:2]) + 0.05 for u in us] for v in vs])
        col = (150, 118, 86)
        for i in range(len(vs) - 1):
            for j in range(len(us) - 1):
                c = shapely.Point((us[j] + us[j + 1]) / 2, (vs[i] + vs[i + 1]) / 2)
                if not poly.contains(c):
                    continue
                P = [F.W(us[j], vs[i], Z[i, j]), F.W(us[j + 1], vs[i], Z[i, j + 1]),
                     F.W(us[j + 1], vs[i + 1], Z[i + 1, j + 1]), F.W(us[j], vs[i + 1], Z[i + 1, j])]
                uv = [(P[k][0] / 3, P[k][1] / 3) for k in range(4)]
                sh = 0.9 + 0.2 * rng.random()
                cc = tuple(int(c * sh) for c in col)
                m.tri("mp_kit_earth", [P[0], P[1], P[2]], (0, 0, 1), [uv[0], uv[1], uv[2]], cc)
                m.tri("mp_kit_earth", [P[0], P[2], P[3]], (0, 0, 1), [uv[0], uv[2], uv[3]], cc)

    @staticmethod
    def _merge(dst, src):
        for mat, Lp in src.parts.items():
            D = dst.parts.setdefault(mat, ([], [], [], []))
            for k in range(4):
                D[k].extend(Lp[k])


# ------------------------------------------------------------------ 1d. the old railing and the hedge on the left pavement
# the middle of the Cantonale, 28-94 m from its first junction, every 3 m. Not read from the level: ai_graph cuts the AI road in
# pieces of a few metres whose names depend on the build (a Ticino zone's was 5 m long: rails of no length, vertices NaN)
AXIS = np.array([(726.86, -1078.85), (724.56, -1076.93), (722.22, -1075.04), (719.88, -1073.17), (717.51, -1071.33), (715.11, -1069.53),
                 (712.70, -1067.75), (710.26, -1066.00), (707.81, -1064.26), (705.34, -1062.57), (702.84, -1060.90), (700.33, -1059.26),
                 (697.85, -1057.57), (695.63, -1055.65), (694.24, -1052.99), (692.67, -1050.45), (690.82, -1048.09), (688.78, -1045.89),
                 (686.74, -1043.70), (684.98, -1041.27), (683.45, -1038.71), (682.21, -1035.98), (681.77, -1033.05)])
AXIS_S = 28.0 + 3.0 * np.arange(len(AXIS))


class Strada:
    """The roadside of photo 4: the old pipe railing on the outer edge of the left pavement (4.9 m left of the AI
    road's middle, s 30-82 m) and the box hedge behind it (s 66-88)."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = 0.0, 0.0
    ROOT = None

    def outline(self):
        return shapely.box(-1e-3, -1e-3, 1e-3, 1e-3)

    def build(self, A, g):
        m = self.m
        N, s = AXIS, AXIS_S

        def side(si, off):
            x, y = np.interp(si, s, N[:, 0]), np.interp(si, s, N[:, 1])
            x2, y2 = np.interp(si + 1, s, N[:, 0]), np.interp(si + 1, s, N[:, 1])
            h = math.atan2(y2 - y, x2 - x)
            return np.array([x - off * math.sin(h), y + off * math.cos(h)])

        ss = np.arange(30.0, 82.01, 2.0)
        pts = [side(q, 4.85) for q in ss]
        for p in pts:
            z = g(*p)
            m.tube("mp_kit_metal", [(p[0], p[1], z - 0.1), (p[0], p[1], z + 1.03)], 0.03, RAIL_OLD, k=6)
        for h in (1.0, 0.58):
            m.tube("mp_kit_metal", [(p[0], p[1], g(*p) + h) for p in pts], 0.024, RAIL_OLD, k=6)
        rng = np.random.default_rng(5)
        hs = np.arange(66.0, 88.01, 1.0)
        for a, b in zip(hs[:-1], hs[1:]):
            pa, pb = side(a, 5.75), side(b, 5.75)
            Fh = Frame(pa, pb)
            hm = kit.Mesh(Fh)
            z = min(g(*pa), g(*pb)) - 0.1
            hm.box("mp_kit_leaf", 0.0, 1.0 + 0.02, -0.5, 0.5, z, z + 1.7 + 0.08 * rng.random(), HEDGE)
            Cantiere._merge(m, hm)


# ------------------------------------------------------------------ 2. the first hairpin: banners and the Monte Lema sign
GUARD = "italy_guardrails_basic"


def _rail(root, x0, y0, x1, y1):
    """The guard rail modules of the outer edge of the first hairpin, in order along the rail."""
    P = []
    for l in open(os.path.join(root, "levels", LEVEL_NAME, "forest", GUARD + ".forest4.json")):
        if l.strip():
            o = json.loads(l)
            q = o["pos"]
            if x0 < q[0] < x1 and y0 < q[1] < y1:
                P.append(q)
    return P


class Tornante1:
    """Banners on the outer guard rail of the first hairpin (centre about 633, -936) and the Monte Lema sign with the
    board shed on the bank beyond it."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = 0.0, 0.0
    C = np.array([634.0, -936.0])
    BANNERS = (("b_pan", 1.0, 2.2, 1.1), ("b_novaggio", 4.2, 2.0, 1.1), ("b_grest", 6.6, 2.1, 1.1), ("b_food", 17.6, 3.3, 1.4))

    def outline(self):
        return shapely.box(-1e-3, -1e-3, 1e-3, 1e-3)

    def build(self, A, g):
        m, d = self.m, self.d
        rng = np.random.default_rng(7)
        P = np.array(_rail(Strada.ROOT, 618.0, -950.0, 650.0, -918.0), float).reshape(-1, 3)
        # order along the arc: by the angle round the hairpin's centre, from the west end (lamp post) clockwise
        P = P[np.hypot(P[:, 0] - self.C[0], P[:, 1] - self.C[1]) > 11.0]      # the outer rail, not the inner one
        ang = np.arctan2(P[:, 1] - self.C[1], P[:, 0] - self.C[0])
        P = P[np.argsort(-ang)]                     # from the west end (the lamp) round the north to the east
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))] if len(P) else np.zeros(1)
        if seg[-1] < 20.0:
            print("colomba: the outer rail of the first hairpin is %.0f m long, banners without a rail are left out" % seg[-1], flush=True)
        for cell, sc, w, h in self.BANNERS:
            if sc + w / 2 > seg[-1]:
                continue
            a = np.array([np.interp(sc - w / 2, seg, P[:, k]) for k in range(3)])
            b = np.array([np.interp(sc + w / 2, seg, P[:, k]) for k in range(3)])
            t = (b - a)[:2] / np.linalg.norm((b - a)[:2])
            n = np.array([-t[1], t[0]])
            mid = (a + b)[:2] / 2
            if np.dot(self.C - mid, n) < 0:            # face the road (the hairpin's inside)
                a, b = b, a
                t, n = -t, -n
            off = 0.28
            Fb = Frame(a[:2] + n * off, b[:2] + n * off)
            bm = kit.Mesh(Fb)
            z0 = min(a[2], b[2]) + 0.12
            bm.picture("mp_kit_cloth", w / 2, 0.0, z0, w, h, "+v", A, cell, off=0.0)
            Cantiere._merge(d, bm)
            for e in (0.05, w - 0.05):                 # the cords at the top corners
                q = Fb.W(e, 0.0, z0 + h - 0.05)
                m.tube("mp_kit_metal", [q, q + np.r_[-n * off, 0.1]], 0.008, (230, 230, 230), k=3)
        # the Monte Lema banner on two posts on the bank, facing the riders coming up (south-east)
        c = np.array([615.6, -929.6])
        face = np.array([0.78, -0.62])
        face /= np.linalg.norm(face)
        t = np.array([face[1], -face[0]])
        Fs = Frame(c - t * 1.2, c + t * 1.2)          # v (left of t) = face
        if np.dot(Fs.N, face) < 0:
            Fs = Frame(c + t * 1.2, c - t * 1.2)
        sm = kit.Mesh(Fs)
        z = min(g(*Fs.W(0, 0, 0)[:2]), g(*Fs.W(2.4, 0, 0)[:2]))
        for e in (0.0, 2.4):
            sm.tube("mp_kit_bark", [Fs.W(e, -0.05, z - 0.2), Fs.W(e, -0.05, z + 1.55)], 0.05, (110, 90, 66), k=6)
        sm.picture("mp_kit_cloth", 1.2, 0.0, z + 0.5, 2.4, 0.9, "+v", A, "b_lema", off=0.0)
        Cantiere._merge(d, sm)
        # the board shed beside it (2.6 x 1.0 x 1.7 on four legs)
        c2 = c + t * 3.4 * (1 if np.dot(Fs.T, t) > 0 else -1) - face * 0.3
        Fh = Frame(c2 - Fs.T * 1.3, c2 + Fs.T * 1.3)
        hm = kit.Mesh(Fh)
        zh = min(g(*Fh.W(0, 0, 0)[:2]), g(*Fh.W(2.6, 0, 0)[:2]), g(*Fh.W(0, -1.0, 0)[:2]))
        hm.box("mp_kit_bark", 0.0, 2.6, -1.0, 0.0, zh + 0.3, zh + 2.0, (126, 112, 96))
        hm.box("mp_kit_bark", -0.1, 2.7, -1.15, 0.2, zh + 2.0, zh + 2.1, (100, 88, 76))
        for (u, v) in ((0.05, -0.05), (2.55, -0.05), (0.05, -0.95), (2.55, -0.95)):
            hm.box("mp_kit_bark", u - 0.05, u + 0.05, v - 0.05, v + 0.05, zh - 0.2, zh + 0.32, (90, 76, 60))
        dm = kit.Mesh(Fh)
        dm.picture("mp_kit_atlas", 1.3, 0.0, zh + 0.32, 2.6, 1.66, "+v", A, "shed", off=0.01)
        Cantiere._merge(m, hm)
        Cantiere._merge(d, dm)


# ------------------------------------------------------------------ 3. the yellow house at the second hairpin
class CasaGialla:
    F, L, D = rect_frame((620.4, -1095.9), (628.2, -1106.8), (608.7, -1104.3))
    G0 = 329.7
    FL = (329.7, 332.4)
    EAVE, RIDGE = 335.2, 338.2
    ZLO, ZHI = 324.0, 344.0

    def outline(self):
        return shapely.box(-0.9, -self.D - 0.9, self.L + 0.9, 0.9)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        rng = np.random.default_rng(11)
        zg = lambda u, v: g(*F.W(u, v, 0)[:2])
        foot = min(zg(0, 0), zg(L, 0), zg(0, -D), zg(L, -D)) - 0.5
        box = [(0, 0), (0, -D), (L, -D), (L, 0)]
        m.ring(PLASTER, box, foot, self.EAVE, tint(YELLOW_H, PLASTER_MEAN), tile=2.0)
        m.ring(PLASTER, box, foot, self.G0 + 0.3, tint((200, 196, 184), PLASTER_MEAN), tile=2.0)
        m.hip_roof(-0.7, L + 0.7, -D - 0.7, 0.7, self.EAVE, self.RIDGE, tint((110, 76, 60), TEGOLE_MEAN),
                   fascia_col=(120, 84, 62), soffit_col=(236, 232, 214))
        for side, f, us in ((0.0, "+v", (1.6, 4.2, 7.4, 10.4)), (-D, "-v", (2.0, 6.0, 10.0))):
            for uc in us:
                for fl in self.FL:
                    if fl + 0.9 > zg(uc, side) + 0.4:
                        d.picture("mp_kit_atlas", uc, side, fl + 0.9, 1.1, 1.3, f, A, "w_white")
        for side, f in ((0.0, "-u"), (L, "+u")):
            for vv in (-2.2, -6.6, -11.0):
                for fl in self.FL:
                    if fl + 0.9 > zg(side, vv) + 0.4:
                        d.picture("mp_kit_atlas", side, vv, fl + 0.9, 1.6 if fl == self.FL[1] else 1.1, 1.3, f, A,
                                  "w_white_wide" if fl == self.FL[1] else "w_white")
        # the glass door and the garage on the ground floor of the front
        d.picture("mp_kit_atlas", 5.8, 0.0, self.G0, 1.2, 2.3, "+v", A, "door_glass")
        # the balcony on the upper floor at the south-east end
        zb = self.FL[1] - 0.05
        m.box(PLASTER, L - 3.4, L, 0.0, 1.3, zb - 0.18, zb, tint((236, 232, 220), PLASTER_MEAN))
        rails(m, F, (L - 3.3, 1.22), (L - 0.1, 1.22), lambda u, v: zb, posts=0.8, heights=(1.0, 0.1), col=IRON, r=0.018)
        for i in range(25):
            u = L - 3.3 + 3.2 * i / 24
            m.tube("mp_kit_metal", [F.W(u, 1.22, zb), F.W(u, 1.22, zb + 1.0)], 0.008, IRON, k=3)
        d.picture("mp_kit_atlas", L - 1.7, 0.0, zb, 1.2, 2.2, "+v", A, "door_glass")
        # a drain pipe, the palm at the south-east corner, the dark hedge on the north-west of the front
        m.tube("mp_kit_metal", [F.W(L - 3.6, 0.08, foot + 0.4), F.W(L - 3.6, 0.08, self.EAVE)], 0.05, (130, 100, 70), k=6)
        x, y = F.W(L + 2.2, 1.8, 0)[:2]
        z = g(x, y)
        m.tube("mp_kit_bark", [(x, y, z - 0.2), (x + 0.15, y, z + 2.2), (x + 0.1, y + 0.1, z + 4.2)], 0.17, (110, 92, 70), k=7)
        for k in range(9):                      # the fronds
            a = 2 * math.pi * k / 9
            tip = np.array([x + 0.1 + 1.7 * math.cos(a), y + 0.1 + 1.7 * math.sin(a), z + 3.7])
            m.blob("mp_kit_leaf", (tip + [x + 0.1, y + 0.1, z + 4.3]) / 2, (0.95, 0.95, 0.18), (70, 104, 52), rng, k=4)
        # the clipped hedge along the road north-west of the front (photo 6), a leafy tree beside the palm
        for k in range(6):
            Fh = Frame(F.W(-1.0 - k, 2.4, 0)[:2], F.W(-2.0 - k, 2.4, 0)[:2])
            hm = kit.Mesh(Fh)
            z = min(g(*Fh.W(0, 0, 0)[:2]), g(*Fh.W(1, 0, 0)[:2])) - 0.1
            hm.box("mp_kit_leaf", 0.0, 1.02, -0.5, 0.5, z, z + 1.9, (60, 96, 48))
            Cantiere._merge(m, hm)
        m.tree(L + 4.5, -3.0, zg(L + 4.5, -3.0), rng, h=6.0, r=2.4, col=(70, 104, 52))


BUILDINGS = (Osteria, RedHouse, Cantiere, Strada, Tornante1, CasaGialla)


def colomba_tornanti_step(root, report=None):
    Strada.ROOT = root
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, mats=materials, near=70.0)
