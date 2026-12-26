"""What the hand-made parts of Morcote share (2026-12-26, step "morcote"): the low arcades of the lake front, whose arches are all of
different widths, and rows of windows given in metres from the viewer's left, as they are read off the photos.

On top of facciate.py (fronts in relief), lugano_riva.py (signs, eaves, atlas) and locarno_case.py (a front whose old wall goes away).
All names are parodies.
"""
from collections import namedtuple
import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
import locarno_case as lc
import lugano_riva as lr
from case_kit import PLASTER
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect, segment_arch

IN, DEEP, Z0 = -0.25, 2.7, 270.0      # the inner face of the piers, the depth of the arcades, the foot of the new walls
CREAM, WHITE, GRANITE = (236, 226, 204), (236, 232, 222), (190, 186, 178)
WOOD, TILE = (92, 70, 54), (150, 104, 80)
GRAFFITO, CONCIO = "mp_kit_graffito", "mp_kit_concio"

# One row of windows. ax: metres from the viewer's left; h: its share of the height; w: window width (m); k, up: window height and sill as
# shares of the floor; hat, shut, frame, cell as in facciate; iron: which axes have an iron balcony, bw wide; run: one long balcony (m, m)
Row = namedtuple("Row", "ax h w k up shape cell frame hat shut iron bw run band sill flowers",
                 defaults=(1.0, 1.05, 0.56, 0.2, "rect", "f_media", 0.12, None, None, (), 2.0, None, False, 0.1, False))


def casa(name, a, b, z1, draw, inset=None, **kw):
    """The front between a and b, seen from the lake from left to right. inset, for an arcade: the survey's houses have walls
    between them that run through it; those that stand `inset` m or more inside the front go as well, up to the first floors."""
    base = lc.house(name, b, a, Z0, z1, draw, **kw)
    if inset is None:                                        # a closed ground floor: nothing behind it shows
        base.__name__ = name
        return base
    L = float(np.hypot(b[0] - a[0], b[1] - a[1]))
    deep = Polygon([base.F.W(u, v, 0)[:2] for u, v in ((inset, 0.2), (L - inset, 0.2), (L - inset, -5.0), (inset, -5.0))])

    class Casa(base):
        @classmethod
        def takes(cls, c, mat):
            k = super().takes(c, mat)
            return k | (shapely.contains_xy(deep, c[:, 0], c[:, 1]) & (c[:, 2] < Z0 + 11.0) & (c[:, 2] > Z0 - 2.0)) if mat in bk.WALLS else k
    Casa.__name__ = name
    return Casa


def left(f, m):
    """The u of a point m metres from the viewer's left."""
    return f.L - m


def rows(f, z0, z1, col, trim, R, mat=PLASTER, u0=0.0, u1=None, slab=None, tile=2.0):
    """The wall from z0 to z1 with its rows of windows, lowest first."""
    unit = (z1 - z0) / sum(r.h for r in R)
    z, holes, jobs = z0, [], []
    for r in R:
        H = r.h * unit
        zs, hh = z + r.up * H, r.k * H
        hs = [lr.opening(r.shape, left(f, a), zs, r.w, hh) for a in r.ax]
        cells = [r.cell] * len(hs) if isinstance(r.cell, str) else [r.cell[i % len(r.cell)] for i in range(len(hs))]
        holes += list(zip(hs, cells))
        jobs.append((r, z, zs, hs))
        z += H
    f.wall(z0, z1, col, mat, holes, u0=u0, u1=u1, tile=tile)
    for r, zf, zs, hs in jobs:
        for i, (a, h) in enumerate(zip(r.ax, hs)):
            on = i in r.iron or (r.run and r.run[0] <= a <= r.run[1])
            if r.frame:
                f.surround(h, trim, r.frame, 0.06, sill=0 if on else r.sill, hat=(r.hat[i % len(r.hat)] if isinstance(r.hat, tuple) else r.hat))
            if r.shut:
                f.shutters(h, r.shut, r.w * 0.48)
            if i in r.iron:
                f.iron_balcony(left(f, a), zs - 0.04, r.bw, 0.7, slab=slab or trim, flowers=r.flowers)
        if r.run:
            a, b = r.run
            f.iron_balcony(f.L - (a + b) / 2, zs - 0.04, b - a, 0.85, slab=slab or trim, flowers=r.flowers)
        if r.band:
            f.band(zf - 0.08, 0.16, 0.06, trim, u0, f.L if u1 is None else u1)


def arcade(f, z1, spans, col, shops, spring=2.0, kind="arch", rise=0.8, ring=None, columns=(), deep=DEEP, mat=PLASTER, wall_in=(214, 200, 176),
           u0=0.0, u1=None, foot=GRANITE, ring_w=0.2):
    """The open ground floor up to z1. spans: (middle in m from the viewer's left, width[, springing height[, kind]]); between them stand
    piers, or a round granite column where `columns` has the index of the gap. shops: atlas cells on the back wall, one per arch."""
    G, m, d = f.G, f.m, f.d
    u1 = f.L if u1 is None else u1
    f.arcade = True
    S = sorted(((f.L - s[0], s[1], s[2] if len(s) > 2 else spring, s[3] if len(s) > 3 else kind) for s in spans))
    holes = []
    for u, w, sp, kd in S:
        if kd == "arch":
            sp = min(sp, z1 - G - w / 2 - 0.25)
            holes.append(arch(u, G - 1.2, w, sp + w / 2 + 1.2, 13))
        elif kd == "segment":
            r = min(rise, w * 0.4)
            sp = min(sp, z1 - G - r - 0.25)
            holes.append(segment_arch(u, G - 1.2, w, sp + r + 1.2, r, 11))
        else:
            holes.append(rect(u, G - 1.2, w, sp + 1.2))
    c = kit.tint(col, kit.PLASTER_MEAN) if mat == PLASTER else col
    inner = kit.tint(wall_in, kit.PLASTER_MEAN)
    body = box(u0, f.z0, u1, z1).difference(shapely.unary_union(holes))
    f.plate(m, mat, body, DEPTH, c)
    for g in getattr(body, "geoms", [body]):                 # the wall seen from under the arcade
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            P = np.array(t.exterior.coords)[:3]
            m.tri(PLASTER, [m.F.W(q[0], IN, q[1]) for q in P], (*(-m.F.N), 0), [(q[0] / 2, q[1] / 2) for q in P], inner)
    for u, s in ((u0, -1), (u1, 1)):
        m.face(mat, (u, 0, f.z0), (u, DEPTH, f.z0), (u, DEPTH, z1), (u, 0, z1), (s, 0, 0), c, 2.0)
    for h, (u, w, sp, kd) in zip(holes, S):
        f.rim(m, mat, h.exterior.coords, IN, DEPTH, c, inward=True, skip_z=G - 1.1)
        if ring:
            zc = G + (sp - 0.0 if kd != "rect" else 0.0)
            f.relief(h.buffer(ring_w, join_style="mitre").difference(h).intersection(box(-9, zc, 999, z1)), DEPTH - 0.01, DEPTH + 0.05, ring)
    top = z1 - 0.12
    m.face(PLASTER, (u0, -deep, top), (u1, -deep, top), (u1, IN, top), (u0, IN, top), (0, 0, -1), inner)
    m.face(PLASTER, (u0, -deep, G - 1), (u1, -deep, G - 1), (u1, -deep, top), (u0, -deep, top), (0, 1, 0), inner)
    for u, s in ((u0, 1), (u1, -1)):
        m.face(PLASTER, (u, -deep, G - 1), (u, IN, G - 1), (u, IN, top), (u, -deep, top), (s, 0, 0), inner)
        d.picture("mp_kit_atlas", u, (IN - deep) / 2, G + 0.02, 1.9, min(2.7, top - G - 0.2), "+u" if s > 0 else "-u", f.A, "passaggio", off=0.03)
    nu = max(2, int((u1 - u0) / 2.5))                        # the floor follows the ground
    U, V = np.linspace(u0, u1, nu + 1), np.linspace(DEPTH + 0.02, -deep, 5)
    Z = np.array([[max(f.g(u, v) + 0.05, min(f.g(u, DEPTH) + 0.04, G)) for v in V] for u in U])
    for i in range(nu):
        for j in range(4):
            m.quad(STONE, [m.F.W(U[a], V[b], Z[a, b]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], (0, 0, 1),
                   [(U[a] / 2, V[b] / 2) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], (178, 170, 158))
    fl = float(Z[:, -1].max())
    edges = [u0, *[(p[0] + p[1] / 2 + q[0] - q[1] / 2) / 2 for p, q in zip(S, S[1:])], u1]
    for i, s in enumerate(list(shops)[::-1][:len(S)]):       # a shop behind every arch
        a, b = edges[i] + 0.15, edges[i + 1] - 0.15
        if s and b - a > 0.6:
            w = min(b - a, 4.2 if s != "porta" else 1.2)
            d.picture("mp_kit_atlas", (a + b) / 2, -deep, fl, w, min(2.6, top - fl - 0.25), "+v", f.A, s, off=0.03)
    for i in range(1, len(S)):
        a, b = S[i - 1][0] + S[i - 1][1] / 2, S[i][0] - S[i][1] / 2
        sp = min(S[i - 1][2], S[i][2])
        if len(S) - 1 - i in columns:
            bk.lathe(m, STONE, (a + b) / 2, (IN + DEPTH) / 2, [(0.27, G - 0.5), (0.27, G + 0.15), (0.19, G + 0.22), (0.17, G + sp - 0.3), (0.24, G + sp - 0.2)], GRANITE, 10)
        elif foot:
            d.box(STONE, a - 0.03, b + 0.03, IN - 0.02, DEPTH + 0.04, G - 1, G + 0.5, foot, 2.0)
    return S


def lettering(f, cell, m, z, w, h=0.55):
    f.sign(cell, left(f, m), z, w, h)


def lantern(f, m, z):
    """A wrought iron lantern on its bracket."""
    u, d, W = left(f, m), f.d, f.d.F.W
    d.tube(lr.METAL, [W(u, DEPTH, z + 0.55), W(u, DEPTH + 0.5, z + 0.62)], 0.02, fc.IRON, k=4)
    d.box(lr.METAL, u - 0.13, u + 0.13, DEPTH + 0.37, DEPTH + 0.63, z, z + 0.5, (226, 214, 172))
    d.box(lr.METAL, u - 0.17, u + 0.17, DEPTH + 0.33, DEPTH + 0.67, z + 0.5, z + 0.56, fc.IRON)


def roof_edge(f, out=0.9, col=WOOD, under=(112, 86, 66)):
    """The wide eaves of the old houses: planks on their rafters."""
    f.d.box(lr.METAL, -0.1, f.L + 0.1, 0.0, DEPTH + out, f.z1 - 0.02, f.z1 + 0.08, col, 2.0)
    for u in np.arange(0.35, f.L, 0.75):
        f.d.box(STONE, u - 0.06, u + 0.06, DEPTH, DEPTH + out * 0.92, f.z1 - 0.17, f.z1 - 0.02, under, 2.0, skip=("-v", "+z"))


def cartouche(f, m, z, h, col, flesh=(214, 196, 170)):
    """A coat of arms in stucco."""
    u = left(f, m)
    f.relief(shapely.affinity.scale(shapely.Point(u, z).buffer(1.0, quad_segs=6), h * 0.42, h * 0.5), DEPTH - 0.01, DEPTH + 0.06, col)
    f.relief(shapely.affinity.scale(shapely.Point(u, z).buffer(1.0, quad_segs=6), h * 0.26, h * 0.34), DEPTH + 0.05, DEPTH + 0.12, flesh)


# ------------------------------------------------------------------ pictures
def passage(rng, w=190, h=270):
    """The arcade going on into the next house: arch after arch, darker and darker."""
    im = Image.new("RGBA", (w, h), (196, 182, 158, 255))
    d = ImageDraw.Draw(im)
    x0, x1, y0 = 14, w - 14, 30
    for k in range(5):
        c = tuple(int(q * (0.62 - 0.1 * k) + 26) for q in (196, 180, 152))
        r = (x1 - x0) / 2
        d.pieslice([x0, y0, x1, y0 + 2 * r], 180, 360, fill=c + (255,))
        d.rectangle([x0, y0 + r, x1, h], fill=c + (255,))
        d.polygon([(x0, h), (x1, h), (x1 - 12, h - 16), (x0 + 12, h - 16)], fill=(112, 106, 98, 255))
        x0, x1, y0 = x0 + 15, x1 - 15, y0 + 14
        h -= 16
    d.rectangle([x0, y0 + 20, x1, h], fill=(206, 214, 214, 255))
    return im


def graffito(rng, n=512):
    """2 m of a sgraffito wall: a lattice of lozenges and discs scratched light into grey-brown plaster."""
    im = Image.new("RGB", (n, n), (176, 166, 148))
    d = ImageDraw.Draw(im)
    light, dark = (222, 212, 192), (148, 136, 120)
    s = n // 4
    for i in range(4):
        for j in range(4):
            x, y = i * s, j * s
            d.polygon([(x + s // 2, y + 6), (x + s - 6, y + s // 2), (x + s // 2, y + s - 6), (x + 6, y + s // 2)], fill=light)
            d.polygon([(x + s // 2, y + 24), (x + s - 24, y + s // 2), (x + s // 2, y + s - 24), (x + 24, y + s // 2)], fill=dark)
            d.ellipse([x + s // 2 - 16, y + s // 2 - 16, x + s // 2 + 16, y + s // 2 + 16], fill=light)
            for a, b in ((0, 0), (s, 0), (0, s), (s, s)):
                d.ellipse([x + a - 13, y + b - 13, x + a + 13, y + b + 13], outline=light, width=5)
    a = np.asarray(im, float) + rng.normal(0, 7, (n, n, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def round_window(w, h, rng, col):
    """A round-headed window behind its closed louvred shutters."""
    im = Image.new("RGBA", (w, h), col + (255,))
    im.paste(fc.louvre(w // 2, h, col), (0, 0))
    im.paste(fc.louvre(w - w // 2, h, col), (w // 2, 0))
    return im


SHUTTERS = {"p_bruna": (96, 70, 52), "p_scura": (62, 48, 42), "p_viola": (66, 50, 66), "p_rossa": (150, 62, 48), "p_ruggine": (146, 88, 58), "p_bianca": (222, 222, 216),
            "p_grigia": (188, 194, 196), "p_verde": (52, 92, 66), "p_turchese": (60, 146, 148), "p_beige": (196, 180, 148), "p_salvia": (120, 144, 116)}


def cells(A, rng):
    lc.shared_cells(A, rng)
    A.put("passaggio", passage(rng))
    A.put("sala", dining(300, 230, rng))
    A.put("vetrata", fc.window(200, 230, rng, frame=(112, 76, 48), bars=2, curtain=False, sky=60))
    A.put("f_piccola", fc.window(90, 90, rng, frame=(222, 218, 208), bars=1, curtain=False))
    A.put("f_legno", fc.window(110, 200, rng, frame=(120, 84, 56), bars=3))
    A.put("f_grata", barred(100, 130, rng))
    for k, col in SHUTTERS.items():
        A.put(k, fc.louvre(50, 180, col))
    A.put("chiusa_bianca", round_window(110, 200, rng, SHUTTERS["p_bianca"]))
    A.put("chiusa_bruna", round_window(100, 180, rng, SHUTTERS["p_bruna"]))


def barred(w, h, rng):
    im = fc.window(w, h, rng, frame=(150, 146, 138), bars=1, curtain=False, sky=50)
    d = ImageDraw.Draw(im)
    for x in range(8, w, 14):
        d.line([(x, 0), (x, h)], fill=fc.IRON + (255,), width=3)
    for y in range(12, h, 28):
        d.line([(0, y), (w, y)], fill=fc.IRON + (255,), width=3)
    return im


def dining(w, h, rng):
    """The restaurant behind an arch: warm light, tables laid."""
    im = Image.new("RGBA", (w, h), (74, 56, 42, 255))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = 1.0 - 0.6 * y / h
        d.line([(0, y), (w, y)], fill=(int(150 * k + 30), int(116 * k + 22), int(80 * k + 16), 255))
    for x in range(24, w, 66):
        d.ellipse([x - 8, 40, x + 8, 54], fill=(255, 230, 160, 255))
        d.rectangle([x - 24, h - 62, x + 24, h - 50], fill=(232, 228, 216, 255))
        d.rectangle([x - 2, h - 50, x + 2, h - 4], fill=(40, 30, 24, 255))
    for x in (0, w // 3, 2 * w // 3, w - 7):
        d.rectangle([x, 0, x + 7, h], fill=(92, 62, 40, 255))
    d.rectangle([0, 0, w, 8], fill=(92, 62, 40, 255))
    d.rectangle([0, h - 34, w, h - 28], fill=(92, 62, 40, 255))
    return im


def textures(seed, pictures):
    """-> a function for kit.run_step."""
    def make():
        rng = np.random.default_rng(seed)
        f = fc.files(rng)
        f["graffito"] = graffito(rng)
        f["concio"] = bk.ashlar(rng)
        return f, lr.atlas(rng, cells, pictures)
    return make


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    two = {"extra": lc.WALL_TWO_SIDED}
    return fc.materials(group, rel) + [bng.material(f"mp_{group}_graffito", color_map=t("graffito"), roughness=0.92, vert_color=True, ground_type="ASPHALT"),
                                       bng.material(f"mp_{group}_concio", color_map=t("concio"), roughness=0.88, vert_color=True, ground_type="ASPHALT", **two)]
