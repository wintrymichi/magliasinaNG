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
import locarno_case as lc
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE
from locarno_case import CIOTTOLI, portico, shared_cells
from locarno_sud import Ciottoli
from lugano_lago import _replace
from lugano_riva import METAL, Extra, eaves, floors

ORIGIN_Z = 360.0
BOARDS = ("cartelloni", "shopfronts")                       # what hangs on the old fronts
SETTS = "mp_kit_porfido"
WARES = ("negozio_a", "fiori", "scarpe", "libri", "casalinghi", "negozio_b")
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


def tinta(name, ring, col, fronts=(), mat=None, tile=2.0):
    """The other sides of a house whose fronts are new: the survey's walls inside the ring (world) in the new colour, their windows stay."""
    class Tinta(bk.Reskin):
        poly = Polygon(ring).buffer(0.7, join_style="mitre")
        F = Frame(tuple(ring[0]), tuple(ring[1]))
        MAT, TILE, DROP = mat or kit.PLASTER, tile, ()

        @classmethod
        def takes(cls, c, mat):
            k = super().takes(c, mat)
            for f in fronts:
                k &= ~f.takes(c, mat)
            return k

        def colour(self, c):
            return np.tile(np.array(col if mat else kit.tint(col, kit.PLASTER_MEAN), float), (len(c), 1))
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
        if base:                                             # the plinth, no higher than the threshold at the doors
            zb, e = max(f.G + 0.12, f.g(f.L / 2, 0.6) + 0.45), [0.0]
            for a, b in sorted(getattr(f, "doors", ())):
                e += [max(a, e[-1]), max(b, e[-1])]
            for i, (a, b) in enumerate(zip(e, [*e[1:], f.L])):
                if b - a > 0.02:
                    f.d.box(STONE, a, b, DEPTH, DEPTH + 0.05, f.z0, f.G if i % 2 else zb, base, 2.0, skip=("-v",))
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
            if cell in WARES:                                # not the same window in every shop
                k = int(abs(f.d.F.W(f.x(s), 0, 0)[0] * 3 + f.d.F.W(0, 0, 0)[1])) % (len(WARES) - 1)
                cell = WARES[k] if cell != "negozio_b" else WARES[(k + 2) % (len(WARES) - 1)]
            holes.append((opening(kind, f.x(s), f.G + sill, w, h), cell))
        f.doors = [(h.bounds[0], h.bounds[2]) for h, _ in holes if h.bounds[1] < f.G + 0.1]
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


def arcate(n, col, cells, signs=(), hang=(), **kw):
    """A ground floor of n open arches (locarno_case.portico). hang: (cell, share, w, h, height over the ground) on the front."""
    def low(f, z):
        portico(f, z, n, col, cells, signs=signs, **kw)
        for cell, s, w, h, up in hang:
            f.sign(cell, f.x(s), f.G + up, w, h)
    return low


# ------------------------------------------------------------------ the paving of the old streets
def beside(fronts, w=1.35):
    """The strip w m wide along the foot of every front (world)."""
    return shapely.unary_union([Polygon([f.F.W(u, v, 0)[:2] for u, v in ((-0.1, 0.0), (_length(f), 0.0), (_length(f), w), (-0.1, w))]) for f in fronts])


def _length(f):
    P = np.array(f.poly.exterior.coords)                      # house(): its first side runs along the front
    return float(np.hypot(*(P[1] - P[0]))) - 0.1


def lastrico(name, slabs, tone=(255, 255, 255), slab=(188, 186, 180)):
    """The triangles in `parts` in small grey setts, in granite slabs where the plan `slabs` lies."""
    class Lastrico(Ciottoli):
        F = Frame((9550.0, -13290.0), (9551.0, -13290.0))
        TILE = 3.2
        parts = ()

        def build(self, A, g):
            shapely.prepare(slabs)
            for tri in self.parts:
                if not len(tri):
                    continue
                P = shapely.polygons(tri[:, [0, 1, 2, 0], :2])
                hit = shapely.intersects(slabs, P)
                self.put(SETTS, tri[~hit], tone)
                out = {SETTS: [], STONE: []}
                for t, p in zip(tri[hit], P[hit]):
                    nn = np.cross(t[1] - t[0], t[2] - t[0])
                    if abs(nn[2]) < 1e-9:
                        continue
                    for shape, mat in ((p.difference(slabs), SETTS), (p.intersection(slabs), STONE)):
                        for q in getattr(shape, "geoms", [shape]):
                            if q.geom_type != "Polygon" or q.area < 1e-4:
                                continue
                            for h in shapely.constrained_delaunay_triangles(q).geoms:
                                c = np.array(h.exterior.coords)[2::-1]
                                out[mat].append(np.c_[c, t[0, 2] - ((c - t[0, :2]) @ nn[:2]) / nn[2]])
                for mat, L in out.items():
                    if L:
                        self.put(mat, np.array(L), tone if mat == SETTS else slab)
    Lastrico.__name__ = name
    return Lastrico


# ------------------------------------------------------------------ the lanterns of the processions
DARK, GOLD = (74, 48, 34), (150, 106, 58)


def trasparente(name, a, b, cell, z=3.9, h=1.5, deep=0.7):
    """A painted lantern over the whole street from the house at a to the house at b: a long wooden box, z m over the ground, its
    middle third a little arched, a wide picture and two small ones on either side of it, carved brackets at the walls."""
    class Lanterna(Extra):
        F = Frame(tuple(a), tuple(b))

        def build(self, A, g):
            d, W = self.d, self.F.W
            L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            z0 = max(g(*W(L * s, 0, 0)[:2]) for s in (0.2, 0.5, 0.8)) + z
            r, c = deep / 2, L / 2
            mid = L * 0.29                                   # half the wide middle panel
            top = [(c + mid * x, z0 + h + 0.32 * (1 - x * x) ** 0.5 + 0.06) for x in np.linspace(-1, 1, 13)]
            body = Polygon([(0, z0), (L, z0), (L, z0 + h), *top[::-1], (0, z0 + h)]).buffer(0)
            d.box(STONE, 0, L, -r - 0.09, r + 0.09, z0 - 0.02, z0 + 0.12, GOLD, 2.0)
            x0, y0, x1, y1 = A.cells[cell]
            rail = shapely.LineString([(0, z0 + h - 0.05), *[(q[0], q[1] - 0.06) for q in top], (L, z0 + h - 0.05)]).buffer(0.07, cap_style="flat").intersection(box(0, 0, L, 1e4))
            posts = shapely.unary_union([box(u - 0.06, z0 + 0.1, u + 0.06, z0 + h) for u in (0.06, c - mid, c + mid, L - 0.06)])
            for p, q in ((a, b), (b, a)):                    # each side drawn from its own viewer: the picture is never mirrored
                e = kit.Mesh(Frame(tuple(p), tuple(q)))
                f = fc.Front(e, e, A, L, 0, 0)
                f.relief(body, 0.0, r, DARK)
                f.relief(shapely.union(rail, posts), r, r + 0.07, GOLD)
                for u0, u1, m0, m1 in ((0.14, c - mid - 0.08, 1.0, 0.8), (c - mid + 0.08, c + mid - 0.08, 0.8, 0.2), (c + mid + 0.08, L - 0.14, 0.2, 0.0)):
                    s, t = x0 + (x1 - x0) * m0, x0 + (x1 - x0) * m1
                    v = r + 0.015
                    e.face("mp_kit_atlas", (u0, v, z0 + 0.16), (u1, v, z0 + 0.16), (u1, v, z0 + h - 0.12), (u0, v, z0 + h - 0.12), (0, 1, 0), (255, 255, 255), uvs=[(s, y0), (t, y0), (t, y1), (s, y1)])
                for u, o in ((0.0, 1), (L, -1)):             # the brackets under both ends
                    x = np.linspace(0, 1, 7)
                    f.relief(Polygon([(u, z0), *[(u + o * 0.95 * (1 - k) ** 1.7, z0 - 0.85 * k ** 0.8) for k in x]]).buffer(0), 0.0, 0.16, DARK)
                bk.merge(d, e)
    Lanterna.__name__ = name
    return Lanterna


def across(front, share, other, out=DEPTH):
    """The two ends of a line over the street, square to `front` at the share from the viewer's left, up to the front `other`."""
    F, u = front.F, _length(front) * (1 - share)
    ray = shapely.LineString([F.W(u, out, 0)[:2], F.W(u, 40.0, 0)[:2]])
    hit = ray.intersection(shapely.LineString([other.F.W(q, out, 0)[:2] for q in (-0.5, _length(other) + 0.5)]))
    if hit.is_empty:
        raise ValueError(f"{other.__name__} does not stand across from {front.__name__}")
    return ray.coords[0], (hit.x, hit.y)


def ponticello(name, a, b, z=3.8):
    """The open frame that waits for its cloth: a flat rail and a bowed one on either side, laths between."""
    class Ponticello(Extra):
        F = Frame(tuple(a), tuple(b))

        def build(self, A, g):
            L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
            z0, d = max(g(*self.F.W(L * s, 0, 0)[:2]) for s in (0.2, 0.5, 0.8)) + z, self.d
            W, us = self.F.W, np.linspace(0.0, L, 11)
            zt = [z0 + 1.0 + 1.1 * math.sin(math.pi * u / L) for u in us]      # the upper rail is a bow
            for v in (-0.35, 0.35):
                d.box(STONE, 0, L, v - 0.06, v + 0.06, z0, z0 + 0.14, WOOD, 2.0)
                for i, u in enumerate(us):
                    if i:
                        d.tube(STONE, [W(us[i - 1], v, zt[i - 1]), W(u, v, zt[i])], 0.06, WOOD, k=4)
                    if i % 2 == 0:
                        d.box(STONE, max(0.0, u - 0.04), min(L, u + 0.04), v - 0.04, v + 0.04, z0, zt[i], WOOD, 2.0)
            for u in np.linspace(0.3, L - 0.3, 9):
                d.box(STONE, u - 0.05, u + 0.05, -0.3, 0.3, z0 + 0.02, z0 + 0.08, WOOD, 2.0)
    Ponticello.__name__ = name
    return Ponticello


def vasi(name, front, spots, col=(224, 222, 214), r=0.3, h=0.5, leaf=(70, 98, 52), bloom=(214, 118, 132)):
    """Tubs with oleanders along a front: spots = [(share from the viewer's left, m from the wall)]."""
    class Vasi(Extra):
        F = front.F

        def build(self, A, g):
            rng, W = np.random.default_rng(len(spots) * 7), self.F.W
            for s, v in spots:
                u = _length(front) * (1 - s)
                z = g(*W(u, v, 0)[:2])
                bk.lathe(self.m, STONE, u, v, [(r * 0.75, z - 0.1), (r, z + h - 0.06), (r * 1.1, z + h - 0.06), (r * 1.1, z + h), (0.0, z + h - 0.02)], col, 9)
                for k in range(9):
                    c = leaf if k % 4 else bloom
                    e = 0.18 if k % 4 == 0 else 0.3
                    q = rng.uniform(-r, r, 2)
                    self.d.blob(STONE, W(u + q[0], v + q[1], z + h + rng.uniform(0.15, 0.95)), (e, e, e), tuple(int(x * rng.uniform(0.85, 1.15)) for x in c), rng, k=6)
    Vasi.__name__ = name
    return Vasi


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


def wide_cloth(w, h, rng, scene):
    """The strip of a lantern: the scene in the middle, an ornament at either end, glowing orange."""
    im = Image.new("RGBA", (w, h), (226, 150, 62, 255))
    m = int(w * 0.6)
    big = painted_cloth(m * 2, h * 2, rng, scene).resize((m, h), Image.LANCZOS)
    im.paste(big, ((w - m) // 2, 0))
    d = ImageDraw.Draw(im)
    for x0 in (0, w - w // 5):
        c, y = x0 + w // 10, h // 2
        d.rectangle([x0 + 4, 4, x0 + w // 5 - 5, h - 5], outline=(120, 58, 26, 255), width=4)
        for r, k in ((46, (188, 84, 36)), (36, (240, 184, 92)), (22, (150, 52, 34))):
            d.ellipse([c - r, y - r, c + r, y + r], fill=k + (255,))
        d.line([(c, y - 18), (c, y + 18)], fill=(250, 220, 150, 255), width=5)
        d.line([(c - 11, y - 6), (c + 11, y - 6)], fill=(250, 220, 150, 255), width=5)
    a = np.asarray(im, float)
    a[..., :3] *= (1.12, 0.98, 0.78)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def lantern_cells(A, rng):
    for i in range(3):
        A.put(f"tela{i}", wide_cloth(620, 150, rng, i))


def wares(w, h, rng, kind):
    """A shop window with its goods: flowers in buckets, shoes on glass shelves, books, pots and lamps."""
    back, frame = {"fiori": ((70, 84, 66), (56, 70, 54)), "scarpe": ((206, 190, 166), (70, 50, 40)), "libri": ((150, 116, 82), (44, 48, 56)), "casalinghi": ((196, 200, 196), (92, 40, 38))}[kind]
    im = Image.new("RGBA", (w, h), back + (255,))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = 0.72 + 0.4 * (1 - y / h)
        d.line([(0, y), (w, y)], fill=tuple(min(255, int(q * k)) for q in back) + (255,))
    pick = lambda L: tuple(int(q) for q in L[int(rng.integers(len(L)))])
    if kind == "fiori":
        for r, y in enumerate((0.52, 0.72, 0.93)):
            for x in range(14 + 9 * r, w - 10, 34):
                b = int(h * y)
                d.polygon([(x - 11, b - 26), (x + 11, b - 26), (x + 8, b), (x - 8, b)], fill=pick([(150, 152, 150), (172, 104, 74), (96, 104, 100)]) + (255,))
                k = pick([(226, 90, 110), (244, 206, 80), (240, 236, 226), (176, 96, 170), (232, 130, 60)])
                for _ in range(16):
                    p, q, s = x + rng.normal(0, 9), b - 40 + rng.normal(0, 9), int(rng.integers(3, 6))
                    d.ellipse([p - s, q - s, p + s, q + s], fill=(k if rng.random() < 0.6 else (70, 120, 58)) + (255,))
    else:
        for r, y in enumerate((0.36, 0.55, 0.74, 0.93)):
            b = int(h * y)
            d.rectangle([8, b, w - 8, b + 4], fill=(232, 228, 216, 255))
            x = 14
            while x < w - 26:
                if kind == "scarpe":
                    k = pick([(60, 40, 32), (24, 24, 28), (150, 60, 50), (196, 160, 110)])
                    d.polygon([(x, b), (x, b - 14), (x + 8, b - 15), (x + 22, b - 6), (x + 24, b)], fill=k + (255,))
                    x += 30 if (x // 30) % 2 else 34
                elif kind == "libri":
                    t, u = int(rng.integers(5, 11)), int(rng.integers(22, 36))
                    d.rectangle([x, b - u, x + t - 1, b - 1], fill=pick([(150, 44, 40), (40, 70, 110), (226, 214, 180), (60, 96, 70), (210, 150, 60), (90, 70, 100)]) + (255,))
                    x += t + (14 if rng.random() < 0.08 else 0)
                else:
                    k, u = pick([(186, 60, 50), (120, 130, 136), (236, 232, 222), (70, 110, 130), (190, 130, 60)]), int(rng.integers(12, 28))
                    d.rounded_rectangle([x, b - u, x + 20, b - 1], 5, fill=k + (255,))
                    d.line([(x - 3, b - u + 5), (x + 23, b - u + 5)], fill=tuple(int(q * 0.7) for q in k) + (255,), width=3)
                    x += 30
    d.rectangle([0, 0, w, int(h * 0.12)], fill=frame + (255,))
    for x in (0, w // 2, w):
        d.rectangle([x - 4, 0, x + 4, h], fill=frame + (255,))
    d.rectangle([0, h - 7, w, h], fill=frame + (255,))
    return im


def cells(A, rng):
    """The windows, doors, shop fronts and shutters of the street parts."""
    shared_cells(A, rng)
    A.put("g_verdino", fc.louvre(56, 180, (150, 170, 142)))
    A.put("g_petrolio", fc.louvre(56, 180, (70, 116, 118)))
    A.put("g_grigio", fc.louvre(56, 180, (158, 166, 166)))
    A.put("g_perla", fc.louvre(56, 180, (190, 194, 184)))
    A.put("g_rosso", fc.louvre(56, 180, (128, 52, 48)))
    A.put("f_vetrina", kit.curtain_cell(260, 260, rng, frame=(60, 60, 60), mull=2, base=(66, 74, 78), sky=50, inside=kit.shop_inside))
    for k in WARES[1:-1]:
        A.put(k, wares(240, 230, rng, k))
    A.put("g_smeraldo", fc.louvre(56, 180, (62, 140, 96)))
    A.put("porta_v", fc.panel_door(130, 220, (40, 122, 74)))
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


def materials(group, rel):
    return lc.materials(group, rel) + [bng.material(f"mp_{group}_porfido", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_porfido.png", roughness=0.85, vert_color=True, ground_type="COBBLESTONE")]


def drawn(seed, *fill):
    from bellinzona_piazza import setts
    from lugano_riva import atlas

    def make():
        rng = np.random.default_rng(seed)
        a = np.asarray(setts(rng, tone=(150, 148, 144)), float)
        grey = a.mean(-1, keepdims=True)                     # gneiss, not porphyry: only a breath of its colours
        return {**lc.shared_textures(rng), "porfido": Image.fromarray(np.clip(grey + 0.3 * (a - grey), 0, 255).astype(np.uint8))}, atlas(rng, *fill)
    return make


HILL_TREES = ("tree_", "holm_oak", "fluffy_bush", "generibush", "cypress", "prop_italy_planter")
