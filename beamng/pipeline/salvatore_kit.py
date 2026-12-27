"""What the hand-made places of Paradiso and of Monte San Salvatore share (2026-12-27, michi: "falli tutti", number 5 of the
second list; steps "san_salvatore" and "paradiso"): frames with an origin of their own, blocks of any outline with rows of
windows, the line of the funicular's track, riveted lattice girders, flag poles on a wall.

One frame per place: u = level x - ORIGIN x (east), v = level y - ORIGIN y (north), z absolute.
"""
import json
import math

import bng
import cadenazzo_kit as cz
import da_renato as dr
import facade_relief as fr
import generoso_kit as gg
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from config import LEVEL_NAME
from gottardo_case import Casa as _Casa
from gottardo_kit import METAL, PLASTER, SHEET, SMOOTH, hue
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import ATLAS, CUT, Side, pl, rect

TILES = "bld_roof_tegole"
gk.MEAN[TILES] = (187.0, 176.0, 167.0)                     # t_roof_tegole_b.color.png of the Ticino zones
gk.TILE.setdefault(TILES, 3.0)
TINTA = "mp_kit_tinta"                                    # the atlas picture times a vertex colour (glass, boards)
WOOD, CONCRETE, MASON, GLASS, PAVE = gg.WOOD, gg.CONCRETE, gg.MASON, gg.GLASS, gg.PAVE

# the track as the level has it: (x, y, z of the rail), from the foot to the top
LINE = [(5910.5, -48.0, 281.30), (5911.04, -56.0, 282.75), (5912.94, -80.0, 287.18), (5914.86, -104.0, 292.01), (5915.76, -116.0, 294.53),
        (5917.77, -140.0, 299.82), (5924.21, -212.0, 315.09), (5926.18, -236.0, 320.48), (5928.15, -260.0, 326.2), (5939.89, -404.0, 361.46),
        (5943.01, -440.0, 371.57), (5946.12, -476.0, 381.64), (5947.75, -500.0, 388.94), (5957.66, -620.0, 425.0), (5967.69, -740.0, 461.41),
        (5973.56, -812.0, 485.22)]
LINE2 = [(5984.75, -821.0, 489.85), (5983.25, -830.0, 492.6), (5982.05, -836.0, 494.5), (5980.3, -844.0, 497.8), (5979.67, -848.0, 499.33), (5976.31, -865.0, 506.33), (5971.26, -890.0, 518.92), (5964.45, -940.0, 544.77),
         (5966.29, -990.0, 570.36), (5976.67, -1040.0, 596.84), (5989.92, -1090.0, 623.67), (5996.62, -1140.0, 650.23), (5998.11, -1190.0, 676.38),
         (5999.68, -1290.0, 730.76), (6001.25, -1390.0, 787.31), (6003.08, -1490.0, 846.23), (6003.97, -1540.0, 876.6), (6004.1, -1546.0, 879.95), (6004.2, -1552.0, 882.95)]


def on_line(y, line=LINE):
    """(x, z of the rail) at the level's y."""
    L = np.array(line)[::-1]
    return float(np.interp(y, L[:, 1], L[:, 0])), float(np.interp(y, L[:, 1], L[:, 2]))


def way(y0, y1, line=LINE):
    """The frame of the track from y0 up to y1: u uphill along it, v to its left (east on the first section)."""
    return Frame((on_line(y0, line)[0], y0), (on_line(y1, line)[0], y1))


def place(origin, zlo, zhi):
    """The base classes of a place: Casa cuts the level's pieces inside its outline P, Cosa cuts nothing."""
    F_ = Frame(origin, (origin[0] + 1.0, origin[1]))

    class Casa(_Casa):
        F, ORIGIN, ZLO, ZHI = F_, origin, zlo, zhi
        GROW = 1.1

        def outline(self):
            return shapely.unary_union([Polygon(p).buffer(self.GROW) for p in (self.P, *self.MORE) if len(p)] + [Polygon(p) for p in self.OLD])

        def build(self, A, g):
            self.g = lambda u, v: g(u + origin[0], v + origin[1])
            self.world, self.A = g, A
            self.draw(self.m, self.d, A)

    class Cosa(Casa):
        AT = (0.0, 0.0)

        def outline(self):
            return shapely.Point(*uv(self.AT)[0]).buffer(0.05)

        def prop_outline(self):
            return self.outline()

    def uv(*pts):
        return [(p[0] - origin[0], p[1] - origin[1]) for p in pts]
    return Casa, Cosa, uv


# ------------------------------------------------------------------ walls and blocks
def windows(s, z, n, w, h, cell, a=0.0, b=1.0):
    """n openings w x h with their sill at z, evenly over the share a..b of the Side s."""
    return [(rect(s.L * (a + (b - a) * (i + 0.5) / n), z, w, h), cell[i % len(cell)] if isinstance(cell, (list, tuple)) else cell) for i in range(n)]


def shutters(d, s, ops, col, cells, frame=0.0, share=0.5, o=0.0):
    """Open shutters of panels at both sides of the openings whose picture is in `cells`."""
    for g, c in ops:
        if c not in cells:
            continue
        x0, z0, x1, z1 = g.bounds
        w = (x1 - x0) * share
        for a in (x0 - frame - w - 0.02, x1 + frame + 0.02):
            s.box(d, a, a + w, z0, z1, col, o + 0.075, o + 0.03, METAL)
            for q in np.linspace(z0 + 0.08, z1 - 0.08, 4)[:-1]:
                s.box(d, a + 0.07, a + w - 0.07, q, q + (z1 - z0) / 3 - 0.13, tuple(int(x * 0.8) for x in col), o + 0.083, o + 0.07, METAL)


def flat_block(m, d, A, P, z0, z1, col, openings=None, mat=PLASTER, roof=(150, 148, 142), parapet=0.4, edge=(214, 212, 206), reveal=0.2, skip=(), **kw):
    """A block with a flat roof: walls from z0 to z1, the gravel at z1 - parapet. openings: {side: [(outline, cell)]}."""
    S = gk.sides(P)
    for i, s in enumerate(S):
        if i not in skip:
            gk.wall(m, d, A, s, box(0, z0, s.L, z1), (openings or {}).get(i, []), col, mat, reveal=reveal, **kw)
    Q = Polygon(gk.ccw(P))
    inner = Q.buffer(-0.3, join_style="mitre")
    if inner.is_empty or parapet <= 0:
        sk.m_flat(m, "bld_roof_flat", Q, z1, roof, 4.0)
        return S
    sk.m_flat(m, "bld_roof_flat", inner, z1 - parapet, roof, 4.0)
    sk.m_flat(m, METAL, Q.difference(inner), z1, edge)
    for r in sk._polys(inner):
        m.ring(PLASTER, np.array(r.exterior.coords)[:-1], z1 - parapet, z1, pl(col), 4.0, inward=True)
    return S


def slab(m, geom, z, th, col, mat=METAL, under=None, tile=1.0):
    """A plate of any outline: its top at z, th thick."""
    for p in sk._polys(geom):
        P = shapely.geometry.polygon.orient(p)
        sk.m_flat(m, mat, P, z, hue(mat, col), tile)
        sk.m_flat(m, mat, P, z - th, hue(mat, under or col), tile, up=False)
        for r, inward in ((P.exterior, False), *((r, True) for r in P.interiors)):
            Q = np.array(shapely.Polygon(r).exterior.coords)[:-1]
            m.ring(mat, Q, z - th, z, hue(mat, col), max(tile, 1.0), inward=inward)


def glass_rail(m, d, pts, z, h=1.05, glass=(150, 196, 190), rail=(196, 200, 202), post=0.0):
    """Panes of glass (or thin panels) along frame points with a hand rail."""
    for a, b in zip(pts[:-1], pts[1:]):
        s, r = Side(a, b), Side(b, a)
        for q in (s, r):
            q.panel(m, GLASS, box(0.02, z + 0.06, q.L - 0.02, z + h - 0.05), glass, 0.01)
        s.box(m, 0, s.L, z + h - 0.05, z + h, rail, 0.03, -0.03, METAL)
        if post:
            for x in np.linspace(0, s.L, max(2, int(round(s.L / post)) + 1)):
                s.box(d, x - 0.025, x + 0.025, z, z + h, rail, 0.03, -0.03, METAL)


def bars_rail(m, d, pts, z, h=1.05, col=(60, 62, 64), step=0.0, posts=2.0, k=3):
    """A railing: posts, a hand rail, k thin rails, or upright bars every `step`. z: a number or z(u, v)."""
    zf = z if callable(z) else (lambda u, v: z)
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        s = Side(a, b)
        n = max(1, int(round(s.L / posts)))
        X = np.linspace(0, s.L, n + 1)
        Z = [zf(*s.uv(x)) for x in X]
        for x, q in zip(X, Z):
            s.box(m, x - 0.025, x + 0.025, q - 0.15, q + h, col, 0.025, -0.025, METAL)
        for i in range(n):
            for q, w in [(h, 0.05)] + [(h * (j + 1) / (k + 1), 0.022) for j in range(k if not step else 1)]:
                g = Polygon([(X[i], Z[i] + q - w), (X[i + 1], Z[i + 1] + q - w), (X[i + 1], Z[i + 1] + q), (X[i], Z[i] + q)])
                s.plate(m if q == h else d, g, col, -0.02, 0.02, METAL)
        if step:
            for x in np.arange(step / 2, s.L, step):
                q = float(np.interp(x, X, Z))
                s.box(d, x - 0.009, x + 0.009, q + 0.08, q + h - 0.04, col, 0.009, -0.009, METAL)


def steps(m, s, a, b, ztop, n, rise=0.17, tread=0.3, col=(186, 184, 176), nose=None, mat=SMOOTH, foot=0.6):
    """n steps before the Side s from a to b, the uppermost at ztop; nose: the colour of the edge of each tread."""
    for i in range(n):
        zt, o = ztop - i * rise, (i + 1) * tread
        x = i * tread * 0.55
        s.box(m, a - x, b + x, ztop - n * rise - foot, zt, hue(mat, col), o, o - tread if i else 0.0, mat)
        if nose:
            s.box(m, a - x - 0.03, b + x + 0.03, zt, zt + 0.035, hue(mat, nose), o + 0.03, o - tread if i else 0.0, mat)


def flagstaff(d, A, s, x, z, cell, L=1.6, w=0.85, h=1.15, tilt=40.0, o=0.0, turn=0.0, col=(196, 198, 200)):
    """A staff that leans out of the Side s at (x, z), its flag hanging from the upper part."""
    e = np.array([s.n[0] + turn * s.d[0], s.n[1] + turn * s.d[1]])
    e = e / np.hypot(*e)
    c, q = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    p = np.array(s.uv(x, o))
    W = d.F.W
    top = p + e * L * c
    d.tube(METAL, [W(*p, z), W(*top, z + L * q)], 0.018, col, 5)
    d.blob(METAL, W(*top, z + L * q), (0.035, 0.035, 0.035), (212, 190, 110), np.random.default_rng(0), 5)
    a, b = p + e * L * c * 0.42, p + e * L * c * 0.97            # the cloth: from the staff straight down, a little gathered
    za, zb = z + L * q * 0.42, z + L * q * 0.97
    t = A.uv(cell)
    side = np.array([-e[1], e[0]])
    n = 3
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        k0, k1 = 0.09 * math.sin(f0 * 5.0), 0.09 * math.sin(f1 * 5.0)
        P0, P1 = a + (b - a) * f0 + side * k0, a + (b - a) * f1 + side * k1
        z0, z1 = za + (zb - za) * f0, za + (zb - za) * f1
        (u0, v0), (u1, v1) = t[0], t[2]
        X = lambda f, g: (u0 + (u1 - u0) * f, v0 + (v1 - v0) * g)
        d.face("mp_kit_cloth", (*P0, z0 - h), (*P1, z1 - h), (*P1, z1), (*P0, z0), (*side, 0), (255, 255, 255), uvs=[X(f0, 0), X(f1, 0), X(f1, 1), X(f0, 1)])


# ------------------------------------------------------------------ steel
def beam(m, p, q, w, h, col, mat=METAL):
    """A straight bar of a rectangular section between two frame points (u, v, z)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    t = (q - p) / np.linalg.norm(q - p)
    side = np.cross(t, (0, 0, 1.0))
    side = side / np.linalg.norm(side) if np.linalg.norm(side) > 1e-3 else np.array([1.0, 0.0, 0.0])
    up = np.cross(side, t)
    c = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    P = lambda b, x: tuple(b + side * x[0] + up * x[1])
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        n = side * (a[0] + b[0]) + up * (a[1] + b[1])
        n = n / np.linalg.norm(n)
        _plain(m, mat, [P(p, a), P(q, a), P(q, b), P(p, b)], n, col)
    for e, n in ((p, -t), (q, t)):
        _plain(m, mat, [P(e, x) for x in c], n, col)


def _plain(m, mat, Q, n, col):
    xy = n[0] * m.F.T + n[1] * m.F.N
    m.quad(mat, [m.F.W(*x) for x in Q], (xy[0], xy[1], n[2]), [(0, 0), (1, 0), (1, 1), (0, 1)], hue(mat, col))


def lattice(m, d, X, zt, v, depth, col, chord=0.2, web=0.09, cross=True):
    """One side of a riveted lattice girder in the plane v: nodes at the X with the upper chord at zt(x)."""
    hi, lo = [(x, v, zt(x)) for x in X], [(x, v, zt(x) - depth) for x in X]
    for a, b in ((hi[0], hi[-1]), (lo[0], lo[-1])):
        pts = hi if a is hi[0] else lo
        for p, q in zip(pts[:-1], pts[1:]):
            beam(m, p, q, chord * 0.8, chord, col)
    for i in range(len(X)):
        beam(d, lo[i], hi[i], web, web, col)
        if i + 1 < len(X):
            beam(d, lo[i], hi[i + 1], web, web, col)
            if cross:
                beam(d, hi[i], lo[i + 1], web, web * 0.8, col)


def lattice_pier(m, d, c, z0, z1, w0, w1, col, step=1.7, leg=0.2):
    """A pier of four lattice legs: w0 wide at the foot, w1 at the head (u, v); c its middle."""
    n = max(2, int(round((z1 - z0) / step)))
    Z = np.linspace(z0, z1, n + 1)
    at = lambda k, z: (c[0] + k[0] * (w0[0] + (w1[0] - w0[0]) * (z - z0) / (z1 - z0)) / 2, c[1] + k[1] * (w0[1] + (w1[1] - w0[1]) * (z - z0) / (z1 - z0)) / 2, z)
    K = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for k in K:
        beam(m, at(k, z0), at(k, z1), leg, leg, col)
    for i in range(4):
        a, b = K[i], K[(i + 1) % 4]
        for j, (za, zb) in enumerate(zip(Z[:-1], Z[1:])):
            beam(d, at(a, zb), at(b, zb), 0.07, 0.07, col)
            p, q = (a, b) if j % 2 else (b, a)
            beam(d, at(p, za), at(q, zb), 0.07, 0.07, col)
    m.box(CONCRETE, c[0] - w0[0] / 2 - 0.5, c[0] + w0[0] / 2 + 0.5, c[1] - w0[1] / 2 - 0.5, c[1] + w0[1] / 2 + 0.5, z0 - 2.5, z0 + 0.15, hue(CONCRETE, (170, 166, 156)), 4.0, skip=("-z",))


# ------------------------------------------------------------------ what the level has in the way
def take_out(root, group, area, rule):
    """Takes the triangles rule(centres, material) out of the shapes of MissionGroup/<group> near `area`; their number."""
    zi, n = bng.LevelFiles(root), 0
    import os
    for f in zi.namelist():
        if not f.endswith("items.level.json") or f"/MissionGroup/{group}/" not in f:
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if o.get("class") != "TSStatic" or not sn.startswith("levels/") or not sn.endswith(".dae") or sn not in zi.NameToInfo or area.distance(shapely.Point(pos[:2])) > 900.0:
                continue
            text = zi.read(sn).decode("utf-8")
            W = fr.parse_near(text)[0] + pos
            if not shapely.contains_xy(area, W[:, 0], W[:, 1]).any():
                continue
            text, k, _ = dr.rewrite_dae(text, pos, rule, by_mat=True)
            if k:
                p = os.path.join(root, *sn.split("/"))
                with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as h:
                    h.write(text)
                os.replace(p + ".tmp", p)
                n += k
    return n


# ------------------------------------------------------------------ files
KEYS = {"gneis", "doghe", "cemento", "opus", "conci", "muro", "scaglie", "sasso"}


def files_of(A, rng, keep=("doghe", "cemento", "sasso", "muro")):
    """The texture files of a group; keep: which of the larger ones it needs (each is a file of its own on the card)."""
    out = gg.files_of(A, rng)
    for k in KEYS - set(keep):
        out.pop(k, None)
    return out


def materials_of(keep=("doghe", "cemento", "sasso", "muro")):
    def materials(group, rel):
        t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
        drop = tuple(f"mp_{group}_{k}" for k in KEYS - set(keep))
        out = [x for x in gg.materials(group, rel) if x["name"] not in drop]
        have = {x["name"] for x in out}
        for name, kw in (("tinta", dict(color_map=t + "atlas.png", roughness=0.35, vert_color=True, ground_type="METAL")),):
            if f"mp_{group}_{name}" not in have:
                out.append(bng.material(f"mp_{group}_{name}", **kw))
        return out
    return materials


__all__ = ["ATLAS", "CUT", "METAL", "PLASTER", "SHEET", "SMOOTH", "TILES", "WOOD", "CONCRETE", "MASON", "GLASS", "PAVE", "Side", "box", "rect", "pl", "hue",
           "LineString", "Polygon", "cz", "gk", "sk", "gg"]
