"""What the hand-made parts of the old centre of Mendrisio share (2026-12-26, step "mendrisio_centro"): pieces that take
everything of the level inside an outline away, paths laid again in river cobbles, palms and lamps, the painted lanterns
("trasparenti") that hang over the streets for the processions of Holy Week, the shop pictures and the names (all parodies).
"""
import json
import glob
import math
import os
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE
from locarno_case import CIOTTOLI, shared_cells
from locarno_sud import Ciottoli
from lugano_lago import _replace
from lugano_riva import METAL, Extra, eaves, floors

ORIGIN_Z = 360.0
WOOD = (92, 58, 38)
ROOF_EDGE = (120, 84, 66)


def away(name, F_, plan, z0=-1e6, z1=1e6):
    """Everything of the level's houses inside the frame polygon `plan` between z0 and z1 goes, roofs too."""
    P = np.array(plan.exterior.coords)

    class Away(bk.Reskin):
        F = F_
        poly = Polygon([F_.W(u, v, 0)[:2] for u, v in P])
        ZLO, ZHI = z0, z1

        @classmethod
        def takes(cls, c, mat):
            return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1]) & (c[:, 2] > z0) & (c[:, 2] < z1)

        def build(self, A, g):
            pass
    Away.__name__ = name
    return Away


def posa(name, mat=CIOTTOLI, col=(255, 255, 255), tile=4.0, lift=0.0):
    """The triangles in `parts` (bellinzona_kit.take_ground) laid again in the paving `mat`."""
    class Posa(Ciottoli):
        F = Frame((9550.0, -13290.0), (9551.0, -13290.0))
        TILE = tile
        parts = ()

        def build(self, A, g):
            for tri in self.parts:
                if len(tri):
                    self.put(mat, tri + np.array([0, 0, lift]), col)
    Posa.__name__ = name
    return Posa


def tinta(name, ring, col, fronts=()):
    """The other sides of a house whose fronts are new: the survey's walls inside the ring (world) in the new colour, their windows stay."""
    class Tinta(bk.Reskin):
        poly = Polygon(ring).buffer(0.7, join_style="mitre")
        F = Frame(tuple(ring[0]), tuple(ring[1]))
        MAT, TILE, DROP = kit.PLASTER, 2.0, ()

        @classmethod
        def takes(cls, c, mat):
            k = super().takes(c, mat)
            for f in fronts:
                k &= ~f.takes(c, mat)
            return k

        def colour(self, c):
            return np.tile(np.array(kit.tint(col, kit.PLASTER_MEAN), float), (len(c), 1))
    Tinta.__name__ = name
    return Tinta


def take_props(root, poly, groups=("cartelloni",)):
    """The street objects of these groups (MissionGroup/props/<group>) inside poly go."""
    zi, new, n = bng.LevelFiles(root), {}, 0
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/props/{k}/" in f for k in groups):
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if poly.distance(shapely.Point(pos[:2])) > 600.0:
                continue
            t, k, _ = kit.dr.rewrite_dae(zi.read(sn).decode("utf-8"), pos, lambda C, mat: shapely.contains_xy(poly, C[:, 0], C[:, 1]), by_mat=True)
            if k:
                new[sn], n = t.encode("utf-8"), n + k
    bk._rewrite(zi, new)
    print(f"mendrisio_centro: {n} triangles of street objects taken away", flush=True)
    return n


def clear_kinds(root, poly, prefixes):
    """The plants whose kind starts with one of the prefixes and whose foot stands in poly go."""
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        if not os.path.basename(f).startswith(tuple(prefixes)):
            continue
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in L]).reshape(-1, 2)
        bad = shapely.contains_xy(poly, P[:, 0], P[:, 1])
        if bad.any():
            _replace(f, "".join(ln + "\n" for ln, b in zip(L, bad) if not b))
            n += int(bad.sum())
    print(f"mendrisio_centro: {n} trees and props taken away", flush=True)
    return n


def globe_lamp(d, m, u, v, z, h=3.6):
    """The white street lamp with its cup of glass that stands on the hill of the church."""
    white = (232, 232, 228)
    m.tube(METAL, [m.F.W(u, v, z - 0.2), m.F.W(u, v, z + h - 0.5)], 0.055, white, k=6)
    bk.lathe(d, METAL, u, v, [(0.05, z + h - 0.55), (0.13, z + h - 0.45), (0.21, z + h - 0.05), (0.22, z + h), (0.0, z + h + 0.03)], (244, 243, 236), 9)


def casa(rows, axes, col, trim, low, high=4.0, shut=None, edge=ROOF_EDGE, over=0.65, base=(178, 176, 170), extra=None, under=None):
    """A house front: low(f, z) draws the ground floor up to z = G + high, over it the rows of windows and the eaves."""
    def draw(f):
        z = f.G + high
        low(f, z)
        floors(f, z, f.z1 - 0.12, axes, [r._replace(shut=r.shut or shut) for r in rows], col, trim)
        f.wall(f.z1 - 0.12, f.z1, col)
        if base:
            f.d.box(STONE, 0, f.L, DEPTH, DEPTH + 0.05, f.z0, f.g(f.L / 2, 0.6) + 0.45, base, 2.0, skip=("-v",))
        eaves(f, f.z1, over, 0.12, edge, under=under)
        if extra:
            extra(f, z)
    return draw


def shops(col, doors, mat=kit.PLASTER, trim=None, ring=None, signs=(), awns=()):
    """A ground floor: doors (share from the viewer's left, width, height, cell[, kind[, sill]]), kind rect / arch / segment;
    signs (cell, share, w, h, height over the ground); awns (share, w, out, colour, cell or None)."""
    from lugano_riva import opening

    def low(f, z):
        holes = []
        for s, w, h, cell, *r in doors:
            kind, sill = (r[0] if r else "rect"), (r[1] if len(r) > 1 else 0.0)
            holes.append((opening(kind, f.x(s), f.G + sill, w, h), cell))
        f.wall(f.z0, z, col, mat, holes)
        for h, _ in holes:
            if ring:
                f.relief(fc.around(h, 0.17), DEPTH - 0.01, DEPTH + 0.05, ring)
        if trim:
            f.band(z - 0.08, 0.22, 0.1, trim)
        for cell, s, w, h, up in signs:
            f.sign(cell, f.x(s), f.G + up, w, h)
        for s, w, out, c, cell in awns:
            f.awning(f.x(s), f.G + 3.25, w, out, c, drop=0.6, sign=cell)
    return low


# ------------------------------------------------------------------ the lanterns of the processions
def trasparente(name, a, b, z, cell, w=3.4, h=3.0, foot=0.0):
    """A lantern of painted cloth over the street between the houses at a and b: a carved wooden beam from wall to wall, its foot at z
    over the ground, on it the picture in its frame with scrolls and a little gable, painted on both sides."""
    class Lanterna(Extra):
        F = Frame(tuple(a), tuple(b))

        def build(self, A, g):
            d, W = self.d, self.F.W
            L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            z0 = g(*W(L / 2, 0, 0)[:2]) + z
            c, r = L / 2, 0.22
            d.box(STONE, 0, L, -r, r, z0, z0 + 0.32, WOOD, 2.0)
            d.box(STONE, 0, L, -r - 0.06, r + 0.06, z0 + 0.32, z0 + 0.4, tuple(int(x * 1.25) for x in WOOD), 2.0)
            zb = z0 + 0.4
            for s in (-1, 1):
                f = fc.Front(d, d, A, L, 0, 0)
                f.relief(box(c - w / 2 - 0.14, zb, c + w / 2 + 0.14, zb + h + 0.14).difference(box(c - w / 2 + 0.1, zb + 0.24, c + w / 2 - 0.1, zb + h - 0.1)), 0.0 if s > 0 else -r - 0.02,
                         r + 0.02 if s > 0 else 0.0, (120, 84, 52))
                t = np.linspace(0, 1, 7)                     # the carved brackets that lean on the beam
                k = [(c + s * (w / 2 + 0.14 + 1.15 * x), zb + h * 0.62 * (1 - x) ** 2) for x in t]
                f.relief(Polygon([(c + s * (w / 2 + 0.14), zb), *k][::s]).buffer(0), -0.06, 0.06, (120, 84, 52))
            f.relief(Polygon([(c - w * 0.36, zb + h + 0.14), (c + w * 0.36, zb + h + 0.14), (c + w * 0.12, zb + h + 0.52), (c, zb + h + 0.72), (c - w * 0.12, zb + h + 0.52)]), -0.1, 0.1, (120, 84, 52))
            x0, y0, x1, y1 = A.cells[cell]
            for s, v in ((1, r - 0.02), (-1, -r + 0.02)):    # not mirrored from either side
                e = [(c + w / 2 * s, v, zb + 0.14), (c - w / 2 * s, v, zb + 0.14), (c - w / 2 * s, v, zb + h), (c + w / 2 * s, v, zb + h)]
                d.face("mp_kit_atlas", *e, (0, s, 0), (255, 255, 255), uvs=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    Lanterna.__name__ = name
    return Lanterna


def painted_cloth(w, h, rng, scene):
    """A scene of the Passion as it glows on old waxed cloth: figures of a few strokes, drawn here, not copied from a photo."""
    im = Image.new("RGB", (w, h), (214, 158, 74))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(206 - 70 * t), int(150 - 70 * t), int(80 - 30 * t)))
    for _ in range(60):
        x, y, r = rng.integers(0, w), rng.integers(0, int(h * 0.6)), rng.integers(10, 46)
        c = int(rng.integers(-18, 22))
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=(198 + c, 142 + c, 76 + c))
    d.polygon([(0, h * 0.72), (w * 0.3, h * 0.6), (w * 0.62, h * 0.68), (w, h * 0.56), (w, h), (0, h)], fill=(116, 74, 44))
    robes = [(146, 40, 34), (44, 62, 104), (196, 156, 78), (86, 60, 44), (62, 92, 66), (206, 186, 150)]

    def man(x, y, s, col, arm=0.0):
        d.polygon([(x - 0.17 * s, y), (x - 0.12 * s, y - 0.62 * s), (x, y - 0.74 * s), (x + 0.12 * s, y - 0.62 * s), (x + 0.18 * s, y)], fill=col)
        d.line([(x, y - 0.7 * s), (x - 0.05 * s, y)], fill=tuple(int(c * 0.6) for c in col), width=3)
        d.line([(x + 0.09 * s, y - 0.6 * s), (x + 0.32 * s, y - (0.5 + arm) * s)], fill=(222, 170, 122), width=max(3, int(0.06 * s)))
        d.ellipse([x - 0.075 * s, y - 0.93 * s, x + 0.075 * s, y - 0.74 * s], fill=(224, 176, 130))
        d.arc([x - 0.085 * s, y - 0.95 * s, x + 0.085 * s, y - 0.74 * s], 170, 370, fill=(70, 44, 30), width=5)
    if scene != 1:
        x, s = w * (0.5 if scene else 0.56), h * 0.62        # the cross, carried or planted
        ang = 0.0 if scene else 0.62
        p = lambda q, r: (x + q * math.cos(ang) - r * math.sin(ang), h * 0.86 + q * math.sin(ang) + r * math.cos(ang))
        d.line([p(0, 0), p(0, -s)], fill=(74, 46, 28), width=16)
        d.line([p(-s * 0.3, -s * 0.76), p(s * 0.3, -s * 0.76)], fill=(74, 46, 28), width=15)
        if scene:
            d.line([p(0, -s * 0.3), p(0, -s * 0.78)], fill=(228, 186, 142), width=18)
            d.line([p(-s * 0.27, -s * 0.8), p(0, -s * 0.72), p(s * 0.27, -s * 0.8)], fill=(228, 186, 142), width=9)
            d.ellipse([x - 12, h * 0.86 - s * 0.94, x + 12, h * 0.86 - s * 0.79], fill=(228, 186, 142))
    for i in range(7):
        x = w * (0.08 + 0.14 * i) + rng.uniform(-8, 8)
        if scene and abs(x - w / 2) < w * 0.09:
            continue
        man(x, h * (0.9 + 0.03 * (i % 2)), h * rng.uniform(0.42, 0.54), robes[(i + scene) % len(robes)], rng.uniform(-0.2, 0.3))
    im = Image.fromarray(np.clip(np.asarray(im, float) + rng.normal(0, 6, (h, w, 1)), 0, 255).astype(np.uint8)).convert("RGBA")
    ImageDraw.Draw(im).rectangle([0, 0, w - 1, h - 1], outline=(70, 40, 24, 255), width=10)
    return im


def lantern_cells(A, rng):
    for i in range(3):
        A.put(f"tela{i}", painted_cloth(300, 270, rng, i))


def cells(A, rng):
    """The windows, doors, shop fronts and shutters of the street parts."""
    shared_cells(A, rng)
    A.put("g_verdino", fc.louvre(56, 180, (150, 170, 142)))
    A.put("g_petrolio", fc.louvre(56, 180, (70, 116, 118)))
    A.put("g_grigio", fc.louvre(56, 180, (158, 166, 166)))
    A.put("f_vetrina", kit.curtain_cell(260, 260, rng, frame=(60, 60, 60), mull=2, base=(66, 74, 78), sky=50, inside=kit.shop_inside))
    A.put("portone", fc.panel_door(200, 280, (86, 56, 36)))
    A.put("cancello", gate())
    lantern_cells(A, rng)


def gate(w=240, h=280):
    """An iron gate before a dark passage."""
    im = Image.new("RGBA", (w, h), (52, 50, 46, 255))
    d = ImageDraw.Draw(im)
    for x in range(6, w, 18):
        d.line([(x, 0), (x, h)], fill=(24, 24, 26), width=4)
    for y in (12, h // 3, h - 14):
        d.line([(0, y), (w, y)], fill=(24, 24, 26), width=7)
    return im


HILL_TREES = ("tree_", "holm_oak", "fluffy_bush", "generibush", "cypress", "prop_italy_planter")
