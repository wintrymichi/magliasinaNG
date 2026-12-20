"""The shops of Novaggio by hand (v3.4, 2026-12-20, michi: "anche tutti i negozi"; group A of the shop list,
/mnt/project-files/negozi_tutti/lista.md): the twelve shops, the post office and the bank of the village that OSM
records on the Swiss side and no other step has made by hand.

Up to here they were shopfronts.py's generic fronts: the house as buildings_mesh drew it (its colour from the
orthophoto, painted openings) with a sign and an awning laid on the façade by rule, a shop window wherever the
house had painted "shop" openings (the post office, a private house, had two big black shop fronts). The open street
photos (Mapillary 2019 panoramas, CC BY-SA 4.0, draft release foto-negozi-novaggio; whole panoramas turned towards
each shop) show what they really are; the four in the lanes west of the church (pharmacy, butcher, Crai, the
bakery's back) have no photo, only the SWISSIMAGE orthophoto, and are dressed as the village's other shops:

- the hairdresser in the white house on the church square: a wide shop window with a grey plinth, a glazed door,
  a wooden bench, one of the village's murals high on the corner;
- the bakery in the yellow house beside it: green shutters, a dark wooden shop front with its name, a mural, two
  wooden planters;
- the florist under the "NOVAGGIO i murales" board of the orange house on the car park, its door open, the garage
  door beside it, pots by the door;
- the grocery Malcantòn in the narrow orange house of the row opposite the Belcantone: a white glazed double door
  with its small sign, the wooden house door beside it;
- the computer shop and the hairdresser Mimosa further up the lane: beige houses with barred windows and a painted
  plaque by the door, white plastic chairs;
- the post office: the salmon house by the Via Cantonale with a grey plinth, barred windows, the yellow plates over
  its door and a notice board, NOT a shop front;
- the Raiffeisen bank: the pink house at the junction, a light band on the ground floor, the round-headed entrance
  under a glass canopy, the red letters, a cash machine in the wall;
- the garage on the road to Curio: three wide doors, the white sign;
- the pharmacy (green cross), the butcher (red awning), the Crai (KRAI, as breno.py's) in the lanes.

Every name is a parody (michi 2026-12-18), the same as shopfronts gave them: Farmacia Lemo, Fratelle Frulli, KRAI,
Sciolle, Malcontòn, Green Web Solutians, Mimoso, LA PASTA, RAIFFBEISEN.

How: the houses are re-skinned as novaggio_centro.py does it (its functions): the plaster faces of each house are
taken out of the merged building shapes within the house's outline and drawn again in the photo's colour, the
painted openings and facade_relief / house_extras / shopfronts' pieces there go, and windows with frames, sills and
shutters are laid by floors on every free wall. On the shop's wall the ground floor is left to the shop front drawn
here (windows with their interiors, doors, signs, awnings, plates, plinth). What stands outside (benches, planters,
chairs, flower pots) is the game's own models (Italy's street clutter, as street_life.py places them).

A finishing step (after curio_bedigliora); alone: python build_level.py --finish negozi_novaggio.
Not idempotent: it refuses a level that has its shapes already.
"""
import json, math, os, shutil, time, zipfile
import numpy as np
import shapely
from shapely.geometry import Polygon
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
import da_renato as dr
import novaggio_centro as nc
from config import LEVEL_NAME

GROUP = "negozi_novaggio"
OSM_IDS = ("n1979290628", "n1979291047", "n1979291004", "n1979291328", "n1979294900", "n1979295267", "n9979931913",
           "n13305345993", "n1979295667", "n1979287781", "n1979295722", "n1979291523")   # shopfronts.HANDMADE
INTER_B, INTER_BL = nc.INTER_B, nc.INTER_BL
SERIF = nc.SERIF
SHOP_CUT_R = 7.0        # m round a shop front: shopfronts' pieces (awnings, boards, pots) there go
SHOP_FLOOR = 3.2        # m over the ground: the shop's own ground floor (no house windows there)
STONE_TO_PLASTER = ("mimosa",)   # houses the level drew in stone that the photos show rendered

IT = "/levels/italy/art/shapes/buildings"
IM = "/levels/italy/art/shapes/misc"
FRONT_Y = -math.pi / 2
MODELS = {                                     # street_life.MODELS: shape, its front (radians from local +x)
    "bench": (f"{IT}/italy_clutter_pwood_bench.DAE", FRONT_Y),
    "chair": (f"{IT}/italy_clutter_plastic_chair_a.DAE", FRONT_Y),
    "planter": (f"{IM}/italy_planter_square_2.dae", 0.0),
    "pot": (f"{IM}/italy_planter_round_1.dae", 0.0),
    "tree_pot": (f"{IT}/italy_city_tree_pot_wplant.dae", 0.0),
    "post_box": (f"{IT}/italy_clutter_mailboxstand.DAE", FRONT_Y),
    "bin": (f"{IT}/italy_clutter_metal_bin.DAE", 0.0),
}

# ------------------------------------------------------------------ the shops (level coordinates)
# a, b: the wall's foot line (from the building meshes); out: its outward normal; u: metres from a along a -> b.
# house: (u0, u1, depth, wall rgb, shutter rgb or None, frame rgb): the part of the house re-skinned.
# front: the pieces of the shop front, drawn here (see Front.draw).
SHOPS = [
    dict(key="farmacia", name="Farmacia Lemo", a=(-1115.1, 2017.3), b=(-1100.0, 2022.8), out=(0.34, -0.94),
         house=(0.0, 15.6, 11.0, (238, 236, 228), (96, 112, 104), (238, 238, 232)),
         front=[("plinth", 0.3, 15.3, 0.6, (176, 174, 168)),
                ("window", 4.4, 3.0, 2.0, 0.55, "in_pharmacy", (60, 64, 66)),
                ("door", 6.9, 1.3, 2.4, "door_glass", (60, 64, 66)),
                ("window", 9.3, 2.0, 2.0, 0.55, "in_pharmacy", (60, 64, 66)),
                ("fascia", 6.8, 7.6, 0.55, 2.75, "sign_farmacia", (30, 140, 70)),
                ("blade", 10.8, 3.2, "cross", 0.7)],
         props=[("pot", 3.0, 0.7), ("pot", 10.6, 0.7)]),
    dict(key="macelleria", name="Fratelle Frulli", a=(-1079.0, 2033.2), b=(-1073.9, 2039.3), out=(0.77, -0.64),
         house=(0.0, 7.9, 9.0, (226, 212, 184), (112, 76, 54), (236, 234, 226)),
         front=[("window", 2.6, 2.8, 1.9, 0.6, "in_butcher", (120, 30, 30)),
                ("door", 4.9, 1.1, 2.3, "door_glass", (120, 30, 30)),
                ("fascia", 3.6, 4.8, 0.45, 3.15, "sign_macelleria", (250, 248, 240)),
                ("awning", 3.6, 4.6, 1.2, 2.45, "aw_red")],
         props=[]),
    dict(key="crai", name="KRAI", a=(-1071.9, 2035.1), b=(-1065.0, 2026.8), out=(0.766, 0.643),
         house=(0.0, 10.8, 10.0, (234, 224, 198), (74, 112, 84), (238, 238, 232)),
         front=[("window", 2.6, 2.6, 2.0, 0.5, "in_grocery", (200, 30, 40)),
                ("door", 4.6, 1.2, 2.4, "door_glass", (200, 30, 40)),
                ("window", 6.6, 2.2, 2.0, 0.5, "in_grocery", (200, 30, 40)),
                ("fascia", 4.6, 6.2, 0.5, 3.15, "sign_krai", None),
                ("awning", 4.6, 6.0, 1.3, 2.5, "aw_green")],
         props=[("bin", 8.4, 0.6)]),
    dict(key="panetteria", name="Sciolle", a=(-1061.9, 2066.3), b=(-1073.7, 2039.2), out=(0.92, -0.40),
         house=(0.0, 10.5, 10.0, (242, 204, 36), (58, 96, 76), (240, 240, 234)),
         front=[("plinth", 0.2, 10.3, 0.45, (168, 166, 160)),
                ("window", 2.2, 2.4, 1.9, 0.5, "in_bakery", (64, 44, 32)),
                ("door", 4.1, 1.1, 2.4, "door_wood_glass", (64, 44, 32)),
                ("fascia", 3.0, 4.2, 0.55, 2.6, "sign_sciolle", (64, 44, 32)),
                ("mural", 6.2, 1.5, 1.1, 1.3, "mural_lake")],
         props=[("planter", 1.0, 0.7), ("planter", 6.9, 0.7)]),
    dict(key="parrucchiere", name="Coiffeur Sandro", a=(-1058.5, 2078.8), b=(-1057.0, 2068.4), out=(0.99, 0.14),
         house=(0.0, 10.6, 9.0, (242, 240, 234), None, (238, 238, 232)),
         front=[("plinth", 0.2, 10.4, 0.9, (172, 172, 168)),
                ("window", 8.0, 3.0, 1.7, 0.75, "in_hair", (236, 236, 232)),
                ("door", 5.9, 1.0, 2.3, "door_glass", (236, 236, 232)),
                ("plaque", 4.9, 0.9, 0.5, 1.9, "sign_sandro"),
                ("mural", 9.6, 1.4, 1.0, 5.4, "mural_village")],
         props=[("bench", 4.3, 0.55)]),
    dict(key="fiorista", name="Fiori e Piante", a=(-1040.5, 2091.0), b=(-1035.6, 2085.2), out=(-0.77, -0.64),
         house=(0.0, 7.6, 8.0, (232, 142, 56), (126, 76, 52), (236, 232, 222)),
         front=[("plinth", 0.2, 7.4, 0.5, (160, 156, 150)),
                ("plaque", 0.9, 0.5, 0.35, 1.7, "plate_blue"),
                ("door", 3.0, 2.4, 2.3, "garage_wood", (236, 232, 222)),
                ("door", 5.6, 1.1, 2.3, "door_open_flowers", (236, 232, 222)),
                ("mural", 3.6, 3.8, 0.9, 3.3, "murales"),
                ("plaque", 5.6, 1.3, 0.35, 2.45, "sign_fiori")],
         props=[("pot", 6.6, 0.6), ("pot", 7.1, 0.9), ("tree_pot", 4.6, 0.9)]),
    dict(key="malcanton", name="Malcontòn", a=(-1033.0, 2081.5), b=(-1037.0, 2078.1), out=(-0.64, 0.77),
         house=(0.0, 5.2, 9.0, (216, 98, 44), (126, 84, 58), (236, 232, 222)),
         front=[("window", 0.9, 1.0, 1.3, 0.9, "win_dark", (236, 236, 232)),
                ("door", 2.3, 1.3, 2.3, "door_white_double", (236, 236, 232)),
                ("door", 3.7, 0.9, 2.2, "door_wood", (236, 232, 222)),
                ("plaque", 2.3, 1.6, 0.4, 2.45, "sign_malcanton")],
         props=[]),
    dict(key="greenweb", name="Green Web Solutians", a=(-1023.5, 2095.8), b=(-1029.3, 2087.6), out=(-0.82, 0.57),
         house=(0.0, 10.0, 8.0, (202, 180, 152), (110, 72, 50), (232, 230, 222)),
         front=[("door", 4.3, 1.0, 2.2, "door_wood", (232, 230, 222)),
                ("plaque", 5.4, 0.8, 0.55, 1.2, "sign_greenweb"),
                ("bars", 6.9, 1.1, 1.3, 0.9)],
         props=[("chair", 8.2, 0.6)]),
    dict(key="mimosa", name="Mimoso", a=(-1007.7, 2117.5), b=(-1002.8, 2124.5), out=(-0.82, 0.57),
         house=(0.0, 8.5, 8.0, (224, 198, 152), (150, 118, 96), (232, 230, 222)),
         front=[("bars", 1.4, 1.0, 1.2, 0.9),
                ("door", 3.2, 0.95, 2.2, "door_glass", (130, 70, 40)),
                ("plaque", 4.2, 0.7, 0.9, 1.0, "sign_mimoso"),
                ("bars", 5.8, 1.0, 1.2, 0.9)],
         props=[]),
    dict(key="posta", name="LA PASTA", a=(-986.1, 2039.0), b=(-992.5, 2027.9), out=(0.87, -0.50),
         house=(0.0, 12.8, 10.0, (238, 204, 170), None, (236, 236, 232)),
         front=[("plinth", 0.2, 12.6, 0.8, (150, 150, 148)),
                ("door", 11.0, 1.1, 2.3, "door_glass", (220, 130, 40)),
                ("plaque", 9.9, 0.55, 0.35, 2.45, "posta_plate"),
                ("plaque", 11.0, 0.55, 0.35, 2.5, "posta_plate"),
                ("plaque", 10.1, 0.4, 0.6, 1.3, "posta_hours"),
                ("bars", 8.2, 1.4, 1.2, 1.0),
                ("bars", 5.4, 1.4, 1.2, 1.0),
                ("bars", 2.4, 1.4, 1.2, 1.0),
                ("board", 3.0, 1.6, 1.0, 1.1, 1.2, "notice")],
         props=[("post_box", 12.4, 0.6)]),
    dict(key="raiffeisen", name="RAIFFBEISEN", a=(-986.5, 2002.5), b=(-977.0, 1995.8), out=(0.57, 0.82),
         house=(0.0, 11.6, 12.0, (226, 178, 176), (92, 62, 48), (236, 234, 228)),
         front=[("band", 0.2, 11.4, 3.2, (226, 214, 196)),
                ("arch", 6.4, 1.9, 2.5, "door_glass"),
                ("canopy", 6.4, 3.4, 1.5, 2.95),
                ("letters", 6.4, 3.6, 0.5, 3.35, "raiff_letters"),
                ("plaque", 9.3, 1.0, 0.3, 2.7, "led"),
                ("plaque", 3.2, 0.8, 1.1, 0.9, "atm"),
                ("bars", 4.6, 1.1, 1.3, 1.0),
                ("bars", 8.9, 1.1, 1.3, 1.0)],
         props=[]),
    dict(key="officina", name="Garage Lemo", a=(-827.2, 1931.2), b=(-836.6, 1937.8), out=(-0.57, -0.82),
         house=(-4.6, 12.3, 11.0, (216, 198, 168), None, (232, 230, 222)),
         front=[("door", 1.6, 2.6, 2.7, "garage_glass", (90, 92, 96)),
                ("door", 4.6, 2.6, 2.7, "garage_glass", (90, 92, 96)),
                ("door", 7.6, 2.6, 2.7, "garage_glass", (90, 92, 96)),
                ("plaque", 4.6, 3.0, 0.75, 2.95, "sign_garage"),
                ("door", 10.2, 1.0, 2.2, "door_glass", (90, 92, 96))],
         props=[]),
]


# ------------------------------------------------------------------ textures
def _font(p, px):
    return dr._font(p, px)


def _shelves(w, h, rng, back, items, rows=3, top=0.18):
    """A shop's inside seen through its window: ceiling lights, shelves with goods."""
    im = Image.new("RGB", (w, h), back)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, int(h * top)], fill=(226, 226, 220))
    for x in range(10, w, 60):
        d.rectangle([x, int(h * top * 0.4), x + 34, int(h * top * 0.6)], fill=(255, 255, 246))
    for r in range(rows):
        y = int(h * (top + 0.2 + (0.78 - top) * r / rows))
        d.rectangle([0, y, w, y + 5], fill=(176, 176, 170))
        for i in range(w // 10):
            x = int(rng.integers(0, w))
            c = items[int(rng.integers(0, len(items)))]
            hh = int(rng.integers(12, 30))
            d.rectangle([x, y - hh, x + int(rng.integers(6, 14)), y], fill=c)
    return im


def _glass_over(im, sky=40):
    """Reflections over a shop window's inside: a darker glass and two light streaks."""
    a = np.asarray(im, np.float32) * 0.72 + 12
    w, h = im.size
    y, x = np.mgrid[0:h, 0:w]
    streak = ((x - y * 0.5) % (w * 0.9) < w * 0.12).astype(np.float32) * sky
    a += streak[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _door(w, h, frame, glass=True, wood=None, rng=None):
    im = Image.new("RGB", (w, h), frame)
    d = ImageDraw.Draw(im)
    if wood is not None:
        d.rectangle([8, 8, w - 9, h - 9], fill=wood)
        for k in range(3):
            y0 = 20 + k * (h - 40) // 3
            d.rectangle([20, y0, w - 21, y0 + (h - 40) // 3 - 14], outline=tuple(int(c * 0.75) for c in wood), width=4)
    if glass:
        gi = Image.new("RGB", (w - 28, int(h * (0.62 if wood is not None else 0.92))), (56, 64, 72))
        gd = ImageDraw.Draw(gi)
        gd.polygon([(0, 0), (gi.size[0] // 3, 0), (0, gi.size[1] // 2)], fill=(90, 102, 116))
        im.paste(gi, (14, 14))
    d.rectangle([w - 30, h // 2, w - 22, h // 2 + 30], fill=(190, 190, 186))
    return im


def textures():
    rng = np.random.default_rng(1979)
    files = {}
    nf, _ = nc.textures()
    files["t_neg_shutter.png"] = nf["t_nov_shutter.png"]
    files["t_neg_glass.png"] = nf["t_nov_glass.png"]
    files["t_neg_white.png"] = nf["t_nov_white.png"]
    A = dr.Atlas(4096)
    # --- shop insides (seen through the windows)
    meds = [(240, 240, 236), (30, 150, 80), (230, 60, 60), (60, 120, 200), (250, 220, 120), (200, 200, 230)]
    A.put("in_pharmacy", _glass_over(_shelves(600, 400, rng, (236, 240, 236), meds, rows=4)))
    im = Image.new("RGB", (600, 380), (232, 232, 226))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 600, 70], fill=(220, 220, 214))
    d.rectangle([0, 230, 600, 380], fill=(246, 246, 246))           # the counter
    d.rectangle([0, 230, 600, 250], fill=(170, 30, 30))
    for i in range(16):
        x = 10 + i * 37
        d.ellipse([x, 250, x + 30, 280], fill=(190 + int(rng.integers(0, 40)), 70, 70))
    for i in range(6):                                              # hams hanging
        x = 40 + i * 95
        d.line([(x + 14, 70), (x + 14, 100)], fill=(80, 80, 80), width=3)
        d.ellipse([x, 100, x + 30, 170], fill=(150, 60, 50))
    A.put("in_butcher", _glass_over(im))
    food = [(220, 60, 40), (250, 170, 30), (90, 160, 60), (240, 230, 200), (60, 90, 170), (200, 120, 60), (250, 250, 240)]
    A.put("in_grocery", _glass_over(_shelves(600, 400, rng, (230, 228, 220), food, rows=4)))
    im = Image.new("RGB", (560, 400), (226, 214, 190))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 560, 60], fill=(214, 204, 184))
    for r in range(3):
        y = 90 + r * 70
        d.rectangle([0, y + 40, 560, y + 46], fill=(120, 84, 56))
        for i in range(12):
            x = 8 + i * 46
            d.ellipse([x, y + 10, x + 38, y + 42], fill=(196 - 20 * (i % 3), 140 - 10 * (i % 2), 70))
    d.rectangle([0, 310, 560, 400], fill=(110, 76, 50))
    A.put("in_bakery", _glass_over(im))
    im = Image.new("RGB", (600, 340), (150, 196, 170))               # the green-tinted window of the hairdresser
    d = ImageDraw.Draw(im)
    for i in range(3):
        x = 60 + i * 180
        d.rectangle([x, 60, x + 90, 190], fill=(210, 230, 224), outline=(120, 120, 120), width=4)   # mirrors
        d.rectangle([x + 20, 200, x + 70, 290], fill=(40, 40, 44))                                   # chairs
    d.rectangle([0, 300, 600, 340], fill=(110, 150, 130))
    A.put("in_hair", _glass_over(im, 30))
    im = Image.new("RGB", (220, 300), (230, 228, 220))
    d = ImageDraw.Draw(im)
    for y in range(0, 300, 8):
        d.line([(0, y), (220, y + 4)], fill=(210, 208, 200), width=2)
    d.rectangle([0, 0, 219, 299], outline=(236, 236, 232), width=10)
    d.line([(110, 0), (110, 300)], fill=(236, 236, 232), width=6)
    A.put("win_lace", im)
    A.put("win_dark", _glass_over(Image.new("RGB", (200, 180), (60, 64, 70))))
    # --- doors
    A.put("door_glass", _door(200, 440, (90, 92, 96)))
    A.put("door_wood", _door(180, 420, (90, 62, 40), glass=False, wood=(110, 74, 46)))
    A.put("door_wood_glass", _door(200, 440, (64, 44, 32), glass=True, wood=(96, 66, 42)))
    im = Image.new("RGB", (260, 440), (240, 240, 236))
    d = ImageDraw.Draw(im)
    for x0 in (14, 136):
        d.rectangle([x0, 14, x0 + 110, 300], fill=(70, 80, 90))
        d.rectangle([x0 + 10, 320, x0 + 100, 420], outline=(220, 220, 216), width=6)
        d.rectangle([x0 + 20, 60, x0 + 90, 140], fill=(250, 250, 250))          # notices taped on
    A.put("door_white_double", im)
    im = Image.new("RGB", (220, 440), (226, 222, 214))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 210, 440], fill=(40, 36, 32))                        # an open door, dark inside
    for i in range(10):                                                       # buckets of flowers
        x = 18 + (i % 5) * 38
        y = 300 + (i // 5) * 60
        d.rectangle([x, y, x + 30, y + 50], fill=(230, 230, 230))
        for k in range(5):
            c = [(220, 40, 80), (250, 200, 40), (240, 240, 250), (200, 90, 200), (250, 120, 40)][(i + k) % 5]
            d.ellipse([x - 4 + k * 7, y - 22 + (k % 2) * 6, x + 8 + k * 7, y - 10 + (k % 2) * 6], fill=c)
    A.put("door_open_flowers", im)
    im = Image.new("RGB", (480, 460), (112, 74, 48))
    d = ImageDraw.Draw(im)
    for x in range(0, 480, 24):
        d.line([(x, 0), (x, 460)], fill=(92, 60, 40), width=3)
    A.put("garage_wood", im)
    im = Image.new("RGB", (480, 450), (86, 88, 92))
    d = ImageDraw.Draw(im)
    for k in range(5):
        y = 10 + k * 88
        d.rectangle([10, y, 470, y + 80], fill=(110, 112, 116))
        if k == 1:
            for j in range(4):
                d.rectangle([20 + j * 115, y + 12, 120 + j * 115, y + 68], fill=(54, 62, 70))
    A.put("garage_glass", im)
    # --- signs (parodies)
    def board(text, w, h, bg, fg, font, px, sub=None, sub_px=None, outline=None):
        im = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(im)
        if outline:
            d.rectangle([0, 0, w - 1, h - 1], outline=outline, width=max(4, h // 25))
        if sub:
            dr._ctext(d, (0, 0, w, int(h * 0.64)), text, _font(font, px), fg)
            dr._ctext(d, (0, int(h * 0.6), w, h), sub, _font(INTER_B, sub_px), fg)
        else:
            dr._ctext(d, (0, 0, w, h), text, _font(font, px), fg)
        return im
    A.put("sign_farmacia", board("FARMACIA LEMO", 1400, 100, (30, 140, 70), (255, 255, 255), INTER_B, 70))
    im = Image.new("RGB", (200, 200), (34, 40, 38))
    d = ImageDraw.Draw(im)
    d.rectangle([70, 14, 129, 185], fill=(30, 210, 90))
    d.rectangle([14, 70, 185, 129], fill=(30, 210, 90))
    A.put("cross", im)
    A.put("sign_macelleria", board("MACELLERIA", 1000, 110, (250, 248, 240), (150, 24, 24), SERIF, 64,
                                   "Fratelle Frulli", 30, outline=(150, 24, 24)))
    im = Image.new("RGB", (1200, 120), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1200, 120], fill=(250, 250, 250))
    d.rectangle([0, 96, 1200, 120], fill=(0, 140, 70))
    dr._ctext(d, (0, 0, 1200, 96), "KRAI", _font(INTER_BL, 80), (214, 20, 30))
    A.put("sign_krai", im)
    A.put("sign_sciolle", board("PANETTERIA  Sciolle", 900, 120, (64, 44, 32), (236, 200, 130), SERIF, 66))
    A.put("sign_sandro", board("Coiffeur", 360, 200, (250, 250, 246), (30, 30, 30), SERIF, 70, "Sandro", 52,
                               outline=(40, 40, 40)))
    A.put("plate_blue", board("i", 120, 84, (30, 80, 170), (255, 255, 255), SERIF, 60))
    A.put("sign_fiori", board("Fiori e Piante", 520, 140, (250, 246, 236), (40, 120, 60), SERIF, 70,
                              outline=(40, 120, 60)))
    A.put("sign_malcanton", board("Malcontòn", 640, 160, (40, 90, 50), (250, 240, 200), SERIF, 84, "alimentari", 34))
    im = Image.new("RGB", (400, 280), (240, 220, 40))
    a = np.asarray(im, np.float32)
    x = np.linspace(0, 1, 400)[None, :, None]
    a = a * (1 - x * 0.5) + np.array([120, 200, 60]) * x * 0.5
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 20, 400, 150), "Green Web", _font(INTER_B, 56), (30, 70, 30))
    dr._ctext(d, (0, 150, 400, 250), "Solutians", _font(INTER_B, 44), (30, 70, 30))
    A.put("sign_greenweb", im)
    im = Image.new("RGB", (280, 360), (250, 226, 110))
    d = ImageDraw.Draw(im)
    for i in range(14):
        cx, cy = int(rng.integers(20, 260)), int(rng.integers(200, 340))
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(250, 200, 20))
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(240, 120, 150))
    dr._ctext(d, (0, 30, 280, 150), "Mimoso", _font(SERIF, 66), (180, 40, 100))
    dr._ctext(d, (0, 140, 280, 190), "parrucchiera", _font(INTER_B, 26), (120, 60, 40))
    A.put("sign_mimoso", im)
    im = Image.new("RGB", (220, 140), (255, 204, 0))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 10, 220, 90), "LA PASTA", _font(INTER_BL, 40), (20, 20, 20))
    d.ellipse([90, 92, 130, 132], outline=(220, 0, 20), width=6)
    A.put("posta_plate", im)
    im = Image.new("RGB", (160, 240), (250, 250, 246))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 160, 40], fill=(255, 204, 0))
    for k in range(7):
        d.line([(16, 60 + k * 24), (144, 60 + k * 24)], fill=(80, 80, 80), width=3)
    A.put("posta_hours", im)
    im = Image.new("RGB", (400, 260), (236, 236, 232))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 390, 250], fill=(60, 70, 80))
    for k in range(5):
        x, y = int(rng.integers(20, 300)), int(rng.integers(20, 180))
        d.rectangle([x, y, x + 70, y + 60], fill=(250, 250, 246))
    A.put("notice", im)
    im = Image.new("RGB", (1400, 200), (226, 214, 196))          # on the light band of the ground floor
    dr._ctext(ImageDraw.Draw(im), (0, 0, 1400, 200), "RAIFFBEISEN", _font(INTER_B, 150), (220, 20, 30))
    A.put("raiff_letters", im)
    im = Image.new("RGB", (400, 120), (20, 20, 22))
    dr._ctext(ImageDraw.Draw(im), (0, 0, 400, 120), "+ 12°", _font(INTER_B, 80), (255, 40, 30))
    A.put("led", im)
    im = Image.new("RGB", (200, 280), (200, 202, 204))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 30, 170, 120], fill=(30, 60, 90))
    d.rectangle([40, 140, 160, 200], fill=(70, 72, 76))
    d.rectangle([60, 220, 140, 232], fill=(20, 20, 20))
    d.rectangle([0, 0, 200, 16], fill=(220, 20, 30))
    A.put("atm", im)
    A.put("sign_garage", board("GARAGE LEMO", 800, 230, (250, 250, 250), (20, 70, 160), INTER_BL, 92, "auto  riparazioni",
                               40, outline=(20, 70, 160)))
    # --- murals (the village of "i murales"): painted landscapes in a frame
    def mural(w, h, sky, hills, lake=None, frame=(236, 226, 196)):
        im = Image.new("RGB", (w, h), sky)
        d = ImageDraw.Draw(im)
        for i, c in enumerate(hills):
            y0 = int(h * (0.45 + 0.12 * i))
            pts = [(0, h)] + [(x, y0 - int(30 * math.sin(x / w * 6 + i))) for x in range(0, w + 20, 20)] + [(w, h)]
            d.polygon(pts, fill=c)
        if lake:
            d.rectangle([0, int(h * 0.75), w, h], fill=lake)
        d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=max(6, w // 40))
        return im.filter(ImageFilter.GaussianBlur(1.2))
    A.put("mural_lake", mural(420, 300, (150, 190, 230), [(90, 120, 150), (70, 110, 80)], lake=(70, 130, 190)))
    A.put("mural_village", mural(420, 300, (190, 210, 230), [(110, 130, 120), (200, 170, 130)]))
    A.put("mural_sky", mural(280, 420, (110, 160, 220), [(236, 236, 240)], frame=(214, 190, 100)))
    im = Image.new("RGB", (1200, 280), (236, 224, 196))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1199, 279], outline=(170, 70, 60), width=10)
    dr._ctext(d, (20, 10, 800, 170), "NOVAGGIO", _font(SERIF, 130), (176, 60, 54))
    dr._ctext(d, (20, 160, 800, 270), "i murales", _font(INTER_B, 80), (40, 40, 40))
    d.ellipse([850, 50, 1160, 240], fill=(250, 250, 250), outline=(120, 120, 120), width=4)
    A.put("murales", im)
    # awning cloths: plain with a valance
    for name, c1, c2 in (("aw_red", (170, 26, 30), (240, 236, 226)), ("aw_green", (0, 120, 64), (250, 250, 246))):
        im = Image.new("RGB", (512, 256), c1)
        d = ImageDraw.Draw(im)
        for x in range(0, 512, 64):
            d.rectangle([x, 0, x + 31, 255], fill=c2)
        A.put(name, im)
    files["t_neg_atlas.png"] = A.im.convert("RGB")
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_neg_shutter", color_map=f"{L}/t_neg_shutter.png", roughness=0.6, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_neg_glass", color_map=f"{L}/t_neg_glass.png", roughness=0.08, metallic=0.5,
                     ground_type="METAL"),
        bng.material("mp_neg_white", color_map=f"{L}/t_neg_white.png", roughness=0.7, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_neg_atlas", color_map=f"{L}/t_neg_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_neg_cloth", color_map=f"{L}/t_neg_atlas.png", roughness=0.85, double_sided=True,
                     ground_type="METAL"),
    ]


# ------------------------------------------------------------------ one shop
class Front:
    """A shop's wall: plane (o, s, n) with s to the right of a viewer outside, positions u from a along a -> b."""

    def __init__(self, cfg, gz, d_wall=None):
        self.cfg = cfg
        a, b = np.asarray(cfg["a"], float), np.asarray(cfg["b"], float)
        e = np.asarray(cfg["out"], float)
        e /= np.linalg.norm(e)
        self.e, self.a = e, a
        self.dir = (b - a) / np.linalg.norm(b - a)
        r = np.array([-e[1], e[0]])
        self.sg = 1.0 if self.dir @ r >= 0 else -1.0
        dw = float(a @ e) if d_wall is None else d_wall
        o = a + e * (dw - a @ e)
        self.pl = (np.array([o[0], o[1], 0.0]), np.array([r[0], r[1], 0.0]), np.array([e[0], e[1], 0.0]))
        self.gz = gz

    def s(self, u):
        return u * self.sg

    def world(self, u, off=0.0):
        o, s, n = self.pl
        return o[:2] + s[:2] * self.s(u) + n[:2] * off

    def zg(self, u):
        p = self.world(u, 0.6)
        return self.gz(p[0], p[1]) - 0.1

    def house_poly(self):
        u0, u1, depth = self.cfg["house"][:3]
        P = [self.a + self.dir * u0 + self.e * 0.9, self.a + self.dir * u1 + self.e * 0.9,
             self.a + self.dir * u1 - self.e * depth, self.a + self.dir * u0 - self.e * depth]
        return Polygon(P)

    def span(self):
        """s range and top of the ground floor the shop front takes (no house windows there)."""
        us = []
        for p in self.cfg["front"]:
            if p[0] in ("plinth", "band"):
                continue
            if p[0] == "mural" and p[4] > 3.0:
                continue
            u, w = p[1], p[2]
            us += [self.s(u - w / 2), self.s(u + w / 2)]
        if not us:
            return None
        return min(us) - 0.35, max(us) + 0.35

    # -------------------------------------------------------------- the pieces
    def draw(self, m, d, A):
        pl = self.pl
        for p in self.cfg["front"]:
            k = p[0]
            if k == "plinth":
                _, u0, u1, h, col = p
                z = min(self.zg(u0), self.zg(u1))
                a, b = sorted((self.s(u0), self.s(u1)))
                m.wbox("mp_neg_white", pl, a, b, z - 0.4, z + h, 0.0, 0.03, col, skip=("bot",))
            elif k == "band":
                _, u0, u1, h, col = p
                z = min(self.zg(u0), self.zg(u1))
                a, b = sorted((self.s(u0), self.s(u1)))
                m.wbox("bld_plaster", pl, a, b, z - 0.4, z + h, 0.0, 0.025, nc.tone(col), tile=3.0, skip=("bot",))
            elif k == "window":
                _, u, w, h, z0, cell, fcol = p
                self.window(m, d, A, u, w, h, z0, cell, fcol)
            elif k == "door":
                _, u, w, h, cell, fcol = p
                z = self.zg(u)
                c = self.s(u)
                d.wquad("mp_neg_atlas", pl, c - w / 2, c + w / 2, z, z + h, 0.035, (255, 255, 255), uv=A.uv(cell))
                for s0, s1, z0, z1 in ((c - w / 2 - 0.1, c - w / 2, z, z + h + 0.1), (c + w / 2, c + w / 2 + 0.1, z, z + h + 0.1),
                                       (c - w / 2, c + w / 2, z + h, z + h + 0.1)):
                    m.wbox("mp_neg_white", pl, s0, s1, z0, z1, 0.0, 0.07, fcol, skip=("bot",) if z0 > z else ())
                m.wbox("mp_neg_white", pl, c - w / 2 - 0.1, c + w / 2 + 0.1, z - 0.15, z + 0.02, 0.0, 0.3,
                       (160, 158, 152))                                                   # the granite step
            elif k == "fascia":
                _, u, w, h, z0, cell, board = p
                z = self.zg(u) + z0
                c = self.s(u)
                if board is not None:
                    m.wbox("mp_neg_white", pl, c - w / 2 - 0.06, c + w / 2 + 0.06, z - 0.06, z + h + 0.06, 0.0, 0.08, board)
                d.wquad("mp_neg_atlas", pl, c - w / 2, c + w / 2, z, z + h, 0.09, (255, 255, 255), uv=A.uv(cell))
            elif k == "plaque":
                _, u, w, h, z0, cell = p
                z = self.zg(u) + z0
                c = self.s(u)
                m.wbox("mp_neg_white", pl, c - w / 2 - 0.02, c + w / 2 + 0.02, z - 0.02, z + h + 0.02, 0.0, 0.03,
                       (200, 200, 196))
                d.wquad("mp_neg_atlas", pl, c - w / 2, c + w / 2, z, z + h, 0.035, (255, 255, 255), uv=A.uv(cell))
            elif k == "mural":
                _, u, w, h, z0, cell = p
                z = self.zg(u) + z0
                c = self.s(u)
                d.wquad("mp_neg_atlas", pl, c - w / 2, c + w / 2, z, z + h, 0.015, (255, 255, 255), uv=A.uv(cell))
            elif k == "letters":
                _, u, w, h, z0, cell = p
                z = self.zg(u) + z0
                c = self.s(u)
                d.wquad("mp_neg_atlas", pl, c - w / 2, c + w / 2, z, z + h, 0.05, (255, 255, 255), uv=A.uv(cell))
            elif k == "awning":
                _, u, w, dep, z0, cell = p
                self.awning(d, A, u, w, dep, self.zg(u) + z0, cell)
            elif k == "blade":
                _, u, z0, cell, size = p
                self.blade(m, d, A, u, self.zg(u) + z0, cell, size)
            elif k == "bars":
                _, u, w, h, z0 = p
                self.window(m, d, A, u, w, h, z0, None, (236, 236, 232), bars=True)
            elif k == "board":
                _, u, w, h, z0, out, cell = p
                self.board(m, d, A, u, w, h, z0, out, cell)
            elif k == "arch":
                _, u, w, h, cell = p
                self.arch(m, d, A, u, w, h, cell)
            elif k == "canopy":
                _, u, w, dep, z0 = p
                self.canopy(m, d, u, w, dep, self.zg(u) + z0)

    def window(self, m, d, A, u, w, h, z0, cell, fcol, bars=False):
        pl = self.pl
        z = self.zg(u) + z0
        c = self.s(u)
        a, b = c - w / 2, c + w / 2
        if cell is None:
            d.wquad("mp_neg_glass", pl, a, b, z, z + h, 0.015, (255, 255, 255), uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        else:
            d.wquad("mp_neg_atlas", pl, a, b, z, z + h, 0.015, (255, 255, 255), uv=A.uv(cell))
        t = 0.08 if w > 1.6 else 0.06
        for s0, s1, z0_, z1_ in ((a - t, a, z, z + h + t), (b, b + t, z, z + h + t), (a, b, z + h, z + h + t)):
            m.wbox("mp_neg_white", pl, s0, s1, z0_, z1_, 0.0, 0.06, fcol, skip=("bot",) if z0_ > z else ())
        if w > 2.4:                                    # a mullion in a wide shop window
            m.wbox("mp_neg_white", pl, c - 0.03, c + 0.03, z, z + h, 0.0, 0.05, fcol)
        m.wbox("mp_neg_white", pl, a - 0.12, b + 0.12, z - 0.06, z, 0.0, 0.12, nc.SILL)
        if bars:
            n = max(3, int(round(w / 0.13)))
            for i in range(1, n):
                x = a + w * i / n
                m.wbox("mp_neg_white", pl, x - 0.011, x + 0.011, z, z + h, 0.07, 0.092, (40, 40, 42))
            for zz in (z + 0.15, z + h - 0.15):
                m.wbox("mp_neg_white", pl, a, b, zz - 0.012, zz + 0.012, 0.065, 0.095, (40, 40, 42))

    def awning(self, d, A, u, w, dep, z, cell):
        o, s, n = self.pl
        c = self.s(u)
        u0, v0, u1, v1 = A.cells[cell]
        P = lambda ss, off, zz: o + s * ss + n * off + [0, 0, zz]
        top = [P(c - w / 2, 0.02, z + 0.65), P(c + w / 2, 0.02, z + 0.65)]
        low = [P(c - w / 2, dep, z + 0.1), P(c + w / 2, dep, z + 0.1)]
        Q = [low[0], low[1], top[1], top[0]]
        nn = np.cross(Q[1] - Q[0], Q[3] - Q[0])
        nn = nn if nn[2] > 0 else -nn
        d.quad("mp_neg_cloth", Q, nn, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (255, 255, 255))
        V = [P(c - w / 2, dep, z - 0.15), P(c + w / 2, dep, z - 0.15), low[1], low[0]]
        d.quad("mp_neg_cloth", V, n, [(u0, v0), (u1, v0), (u1, v0 + 0.15 * (v1 - v0)), (u0, v0 + 0.15 * (v1 - v0))],
               (255, 255, 255))
        for ss in (c - w / 2, c + w / 2):                                              # the arms
            d.tube("mp_neg_white", [P(ss, 0.03, z + 0.4), P(ss, dep - 0.05, z + 0.08)], 0.02, (90, 90, 92), k=5)

    def blade(self, m, d, A, u, z, cell, size):
        """A sign standing out of the wall on a bracket, seen from both sides (the pharmacy's cross)."""
        o, s, n = self.pl
        base = o + s * self.s(u)
        pl1 = (base + n * 0.0, n, -s)          # a plane across the wall, facing along +s
        pl2 = (base, -n, s)
        m.wbox("mp_neg_white", pl1, 0.0, 0.22, z + size / 2 - 0.03, z + size / 2 + 0.03, -0.03, 0.03, (120, 122, 124))
        d.wquad("mp_neg_atlas", pl1, 0.2, 0.2 + size, z, z + size, 0.012, (255, 255, 255), uv=A.uv(cell))
        d.wquad("mp_neg_atlas", pl2, -0.2 - size, -0.2, z, z + size, 0.012, (255, 255, 255), uv=A.uv(cell))
        m.wbox("mp_neg_white", pl1, 0.2, 0.2 + size, z, z + size, -0.01, 0.01, (40, 40, 40))

    def board(self, m, d, A, u, w, h, z0, out, cell):
        """A notice board on two posts, out from the wall, facing the street."""
        o, s, n = self.pl
        c = self.s(u)
        p = self.world(u, out)
        zg = self.gz(p[0], p[1]) - 0.1
        pl = (np.array([*(o[:2] + n[:2] * out), 0.0]), s, n)
        for ss in (c - w / 2 + 0.05, c + w / 2 - 0.05):
            m.wbox("mp_neg_white", pl, ss - 0.03, ss + 0.03, zg - 0.3, zg + z0 + h, -0.03, 0.03, (90, 92, 94))
        m.wbox("mp_neg_white", pl, c - w / 2, c + w / 2, zg + z0, zg + z0 + h, -0.04, 0.03, (236, 236, 232))
        d.wquad("mp_neg_atlas", pl, c - w / 2 + 0.03, c + w / 2 - 0.03, zg + z0 + 0.03, zg + z0 + h - 0.03, 0.035,
                (255, 255, 255), uv=A.uv(cell))

    def arch(self, m, d, A, u, w, h, cell):
        """The bank's round-headed entrance: glass door, a fanlight, a light stone surround."""
        pl = self.pl
        z = self.zg(u)
        c = self.s(u)
        r = w / 2
        d.wquad("mp_neg_atlas", pl, c - r, c + r, z, z + h - r * 0.2, 0.04, (255, 255, 255), uv=A.uv(cell))
        fan = [(c - r, z + h - r * 0.2)] + [(x, zz) for x, zz in nc.arch_ring(c, z + h - r * 0.2, r)[1:-1]] + \
              [(c + r, z + h - r * 0.2)]
        d.wpoly("mp_neg_glass", pl, fan, 0.04, (255, 255, 255),
                uvs=lambda q: [((x - c + r) / w, (zz - z) / (h + r)) for x, zz in q])
        outer = [(c - r - 0.18, z)] + [(c - r - 0.18, z + h - r * 0.2)] + \
                nc.arch_ring(c, z + h - r * 0.2, r + 0.18)[1:-1] + [(c + r + 0.18, z + h - r * 0.2), (c + r + 0.18, z)]
        inner = [(c - r, z)] + [(c - r, z + h - r * 0.2)] + nc.arch_ring(c, z + h - r * 0.2, r)[1:-1] + \
                [(c + r, z + h - r * 0.2), (c + r, z)]
        ring = Polygon(outer).difference(Polygon(inner))
        m.wpoly("mp_neg_white", pl, ring, 0.05, (214, 208, 196))
        m.wtri_sides("mp_neg_white", pl, outer, 0.0, 0.05, (214, 208, 196))
        m.wbox("mp_neg_white", pl, c - r - 0.3, c + r + 0.3, z - 0.15, z + 0.02, 0.0, 0.5, (170, 168, 162))

    def canopy(self, m, d, u, w, dep, z):
        """A glass canopy on two steel arms over the entrance."""
        o, s, n = self.pl
        c = self.s(u)
        P = lambda ss, off, zz: o + s * ss + n * off + [0, 0, zz]
        Q = [P(c - w / 2, dep, z), P(c + w / 2, dep, z), P(c + w / 2, 0.03, z + 0.35), P(c - w / 2, 0.03, z + 0.35)]
        nn = np.cross(Q[1] - Q[0], Q[3] - Q[0])
        nn = nn if nn[2] > 0 else -nn
        d.quad("mp_neg_glass", Q, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))
        d.quad("mp_neg_glass", Q[::-1], -nn, [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))
        for ss in (c - w / 2 + 0.1, c, c + w / 2 - 0.1):
            m.tube("mp_neg_white", [P(ss, 0.03, z + 0.55), P(ss, dep - 0.05, z - 0.02)], 0.025, (150, 152, 156), k=5)
        m.tube("mp_neg_white", [P(c - w / 2, dep, z - 0.02), P(c + w / 2, dep, z - 0.02)], 0.03, (150, 152, 156), k=5)

    def props(self):
        out = []
        for name, u, off in self.cfg.get("props", []):
            shape, front = MODELS[name]
            p = self.world(u, off)
            z = self.gz(p[0], p[1]) - 0.1
            face = math.atan2(self.e[1], self.e[0])
            if name in ("bench", "chair", "post_box"):
                # benches and chairs stand with their backs to the wall, facing the street
                rot = bng.rot_local_x_to(face - front)
            else:
                rot = bng.rot_local_x_to(face)
            o = bng.tsstatic(shape, (float(p[0]), float(p[1]), float(z)), rot=rot, collision=True)
            o["__parent"] = GROUP
            out.append(o)
        return out


def _rename(mesh):
    out = nc.Mesh()
    for mat, L in mesh.parts.items():
        name = mat.replace("mp_nov_", "mp_neg_")
        D = out.parts.setdefault(name, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])
    return out


def _wall_offset(tris, e, line_pt, span_pts):
    """Where the house's plaster really stands along the shop wall: the outermost plaster face turned to e within
    1 m of the drawn line (the survey line and the mesh differ by a few cm)."""
    best = []
    for t in tris:
        n = np.cross(t[1] - t[0], t[2] - t[0])
        L = np.linalg.norm(n)
        if L < 1e-9 or abs(n[2]) / L > 0.1:
            continue
        n2 = n[:2] / np.linalg.norm(n[:2])
        if n2 @ e < 0.97:
            continue
        dd = float(t.mean(0)[:2] @ e)
        if abs(dd - line_pt @ e) < 1.0:
            best.append(dd)
    return float(np.max(best)) if best else None


# ------------------------------------------------------------------ the step
def negozi_novaggio_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/{GROUP}.dae", f"{lv}/{rel}/{GROUP}_decor.dae"
    if shape in zi.NameToInfo:
        print(f"{GROUP}: the level has the shapes already, nothing done", flush=True)
        return 0
    gz = nc._ground(root, lv)
    fronts = {c["key"]: Front(c, gz) for c in SHOPS}
    polys = {k: f.house_poly() for k, f in fronts.items()}
    cut_all = shapely.union_all(list(polys.values()))
    detail_zone = cut_all.buffer(0.9)
    shop_zone = shapely.union_all([shapely.Point(*f.world(0.5 * (f.cfg["house"][0] + f.cfg["house"][1]), 1.0))
                                   .buffer(SHOP_CUT_R) for f in fronts.values()])
    zmax = {k: max(f.zg(0.0), f.zg(f.cfg["house"][1])) + 5.0 for k, f in fronts.items()}
    centre = np.mean([np.asarray(c["a"]) for c in SHOPS], 0)
    radius = max(np.hypot(*(np.asarray(c["a"]) - centre)) for c in SHOPS) + 60.0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    plaster, plaster_rest, stone_rest = {}, [], []
    spolys = {k: polys[k] for k in STONE_TO_PLASTER}
    stone_all = shapely.union_all(list(spolys.values()))
    bld_files = []
    for f in zi.namelist():
        if not f.endswith("items.level.json"):
            continue
        main = f == f"{lv}/main/MissionGroup/buildings/items.level.json"
        det = any(f"/MissionGroup/{g}/" in f for g in nc.DETAIL_GROUPS)
        if not (main or det):
            continue
        shops = "/MissionGroup/props/shopfronts/" in f
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not (np.hypot(V[:, 0] - centre[0], V[:, 1] - centre[1]) < radius).any():
                continue
            if main:
                bld_files.append((sn, pos))
                got, rest = nc.plaster_of(s, pos, polys, cut_all)
                for k, L in got.items():
                    plaster.setdefault(k, []).extend(("bld_plaster-mat", t) for t in L)
                plaster_rest.extend(rest)
                # the stone faces of the houses that are rendered in the photos: taken as plaster, the rest of a
                # clipped stone face drawn again in stone
                s_st = s.replace('material="bld_plaster-mat"', 'material="x_plaster-mat"').replace(
                    'material="bld_stone-mat"', 'material="bld_plaster-mat"')
                got, rest = nc.plaster_of(s_st, pos, spolys, stone_all)
                for k, L in got.items():
                    plaster.setdefault(k, []).extend(("bld_plaster-mat", t) for t in L)
                stone_rest.extend(rest)
                s2, nrem = nc._cut_mats(s, pos, lambda P, mat: nc.touches(P, cut_all, mat), nc.WALL_MATS)
                s2, nst = nc._cut_mats(s2, pos, lambda P, mat: nc.touches(P, stone_all, "bld_plaster-mat"),
                                       ("bld_stone-mat",))
                nrem += nst
            else:
                if shops:
                    zcap = max(zmax.values())
                    rule = lambda c: (shapely.contains_xy(detail_zone, c[..., 0], c[..., 1])
                                      | (shapely.contains_xy(shop_zone, c[..., 0], c[..., 1]) & (c[..., 2] < zcap)))
                else:
                    rule = lambda c: shapely.contains_xy(detail_zone, c[..., 0], c[..., 1])
                s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = stats["removed"].get(sn.rsplit("/", 1)[1], 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print(f"{GROUP}: removed {stats['removed']}, dropped {stats['objects_dropped']}", flush=True)

    roofs = _roofs(zi, bld_files, centre, radius)
    rc = roofs.mean(1)
    own = shapely.contains_xy(cut_all.buffer(0.5), rc[:, 0], rc[:, 1])
    nb = [t for t in roofs[~own] if Polygon(t[:, :2]).area > 1e-3]

    files, A = textures()
    m, d = nc.Mesh(), nc.Mesh()
    rng = np.random.default_rng(20)
    for t, col in plaster_rest:
        n_ = np.cross(t[1] - t[0], t[2] - t[0])
        n_ = n_ / (np.linalg.norm(n_) + 1e-12)
        h = np.array([-n_[1], n_[0]]) / (np.linalg.norm(n_[:2]) + 1e-12)
        m.tri("bld_plaster", t, n_, [((p[0] * h[0] + p[1] * h[1]) / 3.0, p[2] / 3.0) for p in t], col)
    stats["plaster_kept_outside"] = len(plaster_rest)
    for t, col in stone_rest:
        n_ = np.cross(t[1] - t[0], t[2] - t[0])
        n_ = n_ / (np.linalg.norm(n_) + 1e-12)
        h = np.array([-n_[1], n_[0]]) / (np.linalg.norm(n_[:2]) + 1e-12)
        m.tri("bld_stone", t, n_, [((p[0] * h[0] + p[1] * h[1]) / 2.0, p[2] / 2.0) for p in t], col)
    stats["stone_kept_outside"] = len(stone_rest)
    stats["windows"], stats["wall_offset"] = {}, {}
    items = []
    for key, fr in fronts.items():
        cfg = fr.cfg
        u0, u1, depth, wall, shutter, frame = cfg["house"]
        scfg = {"poly": None, "wall": wall, "shutter": shutter, "frame": frame, "floor": 3.0, "bay": 2.9}
        st = nc.Site(key, scfg, plaster.get(key, []), nb, A, rng)
        st.redraw(m)
        dw = _wall_offset(st.tris, fr.e, fr.a, None)
        if dw is not None:
            fr = Front(cfg, gz, dw)
            fronts[key] = fr
            stats["wall_offset"][key] = round(dw - float(fr.a @ fr.e), 3)
        sp = fr.span()
        for pl, U, _ in nc.wall_planes(st.tris):
            if os.environ.get("NEG_DEBUG"):
                print(key, "plane n", np.round(pl[2][:2], 3), "dist", round(float(fr.pl[0][:2] @ pl[2][:2] - pl[0][:2] @ pl[2][:2]), 2),
                      "U", np.round(U.bounds, 1), "span", sp, flush=True)
            o2, s2, n2 = pl
            # (offsets compared at the shop's own corner: n.x of planes turned a little apart differ by metres here)
            if sp is not None and float(n2[:2] @ fr.e) > 0.95 and abs(float(fr.pl[0][:2] @ n2[:2] - o2[:2] @ n2[:2])) < 1.2:
                # the shop's ground floor is the shop front's: no house window there
                w0, w1 = fr.world(0.0) + fr.pl[1][:2] * (sp[0] - fr.s(0.0)), fr.world(0.0) + fr.pl[1][:2] * (sp[1] - fr.s(0.0))
                a_, b_ = sorted((float((w0 - o2[:2]) @ s2[:2]), float((w1 - o2[:2]) @ s2[:2])))
                ztop = min(fr.zg(sp[0] * fr.sg), fr.zg(sp[1] * fr.sg)) + SHOP_FLOOR
                U = U.difference(shapely.box(a_, -1e4, b_, ztop))
                if U.is_empty:
                    continue
            st.windows_on(d, pl, U)
        stats["windows"][key] = st.windows
        fr.draw(m, d, A)
        items += fr.props()
    m, d = _rename(m), _rename(d)

    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"neg_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([float(round(centre[0])), float(round(centre[1])), 620.0])
    for mesh, sp_, name, col in ((m, shape, GROUP, True), (d, dshape, GROUP + "_decor", False)):
        mb = mesh.builder(origin)
        stats[f"triangles_{name}"] = mb.triangle_count()
        p = os.path.join(tmpd, name + ".dae")
        mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
        new_files[sp_] = open(p, "rb").read()
        o = bng.tsstatic("/" + sp_, origin, collision=col)
        o["__parent"] = GROUP
        items.insert(0, o)
    stats["props"] = len(items) - 2
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("%s: windows %s, %d props, %d + %d triangles, written in %.0f s" % (
        GROUP, stats["windows"], stats["props"], stats[f"triangles_{GROUP}"], stats[f"triangles_{GROUP}_decor"],
        time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


def _roofs(zi, files, centre, radius):
    """All roof triangles (world) of the merged building shapes within radius of centre (nc.roofs_and_walls reads
    round Novaggio's own centre only)."""
    roofs = []
    for sn, pos in files:
        V, N, T, C, parts, node = optimize_level.parse(zi.read(sn).decode("utf-8"))
        V = V + pos
        for mat, P in parts:
            if "roof" not in mat:
                continue
            tri = V[P[:, 0].reshape(-1, 3)]
            c = tri.mean(1)
            tri = tri[np.hypot(c[:, 0] - centre[0], c[:, 1] - centre[1]) < radius]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            nz = n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-12)
            roofs.append(tri[nz > 0.15])
    return np.concatenate(roofs) if roofs else np.zeros((0, 3, 3))
