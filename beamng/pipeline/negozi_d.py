"""The shops of group D (2026-12-20, michi: "anche tutti i negozi"): Bioggio, Manno, Gravesano, Cademario and Alto
Malcantone, by hand. Every company name is a parody (michi 2026-12-18), the same ones as shopfronts.BRANDS where the
brand is there (LA PASTA, LIDAL, BRICKO); every plant and common object is the game's own (michi 2026-12-20: "usa pf
vegetali di BeamNG, non costruirli da 0"): Italy's clutter and planters as TSStatics, Italy's / ECA's bushes as forest
items; nothing of that kind is drawn here.

Two kinds of work:
- a whole building rebuilt where the shop is the building (La Pasta of Bioggio, the Schlupp / tool hire hall of Manno,
  LIDAL and the supermarket of Gravesano, the Dorfladin of Cademario, the MOFF bakery at Mugena): the old pieces are
  cut and a new solid + decor pair takes their place;
- a shop front laid on the facade of a bigger building the level already has right (the butcher of Bioggio in its
  row, Panetteria Creali under an office block, Tromeca Sport, BRICKO's hall, Motomex's showroom): the building stays,
  the automatic shop front of shopfronts.py is cut and a hand-made front stands 0.15 m proud of the wall.

Sources: the level's swissBUILDINGS3D walls and roofs (probed on the v3.1.2 level: facade lines to the dm, eaves and
ridges), the SWISSIMAGE crops and the Mapillary photos of the draft release foto-negozi-d (CC BY-SA 4.0, modelling only:
Bioggio 2016/2021 from the Via Cantonale, Schlup from the Manno Cantonale 2021, the MOFF bakery 2021); Brico, Lidl, the
Gravesano supermarket and the Dorfladen have no open photo: their fronts are reconstructions from the ortho.

Each site is its own shape group (one shape pair a village, not one shape across 4 km). A finishing step (after
pura_arrivo, before vanilla_plants and opacity_maps); alone: python build_level.py --finish negozi_d. Not idempotent:
a group whose shape is in the level is left alone.
"""
import json, math, os
import numpy as np
import shapely
from PIL import Image, ImageDraw
import bng
from area import here
import case_kit as kit
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN, ROOF, TEGOLE_MEAN
from config import LEVEL_NAME

WHITE = (238, 238, 234)
GREY = (200, 202, 204)
DARK = (58, 60, 64)
METAL = (176, 178, 180)
GRAVEL = (150, 148, 142)
STONE = (150, 146, 138)
IT = "/levels/italy/art/shapes/buildings/"
IM = "/levels/italy/art/shapes/misc/"
PROPS = {   # the game's models (street_life.MODELS: their front is their local -y)
    "bin": IT + "italy_clutter_metal_bin.DAE",
    "sorting_bin": IT + "italy_clutter_sorting_bin.DAE",
    "bench": IT + "italy_clutter_pwood_bench.DAE",
    "post_box": IT + "italy_clutter_mailboxstand.DAE",
    "table": IT + "italy_clutter_round_mtable.DAE",
    "chair": IT + "italy_clutter_metal_chair.DAE",
    "umbrella": IT + "italy_clutter_bar_umbrella.DAE",
    "planter": IT + "italy_city_tree_pot_wplant.dae",
    "planter_round": IM + "italy_planter_round_1.dae",
    "planter_square": IM + "italy_planter_square_2.dae",
    "pallet": IT + "italy_clutter_pallet.DAE",
    "drum": IT + "italy_clutter_metal_drum.DAE",
    "dumpster": IT + "italy_clutter_dumpster.DAE",
}
ITT = "/levels/italy/art/shapes/trees/trees_italy/"
PLANTS = {  # forest items (vanilla_plants.write_items): model, height of the model
    "bush_s": (ITT + "generibush_small.dae", 1.41),
    "bush_l": (ITT + "fluffy_bush.dae", 2.41),
    "palm": (ITT + "fanpalm_short.dae", 10.61),
    "cypress": (ITT + "cypress_tree.dae", 7.18),
    "hedge": (ITT + "cypress_hedge_3m.dae", 1.69),
}


def P(c):
    return tint(c, PLASTER_MEAN)


# ------------------------------------------------------------------ pictures
def _inside(goods):
    """Shelves behind a shop window, coloured after the shop."""
    def draw(d, size, rng):
        w, h = size
        d.rectangle([0, 0, w, int(h * 0.16)], fill=(214, 212, 204))
        for x in range(8, w, 40):
            d.rectangle([x, int(h * 0.08), x + 22, int(h * 0.11)], fill=(250, 250, 240))
        for r in range(3):
            y = int(h * (0.42 + 0.17 * r))
            d.rectangle([0, y, w, y + 4], fill=(170, 170, 166))
            for i in range(w // 9):
                x = int(rng.integers(0, w))
                c = goods[int(rng.integers(0, len(goods)))]
                c = tuple(int(np.clip(v + rng.integers(-25, 25), 0, 255)) for v in c)
                d.rectangle([x, y - int(rng.integers(10, 22)), x + int(rng.integers(5, 12)), y], fill=c)
    return draw


def _counter(top, front):
    """A shop counter seen through the window (butcher, bakery): a glass case on a coloured front."""
    def draw(d, size, rng):
        w, h = size
        d.rectangle([0, 0, w, int(h * 0.16)], fill=(220, 218, 210))
        d.rectangle([0, int(h * 0.62), w, h], fill=front)
        d.rectangle([0, int(h * 0.55), w, int(h * 0.62)], fill=(230, 232, 234))
        for i in range(w // 14):
            x = int(rng.integers(0, w))
            c = tuple(int(np.clip(v + rng.integers(-30, 30), 0, 255)) for v in top)
            d.ellipse([x, int(h * 0.5), x + int(rng.integers(10, 22)), int(h * 0.56)], fill=c)
        for r in range(2):
            y = int(h * (0.24 + 0.12 * r))
            d.rectangle([0, y, w, y + 3], fill=(160, 150, 140))
    return draw


def _fit(d, text, fnt, size, width, spacing=0):
    """The font of `fnt` at `size` px or smaller so that the text fits `width` px (text off a cell's edge is cut)."""
    while size > 12:
        f = kit.font(fnt, size)
        if d.textlength(text, font=f) + spacing * max(len(text) - 1, 0) <= width:
            return f
        size = int(size * 0.92)
    return kit.font(fnt, size)


def _sign(text, w, h, bg, fg, size, fnt=kit.INTER_B, sub=None, sub_size=None, border=None, spacing=0):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    pad = int(w * 0.94)
    if border:
        d.rectangle([0, 0, w - 1, h - 1], outline=border, width=max(4, h // 18))
    if sub:
        kit.ctext(d, (0, 0, w, int(h * 0.66)), text, _fit(d, text, fnt, size, pad, spacing), fg, spacing=spacing)
        kit.ctext(d, (0, int(h * 0.6), w, h), sub, _fit(d, sub, kit.INTER_B, sub_size or size // 3, pad), fg)
    else:
        kit.ctext(d, (0, 0, w, h), text, _fit(d, text, fnt, size, pad, spacing), fg, spacing=spacing)
    return im


def _stripes(w, h, a, b, n=8, valance=False):
    im = Image.new("RGBA", (w, h), a + (255,))
    d = ImageDraw.Draw(im)
    s = w / n
    for i in range(0, n, 2):
        d.rectangle([int(i * s), 0, int((i + 1) * s), h], fill=b + (255,))
    if valance:
        for i in range(n * 2):
            x = i * w / (n * 2)
            d.pieslice([x, h - 18, x + w / (n * 2), h + 18], 0, 180, fill=(0, 0, 0, 0))
    return im


def _shutter_door(w=200, h=175):
    im = Image.new("RGBA", (w, h), (170, 172, 174, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 6):
        d.line([(0, y), (w - 1, y)], fill=(140, 142, 146, 255), width=2)
    d.rectangle([0, 0, w - 1, 8], fill=(110, 112, 116, 255))
    return im


def _door(rng, frame=(90, 92, 96), w=240, h=260):
    im = Image.new("RGBA", (w, h), frame + (255,))
    im.paste(kit.glass(w // 2 - 10, h - 20, rng, base=(60, 70, 76)), (8, 12))
    im.paste(kit.glass(w // 2 - 10, h - 20, rng, base=(60, 70, 76)), (w // 2 + 2, 12))
    return im


def _sdoor(col=(120, 124, 128)):
    im = Image.new("RGBA", (100, 210), col + (255,))
    ImageDraw.Draw(im).rectangle([80, 100, 88, 108], fill=(40, 40, 40, 255))
    return im


def _framed(win, band, col):
    """A window in a raised render frame (the La Pasta house): the frame drawn round it on a transparent ground."""
    w, h = win.size
    out = Image.new("RGBA", (w + 2 * band, h + 2 * band + band // 2), col + (255,))
    out.paste(win, (band, band))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, w + 2 * band - 1, band // 2], fill=tuple(int(c * 0.9) for c in col) + (255,))
    return out


def textures(cells):
    """(files, Atlas) with the cells the group asks for (a list of names of CELLS)."""
    rng = np.random.default_rng(2012)
    A = kit.dr.Atlas(4096)
    for c in cells:
        A.put(c, CELLS[c](rng))
    assert A.y + A.row <= A.S, "atlas full"           # put() never checks the bottom (CLAUDE.md)
    files = kit.base_files(rng)
    return files, A


ORANGE = (240, 120, 0)
CELLS = {
    # windows and doors
    "shop": lambda r: kit.curtain_cell(200, 300, r, frame=(80, 82, 86), mull=2, trans=0.82, inside=kit.shop_inside),
    "shop_blue": lambda r: kit.curtain_cell(200, 300, r, frame=(30, 90, 170), mull=2, trans=0.82,
                                            inside=_inside([(200, 40, 30), (40, 90, 170), (240, 200, 0), (60, 60, 64)])),
    "shop_sport": lambda r: kit.curtain_cell(200, 300, r, frame=(60, 62, 66), mull=2, trans=0.8,
                                             inside=_inside([(220, 30, 40), (30, 30, 34), (250, 250, 250), (0, 120, 200)])),
    "shop_moto": lambda r: kit.curtain_cell(240, 300, r, frame=(40, 40, 42), mull=2, trans=0.86,
                                            inside=_inside([(255, 110, 0), (30, 30, 30), (220, 220, 220)])),
    "shop_garden": lambda r: kit.curtain_cell(200, 300, r, frame=(70, 72, 76), mull=2, trans=0.8,
                                              inside=_inside([(70, 120, 50), (240, 120, 0), (200, 190, 160), (90, 140, 60)])),
    "shop_food": lambda r: kit.curtain_cell(200, 300, r, frame=(80, 82, 86), mull=2, trans=0.82,
                                            inside=_inside([(200, 60, 40), (240, 200, 60), (80, 150, 60), (230, 230, 220)])),
    "shop_butcher": lambda r: kit.curtain_cell(200, 280, r, frame=(250, 250, 248), mull=2, trans=0.84,
                                               inside=_counter((170, 50, 50), (236, 236, 232))),
    "shop_bakery": lambda r: kit.curtain_cell(200, 280, r, frame=(96, 70, 48), mull=2, trans=0.84,
                                              inside=_counter((196, 140, 70), (120, 84, 54))),
    "door": lambda r: _door(r),
    "door_white": lambda r: _door(r, frame=(236, 236, 232)),
    "door_wood": lambda r: _door(r, frame=(96, 66, 42)),
    "door_blue": lambda r: _door(r, frame=(30, 90, 170)),
    "shutter": lambda r: _shutter_door(),
    "sdoor": lambda r: _sdoor(),
    "office": lambda r: kit.curtain_cell(200, 160, r, frame=(90, 92, 96), mull=2, inside=kit.office_inside),
    "ribbon": lambda r: kit.curtain_cell(300, 120, r, frame=(70, 72, 76), mull=3, base=(58, 66, 76), sky=44),
    "win": lambda r: kit.window(120, 150, r, frame=(236, 236, 232), panes=2, curtain=True),
    "win_wood": lambda r: kit.window(110, 140, r, frame=(110, 76, 48), panes=2, curtain=True),
    "win_grey": lambda r: kit.window(120, 150, r, frame=(90, 92, 96), panes=2, curtain=False),
    "win_shut": lambda r: kit.shuttered(kit.window(110, 160, r, frame=(240, 240, 236)), 55, (112, 138, 118)),
    "win_pasta": lambda r: _framed(kit.window(110, 170, r, frame=(240, 240, 236)), 18, (246, 240, 222)),
    "win_pasta_g": lambda r: _framed(kit.window(150, 220, r, frame=(240, 240, 236), panes=3), 18, (246, 240, 222)),
    "win_dorf": lambda r: kit.shuttered(kit.window(110, 140, r, frame=(240, 240, 236)), 55, (150, 60, 40)),
    # awnings (cloth) and their valances
    "aw_red": lambda r: _stripes(400, 200, (190, 30, 36), (246, 244, 240)),
    "aw_red_v": lambda r: _stripes(400, 40, (190, 30, 36), (246, 244, 240), valance=True),
    "aw_brown": lambda r: _stripes(400, 200, (130, 88, 52), (232, 214, 180), n=10),
    "aw_brown_v": lambda r: _stripes(400, 40, (130, 88, 52), (232, 214, 180), n=10, valance=True),
    "aw_green": lambda r: _stripes(400, 200, (40, 110, 60), (240, 240, 232), n=10),
    "aw_green_v": lambda r: _stripes(400, 40, (40, 110, 60), (240, 240, 232), n=10, valance=True),
    # signs
    "s_butcher": lambda r: _sign("MACELLERIA  SALUMERIA", 1400, 140, (128, 24, 32, 255), (255, 255, 255), 84,
                                 sub=None),
    "s_butcher_p": lambda r: _sign("CARNE NOSTRANA", 600, 120, (250, 250, 246, 255), (128, 24, 32), 62),
    "s_pasta": lambda r: _sign("LA PASTA", 900, 200, (255, 204, 0, 255), (20, 20, 20), 150, fnt=kit.INTER_BL),
    "s_pasta_box": lambda r: _sign("P", 200, 200, (255, 204, 0, 255), (20, 20, 20), 150, fnt=kit.INTER_BL,
                                   border=(20, 20, 20)),
    "s_pasta_town": lambda r: _sign("6934 Bioggio", 600, 90, (0, 0, 0, 0), (60, 56, 50), 64),
    "s_creali": lambda r: _sign("Panetteria CREALI", 1400, 180, (92, 58, 34, 255), (246, 226, 180), 104,
                                sub="pane · pasticceria · caffè", sub_size=46, fnt=kit.SERIF),
    "s_tromeca": lambda r: _sign("TROMECA SPORT", 1600, 220, (20, 20, 24, 255), (255, 255, 255), 150,
                                 fnt=kit.INTER_BL),
    "s_tromeca_r": lambda r: _sign("SCI · BICI · RUNNING", 1200, 100, (200, 24, 36, 255), (255, 255, 255), 62),
    "s_bricko": lambda r: _sign("BRICKO", 1400, 300, ORANGE + (255,), (255, 255, 255), 260, fnt=kit.INTER_BL),
    "s_bricko_s": lambda r: _sign("BRICKO  Manno", 1200, 160, ORANGE + (255,), (255, 255, 255), 110, fnt=kit.INTER_BL),
    "s_garden": lambda r: _sign("GARDEN", 900, 180, (60, 130, 50, 255), (255, 255, 255), 130, fnt=kit.INTER_BL),
    "s_motomex": lambda r: _sign("MOTOMEX", 1400, 220, (24, 24, 26, 255), (255, 255, 255), 170, fnt=kit.INTER_BL,
                                 spacing=8),
    "s_ktn": lambda r: _sign("KTN", 400, 200, (255, 102, 0, 255), (20, 20, 20), 160, fnt=kit.INTER_BL),
    "s_ready": lambda r: _sign("READY TO RACE?", 1200, 120, (255, 102, 0, 255), (20, 20, 20), 80, fnt=kit.INTER_BL),
    "s_schlupp": lambda r: _schlupp(),
    "s_metabo": lambda r: _metabo(),
    "s_nolo": lambda r: _sign("NOLEGGIO ATTREZZI", 1200, 140, (30, 90, 170, 255), (255, 255, 255), 90, fnt=kit.INTER_BL),
    "s_lidal": lambda r: _lidal(),
    "s_lidal_w": lambda r: _sign("LIDAL", 900, 200, (0, 0, 0, 0), (0, 72, 160), 170, fnt=kit.INTER_BL),
    "s_vedeggia": lambda r: _sign("MERCATO VEDEGGIA", 1600, 220, (200, 30, 36, 255), (255, 255, 255), 140,
                                  fnt=kit.INTER_BL),
    "s_vedeggia_s": lambda r: _sign("alimentari · drogheria · bar", 1200, 110, (250, 250, 248, 255), (200, 30, 36), 66),
    "s_dorf": lambda r: _sign("DORFLADIN", 1100, 180, (36, 70, 48, 255), (246, 238, 214), 130, fnt=kit.SERIF,
                              sub="Alimentari · Cademario", sub_size=46),
    "s_moff": lambda r: _moff(),
    "s_parking": lambda r: _sign("P", 160, 160, (20, 80, 170, 255), (255, 255, 255), 130, fnt=kit.INTER_BL),
}


def _schlupp():
    """The fascia of the Schlupp hall: the brands of its tools beside its own name (all parodies of the photo's)."""
    im = Image.new("RGBA", (2400, 200), (246, 248, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 2399, 12], fill=(30, 90, 170))
    d.rectangle([0, 188, 2399, 199], fill=(30, 90, 170))
    kit.ctext(d, (20, 30, 420, 170), "BOSH", kit.font(kit.INTER_BL, 120), (210, 20, 30))
    d.rectangle([450, 24, 1640, 176], fill=(246, 248, 250))
    kit.ctext(d, (450, 24, 1640, 120), "SCHLUPP RENÉ SA", kit.font(kit.INTER_BL, 92), (30, 90, 170))
    kit.ctext(d, (450, 112, 1640, 176), "UTENSILI ELETTRICI · RIPARAZIONI", kit.font(kit.INTER_B, 46), (30, 90, 170))
    d.rectangle([1680, 30, 2380, 170], fill=(255, 214, 0))
    kit.ctext(d, (1680, 30, 2380, 170), "KÄRCHA", kit.font(kit.INTER_BL, 110), (20, 20, 20))
    return im


def _metabo():
    im = Image.new("RGBA", (2400, 200), (246, 248, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 2399, 12], fill=(30, 90, 170))
    d.rectangle([0, 188, 2399, 199], fill=(30, 90, 170))
    d.rectangle([30, 30, 700, 170], fill=(200, 20, 30))
    kit.ctext(d, (30, 30, 700, 170), "makito", kit.font(kit.INTER_BL, 112), (255, 255, 255))
    d.rectangle([760, 30, 1300, 170], fill=(20, 50, 130))
    kit.ctext(d, (760, 30, 1300, 170), "HAZEL", kit.font(kit.INTER_BL, 110), (255, 255, 255))
    kit.ctext(d, (1340, 24, 2380, 140), "metabò", kit.font(kit.INTER_BL, 120), (20, 20, 20))
    kit.ctext(d, (1340, 128, 2380, 180), "work. don't stop.", kit.font(kit.INTER_B, 40), (20, 20, 20))
    return im


def _lidal():
    """A blue square with a yellow disc, the red ring and the name (shopfronts.BRANDS 'lidl': LIDAL)."""
    im = Image.new("RGBA", (400, 400), (0, 72, 160, 255))
    d = ImageDraw.Draw(im)
    d.ellipse([30, 30, 370, 370], fill=(226, 0, 26))
    d.ellipse([46, 46, 354, 354], fill=(255, 214, 0))
    kit.ctext(d, (40, 120, 360, 280), "LIDAL", kit.font(kit.INTER_BL, 96), (0, 72, 160))
    return im


def _moff():
    """The bakery's hanging sign: white, 'Panetteria' over a big MOFF and a hand making the V."""
    im = Image.new("RGBA", (300, 400), (246, 244, 236, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 399], outline=(70, 50, 36), width=8)
    kit.ctext(d, (0, 12, 300, 60), "Panetteria", kit.font(kit.SERIF, 34), (70, 50, 36))
    kit.ctext(d, (0, 56, 300, 150), "MOFF", kit.font(kit.INTER_BL, 86), (200, 110, 40))
    # a hand making the V (two fingers up)
    d.rounded_rectangle([110, 260, 200, 360], 20, fill=(236, 196, 160), outline=(90, 60, 40), width=4)
    for x0, ang in ((112, -12), (160, 12)):
        f = Image.new("RGBA", (36, 120), (0, 0, 0, 0))
        ImageDraw.Draw(f).rounded_rectangle([0, 0, 35, 119], 16, fill=(236, 196, 160), outline=(90, 60, 40), width=4)
        f = f.rotate(ang, expand=True)
        im.alpha_composite(f, (x0, 160))
    kit.ctext(d, (0, 362, 300, 398), "tel. 091 609", kit.font(kit.INTER_B, 26), (70, 50, 36))
    return im


# ------------------------------------------------------------------ shared pieces
def _merge(dst, src):
    for mat, L in src.parts.items():
        D = dst.parts.setdefault(mat, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])


def on_edge(dst, a, b, fn):
    """Draw with fn(M) in the frame of the wall from world a to b (outside on the right, u along the wall, v out of
    it, z absolute) and add the triangles to the mesh dst."""
    M = kit.Mesh(Frame(a, b, right=True))
    fn(M)
    _merge(dst, M)


def front_panel(m, d, A, u0, u1, g0, h, cells, door=None, door_cell="door", frame=DARK, sign=None, fascia=0.8,
                proud=0.15, fascia_col=None):
    """A shop front from u0 to u1 standing `proud` m out of the wall at v = 0: a frame panel, glass bays (atlas cells
    `cells`, cycled), a door at u = door, a fascia over it carrying `sign` (cell, width, height)."""
    zt = g0 + h + fascia
    m.box("mp_kit_metal", u0 - 0.2, u1 + 0.2, -0.05, proud, g0 - 0.6, zt, frame, skip=("-v",))
    if fascia_col:
        m.box("mp_kit_metal", u0 - 0.25, u1 + 0.25, proud, proud + 0.04, g0 + h, zt, fascia_col, skip=("-v", "-z"))
    n = max(1, int(round((u1 - u0) / 1.7)))
    w = (u1 - u0) / n
    for i in range(n):
        c = u0 + (i + 0.5) * w
        if door is not None and abs(c - door) < w / 2:
            d.picture("mp_kit_atlas", c, proud, g0, w - 0.1, min(2.6, h - 0.1), "+v", A, door_cell, off=0.02)
            continue
        d.picture("mp_kit_atlas", c, proud, g0 + 0.05, w - 0.12, h - 0.15, "+v", A, cells[i % len(cells)], off=0.02)
    if sign:
        cell, sw, sh = sign
        d.picture("mp_kit_atlas", (u0 + u1) / 2, proud + (0.04 if fascia_col else 0), g0 + h + (fascia - sh) / 2, sw, sh,
                  "+v", A, cell, off=0.03)
    return zt


def awning(m, A, cell, vcell, u0, u1, z, depth=1.2, drop=0.5, v0=0.15):
    """A cloth awning from the wall (v0, z) out to (depth, z - drop), with its valance."""
    a, b, c, e = (u0, v0 + depth, z - drop), (u1, v0 + depth, z - drop), (u1, v0, z), (u0, v0, z)
    s = math.hypot(depth, drop)
    m.face("mp_kit_cloth", a, b, c, e, (0, drop / s, depth / s), (255, 255, 255), uvs=A.uv(cell))
    m.face("mp_kit_cloth", (u0, v0 + depth, z - drop - 0.25), (u1, v0 + depth, z - drop - 0.25), (u1, v0 + depth, z - drop),
           (u0, v0 + depth, z - drop), (0, 1, 0), (255, 255, 255), uvs=A.uv(vcell))
    for u in (u0, u1):
        m.tube("mp_kit_metal", [m.F.W(u, v0, z - 0.05), m.F.W(u, v0 + depth, z - drop - 0.02)], 0.02, METAL, k=6)


def wall_quad(m, mat, a, b, z0, za, zb, col, tile=2.0):
    """A wall from frame a to b, foot z0, top za over a and zb over b (mono-pitch roofs); outside on the right of a->b
    in a right-handed frame."""
    F = m.F
    e = np.subtract(b, a)
    out = np.array([e[1], -e[0]]) / max(np.linalg.norm(e), 1e-9)
    L = float(np.linalg.norm(e))
    Pq = [F.W(a[0], a[1], z0), F.W(b[0], b[1], z0), F.W(b[0], b[1], zb), F.W(a[0], a[1], za)]
    n2 = out[0] * F.T + out[1] * F.N
    m.quad(mat, Pq, (n2[0], n2[1], 0.0), [(0, z0 / tile), (L / tile, z0 / tile), (L / tile, zb / tile),
                                         (0, za / tile)], col)


def mono_roof(m, pts, zf, col, mat="mp_kit_metal", over=0.4):
    """A metal mono-pitch roof over a frame polygon, height zf(u, v) (a plane), eaves `over` m out."""
    poly = shapely.Polygon(pts).buffer(over, join_style="mitre")
    for t in shapely.constrained_delaunay_triangles(poly).geoms:
        Pq = np.array(t.exterior.coords)[:3]
        W3 = [m.F.W(p[0], p[1], zf(p[0], p[1])) for p in Pq]
        n = np.cross(np.subtract(W3[1], W3[0]), np.subtract(W3[2], W3[0]))
        n = n if n[2] > 0 else -n
        m.tri(mat, W3, n, [(p[0] / 1.0, p[1] / 1.0) for p in Pq], col)
        m.tri(mat, [W3[0], W3[2], W3[1]], -n, [(p[0], p[1]) for p in (Pq[0], Pq[2], Pq[1])], tuple(int(c * 0.8) for c in col))


class Site:
    """A building of the group: F (Frame), build(A, g) filling self.m / self.d, outline() (frame polygon of the
    pieces to cut between ZLO and ZHI), prop_outline() (frame polygon of the old shop fronts to cut), props()
    (game objects: [(kind, u, v, yaw_deg in the frame, front out = 0)]) and plants() ([(kind, u, v, scale)])."""
    PAD = 0.6
    PROP_PAD = 4.0

    def outline(self):
        return shapely.Polygon(self.PTS).buffer(self.PAD, join_style="mitre")

    def prop_outline(self):
        return shapely.Polygon(self.PTS).buffer(self.PROP_PAD, join_style="mitre")

    @property
    def PROP_ZLO(self):
        return self.ZLO

    @property
    def PROP_ZHI(self):
        return self.ZHI

    def props(self):
        return []

    def plants(self):
        return []


class Front(Site):
    """A shop front on the wall v = 0 of a building the level keeps: only the old shop front and what stands in the
    strip in front of the wall (U0..U1, up to FRONT_V out) is cut, the building itself stays."""
    FRONT_V = 1.8
    KEEP_WALLS = True        # the building's own shell stays whole (case_kit.run_step)

    def outline(self):
        return shapely.box(self.U0 - 0.3, 0.06, self.U1 + 0.3, self.FRONT_V)

    def prop_outline(self):
        return shapely.Polygon(self.OLD).buffer(1.5) if hasattr(self, "OLD") else self.outline()

    @property
    def ZLO(self):
        return self.G0 - 1.5

    @property
    def ZHI(self):
        return self.G0 + self.H + 1.3

    @property
    def PROP_ZHI(self):
        return self.G0 + 14.0


def _grow(pts, d):
    """A frame polygon pushed out by d m (a plinth standing proud of its wall)."""
    return list(shapely.Polygon(pts).buffer(d, join_style="mitre").exterior.coords)[:-1]


def _uv_pts(F, world):
    return [tuple(float(v) for v in F.uv(np.asarray(p, float))) for p in world]


# ------------------------------------------------------------------ Bioggio
class Macelleria(Front):
    """The butcher's of Bioggio, on the ground floor of its row house on the Via Cantonale: a white shop front with
    two display windows and the door between them, the burgundy fascia and a red and white awning."""
    F = Frame((2981.3, 2599.7), (2969.3, 2606.3), right=True)
    U0, U1, G0, H = 3.0, 10.4, 312.1, 2.8
    OLD = [(4.6, 0.0), (9.4, 0.0), (9.4, 1.5), (4.6, 1.5)]

    def build(self, A, g):
        m, d = self.m, self.d
        zt = front_panel(m, d, A, self.U0, self.U1, self.G0, self.H, ["shop_butcher"], door=6.7, door_cell="door_white",
                         frame=(240, 240, 236), sign=("s_butcher", 7.0, 0.7))
        awning(m, A, "aw_red", "aw_red_v", self.U0, self.U1, self.G0 + self.H, depth=1.3, drop=0.55)   # under the fascia
        d.picture("mp_kit_atlas", 6.7, 0.17, self.G0 + 2.62, 1.5, 0.3, "+v", A, "s_butcher_p", off=0.03)


class Posta(Site):
    """The post office of Bioggio (LA PASTA): a two-storey house over a tall ground floor in warm yellow render, a hip
    roof of tiles, white window frames; the counter hall with three tall windows and the door on the north square."""
    F = Frame((3078.8, 2595.2), (3054.3, 2589.2), right=True)
    L, D = 25.2, 12.5
    ZE, ZR = 316.9, 319.5
    ZLO, ZHI = 300.0, 323.0
    PTS = [(0.0, -12.5), (25.2, -12.5), (25.2, 0.0), (0.0, 0.0)]
    YEL = (228, 204, 128)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zg = [zf(u, v) for u in (0, L) for v in (-D, 0)]
        zb = min(zg) - 0.5
        g0 = max(zf(u, 0.8) for u in (6, 12.6, 19)) + 0.15
        self.G0 = g0
        m.box(PLASTER, 0, L, -D, 0, zb, self.ZE, P(self.YEL), tile=2.0, skip=("+z",))
        m.box("mp_kit_stone", -0.05, L + 0.05, -D - 0.05, 0.05, zb, g0 + 0.6, STONE, skip=("+z", "-z"))
        m.box(PLASTER, -0.08, L + 0.08, -D - 0.08, 0.08, g0 + 3.6, g0 + 3.85, P((246, 240, 222)), skip=("-z",))
        m.hip_roof(0, L, -D, 0, self.ZE, self.ZR, tint((176, 96, 64), TEGOLE_MEAN), fascia_col=(246, 240, 222),
                   soffit_col=(236, 230, 214))
        # the north front: counter hall windows, the door in the middle, LA PASTA over it, the yellow P box
        for u in (3.2, 7.2, 18.0, 22.0):
            d.picture("mp_kit_atlas", u, 0.0, g0 + 0.7, 1.9, 2.5, "+v", A, "win_pasta_g")
        d.picture("mp_kit_atlas", 12.6, 0.0, g0, 2.6, 2.75, "+v", A, "door")
        m.box(PLASTER, 10.6, 14.6, 0.0, 1.4, g0 + 2.95, g0 + 3.15, P(WHITE))
        d.picture("mp_kit_atlas", 12.6, 1.4, g0 + 2.9, 2.4, 0.3, "+v", A, "s_pasta_town", off=0.01)
        d.picture("mp_kit_atlas", 12.6, 0.0, g0 + 3.95, 4.2, 0.93, "+v", A, "s_pasta", off=0.05)
        d.picture("mp_kit_atlas", L, -2.0, g0 + 2.4, 0.9, 0.9, "+u", A, "s_pasta_box", off=0.08)
        d.picture("mp_kit_atlas", 0.0, -2.0, g0 + 2.4, 0.9, 0.9, "-u", A, "s_pasta_box", off=0.08)
        # upper floors: framed windows on every side
        for z0 in (g0 + 4.5, g0 + 7.4):
            if z0 + 1.9 > self.ZE:
                continue
            for u in (2.2, 6.2, 10.2, 15.0, 19.0, 23.0):
                d.picture("mp_kit_atlas", u, 0.0, z0, 1.46, 2.07, "+v", A, "win_pasta")
                d.picture("mp_kit_atlas", u, -D, z0, 1.46, 2.07, "-v", A, "win_pasta")
            for v in (-3.2, -9.3):
                d.picture("mp_kit_atlas", L, v, z0, 1.46, 2.07, "+u", A, "win_pasta")
                d.picture("mp_kit_atlas", 0.0, v, z0, 1.46, 2.07, "-u", A, "win_pasta")
        # ground floor on the other sides: windows, the staff door and the parcel shutter on the south
        for u in (3.0, 7.0, 19.0):
            d.picture("mp_kit_atlas", u, -D, max(g0 + 0.7, zf(u, -D - 0.6) + 0.6), 1.46, 2.07, "-v", A, "win_pasta")
        d.picture("mp_kit_atlas", 13.0, -D, max(g0, zf(13.0, -D - 0.6) + 0.05), 4.0, 3.2, "-v", A, "shutter")
        d.picture("mp_kit_atlas", 23.0, -D, max(g0, zf(23.0, -D - 0.6) + 0.05), 1.0, 2.1, "-v", A, "sdoor")
        for v in (-3.2, -9.3):
            d.picture("mp_kit_atlas", L, v, g0 + 0.7, 1.46, 2.07, "+u", A, "win_pasta")
            d.picture("mp_kit_atlas", 0.0, v, g0 + 0.7, 1.46, 2.07, "-u", A, "win_pasta")

    def props(self):
        return [("post_box", 16.4, 1.1, 0), ("bench", 5.2, 1.3, 0), ("sorting_bin", 9.4, 1.0, 0)]


# ------------------------------------------------------------------ Manno
class Creale(Front):
    """Panetteria CREALI on the ground floor of the office block at the Manno roundabout: a warm wooden shop front
    with the counter behind it, a brown awning, two tables outside."""
    F = Frame((3630.8, 3432.6), (3637.0, 3450.0), right=True)
    U0, U1, G0, H = 9.2, 17.6, 289.6, 3.0
    OLD = [(16.0, 0.0), (22.0, 0.0), (22.0, 8.0), (16.0, 8.0)]

    def build(self, A, g):
        m, d = self.m, self.d
        zt = front_panel(m, d, A, self.U0, self.U1, self.G0, self.H, ["shop_bakery", "shop_food"], door=15.9,
                         door_cell="door_wood", frame=(96, 66, 42), sign=("s_creali", 6.6, 0.85), fascia=0.95)
        awning(m, A, "aw_brown", "aw_brown_v", self.U0, self.U1 - 2.4, self.G0 + self.H + 0.1, depth=1.6, drop=0.6)

    def props(self):
        return [("table", 11.0, 2.4, 0), ("chair", 10.3, 2.4, 90), ("chair", 11.7, 2.4, -90),
                ("table", 13.4, 2.4, 0), ("chair", 12.7, 2.4, 90), ("chair", 14.1, 2.4, -90),
                ("planter_round", 8.6, 0.7, 0), ("planter_round", 17.9, 0.7, 0)]


class Tromeca(Front):
    """TROMECA SPORT on the ground floor of its block on the Manno Cantonale: a dark glazed front the length of the
    east wall, the white letters on a black fascia and a red band under it."""
    F = Frame((4096.9, 4640.5), (4101.1, 4660.0), right=True)
    U0, U1, G0, H = 1.2, 18.6, 300.6, 3.2
    OLD = [(-1.0, 0.0), (21.0, 0.0), (21.0, 2.0), (-1.0, 2.0)]

    def build(self, A, g):
        m, d = self.m, self.d
        front_panel(m, d, A, self.U0, self.U1, self.G0, self.H, ["shop_sport"], door=12.5, frame=(34, 34, 38),
                    sign=("s_tromeca", 9.6, 1.0), fascia=1.2)
        d.picture("mp_kit_atlas", 5.0, 0.15, self.G0 + self.H - 0.38, 4.6, 0.38, "+v", A, "s_tromeca_r", off=0.04)

    def props(self):
        return [("planter_square", 3.0, 1.0, 0), ("planter_square", 17.0, 1.0, 0)]


class Bricko(Front):
    """BRICKO, the DIY and garden centre in the big hall on the Manno Cantonale: the customers' entrance on the west
    under a deep canopy, the big orange sign on the high wall, the GARDEN corner with the game's potted plants and
    pallets of bags."""
    F = Frame((4196.3, 4547.7), (4176.7, 4469.8), right=True)
    U0, U1, G0, H = 14.0, 30.0, 299.9, 3.4
    FRONT_V = 4.5
    OLD = [(10.0, 0.0), (45.0, 0.0), (45.0, 4.0), (10.0, 4.0)]

    def build(self, A, g):
        m, d = self.m, self.d
        g0 = self.G0
        front_panel(m, d, A, self.U0, self.U1, g0, self.H, ["shop_garden", "shop"], door=22.0, frame=(66, 68, 72),
                    sign=None, fascia=0.6)
        # the canopy over the entrance: an orange slab on four columns
        m.box("mp_kit_metal", 17.0, 27.0, 0.15, 4.2, g0 + 3.9, g0 + 4.5, ORANGE)
        for u in (17.4, 26.6):
            m.box("mp_kit_metal", u - 0.15, u + 0.15, 3.75, 4.05, g0 - 0.3, g0 + 3.9, (210, 212, 214), skip=("+z",))
        d.picture("mp_kit_atlas", 22.0, 4.2, g0 + 3.95, 4.6, 0.6, "+v", A, "s_bricko_s", off=0.03)
        # the big sign on the high wall, the garden sign over the garden windows
        d.picture("mp_kit_atlas", 36.0, 0.0, 306.6, 13.0, 2.79, "+v", A, "s_bricko", off=0.08)
        d.picture("mp_kit_atlas", 16.0, 0.15, g0 + 3.4, 3.0, 0.6, "+v", A, "s_garden", off=0.05)

    def props(self):
        out = [("planter", 5.5 + 2.2 * i, 2.0, 0) for i in range(4)]
        out += [("planter_square", 30.5 + 1.8 * i, 1.0, 0) for i in range(3)]
        out += [("pallet", 7.0 + 1.5 * i, 4.0, 90) for i in range(4)]
        out += [("dumpster", 52.0, 1.4, 0)]
        return out


class Motomex(Front):
    """MOTOMEX, the motorbike dealer in the big block on the Via Vedeggio: a black showroom front along the street,
    MOTOMEX in white over it, the orange KTN box at the corner."""
    F = Frame((4322.6, 5125.4), (4280.6, 5097.7), right=True)
    U0, U1, G0, H = 6.0, 30.0, 309.8, 3.6
    OLD = [(28.0, 0.0), (40.0, 0.0), (40.0, 6.0), (28.0, 6.0)]

    def build(self, A, g):
        m, d = self.m, self.d
        front_panel(m, d, A, self.U0, self.U1, self.G0, self.H, ["shop_moto"], door=17.0, frame=(26, 26, 28),
                    sign=("s_motomex", 10.0, 1.0), fascia=1.2)
        d.picture("mp_kit_atlas", self.U1 + 1.4, 0.0, self.G0 + 3.1, 2.0, 1.0, "+v", A, "s_ktn", off=0.1)
        d.picture("mp_kit_atlas", 9.6, 0.15, self.G0 + self.H - 0.33, 4.0, 0.33, "+v", A, "s_ready", off=0.04)

    def props(self):
        return [("planter_square", 4.6, 1.0, 0), ("planter_square", 31.6, 1.0, 0)]


class Schlupp(Site):
    """The hall of SCHLUPP RENÉ SA (power tools, repairs) and the tool hire beside it, on the Manno Cantonale: one
    storey of white cladding with blue window frames, a flat roof, the long white fascia with the tool brands, the
    north part set back 5 m (as in the 2021 photos)."""
    F = Frame((4136.6, 4827.6), (4143.4, 4841.4), right=True)
    PTS = [(0.0, -14.8), (0.0, 0.0), (15.6, 0.0), (15.6, -5.1), (31.2, -5.1), (31.2, -14.8)]
    ROOF = 307.6
    ZLO, ZHI = 296.0, 312.0
    PAD = 0.8
    CLAD = (226, 230, 232)
    BLUE = (30, 90, 170)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        R = self.ROOF
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u, v in self.PTS) - 0.5
        g1 = max(zf(u, 1.0) for u in (2, 8, 14)) + 0.12
        g2 = max(zf(u, -4.1) for u in (18, 24, 30)) + 0.12
        self.G0 = g1
        m.ring("mp_kit_metal", self.PTS, zb, R, self.CLAD, tile=2.0)
        kit.Mesh.flat_roof(m, self.PTS, R, GRAVEL, parapet=0.5, wall_col=self.CLAD)
        m.ring("mp_kit_metal", _grow(self.PTS, 0.03), zb, min(g1, g2) + 0.25, (150, 152, 156), tile=2.0)
        # the south part: shop windows, the entrance, a shutter; the fascia over it
        for u0, u1, door in ((0.8, 9.6, 6.2),):
            n = 5
            w = (u1 - u0) / n
            for i in range(n):
                c = u0 + (i + 0.5) * w
                cell = "door_blue" if abs(c - door) < w / 2 else "shop_blue"
                d.picture("mp_kit_atlas", c, 0.0, g1, w - 0.1, 2.6 if cell == "door_blue" else 2.9, "+v", A, cell)
        d.picture("mp_kit_atlas", 12.4, 0.0, g1, 4.0, 3.5, "+v", A, "shutter")
        m.box("mp_kit_metal", -0.1, 15.7, 0.0, 0.25, g1 + 3.5, g1 + 3.62, self.BLUE)
        d.picture("mp_kit_atlas", 7.8, 0.0, g1 + 3.7, 15.6, 1.3, "+v", A, "s_schlupp", off=0.06)
        # the north part (tool hire): a garage shutter, a glazed door, the brands
        d.picture("mp_kit_atlas", 19.6, -5.1, g2, 4.0, 3.5, "+v", A, "shutter")
        d.picture("mp_kit_atlas", 23.6, -5.1, g2, 2.4, 2.6, "+v", A, "door_blue")
        d.picture("mp_kit_atlas", 27.4, -5.1, g2, 3.2, 2.9, "+v", A, "shop_blue")
        d.picture("mp_kit_atlas", 23.4, -5.1, g2 + 3.65, 15.6, 1.3, "+v", A, "s_metabo", off=0.06)
        d.picture("mp_kit_atlas", 23.4, -5.1, g2 + 2.95, 5.0, 0.58, "+v", A, "s_nolo", off=0.05)
        d.picture("mp_kit_atlas", 15.6, -2.55, g1 + 3.7, 5.0, 0.42, "+u", A, "s_nolo", off=0.05)
        # the south and west walls: a few windows, the back door
        for v in (-4.0, -10.0):
            d.picture("mp_kit_atlas", 0.0, v, g1 + 0.9, 1.2, 1.5, "-u", A, "win_grey")
        d.picture("mp_kit_atlas", 6.0, -14.8, max(g1, zf(6.0, -15.4) + 0.05), 1.0, 2.1, "-v", A, "sdoor")
        d.picture("mp_kit_atlas", 20.0, -14.8, max(g1, zf(20.0, -15.4) + 0.05), 4.0, 3.5, "-v", A, "shutter")

    def props(self):
        return [("sorting_bin", 14.8, 1.0, 0)]

    def plants(self):
        return [("bush_s", 1.0, 2.2, 1.0), ("palm", 2.6, 2.6, 0.42), ("bush_l", 4.2, 2.4, 0.8), ("bush_s", 9.8, 2.2, 1.1),
                ("bush_s", 14.0, 2.6, 0.9)]


# ------------------------------------------------------------------ Gravesano
class Lidal(Site):
    """The LIDAL of Gravesano: a low hall with a metal mono-pitch roof falling to the north, white panels with a grey
    plinth, the glazed entrance corner on the south car park and the blue LIDAL boxes."""
    F = Frame((4060.5, 5708.0), (4097.0, 5716.5), right=True)
    WORLD = [(4058.4, 5708.5), (4060.5, 5708.0), (4097.0, 5716.5), (4089.5, 5747.5), (4065.0, 5742.0), (4064.0, 5742.5),
             (4063.5, 5747.0), (4051.0, 5744.5), (4051.5, 5739.0), (4038.5, 5736.5), (4044.5, 5710.0), (4058.0, 5713.0)]
    ZLO, ZHI = 322.0, 340.0
    PAD = 0.8
    ZS, ZN = 333.4, 331.1          # the roof's eaves on the south (high) and north side

    def __init__(self):
        self.PTS = _uv_pts(self.F, self.WORLD)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        V = np.array(self.PTS)
        vmin, vmax = V[:, 1].min(), V[:, 1].max()
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u, v in self.PTS) - 0.5
        g0 = max(zf(u, 1.2) for u in (4, 12, 20, 30)) + 0.12
        zr = lambda u, v: self.ZN + (self.ZS - self.ZN) * (v - vmin) / (vmax - vmin)
        pts = list(map(tuple, V))
        area = 0.5 * np.sum(V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1])
        if area < 0:                     # anticlockwise in (u, v) for wall_quad (outside on the right)
            pts = pts[::-1]
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            wall_quad(m, "mp_kit_metal", a, b, zb, zr(*a), zr(*b), (236, 238, 240))
        m.ring("mp_kit_metal", _grow(pts, 0.03), zb, g0 + 0.9, (120, 124, 130), tile=2.0)
        mono_roof(m, pts, lambda u, v: zr(u, v) + 0.05, (168, 172, 176))
        # the south front: the entrance corner glazed, the LIDAL box over it, the long blue band
        d.curtain(A, "shop_food", 1.0, 14.0, g0, g0 + 3.2, 0.0, "+v", bay=1.6)
        d.picture("mp_kit_atlas", 16.0, 0.0, g0, 2.6, 2.7, "+v", A, "door")
        m.box("mp_kit_metal", 0.0, 20.0, 0.0, 2.6, g0 + 3.3, g0 + 3.6, (0, 72, 160))
        d.picture("mp_kit_atlas", 26.0, 0.0, g0 + 0.8, 3.4, 3.4, "+v", A, "s_lidal", off=0.06)
        d.picture("mp_kit_atlas", 33.0, 0.0, g0, 4.0, 3.5, "+v", A, "shutter")
        # the LIDAL box on the west and east walls, toward the roads
        d.picture("mp_kit_atlas", -15.05, -14.0, g0 + 1.0, 3.0, 3.0, "-u", A, "s_lidal", off=0.1)   # west wall
        d.picture("mp_kit_atlas", 37.45, -12.0, g0 + 1.2, 3.0, 3.0, "+u", A, "s_lidal", off=0.1)    # east, car park

    def props(self):
        return [("bin", 18.6, 1.0, 0), ("bin", 3.0, 3.2, 0), ("planter_square", 21.6, 1.2, 0)]


class Vedeggia(Site):
    """MERCATO VEDEGGIA, the long supermarket hall south of LIDAL: flat roof with skylights, light grey render, a red
    band and canopy along the north front on the shared car park, the entrance in the middle."""
    F = Frame((4115.5, 5706.5), (4053.5, 5692.0), right=True)
    WORLD = [(4049.5, 5665.5), (4044.5, 5689.5), (4042.5, 5690.5), (4041.5, 5696.0), (4050.5, 5697.5), (4051.5, 5692.0),
             (4053.5, 5692.0), (4115.5, 5706.5), (4118.5, 5694.0), (4124.0, 5695.0), (4125.5, 5689.5), (4120.5, 5686.5),
             (4121.5, 5682.5), (4120.5, 5680.5), (4052.5, 5665.0)]
    ZLO, ZHI = 322.0, 340.0
    PAD = 0.8
    ROOF = 334.0

    def __init__(self):
        self.PTS = _uv_pts(self.F, self.WORLD)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        R = self.ROOF
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u, v in self.PTS) - 0.5
        g0 = max(zf(u, 1.2) for u in (10, 30, 50)) + 0.12
        m.ring(PLASTER, self.PTS, zb, R, P((222, 222, 218)), tile=2.0)
        kit.Mesh.flat_roof(m, self.PTS, R, GRAVEL, parapet=0.5, wall_col=(222, 222, 218))
        L = 63.7
        m.box("mp_kit_metal", 0.0, L, 0.0, 0.3, R - 0.9, R + 0.5, (196, 30, 36), skip=("-v",))
        # the canopy along the front, on slim posts
        m.box("mp_kit_metal", 14.0, 50.0, 0.0, 3.0, g0 + 3.2, g0 + 3.5, (196, 30, 36))
        for u in (14.4, 23.4, 32.4, 41.4, 49.6):
            m.box("mp_kit_metal", u - 0.1, u + 0.1, 2.7, 2.9, g0 - 0.3, g0 + 3.2, (220, 222, 224), skip=("+z",))
        d.curtain(A, "shop_food", 15.0, 30.0, g0, g0 + 3.0, 0.0, "+v", bay=1.6)
        d.picture("mp_kit_atlas", 32.0, 0.0, g0, 3.0, 2.7, "+v", A, "door")
        d.curtain(A, "shop_food", 34.0, 49.0, g0, g0 + 3.0, 0.0, "+v", bay=1.6)
        d.picture("mp_kit_atlas", 32.0, 0.3, R - 2.6, 13.0, 1.79, "+v", A, "s_vedeggia", off=0.03)
        d.picture("mp_kit_atlas", 32.0, 3.0, g0 + 3.22, 5.6, 0.26, "+v", A, "s_vedeggia_s", off=0.01)
        for u in (4.0, 8.5, 55.0, 59.5):
            d.picture("mp_kit_atlas", u, 0.0, g0, 4.0, 3.5, "+v", A, "shutter")
        # skylights
        for u in np.arange(8.0, 60.0, 9.0):
            for v in (-8.0, -18.0):
                m.box("mp_kit_metal", u - 1.0, u + 1.0, v - 1.0, v + 1.0, R, R + 0.6, (200, 206, 212))
        d.picture("mp_kit_atlas", L - 0.5, -3.0, g0 + 2.2, 1.2, 1.2, "+v", A, "s_parking", off=0.05)

    def props(self):
        return [("bin", 13.0, 1.0, 0), ("bin", 51.0, 1.0, 0), ("sorting_bin", 6.5, 1.2, 0),
                ("planter_square", 20.0, 3.6, 0), ("planter_square", 44.0, 3.6, 0)]


# ------------------------------------------------------------------ Cademario, Alto Malcantone
class Dorfladin(Site):
    """The village shop of Cademario (DORFLADIN, Alimentari): two storeys under a flat roof, the shop on the street
    with a green awning and the sign over it, red shutters upstairs."""
    F = Frame((1367.6, 3405.4), (1351.2, 3409.9), right=True)
    WORLD = [(1349.2, 3401.4), (1365.3, 3396.9), (1367.6, 3405.4), (1351.2, 3409.9)]
    ROOF = 819.6
    ZLO, ZHI = 806.0, 823.5
    PAD = 0.5

    def __init__(self):
        self.PTS = _uv_pts(self.F, self.WORLD)

    def outline(self):
        """Also the old porch of posts and a beam in front of the shop (the survey's canopy over the pavement)."""
        return shapely.Polygon(self.PTS).buffer(self.PAD, join_style="mitre").union(shapely.box(-0.5, 0.0, 17.5, 5.0))

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        R = self.ROOF
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u, v in self.PTS) - 0.5
        g0 = max(zf(u, 1.0) for u in (3, 8.5, 14)) + 0.12
        m.ring(PLASTER, self.PTS, zb, R, P((240, 234, 218)), tile=2.0)
        kit.Mesh.flat_roof(m, self.PTS, R, GRAVEL, parapet=0.35, wall_col=(240, 234, 218))
        m.ring("mp_kit_stone", _grow(self.PTS, 0.03), zb, g0 + 0.4, STONE, tile=2.0)
        d.curtain(A, "shop_food", 2.0, 7.0, g0 + 0.3, g0 + 2.9, 0.0, "+v", bay=1.7)
        d.picture("mp_kit_atlas", 8.4, 0.0, g0, 1.4, 2.5, "+v", A, "door_wood")
        d.curtain(A, "shop_food", 9.6, 11.4, g0 + 0.3, g0 + 2.9, 0.0, "+v", bay=1.8)
        d.picture("mp_kit_atlas", 6.7, 0.0, g0 + 3.0, 6.0, 0.98, "+v", A, "s_dorf", off=0.05)
        awning(m, A, "aw_green", "aw_green_v", 1.6, 11.8, g0 + 2.95, depth=1.3, drop=0.5)
        for z0 in (g0 + 4.6,):
            if z0 + 1.6 > R:
                continue
            for u in (2.2, 6.2, 10.2, 14.4):
                d.picture("mp_kit_cut", u, 0.0, z0, 2.2, 1.4, "+v", A, "win_dorf")
        d.picture("mp_kit_atlas", 14.4, 0.0, g0 + 0.9, 1.1, 1.4, "+v", A, "win")

    def props(self):
        return [("bench", 13.6, 1.2, 0), ("planter_round", 1.0, 0.8, 0), ("planter_round", 12.2, 0.8, 0)]


class Moff(Site):
    """The MOFF bakery at Mugena (Alto Malcantone): a small house in ochre render under a low hip roof with wide dark
    wooden eaves, the shop door and window on the car park (west), the hanging sign on the road corner."""
    F = Frame((2128.4, 6284.0), (2116.7, 6286.1), right=True)
    L, D = 11.9, 11.0
    ZE, ZR = 843.0, 844.5
    ZLO, ZHI = 832.0, 848.0
    PAD = 1.2
    PTS = [(0.0, -11.0), (11.9, -11.0), (11.9, 0.0), (0.0, 0.0)]
    OCHRE = (222, 160, 72)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        L, D = self.L, self.D
        zf = lambda u, v: g(*F.W(u, v, 0)[:2])
        zb = min(zf(u, v) for u in (0, L) for v in (-D, 0)) - 0.5
        gw = zf(L + 1.0, -4.0) + 0.1
        gn = zf(6.0, 1.0) + 0.1
        m.box(PLASTER, 0, L, -D, 0, zb, self.ZE, P(self.OCHRE), tile=2.0, skip=("+z",))
        m.box("mp_kit_stone", -0.04, L + 0.04, -D - 0.04, 0.04, zb, min(gw, gn) + 0.3, STONE, skip=("+z", "-z"))
        o = 0.9
        m.hip_roof(-o, L + o, -D - o, o, self.ZE + 0.1, self.ZR, tint((92, 84, 80), TEGOLE_MEAN), fascia_col=(70, 50, 36),
                   soffit_col=(84, 60, 42))
        for k in range(int((L + 2 * o) / 0.6)):         # the rafters under the eaves (north and south)
            u = -o + 0.3 + 0.6 * k
            for v0, v1 in ((0.0, o), (-D - o, -D)):
                m.box("mp_kit_bark", u - 0.05, u + 0.05, v0, v1, self.ZE - 0.12, self.ZE + 0.0, (70, 50, 36))
        # the west (parking) side: the shop window and the door (the frame's +u side is west)
        d.picture("mp_kit_atlas", L, -3.0, gw, 2.4, 2.7, "+u", A, "shop_bakery")
        d.picture("mp_kit_atlas", L, -5.6, gw, 1.2, 2.3, "+u", A, "door_wood")
        d.picture("mp_kit_atlas", L, -8.8, gw + 0.9, 1.1, 1.4, "+u", A, "win_wood")
        # the north (road) side: two small windows; the hanging sign out of the north-west corner
        for u in (3.0, 7.0):
            d.picture("mp_kit_atlas", u, 0.0, gn + 1.0, 0.9, 1.15, "+v", A, "win_wood")
        m.box("mp_kit_metal", L - 0.6, L - 0.55, 0.0, 1.1, gn + 2.55, gn + 2.6, (40, 40, 42))
        for f, off in (("+u", 0.01), ("-u", 0.01)):
            d.picture("mp_kit_atlas", L - 0.575, 0.65, gn + 1.4, 0.75, 1.0, f, A, "s_moff", off=off)
        for u in (2.5, 9.0):
            d.picture("mp_kit_atlas", u, -D, zf(u, -D - 0.6) + 0.9, 1.1, 1.4, "-v", A, "win_wood")

    def props(self):
        return [("planter_round", 11.9 + 0.7, -1.2, 0), ("bench", 11.9 + 0.8, -7.4, 90)]


GROUPS = {   # group: (buildings, atlas cells)
    "nd_bioggio": ((Macelleria, Posta), ["shop_butcher", "door_white", "aw_red", "aw_red_v", "s_butcher", "s_butcher_p",
                                         "win_pasta", "win_pasta_g", "door", "shutter", "sdoor", "s_pasta", "s_pasta_box",
                                         "s_pasta_town"]),
    "nd_creale": ((Creale,), ["shop_bakery", "shop_food", "door_wood", "aw_brown", "aw_brown_v", "s_creali"]),
    "nd_manno": ((Tromeca, Bricko, Motomex, Schlupp),
                 ["shop_sport", "door", "s_tromeca", "s_tromeca_r", "shop_garden", "shop", "s_bricko", "s_bricko_s",
                  "s_garden", "shop_moto", "s_motomex", "s_ktn", "s_ready", "shop_blue", "door_blue", "shutter", "sdoor",
                  "win_grey", "s_schlupp", "s_metabo", "s_nolo"]),
    "nd_gravesano": ((Lidal, Vedeggia), ["shop_food", "door", "shutter", "s_lidal", "s_vedeggia", "s_vedeggia_s",
                                         "s_parking"]),
    "nd_cademario": ((Dorfladin,), ["shop_food", "door_wood", "s_dorf", "aw_green", "aw_green_v", "win_dorf", "win"]),
    "nd_moff": ((Moff,), ["shop_bakery", "door_wood", "win_wood", "s_moff"]),
}


# ------------------------------------------------------------------ the game's objects and plants
def _yaw_rot(phi):
    """rotationMatrix turning a model whose front is its local -y to face the level direction phi (radians)."""
    th = phi + math.pi / 2                       # where the model's +x goes
    c, s = math.cos(th), math.sin(th)
    return [c, s, 0.0, -s, c, 0.0, 0.0, 0.0, 1.0]


def place_objects(root, group, blds, report):
    """The game's props (TSStatics in props/<group>) and plants (forest items) of the group's buildings, standing on
    the highest paved face under them (the terrain where there is none)."""
    import magliasina_caslano as mc
    import vanilla_plants as vp
    lv = f"levels/{LEVEL_NAME}"
    lvl = os.path.join(root, lv)
    zi = bng.LevelFiles(root)
    g = kit.br.Ground(root, lv)
    objs, plants = [], []
    for b in blds:
        P_ = [(k, u, v, yaw) for k, u, v, yaw in b.props()]
        Q = [(k, u, v, s) for k, u, v, s in b.plants()]
        if not P_ and not Q:
            continue
        xy = np.array([b.F.W(u, v, 0)[:2] for _, u, v, *_ in P_ + Q])
        box = (xy[:, 0].min() - 4, xy[:, 1].min() - 4, xy[:, 0].max() + 4, xy[:, 1].max() + 4)
        tops = mc.Tops(zi, g, box=box)
        out = math.atan2(b.F.N[1], b.F.N[0])      # the frame's +v (out of the front) in level radians
        for k, u, v, yaw in P_:
            x, y = b.F.W(u, v, 0)[:2]
            z = tops(x, y)
            o = bng.tsstatic(PROPS[k], (x, y, z + 0.02), rot=_yaw_rot(out + math.radians(yaw)))
            o["__parent"] = group
            objs.append(o)
        for k, u, v, s in Q:
            x, y = b.F.W(u, v, 0)[:2]
            plants.append((PLANTS[k][0], float(x), float(y), float(tops(x, y)) - 0.05, float(np.random.default_rng(
                int(abs(x * 7 + y))).uniform(0, 2 * math.pi)), float(s)))
    if objs:
        f = os.path.join(lvl, "main", "MissionGroup", "props", group, "items.level.json")
        old = open(f).read()
        tmp = f + ".tmp"
        with open(tmp, "w") as fo:
            fo.write(old if old.endswith("\n") else old + "\n")
            for o in objs:
                fo.write(json.dumps(o, separators=(",", ":")) + "\n")
        os.replace(tmp, f)
    report["props"] = report.get("props", 0) + len(objs)
    if plants:
        st = vp.write_items(lvl, plants)
        report["plants"] = {k: report.get("plants", {}).get(k, 0) + v for k, v in st.items()} | \
            {k: v for k, v in report.get("plants", {}).items() if k not in st}


def negozi_d_step(root, report=None):
    """Finish step: every group of GROUPS (see the module doc)."""
    rep = {}
    for group, (blds, cells) in GROUPS.items():
        if not any(here(*B.F.W(0, 0, 0)[:2]) for B in blds):       # a Ticino zone: only its own villages
            continue
        r = {}
        tmp = (report + "." + group) if report else None
        kit.run_step(group, blds, lambda cells=cells: textures(cells), root, tmp)
        if tmp and os.path.exists(tmp):
            r = json.load(open(tmp))
            os.remove(tmp)
        place_objects(root, group, [B() for B in blds], r)
        rep[group] = r
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return 0
