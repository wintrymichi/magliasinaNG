"""The Palazzo Civico of Bellinzona on Piazza Nosetto (1926, in the manner of the Renaissance) by hand from free photos (2026-12-26).

Photos (draft release foto-bellinzona-centro, never in git; docs/bellinzona_foto.md): Wikimedia Commons 121339595 and
112621288, Mapillary 2020-2021. Nothing of them is a texture.

From the photos: grey rubble with light stone round every opening; an arcade of round arches on columns along the square and
the street, two-light windows under a round arch, arched windows under dark eaves of wood; the tower on the corner: a granite
foot with the wall fountain in an arched recess, a slit, the clock, a row of little arches on corbels, the open belfry on columns and a wide
dark roof. Before it a tree in a round granite tub.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import facciate as fc
from bellinzona_piazza import Porfido, arcade, setts
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import METAL, Extra, atlas, eaves, stone_balcony, wrap

RUBBLE = "mp_kit_pietrame"
ROUGH, LIGHT, FOOT, WOOD = (216, 212, 204), (228, 222, 208), (190, 188, 182), (62, 52, 46)
TW = [(11440.35, 22371.35), (11445.75, 22368.85), (11443.25, 22363.4), (11437.85, 22365.95)]     # the tower, clockwise


def ring(f, h, w, out=0.07, col=LIGHT, foot=False):
    f.relief(fc.around(h, w, foot), DEPTH - 0.01, DEPTH + out, col)


def palace(f, n, G, first, balcony=()):
    """n arches below, on each axis a window of the main floor (`first`: "bifora" or "arco") and an arched one over it."""
    T, d, p = f.z1, f.d, f.L / n
    r = (p - 0.55) / 2
    zs = G + 2.55
    z1 = zs + r + 0.75
    us = [p * (i + 0.5) for i in range(n)]
    H = T - 0.35 - z1
    z2 = z1 + H * 0.54
    big = [arch(u, z1 + 0.45, 1.75 if first == "bifora" else 1.15, H * 0.37 if first == "bifora" else H * 0.36) for u in us]
    top = [arch(u, z2 + 0.42, 1.2, H * 0.33) for u in us]
    low = [arch(u, G + 0.02, 2 * r, 2.53 + r, 11) for u in us]
    f.wall(f.z0, T, ROUGH, RUBBLE, [*[(h, "portico") for h in low], *[(h, first) for h in big], *[(h, "f_scura") for h in top]], tile=bk.ASHLAR_TILE)
    for i, u in enumerate(us):
        ring(f, low[i].intersection(box(0, zs, f.L, 999)), 0.3, 0.06)
        ring(f, big[i], 0.26, 0.09)
        ring(f, top[i], 0.24, 0.06)
        d.box(STONE, u - 1.0, u + 1.0, DEPTH, DEPTH + 0.16, z1 + 0.3, z1 + 0.45, LIGHT, 2.0, skip=("-v",))
        if first == "bifora":
            zt = big[i].bounds[1]
            bk.lathe(d, STONE, u, 0.2, [(0.1, zt), (0.07, zt + 0.12), (0.06, zt + H * 0.24), (0.11, zt + H * 0.27)], LIGHT, 6)
        if i in balcony:
            stone_balcony(f, u, z1 + 0.42, min(3.3, p), LIGHT, out=1.0)
    f.band(z2, 0.2, 0.08, LIGHT, 0, f.L)
    for i in range(n + 1):                                   # the columns; a pier at either end
        u = min(max(p * i, 0.28), f.L - 0.28)
        if i in (0, n):
            d.box(STONE, u - 0.28, u + 0.28, DEPTH, DEPTH + 0.07, G - 1, zs, LIGHT, 2.0, skip=("-v",))
        else:
            bk.lathe(d, STONE, u, DEPTH - 0.02, [(0.38, G - 0.6), (0.38, G + 0.16), (0.27, G + 0.3), (0.235, zs - 0.45), (0.27, zs - 0.4), (0.25, zs - 0.34), (0.38, zs - 0.12)],
                     LIGHT, 10)
        d.box(STONE, u - 0.4, u + 0.4, 0.05, DEPTH + 0.14, zs - 0.12, zs + 0.03, LIGHT, 2.0, skip=("-v",))
    eaves(f, T, 1.25, 0.18, WOOD, WOOD)


def nord(f):
    palace(f, 6, 229.7, "bifora", balcony=(3,))


def est(f):
    palace(f, 8, 229.32, "arco", balcony=(0,))


def tower(street, G=229.5):
    """One side of the tower; street: the full height, with the foot of granite."""
    def draw(f):
        d, c, L, T = f.d, f.L / 2, f.L, f.z1
        zc, zb = 255.2, 258.6                                # the row of arches; the foot of the belfry
        holes = [(box(0.75, zb + 0.45, L - 0.75, T - 0.45), "scura")]
        if street:
            holes.append((arch(c, 244.6, 0.55, 1.5), "f_scura"))
        f.wall(f.z0 if street else 242.0, T, ROUGH, RUBBLE, holes, tile=bk.ASHLAR_TILE)
        if street:
            ring(f, holes[1][0], 0.24, 0.05)
            f.relief(rect(c, 242.2, 0.6, 0.6), DEPTH, DEPTH + 0.05, LIGHT)
            foot = box(-0.06, f.z0, L + 0.06, G + 3.7)
            n = arch(c, G + 0.9, 2.5, 3.5, 11)
            f.relief(foot.difference(n), DEPTH, DEPTH + 0.16, FOOT, bk.ASHLAR, f.m, bk.ASHLAR_TILE)
            ring(f, n.intersection(box(-9, G + 2.9, 99, 999)), 0.42, 0.24)
            f.cornice(G + 3.45, 0.3, 0.12, LIGHT, 0, c - 1.7, v=DEPTH + 0.16)
            f.cornice(G + 3.45, 0.3, 0.12, LIGHT, c + 1.7, L, v=DEPTH + 0.16)
            f.relief(rect(c, G + 1.3, 1.2, 1.5), DEPTH, DEPTH + 0.08, LIGHT)
            d.blob(STONE, d.F.W(c, DEPTH + 0.12, G + 2.0), (0.2, 0.16, 0.22), (150, 146, 138), np.random.default_rng(2), k=7)
            basin(f, c, G)
        else:
            f.z0 = 242.0
        # the clock
        if street:
            f.relief(shapely.Point(c, 252.6).buffer(1.12, quad_segs=7).difference(shapely.Point(c, 252.6).buffer(0.95, quad_segs=7)), DEPTH, DEPTH + 0.1, (150, 60, 50))
            d.picture("mp_kit_cut", c, DEPTH, 252.6 - 0.98, 1.96, 1.96, "+v", f.A, "orologio", off=0.05)
        # five little arches on corbels carry the top, 35 cm further out
        out, m = 0.36, 5
        w = (L + 2 * out) / m
        arches = [arch(-out + w * (i + 0.5), zc - 0.1, w - 0.42, 1.35, 7) for i in range(m)]
        body = box(-out, zc + 0.35, L + out, zb).difference(shapely.unary_union(arches))
        f.relief(body, DEPTH - 0.02, DEPTH + out, ROUGH, RUBBLE, f.m, bk.ASHLAR_TILE)
        for i in range(m + 1):
            u = min(max(-out + w * i, -out + 0.12), L + out - 0.12)
            for k, (a, b) in enumerate(((0.0, 0.35), (-0.3, 0.0), (-0.6, -0.3))):
                d.box(STONE, u - 0.15, u + 0.15, DEPTH, DEPTH + out * (1 - 0.3 * k), zc + a, zc + b, LIGHT, 2.0, skip=("-v",))
        f.band(zb, 0.24, out + 0.14, LIGHT)
        # the belfry: corner piers, two columns
        for u in (0.3, L - 0.3):
            f.relief(box(u - 0.62, zb + 0.24, u + 0.62, T), DEPTH, DEPTH + out * 0.8, ROUGH, RUBBLE, f.m, bk.ASHLAR_TILE)
        for u in (c - 0.85, c + 0.85):
            bk.lathe(d, STONE, u, DEPTH + 0.05, [(0.26, zb + 0.24), (0.26, zb + 0.4), (0.18, zb + 0.5), (0.16, T - 0.85), (0.28, T - 0.6), (0.28, T - 0.4)], LIGHT, 8)
        d.box(METAL, -0.7, L + 0.7, 0.0, DEPTH + 0.75, T - 0.4, T - 0.08, WOOD, 2.0, skip=("-v",))
    return draw


def basin(f, c, G):
    """The basin of the wall fountain."""
    d, v = f.d, DEPTH + 0.16
    f.m.box(STONE, c - 1.05, c + 1.05, v, v + 0.62, G - 0.4, G + 0.75, FOOT, 2.0, skip=("-v",))
    d.box(STONE, c - 1.12, c + 1.12, v, v + 0.7, G + 0.75, G + 0.86, LIGHT, 2.0, skip=("-v",))
    d.box(METAL, c - 0.85, c + 0.85, v + 0.1, v + 0.52, G + 0.86, G + 0.875, (70, 92, 96), 2.0, skip=("-v", "-z"))
    d.tube(METAL, [d.F.W(c, DEPTH + 0.2, G + 1.7), d.F.W(c, DEPTH + 0.5, G + 1.62)], 0.025, (120, 96, 60), k=5)


FACADES = [
    fc.building("CivicoNord", (11421.25, 22378.75), (11440.25, 22370.45), 227.5, 245.95, nord, balconies=True),
    fc.building("CivicoEst", (11445.15, 22365.9), (11444.75, 22341.6), 227.5, 243.55, est, balconies=True),
    *wrap("Torre", [TW[3], *TW, TW[0], TW[1]], 227.5, 262.3, [None, tower(True), tower(True), tower(False), tower(False), None])]


class Vasca(Extra):
    """The round granite tub of the tree, a bench all round."""
    AT = (11440.2, 22378.6)
    F = Frame(AT, (AT[0] + 1, AT[1]))

    def build(self, A, g):
        z = g(*self.AT)
        a = np.linspace(0, 2 * math.pi, 17)[:-1]
        P = np.c_[np.cos(a), np.sin(a)]
        self.m.prism(STONE, P * 1.75, z - 0.4, z + 0.5, FOOT, 2.0, top=True)
        self.m.prism("mp_kit_gravel", P * 1.4, z + 0.45, z + 0.52, (110, 88, 66), 2.0)


class Granito(Porfido):
    """The grey setts of Piazza Nosetto and of the street beside the palace."""
    F = Frame((11440.0, 22390.0), (11441.0, 22390.0))
    POLY = Polygon([(11400, 22372), (11425, 22376), (11440, 22371), (11445, 22367), (11444.6, 22340), (11456, 22340), (11460, 22385), (11470, 22403), (11461, 22412),
                    (11440, 22400), (11400, 22396)])


BUILDINGS = [*FACADES, Vasca, Granito]


# ------------------------------------------------------------------ pictures
def bifora(w, h, rng):
    """Two narrow arched lights under a carved lunette."""
    im = Image.new("RGBA", (w, h), (214, 208, 194, 255))
    d = ImageDraw.Draw(im)
    g = fc.window(w // 2 - 16, int(h * 0.62), rng, frame=(70, 56, 46), bars=2, curtain=False, sky=60).convert("RGBA")
    m = Image.new("L", g.size, 0)
    q = ImageDraw.Draw(m)
    r = g.size[0]
    q.pieslice([0, 0, r - 1, r - 1], 180, 360, fill=255)
    q.rectangle([0, r // 2, r, g.size[1]], fill=255)
    for x in (8, w // 2 + 8):
        im.paste(g, (x, h - g.size[1]), m)
    c, y = w // 2, int(h * 0.2)
    d.ellipse([c - 24, y - 24, c + 24, y + 24], outline=(156, 148, 132, 255), width=6)
    for k in range(6):
        a = k * math.pi / 3
        d.line([(c, y), (c + 22 * math.cos(a), y + 22 * math.sin(a))], fill=(156, 148, 132, 255), width=4)
    return im


def clock(n=300):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([2, 2, n - 3, n - 3], fill=(158, 62, 50, 255))
    d.ellipse([34, 34, n - 35, n - 35], fill=(150, 146, 138, 255))
    for i in range(12):
        a = i * math.pi / 6
        d.line([(c + (c - 8) * math.cos(a), c + (c - 8) * math.sin(a)), (c + (c - 30) * math.cos(a), c + (c - 30) * math.sin(a))], fill=(236, 226, 204, 255), width=10)
    for a, r, w in ((math.radians(-62), 104, 9), (math.radians(28), 74, 12)):
        d.line([(c - 20 * math.cos(a), c - 20 * math.sin(a)), (c + r * math.cos(a), c + r * math.sin(a))], fill=(226, 190, 92, 255), width=w)
    d.ellipse([c - 9, c - 9, c + 9, c + 9], fill=(226, 190, 92, 255))
    return im


def cells(A, rng):
    A.put("f_scura", fc.window(120, 230, rng, frame=(66, 54, 46), bars=2, curtain=False, sky=60))
    A.put("arco", fc.window(120, 230, rng, frame=(66, 54, 46), bars=3, sky=60))
    A.put("bifora", bifora(200, 330, rng))
    A.put("portico", arcade(300, 400, rng))
    A.put("orologio", clock())
    A.put("scura", Image.new("RGBA", (120, 200), (30, 28, 28, 255)))
    A.put("ferro", fc.ironwork())


def textures():
    rng = np.random.default_rng(1926)
    return {**bk.files(rng), "pietrame": bk.ashlar(rng, courses=20, blocks=13, shade=(150, 214), joint=0.6),
            "porfido": setts(rng, tone=(150, 148, 144))}, atlas(rng, cells)


def materials(group, rel):
    return bk.materials(group, rel) + [bng.material(f"mp_{group}_pietrame", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_pietrame.png", roughness=0.9,
                                                    vert_color=True, ground_type="ASPHALT"),
                                      bng.material(f"mp_{group}_porfido", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_porfido.png", roughness=0.8,
                                                   vert_color=True, ground_type="COBBLESTONE")]


def nosetto_step(root, report=None):
    if not bk.has(root, "bellinzona_nosetto"):
        x, y = Vasca.AT
        Granito.parts = bk.take_ground(root, Granito.POLY, Granito.TAKES)
        bk.clear_plants(root, [shapely.Point(x, y).buffer(4.0)])
        bk.plant(root, [(x, y, 0.4)], "tree_beech_small_b", 1.0)
    return bk.step("bellinzona_nosetto", BUILDINGS, textures, root, report, mats=materials)
