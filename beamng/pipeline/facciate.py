"""Facades in relief on the survey's own buildings, drawn by hand from photos (Lugano, 2026-12-23).

The town's 3D buildings (swissBUILDINGS3D) have the right shape and roof; what makes a known house unrecognisable is its
front. So the shell of the level stays (kit.run_step's KEEP_WALLS) and a new front of real geometry stands before it:
a wall DEPTH m thick with its openings cut out (reveals, glass at the back), and on it pilasters, cornices, window
surrounds, shutters, balconies, balustrades. What the automatic steps hung on the old front (shutters, shop fronts) goes.

Frame of a facade: u along the wall from `a` to `b` with the outside on the LEFT (v out of the wall), z absolute. Seen
from the street u runs from right to left: Front.x(share) takes the share of the width from the viewer's left.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from PIL import Image, ImageDraw
import bng
import case_kit as kit
from case_kit import Frame, PLASTER, PLASTER_MEAN, tint
from config import LEVEL_NAME

DEPTH = 0.32             # m: the new wall in front of the old one
PUSH_MAX, PUSH_END = 0.9, 0.6   # m: how far out, and past the ends, a wall of the level is moved back to the facade line
GLASS = 0.07             # m: the panes, in front of the old wall and what is painted on it
STONE = "mp_kit_sasso"   # smooth stone, vertex coloured
RUST = "mp_kit_bugnato"  # rusticated blocks, vertex coloured
IRON = (38, 38, 40)


# ------------------------------------------------------------------ shapes in the (u, z) plane of a wall
def rect(u, z, w, h):
    return box(u - w / 2, z, u + w / 2, z + h)


def arch(u, z, w, h, k=9):
    """An opening w wide with a round head, h high in all."""
    r = w / 2
    a = np.linspace(0, math.pi, k)
    return Polygon([(u - r, z), (u + r, z), *[(u + r * math.cos(t), z + h - r + r * math.sin(t)) for t in a]])


def segment_arch(u, z, w, h, rise, k=7):
    """An opening with a flat arch: `rise` m from the springing to the crown."""
    t = np.linspace(-1, 1, k)
    return Polygon([(u - w / 2, z), (u + w / 2, z), *[(u - x * w / 2, z + h - rise * x * x) for x in t]])


def lunette(u, z, r, k=11):
    a = np.linspace(0, math.pi, k)
    return Polygon([(u + r * math.cos(t), z + r * math.sin(t)) for t in a])


def around(shape, w, foot=False):
    """The frame w wide round an opening; without `foot` it stops at the sill."""
    out = shape.buffer(w, join_style="mitre", quad_segs=2)
    if not foot:
        u0, z0, u1, _ = shape.bounds
        out = out.intersection(box(u0 - 9, z0, u1 + 9, z0 + 99))
    return out.difference(shape)


class Front:
    """Draws one facade: m the solid mesh, d the decor without collision, A the atlas."""

    def __init__(self, m, d, A, L, z0, z1):
        self.m, self.d, self.A, self.L, self.z0, self.z1 = m, d, A, L, z0, z1

    def x(self, share):
        return self.L * (1.0 - share)

    def plate(self, mesh, mat, poly, v, col, tile=2.0):
        """A shape of the (u, z) plane as a face looking out at v."""
        for g in getattr(poly, "geoms", [poly]):
            if g.geom_type != "Polygon" or g.area < 1e-4:
                continue
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                P = np.array(t.exterior.coords)[:3]
                mesh.tri(mat, [mesh.F.W(p[0], v, p[1]) for p in P], (*mesh.F.N, 0),
                         [(-p[0] / tile, p[1] / tile) for p in P], col)

    def rim(self, mesh, mat, ring, v0, v1, col, inward, tile=2.0, skip_z=None):
        """The faces between v0 and v1 along a closed ring of (u, z) points."""
        P = np.asarray(ring, float)
        ccw = shapely.LinearRing(P).is_ccw
        for a, b in zip(P[:-1], P[1:]):
            e = b - a
            n = np.array([e[1], -e[0]]) if ccw else np.array([-e[1], e[0]])
            ln = np.hypot(*n)
            if ln < 1e-4 or (skip_z is not None and max(a[1], b[1]) < skip_z):
                continue
            n = n / ln * (-1 if inward else 1)
            mesh.quad(mat, [mesh.F.W(a[0], v0, a[1]), mesh.F.W(b[0], v0, b[1]), mesh.F.W(b[0], v1, b[1]),
                            mesh.F.W(a[0], v1, a[1])], (*(n[0] * mesh.F.T), n[1]),
                      [(0, 0), (ln / tile, 0), (ln / tile, (v1 - v0) / tile), (0, (v1 - v0) / tile)], col)

    def relief(self, poly, v0, v1, col, mat=STONE, mesh=None, tile=2.0):
        """A shape standing out of the wall from v0 to v1."""
        mesh = mesh or self.d
        self.plate(mesh, mat, poly, v1, col, tile)
        for g in getattr(poly, "geoms", [poly]):
            if g.geom_type != "Polygon":
                continue
            for i, r in enumerate((g.exterior, *g.interiors)):
                self.rim(mesh, mat, r.coords, v0, v1, col, inward=i > 0, tile=tile)

    def wall(self, z0, z1, col, mat=PLASTER, holes=(), u0=0.0, u1=None, v=DEPTH, reveal=None, tile=2.0):
        """The wall between z0 and z1 with its openings: [(shape, atlas cell or None)]."""
        u1 = self.L if u1 is None else u1
        c = tint(col, PLASTER_MEAN) if mat == PLASTER else col
        rc = tint(reveal, PLASTER_MEAN) if reveal and mat == PLASTER else reveal or c
        body = box(u0, z0, u1, z1)
        cuts = [h for h, _ in holes]
        self.plate(self.m, mat, body.difference(shapely.unary_union(cuts)) if cuts else body, v, c, tile)
        for u, s in ((u0, -1), (u1, 1)):                     # the ends of the wall
            self.m.face(mat, (u, 0, z0), (u, v, z0), (u, v, z1), (u, 0, z1), (s, 0, 0), c, tile)
        for h, cell in holes:
            self.rim(self.m, mat, h.intersection(body).exterior.coords, GLASS, v, rc, inward=True)
            if cell:
                self.pane(h, cell)

    def pane(self, h, cell):
        a, b, c, e = h.bounds
        self.d.picture("mp_kit_atlas", (a + c) / 2, 0.0, b, c - a, e - b, "+v", self.A, cell, off=GLASS)

    def band(self, z, h, out, col, u0=None, u1=None, v=DEPTH, mat=STONE):
        """A string course or one step of a cornice, `out` m proud of the wall, round the corners too."""
        self.d.box(mat, -out if u0 is None else u0, self.L + out if u1 is None else u1, 0.0, v + out, z, z + h, col, 2.0,
                   skip=("-v",))

    def cornice(self, z, h, out, col, u0=None, u1=None, dentil=0.0, v=DEPTH):
        """Three steps growing outwards up to z + h, with brackets every `dentil` m under the top one."""
        self.band(z, h * 0.3, out * 0.25, col, u0, u1, v)
        self.band(z + h * 0.3, h * 0.35, out * 0.45, col, u0, u1, v)
        self.band(z + h * 0.65, h * 0.35, out, col, u0, u1, v)
        if dentil:
            a, b = 0.0 if u0 is None else u0, self.L if u1 is None else u1
            n = max(2, int((b - a) / dentil))
            for u in np.linspace(a + dentil / 2, b - dentil / 2, n):
                self.d.box(STONE, u - dentil * 0.18, u + dentil * 0.18, v, v + out * 0.85, z + h * 0.35, z + h * 0.66, col, 2.0,
                           skip=("-v", "+z"))

    def quoins(self, z0, z1, col, us, w=0.7, h=0.45, out=0.06):
        """Corner stones, long and short in turn."""
        for u, s in us:
            for i in range(int((z1 - z0) / h)):
                ww = w if i % 2 else w * 0.62
                a, b = sorted((u, u + s * ww))
                self.d.box(STONE, a, b, DEPTH, DEPTH + out, z0 + i * h + 0.02, z0 + (i + 1) * h - 0.02, col, 2.0, skip=("-v",))

    def surround(self, h, col, w=0.18, out=0.07, sill=0.12, hat=None):
        """Window frame of stone with a sill; hat: 'flat' (a little cornice) or 'tri' / 'curve' (a small pediment)."""
        self.relief(around(h, w), DEPTH - 0.01, DEPTH + out, col)
        a, b, c, e = h.bounds
        if sill:
            self.d.box(STONE, a - w - 0.08, c + w + 0.08, DEPTH, DEPTH + out + 0.12, b - sill, b, col, 2.0, skip=("-v",))
        if hat:
            t, m, r = e + w, (a + c) / 2, (c - a) / 2 + w + 0.12
            self.d.box(STONE, m - r, m + r, DEPTH, DEPTH + out + 0.14, t + 0.1, t + 0.22, col, 2.0, skip=("-v",))
            if hat == "tri":
                self.relief(Polygon([(m - r, t + 0.22), (m + r, t + 0.22), (m, t + 0.22 + r * 0.45)]), DEPTH, DEPTH + out + 0.12, col)
            if hat == "curve":
                k = np.linspace(-1, 1, 7)
                self.relief(Polygon([*[(m + x * r, t + 0.22 + 0.32 * (1 - x * x)) for x in k]]), DEPTH, DEPTH + out + 0.12, col)

    def shutters(self, h, cell, w=None):
        """Two open louvred shutters beside a window."""
        a, b, c, e = h.bounds
        w = w or (c - a) / 2
        for u in (a - w / 2 - 0.03, c + w / 2 + 0.03):
            self.d.box("mp_kit_metal", u - w / 2, u + w / 2, DEPTH, DEPTH + 0.05, b, e, (96, 98, 98), skip=("-v", "+v"))
            self.d.picture("mp_kit_atlas", u, DEPTH, b, w, e - b, "+v", self.A, cell, off=0.05)

    def iron_balcony(self, u, z, w, out=0.75, h=0.95, slab=(190, 186, 176), flowers=False, cell="ferro"):
        """A stone slab on two brackets with a wrought iron railing (cut-out pictures seen from both sides)."""
        v0, v1 = DEPTH, DEPTH + out
        self.d.box(STONE, u - w / 2, u + w / 2, v0, v1, z - 0.16, z, slab, 2.0, skip=("-v",))
        for s in (-1, 1):
            x = u + s * (w / 2 - 0.25)
            self.d.box(STONE, x - 0.09, x + 0.09, v0, v0 + out * 0.65, z - 0.42, z - 0.16, slab, 2.0, skip=("-v", "+z"))
        ub = self.A.cells[cell]
        n = max(1, int(round(w / 1.2)))
        for i in range(n):
            self.sheet((u - w / 2 + i * w / n, v1 - 0.04), (u - w / 2 + (i + 1) * w / n, v1 - 0.04), z, z + h, ub)
        for x in (u - w / 2 + 0.04, u + w / 2 - 0.04):
            self.sheet((x, v0), (x, v1 - 0.04), z, z + h, ub)
        self.d.box("mp_kit_metal", u - w / 2, u + w / 2, v1 - 0.07, v1 - 0.01, z + h - 0.03, z + h + 0.02, IRON)
        if flowers:
            self.flowers(u, z + h * 0.35, w, v1 + 0.04, h * 0.8)

    def sheet(self, a, b, z0, z1, uvbox):
        """A cut-out picture on an upright quad, seen from both sides."""
        x0, y0, x1, y1 = uvbox
        uv = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        P = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
        t = np.subtract(b, a)
        self.d.face("mp_kit_ferro", *P, (-t[1], t[0], 0), (255, 255, 255), uvs=uv)

    def flowers(self, u, z, w, v, h=0.45):
        """Geraniums along a railing or a window sill."""
        for i in range(max(1, int(round(w / 1.0)))):
            n = max(1, int(round(w / 1.0)))
            c = u - w / 2 + (i + 0.5) * w / n
            self.d.box("mp_kit_fiori", c - w / n / 2, c + w / n / 2, v - 0.12, v + 0.14, z, z + h, (255, 255, 255), 1.0)

    def balustrade(self, u0, u1, z, h, v, col, step=0.24):
        self.d.box(STONE, u0, u1, v - 0.1, v + 0.1, z, z + 0.1, col, 2.0)
        self.d.box(STONE, u0, u1, v - 0.11, v + 0.11, z + h - 0.12, z + h, col, 2.0)
        for u in np.arange(u0 + step / 2, u1, step):
            for za, zb, r in ((0.1, 0.45, 0.065), (0.45, h - 0.12, 0.045)):
                self.d.tube(STONE, [self.d.F.W(u, v, z + za), self.d.F.W(u, v, z + zb)], r, col, k=5)

    def pilaster(self, u, z0, z1, w, col, out=0.12, cap=(196, 190, 178), round_=False):
        if round_:
            self.d.tube(STONE, [self.d.F.W(u, DEPTH + out * 0.6, z0 + 0.4), self.d.F.W(u, DEPTH + out * 0.6, z1 - 0.75)], w / 2, col, k=12)
        else:
            self.d.box(STONE, u - w / 2, u + w / 2, DEPTH, DEPTH + out, z0 + 0.4, z1 - 0.75, col, 2.0, skip=("-v",))
        e = out + (w / 2 if round_ else 0.0)
        self.d.box(STONE, u - w / 2 - 0.1, u + w / 2 + 0.1, DEPTH, DEPTH + e + 0.1, z0, z0 + 0.4, cap, 2.0, skip=("-v",))
        for k, (a, b, g) in enumerate(((0.75, 0.42, 0.04), (0.42, 0.14, 0.12), (0.14, 0.0, 0.2))):      # the capital
            self.d.box(STONE, u - w / 2 - g, u + w / 2 + g, DEPTH, DEPTH + e + g, z1 - a, z1 - b, cap, 2.0, skip=("-v",))

    def figure(self, u, v, z, h, col=(206, 203, 196)):
        """A standing statue: plinth, robe, shoulders, head."""
        W, d = self.d.F.W, self.d
        rng = np.random.default_rng(int(abs(u) * 100))
        d.box(STONE, u - 0.32 * h / 2, u + 0.32 * h / 2, v - 0.25, v + 0.25, z, z + 0.08 * h, col, 2.0)
        d.tube(STONE, [W(u, v, z + 0.08 * h), W(u, v, z + 0.55 * h)], 0.13 * h, col, k=8)
        d.blob(STONE, W(u, v, z + 0.66 * h), (0.16 * h, 0.12 * h, 0.19 * h), col, rng, k=6)
        d.blob(STONE, W(u, v, z + 0.92 * h), (0.065 * h, 0.065 * h, 0.085 * h), col, rng, k=6)

    def awning(self, u, z, w, out, col, drop=0.7, sign=None, v=DEPTH):
        """A sun blind over a shop front with its valance; sign: atlas cell on the valance."""
        d = self.d
        n = (0, drop, out)
        a, b = u - w / 2, u + w / 2
        P = [(a, v, z), (b, v, z), (b, v + out, z - drop), (a, v + out, z - drop)]
        d.face("mp_kit_tenda", *P, n, col)
        d.face("mp_kit_tenda", (a, v + out, z - drop - 0.28), (b, v + out, z - drop - 0.28), (b, v + out, z - drop), (a, v + out, z - drop),
               (0, 1, 0), col)
        if sign:
            d.picture("mp_kit_cut", u, v + out, z - drop - 0.26, min(w * 0.7, 3.4), 0.24, "+v", self.A, sign, off=0.02)

    def sign(self, cell, u, z, w, h, v=DEPTH, mat="mp_kit_cut"):
        self.d.picture(mat, u, v, z, w, h, "+v", self.A, cell, off=0.05)


def building(name, a, b, z0, z1, draw, keep_above=0.35, balconies=False):
    """The kit's building class of one facade. draw(front) puts everything on it. balconies: the
    level's wall has balconies or window frames in the shell itself, take them off."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))

    class Facade:
        F = Frame(tuple(a), tuple(b))
        KEEP_WALLS = True
        ZLO, ZHI = z0 - 1.5, z1 - keep_above

        def outline(self):
            return box(-0.2, -0.5, L + 0.2, 2.2)

        def push_back(self, V, wall):
            """The level's wall vertices V (n,3) of this house that stand out of the facade line, moved back onto it:
            the walls of a rebuilt zone can lie half a metre further out than the ones the facade was measured on
            (Lugano 2026-12-23: the old front of the Palazzo Civico stood before the new one). wall: (n,) bool,
            the vertices of walls only (no roof). Returns the moved copy, or None when nothing stands out."""
            u, v = self.F.uv(V)
            k = (wall & (u > -PUSH_END) & (u < L + PUSH_END) & (v > 0.0) & (v < PUSH_MAX)
                 & (V[:, 2] > z0 - 4.0) & (V[:, 2] < z1 + 1.5))
            if not k.any():
                return None
            out = V.copy()
            out[k, :2] -= v[k, None] * self.F.N
            return out

        def build(self, A, g):
            draw(Front(self.m, self.d, A, L, z0, z1))

    if balconies:
        Facade.shell_outline = lambda self: box(-0.1, 0.05, L + 0.1, 2.4)
    Facade.__name__ = name
    return Facade


# ------------------------------------------------------------------ pictures
def window(w, h, rng, frame=(116, 98, 78), bars=3, curtain=True, sky=70):
    """A casement window, 100 px a metre, the sky in its panes."""
    im = Image.new("RGBA", (w, h), frame + (255,))
    b = 6
    g = kit.glass(w - 2 * b, h - 2 * b, rng, base=(46, 58, 72), sky=sky)
    if curtain:
        k = ImageDraw.Draw(g)
        cw = int(g.size[0] * 0.2)
        for x in (0, g.size[0] - cw):
            k.rectangle([x, 0, x + cw, g.size[1]], fill=(150, 152, 150))
            for i in range(x, x + cw, 6):
                k.line([(i, 0), (i, g.size[1])], fill=(128, 130, 130))
    im.paste(g, (b, b))
    d = ImageDraw.Draw(im)
    d.rectangle([w // 2 - 4, 0, w // 2 + 4, h], fill=frame)
    for i in range(1, bars):
        d.rectangle([0, h * i // bars - 2, w, h * i // bars + 2], fill=frame)
    return im


def fanlight(w, h, rng, frame=(116, 98, 78)):
    im = Image.new("RGBA", (w, h), frame + (255,))
    im.paste(kit.glass(w - 10, h - 10, rng, base=(50, 76, 104), sky=80), (5, 5))
    d = ImageDraw.Draw(im)
    for k in range(7):
        a = math.pi * k / 6
        d.line([(w / 2, h), (w / 2 + w * math.cos(a), h - w * math.sin(a))], fill=frame, width=4)
    for r in (0.25, 0.62):
        d.arc([w / 2 - w / 2 * r, h - w / 2 * r, w / 2 + w / 2 * r, h + w / 2 * r], 180, 360, fill=frame, width=4)
    return im


def louvre(w, h, col):
    im = Image.new("RGBA", (w, h), col + (255,))
    d = ImageDraw.Draw(im)
    dark, light = tuple(int(c * 0.66) for c in col), tuple(min(255, int(c * 1.12)) for c in col)
    for y in range(12, h - 10, 8):
        if abs(y - h // 2) > 8:
            d.line([(7, y), (w - 8, y)], fill=dark, width=3)
            d.line([(7, y + 3), (w - 8, y + 3)], fill=light, width=1)
    d.rectangle([0, 0, w - 1, h - 1], outline=dark, width=2)
    return im


def ironwork(w=240, h=190):
    """A panel of a wrought iron railing: bars, scrolls and two rails on a clear ground."""
    im = Image.new("RGBA", (w, h), IRON + (0,))
    d = ImageDraw.Draw(im)
    c = IRON + (255,)
    d.rectangle([0, 0, w, 9], fill=c)
    d.rectangle([0, h - 12, w, h], fill=c)
    d.rectangle([0, 34, w, 39], fill=c)
    for x in range(0, w, 60):
        d.rectangle([x, 0, x + 5, h], fill=c)
        for (cx, cy, r) in ((x + 20, 72, 14), (x + 46, 72, 12), (x + 32, 112, 18), (x + 20, 152, 14), (x + 46, 152, 12)):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=5)
        for i in range(3):
            d.ellipse([x + 9 + 17 * i, 13, x + 24 + 17 * i, 31], outline=c, width=4)
    return im


def shop(w, h, rng, frame=(52, 54, 56)):
    return kit.curtain_cell(w, h, rng, frame=frame, mull=2, trans=0.2, base=(48, 54, 58), sky=26, inside=kit.shop_inside)


def panel_door(w, h, col, leaves=2):
    im = Image.new("RGBA", (w, h), col + (255,))
    d = ImageDraw.Draw(im)
    dark, light = tuple(int(c * 0.6) for c in col), tuple(min(255, int(c * 1.25)) for c in col)
    lw = w // leaves
    for i in range(leaves):
        x = i * lw
        d.rectangle([x, 0, x + lw - 1, h - 1], outline=dark, width=3)
        for y0, y1 in ((0.06, 0.3), (0.35, 0.62), (0.67, 0.94)):
            d.rectangle([x + lw * 0.16, h * y0, x + lw * 0.84, h * y1], outline=dark, width=4)
            d.rectangle([x + lw * 0.16 + 5, h * y0 + 5, x + lw * 0.84 - 5, h * y1 - 5], outline=light, width=1)
    return im


def files(rng):
    """The kit's small textures and the ones of the facades."""
    out = kit.base_files(rng)
    n = 512                                                  # 2 m
    s = np.full((n, n), 236.0)
    yy, xx = np.mgrid[0:n, 0:n]
    coarse = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float)
    s += (coarse - 128) * 0.07 + rng.normal(0, 4.0, (n, n))
    out["sasso"] = Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))
    b = s.copy()                                             # blocks 1 x 0.5 m in running bond
    row = yy // 128
    x = (xx + (row % 2) * 128) % 256
    y = yy % 128
    edge = np.minimum(np.minimum(x, 255 - x), np.minimum(y, 127 - y))
    b += (rng.random((8, 8))[row, ((xx + (row % 2) * 128) // 256) % 8] - 0.5) * 12
    b = np.where(edge < 4, b * 0.55, np.where(edge < 8, b * 0.84, b))
    out["bugnato"] = Image.fromarray(np.clip(np.repeat(b[..., None], 3, -1), 0, 255).astype(np.uint8))
    f = Image.new("RGB", (256, 256), (44, 74, 34))           # 1 m of geraniums
    d = ImageDraw.Draw(f)
    for _ in range(900):
        px, py, r = int(rng.integers(0, 256)), int(rng.integers(0, 256)), int(rng.integers(3, 8))
        c = ((206, 44, 34), (188, 30, 40), (222, 84, 50), (70, 108, 46), (58, 92, 40))[int(rng.integers(0, 5))]
        for ox in (-256, 0, 256):
            for oy in (-256, 0, 256):
                d.ellipse([px + ox - r, py + oy - r, px + ox + r, py + oy + r], fill=c)
    out["fiori"] = f
    return out


def materials(group, rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    t = lambda k: f"{L}/t_{group}_{k}.png"
    return kit.materials(group, rel) + [
        bng.material(f"mp_{group}_sasso", color_map=t("sasso"), roughness=0.8, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_bugnato", color_map=t("bugnato"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_fiori", color_map=t("fiori"), roughness=0.9, ground_type="GRASS"),
        bng.material(f"mp_{group}_tenda", color_map=t("white"), roughness=0.85, vert_color=True, double_sided=True,
                     ground_type="GRASS"),
        bng.material(f"mp_{group}_ferro", color_map=t("atlas"), roughness=0.5, metallic=0.4, alpha_test=90, double_sided=True,
                     ground_type="METAL"),
    ]
