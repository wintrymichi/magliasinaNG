"""The LAC of Lugano (Lugano Arte e Cultura, 2015) and the former Grand Hotel Palace beside it, by hand from free photos
(2026-12-23, michi: "cerca un po' di foto libere a lugano").

Photos (draft release foto-lugano, never in git): Wikimedia Commons "LAC Lugano 2017-05-29 13.00.55 / 13.01.55",
"LAC-Lugano", "LAC Lugano Art e Cultura"; Mapillary 2019-2024 from the square, the roundabout and the lake road.

The survey's volumes were plastered houses with rows of windows. From the photos: the wing that hangs over the square is a
closed box of green stone, pointed towards the lake, its white underside about 5 m over the ground, on a block of red
brick; a strip of louvres near the point, a ribbon of glass at the lower edge of the end wall. Behind it the glass
front of the entrance hall, and the green body of the theatre. The hotel keeps its white front of 1903: five floors,
arched windows at the top, iron balconies, beige strips at the corners. Names are parodies.
"""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
import bng
import case_kit as kit
import facciate as fc
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, Front, PLASTER, STONE, RUST, arch, rect

GREEN = "mp_kit_ardesia"
CGREEN, WHITE, BRICK, STEEL = (255, 255, 255), (232, 232, 228), (182, 78, 56), (96, 108, 108)
IVORY, BEIGE = (238, 232, 220), (212, 196, 170)
WING = [(6136.97, 923.95), (6189.24, 935.62), (6174.02, 945.53), (6135.36, 936.9)]
UNDER, TOP = 277.4, 292.8


class Ala:
    """The hanging wing: the survey's walls go, a closed box on a brick block stands there."""
    F = Frame(WING[1], WING[0])                              # u from the point to the theatre, v out to the south
    ZLO, ZHI = 269.0, 296.0

    def outline(self):
        c = Polygon([tuple(np.ravel(self.F.uv(np.array([x, y, 0.0])))) for x, y in WING])
        return c.buffer(0.35, join_style="mitre")

    def prop_outline(self):
        return self.outline().buffer(1.6)

    def build(self, A, g):
        m, d = self.m, self.d
        uv = lambda P, F: [tuple(np.ravel(F.uv(np.array([x, y, 0.0])))) for x, y in P]
        m.F = d.F = self.F
        P = uv(WING, self.F)
        m.poly_flat("mp_kit_gravel", P, TOP - 0.25, True, (170, 170, 166), 2.0)
        m.poly_flat("mp_kit_stone", P, UNDER, False, WHITE, 2.0)
        faces = (("sud", WING[1], WING[0]), ("punta", WING[2], WING[1]), ("nord", WING[3], WING[2]))
        for name, a, b in faces:
            F = Frame(a, b)
            m.F = d.F = F
            f = Front(m, d, A, float(np.hypot(b[0] - a[0], b[1] - a[1])), UNDER, TOP)
            L = f.L
            holes = {"sud": [(box(1.6, 288.9, 13.4, 291.2), "lamelle")],
                     "punta": [(box(0.5, 278.6, L - 0.5, 281.2), "nastro")],
                     "nord": [(rect(u, 289.6, 0.9, 0.55), "f_blu") for u in (L - 5.0, L - 6.6, L - 18, L - 19.6)]}[name]
            f.wall(UNDER, TOP, CGREEN, GREEN, holes)
            d.box("mp_kit_metal", 0, L, 0, DEPTH + 0.06, TOP - 0.12, TOP + 0.05, STEEL, 2.0)
            d.box("mp_kit_stone", 0, L, 0, DEPTH + 0.02, UNDER - 0.12, UNDER + 0.1, WHITE, 2.0)
            if name == "sud":
                f.sign("insegna", 7.4, UNDER + 0.8, 11.0, 1.15, DEPTH + 0.02)
            if name == "nord":
                f.sign("insegna", L - 9.5, UNDER + 1.2, 11.0, 1.15, DEPTH + 0.02)
        m.F = d.F = self.F
        foot = min(g(*p) for p in WING) - 0.5
        block = [(13.0, -3.0), (22.5, -3.0), (22.5, -8.2), (13.0, -8.2)]
        m.prism("mp_kit_mattoni", block, foot, UNDER, (255, 255, 255), 2.0, top=False)
        back = [(38.0, -1.5), (P[0][0] + 0.2, -1.5), (P[3][0] + 0.2, P[3][1] + 1.0), (38.0, -11.0)]
        m.prism("mp_kit_metal", back, foot, UNDER, (52, 62, 62), 2.0, top=False)
        for u in np.arange(39.2, 52.5, 2.4):
            d.picture("mp_kit_atlas", u, -1.5, foot + 0.6, 2.2, UNDER - foot - 0.8, "+v", A, "vetrata", off=0.03)
        d.box("mp_kit_stone", 0.5, 46.0, 4.6, 4.9, foot, 273.4, (206, 206, 202), 2.0)     # the low wall along the road


def theatre(windows):
    """A front of green stone; windows: [(share from the left, height over the ground, w, h)]."""
    def draw(f):
        holes = [(rect(f.x(s), 271.4 + z, w, h), "nastro") for s, z, w, h in windows]
        f.wall(f.z0, f.z1, CGREEN, GREEN, holes)
        f.d.box("mp_kit_metal", 0, f.L, 0, DEPTH + 0.08, f.z1 - 0.15, f.z1 + 0.05, STEEL, 2.0)
    return draw


def hall(f):
    """The glass front of the entrance hall: steel mullions, five rows, a roof edge."""
    n = max(2, int(round(f.L / 2.6)))
    w = f.L / n
    rows = np.linspace(271.2, f.z1 - 1.1, 6)
    holes = [(box(i * w + 0.07, a + 0.07, (i + 1) * w - 0.07, b - 0.07), "vetrata") for i in range(n) for a, b in zip(rows[:-1], rows[1:])]
    f.wall(f.z0, f.z1, STEEL, "mp_kit_metal", holes)
    for i in range(0, n + 1, 2):
        u = min(max(i * w, 0.1), f.L - 0.1)
        f.d.box("mp_kit_metal", u - 0.09, u + 0.09, DEPTH, DEPTH + 0.35, 271.0, f.z1 - 1.0, STEEL, 2.0)
    f.d.box("mp_kit_metal", 0, f.L, 0, DEPTH + 1.3, f.z1 - 0.9, f.z1 - 0.5, (120, 134, 134), 2.0)


def palace(n, porch=()):
    """The white hotel: n axes, a projecting beige strip every four, balconies on the strips."""
    def draw(f):
        L, G, T = f.L, 271.6, f.z1
        us = [L * (i + 0.5) / n for i in range(n)]
        w = L / n
        z = [G + v for v in (0.0, 5.3, 9.9, 14.3, 18.6)]
        low = [(arch(u, G, 2.0, 3.7), "f_blu") if i in porch else (rect(u, G + 0.25, 1.35, 3.0), "f_blu") for i, u in enumerate(us)]
        f.wall(f.z0, z[1] - 0.7, IVORY, RUST, low)
        f.cornice(z[1] - 0.7, 0.45, 0.35, IVORY)
        up = [(rect(u, z[1] + 0.35, 1.25, 2.3), "f_blu") for u in us] + [(rect(u, z[2], 1.25, 2.4), "f_blu") for u in us] \
            + [(rect(u, z[3], 1.25, 2.3), "f_blu") for u in us] + [(arch(u, z[4], 1.35, 2.7), "f_blu") for u in us]
        f.wall(z[1] - 0.25, T, IVORY, PLASTER, up)
        for i, (h, _) in enumerate(up):
            f.surround(h, (230, 222, 206), 0.2, 0.08, hat=("flat", "tri", "flat", None)[i // n])
        for i in range(0, n + 1, 4):
            x = min(max(w * i, 0.45), L - 0.45)
            f.relief(box(x - 0.42, z[1] - 0.2, x + 0.42, T - 1.0), DEPTH, DEPTH + 0.1, BEIGE)
        for i, u in enumerate(us):
            if i % 4 in (1, 2):
                f.iron_balcony(u, z[4] - 0.05, w + 0.02, 0.7, slab=(226, 218, 204))
            if i % 4 == 0:
                f.iron_balcony(u, z[3] - 0.05, 2.0, 0.7, slab=(226, 218, 204))
                f.iron_balcony(u, z[2] - 0.05, 2.0, 0.7, slab=(226, 218, 204))
            if i % 8 == 5:
                f.balustrade(u - 1.2, u + 1.2, z[1] + 0.2, 0.9, DEPTH + 0.7, (226, 218, 204))
                f.d.box(STONE, u - 1.3, u + 1.3, DEPTH, DEPTH + 0.8, z[1] - 0.05, z[1] + 0.2, (226, 218, 204), 2.0)
        f.band(z[4] - 0.5, 0.25, 0.1, BEIGE)
        f.cornice(T - 0.95, 0.95, 1.0, (232, 226, 212), dentil=0.62)
    return draw


def attic(f):
    """The set back storey of glass on the hotel's roof."""
    n = int(f.L / 2.4)
    w = f.L / n
    f.wall(f.z0, f.z1, (60, 66, 68), "mp_kit_metal", [(box(i * w + 0.06, f.z0 + 0.2, (i + 1) * w - 0.06, f.z1 - 0.35), "nastro") for i in range(n)])
    f.d.box("mp_kit_metal", 0, f.L, 0, DEPTH + 0.6, f.z1 - 0.25, f.z1 - 0.05, (70, 74, 76), 2.0)


B = fc.building
SLITS = [(0.2, 9, 3.4, 1.3), (0.55, 5, 1.6, 2.4), (0.75, 13, 4.2, 1.2)]
PARTS = (
    Ala,
    B("LacSud", (6138.19, 924.23), (6106.23, 917.1), 269.6, 298.6, theatre([(0.24, 22.4, 12.0, 3.0), (0.72, 22.4, 14.0, 3.0), (0.3, 2.2, 6.0, 2.6)])),
    B("LacAtrioSotto", (6135.3, 936.9), (6138.19, 924.23), 294.0, 298.6, theatre([])),
    B("LacAtrio", (6128.35, 968.3), (6135.36, 936.9), 269.6, 298.5, hall, balconies=True),
    B("LacOvest1", (6106.23, 917.1), (6101.32, 939.11), 270.4, 298.6, theatre(SLITS)),
    B("LacOvest2", (6102.75, 939.43), (6097.94, 961.01), 270.4, 298.6, theatre(SLITS[:1])),
    B("LacOvest3", (6100.01, 961.47), (6091.29, 1000.54), 270.4, 298.6, theatre(SLITS)),
    B("LacNord", (6087.2, 1031.52), (6115.28, 1037.79), 270.4, 298.6, theatre(SLITS[1:])),
    B("PalaceLago", (6200.59, 1030.75), (6200.28, 984.31), 269.6, 295.4, palace(12, porch=(5, 6)), balconies=True),
    B("PalacePiazza", (6200.28, 984.31), (6131.38, 968.3), 269.6, 295.4, palace(20, porch=(13, 14, 15)), balconies=True),
    B("PalaceAttico1", (6194.18, 987.65), (6130.34, 972.81), 295.5, 298.7, attic),
    B("PalaceAttico2", (6191.47, 1025.29), (6194.18, 987.65), 295.5, 298.7, attic),
)


def slate(rng):
    """3 m of green stone: slabs of different lengths in courses of 0.375 m, blue-green to olive."""
    n = 768
    im = np.zeros((n, n, 3))
    for r in range(8):
        x = int(rng.integers(0, 200))
        end = x + n
        while x < end:
            w = int(rng.choice([128, 192, 224, 288]))
            w = min(w, end - x)
            c = np.array([116, 134, 122]) + rng.normal(0, 6) + rng.normal(0, 3.5, 3) + (np.array([16, 8, -6]) if rng.random() < 0.18 else 0)
            for k in range(x, x + w):
                im[r * 96:(r + 1) * 96, k % n] = c * (0.72 if k - x < 2 else 1.0)
            x += w
        im[r * 96:r * 96 + 2] *= 0.72
    co = np.asarray(Image.fromarray((rng.random((48, 48)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float) - 128
    return Image.fromarray(np.clip(im + (co * 0.1 + rng.normal(0, 4, (n, n)))[..., None], 0, 255).astype(np.uint8))


def bricks(rng):
    """2 m of red brick in thin courses."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n]
    row = yy // 16
    x = (xx + (row % 2) * 32) % 64
    tone = rng.normal(0, 9, (32, 8))[row, ((xx + (row % 2) * 32) // 64) % 8]
    im = np.array(BRICK, float) + tone[..., None] + rng.normal(0, 5, (n, n, 1))
    im = np.where(((yy % 16 < 2) | (x < 2))[..., None], im * 0.74, im)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def pictures(A, rng):
    A.put("f_blu", fc.window(125, 250, rng, frame=(70, 84, 88), bars=2, sky=88, curtain=False))
    A.put("ferro", fc.ironwork())
    A.put("vetrata", kit.curtain_cell(220, 420, rng, frame=(92, 104, 104), mull=1, base=(44, 74, 76), sky=52))
    A.put("nastro", kit.curtain_cell(600, 200, rng, frame=(96, 108, 108), mull=4, base=(56, 108, 116), sky=56))
    im = kit.glass(600, 120, rng, base=(44, 78, 80), sky=30).convert("RGBA")
    d = ImageDraw.Draw(im)
    for y in range(0, 120, 17):
        d.rectangle([0, y, 600, y + 10], fill=(206, 208, 202))
        d.rectangle([0, y + 9, 600, y + 11], fill=(120, 126, 122))
    for x in range(0, 601, 150):
        d.rectangle([x - 4, 0, x + 4, 120], fill=(70, 82, 82))
    A.put("lamelle", im)
    A.put("insegna", kit.letters("LAK Lugana Arte e Coltura", 1000, 105, (0, 0, 0, 0), (244, 246, 244, 255), kit.INTER_B, 72))


def textures():
    rng = np.random.default_rng(2015)
    A = kit.dr.Atlas(2048)
    pictures(A, rng)
    f = fc.files(rng)
    f.pop("fiori")
    return {**f, "ardesia": slate(rng), "mattoni": bricks(rng)}, A


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return [m for m in fc.materials(group, rel) if not m["name"].endswith("_fiori")] + [
        bng.material(f"mp_{group}_{k}", color_map=t + k + ".png", roughness=r, vert_color=True, ground_type="ASPHALT")
        for k, r in (("ardesia", 0.7), ("mattoni", 0.9))]


def lac_step(root, report=None):
    return kit.run_step("lugano_lac", PARTS, textures, root, report, origin_z=271.0, near=60.0, mats=materials)
