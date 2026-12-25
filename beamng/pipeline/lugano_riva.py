"""The lake road of Lugano by hand from free photos, from the LAC to the Casinò (2026-12-25, michi: "Inizia con Lugano"):
the houses between the places of lugano.py that were still plain boxes, chosen among the ones a driver sees best.

This module has what the two parts share: rows of windows with their balconies, shop fronts, corners, the pieces that go
round a rounded corner (Bow) and the turrets with a dome (Turret). lugano_vela.py has Piazza Luini and the Riva Vela,
lugano_manzoni.py Piazza Rezzonico, Piazza Manzoni, the Casinò and Villa Ciani. Photos: docs/lugano_foto.md.

A finishing step of build_level.py (FINISH "lugano_riva", after "lugano"); a no-op outside the zone of Lugano.
"""
import glob
import json
import math
import os
import sys
from collections import namedtuple
import numpy as np

from shapely.geometry import LineString, box
from PIL import Image, ImageDraw
import case_kit as kit
import facciate as fc
import luoghi
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect, segment_arch
from lugano_lago import _replace

METAL, GLASS_CELL = "mp_kit_metal", "mp_kit_atlas"

# One floor of windows. h: its share of the height; w, k, up: window width (m), window height and sill height as shares
# of the floor; frame: width of the stone frame; hat, shut, sill: as in facciate; iron / stone: the axes (from the
# viewer's left) with a balcony of its own, bw its width; run: (share, share, "iron" or "stone") one long balcony;
# band: a string course at the foot of the floor; panel: colour of the panels between the windows.
Row = namedtuple("Row", "h w k up shape cell frame hat shut sill iron stone bw run band panel",
                 defaults=(1.0, 1.15, 0.58, 0.2, "rect", "f_media", 0.16, None, None, 0.1, (), (), 2.0, (), True, None))


def even(n, a=0.0, b=1.0):
    """n window axes evenly spread over the share a..b of the front."""
    return [a + (b - a) * (i + 0.5) / n for i in range(n)]


def opening(shape, u, z, w, h):
    return {"rect": rect, "arch": arch}[shape](u, z, w, h) if shape != "segment" else segment_arch(u, z, w, h, w * 0.18)


def stone_balcony(f, u, z, w, col, out=0.8, h=0.9, step=0.3):
    """A slab on brackets with a balustrade on its three sides."""
    d, v0, v1 = f.d, DEPTH, DEPTH + out
    d.box(STONE, u - w / 2, u + w / 2, v0, v1, z - 0.2, z, col, 2.0, skip=("-v",))
    for x in np.linspace(u - w / 2 + 0.25, u + w / 2 - 0.25, max(2, int(w / 2.2) + 1)):
        d.box(STONE, x - 0.1, x + 0.1, v0, v0 + out * 0.7, z - 0.5, z - 0.2, col, 2.0, skip=("-v", "+z"))
    a, b = u - w / 2, u + w / 2
    d.box(STONE, a, b, v1 - 0.18, v1, z + h - 0.12, z + h, col, 2.0)
    for x in (a, b - 0.18):
        d.box(STONE, x, x + 0.18, v0, v1 - 0.18, z + h - 0.12, z + h, col, 2.0, skip=("-v", "+v"))
        d.box(STONE, x, x + 0.18, v1 - 0.18, v1, z, z + h - 0.12, col, 2.0, skip=("-z", "+z"))
    W = d.F.W
    n = max(1, int((w - 0.36) / step))
    pts = [(a + 0.18 + (w - 0.36) * (i + 0.5) / n, v1 - 0.09) for i in range(n)]
    pts += [(x, v0 + (out - 0.18) * t) for x in (a + 0.09, b - 0.09) for t in ((0.5,) if out < 0.7 else (0.28, 0.72))]
    for p in pts:
        d.tube(STONE, [W(*p, z), W(*p, z + h - 0.12)], 0.055, col, k=4)


def floors(f, z0, z1, axes, rows, col, trim, mat=PLASTER, wall=True, iron="ferro", ends=(0.0, None)):
    """The wall from z0 to z1 with its rows of windows, lowest first."""
    us = [f.x(s) for s in axes]
    unit = (z1 - z0) / sum(r.h for r in rows)
    z, holes, jobs = z0, [], []
    for r in rows:
        H = r.h * unit
        zs, hh = z + r.up * H, r.k * H
        hs = [opening(r.shape, u, zs, r.w, hh) for u in us]
        holes += [(h, r.cell) for h in hs]
        jobs.append((r, z, zs, hh, hs))
        z += H
    f.wall(z0, z1, col, mat, holes, u0=ends[0], u1=ends[1])
    for r, zf, zs, hh, hs in jobs:
        own = set(r.iron) | set(r.stone)
        for i, (u, h) in enumerate(zip(us, hs)):
            on = i in own or (r.run and min(r.run[:2]) <= axes[i] <= max(r.run[:2]))
            if r.frame:
                f.surround(h, trim, r.frame, 0.07, sill=0 if on else r.sill, hat=r.hat)
            if r.shut:
                f.shutters(h, r.shut, r.w * 0.46)
            if i in r.iron:
                f.iron_balcony(u, zs - 0.04, r.bw, 0.75, slab=trim, cell=iron)
            if i in r.stone:
                stone_balcony(f, u, zs - 0.04, r.bw, trim)
            if r.panel and i:
                a, b = sorted((us[i - 1], u))
                a, b = a + r.w / 2 + r.frame + 0.12, b - r.w / 2 - r.frame - 0.12
                if b - a > 0.2:
                    f.relief(box(a, zs, b, zs + hh), DEPTH - 0.02, DEPTH + 0.03, r.panel)
        if r.run:
            a, b = sorted((f.x(r.run[0]), f.x(r.run[1])))
            if r.run[2] == "stone":
                stone_balcony(f, (a + b) / 2, zs - 0.04, b - a, trim, out=0.95)
            else:
                f.iron_balcony((a + b) / 2, zs - 0.04, b - a, 0.95, slab=trim, cell=iron)
        if r.band and zf > z0 + 0.1:
            f.band(zf - 0.09, 0.18, 0.07, trim, 0.0, f.L)
    return us


def street(f, h, col, doors, mat=RUST, trim=None, G=272.2, fascia=None, sign=None):
    """The ground floor up to G + h. doors: (share from the viewer's left, width, height, atlas cell[, shape])."""
    holes = [(opening(d[4] if len(d) > 4 else "rect", f.x(d[0]), G, d[1], d[2]), d[3]) for d in doors]
    f.wall(f.z0, G + h, col, mat, holes)
    if fascia:
        f.d.box(METAL, 0.05, f.L - 0.05, DEPTH, DEPTH + 0.12, G + h - 0.75, G + h - 0.1, fascia, 2.0, skip=("-v",))
    if sign:
        f.sign(sign[0], f.x(sign[1]), G + h - 0.7, sign[2], 0.55, DEPTH + 0.12 if fascia else DEPTH)
    if trim:
        f.cornice(G + h, 0.3, 0.25, trim)
    return G + h + (0.3 if trim else 0.0)


def eaves(f, z, out, h, col, under=None):
    """A wide flat roof edge: the slab over the wall, dark or light, with its brackets when `under` has a colour."""
    f.d.box(METAL, -out * 0.6, f.L + out * 0.6, 0.0, DEPTH + out, z, z + h, col, 2.0)
    if under:
        for u in np.arange(0.5, f.L, 1.1):
            f.d.box(STONE, u - 0.09, u + 0.09, DEPTH, DEPTH + out * 0.85, z - 0.22, z, under, 2.0, skip=("-v", "+z"))


def wrap(name, pts, z0, z1, draws, **kw):
    """The fronts of a house along its corners `pts` (the outside on the left), each a little longer at an outer corner,
    so that the new walls, DEPTH thick, meet. draws: one per side, None to leave a side as it is."""
    P = [np.asarray(p, float) for p in pts]
    T = [(b - a) / np.hypot(*(b - a)) for a, b in zip(P[:-1], P[1:])]

    def ext(i, j):
        if min(i, j) < 0 or max(i, j) >= len(T):
            return 0.0
        turn = math.asin(max(-1.0, min(1.0, T[min(i, j)][0] * T[max(i, j)][1] - T[min(i, j)][1] * T[max(i, j)][0])))
        if turn >= 0:
            return 0.0
        if turn < -1.35:                                     # a right angle: one side only covers the corner
            return DEPTH if i < j else 0.0
        return DEPTH * math.tan(-turn / 2)
    return [fc.building(f"{name}{i}", a - T[i] * ext(i, i - 1), b + T[i] * ext(i, i + 1), z0, z1, d, **kw)
            for i, (a, b, d) in enumerate(zip(P[:-1], P[1:], draws)) if d]


class Extra:
    """A piece that cuts nothing of the level: draw(m, d, A) in the frame F."""
    KEEP_WALLS = True
    ZLO, ZHI = 1e6, 1e6

    def outline(self):
        return box(-0.01, -0.01, 0.01, 0.01)


def bow(name, pts, slabs):
    """What runs round a rounded corner. pts: the wall line, the outside on the left; slabs: (z, thickness, out, colour,
    rail) with rail None, "iron" or "stone"."""
    P = np.asarray(pts, float)

    class Bow(Extra):
        F = Frame(tuple(P[0]), tuple(P[-1]))

        def build(self, A, g):
            u, v = self.F.uv(np.c_[P, np.zeros(len(P))])
            line = LineString(np.c_[u, v])
            for z, h, out, col, rail in slabs:
                side = line.buffer(DEPTH + out, single_sided=True, join_style="mitre")
                side = max(getattr(side, "geoms", [side]), key=lambda g: g.area)
                ring = np.array(side.exterior.coords)[:-1]
                self.d.prism(METAL if h < 0.15 else STONE, ring, z - h, z, col, 2.0, bottom=True)
                if rail:
                    edge = line.offset_curve(DEPTH + out - 0.08, join_style="mitre")
                    e = np.array(edge.coords)
                    for a, b in zip(e[:-1], e[1:]):
                        ln = float(np.hypot(*(b - a)))
                        n = max(1, int(round(ln / 1.2)))
                        for i in range(n):
                            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                            fr = fc.Front(self.m, self.d, A, 1.0, 0, 0)
                            if rail == "iron":
                                fr.sheet(p, q, z, z + 0.95, A.cells["ferro"])
                            else:
                                for t in np.arange(0.5, 4) / 4:
                                    s = p + (q - p) * t
                                    self.d.tube(STONE, [self.F.W(*s, z), self.F.W(*s, z + 0.8)], 0.055, col, k=4)
                        top = LineString([a, b]).buffer(0.08, cap_style="flat")
                        self.d.prism(STONE if rail == "stone" else METAL, np.array(top.exterior.coords)[:-1], z + 0.8 if rail == "stone" else z + 0.92,
                                     z + 0.92 if rail == "stone" else z + 0.97, col if rail == "stone" else fc.IRON, 2.0, bottom=True)
    Bow.__name__ = name
    return Bow


def turret(name, c, drums, dome):
    """A round or many-sided turret: drums (r, z0, z1, sides, colour, atlas cell or None, window width, height), lowest
    first; dome (r, z, height, colour): half an egg with ribs, a ball and a spike."""
    class Turret(Extra):
        F = Frame(tuple(c), (c[0] + 1.0, c[1]))

        def build(self, A, g):
            d, W = self.d, self.F.W
            for r, z0, z1, n, col, cell, w, h in drums:
                a = np.arange(n) * 2 * math.pi / n + math.pi / n
                P = np.c_[r * np.cos(a), r * np.sin(a)]
                d.prism(PLASTER, P, z0, z1, kit.tint(col, kit.PLASTER_MEAN), 2.0)
                d.prism(STONE, P * (1 + 0.22 / r), z1 - 0.25, z1, (222, 218, 206), 2.0, bottom=True)
                if cell:
                    for i in range(n):
                        t = 2 * math.pi * (i + 1) / n
                        m, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
                        p = m * (r * math.cos(math.pi / n) + 0.03)
                        zz = z0 + (z1 - z0 - 0.25 - h) * 0.6
                        q = [W(*(p - e * w / 2), zz), W(*(p + e * w / 2), zz), W(*(p + e * w / 2), zz + h), W(*(p - e * w / 2), zz + h)]
                        d.quad(GLASS_CELL, q, (*m, 0), A.uv(cell), (255, 255, 255))
            r, z, H, col = dome
            n, k = 16, 6
            prof = [(r * math.cos(t) ** 0.8, z + H * math.sin(t)) for t in np.linspace(0, math.pi / 2 * 0.97, k)]
            for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
                for i in range(n):
                    t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                    m = (t0 + t1) / 2
                    P = [W(r0 * math.cos(t0), r0 * math.sin(t0), z0), W(r0 * math.cos(t1), r0 * math.sin(t1), z0),
                         W(r1 * math.cos(t1), r1 * math.sin(t1), z1), W(r1 * math.cos(t0), r1 * math.sin(t0), z1)]
                    shade = tuple(int(x * (0.94 if i % 2 else 1.0)) for x in col)
                    d.quad(METAL, P, (math.cos(m) * (z1 - z0), math.sin(m) * (z1 - z0), r0 - r1), [(0, 0), (1, 0), (1, 1), (0, 1)], shade)
            d.tube(METAL, [W(0, 0, z + H * 0.97), W(0, 0, z + H + 1.5)], 0.05, (70, 74, 74), k=5)
            d.blob(METAL, W(0, 0, z + H + 0.25), (0.22, 0.22, 0.25), col, np.random.default_rng(1), k=6)
    Turret.__name__ = name
    return Turret


# ------------------------------------------------------------------ pictures
def cells(A, rng):
    """The windows, doors, shutters and railings both parts use."""
    A.put("f_media", fc.window(120, 230, rng, frame=(204, 200, 188)))
    A.put("f_scura", fc.window(120, 230, rng, frame=(84, 72, 62), bars=2, sky=60))
    A.put("f_blu", fc.window(120, 250, rng, frame=(236, 236, 232), bars=2, sky=88))
    A.put("f_piccola", fc.window(110, 120, rng, frame=(204, 200, 188), bars=2, curtain=False))
    A.put("vetrina", boutique(300, 330, rng, (92, 88, 82)))
    A.put("vetrina_b", boutique(300, 330, rng, (28, 28, 30)))
    A.put("porta", fc.panel_door(200, 340, (58, 48, 42)))
    A.put("ferro", fc.ironwork())
    A.put("scura", dark(220, 330, rng))


def boutique(w, h, rng, frame):
    """The show window of a fashion shop: warm light, a back wall, figures and a table."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    g = Image.new("RGB", (w - 16, h - 40), (74, 68, 60))
    d = ImageDraw.Draw(g)
    W, H = g.size
    for y in range(H):
        t = 1.0 - y / H
        d.line([(0, y), (W, y)], fill=(int(70 + 96 * t), int(64 + 84 * t), int(56 + 62 * t)))
    d.rectangle([W * 0.36, H * 0.22, W * 0.66, H * 0.86], fill=(196, 180, 152))
    d.rectangle([0, H * 0.88, W, H], fill=(112, 100, 86))
    for x in range(20, W, 52):
        d.ellipse([x, 6, x + 12, 14], fill=(255, 246, 220))
    for cx, col in ((0.17, (52, 56, 74)), (0.51, (142, 60, 52)), (0.83, (222, 214, 200))):
        x, s = W * cx, H / 300
        d.ellipse([x - 9 * s, 78 * s, x + 9 * s, 102 * s], fill=(206, 184, 160))
        d.polygon([(x - 26 * s, 112 * s), (x + 26 * s, 112 * s), (x + 17 * s, 170 * s), (x + 27 * s, 226 * s), (x - 27 * s, 226 * s), (x - 17 * s, 170 * s)], fill=col)
        d.rectangle([x - 11 * s, 226 * s, x - 4 * s, 262 * s], fill=(66, 58, 52))
        d.rectangle([x + 4 * s, 226 * s, x + 11 * s, 262 * s], fill=(66, 58, 52))
    sky = kit.glass(W, H, rng, base=(60, 72, 84), sky=80)
    im.paste(Image.blend(g, sky.convert("RGB"), 0.24), (8, 32))
    d = ImageDraw.Draw(im)
    d.rectangle([w // 2 - 3, 32, w // 2 + 3, h - 8], fill=frame)
    return im


def dark(w, h, rng):
    """A recess: a dark hall with a lit back."""
    im = Image.new("RGBA", (w, h), (34, 34, 34, 255))
    d = ImageDraw.Draw(im)
    im.paste(kit.glass(w // 2, h // 2, rng, base=(46, 48, 48), sky=30), (w // 4, h // 2))
    d.rectangle([0, 0, w, h // 7], fill=(58, 56, 52))
    return im


def text(A, name, s, w, h, col, size, font=kit.INTER_B, sp=0, bg=(0, 0, 0, 0)):
    while kit.font(font, size).getlength(s) + sp * (len(s) - 1) > w - 6:      # letters() would cut what does not fit
        size -= 2
    A.put(name, kit.letters(s, w, h, bg, col + (255,), font, size, spacing=sp))


def atlas(rng, *fill):
    """A 2048 atlas filled by the functions; more pictures than it holds would show the wrong ones: refused."""
    A = kit.dr.Atlas(2048)
    for f in fill:
        f(A, rng)
    if A.y + A.row > A.S:
        raise ValueError(f"the atlas is too small: {A.y + A.row} of {A.S} rows")
    return A


def clear_trees(root, facades):
    """Trees of the level that stand in the fronts or inside the houses (OpenStreetMap's points are off by metres)."""
    lines = [(b.F, b.outline().bounds[2]) for b in (B() for B in facades) if hasattr(b, "push_back")]
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "tree_*.forest4.json")):
        L = [l for l in open(f).read().splitlines() if l.strip()]
        P = np.array([json.loads(l)["pos"] for l in L]).reshape(-1, 3)
        bad = np.zeros(len(L), bool)
        for F, ln in lines:
            u, v = F.uv(P)
            bad |= (u > -0.5) & (u < ln + 0.5) & (v > -5.0) & (v < 2.4)
        if bad.any():
            _replace(f, "\n".join(l for l, b in zip(L, bad) if not b) + "\n")
            n += int(bad.sum())
    print(f"lugano_riva: {n} trees in the fronts of the houses taken away", flush=True)
    return n


def riva_step(root, report=None):
    if not luoghi.places("lugano"):
        print("lugano_riva: not in this build, nothing done", flush=True)
        return 0
    import lugano_manzoni
    import lugano_vela
    part = lambda k: report and str(report).replace(".json", f"_{k}.json")
    lugano_vela.vela_step(root, part("vela"))
    lugano_manzoni.manzoni_step(root, part("manzoni"))
    clear_trees(root, lugano_vela.FACADES + lugano_manzoni.FACADES)
    return 0


if __name__ == "__main__":
    sys.exit(riva_step(sys.argv[1]))
