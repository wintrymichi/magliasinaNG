"""What the hand-made houses round Piazza Grande at Locarno share (2026-12-26, step "locarno_centro"): a house front whose old
wall goes away for good, the open arcades one can look and walk into (shops on the back wall, ceiling, paved floor), the shop
pictures, the names (all parodies) and the river cobbles.

facciate.building() leaves the survey's wall behind the new one: behind an open arch one would look at it. house() takes the
survey's front wall out (bellinzona_kit.Reskin) and the new one stands alone.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bng
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from case_kit import Frame, PLASTER
from buildings_mesh import WALL_TWO_SIDED
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch, rect, segment_arch
from locarno_castello import rubble
from lugano_riva import boutique

GRANITE, PALE, WHITE = (190, 188, 182), (214, 210, 202), (236, 232, 222)
CIOTTOLI = "mp_kit_ciottoli"                              # river cobbles between granite slabs
DEEP = 2.7                                                # m, how deep an arcade is
IN = -0.25                                                # the inner face of its piers


def frame_line(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))
    return a, b, L, Frame(tuple(a), tuple(b))


def house(name, a, b, z0, z1, draw, keep_above=0.35, ends=(0.0, 0.0), back=0.9):
    """The front on a->b (outside on the left). draw(front); front.g is the ground, front.G the paving in front of its middle.
    ends: how far past a and b the old wall is taken out as well."""
    a, b, L, F_ = frame_line(a, b)
    W = lambda u, v: F_.W(u, v, 0)[:2]

    class House(bk.Reskin):
        F = F_
        ZLO, ZHI = z0 - 1.5, z1 - keep_above
        poly = Polygon([W(-0.05 - ends[0], 0.6), W(L + 0.05 + ends[1], 0.6), W(L + 0.05 + ends[1], -back), W(-0.05 - ends[0], -back)])

        def outline(self):
            return box(-0.2, -0.5, L + 0.2, 2.2)

        @classmethod
        def takes(cls, c, mat):
            return super().takes(c, mat) & (c[:, 2] < z1 + 0.4) & (c[:, 2] > z0 - 6)

        def build(self, A, g):
            f = fc.Front(self.m, self.d, A, L, z0, z1)
            f.g = lambda u, v: float(g(*F_.W(u, v, 0)[:2]))
            f.G = max(f.g(L * s, DEPTH + 0.3) for s in (0.1, 0.3, 0.5, 0.7, 0.9)) + 0.03
            f.arcade = False
            draw(f)
            if not f.arcade:                                 # the glass is only drawn: without this one drives into the empty house
                f.plate(self.m, PLASTER, box(0, z0, L, min(z1, f.G + 4.2)), fc.GLASS - 0.05, (90, 88, 84))
    House.shell_outline = lambda self: box(-0.1, 0.05, L + 0.1, 2.4)
    House.__name__ = name
    return House


def corners(name, pts, z0, z1, draws, **kw):
    """house() along the corners pts (outside on the left), the new walls joined at the outer corners. None: leave a side."""
    P = [np.asarray(p, float) for p in pts]
    T = [(q - p) / np.hypot(*(q - p)) for p, q in zip(P[:-1], P[1:])]

    def ext(i, j):
        if not 0 <= j < len(T):
            return 0.0
        k, l = min(i, j), max(i, j)
        turn = math.asin(max(-1.0, min(1.0, T[k][0] * T[l][1] - T[k][1] * T[l][0])))
        if turn >= 0:
            return 0.0
        return (DEPTH if i < j else 0.0) if turn < -1.35 else DEPTH * math.tan(-turn / 2)
    return [house(f"{name}{i}", p - T[i] * ext(i, i - 1), q + T[i] * ext(i, i + 1), z0, z1, d, **kw)
            for i, (p, q, d) in enumerate(zip(P[:-1], P[1:], draws)) if d]


def inset(ring, d):
    """The corners of a closed outline (walked clockwise, the outside on the left) moved d m inwards."""
    P = np.asarray(ring, float)
    T = np.roll(P, -1, 0) - P
    T /= np.hypot(*T.T)[:, None]
    N = np.c_[T[:, 1], -T[:, 0]]                              # to the inside
    out = []
    for i, p in enumerate(P):
        k = 1.0 + float(N[i - 1] @ N[i])
        out.append(tuple(p + (N[i - 1] + N[i]) * d / k))
    return out


# ------------------------------------------------------------------ the arcade
def portico(f, z1, n, col, shops, spring=2.35, rise=None, pier=0.7, column=None, deep=DEEP, ring=None, wall_in=(214, 200, 170), kind="arch", u0=0.0, u1=None,
            open_ends=(False, False), signs=(), mat=PLASTER):
    """The ground floor of an arcaded house from u0 to u1 up to z1: n open arches `spring` m high to their springing, piers `pier`
    m wide (column: a round granite column with a square cap of this radius instead), the shops (atlas cells, from
    the viewer's left) on the back wall. signs: (cell, w, h) over the shops."""
    u1 = f.L if u1 is None else u1
    p = (u1 - u0 - pier) / n                                  # a full pier at both ends
    G, m, d = f.G, f.m, f.d
    f.arcade = True
    w = p - pier
    r = {"arch": w / 2, "segment": rise or w * 0.25, "rect": 0.0}[kind]
    mk = {"arch": lambda u: arch(u, G - 1.2, w, spring + r + 1.2, 11), "segment": lambda u: segment_arch(u, G - 1.2, w, spring + r + 1.2, r, 9),
          "rect": lambda u: rect(u, G - 1.2, w, spring + 1.2)}[kind]
    us = [u0 + pier / 2 + p * (i + 0.5) for i in range(n)]
    holes = [mk(u) for u in us]
    c = kit.tint(col, kit.PLASTER_MEAN) if mat == PLASTER else col
    body = box(u0, f.z0, u1, z1).difference(shapely.unary_union(holes))
    f.plate(m, mat, body, DEPTH, c)
    inner = kit.tint(wall_in, kit.PLASTER_MEAN)
    for g in getattr(body, "geoms", [body]):                 # the arcade's own side of the wall
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            P = np.array(t.exterior.coords)[:3]
            m.tri(PLASTER, [m.F.W(q[0], IN, q[1]) for q in P], (*(-m.F.N), 0), [(q[0] / 2, q[1] / 2) for q in P], inner)
    for h in holes:
        f.rim(m, mat, h.exterior.coords, IN, DEPTH, c, inward=True, skip_z=G - 1.1)
        if ring:
            zc = G + spring - (0.0 if kind != "rect" else 9)
            f.relief(h.buffer(0.2, join_style="mitre").difference(h).intersection(box(-9, zc, 999, z1)), DEPTH - 0.01, DEPTH + 0.05, ring)
    top = z1 - 0.12
    m.face(PLASTER, (u0, -deep, top), (u1, -deep, top), (u1, IN, top), (u0, IN, top), (0, 0, -1), inner)
    m.face(PLASTER, (u0, -deep, G - 1), (u1, -deep, G - 1), (u1, -deep, top), (u0, -deep, top), (0, 1, 0), inner)
    for u, s, o in ((u0, 1, open_ends[0]), (u1, -1, open_ends[1])):
        if not o:
            m.face(PLASTER, (u, -deep, G - 1), (u, IN, G - 1), (u, IN, top), (u, -deep, top), (s, 0, 0), inner)
    nu = max(2, int((u1 - u0) / 2.5))                        # the floor follows the ground, which rises towards the houses
    U, V = np.linspace(u0, u1, nu + 1), np.linspace(DEPTH + 0.02, -deep, 5)
    Z = np.array([[max(f.g(u, v) + 0.05, min(f.g(u, DEPTH) + 0.04, G)) for v in V] for u in U])
    for i in range(nu):
        for j in range(4):
            m.quad(STONE, [m.F.W(U[i], V[j], Z[i, j]), m.F.W(U[i + 1], V[j], Z[i + 1, j]), m.F.W(U[i + 1], V[j + 1], Z[i + 1, j + 1]), m.F.W(U[i], V[j + 1], Z[i, j + 1])],
                   (0, 0, 1), [(U[a] / 2, V[b] / 2) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], (176, 172, 164))
    fl = float(Z[:, -1].max())
    for i, u in enumerate(us[::-1]):                         # a shop behind every arch, from the viewer's left
        s = shops[i % len(shops)]
        if s:
            hs = min(2.75, top - fl - 0.35)
            d.picture("mp_kit_atlas", u, -deep, fl, p - 0.3, hs, "+v", f.A, s, off=0.03)
    for i, s in enumerate(list(signs)[::-1]):
        if s and s[0]:
            d.picture("mp_kit_cut", u0 + (u1 - u0) * (i + 0.5) / len(signs), -deep, min(top - 0.5, fl + 2.85), s[1], s[2], "+v", f.A, s[0], off=0.05)
    for i in range(n + 1):
        u, e = u0 + pier / 2 + p * i, i in (0, n)
        if column and not e:
            bk.lathe(d, STONE, u, (IN + DEPTH) / 2, [(column * 1.35, G - 0.5), (column * 1.35, G + 0.18), (column, G + 0.24), (column * 0.9, G + spring - 0.32),
                                                     (column * 1.2, G + spring - 0.24)], GRANITE, 10)
            d.box(STONE, u - pier * 0.56, u + pier * 0.56, IN - 0.05, DEPTH + 0.06, G + spring - 0.24, G + spring, GRANITE, 2.0)
        else:
            d.box(STONE, max(u0, u - pier / 2 - 0.03), min(u1, u + pier / 2 + 0.03), IN - 0.02, DEPTH + 0.05, G - 1, G + 0.55, GRANITE, 2.0)
            if kind != "rect":
                d.box(STONE, max(u0, u - pier / 2 - 0.06), min(u1, u + pier / 2 + 0.06), IN - 0.02, DEPTH + 0.06, G + spring - 0.16, G + spring, GRANITE, 2.0)
    return us


# ------------------------------------------------------------------ pictures
def cobbles(rng, n=1024, tile=4.0):
    """4 m of the square's paving: river pebbles of 6-12 cm in sand, grey, white, some rust and green; tiling."""
    k = 46
    cell = n / k
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    J = rng.uniform(-0.4, 0.4, (2, k, k)).astype(np.float32)
    A, S = rng.uniform(0, math.pi, (k, k)).astype(np.float32), rng.uniform(0.7, 1.0, (k, k)).astype(np.float32)
    ci, ri = (xx / cell).astype(int), (yy / cell).astype(int)
    d1, d2, key = np.full((n, n), 1e9, np.float32), np.full((n, n), 1e9, np.float32), np.zeros((n, n), np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            r, c = (ri + dy) % k, (ci + dx) % k
            x, y = xx - (ci + dx + 0.5 + J[0][r, c]) * cell, yy - (ri + dy + 0.5 + J[1][r, c]) * cell
            co, si = np.cos(A[r, c]), np.sin(A[r, c])
            q = np.hypot((x * co + y * si) * S[r, c], y * co - x * si)
            near = q < d1
            d2 = np.where(near, d1, np.minimum(d2, q))
            key, d1 = np.where(near, r * k + c, key), np.minimum(d1, q)
    t = np.clip((d2 - d1 - 1.5) / 6.0, 0, 1)
    pal = np.array([(168, 166, 160), (150, 148, 144), (188, 184, 174), (140, 142, 138), (172, 156, 138), (206, 202, 192), (128, 126, 124), (152, 156, 144)], np.float32)
    col = pal[rng.integers(0, len(pal), k * k)] + rng.normal(0, 7, (k * k, 1))
    im = col[key] * (0.72 + 0.34 * t[..., None])
    sand = np.array((128, 122, 110), np.float32) + rng.normal(0, 7, (n, n, 1))
    e = np.clip((d2 - d1) / 2.2, 0, 1)[..., None]
    return Image.fromarray(np.clip(im * e + sand * (1 - e) + rng.normal(0, 3, (n, n, 1)), 0, 255).astype(np.uint8))


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return fc.materials(group, rel) + [bng.material(f"mp_{group}_ciottoli", color_map=t("ciottoli"), roughness=0.9, vert_color=True, ground_type="COBBLESTONE"),
                                       bng.material(f"mp_{group}_pietrame", color_map=t("pietrame"), roughness=0.95, vert_color=True, ground_type="ASPHALT", extra=WALL_TWO_SIDED)]


def shared_textures(rng):
    return {**fc.files(rng), "ciottoli": cobbles(rng), "pietrame": rubble(rng)}


def interior(w, h, rng, wall, front):
    """A lit shop or bar at the back of the arcade behind its frame."""
    im = boutique(w, h, rng, front)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, int(h * 0.12)], fill=wall + (255,))
    return im


def market(w, h, rng):
    """Shelves behind a wide glass front."""
    im = Image.new("RGBA", (w, h), (226, 222, 210, 255))
    d = ImageDraw.Draw(im)
    for y in range(int(h * 0.22), int(h * 0.88), 26):
        for x in range(6, w - 10, 11):
            c = tuple(int(q) for q in rng.integers(60, 230, 3))
            d.rectangle([x, y, x + 8, y + 17], fill=c + (255,))
        d.line([(0, y + 19), (w, y + 19)], fill=(120, 116, 110, 255), width=3)
    d.rectangle([0, 0, w, int(h * 0.12)], fill=(236, 112, 34, 255))
    for x in range(0, w + 1, w // 3):
        d.rectangle([x - 4, 0, x + 4, h], fill=(70, 70, 72, 255))
    return im


def shared_cells(A, rng):
    A.put("f_media", fc.window(110, 210, rng, frame=(230, 228, 220)))
    A.put("f_scura", fc.window(100, 230, rng, frame=(70, 58, 50), bars=2, sky=60))
    A.put("f_grigia", fc.window(100, 180, rng, frame=(170, 168, 162), curtain=False, sky=62))
    A.put("f_loggia", fc.window(80, 170, rng, frame=(150, 146, 140), bars=2, curtain=False, sky=56))
    A.put("f_rolle", rollo(100, 200, (222, 220, 212), 0.55))
    A.put("g_rolle", rollo(100, 200, (236, 234, 228), 1.0))
    A.put("negozio_a", interior(280, 230, rng, (96, 74, 58), (60, 56, 52)))
    A.put("negozio_b", interior(280, 230, rng, (40, 42, 46), (30, 30, 32)))
    A.put("bar", interior(300, 230, rng, (120, 66, 46), (74, 48, 36)))
    A.put("super", market(300, 230, rng))
    A.put("porta", fc.panel_door(110, 220, (74, 50, 36)))
    A.put("g_verde", fc.louvre(56, 180, (142, 164, 140)))
    A.put("g_bruno", fc.louvre(56, 180, (116, 96, 74)))
    A.put("g_bianco", fc.louvre(56, 180, (214, 210, 198)))
    A.put("g_scuro", fc.louvre(56, 180, (66, 84, 70)))
    A.put("ferro", fc.ironwork())


def rollo(w, h, col, down):
    """A window behind its roller blind, let down to the share `down`."""
    im = Image.new("RGBA", (w, h), (70, 84, 96, 255))
    d = ImageDraw.Draw(im)
    e = int(h * down)
    for y in range(0, e, 7):
        d.rectangle([0, y, w, y + 5], fill=col + (255,))
        d.line([(0, y + 6), (w, y + 6)], fill=tuple(int(c * 0.72) for c in col) + (255,))
    d.rectangle([0, 0, w - 1, h - 1], outline=(196, 194, 188, 255), width=4)
    if down < 1:
        d.line([(w // 2, e), (w // 2, h)], fill=(226, 224, 216, 255), width=6)
    return im
