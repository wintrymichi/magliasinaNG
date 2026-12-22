"""The shops of the western villages by hand (v3.4, 2026-12-20, michi: "anche tutti i negozi", group E of the shop
list /mnt/project-files/negozi_tutti/lista.md): six places of Sessa/Monteggio (Tresa) and Lema the level had as
swissBUILDINGS3D boxes with the generic shop fronts of shopfronts.py.

- Sessa, the village shop with the post agency in the old house on the curved main street (OSM n3081954913
  "Alimentari" + n4934580332 "Agenzia Postale"): no open street photo (foto-negozi-ovest has only the SWISSIMAGE
  crop). The old house stays the level's (its roofs are the survey's, the core is a tangle of joined houses); its
  ground floor on the street gets a new front laid 6 cm over the wall: granite plinth and surrounds, two shop windows,
  the glazed shop door, the post agency's door with the yellow LA PASTA sign (the level's look-alike name of the
  post), ALIMENTARI painted on the plaster, the yellow letter box, the opening hours.
- Cas'Arte, an artist's house in the village cluster (OSM n10006439394, no photo): the small two-storey house is
  rebuilt (rough plaster, granite quoins, green shutters, a piode roof as the orthophoto's dark grey), with the
  atelier's glazed door and window on the lane and the painted board CAS'ARTO.
- Alimentari ul Buthegin (OSM n7835705585, no photo): the flat-roofed block by the road, one storey at the road and two
  on the slope below, rebuilt with the shop front on the road (big windows, a striped awning, the fascia UL BUTHEGUN,
  the opening hours of OSM on the door).
- Azienda agricola Cambrosio (OSM n6945405132, 162 Mapillary photos of 2019): the farm's barn of black-stained boards
  under a red and a grey metal roof, the polycarbonate door, the open bay, the white container and the green sign of
  the direct sale of veal on the west front (parody: CAMBROSO).
- Café do Suiso at Curio (OSM n10006406237, a coffee roastery; the photos see it only from 100 m): the grey metal
  hall of the orthophoto (skylights in the roof), its east end turned into the shop of the roastery with a timber
  front, the sign CAFÉ DO SUISU and a few tables of the game's (Italy's round tables and metal chairs).
- The pharmacy of Bedigliora (OSM n10091723715, Mapillary 2019 scaffolding, 2021 done): the new white three-storey
  house on the Cantonale, the pharmacy's teal glazing under a brown canopy slab, the green cross on its bracket at
  the south corner, grey blinds, glass balconies on the south side, a hip roof of grey tiles with solar panels.

Furniture is the game's own (Italy's benches, planters, chairs, tables, pallets, drums: TSStatic items of the
group), no plant is drawn (michi's rule 2026-12-20: BeamNG's own assets wherever the game has one). Every company
name is a look-alike (michi's rule 2026-12-18).

The old pieces are cut out of the merged building shapes by the triangle centroids inside each site's footprint
grown by a margin; at Sessa only the generic shop front props and facade details in front of the ground floor go.
Two shapes a site: the buildings with collision, the lettering, lamps and small things without.

A finishing step (after pura_arrivo); alone: python build_level.py --finish negozi_ovest.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, shutil, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
from area import here
import optimize_level
import da_renato as dr
from breno import Ground
from config import LEVEL_NAME
from curio_bedigliora import Frame, FMesh, Bld, tint, P, _font, _noise, SERIF, SERIF_B, SANS_B, IRON

GROUP = "negozi_ovest"
INTER_B = dr.INTER_B
INTER = dr.INTER
STONE_TEX_MEAN = 190.0
GRANITE = (176, 174, 168)
G = tint(GRANITE, STONE_TEX_MEAN)
WHITE = (255, 255, 255)
IT = "/levels/italy/art/shapes/buildings"
IM = "/levels/italy/art/shapes/misc"
FRONT_Y = -math.pi / 2
# the game's furniture (street_life.MODELS): shape, the model's front in its frame (radians from +x)
PROPS = {
    "bench": (f"{IT}/italy_clutter_pwood_bench.DAE", FRONT_Y),
    "planter_round": (f"{IM}/italy_planter_round_1.dae", 0.0),
    "planter_square": (f"{IM}/italy_planter_square_2.dae", 0.0),
    "table": (f"{IT}/italy_clutter_round_mtable.DAE", 0.0),
    "chair": (f"{IT}/italy_clutter_metal_chair.DAE", FRONT_Y),
    "umbrella": (f"{IT}/italy_clutter_bar_umbrella.DAE", 0.0),
    "pallet": (f"{IT}/italy_clutter_pallet.DAE", 0.0),
    "drum": (f"{IT}/italy_clutter_metal_drum.DAE", 0.0),
    "bin": (f"{IT}/italy_clutter_metal_bin.DAE", 0.0),
    "house_bin": (f"{IT}/italy_clutter_big_dustbin.DAE", FRONT_Y),
    "plant_pot": (f"{IT}/italy_city_tree_pot_wplant.dae", 0.0),
}


# ------------------------------------------------------------------ textures
def _glass(w, h, rng, base=(46, 54, 60), sky=34):
    g = np.zeros((h, w, 3), np.float32) + base
    g += np.linspace(sky, -6, h)[:, None, None]
    g += np.linspace(-5, 8, w)[None, :, None]
    g += rng.normal(0, 2, (h, w, 1))
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))


def _shop_inside(im, box, rng, light=(236, 232, 214)):
    """Shelves with goods and a lit ceiling behind a shop window."""
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    d.rectangle(box, fill=(150, 146, 134))
    d.rectangle([x0, y0, x1, y0 + int(h * 0.14)], fill=light)
    for x in range(x0 + 8, x1, 46):
        d.rectangle([x, y0 + int(h * 0.05), x + 26, y0 + int(h * 0.08)], fill=(255, 255, 246))
    for r in range(4):
        y = y0 + int(h * (0.36 + 0.15 * r))
        d.rectangle([x0, y, x1, y + 4], fill=(120, 116, 110))
        for i in range(w // 8):
            x = x0 + int(rng.integers(0, w))
            d.rectangle([x, y - int(rng.integers(10, 26)), x + int(rng.integers(5, 13)), y],
                        fill=tuple(int(v) for v in rng.integers(60, 240, 3)))


def _shop_window(w, h, rng, frame=(70, 52, 38), inside=True, tint_glass=None):
    im = Image.new("RGBA", (w, h), frame + (255,))
    b = max(8, w // 40)
    if inside:
        _shop_inside(im, (b, b, w - b, h - b), rng)
        gl = _glass(w - 2 * b, h - 2 * b, rng, base=(0, 0, 0), sky=60)
        im.paste(Image.blend(im.crop((b, b, w - b, h - b)).convert("RGB"), gl, 0.28), (b, b))
    else:
        im.paste(_glass(w - 2 * b, h - 2 * b, rng), (b, b))
    if tint_glass:
        ov = Image.new("RGB", (w - 2 * b, h - 2 * b), tint_glass)
        im.paste(Image.blend(im.crop((b, b, w - b, h - b)).convert("RGB"), ov, 0.35), (b, b))
    return im


def _casement(w, h, rng, frame=(238, 236, 230), panes=3):
    im = Image.new("RGBA", (w, h), frame + (255,))
    d = ImageDraw.Draw(im)
    b = max(8, w // 16)
    hw = (w - 3 * b) // 2
    for x0 in (b, 2 * b + hw):
        ph = (h - (panes + 1) * b) // panes
        for k in range(panes):
            y0 = b + k * (ph + b)
            im.paste(_glass(hw, ph, rng), (x0, y0))
            d.line([(x0 + 6, y0 + ph - 8), (x0 + hw // 2, y0 + 8)], fill=(120, 130, 140), width=2)
    return im


def _roller(w, h, rng, down=0.45, frame=(236, 236, 232), slat=(150, 152, 156)):
    """A modern window: a white frame, the grey blind (Lamellenstoren) let down to `down` of the height."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    b = max(6, w // 22)
    im.paste(_glass(w - 2 * b, h - 2 * b, rng), (b, b))
    d = ImageDraw.Draw(im)
    d.line([(w // 2, 0), (w // 2, h)], fill=frame, width=b)
    yb = int(h * down)
    d.rectangle([0, 0, w - 1, yb], fill=slat)
    for y in range(4, yb, 9):
        d.line([(0, y), (w, y)], fill=tuple(c - 30 for c in slat), width=2)
    d.rectangle([0, yb - 6, w - 1, yb], fill=(110, 112, 116))
    return im


def _door(w, h, wood=(92, 62, 40), glass=True, rng=None):
    im = Image.new("RGBA", (w, h), wood + (255,))
    d = ImageDraw.Draw(im)
    dk = tuple(int(c * 0.75) for c in wood)
    d.rectangle([0, 0, w - 1, h - 1], outline=dk, width=max(8, w // 16))
    if glass:
        g = _glass(w - w // 3, int(h * 0.55), rng or np.random.default_rng(1))
        im.paste(g, (w // 6, int(h * 0.08)))
        d.line([(w // 2, int(h * 0.08)), (w // 2, int(h * 0.63))], fill=wood, width=max(5, w // 30))
        d.rectangle([w // 6, int(h * 0.68), w - w // 6, int(h * 0.92)], outline=dk, width=5)
    else:
        for x in range(0, w, max(20, w // 7)):
            d.line([(x, 0), (x, h)], fill=dk, width=3)
    d.rectangle([int(w * 0.8), int(h * 0.5), int(w * 0.8) + 8, int(h * 0.5) + 36], fill=(200, 196, 180))
    return im


def _plank(n=512, seed=5, base=(46, 40, 34)):
    """Vertical boards of stained wood (the barn), 2 m a tile: 0.16 m boards with dark gaps."""
    rng = np.random.default_rng(seed)
    a = np.zeros((n, n, 3), np.float32) + base
    a += _noise(n, 16, 6, seed + 1)[..., None]
    bw = n // 12
    for k in range(12):
        a[:, k * bw:(k + 1) * bw] += rng.normal(0, 5)
        a[:, k * bw:k * bw + 3] *= 0.45
    a += rng.normal(0, 3, (n, n, 1))
    grain = _noise(n, 4, 4, seed + 2)
    a += np.repeat(grain[:, :1], n, 1)[..., None] * 0.3 + grain[..., None] * 0.5
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _corrugated(n=512, base=200, seed=9):
    """Corrugated metal ribs (vertical, 7.6 cm), light grey; the vertex colour tints it."""
    rng = np.random.default_rng(seed)
    x = np.arange(n)
    rib = 0.88 + 0.12 * np.cos(x / n * 2 * math.pi * 26)
    a = np.zeros((n, n, 3), np.float32) + base
    a *= rib[None, :, None]
    a += _noise(n, 64, 5, seed)[..., None] + rng.normal(0, 2, (n, n, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _fit(path, text, size, width, spacing=0):
    """The font at the largest size up to `size` whose text (with the letter spacing) fits `width` px: signs at a
    fixed size ran off their atlas cells."""
    while size > 10:
        f = _font(path, size)
        if sum(f.getlength(c) for c in text) + spacing * (len(text) - 1) <= width:
            return f
        size -= 4
    return _font(path, size)


def textures():
    rng = np.random.default_rng(2012)
    A = dr.Atlas(4096)
    # windows
    A.put("window", _casement(256, 400, rng))
    A.put("window_wood", _casement(256, 400, rng, frame=(96, 68, 46), panes=2))
    im = Image.new("RGBA", (128, 400), (250, 250, 250, 255))                     # a louvred shutter leaf
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 127, 399], outline=(200, 200, 200), width=10)
    for y in range(16, 390, 14):
        d.rectangle([12, y, 115, y + 5], fill=(170, 170, 170))
    A.put("shutter", im)
    A.put("roller", _roller(300, 360, rng))
    A.put("roller_door", _roller(300, 560, rng, down=0.3))
    A.put("small", _casement(200, 220, rng, panes=1))
    # shop windows and doors
    A.put("shopwin", _shop_window(560, 400, rng))
    A.put("shopwin_wide", _shop_window(900, 400, rng, frame=(60, 62, 64)))
    A.put("door_shop", _door(220, 460, (70, 52, 38), True, rng))
    A.put("door_post", _door(220, 460, (70, 52, 38), True, rng))
    A.put("door_wood", _door(220, 460, (98, 66, 42), False))
    A.put("door_alu", _door(240, 460, (70, 72, 76), True, rng))
    A.put("door_flats", _door(240, 480, (150, 110, 70), True, rng))
    # the pharmacy: teal glazing with the snake and cup, the "Farmacia" panels inside
    im = _shop_window(900, 420, rng, frame=(90, 94, 98), tint_glass=(30, 150, 150))
    d = ImageDraw.Draw(im)
    for x0 in (60, 520):
        d.rectangle([x0, 90, x0 + 300, 300], fill=(26, 132, 132, 255))
        d.ellipse([x0 + 100, 120, x0 + 200, 220], outline=(240, 250, 250), width=8)
        d.line([(x0 + 150, 220), (x0 + 150, 270)], fill=(240, 250, 250), width=8)
        dr._ctext(d, (x0, 250, x0 + 300, 296), "salute · consigli", _font(SANS_B, 24), (240, 250, 250))
    A.put("pharm_win", im)
    im = Image.new("RGBA", (300, 300), (30, 30, 30, 255))                       # the green cross, lit
    d = ImageDraw.Draw(im)
    d.rectangle([100, 10, 200, 290], fill=(30, 210, 90))
    d.rectangle([10, 100, 290, 200], fill=(30, 210, 90))
    for k in range(10, 290, 14):
        d.line([(k, 10), (k, 290)], fill=(20, 140, 60), width=2)
    A.put("cross", im)
    # signs
    im = Image.new("RGBA", (1800, 220), (88, 52, 36, 0))     # clear pixels in the letters' colour (no dark fringe)
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1800, 220), "ALIMENTARI", _font(SERIF_B, 170), (88, 52, 36, 255), spacing=30)
    A.put("sessa_text", im)
    im = Image.new("RGBA", (700, 240), (255, 204, 0, 255))                      # the post agency's yellow sign
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 10, 700, 150), "LA PASTA", _font(INTER_B, 120), (20, 20, 20))
    dr._ctext(d, (0, 150, 700, 230), "Agenzia postale", _font(INTER, 56), (20, 20, 20))
    A.put("posta", im)
    im = Image.new("RGBA", (300, 380), (255, 204, 0, 255))                      # the yellow letter box
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 379], outline=(200, 160, 0), width=10)
    d.rectangle([40, 60, 260, 90], fill=(40, 40, 40))
    dr._ctext(d, (0, 140, 300, 220), "LA PASTA", _font(INTER_B, 54), (20, 20, 20))
    dr._ctext(d, (0, 240, 300, 290), "Levata 17.00", _font(INTER, 30), (20, 20, 20))
    A.put("letterbox", im)
    im = Image.new("RGBA", (300, 420), (250, 250, 246, 255))                    # opening hours on the door
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 419], outline=(60, 60, 60), width=6)
    dr._ctext(d, (0, 20, 300, 80), "ORARI", _font(INTER_B, 44), (30, 30, 30))
    for i, s in enumerate(("Lu-Sa  8.30-12.15", "Do  9.00-12.00", "", "Grazie!")):
        dr._ctext(d, (0, 110 + 60 * i, 300, 160 + 60 * i), s, _font(INTER, 32), (30, 30, 30))
    A.put("hours", im)
    im = Image.new("RGBA", (1400, 300), (238, 230, 210, 255))                   # Cas'Arte's painted board
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1399, 299], outline=(60, 48, 40), width=12)
    dr._ctext(d, (0, 10, 1400, 200), "CAS'ARTO", _font(SERIF_B, 160), (150, 40, 60), spacing=20)
    dr._ctext(d, (0, 190, 1400, 290), "atelier  ·  galleria  ·  corsi", _font(SERIF, 64), (60, 48, 40))
    for k, c in enumerate(((210, 50, 50), (240, 190, 40), (40, 110, 190), (60, 150, 80))):
        d.ellipse([60 + 26 * k, 120 + (k % 2) * 30, 100 + 26 * k, 160 + (k % 2) * 30], fill=c)
        d.ellipse([1260 + 26 * k - 60, 120 + (k % 2) * 30, 1300 + 26 * k - 60, 160 + (k % 2) * 30], fill=c)
    A.put("casarte", im)
    im = _shop_window(500, 520, rng, frame=(96, 68, 46), inside=False)          # the atelier window: paintings
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1), c in (((60, 80, 220, 260), (190, 80, 60)), ((260, 60, 440, 200), (60, 120, 170)),
                                ((280, 250, 420, 420), (220, 190, 70)), ((70, 300, 200, 440), (90, 150, 90))):
        d.rectangle([x0, y0, x1, y1], fill=(236, 228, 210), outline=(70, 50, 30), width=8)
        d.rectangle([x0 + 20, y0 + 20, x1 - 20, y1 - 20], fill=c)
        d.ellipse([x0 + 30, y0 + 30, x0 + 70, y0 + 70], fill=tuple(255 - v for v in c))
    A.put("atelier", im)
    im = Image.new("RGBA", (2400, 240), (32, 76, 52, 255))                      # ul Buthegin's fascia
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 2399, 239], outline=(236, 226, 190), width=8)
    dr._ctext(d, (0, 0, 2400, 170), "ALIMENTARI  UL BUTHEGUN", _fit(SERIF_B, "ALIMENTARI  UL BUTHEGUN", 130, 2250, 8),
              (240, 230, 196), spacing=8)
    dr._ctext(d, (0, 160, 2400, 236), "pane  ·  latticini  ·  frutta e verdura  ·  prodotti nostrani", _font(SERIF, 54),
              (240, 230, 196))
    A.put("buthegin", im)
    im = Image.new("RGBA", (400, 400), (255, 255, 255, 255))                    # awning cloth: green and cream
    d = ImageDraw.Draw(im)
    for k in range(8):
        d.rectangle([k * 50, 0, k * 50 + 24, 399], fill=(30, 96, 60))
        d.rectangle([k * 50 + 25, 0, k * 50 + 49, 399], fill=(236, 226, 196))
    d.rectangle([0, 340, 399, 399], fill=(30, 96, 60))
    A.put("awning", im)
    im = Image.new("RGBA", (1000, 460), (170, 214, 40, 255))                    # the farm's green sign
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 999, 459], outline=(40, 80, 30), width=10)
    d.ellipse([30, 60, 250, 280], fill=(250, 250, 240), outline=(40, 80, 30), width=6)
    d.polygon([(80, 200), (110, 120), (140, 160), (170, 100), (200, 200)], fill=(60, 120, 40))   # a hill
    d.ellipse([120, 190, 180, 240], fill=(110, 70, 40))
    dr._ctext(d, (260, 40, 1000, 150), "Azienda agricola", _font(INTER, 64), (30, 50, 20))
    dr._ctext(d, (260, 140, 1000, 260), "CAMBROSO", _font(INTER_B, 110), (30, 50, 20))
    dr._ctext(d, (40, 290, 1000, 370), "Vendita diretta", _font(INTER_B, 66), (30, 50, 20))
    dr._ctext(d, (40, 370, 1000, 440), "carne di vitellone", _font(INTER, 60), (30, 50, 20))
    A.put("farm", im)
    im = Image.new("RGBA", (600, 640), (210, 214, 210, 255))                    # polycarbonate panel door
    d = ImageDraw.Draw(im)
    for x in range(0, 600, 30):
        d.line([(x, 0), (x, 470)], fill=(180, 186, 184), width=6)
    d.rectangle([0, 470, 599, 639], fill=(160, 150, 136))
    for y in range(470, 640, 34):
        d.line([(0, y), (600, y)], fill=(120, 112, 100), width=4)
    d.rectangle([0, 0, 599, 639], outline=(150, 152, 150), width=14)
    A.put("polycarb", im)
    im = Image.new("RGBA", (300, 300), (24, 22, 20, 255))                       # a dark open bay
    d = ImageDraw.Draw(im)
    d.rectangle([40, 160, 260, 280], fill=(60, 54, 40))
    d.rectangle([0, 0, 299, 30], fill=(40, 36, 32))
    A.put("bay", im)
    im = Image.new("RGBA", (300, 300), (40, 36, 32, 255))                       # a shed's dark window
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 280, 280], fill=(70, 74, 72))
    d.line([(150, 20), (150, 280)], fill=(40, 36, 32), width=10)
    d.line([(20, 150), (280, 150)], fill=(40, 36, 32), width=10)
    A.put("shedwin", im)
    # Café do Suiso: the sign, the roastery's window, the board
    im = Image.new("RGBA", (2000, 400), (34, 30, 28, 255))
    d = ImageDraw.Draw(im)
    for k in range(3):                                                          # a coffee bean
        cx = 210
        d.ellipse([cx - 120, 80, cx + 120, 320], fill=(150, 90, 50))
        d.arc([cx - 60, 80, cx + 120, 320], 120, 240, fill=(60, 34, 22), width=16)
    dr._ctext(d, (360, 30, 1990, 260), "CAFÉ DO SUISU", _fit(SERIF_B, "CAFÉ DO SUISU", 190, 1560, 10),
              (236, 214, 170), spacing=10)
    dr._ctext(d, (360, 250, 1990, 360), "torrefazione  ·  caffè di specialità", _font(SERIF, 76), (220, 196, 150))
    A.put("cafe", im)
    A.put("cafe_win", _shop_window(700, 420, rng, frame=(34, 30, 28)))
    im = Image.new("RGBA", (300, 440), (34, 34, 32, 255))                       # a chalk board
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 439], outline=(120, 90, 60), width=16)
    dr._ctext(d, (0, 30, 300, 90), "Caffè", _font(SERIF_B, 50), (240, 240, 236))
    for i, s in enumerate(("espresso", "cappuccino", "chicchi freschi", "Ma Gio Ve")):
        dr._ctext(d, (0, 120 + 66 * i, 300, 170 + 66 * i), s, _font(SERIF, 34), (236, 236, 230))
    A.put("chalk", im)
    im = Image.new("RGBA", (1500, 200), (24, 120, 70, 0))                       # the pharmacy's lettering
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1500, 200), "FARMACIA BEDIGLIA", _fit(INTER_B, "FARMACIA BEDIGLIA", 140, 1440, 8),
              (24, 120, 70, 255), spacing=8)
    A.put("pharm_text", im)
    im = Image.new("RGBA", (300, 300), (255, 255, 255, 255))                    # a doorbell plate
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 299], fill=(190, 192, 194))
    for i in range(6):
        d.rectangle([30, 26 + i * 44, 230, 56 + i * 44], fill=(240, 240, 236))
        d.ellipse([244, 30 + i * 44, 270, 54 + i * 44], fill=(90, 90, 90))
    A.put("bells", im)
    im = Image.new("RGBA", (200, 340), (190, 192, 196, 255))                    # a solar panel
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 193, 333], fill=(24, 32, 56))
    for i in range(6):
        for j in range(10):
            x, y = 10 + i * 30.5, 10 + j * 32
            d.rectangle([x, y, x + 28, y + 29], fill=(30 + int(rng.integers(0, 10)), 42, 78))
    A.put("pv", im)
    im = Image.new("RGBA", (240, 240), (220, 232, 236, 255))                    # a roof light (skylight)
    d = ImageDraw.Draw(im)
    for x in range(0, 240, 24):
        d.line([(x, 0), (x, 240)], fill=(190, 204, 210), width=6)
    A.put("skylight", im)
    im = Image.new("RGBA", (600, 600), (236, 238, 238, 255))                    # the container's side
    d = ImageDraw.Draw(im)
    for x in range(0, 600, 40):
        d.rectangle([x, 0, x + 14, 599], fill=(214, 218, 220))
    d.rectangle([0, 0, 599, 599], outline=(180, 184, 186), width=12)
    A.put("container", im)
    assert min(c[1] for c in A.cells.values()) >= 0, "the atlas is full"
    n = 512
    files = {}
    gr = np.array([196, 191, 183], np.float32) + _noise(n, 32, 10, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.45
    gr[spk > 0.97] = [238, 236, 232]
    files["t_no_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    cc = np.array([178, 177, 172], np.float32) + _noise(n, 64, 9, 11)[..., None] + _noise(n, 8, 4, 12)[..., None] + \
        rng.normal(0, 3, (n, n, 1))
    files["t_no_concrete.png"] = Image.fromarray(np.clip(cc, 0, 255).astype(np.uint8))
    files["t_no_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    files["t_no_boards.png"] = _plank()
    files["t_no_corr.png"] = _corrugated()
    files["t_no_atlas.png"] = A.im
    # BeamNG 1.5 materials cut out by the opacityMap alone (the colour map's alpha is ignored): the letters' mask
    files["t_no_atlas_o.data.png"] = A.im.getchannel("A")
    return files, A


def materials(rel):
    Lp = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_no_granite", color_map=f"{Lp}/t_no_granite.png", roughness=0.6, vert_color=True, ground_type="ROCK"),
        bng.material("mp_no_concrete", color_map=f"{Lp}/t_no_concrete.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_no_white", color_map=f"{Lp}/t_no_white.png", roughness=0.5, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_no_atlas", color_map=f"{Lp}/t_no_atlas.png", roughness=0.6, vert_color=True, ground_type="WOOD"),
        bng.material("mp_no_cutout", color_map=f"{Lp}/t_no_atlas.png", roughness=0.6, alpha_test=110, ground_type="METAL",
                     detail={"opacityMap": f"{Lp}/t_no_atlas_o.data.png"}),
        bng.material("mp_no_cloth", color_map=f"{Lp}/t_no_atlas.png", roughness=0.85, double_sided=True, ground_type="METAL"),
        bng.material("mp_no_glass", color_map=f"{Lp}/t_no_white.png", roughness=0.1, metallic=0.2, vert_color=True,
                     ground_type="METAL", extra={"emissive": [True, False, False, False]}),
        bng.material("mp_no_lit", color_map=f"{Lp}/t_no_atlas.png", roughness=0.4, ground_type="METAL",
                     extra={"emissive": [True, False, False, False]}),
        bng.material("mp_no_boards", color_map=f"{Lp}/t_no_boards.png", roughness=0.9, vert_color=True, ground_type="WOOD"),
        bng.material("mp_no_corr", color_map=f"{Lp}/t_no_corr.png", roughness=0.45, metallic=0.4, vert_color=True,
                     ground_type="METAL"),
    ]


def _rename(mesh):
    """Bld (curio_bedigliora) writes its own pieces as mp_cb_*: they are this group's mp_no_*."""
    out = dr.Mesh()
    for mat, L in mesh.parts.items():
        name = mat.replace("mp_cb_", "mp_no_")
        D = out.parts.setdefault(name, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])
    return out


def pv_quad(m, F, A, pts):
    """A solar panel on four frame points (u, v, z)."""
    Wp = [F.W(*q) for q in pts]
    n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
    n = n / np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    uvc = A.uv("pv")
    m.quad("mp_cb_atlas", Wp, n, [uvc[1], uvc[2], uvc[3], uvc[0]], WHITE)


class Props:
    """The game's furniture placed as TSStatic items of the group."""

    def __init__(self, g):
        self.g, self.items = g, []

    def put(self, key, F, u, v, facing=(0, 1), z=None, dz=0.0):
        shape, front = PROPS[key]
        x, y = F.W(u, v, 0)[:2]
        fv = F.vec(facing[0], facing[1])
        th = math.atan2(fv[1], fv[0])
        zz = (self.g(x, y) if z is None else z) + dz
        o = bng.tsstatic(shape, (x, y, zz), rot=bng.rot_local_x_to(th - front), collision=key not in ("umbrella",))
        o["__parent"] = GROUP
        self.items.append(o)


# ------------------------------------------------------------------ 1. Sessa: the village shop + post agency
SES_F = Frame((-3876.40, 820.84), (-12.25, -4.23))      # O: the east end of the street front; u runs west, v south
SES_L = 12.96
SES_FL = 397.70                                          # the first floor (the level's ground-floor openings 394.2-397.9)
SES_V = 0.06                                             # the new front over the old wall
SES_PLASTER = (230, 214, 182)


def sessa(m, d, A, g, pr):
    F = SES_F
    m.set(F)
    d.set(F)
    gz = lambda u, v=1.0: g(*F.W(u, v, 0)[:2])
    v0 = SES_V
    b = Bld(F, SES_L, 1.0, m, d, A)
    # the panel: granite plinth (0.45 m over the street, stepping with it), plaster up to the first floor
    n = 8
    for k in range(n):
        ua, ub = SES_L * k / n, SES_L * (k + 1) / n
        za = min(gz(ua), gz(ub)) - 0.3
        m.face("mp_cb_granite", (ua, v0 + 0.03, za), (ub, v0 + 0.03, za), (ub, v0 + 0.03, za + 0.75),
               (ua, v0 + 0.03, za + 0.75), (0, 1, 0), G, tile=1.5)
        m.face("bld_plaster", (ua, v0, za + 0.7), (ub, v0, za + 0.7), (ub, v0, SES_FL), (ua, v0, SES_FL), (0, 1, 0),
               P(SES_PLASTER), tile=5.0)
    m.face("mp_cb_granite", (0.0, 0.0, gz(0.0) - 0.3), (0.0, v0 + 0.03, gz(0.0) - 0.3), (0.0, v0 + 0.03, SES_FL),
           (0.0, 0.0, SES_FL), (-1, 0, 0), G, tile=1.5)
    m.face("mp_cb_granite", (SES_L, v0 + 0.03, gz(SES_L) - 0.3), (SES_L, 0.0, gz(SES_L) - 0.3), (SES_L, 0.0, SES_FL),
           (SES_L, v0 + 0.03, SES_FL), (1, 0, 0), G, tile=1.5)
    # the string course at the first floor
    m.box("bld_plaster", -0.05, SES_L + 0.05, 0.0, v0 + 0.12, SES_FL - 0.16, SES_FL, P((238, 228, 204)), tile=5.0,
          skip=("-v",))
    # openings: (u centre, width, height, cell); the street rises to the east (u = 0)
    c, t, o = np.array([0.0, v0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    zs = min(gz(u) for u in np.linspace(0, SES_L, 9))
    # (shop window and door heads kept low: the letters go between them and the string course)
    openings = ((2.2, 1.9, 1.8, "shopwin", 0.45), (4.35, 1.1, 2.2, "door_shop", 0.0), (6.6, 2.4, 1.8, "shopwin", 0.45),
                (9.25, 1.1, 2.45, "door_post", 0.0), (11.05, 1.2, 1.5, "window", 0.95))
    for u, w, h, cell, sill in openings:
        z0 = gz(u) + 0.12 + sill
        m.sign("mp_cb_atlas", u, v0 + 0.01, z0, w, h, (0, 1), A, cell)
        for s0, s1, za, zb in ((-w / 2 - 0.22, -w / 2, z0 - sill - 0.12, z0 + h), (w / 2, w / 2 + 0.22, z0 - sill - 0.12, z0 + h),
                               (-w / 2 - 0.22, w / 2 + 0.22, z0 + h, z0 + h + 0.24)):
            b.block(c + t * u, t, o, s0, s1, 0.0, 0.1, za, zb, G, "mp_cb_granite")
        if sill:
            b.block(c + t * u, t, o, -w / 2 - 0.1, w / 2 + 0.1, 0.0, 0.16, z0 - 0.1, z0, G, "mp_cb_granite")
        else:                                                # a granite step
            b.block(c + t * u, t, o, -w / 2 - 0.2, w / 2 + 0.2, 0.0, 0.42, gz(u, v0 + 0.3) - 0.3, z0 - 0.0, G, "mp_cb_granite")
    # the letters between the shop windows' granite heads and the string course (they crossed the band at first)
    zlo = max(gz(u) + 0.12 + sl + h + 0.24 for u, w, h, cell, sl in openings[:3]) + 0.05
    zhi = SES_FL - 0.2
    ht = min(0.83, zhi - zlo)
    print(f"negozi_ovest: sessa letters {zlo:.2f}-{zhi:.2f}, height {ht:.2f}")
    d.sign("mp_cb_cutout", 4.5, v0, zlo + (zhi - zlo - ht) / 2, 6.8 * ht / 0.83, ht, (0, 1), A, "sessa_text", off=0.01)
    # the post agency: the yellow sign over its door and as a blade at the corner; the letter box; the hours
    zp = gz(9.25) + 2.82
    d.sign("mp_cb_atlas", 9.25, v0, zp, 1.45, 0.5, (0, 1), A, "posta", off=0.03)
    bu = 12.35
    m.tube("mp_cb_white", [F.W(bu, v0, zp + 0.42), F.W(bu, v0 + 0.95, zp + 0.42)], 0.02, IRON, k=5)
    for side, uvs in ((1, A.uv("posta")), (-1, A.uv("posta", flip=True))):
        Pq = [F.W(bu + 0.004 * side, v0 + 0.15, zp - 0.22), F.W(bu + 0.004 * side, v0 + 0.95, zp - 0.22),
              F.W(bu + 0.004 * side, v0 + 0.95, zp + 0.36), F.W(bu + 0.004 * side, v0 + 0.15, zp + 0.36)]
        if side < 0:
            Pq = [Pq[1], Pq[0], Pq[3], Pq[2]]
        d.quad("mp_cb_atlas", Pq, F.vec(-side, 0, 0) * -1, uvs, WHITE)
    m.box("mp_cb_white", 10.3, 10.75, v0, v0 + 0.3, gz(10.5) + 0.9, gz(10.5) + 1.5, (255, 204, 0), tile=1.0)
    d.sign("mp_cb_atlas", 10.525, v0 + 0.3, gz(10.5) + 0.9, 0.45, 0.57, (0, 1), A, "letterbox", off=0.005)
    d.sign("mp_cb_atlas", 3.45, v0, gz(3.45) + 1.2, 0.36, 0.5, (0, 1), A, "hours", off=0.02)
    # two wall lamps
    for u in (3.4, 8.1):
        z = gz(u) + 2.7
        d.tube("mp_cb_white", [F.W(u, v0, z), F.W(u, v0 + 0.35, z)], 0.015, IRON, k=5)
        d.box("mp_cb_glass", u - 0.1, u + 0.1, v0 + 0.28, v0 + 0.48, z - 0.3, z, (250, 236, 200), tile=1.0)
    # the game's furniture: a bench by the post, round planters by the shop door
    pr.put("bench", F, 11.4, v0 + 0.55, (0, 1))
    for u in (3.55, 5.15):
        pr.put("planter_round", F, u, v0 + 0.45)


def sessa_cut(c):
    """Only what stands in front of the ground floor (the shopfronts props, facade relief, sills, plinth decals)."""
    u, v = SES_F.uv(c)
    z = c[..., 2]
    return (u > -0.6) & (u < SES_L + 0.6) & (v > 0.015) & (v < 3.2) & (z > 390.0) & (z < SES_FL + 0.4)


# ------------------------------------------------------------------ 2. Cas'Arte: the artist's house
CAS_C = ((-3402.99, 1639.94), (-3397.06, 1637.26), (-3399.82, 1632.78), (-3406.02, 1636.18))
CAS_F = Frame(CAS_C[0], np.subtract(CAS_C[1], CAS_C[0]))     # O: the NW corner; u runs east along the lane front
CAS_L, CAS_D = 6.51, 5.0
CAS_ZF = 558.05
CAS_EAVE = 562.1
CAS_PLASTER = (222, 218, 206)
CAS_SHUTTER = (66, 104, 72)


def casarte(m, d, A, g, pr):
    F = CAS_F
    b = Bld(F, CAS_L, CAS_D, m, d, A)
    L, D = b.L, b.D
    b.walls(CAS_ZF + 0.35, CAS_EAVE, "bld_plaster", P(CAS_PLASTER), tile=5.0)
    b.walls(CAS_ZF - 3.0, CAS_ZF + 0.35, "mp_cb_granite", G, tile=1.5)
    rng = np.random.default_rng(1641)
    for f in b.faces:                                       # granite quoins at the corners
        a, bb, out = b.faces[f]
        Lf = float(np.linalg.norm(np.subtract(bb, a)))
        z, k = CAS_ZF + 0.35, 0
        while z < CAS_EAVE - 0.35:
            w = 0.5 if k % 2 == 0 else 0.3
            col = tuple(int(x * (0.94 + 0.1 * rng.random())) for x in G)
            b.block(np.array(a, float), np.subtract(bb, a) / Lf, np.array(out, float), 0.0, w, 0.0, 0.05, z, z + 0.3, col)
            b.block(np.array(a, float), np.subtract(bb, a) / Lf, np.array(out, float), Lf - (0.8 - w), Lf, 0.0, 0.05, z,
                    z + 0.3, col)
            z += 0.32
            k += 1
    # the lane front (north): the atelier's door and window, the board between them, two windows upstairs
    zf1 = CAS_ZF + 2.8
    m.sign("mp_cb_atlas", 1.4, 0.04, CAS_ZF + 0.05, 1.05, 2.15, (0, 1), A, "door_shop")
    for s0, s1, za, zb in ((0.65, 0.87, CAS_ZF, CAS_ZF + 2.2), (1.93, 2.15, CAS_ZF, CAS_ZF + 2.2), (0.65, 2.15, CAS_ZF + 2.2, CAS_ZF + 2.4)):
        b.block(np.array([0.0, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), s0, s1, 0.0, 0.08, za, zb, G)
    b.block(np.array([0.0, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.6, 2.2, 0.0, 0.45, CAS_ZF - 0.3, CAS_ZF + 0.04, G)
    b.window("front", 4.3, CAS_ZF + 0.55, 1.65, w=1.55, cell="atelier", surround=G, smat="mp_cb_granite")
    d.sign("mp_cb_atlas", 3.3, 0.04, CAS_ZF + 2.35, 2.9, 0.62, (0, 1), A, "casarte", off=0.03)
    for s in (1.5, 4.6):
        b.window("front", s, zf1 + 0.3, 1.3, w=0.9, shutters=tint(CAS_SHUTTER, 200), surround=G)
    b.window("west", 2.5, zf1 + 0.3, 1.3, w=0.9, shutters=tint(CAS_SHUTTER, 200), surround=G)
    b.window("west", 2.5, CAS_ZF + 0.8, 1.1, w=0.8, grille=True, surround=G)
    b.window("back", 3.2, zf1 + 0.3, 1.3, w=0.9, shutters=tint(CAS_SHUTTER, 200), surround=G)
    b.window("east", 2.5, zf1 + 0.3, 1.3, w=0.9, shutters=tint(CAS_SHUTTER, 200), surround=G)
    # the piode roof: a gable along the lane, steep, the gables of plaster
    b.gable_roof(CAS_EAVE, math.radians(34.0), 0.45, ends=0.35, mat="bld_roof_piode", col=(200, 200, 200),
                 edge=(110, 108, 104), soffit=(96, 70, 48), gable_col=P(CAS_PLASTER), wall_top=CAS_EAVE)
    # a wall lamp over the door, the game's planters and a bench on the lane
    d.tube("mp_cb_white", [F.W(1.4, 0.0, CAS_ZF + 2.55), F.W(1.4, 0.35, CAS_ZF + 2.55)], 0.015, IRON, k=5)
    d.box("mp_cb_glass", 1.3, 1.5, 0.28, 0.48, CAS_ZF + 2.25, CAS_ZF + 2.55, (250, 236, 200), tile=1.0)
    pr.put("planter_round", F, 0.35, 0.5)
    pr.put("planter_round", F, 2.5, 0.5)
    pr.put("bench", F, 4.3, 0.75, (0, 1))


def casarte_cut(c):
    poly = shapely.Polygon(CAS_C).buffer(0.6, join_style="mitre")
    z = c[..., 2]
    old = shapely.contains_xy(poly, c[..., 0], c[..., 1]) & (z > CAS_ZF - 6) & (z < CAS_EAVE + 5)
    # the survey's open shed on posts in front of the lane door (a gable wall, a piode roof, roof_posts' posts):
    # the 2024 orthophoto shows bare paving there, and it stood across the shop's new front. u <= 6.0 keeps the
    # eave of the neighbour's tegole roof (u 6.1) whole.
    u, v = CAS_F.uv(c)
    shed = (u > -1.2) & (u < 6.0) & (v > 0.0) & (v < 5.2) & (z > CAS_ZF - 1) & (z < CAS_EAVE + 3)
    return old | shed


# ------------------------------------------------------------------ 3. Alimentari ul Buthegin
BUT_F = Frame((-2105.02, 2092.24), (12.82, -8.09))      # O: the north corner; u runs SE along the road front (NE)
BUT_L, BUT_D = 15.16, 12.94
BUT_ZF = 586.00                                          # the shop's floor at the road
BUT_ZB = 580.30                                          # the ground on the slope below (south-west)
BUT_ROOF = 590.30
BUT_PLASTER = (232, 214, 172)


def buthegin(m, d, A, g, pr):
    F = BUT_F
    b = Bld(F, BUT_L, BUT_D, m, d, A)
    L, D = b.L, b.D
    gz = lambda u, v: g(*F.W(u, v, 0)[:2])
    PL = P(BUT_PLASTER)
    b.walls(BUT_ZB - 0.6, BUT_ROOF, "bld_plaster", PL, tile=5.0)
    for f in b.faces:                                       # a grey plinth band following the ground
        a, bb, out = b.faces[f]
        Lf = float(np.linalg.norm(np.subtract(bb, a)))
        tt = np.subtract(bb, a) / Lf
        for k in range(6):
            s0, s1 = Lf * k / 6, Lf * (k + 1) / 6
            pm = np.add(a, tt * (s0 + s1) / 2) + np.array(out) * 0.6
            zg = gz(*pm)
            b.block(np.array(a, float), tt, np.array(out, float), s0, s1, 0.0, 0.04, zg - 0.5, zg + 0.35, G, "mp_cb_granite",
                    ends=False)
    b.flat_roof(BUT_ROOF, parapet=0.45, col=(140, 138, 132), coping=(196, 196, 192))
    for f in b.faces:
        b.band(f, BUT_ROOF - 0.05, BUT_ROOF + 0.45, 0.04, P((238, 230, 210)))
    # the shop front on the road: two big windows and the glazed door, the fascia, a striped awning
    zw = BUT_ZF + 0.45
    for s, w in ((3.6, 4.4), (12.1, 3.6)):
        m.sign("mp_cb_atlas", s, 0.05, zw, w, 2.25, (0, 1), A, "shopwin_wide")
        b.block(np.array([s, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), -w / 2 - 0.1, w / 2 + 0.1, 0.0, 0.18,
                BUT_ZF, zw, P((214, 206, 190)))
    m.sign("mp_cb_atlas", 7.6, 0.05, BUT_ZF + 0.02, 1.3, 2.6, (0, 1), A, "door_alu")
    d.sign("mp_cb_atlas", 7.25, 0.06, BUT_ZF + 1.2, 0.3, 0.42, (0, 1), A, "hours", off=0.01)
    m.box("mp_cb_granite", 6.6, 8.6, 0.0, 1.1, BUT_ZF - 0.4, BUT_ZF + 0.02, G, tile=1.5)
    d.sign("mp_cb_atlas", L / 2, 0.06, BUT_ZF + 2.95, 11.4, 1.14, (0, 1), A, "buthegin", off=0.02)
    for s0, s1 in ((1.2, 6.0), (10.1, 14.1)):                # the awnings: sloping cloth on two arms
        za, zb = BUT_ZF + 2.85, BUT_ZF + 2.35
        uv = A.uv("awning")
        Pq = [F.W(s0, 0.08, za), F.W(s1, 0.08, za), F.W(s1, 1.45, zb), F.W(s0, 1.45, zb)]
        nrm = F.vec(0, 0.35, 1.0)
        d.quad("mp_cb_cloth", Pq, nrm, [uv[3], uv[2], uv[1], uv[0]], WHITE)
        d.quad("mp_cb_cloth", [F.W(s0, 1.45, zb), F.W(s1, 1.45, zb), F.W(s1, 1.45, zb - 0.25), F.W(s0, 1.45, zb - 0.25)],
               F.vec(0, 1, 0), uv, WHITE)
        for s in (s0, s1):
            d.tube("mp_cb_white", [F.W(s, 0.08, za - 0.6), F.W(s, 1.45, zb)], 0.018, (120, 120, 118), k=5)
    # the sides and the slope: windows of the flat upstairs on the road side's ends, two storeys below
    for f, ss in (("east", (2.5, 6.0, 10.0)), ("west", (3.0, 9.5)), ("back", (2.5, 6.5, 10.5, 13.0))):
        for s in ss:
            b.window(f, s, BUT_ZF + 0.9, 1.4, w=1.2, cell="roller", surround=None)
    for f, ss in (("east", (8.0, 11.0)), ("back", (2.5, 6.5, 10.5)), ("west", (9.5,))):
        for s in ss:
            c0, t0, o0 = b.face_at(f, s)
            if gz(*(c0 + o0 * 0.8)) < BUT_ZB + 2.4:
                b.window(f, s, BUT_ZB + 0.9, 1.4, w=1.2, cell="roller", surround=None)
    c0, t0, o0 = b.face_at("back", 13.0)
    m.sign("mp_cb_atlas", *(c0 + o0 * 0.04), BUT_ZB, 2.6, 2.3, o0, A, "bay")
    # the game's furniture: planters by the door, a bin, a bench at the corner
    pr.put("planter_round", F, 6.3, 0.55)
    pr.put("planter_round", F, 9.0, 0.55)
    pr.put("bin", F, 0.6, 0.7)
    pr.put("bench", F, 14.6, 1.0, (0, 1))


def buthegin_cut(c):
    u, v = BUT_F.uv(c)
    z = c[..., 2]
    return (u > -0.8) & (u < BUT_L + 0.8) & (v > -BUT_D - 0.8) & (v < 0.8) & (z > BUT_ZB - 4) & (z < BUT_ROOF + 4)


# ------------------------------------------------------------------ 4. Azienda agricola Cambrosio: the barn
CAM_F = Frame((-1288.5, 3918.0), (-1.0, 0.0))            # O: the SE corner; u runs west along the south side, v south
CAM_L, CAM_D = 33.0, 22.5
CAM_SPLIT = 15.5                                         # the high block (south) to the lean-to (north)
CAM_Z0 = 791.8
CAM_ZF = 794.40
CAM_EAVE = 797.0
CAM_RIDGE = 800.6
CAM_LEAN = (798.6, 796.8)                                # the lean-to's roof at the high block and at the north wall
BOARD = (52, 46, 40)


def cambrosio(m, d, A, g, pr):
    F = CAM_F
    b = Bld(F, CAM_L, CAM_D, m, d, A)
    L, D = b.L, b.D
    gz = lambda u, v: g(*F.W(u, v, 0)[:2])
    m.set(F)
    BW = tint(BOARD, 46.0)
    # walls: a concrete foot, black-stained boards up to the eaves (the high block's gables to the ridge)
    for f in b.faces:
        b.wall_part(f, 0.0, CAM_L if f in ("front", "back") else CAM_D, CAM_Z0, CAM_ZF + 0.4, "mp_cb_concrete", WHITE,
                    tile=3.0)
    b.wall_part("front", 0.0, L, CAM_ZF + 0.4, CAM_EAVE, "mp_no_boards", BW, tile=2.0)
    b.wall_part("back", 0.0, L, CAM_ZF + 0.4, CAM_LEAN[1], "mp_no_boards", BW, tile=2.0)
    for f in ("east", "west"):
        b.wall_part(f, 0.0, CAM_SPLIT if f == "east" else D - CAM_SPLIT, CAM_ZF + 0.4,
                    CAM_EAVE if f == "east" else CAM_LEAN[1], "mp_no_boards", BW, tile=2.0)
        b.wall_part(f, CAM_SPLIT if f == "east" else 0.0, D if f == "east" else D - CAM_SPLIT, CAM_ZF + 0.4,
                    CAM_LEAN[1] if f == "east" else CAM_EAVE, "mp_no_boards", BW, tile=2.0)
    vr = -CAM_SPLIT / 2
    for u, out in ((0.0, (-1, 0, 0)), (L, (1, 0, 0))):     # the gables of the high block
        m.ftri("mp_no_boards", (u, 0.0, CAM_EAVE), (u, -CAM_SPLIT, CAM_EAVE), (u, vr, CAM_RIDGE), out, BW, 2.0)
        # the lean-to's gable: a triangle under its roof, wound to face out
        if u == L:
            m.ftri("mp_no_boards", (u, -D, CAM_LEAN[1]), (u, -CAM_SPLIT, CAM_LEAN[1]), (u, -CAM_SPLIT, CAM_LEAN[0]),
                   out, BW, 2.0)
        else:
            m.ftri("mp_no_boards", (u, -CAM_SPLIT, CAM_LEAN[1]), (u, -D, CAM_LEAN[1]), (u, -CAM_SPLIT, CAM_LEAN[0]),
                   out, BW, 2.0)
    # the high block's roof: a red half (west) and a grey half (east) of corrugated metal, the ridge along u
    over, ends = 0.5, 0.4
    e0, e1 = -ends, L + ends
    half = (CAM_SPLIT + 2 * over) / 2
    zr = CAM_RIDGE
    for ua, ub, col in ((e0, 16.5, (86, 88, 92)), (16.5, e1, (150, 62, 50))):
        b.roof_plane("bld_roof_metal", [(ua, over, CAM_EAVE - 0.2), (ub, over, CAM_EAVE - 0.2), (ub, vr, zr), (ua, vr, zr)],
                     col)
        b.roof_plane("bld_roof_metal", [(ub, -CAM_SPLIT - over, CAM_EAVE - 0.2), (ua, -CAM_SPLIT - over, CAM_EAVE - 0.2),
                                        (ua, vr, zr), (ub, vr, zr)], col)
    b._eaves([(e0, over), (e1, over), (e1, -CAM_SPLIT - over), (e0, -CAM_SPLIT - over)], CAM_EAVE - 0.2, (40, 36, 34),
             (60, 52, 46), gables=(zr, vr))
    # the lean-to (north): one slope down to the north wall, lighter red, skylights
    za, zb = CAM_LEAN
    b.roof_plane("bld_roof_metal", [(e1, -CAM_SPLIT + 0.3, za), (e0, -CAM_SPLIT + 0.3, za), (e0, -D - over, zb - 0.1),
                                    (e1, -D - over, zb - 0.1)], (170, 84, 70))
    for k in range(4):
        u0 = 6.0 + k * 6.0
        zz = lambda v: za + (zb - 0.1 - za) * (v + CAM_SPLIT - 0.3) / (-D - over + CAM_SPLIT - 0.3) + 0.04
        pts = [(u0, -17.0, zz(-17.0)), (u0 + 1.0, -17.0, zz(-17.0)), (u0 + 1.0, -19.5, zz(-19.5)), (u0, -19.5, zz(-19.5))]
        Wp = [F.W(*q) for q in pts]
        n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
        n = n / np.linalg.norm(n) * (1 if np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])[2] > 0 else -1)
        uvc = A.uv("skylight")
        d.quad("mp_cb_atlas", Wp, n, uvc, WHITE)
    m.wall("mp_no_boards", (e0, -CAM_SPLIT - over), (e1, -CAM_SPLIT - over), za - 0.05, CAM_EAVE - 0.2, (0, -1), BW, 2.0)
    # the west front (u = L, face "east"): polycarbonate door, the open bay, the green sign, a shed window
    for s, w, h, cell, mat in ((6.6, 3.0, 3.2, "polycarb", "mp_cb_atlas"), (10.9, 3.4, 2.7, "bay", "mp_cb_atlas"),
                               (2.2, 1.0, 0.9, "shedwin", "mp_cb_atlas"), (19.0, 1.0, 0.9, "shedwin", "mp_cb_atlas")):
        c0, t0, o0 = b.face_at("east", s)
        m.sign(mat, *(c0 + o0 * 0.03), CAM_ZF + (1.3 if cell == "shedwin" else 0.0), w, h, o0, A, cell)
    c0, t0, o0 = b.face_at("east", 8.6)
    d.sign("mp_cb_atlas", *(c0 + o0 * 0.05), CAM_ZF + 2.55, 1.1, 0.5, o0, A, "farm")
    # the same sign by the road on two posts (the lane past the farm, east of the barn)
    c0, t0, o0 = b.face_at("west", 4.0)
    p = c0 + o0 * 3.0
    for du in (-0.55, 0.55):
        q = p + t0 * du
        m.tube("mp_cb_white", [F.W(*q, gz(*q) - 0.3), F.W(*q, gz(*q) + 1.9)], 0.035, (120, 92, 60), k=6)
    d.sign("mp_cb_atlas", *p, gz(*p) + 1.0, 1.4, 0.65, o0, A, "farm", off=0.04)
    d.sign("mp_cb_atlas", *p, gz(*p) + 1.0, 1.4, 0.65, -o0, A, "farm", off=0.0)
    # the white container in front of the west front (north of the door), on low blocks, a flat lid
    c0, t0, o0 = b.face_at("east", 11.8)
    ca = c0 + o0 * 0.6
    cbx = [ca, ca + t0 * 4.6, ca + t0 * 4.6 + o0 * 2.4, ca + o0 * 2.4]
    z0 = CAM_ZF + 0.1
    for p0, p1 in zip(cbx, cbx[1:] + cbx[:1]):
        e = np.subtract(p1, p0)
        out = np.array([e[1], -e[0]]) / np.linalg.norm(e)
        Fp = [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z0 + 2.45), (p0[0], p0[1], z0 + 2.45)]
        m.face("mp_cb_atlas", *Fp, (out[0], out[1], 0), WHITE, uvs=A.uv("container"))
    m.poly_flat("mp_cb_white", [tuple(q) for q in cbx][::-1], z0 + 2.45, True, (236, 238, 238))
    m.poly_flat("mp_cb_white", [tuple(q) for q in cbx], z0 + 2.45, True, (236, 238, 238))
    # the game's pallets and drums by the bay
    c0, t0, o0 = b.face_at("east", 14.5)
    q = c0 + o0 * 1.5
    for k in range(3):
        pr.put("pallet", F, *q, (0, 1), dz=0.2 * k)
    c0, t0, o0 = b.face_at("east", 3.2)
    for k in range(3):
        q = c0 + o0 * 0.6 + t0 * (k * 0.75)
        pr.put("drum", F, *q)


def cambrosio_cut(c):
    u, v = CAM_F.uv(c)
    z = c[..., 2]
    return (u > -1.0) & (u < CAM_L + 1.0) & (v > -CAM_D - 1.0) & (v < 1.0) & (z > CAM_Z0 - 3) & (z < CAM_RIDGE + 3)


# ------------------------------------------------------------------ 5. Café do Suiso: the roastery in the hall
CAF_F = Frame((-880.21, 1261.68), (-28.64, -1.02))       # O: the SE corner; u runs west along the south side, v south
CAF_L, CAF_D = 28.66, 14.69
CAF_ZF = 543.85
CAF_EAVE = 548.90
CAF_RIDGE = 549.85
CAF_GREY = (196, 198, 198)


def cafe(m, d, A, g, pr):
    F = CAF_F
    b = Bld(F, CAF_L, CAF_D, m, d, A)
    L, D = b.L, b.D
    gz = lambda u, v: g(*F.W(u, v, 0)[:2])
    m.set(F)
    CG = tint(CAF_GREY, 200.0)
    for f in b.faces:                                       # a concrete foot, grey corrugated cladding above
        n = CAF_L if f in ("front", "back") else CAF_D
        b.wall_part(f, 0.0, n, CAF_ZF - 2.5, CAF_ZF + 0.6, "mp_cb_concrete", WHITE, tile=3.0)
        b.wall_part(f, 0.0, n, CAF_ZF + 0.6, CAF_EAVE, "mp_no_corr", CG, tile=2.0)
    vr = -D / 2
    for u, out in ((0.0, (-1, 0, 0)), (L, (1, 0, 0))):
        m.ftri("mp_no_corr", (u, 0.0, CAF_EAVE), (u, -D, CAF_EAVE), (u, vr, CAF_RIDGE), out, CG, 2.0)
    zr = b.gable_roof(CAF_EAVE, math.atan((CAF_RIDGE - CAF_EAVE) / (D / 2)), 0.4, ends=0.3, mat="bld_roof_metal",
                      col=(178, 182, 186), edge=(150, 152, 154), soffit=(160, 162, 164))
    # the skylights: two rows of four along the ridge (the orthophoto)
    pitch = math.atan((CAF_RIDGE - CAF_EAVE) / (D / 2))
    for vv in (-3.2, -D + 3.2 - 2.2):
        for k in range(4):
            u0 = 7.0 + k * 3.6
            side = 1 if vv > vr else -1
            zp = lambda v: CAF_EAVE + (D / 2 + 0.4 - abs(v - vr)) * math.tan(pitch) - 0.4 * math.tan(pitch) + 0.06
            pts = [(u0, vv, zp(vv)), (u0 + 1.2, vv, zp(vv)), (u0 + 1.2, vv + 2.2, zp(vv + 2.2)), (u0, vv + 2.2, zp(vv + 2.2))]
            Wp = [F.W(*q) for q in pts]
            n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
            n = n / np.linalg.norm(n)
            if n[2] < 0:
                n = -n
            d.quad("mp_cb_atlas", Wp, n, A.uv("skylight"), WHITE)
    # the roastery's front on the east end (Bld face "west", u = 0): a timber-clad bay with the door, the window and
    # the sign over them
    face = "west"
    c0, t0, o0 = b.face_at(face, 0.0)
    s0, s1 = 2.6, 12.2
    b.block(c0, t0, o0, s0 - 0.2, s1 + 0.2, 0.0, 0.12, CAF_ZF + 0.2, CAF_ZF + 4.0, tint((126, 90, 60), 46.0), "mp_no_boards",
            tile=2.0)
    for s, w, h, cell in ((4.3, 1.2, 2.4, "door_alu"), (8.6, 4.8, 2.0, "cafe_win")):
        cc = c0 + t0 * s + o0 * 0.13
        m.sign("mp_cb_atlas", *cc, CAF_ZF + (0.05 if cell == "door_alu" else 0.45), w, h, o0, A, cell)
    cc = c0 + t0 * ((s0 + s1) / 2) + o0 * 0.13
    d.sign("mp_cb_atlas", *cc, CAF_ZF + 2.75, 6.0, 1.2, o0, A, "cafe", off=0.02)
    cc = c0 + t0 * 4.3
    b.block(c0, t0, o0, 3.3, 5.3, 0.0, 1.4, CAF_ZF - 0.4, CAF_ZF + 0.02, G, "mp_cb_granite")
    for s in (3.2, 13.4):                                   # two lamps
        cc = c0 + t0 * s
        d.tube("mp_cb_white", [F.W(*(cc + o0 * 0.12), CAF_ZF + 3.0), F.W(*(cc + o0 * 0.5), CAF_ZF + 3.0)], 0.015, IRON, k=5)
        d.blob("mp_cb_glass", F.W(*(cc + o0 * 0.52), CAF_ZF + 2.85), (0.12, 0.12, 0.14), (250, 236, 200),
               np.random.default_rng(5), k=5)
    cc = c0 + t0 * 6.0 + o0 * 0.9
    d.sign("mp_cb_atlas", *cc, CAF_ZF + 0.02, 0.5, 0.75, o0, A, "chalk")
    # the rest of the hall: a roller door and high windows on the south side, windows on the west end and north side
    b.window("front", 20.0, CAF_ZF + 0.02, 3.6, w=3.8, cell="roller_door", surround=None)
    for s in (4.0, 8.0, 12.0, 24.5):
        b.window("front", s, CAF_ZF + 2.4, 1.0, w=2.2, cell="small", surround=None)
    for s in (4.0, 10.0, 16.0, 22.0):
        b.window("back", s, CAF_ZF + 2.4, 1.0, w=2.2, cell="small", surround=None)
    for s in (4.0, 10.0):
        b.window("east", s, CAF_ZF + 1.0, 1.4, w=1.4, cell="roller", surround=None)
    # the game's tables and chairs in front of the roastery
    for s, vv in ((9.5, 2.3), (12.0, 2.3)):
        q = c0 + t0 * s + o0 * vv
        pr.put("table", F, *q)
        for ang in (0.0, math.pi):
            dv = np.array([math.cos(ang), math.sin(ang)]) * 0.6
            fq = -dv
            pr.put("chair", F, *(q + dv), tuple(fq))
    q = c0 + t0 * 2.0 + o0 * 0.6
    pr.put("planter_square", F, *q, tuple(t0))


def cafe_cut(c):
    u, v = CAF_F.uv(c)
    z = c[..., 2]
    return (u > -0.9) & (u < CAF_L + 0.9) & (v > -CAF_D - 0.9) & (v < 0.9) & (z > CAF_ZF - 5) & (z < CAF_RIDGE + 3)


# ------------------------------------------------------------------ 6. the pharmacy of Bedigliora
FAR_F = Frame((-875.06, 1512.81), (-8.93, 17.85))       # O: the SW corner; u runs NNW along the road front (WSW)
FAR_L, FAR_D = 19.95, 14.14
FAR_FL = (583.40, 586.60, 589.60)
FAR_EAVE = 592.60
FAR_WHITE = (244, 244, 240)


def farmacia(m, d, A, g, pr):
    F = FAR_F
    b = Bld(F, FAR_L, FAR_D, m, d, A)
    L, D = b.L, b.D
    m.set(F)
    PW = P(FAR_WHITE)
    b.walls(FAR_FL[0] - 3.5, FAR_EAVE, "bld_plaster", PW, tile=5.0)
    b.walls(FAR_FL[0] - 3.5, FAR_FL[0] + 0.15, "mp_cb_concrete", WHITE, tile=3.0)
    # the pharmacy: teal glazing along the front, the door at the north end, the brown canopy slab over them
    m.sign("mp_cb_atlas", 6.5, 0.04, FAR_FL[0] + 0.15, 11.0, 2.55, (0, 1), A, "pharm_win")
    m.sign("mp_cb_atlas", 13.5, 0.04, FAR_FL[0] + 0.02, 2.0, 2.65, (0, 1), A, "door_alu")
    m.box("mp_cb_white", -0.6, 15.0, 0.0, 1.25, FAR_FL[1] - 0.45, FAR_FL[1] - 0.15, (104, 72, 50), tile=1.0)
    d.sign("mp_cb_cutout", 7.0, 1.25, FAR_FL[1] - 0.44, 4.6, 0.28, (0, 1), A, "pharm_text", off=0.006)
    d.sign("mp_cb_cutout", 7.0, 0.04, FAR_FL[0] + 2.75, 6.4, 0.42, (0, 1), A, "pharm_text", off=0.01)
    # the flats' door on the north end of the front, the bells
    m.sign("mp_cb_atlas", 17.5, 0.04, FAR_FL[0] + 0.02, 1.2, 2.4, (0, 1), A, "door_flats")
    d.sign("mp_cb_atlas", 18.5, 0.04, FAR_FL[0] + 1.1, 0.25, 0.25, (0, 1), A, "bells", off=0.01)
    # the green cross on its bracket at the south corner, lit (both faces)
    cp = np.array([-0.05, 0.85])
    zc = FAR_FL[1] + 0.35
    m.tube("mp_cb_white", [F.W(-0.02, 0.0, zc + 0.35), F.W(*cp, zc + 0.35)], 0.03, (90, 90, 90), k=6)
    m.box("mp_cb_white", cp[0] - 0.06, cp[0] + 0.06, cp[1] - 0.4, cp[1] + 0.4, zc - 0.4, zc + 0.4, (40, 40, 40), tile=1.0)
    for sgn in (-1, 1):
        q = cp + np.array([sgn * 0.065, 0.0])
        d.sign("mp_no_lit", *q, zc - 0.38, 0.76, 0.76, (sgn, 0), A, "cross")
    # upper floors: windows with grey blinds, glass balconies on the south side (face "west", u = 0)
    for fl in FAR_FL[1:]:
        for s in (2.0, 5.2, 8.4, 11.6, 14.8, 18.0):
            b.window("front", s, fl + 0.85, 1.45, w=1.3, cell="roller", surround=None)
        for s in (2.0, 5.5, 9.0, 12.5, 16.5):
            b.window("back", s, fl + 0.85, 1.45, w=1.3, cell="roller", surround=None)
        for s in (2.5, 6.0):
            b.window("east", s, fl + 0.85, 1.45, w=1.3, cell="roller", surround=None)
        # the balcony on the south end: a slab, a glass railing, the door to it
        c0, t0, o0 = b.face_at("west", 0.0)
        b.block(c0, t0, o0, 1.0, 12.5, 0.0, 1.6, fl - 0.05, fl + 0.15, P((236, 236, 232)), "bld_plaster", tile=5.0)
        for s in (3.2, 9.0):
            b.window("west", s, fl + 0.15, 2.3, w=2.2, cell="roller_door", surround=None)
        Pq = [F.W(*(c0 + t0 * 1.0 + o0 * 1.6), fl + 0.15), F.W(*(c0 + t0 * 12.5 + o0 * 1.6), fl + 0.15),
              F.W(*(c0 + t0 * 12.5 + o0 * 1.6), fl + 1.15), F.W(*(c0 + t0 * 1.0 + o0 * 1.6), fl + 1.15)]
        nn = F.vec(*o0)
        d.quad("mp_cb_glass", Pq, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], (150, 190, 196))
        d.quad("mp_cb_glass", [Pq[1], Pq[0], Pq[3], Pq[2]], -nn, [(0, 0), (1, 0), (1, 1), (0, 1)], (150, 190, 196))
        m.tube("mp_cb_white", [Pq[3], Pq[2]], 0.025, (200, 200, 200), k=6)
    for s in (5.0, 11.0):                                   # the ground floor's south side
        b.window("west", s, FAR_FL[0] + 0.5, 1.9, w=2.0, cell="pharm_win", surround=None)
    # the hip roof of grey tiles, wooden eaves, the solar panels on the front slope's south part
    pitch = math.radians(16.0)
    over = 0.9
    b.hip_roof(FAR_EAVE, pitch, over, mat="bld_roof_tegole", col=(120, 118, 116), edge=(110, 74, 48), soffit=(150, 106, 70))
    zpl = lambda v: FAR_EAVE + (over - v) * math.tan(pitch)
    for row in range(3):
        v0 = over - 1.2 - row * 1.75
        for k in range(5):
            ua = 1.5 + k * 1.05
            pv_quad(m, F, A, [(ua, v0, zpl(v0) + 0.08), (ua + 1.0, v0, zpl(v0) + 0.08), (ua + 1.0, v0 - 1.7, zpl(v0 - 1.7) + 0.08),
                              (ua, v0 - 1.7, zpl(v0 - 1.7) + 0.08)])
    # the game's furniture: square planters along the glazing, a bench by the door, a bin
    for s in (2.0, 10.5):
        pr.put("planter_square", F, s, 0.55, (1, 0))
    pr.put("bin", F, 15.4, 0.55)


def farmacia_cut(c):
    u, v = FAR_F.uv(c)
    z = c[..., 2]
    return (u > -1.0) & (u < FAR_L + 1.0) & (v > -FAR_D - 1.0) & (v < 1.4) & (z > FAR_FL[0] - 5) & (z < FAR_EAVE + 5)


# ------------------------------------------------------------------ the step
SITES = (("sessa", sessa, sessa_cut, SES_F.W(SES_L / 2, 0.0, 0)[:2], 18.0, False),
         ("casarte", casarte, casarte_cut, np.mean(CAS_C, 0), 14.0, True),
         ("buthegin", buthegin, buthegin_cut, BUT_F.W(BUT_L / 2, -BUT_D / 2, 0)[:2], 20.0, True),
         ("cambrosio", cambrosio, cambrosio_cut, CAM_F.W(CAM_L / 2, -CAM_D / 2, 0)[:2], 30.0, True),
         ("cafe", cafe, cafe_cut, CAF_F.W(CAF_L / 2, -CAF_D / 2, 0)[:2], 25.0, True),
         ("farmacia", farmacia, farmacia_cut, FAR_F.W(FAR_L / 2, -FAR_D / 2, 0)[:2], 22.0, True))
CUT_GROUPS = ("buildings", "buildings/relief", "buildings/details", "buildings/extras", "buildings/veri",
              "props/shopfronts")


def negozi_ovest_step(root, report=None, only=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    if any(n.startswith(f"{lv}/{rel}/") for n in zi.namelist()):
        print("negozi_ovest: the level has the shops already, nothing done", flush=True)
        return 0
    sites = [s for s in SITES if (not only or s[0] in only) and here(*s[3])]
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/items" in f for g in CUT_GROUPS):
            continue
        whole = "/MissionGroup/buildings/items" in f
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
            s = new_files[sn].decode("utf-8") if sn in new_files else zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            rules = [rule for name, _, rule, c0, reach, rebuild in sites
                     if (rebuild or not whole) and (np.hypot(V[:, 0] - c0[0], V[:, 1] - c0[1]) < reach).any()]
            if not rules:
                continue

            def cut(c, rules=rules):
                k = np.zeros(c.shape[:-1], bool)
                for r in rules:
                    k |= r(c)
                return k
            s2, nrem, _ = dr.rewrite_dae(s, pos, cut)
            if nrem:
                key = sn.rsplit("/", 1)[1]
                stats["removed"][key] = stats["removed"].get(key, 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    new_files.pop(sn, None)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("negozi_ovest: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A = textures()
    g = Ground(root, lv)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"negozi_ovest_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    items = []
    pr = Props(g)
    for name, fn, _, c0, _, _ in sites:
        mm, dd = FMesh(None), FMesh(None)
        fn(mm, dd, A, g, pr)
        origin = np.array([c0[0], c0[1], round(g(*c0))])
        for mesh, suffix, col in ((_rename(mm), "", True), (_rename(dd), "_decor", False)):
            if not mesh.parts:
                continue
            mb = mesh.builder(origin)
            stats[f"triangles_{name}{suffix}"] = mb.triangle_count()
            p = os.path.join(tmpd, f"{name}{suffix}.dae")
            mb.write_dae(p, name=f"{name}{suffix}", origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}{suffix}.dae"
            new_files[sp] = open(p, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
    items += pr.items
    stats["props"] = len(pr.items)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {x.get("name") for x in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in groups) + "\n").encode("utf-8")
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
    tri = sum(v for k, v in stats.items() if k.startswith("triangles_"))
    print("negozi_ovest: %d triangles in %d shapes, %d props of the game, written in %.0f s"
          % (tri, len(items) - len(pr.items), len(pr.items), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1, default=float)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(negozi_ovest_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
                               sys.argv[3].split(",") if len(sys.argv) > 3 else None))
