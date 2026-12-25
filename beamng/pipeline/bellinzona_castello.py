"""The finish of Castelgrande at Bellinzona (2026-12-26). The walls, towers and battlements of the survey stand in stone since luoghi.py;
what still made a hotel of it goes here: the south and the west wing (the museum) had rows of house windows with shutters, flower
boxes, shop windows and sunshades. From the photo 161082956 on Wikimedia Commons (docs/bellinzona_foto.md): bare walls of pale lime
plaster with few small windows, set deep, each row with its own size; and the two towers have under the flat roof a row of square
openings and here and there a slit, no cross on top.
"""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image
import bng
import bellinzona_kit as bk
import facciate as fc
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect
from lugano_riva import Extra, atlas, text, wrap

LIME = "mp_kit_calce"
PALE, EDGE = (226, 221, 208), (190, 184, 172)
S, M, B, D = (0.8, 1.25), (1.05, 1.45), (1.55, 1.8), (0.35, 0.5)      # the windows: small, middling, broad, a hole


def bare(windows, doors=(), sign=False):
    """A wall of old lime plaster. windows: (share from the viewer's left, m from the eaves down to the sill, (w, h)[, arched]);
    doors: (share, foot z, w, h, cell)."""
    def draw(f):
        T, rng = f.z1, np.random.default_rng(int(f.L * 10))
        holes = [((arch if len(w) > 3 else rect)(f.x(w[0]), T - w[1], *w[2]), "f_museo") for w in windows]
        holes += [((arch if c == "portale" else rect)(f.x(s), z, w, h), c) for s, z, w, h, c in doors]
        f.wall(f.z0, T, PALE, LIME, holes, tile=6.0)
        for h, _ in holes:                                   # the worn stone sill, no frame
            a, b, c, _ = h.bounds
            f.d.box(STONE, a - 0.08, c + 0.08, DEPTH, DEPTH + 0.05, b - 0.1, b, EDGE, 2.0, skip=("-v",))
        used = shapely.unary_union([h for h, _ in holes]).buffer(0.5) if holes else Polygon()
        for _ in range(int(f.L * 0.7)):                      # holes left by the scaffolds
            u, z = rng.uniform(0.5, f.L - 0.5), T - rng.uniform(1.0, 11.0)
            if not used.contains(shapely.Point(u, z)):
                f.d.picture("mp_kit_atlas", u, DEPTH, z, 0.13, 0.17, "+v", f.A, "buio", off=0.015)
        if sign:
            f.sign("s_rist", f.x(sign[0]), sign[1], 2.4, 0.34, DEPTH, "mp_kit_cut")
    return draw


def rows(n, *levels, skip=(), a=0.0, b=1.0):
    """n axes over the share a..b, at each level (metres under the eaves, size); skip: (axis, level) that are blind."""
    return [(a + (b - a) * (i + 0.5) / n, z, s) for k, (z, s) in enumerate(levels) for i in range(n) if (i, k) not in skip]


G = 276.75               # m: the court
EST = bare(rows(2, (2.0, S), (5.8, M), (9.6, B), a=0.05, b=0.95))
SUD = bare([(0.82, 2.2, S), (0.5, 2.4, S), (0.17, 2.6, S), (0.52, 5.6, (0.8, 0.95)), (0.2, 6.0, (0.7, 1.5)), (0.4, 9.7, B), (0.12, 9.9, B), (0.66, 8.9, D)])
SUDOVEST = bare(rows(5, (3.0, S), (6.6, (0.7, 1.3)), (9.8, (0.7, 1.2)), skip=((3, 0), (0, 1), (2, 1), (4, 2), (1, 2))))
ANGOLO = bare([(0.72, 3.2, (0.5, 1.4)), (0.75, 7.6, (1.1, 2.2), 1), (0.75, 12.0, (1.1, 2.4), 1), (0.3, 5.6, (0.7, 1.2)), (0.25, 10.0, (0.7, 1.2))])
OVEST = bare(rows(9, (3.2, S), (6.9, (0.8, 1.3)), skip=((1, 0), (4, 1), (6, 0), (7, 1), (2, 1))))
CORTE_O = bare(rows(9, (2.3, S), (5.7, M), skip=((2, 0), (5, 1), (7, 0))),
               [(0.1, G, 1.5, 2.5, "portale"), (0.24, G + 0.1, 2.6, 2.6, "vetrata"), (0.34, G + 0.1, 2.6, 2.6, "vetrata"), (0.44, G + 0.1, 2.6, 2.6, "vetrata"),
                (0.62, G, 1.5, 2.5, "portale"), (0.84, G + 0.9, 1.3, 1.4, "f_museo")], sign=(0.34, G + 2.85))
CORTE_S1 = bare(rows(3, (2.3, S), (5.8, M), skip=((1, 0),)), [(0.75, G, 1.6, 2.6, "portale")])
CORTE_S2 = bare(rows(3, (2.3, S), (5.8, M), skip=((2, 1),)), [(0.3, G - 0.2, 2.2, 3.1, "portale")])
CORTE_S3 = bare(rows(3, (2.3, S), (5.8, M)), [(0.5, G - 0.4, 1.4, 2.4, "portale")])
CORTE_S4 = bare(rows(2, (2.3, S), (5.8, M), (9.0, S), skip=((1, 0),)))
TESTA = bare([(0.5, 2.0, S), (0.5, 5.6, M)])


def wing(name, pts, z0, z1, draws):
    out = wrap(name, pts, z0, z1, draws)
    for c in out:
        L = c().outline().bounds[2] - 0.2
        c.outline = lambda self, L=L: box(-0.1, -0.45, L + 0.1, 0.9)            # not the curtain walls that run up to the wing
        c.prop_outline = lambda self, L=L: box(-1.0, -0.5, L + 1.0, 9.0)       # but every shop front, sunshade and café table before it
        c.PROP_ZLO, c.PROP_ZHI = z0, z1
    return out


SOUTH = wing("AlaSud", [(11399.4, 22537.0), (11399.4, 22536.5), (11414.4, 22536.55), (11425.8, 22541.6), (11434.45, 22549.7), (11439.95, 22545.45), (11430.1, 22535.05),
                        (11416.4, 22530.6), (11399.6, 22530.2)], 262.0, 286.15, [None, CORTE_S2, CORTE_S3, CORTE_S4, TESTA, EST, SUD, SUDOVEST])
CORNER = wing("Angolo", [(11400.05, 22532.0), (11400.05, 22527.05), (11382.0, 22526.55), (11374.1, 22527.75)], 264.0, 290.1, [bare([]), ANGOLO, None])
WEST = wing("AlaOvest", [(11382.0, 22526.55), (11374.1, 22527.75), (11392.0, 22586.8), (11400.0, 22583.9), (11385.1, 22537.35), (11399.4, 22536.45)], 264.0, 286.4,
            [bare([(0.5, 5.0, S)]), OVEST, bare([(0.5, 2.6, S), (0.3, 6.2, M)]), CORTE_O, CORTE_S1])


def torre(name, square, top, cross):
    """The openings under the roof of a tower and its slits: pictures with a stone lintel on the walls as they are."""
    class Torre(Extra):
        F = Frame(square[0], square[1])
        ZLO, ZHI = cross, 1e6

        def outline(self):
            u, v = self.F.uv(np.c_[np.array(square), np.zeros(4)])
            return Polygon(np.c_[u, v]).buffer(0.4)

        def build(self, A, g):
            c = np.mean(square, 0)
            for k, (a, b) in enumerate(zip(square, square[1:] + square[:1])):
                F = Frame(a, b)
                if F.uv(np.array([[*c, 0.0]]))[1][0] > 0:
                    F = Frame(b, a)
                L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
                m = bk.kit.Mesh(F)
                n = 3 if L > 8 else 2
                spots = [(L * (i + 0.5) / n, top - 2.05, 1.05, 1.25) for i in range(n)]
                spots += [(L * (0.35 + 0.1 * k), top - 9.0, 0.45, 0.8), (L * (0.62 - 0.08 * k), top - 17.0, 0.5, 0.95)]
                for u, z, w, h in spots:
                    m.picture("mp_kit_atlas", u, 0.0, z, w, h, "+v", A, "buio", off=0.045)
                    m.box(STONE, u - w / 2 - 0.18, u + w / 2 + 0.18, 0.0, 0.1, z + h, z + h + 0.2, EDGE, 2.0, skip=("-v",))
                    m.box(STONE, u - w / 2 - 0.1, u + w / 2 + 0.1, 0.0, 0.12, z - 0.12, z, EDGE, 2.0, skip=("-v",))
                    for s in (-1, 1):
                        x = sorted((u + s * w / 2, u + s * (w / 2 + 0.12)))
                        m.box(STONE, *x, 0.0, 0.08, z, z + h, EDGE, 2.0, skip=("-v", "-z", "+z"))
                bk.merge(self.d, m)
    Torre.__name__ = name
    return Torre


TOWERS = [torre("TorreBianca", [(11435.56, 22614.18), (11441.85, 22613.88), (11441.62, 22607.47), (11435.2, 22607.96)], 307.2, 309.5),
          torre("TorreNera", [(11390.66, 22603.74), (11401.0, 22604.9), (11401.83, 22597.47), (11391.52, 22596.27)], 303.6, 306.95)]
FACADES = [*SOUTH, *CORNER, *WEST, *TOWERS]


# ------------------------------------------------------------------ pictures
def lime(rng, n=1024):
    """6 m of lime plaster worn down to its rubble: clouds, streaks of rain, stones that show."""
    up = lambda k, a, kx=None: np.asarray(Image.fromarray((rng.random((k, kx or k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) * a / 255 - a / 2
    s = 226 + up(6, 26) + up(24, 18) + up(90, 18) + up(4, 14, 128) + rng.normal(0, 4, (n, n))
    stone = up(40, 1.0) + up(150, 0.5)
    s = np.where(stone > 0.42, s - 26, s)
    return Image.fromarray(np.clip(np.stack([s, s - 3, s - 10], -1), 0, 255).astype(np.uint8))


def cells(A, rng):
    A.put("f_museo", fc.window(110, 150, rng, frame=(84, 76, 68), bars=1, curtain=False, sky=96))
    A.put("vetrata", bk.kit.curtain_cell(260, 260, rng, frame=(58, 56, 54), mull=3, base=(58, 66, 70), sky=50))
    A.put("portale", fc.panel_door(160, 260, (78, 58, 42)))
    A.put("buio", Image.new("RGBA", (64, 64), (26, 25, 26, 255)))
    text(A, "s_rist", "Ristorante Castelgrando", 460, 64, (58, 48, 40), 40, font=bk.kit.SERIF)


def textures():
    rng = np.random.default_rng(1486)
    return {**bk.files(rng), "calce": lime(rng)}, atlas(rng, cells)


def materials(group, rel):
    return bk.materials(group, rel) + [bng.material(f"mp_{group}_calce", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_calce.png", roughness=0.95,
                                                    vert_color=True, ground_type="ASPHALT")]


def castello_step(root, report=None):
    return bk.step("bellinzona_castello", FACADES, textures, root, report, origin_z=280.0, mats=materials)

