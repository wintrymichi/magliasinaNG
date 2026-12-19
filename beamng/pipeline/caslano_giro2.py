"""Three places of Caslano on the Via Cantonale and above it, modelled by hand (v3.4, 2026-12-19, michi: "modella altre
case manualmente", "fai 4 thread e fanne 12"; this is the first of the four groups):

- the petrol station of Via Cantonale at the FLP crossing (OSM "Piccadilly" with a migrolino shop). The level had
  fuel_stations' generic station on the yard between the two survey canopies (the canopy hung over the parking, the
  pumps beside the house) and the two survey canopies as bare slabs on roof_posts' posts. The street photos (11
  Mapillary images, 2016, CC BY-SA 4.0, draft release foto-giro2) and SWISSIMAGE show: the fuel canopy south-west of
  the house, a square of 7.3 m turned with the road, white with a coloured band, one pump island along the road and
  the tall price totem at the road before it; the house (hip roof, survey) with the shop on its ground floor; north-east
  of it the second square canopy over the red walls and doors of a car wash and body shop, a pink fascia, its white
  board on a post at the road ("Carrozzeria 2000 / Cristal Car autolavaggio"); a "Pane fresco" teardrop flag. In 2016
  the pumps were Eni; OSM has Piccadilly today, so the station wears fuel_stations' Piccadilly look-alike (blue with
  the yellow and red bands, "Piccadolly"); the shop is shopfronts' "migrulino".
- the Quickservice station by the Denner (the survey's canopy 15 x 6.7 m in front of a flat shop): never built by
  fuel_stations (no AI road near its OSM point): white canopy with a blue band, one long island with two pumps, the
  white and blue totem with the red LED prices at the road ("QuikServis", fuel_stations' look-alike);
- the Denner: the shop on the ground floor of the long block west of the parking, the box sign over its entrance on
  the south face (the red mat of the entrance in the orthophoto), and at the parking's corner on the road the tall
  pylon (DINNER box, "Wesh & Go" car wash, "Trendi Jeans", P) with three red flags, as in the photos.

Every company name is a parody (michi 2026-12-18): Piccadolly, migrulino, QuikServis, DINNER, Carrozzeria 2001,
Cristol Car, Wesh & Go, Trendi Jeans.

The parts are built with distributori_magliaso's station helpers (frames, canopy, islands, totems, boards, flags) in
a frame per place, from the survey's canopy corners measured on the built level; their materials are renamed to this
step's own (mp_cg2_*, one atlas). The survey canopies, their posts and coping, fuel_stations' station there (its three
shapes, its eight refuel points, its facility and zone) are taken out; every new dispenser side is a refuel point.
Two shapes a place: the solid parts with collision, the signs, letters and small parts without.

A finishing step (after distributori_magliaso, before lod); alone: python build_level.py --finish caslano_giro2.
Not idempotent: it refuses a level that has the shapes already.
"""
import io, json, math, os, shutil, tempfile, time, zipfile
import numpy as np
from PIL import Image, ImageDraw
import bng
import optimize_level
import da_renato as dr
import distributori_magliaso as dm
import fuel_stations as fs
import shopfronts
from config import LEVEL_NAME

GROUP = "caslano_giro2"
INTER_B, INTER_BL = dm.INTER_B, dm.INTER_BL
INTER_BI = dm.INTER_BI
PREFIX_OLD, PREFIX = "mp_distributori_", "mp_cg2_"

WHITE = (240, 240, 236)
P_BLUE, P_YELLOW, P_RED = (20, 45, 110), (255, 205, 30), (215, 30, 40)     # fuel_stations.BRANDS["piccadolly"]
Q_BLUE = (20, 90, 170)
D_RED = (214, 26, 34)
PINK = (226, 76, 120)
CARWASH_RED = (170, 46, 40)
ORANGE = (245, 110, 0)

# frames from the survey canopies' corners measured on the built level (u along the road towards the north-east,
# v towards the road)
PICC = dm.Frame((86.0, -1983.0), 45.0)        # fuel canopy u, v -3.65..3.65; car wash u 18.4..25.9, v -3.3..4.3;
#                                               house front v -5.7, u 7.8..21.5
QS = dm.Frame((442.25, -1635.5), 41.6)        # canopy u 0.6..14.9, v 0..6.65; the shop behind it (v < 0)
DEN = dm.Frame((417.5, -1625.2), 86.6)        # the Denner block's south face (v = 0, outward +v), u 0..13.6
DPYL = dm.Frame((428.6, -1657.0), 41.6)       # the Denner pylon in the parking's corner, u along the road

# the generic station fuel_stations built here
OLD_FUEL = "fuel_2803837402"


def textures():
    A = dm.Cells()
    F = dr._font
    # ---- Piccadolly: fascia letters, the totem, the pump faces
    im = Image.new("RGBA", (1400, 260), P_BLUE + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 200, 1399, 259], fill=P_RED)
    dr._ctext(d, (0, 0, 1400, 200), "PICCADOLLY", F(INTER_BL, 150), P_YELLOW, spacing=8)
    A.put("picc_band", im)
    im = Image.new("RGBA", (560, 1700), (244, 244, 242, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 559, 420], fill=P_BLUE)
    d.ellipse([170, 40, 390, 260], fill=P_YELLOW)
    dr._ctext(d, (170, 40, 390, 260), "P", F(INTER_BL, 170), P_BLUE)
    dr._ctext(d, (0, 280, 560, 400), "PICCADOLLY", F(INTER_BL, 78), (255, 255, 255))
    d.rectangle([0, 420, 559, 450], fill=P_RED)
    for i, (g, p) in enumerate((("Senza piombo 95", "1.77"), ("Super plus 98", "1.88"), ("Diesel", "1.85"))):
        y = 500 + 260 * i
        d.text((30, y + 25), g, font=F(INTER_B, 44), fill=(40, 40, 40))
        dm._led(d, (40, y + 90, 520, y + 220), p, (255, 50, 30), F(INTER_B, 120))
    d.rectangle([0, 1300, 559, 1699], fill=(255, 255, 255))
    d.rectangle([40, 1340, 519, 1520], fill=ORANGE)
    dr._ctext(d, (40, 1340, 520, 1520), "migrulino", F(INTER_B, 92), (255, 255, 255))
    dr._ctext(d, (0, 1560, 560, 1660), "shop  -  aperto 6-22", F(INTER_B, 48), (40, 40, 40))
    A.put("picc_totem", im)
    # ---- migrulino: the shop's sign
    im = Image.new("RGBA", (1200, 260), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1199, 259], outline=(220, 220, 220), width=8)
    d.ellipse([30, 50, 190, 210], fill=ORANGE)
    d.text((230, 130), "migrulino", font=F(INTER_B, 150), fill=ORANGE, anchor="lm")
    A.put("migrulino", im)
    # ---- the car wash: fascia name, the white board on a post
    im = Image.new("RGBA", (1600, 200), PINK + (255,))
    d = ImageDraw.Draw(im)
    dr._ctext(d, (0, 0, 1600, 200), "CARROZZERIA 2001", F(INTER_BL, 120), (255, 255, 255), spacing=6)
    A.put("carro_band", im)
    im = Image.new("RGBA", (800, 560), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 799, 559], outline=(120, 120, 120), width=8)
    d.text((40, 90), "CARROZZERIA", font=F(INTER_B, 70), fill=(40, 40, 40), anchor="lm")
    d.text((560, 90), "2001", font=F(INTER_BL, 80), fill=P_RED, anchor="lm")
    d.polygon([(40, 200), (120, 160), (120, 185), (300, 185), (300, 215), (120, 215), (120, 240)], fill=(30, 30, 30))
    d.line([(40, 280), (760, 280)], fill=(180, 180, 180), width=4)
    d.polygon([(60, 330), (110, 380), (60, 430), (10, 380)], fill=(60, 150, 210))
    d.text((140, 380), "CRISTOL CAR SA", font=F(INTER_B, 72), fill=(30, 80, 150), anchor="lm")
    dr._ctext(d, (0, 440, 800, 540), "autolavaggio", F(INTER_B, 60), (40, 40, 40))
    A.put("carro_board", im)
    im = Image.new("RGBA", (220, 860), (250, 250, 250, 255))
    A.put("flag_pane", dm._vtext(im, "Pane fresco", F(INTER_BI, 110), P_RED))
    # ---- QuikServis
    im = Image.new("RGBA", (1300, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((10, 110), "QUIK", font=F(INTER_BL, 170), fill=Q_BLUE + (255,), anchor="lm")
    d.text((520, 110), "SERVIS", font=F(INTER_B, 170), fill=(90, 150, 210, 255), anchor="lm")
    A.put("quik_letters", im)
    im = Image.new("RGBA", (500, 1800), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 499, 1799], outline=(200, 205, 210), width=8)
    d.text((40, 120), "QUIK", font=F(INTER_BL, 120), fill=Q_BLUE, anchor="lm")
    d.text((40, 250), "SERVIS", font=F(INTER_B, 110), fill=(90, 150, 210), anchor="lm")
    for i, (g, p) in enumerate((("BLEIFREI 95", "1.74"), ("BLEIFREI 98", "1.86"), ("DIESEL", "1.83"))):
        y = 360 + 270 * i
        d.rectangle([30, y, 469, y + 60], fill=Q_BLUE)
        dr._ctext(d, (30, y, 470, y + 60), g, F(INTER_B, 44), (255, 255, 255))
        dm._led(d, (30, y + 70, 470, y + 230), p, (255, 45, 30), F(INTER_B, 130))
    d.rectangle([30, 1220, 469, 1400], fill=(255, 214, 0))
    dr._ctext(d, (30, 1220, 470, 1400), "auto lavaggio", F(INTER_B, 58), (30, 30, 30))
    dr._ctext(d, (0, 1450, 500, 1560), "QUIK SHOP", F(INTER_BL, 70), Q_BLUE)
    A.put("quik_totem", im)
    im = Image.new("RGBA", (900, 200), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 899, 199], outline=Q_BLUE, width=10)
    dr._ctext(d, (0, 0, 900, 200), "QUIK SHOP", F(INTER_BL, 120), Q_BLUE, spacing=6)
    A.put("quik_shop", im)
    # ---- DINNER: the box sign, the pylon, the flag
    im = Image.new("RGBA", (1400, 330), D_RED + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1399, 329], outline=(250, 250, 250), width=22)
    dr._ctext(d, (0, 0, 1400, 330), "DINNER", F(INTER_BI, 235), (252, 252, 252), spacing=10)
    A.put("dinner_box", im)
    im = Image.new("RGBA", (700, 1500), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 699, 420], fill=D_RED)
    d.rectangle([14, 14, 685, 406], outline=(250, 250, 250), width=12)
    dr._ctext(d, (0, 0, 700, 420), "DINNER", F(INTER_BI, 150), (255, 255, 255))
    d.rectangle([0, 440, 699, 780], fill=(250, 250, 250))
    d.ellipse([40, 500, 240, 720], fill=(40, 140, 210))
    d.text((270, 560), "WESH", font=F(INTER_BL, 96), fill=(30, 90, 170), anchor="lm")
    d.text((270, 670), "& GO", font=F(INTER_BL, 96), fill=(240, 160, 0), anchor="lm")
    d.rectangle([0, 800, 699, 1120], fill=(255, 214, 0))
    dr._ctext(d, (0, 830, 700, 980), "Trendi", F(INTER_BI, 130), (30, 30, 30))
    dr._ctext(d, (0, 970, 700, 1100), "Jeans", F(INTER_BL, 120), (30, 30, 30))
    d.rectangle([0, 1140, 699, 1499], fill=(250, 250, 250))
    d.rectangle([40, 1180, 300, 1460], fill=(20, 70, 160))
    dr._ctext(d, (40, 1180, 300, 1460), "P", F(INTER_BL, 220), (255, 255, 255))
    d.rectangle([340, 1260, 660, 1380], fill=D_RED)
    dr._ctext(d, (340, 1260, 660, 1380), "DINNER", F(INTER_BI, 64), (255, 255, 255))
    A.put("dinner_pylon", im)
    im = Image.new("RGBA", (220, 860), D_RED + (255,))
    ImageDraw.Draw(im).rectangle([0, 0, 219, 859], outline=(250, 250, 250), width=8)
    A.put("dinner_flag", dm._vtext(im, "DINNER", F(INTER_BI, 170), (252, 252, 252)))
    # ---- pump faces
    for key, bg, fg, name in (("picc", P_BLUE, P_YELLOW, "PICCADOLLY"), ("quik", (250, 250, 250), Q_BLUE, "QUIK")):
        im = Image.new("RGBA", (300, 640), (236, 236, 234, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 299, 110], fill=bg)
        dr._ctext(d, (0, 0, 300, 110), name, F(INTER_BL, 44 if len(name) > 6 else 64), fg)
        d.rectangle([30, 150, 270, 300], fill=(24, 28, 30))
        d.text((250, 190), "CHF 61.20", font=F(INTER_B, 34), fill=(120, 230, 120), anchor="rm")
        d.text((250, 250), "LT 34.58", font=F(INTER_B, 34), fill=(120, 230, 120), anchor="rm")
        for i, c in enumerate(((0, 150, 70), (20, 80, 170), (25, 25, 25))):
            d.rectangle([40 + 80 * i, 340, 100 + 80 * i, 390], fill=c)
        for r in range(4):
            for c in range(3):
                d.rectangle([90 + 44 * c, 420 + 36 * r, 122 + 44 * c, 446 + 36 * r], fill=(70, 72, 75))
        d.rectangle([0, 600, 299, 639], fill=(110, 110, 110))
        A.put(f"pump_{key}", im)
    # roller doors of the car wash
    im = Image.new("RGBA", (400, 360), (196, 198, 200, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 360, 12):
        d.line([0, y, 399, y], fill=(160, 162, 164), width=3)
    A.put("roller", im)
    A = A.pack()
    files = {"t_cg2_atlas.png": A.im}
    n = 256
    im = Image.new("RGB", (n, n), (238, 238, 236))
    d = ImageDraw.Draw(im)
    for k in range(0, n, n // 4):
        d.line([k, 0, k, n], fill=(214, 215, 213), width=2)
    d.rectangle([n * 0.36, n * 0.42, n * 0.64, n * 0.58], fill=(255, 255, 250), outline=(180, 180, 178), width=3)
    files["t_cg2_ceiling.png"] = im
    files["t_cg2_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    gl = np.zeros((64, 64, 3), np.float32) + [38, 44, 50]
    gl += np.linspace(16, -6, 64)[:, None, None]
    files["t_cg2_glass.png"] = Image.fromarray(np.clip(gl, 0, 255).astype(np.uint8))
    files["t_cg2_bands.png"] = fs.bands_image()
    files["t_cg2_brick.png"] = brick_image()
    files["t_cg2_render.png"] = render_image()
    return files, A, {"panel": 220.0}


def brick_image(n=1024, tile=1.2):
    """Long thin face brick (49 x 4 cm, 2 cm joints, half bond) over tile m, warm grey-brown, a little uneven."""
    rng = np.random.default_rng(49)
    px = n / tile
    im = np.zeros((n, n, 3), np.float32) + [172, 166, 156]                  # mortar
    course, bl = 0.06, 0.51
    for r in range(int(round(tile / course))):
        y0, y1 = int(round(r * course * px)), int(round((r * course + 0.04) * px))
        off = (r % 2) * bl / 2
        for k in range(-1, int(tile / bl) + 2):
            x0 = int(round((off + k * bl) * px)); x1 = int(round((off + k * bl + 0.49) * px))
            col = np.array([148, 124, 104], np.float32) * rng.uniform(0.86, 1.12) + rng.normal(0, 5, 3)
            for xa, xb in ((max(x0, 0), min(x1, n)), (max(x0 + n, 0), min(x1 + n, n)), (max(x0 - n, 0), min(x1 - n, n))):
                if xb > xa:
                    im[y0:y1, xa:xb] = col
    im += rng.normal(0, 6, (n, n, 1))
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def render_image(n=512):
    rng = np.random.default_rng(7)
    im = np.zeros((n, n), np.float32) + 200 + rng.normal(0, 9, (n, n))
    return Image.fromarray(np.repeat(np.clip(im, 0, 255).astype(np.uint8)[..., None], 3, -1))


def renamed(mesh):
    """distributori_magliaso's material names -> this step's."""
    mesh.parts = {(PREFIX + k[len(PREFIX_OLD):] if k.startswith(PREFIX_OLD) else k): v for k, v in mesh.parts.items()}
    return mesh


# ------------------------------------------------------------------ the places
def piccadilly(st):
    m, d, A = st.m, st.d, st.A
    # the fuel canopy
    u0, u1, v0, v1 = -3.65, 3.65, -3.65, 3.65
    g = st.gmax([(u0, v1), (u1, v1), (u0, v0), (u1, v0)])
    zc = g + 4.5
    st.canopy(u0, u1, v0, v1, zc, 0.9, P_BLUE, [(0.0, 0.12, P_RED), (0.72, 0.9, P_YELLOW)])
    for (cu, cv, f) in ((0.0, v1 + 0.07, "+v"), (u0 - 0.07, 0.0, "-u"), (u1 + 0.07, 0.0, "+u")):
        d.sign("mp_distributori_atlas", cu, cv, zc + 0.14, 3.4, 3.4 * 200 / 1400, f, A, "picc_band", off=0.03)
    st.island(-2.4, 2.4, 0.0, 1, "pump_picc", posts=(-2.05, 2.05), zc=zc)
    # the totem at the road before it, faces to both directions
    st.totem(-7.0, 7.6, 1.5, 6.6, "picc_totem", facing=("+u", "-u"), plinth=0.6)
    st.flag(5.2, 6.8, "flag_pane", h=3.6, facing="+v")
    # the shop in the house: the sign over the door, a glass door
    gh = st.gmax([(11.0, -5.4), (17.0, -5.4)])
    d.sign("mp_distributori_atlas", 14.0, -5.7, gh + 2.55, 4.2, 0.91, "+v", A, "migrulino", off=0.1)
    st.glazing((12.4, -5.62), (15.6, -5.62), gh + 0.02, gh + 2.3, (0, 1), mull=1.6)
    # the car wash and body shop: red walls and roller doors under the second canopy, its pink fascia
    cu0, cu1, cv0, cv1 = 18.4, 25.9, -3.3, 4.3
    gw = st.gmax([(cu0, cv1), (cu1, cv1), (cu0, cv0), (cu1, cv0)])
    zr = gw + 3.9
    st.canopy(cu0, cu1, cv0, cv1, zr, 0.7, PINK, [])
    d.sign("mp_distributori_atlas", (cu0 + cu1) / 2, cv1 + 0.07, zr + 0.06, 5.6, 0.58, "+v", A, "carro_band", off=0.03)
    d.sign("mp_distributori_atlas", cu0 - 0.07, (cv0 + cv1) / 2, zr + 0.06, 5.6, 0.58, "-u", A, "carro_band", off=0.03)
    bu0, bu1, bv0, bv1 = cu0 + 0.3, cu1 - 0.3, cv0 + 0.05, 0.6
    m.box("mp_distributori_metal", bu0, bu1, bv0, bv1, gw - 0.4, zr, CARWASH_RED, skip=("-z", "+z"))
    for uc in (bu0 + 1.9, bu1 - 1.9):
        d.sign("mp_distributori_atlas", uc, bv1, gw + 0.02, 3.0, 3.0, "+v", A, "roller", off=0.03)
    for uu in (cu0 + 0.25, cu1 - 0.25):
        m.rbox("mp_distributori_metal", uu, cv1 - 0.3, 0.15, 0.15, st.g(uu, cv1 - 0.3) - 0.2, zr, (230, 230, 228),
               skip=("-z", "+z"))
    st.board(17.2, 6.4, 1.8, 1.26, 1.6, "carro_board", "+u", two_sided=True)
    return g


def quickservice(st):
    m, d, A = st.m, st.d, st.A
    u0, u1, v0, v1 = 0.6, 14.9, 0.0, 6.65
    g = st.gmax([(u0, v1), (u1, v1), (u0, v0 + 1), (u1, v0 + 1)])
    zc = g + 4.6
    st.canopy(u0, u1, v0, v1, zc, 0.95, WHITE, [(0.0, 0.16, Q_BLUE), (0.8, 0.95, (90, 150, 210))])
    for (cu, cv, f) in (((u0 + u1) / 2, v1 + 0.07, "+v"), (u0 - 0.07, (v0 + v1) / 2, "-u"), (u1 + 0.07, (v0 + v1) / 2, "+u")):
        d.sign("mp_distributori_cut", cu, cv, zc + 0.2, 3.6, 3.6 * 220 / 1300, f, A, "quik_letters", off=0.04)
    st.island(2.2, 13.3, 3.4, 2, "pump_quik", posts=(2.6, 12.9), zc=zc)
    st.totem(-2.6, 9.4, 1.4, 6.8, "quik_totem", facing=("+u", "-u"), col=(246, 246, 246), plinth=0.5)
    gs = st.gmax([(4.0, -0.3), (11.0, -0.3)])
    d.sign("mp_distributori_atlas", 7.5, -0.15, gs + 2.7, 3.6, 0.8, "+v", A, "quik_shop", off=0.1)
    st.bin(15.8, 1.0, col=(30, 90, 160))
    return g


def denner(st):
    m, d, A = st.m, st.d, st.A
    # the box sign over the entrance on the block's south face (red mat at u 9-14), a glass front under it
    gf = st.gmax([(8.5, 1.0), (13.5, 1.0)])
    m.box("mp_distributori_metal", 7.6, 14.0, 0.0, 0.25, gf + 2.95, gf + 3.85, D_RED, skip=("-v",))
    d.sign("mp_distributori_atlas", 10.8, 0.25, gf + 3.0, 3.4, 0.8, "+v", A, "dinner_box", off=0.02)
    st.glazing((8.2, 0.05), (13.4, 0.05), gf + 0.02, gf + 2.6, (0, 1), mull=1.3)
    return gf


def denner_pylon(st):
    """The pylon at the parking's corner by the road, its faces to both directions of the road, three flags."""
    g = st.totem(0.0, 0.0, 1.9, 6.4, "dinner_pylon", facing=("+u", "-u"), col=(236, 236, 234), plinth=1.9)
    for k in range(3):
        st.flag(-3.0 - 1.4 * k, -0.4, "dinner_flag", h=6.5, facing="-v")
    return g


# ------------------------------------------------------------------ the scuola media
# The new scuola media (2015-2018, Via Industria): one base carrying three volumes (canton's brochure, "09 Scuola Media
# Caslano"): the classroom block (three storeys, south-west), the public block (library, canteen, hall; north, by Via
# Industria) and the double gym (east). The two main facades of each volume are face brick (SanMarco "Maax", long
# thin bricks 49 x 4 cm laid with 2 cm joints) with precast concrete window surrounds, the others coarse render; the
# roof planes are cut into the volumes (here: a parapet over the survey roof). The survey had the volumes as plain
# plastered boxes with the generic house windows. No open photo (Mapillary/Panoramax: none within 150 m): the look comes
# from that description, the layout and heights from the survey and SWISSIMAGE. The brick's colour is not published
# ("very unusual", made for the site): a warm grey-brown that sits with the hills is a guess.
# rect: the survey roof's corners (minimum rectangle) measured on the built level; long sides first.
SCHOOL = {
    "aule": {"rect": [(361.77, -2262.6), (383.8, -2232.09), (404.0, -2246.66), (381.97, -2277.18)], "roof": (283.34, 284.73),
             "kind": "aule"},
    "pubblico": {"rect": [(391.71, -2221.58), (404.46, -2203.92), (420.17, -2215.27), (407.41, -2232.92)],
                 "roof": (282.78, 282.78), "kind": "pubblico"},
    "palestra": {"rect": [(402.06, -2261.16), (422.0, -2233.45), (451.6, -2254.75), (431.66, -2282.46)],
                 "roof": (283.10, 284.84), "kind": "palestra"},
}
BRICK = (255, 255, 255)
SHELL_OUT, SHELL_IN = 0.12, 0.02        # m outside / inside the survey wall line
PARAPET = 0.35                          # m over the highest point of the survey roof


def school_frame(rect):
    """A frame whose u runs along the rectangle's first (long) side and whose v < 0 is the inside."""
    a, b, c, d = (np.array(q, float) for q in rect)
    if np.linalg.norm(b - a) < np.linalg.norm(c - b):            # make a-b a long side
        a, b, c, d = b, c, d, a
    t = (b - a) / np.linalg.norm(b - a)
    az = math.degrees(math.atan2(t[0], t[1]))
    F = dm.Frame(a, az)
    if F.uv(d)[1] > 0:                                            # inside must be v < 0: start from the other end
        F = dm.Frame(b, az + 180.0)
    us, vs = F.uv(np.array([a, b, c, d]))
    return F, float(us.max()), float(-vs.min())


def oface(m, mat, a, b, c, d, nf, col, tile=1.0):
    """m.face with the corners wound so the face looks along nf (u, v, z of the frame)."""
    a, b, c, d = (np.asarray(x, float) for x in (a, b, c, d))
    if np.dot(np.cross(b - a, c - a), nf) < 0:
        a, b, c, d = b, a, d, c
    m.face(mat, tuple(a), tuple(b), tuple(c), tuple(d), nf, col, tile)


def facade(m, mat, p0, t, n, s0, s1, zb, zt, rows, cols, w, tile=1.2, surround=0.16, col=BRICK):
    """A wall face along p0 + s t (s0..s1; n the outward normal, all in u, v), zb..zt, with openings w wide at the s of
    cols in every row (z0, z1): piers and bands of the wall's material, concrete reveals and surrounds, glass 12 cm in."""
    p0, t, n = (np.asarray(x, float) for x in (p0, t, n))
    nf = (n[0], n[1], 0.0)
    conc = (230, 230, 226)

    def P(sv, off, z):
        q = p0 + sv * t + off * n
        return (q[0], q[1], z)

    def q(a0, a1, b0, b1, mt, cl, off, tl):
        if a1 - a0 < 0.01 or b1 - b0 < 0.01:
            return
        oface(m, mt, P(a0, off, b0), P(a1, off, b0), P(a1, off, b1), P(a0, off, b1), nf, cl, tl)
    ops = sorted(c for c in cols if s0 + w / 2 + 0.3 < c < s1 - w / 2 - 0.3)
    zs = [zb] + [z for r in rows for z in r] + [zt]
    for i in range(0, len(zs) - 1, 2):                                   # bands between rows
        q(s0, s1, zs[i], zs[i + 1], mat, col, 0.0, tile)
    for (z0, z1) in rows:
        edges = [s0] + [x for c in ops for x in (c - w / 2, c + w / 2)] + [s1]
        for i in range(0, len(edges), 2):                                 # piers
            q(edges[i], edges[i + 1], z0, z1, mat, col, 0.0, tile)
        for c in ops:
            a0, a1 = c - w / 2, c + w / 2
            q(a0, a1, z0, z1, "mp_cg2_glass", (255, 255, 255), -0.12, 1.0)
            for sv, sg in ((a0, 1), (a1, -1)):                            # reveals, looking into the opening
                oface(m, "mp_cg2_conc", P(sv, 0, z0), P(sv, -0.12, z0), P(sv, -0.12, z1), P(sv, 0, z1),
                      (sg * t[0], sg * t[1], 0.0), conc)
            oface(m, "mp_cg2_conc", P(a0, 0, z0), P(a1, 0, z0), P(a1, -0.12, z0), P(a0, -0.12, z0), (0, 0, 1), conc)
            oface(m, "mp_cg2_conc", P(a0, 0, z1), P(a1, 0, z1), P(a1, -0.12, z1), P(a0, -0.12, z1), (0, 0, -1), conc)
            sr = surround                                                 # the precast surround, 2 cm proud
            for (b0, b1, c0, c1) in ((a0 - sr, a1 + sr, z0 - sr, z0), (a0 - sr, a1 + sr, z1, z1 + sr),
                                     (a0 - sr, a0, z0, z1), (a1, a1 + sr, z0, z1)):
                q(b0, b1, c0, c1, "mp_cg2_conc", (236, 234, 228), 0.02, 1.0)


def school(st, key):
    S = SCHOOL[key]
    F = st.F
    L, D = S["L"], S["D"]
    m, d = st.m, st.d
    a, b = -SHELL_OUT, SHELL_OUT
    zt = S["roof"][1] + PARAPET
    g = [st.g(u, v) for u, v in ((0, 0), (L, 0), (L, -D), (0, -D), (L / 2, 0.5), (L / 2, -D - 0.5))]
    zb = min(g) - 0.8
    g_front = min(st.g(u, 1.0) for u in np.linspace(1, L - 1, 6))          # the ground before each long face
    g_back = min(st.g(u, -D - 1.0) for u in np.linspace(1, L - 1, 6))
    kind = S["kind"]
    if kind == "aule":
        w, pitch = 2.4, 3.6
        rows_f = [(gf + 1.0 + 3.6 * k, gf + 3.2 + 3.6 * k) for gf in (g_front,) for k in range(3)]
        rows_b = [(gb + 1.0 + 3.6 * k, gb + 3.2 + 3.6 * k) for gb in (g_back,) for k in range(3)]
    elif kind == "pubblico":
        w, pitch = 3.0, 4.0
        rows_f = [(g_front + 0.4, g_front + 3.2), (g_front + 4.6, g_front + 6.6)]
        rows_b = [(g_back + 0.4, g_back + 3.2), (g_back + 4.6, g_back + 6.6)]
    else:
        w, pitch = 3.2, 3.8
        rows_f = [(g_front + 4.2, g_front + 6.8)]
        rows_b = [(g_back + 4.2, g_back + 6.8)]
    rows_f = [r for r in rows_f if r[1] < zt - 1.0]
    rows_b = [r for r in rows_b if r[1] < zt - 1.0]
    n = int((L - 2.0) // pitch)
    cols = [L / 2 + (k - (n - 1) / 2) * pitch for k in range(n)]
    # the two long faces in brick with openings, the ends in render with fewer, narrower ones
    facade(m, "mp_cg2_brick", (0, b), (1, 0), (0, 1), -b, L + b, zb, zt, rows_f, cols, w)
    facade(m, "mp_cg2_brick", (L, -D - b), (-1, 0), (0, -1), -b, L + b, zb, zt, rows_b, cols, w)
    ne = max(int((D - 4.0) // 4.8), 1)
    cols_e = [D / 2 + (k - (ne - 1) / 2) * 4.8 for k in range(ne)]
    rows_e = rows_f if kind != "palestra" else []
    facade(m, "mp_cg2_render", (L + b, 0), (0, -1), (1, 0), -b, D + b, zb, zt, rows_e, cols_e, 1.6, tile=2.0,
           col=(236, 234, 230))
    facade(m, "mp_cg2_render", (-b, -D), (0, 1), (-1, 0), -b, D + b, zb, zt, rows_e, cols_e, 1.6, tile=2.0,
           col=(236, 234, 230))
    # the parapet's coping (precast, all round) and its inner face down to the roof
    cop = (226, 224, 218)
    inner = 0.3
    ring = [((-b, b), (L + b, b), (L + b, b - inner - b), (-b, b - inner - b)),
            ((-b, -D - b), (L + b, -D - b), (L + b, -D + inner), (-b, -D + inner)),
            ((-b, b), (-b + inner + b, b), (-b + inner + b, -D - b), (-b, -D - b)),
            ((L + b, b), (L - inner, b), (L - inner, -D - b), (L + b, -D - b))]
    for r in ring:
        st.m.poly_flat("mp_cg2_conc", list(r), zt + 0.06, True, cop)
    for (p0, p1, nf) in (((-b + inner, -inner), (L - inner, -inner), (0, -1, 0)),
                         ((L - inner, -D + inner), (-b + inner, -D + inner), (0, 1, 0)),
                         ((L - inner, -inner), (L - inner, -D + inner), (-1, 0, 0)),
                         ((-b + inner, -D + inner), (-b + inner, -inner), (1, 0, 0))):
        oface(m, "mp_cg2_render", (p0[0], p0[1], S["roof"][0] - 0.2), (p1[0], p1[1], S["roof"][0] - 0.2),
               (p1[0], p1[1], zt + 0.06), (p0[0], p0[1], zt + 0.06), nf, (235, 235, 235), 2.0)
    if kind == "palestra":                       # fixed sunshades over the gym's windows: vertical fins
        for r in rows_f:
            for c in cols:
                for k in range(7):
                    uu = c - w / 2 + 0.2 + k * (w - 0.4) / 6
                    d.rbox("mp_distributori_metal", uu, b + 0.25, 0.025, 0.22, r[0] - 0.1, r[1] + 0.1, (190, 192, 194), skip=())
    return min(g)


def school_parts():
    out = []
    for key, S in SCHOOL.items():
        F, L, D = school_frame(S["rect"])
        S["F"], S["L"], S["D"] = F, L, D
        out.append((f"scuola_{key}", F, (lambda k: (lambda st: school(st, k)))(key), None))
    return out


def school_ring(c, key):
    """Centroids in the band round a volume's wall line (inside 0.3 m, outside 0.5 m)."""
    S = SCHOOL[key]
    u, v = S["F"].uv(c)
    inside = (u > -0.5) & (u < S["L"] + 0.5) & (v < 0.5) & (v > -S["D"] - 0.5)
    core = (u > 0.3) & (u < S["L"] - 0.3) & (v < -0.3) & (v > -S["D"] + 0.3)
    return inside & ~core


def school_cut_walls(c):
    r = np.zeros(c.shape[:-1], bool)
    for key, S in SCHOOL.items():
        r |= school_ring(c, key) & (c[..., 2] < S["roof"][0] - 0.05)
    return r


def school_cut_dressing(c):
    r = np.zeros(c.shape[:-1], bool)
    for key, S in SCHOOL.items():
        r |= school_ring(c, key) & (c[..., 2] < S["roof"][1] + 0.8)
    return r


SITES = (("piccadilly", PICC, piccadilly, "Piccadolly"), ("quickservice", QS, quickservice, "QuikServis"),
         ("denner", DEN, denner, None), ("denner_pylon", DPYL, denner_pylon, None)) + tuple(school_parts())
RECTS = {"piccadilly": [(-4, -4), (4, -4), (4, 4), (-4, 4)], "quickservice": [(0.5, 0.2), (15, 0.2), (15, 6.5), (0.5, 6.5)]}


# ------------------------------------------------------------------ cutting the old pieces out
def cut_rule(c):
    z = c[..., 2]
    u, v = PICC.uv(c)
    r = (np.abs(u) < 4.0) & (np.abs(v) < 4.0) & (z > 281.0) & (z < 289.0)            # fuel canopy + posts
    r |= (u > 18.0) & (u < 26.3) & (v > -3.7) & (v < 4.7) & (z > 281.0) & (z < 289.0)  # car wash canopy
    u, v = QS.uv(c)
    r |= (u > 0.2) & (u < 15.3) & (v > 0.1) & (v < 7.0) & (z > 290.0) & (z < 297.5)
    return r


CUT_GROUPS = ("buildings", "props/shopfronts")


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    import italy_mats as it
    return [
        it.material("mp_cg2_conc", "m_concrete_old", ground_type="CONCRETE"),
        bng.material("mp_cg2_metal", color_map=f"{L}/t_cg2_white.png", roughness=0.45, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_cg2_panel", color_map=f"{L}/t_cg2_white.png", roughness=0.55, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_cg2_glass", color_map=f"{L}/t_cg2_glass.png", roughness=0.05, metallic=0.6, ground_type="METAL"),
        bng.material("mp_cg2_ceiling", color_map=f"{L}/t_cg2_ceiling.png", roughness=0.4, ground_type="METAL"),
        bng.material("mp_cg2_bands", color_map=f"{L}/t_cg2_bands.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_cg2_atlas", color_map=f"{L}/t_cg2_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_cg2_cut", color_map=f"{L}/t_cg2_atlas.png", roughness=0.4, alpha_test=60, ground_type="METAL"),
        bng.material("mp_cg2_brick", color_map=f"{L}/t_cg2_brick.png", roughness=0.85, ground_type="CONCRETE"),
        bng.material("mp_cg2_render", color_map=f"{L}/t_cg2_render.png", roughness=0.9, vert_color=True,
                     ground_type="CONCRETE"),
        bng.material("mp_cg2_cloth", color_map=f"{L}/t_cg2_atlas.png", roughness=0.8, ground_type="METAL"),
    ]


def refuel(zi, lv, stations, new_files):
    """As distributori_magliaso.refuel, and fuel_stations' facility and zone of the old station dropped."""
    objs = []
    fac_p, sites_p = f"{lv}/facilities/facilities.facilities.json", f"{lv}/facilities.sites.json"
    fac = json.loads(zi.read(fac_p)) if fac_p in zi.NameToInfo else {"gasStations": []}
    sites = json.loads(zi.read(sites_p)) if sites_p in zi.NameToInfo else {
        "description": "The petrol stations of the map", "dir": f"/levels/{LEVEL_NAME}/", "filename": "facilities.sites.json",
        "name": "facilities.sites.json", "locations": {}, "parkingSpots": [], "zones": []}
    fac["gasStations"] = [s for s in fac.get("gasStations", [])
                          if not any(OLD_FUEL in a for p in s.get("pumps", []) for a in p)]
    sites["zones"] = [z for z in sites.get("zones", []) if z.get("name") != OLD_FUEL]
    old_id = max([z.get("oldId", 0) for z in sites.get("zones", [])] + [0])
    for key, title, st, F, rect in stations:
        node = f"distributore_{key}"
        pl = []
        for k, (p, u, z) in enumerate(st.pumps, 1):
            rot = [round(v, 6) for v in bng.rot_local_x_to(math.atan2(u[1], u[0]))]
            area, icon = f"{node}_pump_area_{k}", f"{node}_pump_icon_{k}"
            objs.append({"name": icon, "class": "BeamNGPointOfInterest", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z) + 1.75, 3)],
                         "rotationMatrix": rot, "scale": [0.1, 0.1, 0.1]})
            objs.append({"name": area, "class": "BeamNGGameplayArea", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z), 3)],
                         "rotationMatrix": rot, "scale": fs.PUMP_AREA})
            pl.append([area, icon])
        fac.setdefault("gasStations", []).append({"name": title + " Caslano", "description": "Benzina, diesel",
                                                  "preview": "fuel.jpg", "energyTypes": ["gasoline", "diesel", "unknown"],
                                                  "pumps": pl})
        old_id += 1
        Z = float(np.median([z for _, _, z in st.pumps]))
        sites.setdefault("zones", []).append({
            "name": node, "oldId": old_id, "color": [1, 1, 1],
            "customFields": {"values": {}, "names": {}, "tags": {}, "types": {}},
            "bot": {"active": False, "normal": [0, 0, -1], "pos": [0, 0, -10]},
            "top": {"active": False, "normal": [0, 0, 1], "pos": [0, 0, 10]},
            "vertices": [[round(float(x), 3), round(float(y), 3), round(Z, 3)] for x, y, _ in
                         (F.W(a, b, 0) for a, b in rect)]})
    new_files[fac_p] = json.dumps(fac, indent=1).encode("utf-8")
    new_files[sites_p] = json.dumps(sites, indent=1).encode("utf-8")
    if f"{lv}/facilities/fuel.jpg" not in zi.NameToInfo:
        b = io.BytesIO()
        Image.new("RGB", (256, 256), (240, 200, 0)).save(b, "JPEG")
        new_files[f"{lv}/facilities/fuel.jpg"] = b.getvalue()
    return objs


def caslano_giro2_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    if f"{lv}/{rel}/{GROUP}.materials.json" in zi.NameToInfo:
        print("caslano_giro2: the level has the shapes already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    centres = [F.W(8, 0, 0)[:2] for _, F, _, _ in SITES] + [np.mean(S['rect'], 0) for S in SCHOOL.values()]
    for f in zi.namelist():
        if not f.endswith("items.level.json"):
            continue
        fuel = "/MissionGroup/props/fuel/" in f
        if not fuel and not any(f"/MissionGroup/{g}/" in f for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            if fuel:                                  # fuel_stations' station here: every object of it goes
                if (o.get("name") or "").startswith(OLD_FUEL) or OLD_FUEL[5:] in o.get("shapeName", ""):
                    drop.setdefault(f, set()).add(o.get("persistentId"))
                    sn = o.get("shapeName", "").lstrip("/")
                    if sn in zi.NameToInfo:
                        gone.add(sn)
                continue
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            s = zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 60).any() for c in centres):
                continue
            dressing = any(f"/MissionGroup/buildings/{k}/" in f for k in ("relief", "details", "extras"))
            rule = (lambda c, dr_=dressing: cut_rule(c) | (school_cut_dressing(c) if dr_ else school_cut_walls(c)))
            s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("caslano_giro2: old pieces removed %s, shapes dropped %s" % (stats["removed"], stats["objects_dropped"]), flush=True)
    files, A, means = textures()
    ground = dm.Ground(root, lv)
    built, items = [], []
    tmpd = tempfile.mkdtemp(prefix="cg2_")
    for key, F, fn, title in SITES:
        st = dm.Station(F, ground, A, means, key)
        g = fn(st)
        stats[key] = {"ground": round(g, 2), "pumps": len(st.pumps)}
        origin = np.array([*F.W(0 if F is DPYL else 8, 0, 0)[:2], round(g, 1)])
        for mesh, kind, col in ((st.m, "", True), (st.d, "_decor", False)):
            name = f"cg2_{key}{kind}"
            mb = renamed(mesh).builder(origin)
            stats[key]["triangles" + kind] = mb.triangle_count()
            if not mb.triangle_count():
                continue
            p = os.path.join(tmpd, name + ".dae")
            mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}.dae"
            new_files[sp] = open(p, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
        if st.pumps:
            built.append((key, title, st, F, RECTS[key]))
    items += refuel(zi, lv, built, new_files)
    for fn_, im in files.items():
        p = os.path.join(tmpd, fn_)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn_}"] = open(p, "rb").read()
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
    print("caslano_giro2: %s, written in %.0f s" % ({k: v for k, v in stats.items() if k in dict.fromkeys(
        s[0] for s in SITES)}, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    caslano_giro2_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
