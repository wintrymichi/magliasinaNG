"""The houses along the Cantonale through the old centre of Pura, dressed by hand from the open street photos (v3.2,
2026-12-18, michi: "inizia a modellare le strade a pura ... fai un thread per ogni casa").

The level had them as swissBUILDINGS3D shapes (their walls and roofs are right: the survey's LOD2) with the generic
facades of buildings_mesh/facades.py (an atlas of window modules, plaster tones from the orthophoto) and the 3D
frames and shutters of facade_relief. The photos (54 Mapillary images 2012-2021 along the road, CC BY-SA 4.0, draft
release foto-pura, never in git; SWISSIMAGE for the roofs) show each house's own colour, its windows and shutters,
the balconies, the shops with their awnings and signs, the garages, the stone ground floors.

Each house is written in dati/pura_cantonale.json:
- "region": the footprint (level x, y) of the house, a little wider than its walls: every wall triangle of the
  building shapes whose centroid lies in it is taken out and written again into this step's shape with the house's
  own plaster (or stone) colour, the plinth in its own colour, no window modules; the roof stays, or takes "roof"
  (tegole, coppi, piode); the facade dressing of earlier steps (relief, details, extras, edifici_veri, shopfronts)
  under the eaves in it goes;
- "facades": ("out": the outward direction, where the region is too thin to tell it; "flat": items on the base line
  itself, not on the outermost wall piece at each u) a base line a -> b on a wall (snapped onto the wall's plane), the street level z0 at a (absolute, or
  read from the terrain), and the items along it: u (m from a) and z (m over z0):
    win      a window: frame, glass, sill, shutters open against the wall ("sh": colour, "state": open/closed/
             half/none), or a roller blind ("kind": "roll", "down": 0..1)
    door     a door (wood, glass, or "kind": "metal")
    shop     a shop window from u0 to u1, z0 to z1 (the room inside, aluminium mullions)
    garage   a garage door
    balcony  a slab from u0 to u1 at z, depth d, with a rail: "solid" (a plastered parapet), "bars", "glass", "net"
             (bars with a green screen)
    awning   a striped awning from u0 to u1 hung at z, depth d, colours "c1", "c2"
    sign     a text panel (or "cell": a picture of the atlas)
    band     a plastered band (string course, eaves band) from u0 to u1 at z, h high
    quoins   painted corner stones at u from z0 to z1
    pipe     a downpipe at u
    arch     an arched opening (a door, a loggia): "fill" dark / lattice / glass, a frame, an iron gate
- "zones": parts of the footprint (polygons) whose walls take another "tone" or stone ("stone": true), told by the
  centroid of each wall triangle (an annex of grey blocks, a stone barn joined to a plastered house);
- "extras": free-standing pieces (a billboard on posts, a pole sign).

The houses are dressed one by one (michi asked for one house at a time); each has the photos it was modelled from
in "photos". A finishing step (after negozi_magliaso, before radars); alone:
    python build_level.py --finish pura_cantonale
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
from scipy.ndimage import maximum_filter
import da_renato as dr
from config import LEVEL_NAME, PROJECT

GROUP = "pura_cantonale"
SPEC = os.path.join(PROJECT, "dati", "pura_cantonale.json")
CUT_GROUPS = ("buildings", "props/shopfronts")
ROOF_NEAR = 1.5          # m: old dressing goes up to the highest roof surface this near (the eaves above a wall)
ROOF_CELL = 0.25
ROOF_MATS = ("bld_roof_",)
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTER_SB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INTER_BL = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
INTER_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

COLOURS = {   # named colours of the spec (sRGB)
    "white": (238, 236, 230), "frame": (232, 230, 224), "green": (62, 96, 62), "dkgreen": (44, 70, 48),
    "brown": (104, 70, 44), "dkbrown": (74, 52, 36), "red": (150, 50, 40), "grey": (150, 150, 146),
    "dkgrey": (84, 86, 86), "alu": (176, 178, 180), "black": (40, 40, 40), "wood": (150, 104, 62),
    "stone": (184, 180, 172), "beige": (214, 200, 170), "ochre": (214, 172, 96), "orange": (214, 120, 60),
    "yellow": (232, 196, 100), "pink": (226, 186, 170), "concrete": (178, 176, 170), "granite": (196, 192, 184),
}
PLASTER_MEAN = 228.0
STONE_MEAN = 150.0


def col(c):
    if c is None:
        return None
    if isinstance(c, str):
        return COLOURS[c]
    return tuple(int(v) for v in c)


# ------------------------------------------------------------------ textures
def _louvres(w=128, h=320):
    """A shutter leaf, light grey (tinted by the vertex colour): frame, slats."""
    im = Image.new("RGBA", (w, h), (226, 226, 226, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(150, 150, 150), width=8)
    d.line([(8, h // 2), (w - 8, h // 2)], fill=(170, 170, 170), width=6)
    for y in range(14, h - 10, 9):
        d.line([(10, y), (w - 10, y)], fill=(176, 176, 176), width=2)
        d.line([(10, y + 3), (w - 10, y + 3)], fill=(246, 246, 246), width=1)
    return im


def _window(w=256, h=360, bars=2, curtain=True, seed=0):
    """Dark glass in a white frame with a cross of bars, a curtain or a lit room behind."""
    r = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (232, 230, 224, 255))
    d = ImageDraw.Draw(im)
    g0 = np.array([46, 52, 58]) + r.integers(-6, 8, 3)
    for y in range(12, h - 12):
        k = y / h
        c = tuple(int(v) for v in g0 + 30 * (1 - k) * np.array([1.0, 1.05, 1.1]))
        d.line([(12, y), (w - 13, y)], fill=c)
    if curtain:
        cc = tuple(int(v) for v in (218, 214, 204) - r.integers(0, 30, 3))
        d.rectangle([14, 14, w - 15, int(h * r.uniform(0.25, 0.5))], fill=cc)
        for x in range(16, w - 16, 10):
            d.line([(x, 14), (x, int(h * 0.3))], fill=tuple(v - 18 for v in cc), width=2)
    d.line([(w // 2, 0), (w // 2, h)], fill=(232, 230, 224), width=12)
    for k in range(1, bars + 1):
        y = int(h * k / (bars + 1))
        d.line([(0, y), (w, y)], fill=(232, 230, 224), width=6)
    d.rectangle([0, 0, w - 1, h - 1], outline=(232, 230, 224), width=12)
    return im


def _roller(w=256, h=320):
    im = Image.new("RGBA", (w, h), (226, 226, 226, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 10):
        d.line([(0, y), (w, y)], fill=(176, 176, 176), width=2)
        d.line([(0, y + 4), (w, y + 4)], fill=(246, 246, 246), width=1)
    return im


def _garage(w=512, h=420):
    im = Image.new("RGBA", (w, h), (226, 226, 226, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 22):
        d.line([(x, 0), (x, h)], fill=(180, 180, 180), width=3)
        d.line([(x + 6, 0), (x + 6, h)], fill=(246, 246, 246), width=2)
    d.rectangle([0, 0, w - 1, h - 1], outline=(150, 150, 150), width=10)
    d.rectangle([w // 2 - 30, int(h * 0.55), w // 2 + 30, int(h * 0.58)], fill=(120, 120, 120))
    return im


def _door(w=220, h=440, glass=False):
    im = Image.new("RGBA", (w, h), (214, 214, 214, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(150, 150, 150), width=10)
    if glass:
        d.rectangle([24, 24, w - 25, int(h * 0.72)], fill=(60, 66, 70), outline=(170, 170, 170), width=6)
    else:
        for k in range(3):
            y0 = 28 + k * (h - 40) // 3
            d.rectangle([26, y0, w - 27, y0 + (h - 40) // 3 - 18], outline=(170, 170, 170), width=6)
    d.rectangle([w - 46, int(h * 0.5), w - 36, int(h * 0.56)], fill=(90, 90, 90))
    return im


def _shop(seed=1, w=512, h=400, kind="grocery"):
    """A shop window seen from outside: dark glass, shelves with goods behind, a reflection."""
    r = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (54, 60, 64, 255))
    d = ImageDraw.Draw(im)
    for k in range(4):
        y = 70 + 80 * k
        d.rectangle([0, y + 52, w, y + 58], fill=(150, 150, 146))
        for i in range(36):
            x = int(r.integers(0, w - 20))
            c = tuple(int(v) for v in r.integers(70, 236, 3))
            d.rectangle([x, y + 18, x + int(r.integers(8, 24)), y + 52], fill=c)
    d.rectangle([0, 0, w, 40], fill=(210, 210, 200))
    im = im.filter(ImageFilter.GaussianBlur(1.4))
    a = np.asarray(im).astype(np.float32)
    a[..., :3] = a[..., :3] * 0.72 + np.linspace(60, 10, h)[:, None, None] * 0.6
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _awning(c1, c2, w=512, h=256, stripe=32):
    im = Image.new("RGBA", (w, h), c1 + (255,))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 2 * stripe):
        d.rectangle([x + stripe, 0, x + 2 * stripe - 1, h], fill=c2)
    # the valance: a scalloped lower edge (alpha)
    for x in range(0, w, stripe):
        d.pieslice([x, h - 40, x + stripe, h + 10], 0, 180, fill=(0, 0, 0, 0))
    return im


def _net(w=256, h=128):
    im = Image.new("RGBA", (w, h), (56, 96, 64, 228))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 6):
        d.line([(x, 0), (x, h)], fill=(40, 74, 48, 240), width=1)
    return im


def _lattice(w=256, h=256):
    """A wooden lattice (a grille of crossed laths) over a dark opening, for arches and porch screens."""
    im = Image.new("RGBA", (w, h), (34, 28, 24, 255))
    d = ImageDraw.Draw(im)
    for k in range(-h, w + h, 22):
        d.line([(k, 0), (k + h, h)], fill=(132, 92, 58, 255), width=6)
        d.line([(k, h), (k + h, 0)], fill=(118, 82, 52, 255), width=6)
    return im


def _text_panel(text, wpx, hpx, bg, fg, font=INTER_B, sub=None, border=None):
    im = Image.new("RGBA", (wpx, hpx), (tuple(bg) + (255,)) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if border:
        d.rectangle([0, 0, wpx - 1, hpx - 1], outline=tuple(border), width=max(4, hpx // 30))
    lines = text.split("\n")
    n = len(lines) + (1 if sub else 0)
    size = int(min(hpx / (n * 1.25), 1.6 * wpx / max(len(s) for s in lines + ([sub] if sub else []))))
    f = dr._font(font, size)
    y = (hpx - n * size * 1.18) / 2 + size * 0.59
    for s in lines:
        d.text((wpx / 2, y), s, font=f, fill=tuple(fg), anchor="mm")
        y += size * 1.18
    if sub:
        d.text((wpx / 2, y), sub, font=dr._font(INTER_M, int(size * 0.6)), fill=tuple(fg), anchor="mm")
    return im


def textures(spec, pictures=None):
    rng = np.random.default_rng(18)
    A = dr.Atlas(4096)
    A.put("louvre", _louvres())
    for k in range(4):
        A.put(f"window{k}", _window(seed=k, curtain=k != 3))
    A.put("window_plain", _window(seed=9, bars=0, curtain=False))
    A.put("roller", _roller())
    A.put("garage", _garage())
    A.put("door", _door())
    A.put("door_glass", _door(glass=True))
    A.put("door_metal", _garage(256, 440))
    for k in range(3):
        A.put(f"shop{k}", _shop(seed=k))
    A.put("net", _net())
    A.put("lattice", _lattice())
    awn, signs = set(), {}
    for h in spec["houses"]:
        for f in h.get("facades", []):
            for it in f.get("items", []):
                if it["t"] == "awning" or (it["t"] == "veranda" and it.get("c1")):
                    awn.add((col(it.get("c1", "orange")), col(it.get("c2", "white"))))
                if it["t"] == "sign" and "text" in it:
                    signs[sign_key(it)] = it
        for it in h.get("extras", []):
            if "text" in it:
                signs[sign_key(it)] = it
    for c1, c2 in sorted(awn):
        A.put(awning_cell(c1, c2), _awning(c1, c2))
    for k, it in sorted(signs.items()):
        w, hh = it["w"], it["h"]
        px = 900 if w / hh > 2 else 600
        if px * hh / w > 900:            # a tall banner: keep the cell in the atlas (a 3,700 px row ran off it)
            px = int(900 * w / hh)
        A.put(k, _text_panel(it["text"], px, max(60, int(px * hh / w)), col(it.get("bg")) if it.get("bg") else None,
                             col(it.get("fg", "black")), INTER_BL if it.get("bold") else INTER_B, it.get("sub"),
                             col(it.get("border")) if it.get("border") else None))
    # pictures of the spec ("cells": name -> drawn here)
    _pictures(A, rng)
    if pictures:
        pictures(A, rng)
    if A.y + A.row > A.S:
        raise RuntimeError("pura_cantonale: the atlas is full (%d px of %d)" % (A.y + A.row, A.S))
    files = {"t_pura_atlas.png": A.im}
    n = 512

    def noise(scale, amp, seed):
        r = np.random.default_rng(seed)
        g = r.standard_normal((n // scale + 2, n // scale + 2))
        im = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        return (np.asarray(im, np.float32) / 255 - 0.5) * 2 * amp

    pl = PLASTER_MEAN + noise(64, 7, 1) + noise(16, 4, 2) + noise(4, 2, 4) + rng.normal(0, 3, (n, n))
    files["t_pura_plaster.png"] = Image.fromarray(np.clip(np.repeat(pl[..., None], 3, -1), 0, 255).astype(np.uint8))
    files["t_pura_stone.png"] = _rubble(rng)
    files["t_pura_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [44, 50, 56]
    gl += np.linspace(22, -6, 64)[:, None, None]
    files["t_pura_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    return files, A


def _rubble(rng, n=1024, tile=3.0):
    """Ticino rubble stone (gneiss, rounded river stones) in lime mortar, 3 m a repeat; mean about STONE_MEAN."""
    im = Image.new("RGB", (n, n), (176, 170, 158))
    d = ImageDraw.Draw(im)
    px = n / tile
    y = 0.0
    while y < n:
        hrow = rng.uniform(0.16, 0.34) * px
        x = -rng.uniform(0, 0.4) * px
        while x < n:
            wst = rng.uniform(0.25, 0.65) * px
            c = np.array([128, 124, 116]) + rng.normal(0, 16) + rng.normal(0, 6, 3)
            if rng.random() < 0.2:
                c += [18, 8, -4]
            pts = []
            for k in range(9):
                a = 2 * math.pi * k / 9
                rr = 0.5 + 0.08 * rng.standard_normal()
                pts.append((x + wst / 2 + math.cos(a) * wst * rr * 0.95, y + hrow / 2 + math.sin(a) * hrow * rr * 0.95))
            for dx in (-n, 0, n):
                for dy in (-n, 0, n):
                    d.polygon([(p[0] + dx, p[1] + dy) for p in pts], fill=tuple(int(v) for v in np.clip(c, 40, 230)))
            x += wst * rng.uniform(0.95, 1.1)
        y += hrow * rng.uniform(0.92, 1.05)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.0)), np.float32)
    a += rng.normal(0, 7, a.shape[:2])[..., None]
    a *= STONE_MEAN / a.mean()
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _pictures(A, rng):
    """Cells drawn for single places (named in the spec by "cell")."""
    # the ice-cream / fridge poster panel of the Pura shop: green board with six pictures
    im = Image.new("RGBA", (900, 420), (140, 200, 150, 255))
    d = ImageDraw.Draw(im)
    for k in range(6):
        x = 40 + 140 * k
        c = [(60, 120, 200), (80, 160, 220), (40, 90, 170), (200, 80, 120), (60, 140, 210), (200, 60, 60)][k]
        d.rectangle([x, 40, x + 110, 150], fill=c, outline=(240, 240, 240), width=6)
        d.ellipse([x + 30, 70, x + 80, 120], fill=(250, 240, 220))
    A.put("pura_green_board", im)
    # a beer brand disc (yellow, a red crest): look-alike, no brand
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 296, 296], fill=(246, 206, 40), outline=(160, 30, 30), width=12)
    d.polygon([(150, 70), (200, 110), (190, 190), (150, 220), (110, 190), (100, 110)], fill=(170, 30, 30))
    d.text((150, 250), "BIRRA", font=dr._font(INTER_B, 40), fill=(150, 30, 30), anchor="mm")
    A.put("beer_disc", im)
    # milk shop sign: blue triangle with white word
    im = Image.new("RGBA", (420, 380), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(210, 6), (414, 374), (6, 374)], fill=(40, 110, 200), outline=(245, 245, 245))
    d.text((210, 280), "Latte", font=dr._font(INTER_BL, 92), fill=(250, 250, 250), anchor="mm")
    A.put("latte", im)
    # v3.3 (2026-12-19, michi's photo 11): the painted crests of the PRESTINO house: an ochre cartouche with scrolls
    # round a shield (red over white, a gold star), painted on the plaster
    im = Image.new("RGBA", (300, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 20, 290, 380], 60, fill=(206, 168, 104, 255), outline=(140, 96, 52, 255), width=8)
    for cx in (40, 260):
        d.ellipse([cx - 34, 6, cx + 34, 74], fill=(196, 154, 92, 255), outline=(140, 96, 52, 255), width=6)
        d.ellipse([cx - 34, 326, cx + 34, 394], fill=(196, 154, 92, 255), outline=(140, 96, 52, 255), width=6)
    shield = [(70, 80), (230, 80), (230, 230), (150, 330), (70, 230)]
    d.polygon(shield, fill=(238, 232, 218, 255), outline=(96, 60, 36, 255))
    d.polygon([(70, 80), (230, 80), (230, 165), (70, 165)], fill=(170, 46, 40, 255))
    d.line(shield + [shield[0]], fill=(96, 60, 36, 255), width=7)
    st = [(150 + 40 * math.cos(math.radians(-90 + 36 * k)) * (1 if k % 2 == 0 else 0.45),
           122 + 40 * math.sin(math.radians(-90 + 36 * k)) * (1 if k % 2 == 0 else 0.45)) for k in range(10)]
    d.polygon(st, fill=(236, 196, 70, 255))
    d.polygon([(150, 200), (185, 240), (150, 285), (115, 240)], fill=(70, 110, 64, 255))
    A.put("pura_scudo", im)
    # a small painted lozenge (the plaster ornament under the house sign)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(60, 4), (116, 60), (60, 116), (4, 60)], fill=(176, 120, 80, 255), outline=(120, 76, 44, 255))
    d.polygon([(60, 34), (86, 60), (60, 86), (34, 60)], fill=(230, 214, 186, 255))
    A.put("pura_rombo", im)
    # the painted picture by the door of the PRESTINO house: a lake and the hills in a brown frame
    im = Image.new("RGBA", (360, 290), (120, 86, 52, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([22, 22, 337, 267], fill=(196, 214, 226, 255))
    d.polygon([(22, 170), (110, 92), (190, 150), (260, 100), (337, 160), (337, 200), (22, 200)], fill=(96, 120, 86, 255))
    d.rectangle([22, 200, 337, 267], fill=(92, 132, 160, 255))
    for k in range(6):
        y = 210 + 9 * k
        d.line([(40 + 20 * k, y), (120 + 25 * k, y)], fill=(170, 196, 210, 255), width=2)
    d.polygon([(200, 200), (214, 150), (226, 200)], fill=(234, 226, 210, 255))
    A.put("prestino_quadro", im)
    # a carved stone crest over a door (a shield in a frame)
    im = Image.new("RGBA", (300, 360), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, 296, 356], 30, fill=(196, 190, 178, 255), outline=(150, 144, 134, 255), width=10)
    d.polygon([(70, 60), (230, 60), (230, 200), (150, 310), (70, 200)], fill=(170, 164, 152), outline=(120, 114, 104))
    d.line([(150, 70), (150, 290)], fill=(130, 124, 114), width=10)
    d.line([(80, 140), (220, 140)], fill=(130, 124, 114), width=10)
    A.put("crest", im)


def sign_key(it):
    return "sign_" + re.sub(r"[^a-z0-9]+", "_", (it["text"] + "_" + str(it.get("bg"))).lower())[:40]


def awning_cell(c1, c2):
    return "awning_%02x%02x%02x_%02x%02x%02x" % (c1 + c2)


# ------------------------------------------------------------------ geometry
def roof_raster(T, bounds):
    """The highest roof surface over each ROOF_CELL cell (roof triangles T (n, 3, 3)), as a lookup of xy points
    that takes the highest within ROOF_NEAR (dressing stands under the eaves or a little out from them)."""
    x0, y0, x1, y1 = bounds[0] - 5, bounds[1] - 5, bounds[2] + 5, bounds[3] + 5
    nx, ny = int((x1 - x0) / ROOF_CELL) + 1, int((y1 - y0) / ROOF_CELL) + 1
    Z = np.full((ny, nx), -1e9)
    for t in T:
        a, b, c = t
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        i0, i1 = int((t[:, 0].min() - x0) / ROOF_CELL), int((t[:, 0].max() - x0) / ROOF_CELL) + 1
        j0, j1 = int((t[:, 1].min() - y0) / ROOF_CELL), int((t[:, 1].max() - y0) / ROOF_CELL) + 1
        i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, nx - 1), min(j1, ny - 1)
        if i1 < i0 or j1 < j0:
            continue
        X, Y = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * ROOF_CELL, y0 + (np.arange(j0, j1 + 1) + 0.5) * ROOF_CELL)
        l1 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / d
        l2 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / d
        l3 = 1 - l1 - l2
        m = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        z = l1 * a[2] + l2 * b[2] + l3 * c[2]
        sub = Z[j0:j1 + 1, i0:i1 + 1]
        sub[m] = np.maximum(sub[m], z[m])
    k = int(round(ROOF_NEAR / ROOF_CELL))
    Z = maximum_filter(Z, size=2 * k + 1)

    def at(P):
        i = np.clip(((P[:, 0] - x0) / ROOF_CELL).astype(int), 0, nx - 1)
        j = np.clip(((P[:, 1] - y0) / ROOF_CELL).astype(int), 0, ny - 1)
        return Z[j, i]
    return at


class Mesh(dr.Mesh):
    """da_renato's mesh, in level coordinates."""

    def wq(self, mat, P, n, uvs, c):
        self.quad(mat, [np.asarray(p, float) for p in P], np.asarray(n, float), uvs, c)

    def box3(self, mat, o, ex, ey, ez, c, uvs=None, skip=()):
        """A box from corner o along the three edge vectors ex (u), ey (out), ez (up)."""
        o, ex, ey, ez = (np.asarray(v, float) for v in (o, ex, ey, ez))
        L = [np.linalg.norm(v) for v in (ex, ey, ez)]
        faces = {
            "+y": ([o + ey, o + ey + ex, o + ey + ex + ez, o + ey + ez], ey, (L[0], L[2])),
            "-y": ([o + ex, o, o + ez, o + ex + ez], -ey, (L[0], L[2])),
            "+x": ([o + ex + ey, o + ex, o + ex + ez, o + ex + ey + ez], ex, (L[1], L[2])),
            "-x": ([o, o + ey, o + ey + ez, o + ez], -ex, (L[1], L[2])),
            "+z": ([o + ez, o + ez + ex, o + ez + ex + ey, o + ez + ey], ez, (L[0], L[1])),
            "-z": ([o + ey, o + ey + ex, o + ex, o], -ez, (L[0], L[1])),
        }
        for k, (P, n, (a, b)) in faces.items():
            if k in skip:
                continue
            uv = (uvs or {}).get(k) or [(0, 0), (a, 0), (a, b), (0, b)]
            self.wq(mat, P, n, uv, c)


class Facade:
    """A base line on a wall: P(u, z, off) in level coordinates; out is the outward normal."""

    def __init__(self, a, b, z0, out, prof=()):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.L = float(np.linalg.norm(self.b - self.a))
        self.t = (self.b - self.a) / self.L
        self.n = np.asarray(out, float)
        self.z0 = z0
        self.prof = prof            # (u0, u1, offset) of the wall pieces along the line (a staggered wall)

    def wall(self, u):
        """How far the wall stands out of the base line at u: the outermost piece there."""
        d = [o for u0, u1, o in self.prof if u0 - 0.05 <= u <= u1 + 0.05]
        return float(np.clip(max(d), -0.6, 0.6)) if d else 0.0

    def P(self, u, z, off=0.0):
        xy = self.a + self.t * u + self.n * (off + self.wall(u))
        return np.array([xy[0], xy[1], self.z0 + z])

    def ex(self, w):
        return np.array([*(self.t * w), 0.0])

    def ey(self, d):
        return np.array([*(self.n * d), 0.0])

    def N3(self):
        return np.array([self.n[0], self.n[1], 0.0])


class House:
    def __init__(self, spec, A, ground):
        self.s = spec
        self.A = A
        self.g = ground
        self.tone = col(spec.get("tone", "white"))
        self.m = Mesh()      # collision: walls, balconies, shop fronts
        self.d = Mesh()      # decor: windows, shutters, signs, awnings, rails

    # ---------------- walls
    def walls(self, tris, mats):
        """The old wall triangles in the house's colours, uvs along the wall (world metres)."""
        s = self.s
        stone = s.get("stone", False)
        plinth = s.get("plinth", {})
        pc = col(plinth.get("col", "concrete"))
        stone_to = s.get("stone_to")             # stone ground floor: walls under this z are stone
        zones = [(shapely.Polygon(z["poly"]), z) for z in s.get("zones", [])]   # parts of another colour or stone
        for T, m in zip(tris, mats):
            zone = None
            if zones:
                cx, cy = T[:, 0].mean(), T[:, 1].mean()
                zone = next((z for P, z in zones if P.contains(shapely.Point(cx, cy))), None)
            n = np.cross(T[1] - T[0], T[2] - T[0])
            ln = np.linalg.norm(n)
            if ln < 1e-9:
                continue
            n = n / ln
            if abs(n[2]) > 0.7:
                uv = [(p[0] / 2, p[1] / 2) for p in T]
            else:
                h = np.array([-n[1], n[0]])
                h /= max(1e-9, np.linalg.norm(h))
                uv = [((p[0] * h[0] + p[1] * h[1]) / 2, p[2] / 2) for p in T]
            zc = T[:, 2].mean()
            if zone is not None and not zone.get("stone"):
                self.m.tri("mp_pura_plaster", T, n, uv, dr.tint(col(zone["tone"]), PLASTER_MEAN))
            elif stone or (zone is not None) or (stone_to is not None and zc < stone_to):
                uv = [(a * 2 / 3, b * 2 / 3) for a, b in uv]
                self.m.tri("mp_pura_stone", T, n, uv, (255, 255, 255))
            elif "plinth" in m and not plinth.get("plaster"):
                self.m.tri("mp_pura_plaster", T, n, uv, dr.tint(pc, PLASTER_MEAN))
            else:
                self.m.tri("mp_pura_plaster", T, n, uv, dr.tint(self.tone, PLASTER_MEAN))

    # ---------------- items
    def facade(self, f, F):
        for it in f.get("items", []):
            getattr(self, "i_" + it["t"])(F, it)

    def i_win(self, F, it):
        u, z, w, h = it["u"], it["z"], it.get("w", 1.0), it.get("h", 1.4)
        fr = col(it.get("frame", "frame"))
        kind = it.get("kind", "shutter")
        d = self.d
        cell = it.get("cell", "window%d" % (int(abs(u * 7 + z * 3)) % 4) if not it.get("plain") else "window_plain")
        # glass (in the plane, 1 cm out), the frame round it proud 5 cm
        c0 = F.P(u - w / 2, z, 0.012)
        d.wq("mp_pura_atlas", [c0, c0 + F.ex(w), c0 + F.ex(w) + [0, 0, h], c0 + [0, 0, h]], F.N3(), self.A.uv(cell),
             (255, 255, 255))
        e = 0.07
        for (uu, zz, ww, hh) in ((u - w / 2 - e, z - e, e, h + 2 * e), (u + w / 2, z - e, e, h + 2 * e),
                                 (u - w / 2, z + h, w, e)):
            d.box3("mp_pura_metal", F.P(uu, zz, 0), F.ex(ww), F.ey(0.05), [0, 0, hh], fr, skip=("-y",))
        if it.get("sill", True):
            d.box3("mp_pura_metal", F.P(u - w / 2 - 0.08, z - 0.07, 0), F.ex(w + 0.16), F.ey(0.12), [0, 0, 0.06],
                   col(it.get("sill_col", "granite")), skip=("-y",))
        sh = col(it.get("sh"))
        if kind == "shutter" and sh:
            state = it.get("state", "open")
            leaves = []
            if state == "open":
                leaves = [(u - w / 2 - w / 2 - e, w / 2), (u + w / 2 + e, w / 2)]
            elif state == "closed":
                leaves = [(u - w / 2, w / 2), (u, w / 2)]
            elif state == "half":
                leaves = [(u - w / 2, w / 2), (u + w / 2 + e, w / 2)]
            for uu, ww in leaves:
                o = F.P(uu, z - 0.02, 0.06 if state != "open" else 0.03)
                d.box3("mp_pura_atlas", o, F.ex(ww), F.ey(0.03), [0, 0, h + 0.04], sh,
                       uvs={"+y": self.A.uv("louvre")}, skip=("-y",))
        elif kind == "roll":
            down = it.get("down", 0.3)
            c = sh or col("white")
            if down > 0:
                o = F.P(u - w / 2, z + h * (1 - down), 0.025)
                d.wq("mp_pura_atlas", [o, o + F.ex(w), o + F.ex(w) + [0, 0, h * down], o + [0, 0, h * down]], F.N3(),
                     self.A.uv("roller"), c)

    def i_door(self, F, it):
        u, w, h = it["u"], it.get("w", 1.0), it.get("h", 2.2)
        z = it.get("z", 0.0)
        kind = it.get("kind", "wood")
        cell = {"wood": "door", "glass": "door_glass", "metal": "door_metal"}[kind]
        c = col(it.get("col", "wood" if kind == "wood" else "alu"))
        o = F.P(u - w / 2, z, 0.015)
        self.d.wq("mp_pura_atlas", [o, o + F.ex(w), o + F.ex(w) + [0, 0, h], o + [0, 0, h]], F.N3(), self.A.uv(cell), c)
        e = 0.1
        fr = col(it.get("frame", "granite"))
        for (uu, zz, ww, hh) in ((u - w / 2 - e, z, e, h + e), (u + w / 2, z, e, h + e), (u - w / 2, z + h, w, e)):
            self.d.box3("mp_pura_metal", F.P(uu, zz, 0), F.ex(ww), F.ey(0.04), [0, 0, hh], fr, skip=("-y",))
        if it.get("step"):
            self.m.box3("mp_pura_metal", F.P(u - w / 2 - 0.15, z - 0.17, 0), F.ex(w + 0.3), F.ey(0.35), [0, 0, 0.17],
                        col("granite"), skip=("-y",))

    def i_shop(self, F, it):
        u0, u1, z0, z1 = it["u0"], it["u1"], it.get("z0", 0.0), it["z1"]
        mull = it.get("mull", 1.5)
        k = max(1, int(round((u1 - u0) / mull)))
        cells = it.get("cells") or ["shop0", "shop1", "shop2"]
        for i in range(k):
            a, b = u0 + (u1 - u0) * i / k, u0 + (u1 - u0) * (i + 1) / k
            o = F.P(a, z0, 0.02)
            self.m.wq("mp_pura_atlas", [o, o + F.ex(b - a), o + F.ex(b - a) + [0, 0, z1 - z0], o + [0, 0, z1 - z0]], F.N3(),
                      self.A.uv(cells[i % len(cells)]), (255, 255, 255))
        c = col(it.get("frame", "alu"))
        for i in range(k + 1):
            a = u0 + (u1 - u0) * i / k
            self.d.box3("mp_pura_metal", F.P(a - 0.04, z0, 0), F.ex(0.08), F.ey(0.07), [0, 0, z1 - z0], c, skip=("-y",))
        for zz in (z0, z1 - 0.06) + ((it["transom"],) if it.get("transom") else ()):
            self.d.box3("mp_pura_metal", F.P(u0, zz, 0), F.ex(u1 - u0), F.ey(0.07), [0, 0, 0.06], c, skip=("-y",))

    def i_garage(self, F, it):
        u, w, h = it["u"], it.get("w", 2.5), it.get("h", 2.2)
        z = it.get("z", 0.0)
        o = F.P(u - w / 2, z, 0.015)
        self.m.wq("mp_pura_atlas", [o, o + F.ex(w), o + F.ex(w) + [0, 0, h], o + [0, 0, h]], F.N3(), self.A.uv("garage"),
                  col(it.get("col", "white")))

    def i_balcony(self, F, it):
        u0, u1, z, dd = it["u0"], it["u1"], it["z"], it.get("d", 1.2)
        th = it.get("th", 0.18)
        c = col(it.get("col")) or self.tone
        self.m.box3("mp_pura_plaster", F.P(u0, z - th, 0), F.ex(u1 - u0), F.ey(dd), [0, 0, th], dr.tint(c, PLASTER_MEAN))
        rail = it.get("rail", "bars")
        rh = it.get("rh", 1.0)
        rc = col(it.get("rail_col", "dkgrey"))
        # the three sides of the rail: front, two ends
        sides = [(F.P(u0, z, dd), F.ex(u1 - u0)), (F.P(u0, z, 0), F.ey(dd)), (F.P(u1, z, 0), F.ey(dd))]
        for o, e in sides:
            L = np.linalg.norm(e)
            et = e / L
            nn = np.array([-et[1], et[0], 0.0])
            if rail == "solid":
                self.m.box3("mp_pura_plaster", o - nn * 0.06, e, nn * 0.12, [0, 0, rh], dr.tint(c, PLASTER_MEAN))
                self.d.box3("mp_pura_metal", o - nn * 0.08 + [0, 0, rh], e, nn * 0.16, [0, 0, 0.05], col("concrete"))
                continue
            self.d.box3("mp_pura_metal", o - nn * 0.025 + [0, 0, rh - 0.05], e, nn * 0.05, [0, 0, 0.05], rc)
            if rail in ("glass",):
                q = [o + [0, 0, 0.05], o + e + [0, 0, 0.05], o + e + [0, 0, rh - 0.05], o + [0, 0, rh - 0.05]]
                self.d.wq("mp_pura_glass", q, nn, [(0, 0), (L, 0), (L, 1), (0, 1)], (255, 255, 255))
                self.d.wq("mp_pura_glass", q[::-1], -nn, [(0, 1), (L, 1), (L, 0), (0, 0)], (255, 255, 255))
                for k in range(int(L / 1.2) + 2):
                    p = o + et * min(L, k * 1.2)
                    self.d.box3("mp_pura_metal", p - et * 0.02 - nn * 0.02, et * 0.04, nn * 0.04, [0, 0, rh], rc)
                continue
            k = int(L / 0.12)
            for i in range(k + 1):
                p = o + et * (L * i / max(1, k))
                self.d.box3("mp_pura_metal", p - et * 0.01 - nn * 0.01, et * 0.02, nn * 0.02, [0, 0, rh - 0.05], rc,
                            skip=("-z", "+z"))
            if rail == "net":
                q = [o + nn * 0.03 + [0, 0, 0.1], o + e + nn * 0.03 + [0, 0, 0.1], o + e + nn * 0.03 + [0, 0, rh - 0.08],
                     o + nn * 0.03 + [0, 0, rh - 0.08]]
                uv = self.A.uv("net")
                self.d.wq("mp_pura_cut", q, nn, uv, (255, 255, 255))
                self.d.wq("mp_pura_cut", q[::-1], -nn, uv[::-1], (255, 255, 255))

    def i_awning(self, F, it):
        u0, u1, z, dd = it["u0"], it["u1"], it["z"], it.get("d", 1.4)
        drop = it.get("drop", 0.6)
        cell = awning_cell(col(it.get("c1", "orange")), col(it.get("c2", "white")))
        a, b = F.P(u0, z, 0.02), F.P(u1, z, 0.02)
        c, dd2 = F.P(u1, z - drop, dd), F.P(u0, z - drop, dd)
        n = np.cross(b - a, dd2 - a)
        uv = self.A.uv(cell)
        L = u1 - u0
        rep = max(1, round(L / 2.0))
        u_0, v_0, u_1, v_1 = uv[0][0], uv[0][1], uv[2][0], uv[2][1]
        # top: the stripes run down the slope (one cell per 2 m)
        for i in range(rep):
            p, q = u0 + L * i / rep, u0 + L * (i + 1) / rep
            P = [F.P(p, z, 0.02), F.P(q, z, 0.02), F.P(q, z - drop, dd), F.P(p, z - drop, dd)]
            vm = v_0 + (v_1 - v_0) * 0.2
            for side in (1, -1):
                Q = P if side == 1 else P[::-1]
                U = [(u_0, v_1), (u_1, v_1), (u_1, vm), (u_0, vm)]
                self.d.wq("mp_pura_cut", Q, n * side, U if side == 1 else U[::-1], (255, 255, 255))
            # the valance hanging from the front edge
            P2 = [F.P(p, z - drop - 0.25, dd), F.P(q, z - drop - 0.25, dd), F.P(q, z - drop, dd), F.P(p, z - drop, dd)]
            U2 = [(u_0, v_0), (u_1, v_0), (u_1, vm), (u_0, vm)]
            self.d.wq("mp_pura_cut", P2, F.N3(), U2, (255, 255, 255))
            self.d.wq("mp_pura_cut", P2[::-1], -F.N3(), U2[::-1], (255, 255, 255))
        # arms
        for uu in (u0 + 0.1, u1 - 0.1):
            self.d.tube("mp_pura_metal", [F.P(uu, z - drop - 0.6, 0.02), F.P(uu, z - drop, dd - 0.05)], 0.02,
                        col("alu"), k=6)

    def i_sign(self, F, it):
        u, z, w, h = it["u"], it["z"], it["w"], it["h"]
        cell = it.get("cell") or sign_key(it)
        off = it.get("off", 0.03)
        th = it.get("th", 0.0)
        o = F.P(u - w / 2, z, off + th)
        mat = "mp_pura_cut" if it.get("cut") else "mp_pura_atlas"
        self.d.wq(mat, [o, o + F.ex(w), o + F.ex(w) + [0, 0, h], o + [0, 0, h]], F.N3(), self.A.uv(cell), (255, 255, 255))
        if th:
            self.d.box3("mp_pura_metal", F.P(u - w / 2, z, off), F.ex(w), F.ey(th), [0, 0, h],
                        col(it.get("edge", "white")), skip=("-y", "+y"))

    def i_blade(self, F, it):
        """A sign at right angles to the wall, both faces printed (read right from both sides), on a short arm."""
        u, z, w, h, d = it["u"], it["z"], it["w"], it["h"], it.get("d", 0.15)
        cell = it.get("cell") or sign_key(it)
        n3 = F.N3()
        t3 = np.array([F.t[0], F.t[1], 0.0])
        for side in (1, -1):
            o = F.P(u, z, d) + t3 * 0.012 * side
            e = n3 * w
            Q = [o, o + e, o + e + [0, 0, h], o + [0, 0, h]]
            uv = self.A.uv(cell)
            if side == 1:          # seen from +t: the picture's right towards the wall... read from the viewer
                Q = [o + e, o, o + [0, 0, h], o + e + [0, 0, h]]
            self.d.wq("mp_pura_cut", Q, t3 * side, uv, (255, 255, 255))
        self.d.tube("mp_pura_metal", [F.P(u, z + h + 0.05, 0.0), F.P(u, z + h + 0.05, d + w)], 0.02, col("dkgrey"), k=6)

    def i_band(self, F, it):
        u0, u1, z, h = it["u0"], it["u1"], it["z"], it.get("h", 0.25)
        c = col(it.get("col")) or self.tone
        self.d.box3("mp_pura_plaster", F.P(u0, z, 0), F.ex(u1 - u0), F.ey(it.get("d", 0.05)), [0, 0, h],
                    dr.tint(c, PLASTER_MEAN), skip=("-y",))

    def i_arch(self, F, it):
        """An arched opening (door, loggia, window) u-w/2..u+w/2 from z, h high to the crown (a half round top):
        "fill" dark (a recess), "lattice" (a wooden grille), "glass" (a window); a frame round it ("frame")."""
        u, z, w, h = it["u"], it.get("z", 0.0), it["w"], it["h"]
        r = w / 2
        zs = z + h - r                      # where the round starts
        k = 10
        top = [(u + r * math.cos(math.pi * i / k), zs + r * math.sin(math.pi * i / k)) for i in range(k + 1)]
        outline = [(u - r, z), (u + r, z)] + top        # anticlockwise seen from outside
        fill = it.get("fill", "dark")
        cell = {"lattice": "lattice", "glass": "window_plain"}.get(fill)
        c = col(it.get("col", (255, 255, 255) if cell else (36, 32, 30)))
        cu = (u, z + (h - r) / 2)
        mesh = self.d
        if cell:
            uv0 = self.A.uv(cell)
            (ua, va), (ub, vb) = uv0[0], uv0[2]
        for (p, q) in zip(outline, outline[1:] + outline[:1]):
            P = [F.P(cu[0], cu[1], 0.015), F.P(p[0], p[1], 0.015), F.P(q[0], q[1], 0.015)]
            if cell:
                uv = [(ua + (ub - ua) * ((x - (u - r)) / w), va + (vb - va) * ((zz - z) / h)) for x, zz in (cu, p, q)]
            else:
                uv = [(0, 0), (1, 0), (1, 1)]
            mesh.tri("mp_pura_atlas" if cell else "mp_pura_metal", P, F.N3(), uv, c)
        fr = col(it.get("frame"))
        if fr:
            e = it.get("fw", 0.14)
            pts = [(u + r, z), ] + top + [(u - r, z)]
            for (p, q) in zip(pts, pts[1:]):
                dx, dz = q[0] - p[0], q[1] - p[1]
                L = math.hypot(dx, dz)
                nx, nz = dz / L, -dx / L         # away from the opening (right of the run, which goes anticlockwise)
                a0, a1 = (p[0], p[1]), (q[0], q[1])
                b0, b1 = (p[0] + nx * e, p[1] + nz * e), (q[0] + nx * e, q[1] + nz * e)
                Q = [F.P(a0[0], a0[1], 0.04), F.P(a1[0], a1[1], 0.04), F.P(b1[0], b1[1], 0.04), F.P(b0[0], b0[1], 0.04)]
                self.d.wq("mp_pura_metal", Q, F.N3(), [(0, 0), (1, 0), (1, 1), (0, 1)], fr)
        if it.get("gate"):                  # a wrought iron gate in the lower part
            gz = z + min(h - r, it["gate"])
            n_ = int(w / 0.12)
            for i in range(n_ + 1):
                uu = u - r + w * i / n_
                self.d.box3("mp_pura_metal", F.P(uu - 0.01, z, 0.05), F.ex(0.02), F.ey(0.02), [0, 0, gz - z],
                            col("black"), skip=("-z", "+z"))
            self.d.box3("mp_pura_metal", F.P(u - r, gz - 0.04, 0.05), F.ex(w), F.ey(0.03), [0, 0, 0.04], col("black"))

    def i_quoins(self, F, it):
        u, z0, z1 = it["u"], it.get("z0", 0.3), it["z1"]
        c = dr.tint(col(it.get("col", "white")), PLASTER_MEAN)
        side = it.get("side", 1 if u < F.L / 2 else -1)      # stones run in from the corner
        k = 0
        z = z0
        while z + 0.3 < z1:
            w = 0.6 if k % 2 == 0 else 0.35
            uu = u if side > 0 else u - w
            self.d.box3("mp_pura_plaster", F.P(uu, z + 0.02, 0), F.ex(w), F.ey(0.025), [0, 0, 0.28], c, skip=("-y",))
            z += 0.32
            k += 1

    def i_pipe(self, F, it):
        u = it["u"]
        self.d.tube("mp_pura_metal", [F.P(u, it.get("z0", 0.0), 0.1), F.P(u, it["z1"], 0.1)], 0.045,
                    col(it.get("col", "dkgrey")), k=6)

    def i_box(self, F, it):
        """A plain box on the facade (a vending machine, a pillar, a bench), u0..u1, z0..z1, depth d."""
        mesh = self.m if it.get("solid") else self.d
        mesh.box3("mp_pura_metal" if not it.get("plaster") else "mp_pura_plaster", F.P(it["u0"], it.get("z0", 0.0),
                  it.get("off", 0.0)), F.ex(it["u1"] - it["u0"]), F.ey(it.get("d", 0.4)), [0, 0, it["z1"] - it.get("z0", 0.0)],
                  col(it.get("col", "white")) if not it.get("plaster") else dr.tint(col(it.get("col")), PLASTER_MEAN))

    # ---------------- free-standing
    def extras(self):
        for it in self.s.get("extras", []):
            if it["t"] == "billboard":
                a, b = np.asarray(it["a"], float), np.asarray(it["b"], float)
                z = it["z"]
                F = Facade(a, b, z, np.array(it["out"], float) / np.linalg.norm(it["out"]))
                self.i_sign(F, {"u": F.L / 2, "z": it.get("dz", 0.0), "w": F.L, "h": it["h"], "text": it["text"],
                                "bg": it.get("bg"), "fg": it.get("fg"), "cell": it.get("cell"), "th": 0.06,
                                "edge": it.get("edge", "dkgrey"), "off": 0.0})
                if it.get("back"):          # the back of the board (seen by the traffic the other way)
                    o = F.P(0.0, it.get("dz", 0.0), -0.005)
                    q = [o, o + F.ex(F.L), o + F.ex(F.L) + [0, 0, it["h"]], o + [0, 0, it["h"]]]
                    self.d.wq("mp_pura_metal", q[::-1], -F.N3(), [(0, 0), (1, 0), (1, 1), (0, 1)], col("dkgrey"))


# ------------------------------------------------------------------ the level
class Ground:
    def __init__(self, root, lv):
        blk = None
        for l in open(os.path.join(root, lv, "main", "MissionGroup", "level_objects", "terrain", "items.level.json")):
            if l.strip():
                o = json.loads(l)
                if o.get("class") == "TerrainBlock":
                    blk = o
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        p = os.path.join(root, lv, "theTerrain.ter")
        n = int(np.fromfile(p, "<u4", count=1, offset=1)[0])
        self.q = np.memmap(p, "<u2", "r", offset=5, shape=(n, n))

    def __call__(self, x, y):
        fx, fy = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        c, r = int(fx), int(fy)
        a, b = fx - c, fy - r
        h = np.asarray(self.q[r:r + 2, c:c + 2], np.float64) / 65535.0 * self.maxh + self.z0
        return float((h[0, 0] * (1 - a) + h[0, 1] * a) * (1 - b) + (h[1, 0] * (1 - a) + h[1, 1] * a) * b)


def _geoms(s, pos):
    """(geometry text, vertices (world), [(material, idx (k, 3, stride), block match)])."""
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.array(pa.group(1).split(), np.float64).reshape(-1, 3) + pos
        yield gm, V


def snap_facade(f, walls, out_hint):
    """The base line moved onto the plane of the old wall triangles nearest to it (vertical, facing the same way)."""
    a, b = np.asarray(f["a"], float), np.asarray(f["b"], float)
    t = (b - a) / np.linalg.norm(b - a)
    n = np.array([-t[1], t[0]])
    if np.dot(n, out_hint) < 0:
        n = -n
    best, prof = [], []
    for T in walls:
        nn = np.cross(T[1] - T[0], T[2] - T[0])
        ln = np.linalg.norm(nn)
        if ln < 1e-6 or abs(nn[2]) / ln > 0.1:
            continue
        nn = nn[:2] / np.linalg.norm(nn[:2])
        if np.dot(nn, n) < 0.97:
            continue
        c = T[:, :2].mean(0)
        s_ = np.dot(c - a, t)
        if s_ < -0.5 or s_ > np.linalg.norm(b - a) + 0.5:
            continue
        dist = np.dot(c - a, n)
        if abs(dist) < 0.8:
            best.append((dist, ln))
            if ln > 1.0:            # (twice the area) the pieces big enough to tell where the wall stands
                us = (T[:, :2] - a) @ t
                prof.append((float(us.min()), float(us.max()), float(dist)))
    shift = 0.0
    if best:
        dd = np.array(best)
        shift = float(np.average(dd[:, 0], weights=dd[:, 1]))
        a, b = a + n * shift, b + n * shift
    return a, b, n, [(u0, u1, d - shift) for u0, u1, d in prof]


def pura_cantonale_step(root, report=None, only=None, spec_path=SPEC, group=GROUP, name="pura_case", prefix="pura",
                        house_cls=None, pictures=None, keep_shapes=()):
    """The houses of a spec dressed (spec_path); another step can call it with its own spec, group, shape name, material
    prefix (mp_<prefix>_*), House subclass and atlas pictures (v3.4: scuole_paladina_agno). Shapes whose file name
    starts with one of keep_shapes are never cut (negozi_c: the solar panels of house_pv on the roofs)."""
    t0 = time.time()
    house_cls = house_cls or House
    GROUP = group
    spec = json.load(open(spec_path))
    houses = [h for h in spec["houses"] if not h.get("off") and (not only or h["id"] in only)]
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    shape, dshape = f"{lv}/{rel}/{name}.dae", f"{lv}/{rel}/{name}_decor.dae"
    if shape in zi.NameToInfo:
        print("%s: the level has the houses already, nothing done" % group, flush=True)
        return 0
    regions = [shapely.Polygon(h["region"]) for h in houses]
    allr = shapely.unary_union(regions)
    roofz = {h["id"]: 1e9 for h in houses}
    retag = {}
    for h, r in zip(houses, regions):
        if h.get("roof"):
            retag[h["id"]] = "bld_roof_" + h["roof"]
    new_files, stats = {}, {"removed": {}, "houses": {}}
    walls = {h["id"]: ([], []) for h in houses}
    gone, drop = set(), {}
    roofpts, rtree = [], [None]
    cx, cy = allr.centroid.x, allr.centroid.y
    R = max(math.hypot(x - cx, y - cy) for x, y in allr.convex_hull.exterior.coords) + 5
    # pass 1: the building shapes (walls out, kept for the new shape; roofs retagged)
    jobs = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f or f.endswith(f"/MissionGroup/{g}/items.level.json")
                                                         for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if keep_shapes and os.path.basename(sn).startswith(tuple(keep_shapes)):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            jobs.append((f, o, sn, pos))
    jobs.sort(key=lambda j: not os.path.basename(j[2]).startswith("bld_"))     # the roofs' heights first
    # the far level of a building shape (lod) has big merged triangles whose middles can fall outside a thin region:
    # left there, an old wall stood a few cm in front of the new one (h4s, a front strip of a big block)
    regions_far = [r.buffer(1.0) for r in regions]
    for f, o, sn, pos in jobs:
        s = zi.read(sn).decode("utf-8")
        V = optimize_level.parse(s)[0] + pos
        if not (np.hypot(V[:, 0] - cx, V[:, 1] - cy) < R).any():
            continue
        bld = "/buildings/bld_" in "/" + sn or os.path.basename(sn).startswith("bld_")
        removed = 0
        out, last = [], 0
        first = True
        for gm, Vg in _geoms(s, pos):
            G = gm.group(0)
            blocks = list(re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S))
            newblocks, extra = {}, {}
            for b in blocks:
                mat = b.group(1).replace("-mat", "")
                stride = len(re.findall(r"<input ", b.group(3)))
                idx = np.array(b.group(4).split(), np.int64).reshape(-1, 3, stride)
                C = Vg[idx[:, :, 0]].mean(1)
                inside = np.zeros(len(C), bool)
                which = np.full(len(C), -1)
                for k, r in enumerate(regions if first or not bld else regions_far):
                    hit = shapely.contains_xy(r, C[:, 0], C[:, 1]) & ~inside
                    which[hit] = k
                    inside |= hit
                if not inside.any():
                    newblocks[b] = idx
                    continue
                isroof = mat.startswith(ROOF_MATS)
                if bld and isroof:
                    keep = np.ones(len(idx), bool)
                    for k, h in enumerate(houses):
                        dst = retag.get(h["id"])
                        sel = which == k
                        if sel.any():
                            roofz[h["id"]] = min(roofz[h["id"]], float(Vg[idx[sel][:, :, 0]][..., 2].min()))
                            roofpts.append(Vg[idx[sel][:, :, 0]])
                        if dst and dst != mat and sel.any():
                            extra.setdefault(dst + "-mat", []).append(idx[sel])
                            keep &= ~sel
                    newblocks[b] = idx[keep]
                    continue
                if bld:
                    kill = inside
                    if first:
                        for k in np.nonzero(inside)[0]:
                            walls[houses[which[k]]["id"]][0].append(Vg[idx[k, :, 0]])
                            walls[houses[which[k]]["id"]][1].append(mat)
                else:
                    # facade dressing of the other steps: everything in the region under the roofs
                    # under the roof right above it, not the house's lowest roof: a house with a low annex kept
                    # the old shutters and balcony of its upper floors over the annex roof (h17n)
                    zc = C[:, 2]
                    lim = np.array([roofz.get(houses[w]["id"], 1e9) if w >= 0 else -1e9 for w in which])
                    if rtree[0] is None and roofpts:
                        rtree[0] = roof_raster(np.concatenate(roofpts), allr.bounds)
                    if rtree[0] is not None and inside.any():
                        lim[inside] = np.maximum(lim[inside], rtree[0](C[inside, :2]))
                    kill = inside & (zc < lim - 0.05)
                removed += int(kill.sum())
                newblocks[b] = idx[~kill]
            for b in blocks:
                key = b.group(1)
                if key in extra:
                    newblocks[b] = np.concatenate([newblocks[b]] + extra.pop(key))
            Gs, lastg = [], 0
            for b in blocks:
                keep = newblocks[b]
                Gs.append(G[lastg:b.start()])
                if len(keep):
                    Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                              % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
                lastg = b.end()
            Gs.append(G[lastg:])
            if extra:
                print("pura_cantonale: %s has no %s list, roof left as it was" % (sn, sorted(extra)), flush=True)
            out.append(s[last:gm.start()])
            out.append("".join(Gs))
            last = gm.end()
            first = False
        out.append(s[last:])
        s2 = "".join(out)
        if removed or s2 != s:
            stats["removed"][sn.rsplit("/", 1)[1]] = removed
            if "<triangles" in s2:
                new_files[sn] = s2.encode("utf-8")
            else:
                gone.add(sn)
                drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    print("pura_cantonale: old pieces removed %s" % stats["removed"], flush=True)
    # pass 2: the houses
    files, A = textures(spec, pictures)
    ground = Ground(root, lv)
    m_all, d_all = Mesh(), Mesh()
    for h, r in zip(houses, regions):
        H = house_cls(h, A, ground)
        T, M = walls[h["id"]]
        H.walls(T, M)
        c = np.array([r.centroid.x, r.centroid.y])
        for f in h.get("facades", []):
            a = np.asarray(f["a"], float)
            mid = (a + np.asarray(f["b"], float)) / 2
            a, b, n, prof = snap_facade(f, T, np.asarray(f["out"], float) if "out" in f else mid - c)
            z0 = f.get("z0")
            if z0 is None:
                z0 = ground(*a)
            F = Facade(a, b, z0, n, () if f.get("flat") else prof)
            H.facade(f, F)
        H.extras()
        stats["houses"][h["id"]] = {"walls_retinted": len(T)}
        for src, dst in ((H.m, m_all), (H.d, d_all)):
            for mat, parts in src.parts.items():
                p = dst.parts.setdefault(mat, ([], [], [], []))
                for k in range(4):
                    p[k].extend(parts[k])
    if prefix != "pura":         # own material and texture names (the game keeps one material of a name)
        for msh in (m_all, d_all):
            msh.parts = {k.replace("mp_pura_", f"mp_{prefix}_"): v for k, v in msh.parts.items()}
        files = {k.replace("t_pura_", f"t_{prefix}_"): v for k, v in files.items()}
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"pura_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    origin = np.array([cx, cy, 380.0 if prefix == "pura" else round(float(ground(cx, cy)))])
    items = []
    for mesh, sp, nm, colli in ((m_all, shape, name, True), (d_all, dshape, name + "_decor", False)):
        mb = mesh.builder(origin)
        stats[f"triangles_{nm}"] = mb.triangle_count()
        p = os.path.join(tmpd, nm + ".dae")
        mb.write_dae(p, name=nm, origin=origin, detail=2, orient=False)
        new_files[sp] = open(p, "rb").read()
        o = bng.tsstatic("/" + sp, origin, collision=colli)
        o["__parent"] = GROUP
        items.append(o)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel, prefix))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:          # a step that writes its sites one call each (one shape per site)
        items = [json.loads(l) for l in zi.read(gi).decode("utf-8").splitlines() if l.strip()] + items
    new_files[gi] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for fn, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(fn, now), data)
    print("%s: %d houses, %d + %d triangles, written in %.0f s" % (group, len(houses), stats[f"triangles_{name}"],
          stats[f"triangles_{name}_decor"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


def materials(rel, prefix="pura"):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    mats = [
        bng.material("mp_pura_plaster", color_map=f"{L}/t_pura_plaster.png", roughness=0.9, vert_color=True,
                     ground_type="ASPHALT"),
        bng.material("mp_pura_stone", color_map=f"{L}/t_pura_stone.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_pura_metal", color_map=f"{L}/t_pura_white.png", roughness=0.5, metallic=0.2, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_pura_glass", color_map=f"{L}/t_pura_glass.png", roughness=0.05, metallic=0.6,
                     ground_type="METAL"),
        bng.material("mp_pura_atlas", color_map=f"{L}/t_pura_atlas.png", roughness=0.55, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_pura_cut", color_map=f"{L}/t_pura_atlas.png", roughness=0.7, alpha_test=60, vert_color=True,
                     double_sided=False, ground_type="METAL"),
    ]
    if prefix != "pura":
        mats = json.loads(json.dumps(mats).replace("/t_pura_", f"/t_{prefix}_").replace("mp_pura_", f"mp_{prefix}_"))
    return mats


if __name__ == "__main__":
    import sys
    sys.exit(pura_cantonale_step(sys.argv[1], only=sys.argv[2].split(",") if len(sys.argv) > 2 else None))
