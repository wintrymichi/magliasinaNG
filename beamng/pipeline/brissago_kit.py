"""What the pieces of the Brissago islands share (step "brissago"; 2026-12-27, michi: "vai falli tutti", number 11 of the second list):
frames laid on the measured corners, raised floors with their retaining walls, stone balustrades, urns, leaves, the drawn pictures.

Every piece has a frame of its own (framed()): u along its front, v to the left of it, z absolute; the lake stands at 193.4.
"""
import contextlib
import math

import bng
import cadenazzo_kit as cz
import case_kit as ck
import facciate as fc
import generoso_kit as gg
import gottardo_kit as gk
import lavertezzo_kit as lk
import numpy as np
import salvatore_kit as sv
import shapely
import stazioni_kit as sk
from bellinzona_kit import lathe, statue
from breno import Frame
from case_kit import SERIF
from config import LEVEL_NAME
from foppa_kit import _to_mean
from PIL import Image, ImageDraw
from salvatore_kit import ATLAS, CUT, MASON, METAL, PLASTER, SMOOTH, WOOD, Polygon, Side, box, hue, pl
from shapely.geometry import LineString

LAKE = 193.4
GRASS, GHIAIA, WATER, TENDA = "mp_rb_grass", "mp_path_gravel", "mp_osm_fountain_water", "mp_kit_tenda"      # the first three are the level's own
ACQUA = "mp_kit_acqua"                                                        # clear water over the floor of the bath
gk.TILE.update({GRASS: 2.0, GHIAIA: 3.0})
GREY, PALE, SHUT = (150, 152, 147), (190, 186, 176), (146, 158, 162)         # the villa's stone, the garden's stone, the shutters
DRY = (150, 142, 128)
IRON = (44, 46, 48)
CREAM = (240, 232, 214)
KEEP = ("cemento", "sasso", "muro", "doghe")
_Casa, _Cosa, _ = sv.place((-10590.0, 15500.0), 189.0, 226.0)


def framed(o, a):
    """(Casa, Cosa, uv) of a frame from the level point o towards a: Casa cuts what the level has inside its outline, Cosa cuts nothing."""
    F_ = Frame(o, a)

    def build(self, A, g):
        self.g = lambda u, v: float(g(*F_.W(u, v, 0)[:2]))
        self.world, self.A = g, A
        self.draw(self.m, self.d, A)

    def uv(*pts):
        return [tuple(float(x) for x in F_.uv(p)) for p in pts]

    def spot(self):
        return shapely.Point(*self.AT).buffer(0.05)
    casa = type("Casa", (_Casa,), {"F": F_, "build": build})
    cosa = type("Cosa", (_Cosa,), {"F": F_, "build": build, "AT": (0.0, 0.0), "outline": spot, "prop_outline": spot})
    return casa, cosa, uv


@contextlib.contextmanager
def onto(m, a, b):
    """The mesh m drawn in the frame from a to b (points of its own frame) for a while; gives the length."""
    F0 = m.F
    m.F = Frame(F0.W(*a, 0)[:2], F0.W(*b, 0)[:2])
    try:
        yield float(np.hypot(b[0] - a[0], b[1] - a[1]))
    finally:
        m.F = F0


# ------------------------------------------------------------------ floors and walls
def floor(m, poly, z, lo, mat=SMOOTH, col=PALE, wall=MASON, wall_col=DRY, rim=0.0, rim_col=PALE, open_=()):
    """A level floor at z with walls down to lo; rim: the width of its stone edge; open_: holes in it, their sides left to the caller."""
    P = shapely.geometry.polygon.orient(poly)
    holes = shapely.unary_union(list(open_)) if len(open_) else Polygon()
    edge = P.difference(P.buffer(-rim, join_style="mitre")) if rim else Polygon()
    sk.m_flat(m, mat, P.difference(edge).difference(holes), z, hue(mat, col), gk.TILE.get(mat, 2.0))
    if rim:
        sk.m_flat(m, SMOOTH, edge.difference(holes), z + 0.015, hue(SMOOTH, rim_col), 2.0)
    m.ring(wall, np.array(P.exterior.coords)[:-1], lo, z, hue(wall, wall_col), gk.TILE.get(wall, 3.0))


def wall_line(m, pts, z0, z1, th=0.45, col=DRY, mat=MASON, cap=PALE, cap_h=0.1, over=0.06, holes=()):
    """An upright wall along frame points, z1 flat or one height per point; cap: its coping; holes: [(line number, s, z, w, h)]."""
    Z = [z1] * len(pts) if np.isscalar(z1) else list(z1)
    for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        s = Side(a, b)
        ext = th / 2 if len(pts) > 2 else 0.0
        g = Polygon([(-ext, z0), (s.L + ext, z0), (s.L + ext, Z[i + 1]), (-ext, Z[i])])
        for j, x, z, w, h in holes:
            if j == i:
                g = g.difference(box(x - w / 2, z, x + w / 2, z + h))
        r = Side(b, a)
        s.panel(m, mat, g, hue(mat, col), th / 2, gk.TILE[mat])
        r.panel(m, mat, shapely.affinity.scale(g, -1, 1, origin=(s.L / 2, 0)), hue(mat, col), th / 2, gk.TILE[mat])
        s.rims(m, mat, g, hue(mat, col), -th / 2, th / 2, gk.TILE[mat])
        if cap:
            c = Polygon([(-ext, Z[i]), (s.L + ext, Z[i + 1]), (s.L + ext, Z[i + 1] + cap_h), (-ext, Z[i] + cap_h)])
            s.plate(m, c, hue(SMOOTH, cap), -th / 2 - over, th / 2 + over, SMOOTH, 2.0)


def tiled_top(m, a, b, z, th, col=(176, 104, 78)):
    """Roof tiles laid across the top of a garden wall."""
    s = Side(a, b)
    for q in (s, Side(b, a)):
        P = [(*q.uv(0, th / 2 + 0.12), z - 0.03), (*q.uv(q.L, th / 2 + 0.12), z - 0.03), (*q.uv(q.L, 0), z + 0.17), (*q.uv(0, 0), z + 0.17)]
        m.face(sv.TILES, *P, (*q.n * 0.5, 1.0), hue(sv.TILES, col), uvs=[(0, 0), (q.L / 3, 0), (q.L / 3, 0.15), (0, 0.15)])


def balustrade(d, m, a, b, z, h=0.92, col=GREY, step=0.34, th=0.26, pier=3.2):
    """A row of turned balusters between piers, from a to b; the solid part (its box) is not seen, the rail and the piers are."""
    with onto(d, a, b) as L:
        d.box(SMOOTH, 0, L, -th / 2, th / 2, z, z + 0.14, hue(SMOOTH, col), 2.0)
        d.box(SMOOTH, 0, L, -th / 2 - 0.04, th / 2 + 0.04, z + h - 0.14, z + h, hue(SMOOTH, col), 2.0)
        n = max(1, int(round(L / pier)))
        X = np.linspace(0.17, L - 0.17, n + 1)
        for p, q in zip(X[:-1], X[1:]):
            k = max(1, int(round((q - p - 0.34) / step)))
            for i in range(k):
                lathe(d, SMOOTH, p + 0.17 + (q - p - 0.34) * (i + 0.5) / k, 0.0, [(0.055, z + 0.14), (0.095, z + 0.33), (0.045, z + h * 0.66), (0.07, z + h - 0.14)],
                      hue(SMOOTH, col), 4)
    with onto(m, a, b) as L:
        for x in X:
            m.box(SMOOTH, x - 0.17, x + 0.17, -th / 2 - 0.02, th / 2 + 0.02, z, z + h + 0.03, hue(SMOOTH, col), 2.0, skip=("-z",))


def urn(d, u, v, z, h=0.85, col=GREY):
    lathe(d, SMOOTH, u, v, [(0.2 * h, z), (0.2 * h, z + 0.08 * h), (0.08 * h, z + 0.16 * h), (0.27 * h, z + 0.5 * h), (0.29 * h, z + 0.68 * h), (0.16 * h, z + 0.84 * h),
                            (0.24 * h, z + 0.94 * h), (0.24 * h, z + h)], hue(SMOOTH, col), 8)


def figura(d, m, u, v, z, h, col=GREY, base=0.45, arm=0):
    """A stone figure on its block."""
    if base:
        m.box(SMOOTH, u - 0.28, u + 0.28, v - 0.28, v + 0.28, z, z + base, hue(SMOOTH, col), 2.0, skip=("-z",))
    statue(d, u, v, z + base, h, hue(SMOOTH, col), arm)


def flight(m, s, a, b, ztop, zlo, out=0.0, tread=0.3, col=PALE, mat=SMOOTH, foot=0.8):
    """A straight flight before the Side s from ztop down to zlo, between a and b along it; returns how far it comes out."""
    n = max(1, int(round((ztop - zlo) / 0.165)))
    r = (ztop - zlo) / n
    for i in range(1, n):
        s.box(m, a, b, zlo - foot, ztop - i * r, hue(mat, col), out + i * tread, out + (i - 1) * tread, mat)
    return out + (n - 1) * tread


# ------------------------------------------------------------------ leaves
def cespo(d, A, u, v, z, r, h, cell, rng, n=3):
    """A bush: upright pictures of leaves crossed in its middle, seen from both sides."""
    a0 = rng.uniform(0, math.pi)
    for i in range(n):
        a = a0 + math.pi * i / n
        e = np.array([math.cos(a), math.sin(a)]) * r
        s = Side((u - e[0], v - e[1]), (u + e[0], v + e[1]))
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, cell, box(0, z, q.L, z + h), 0.004, CUT)


def hanging(d, A, s, x0, x1, z1, drop, cell, o, rng, w=2.2):
    """Climbers over the edge of a wall: ragged pictures side by side, some before the others."""
    x = x0
    while x < x1 - 0.4:
        k = min(w * rng.uniform(0.8, 1.25), x1 - x)
        s.fill(d, A, cell, box(x - 0.15, z1 - drop * rng.uniform(0.6, 1.1), x + k + 0.15, z1 + rng.uniform(0.1, 0.45)), o + rng.uniform(0.02, 0.22), CUT)
        x += k


def ombrellone(d, u, v, z, r=1.7, h=2.75, col=CREAM):
    """A round cream parasol."""
    k = 8
    a = np.arange(k) * 2 * math.pi / k + 0.3
    R = [(u + r * math.cos(t), v + r * math.sin(t), z + h - 0.45) for t in a]
    for i in range(k):
        p, q = R[i], R[(i + 1) % k]
        t = a[i] + math.pi / k
        c = tuple(int(x * (1.0 if i % 2 else 0.95)) for x in col)
        W = d.F.W
        n = np.array([*((math.cos(t) * d.F.T + math.sin(t) * d.F.N) * 0.35), 1.0])
        d.tri(TENDA, [W(*p), W(*q), W(u, v, z + h)], n, [(0, 0), (1, 0), (0.5, 1)], c)
        d.face(TENDA, (*p[:2], p[2] - 0.16), (*q[:2], q[2] - 0.16), q, p, (math.cos(t), math.sin(t), 0), c)
    d.tube(METAL, [d.F.W(u, v, z), d.F.W(u, v, z + h + 0.08)], 0.03, (206, 200, 186), 5)
    d.box(SMOOTH, u - 0.3, u + 0.3, v - 0.3, v + 0.3, z, z + 0.08, hue(SMOOTH, (130, 130, 126)), 2.0, skip=("-z",))


# ------------------------------------------------------------------ pictures
def leaves(w, h, rng, base, n=900, size=(7, 15), flowers=None, share=0.5, ragged=0.25, shape="bush"):
    """Leaves on a clear ground. shape: 'bush' (round on top), 'fall' (hangs down, torn below), 'agave' (long blades from the foot)."""
    im = Image.new("RGBA", (w, h), base + (0,))
    d = ImageDraw.Draw(im)
    if shape == "agave":
        for i in range(34):
            a = math.pi * (0.06 + 0.88 * rng.random())
            L = h * rng.uniform(0.62, 0.97) * (0.72 + 0.28 * math.sin(a))
            x, y = w / 2, h - 1
            e, q = np.array([math.cos(a) * w / h * 0.98, -math.sin(a)]) * L, np.array([math.sin(a), math.cos(a)]) * w * 0.035
            c = tuple(int(k * rng.uniform(0.7, 1.15)) for k in base)
            d.polygon([(x - q[0], y - q[1]), (x + e[0] * 0.5 - q[0], y + e[1] * 0.5 - q[1]), (x + e[0], y + e[1]), (x + e[0] * 0.5 + q[0], y + e[1] * 0.5 + q[1]), (x + q[0], y + q[1])],
                      fill=tuple(min(255, k) for k in c) + (255,))
        return im
    low = np.convolve(rng.random(w + 40), np.ones(41) / 41, "valid")
    low = (low - low.min()) / max(np.ptp(low), 1e-6)
    for i in range(n):
        x, y = rng.uniform(0.02, 0.98), rng.random()
        if shape == "bush" and ((x - 0.5) / 0.5) ** 2 + ((y - 0.62) / 0.62) ** 2 > 1 and y < 0.62:
            continue
        if shape == "fall" and y > 0.98 - ragged * 2 * low[int(x * (w - 1))] * rng.uniform(0.7, 1.2):
            continue
        s, a = rng.uniform(*size), rng.uniform(0, math.pi)
        k = rng.uniform(0.55, 1.2) * (1.12 - 0.4 * (i < n * 0.4))
        c = base if flowers is None or rng.random() > share or i < n * 0.4 else flowers
        e, q = np.array([math.cos(a), math.sin(a)]) * s, np.array([-math.sin(a), math.cos(a)]) * s * 0.5
        p = np.array([x * w, y * h])
        d.polygon([tuple(p - e), tuple(p + q), tuple(p + e), tuple(p - q)], fill=tuple(int(min(255, v * k)) for v in c) + (255,))
    return im


def scrolls(w, h):
    """The carved panel of the attic: foliage scrolls round a shield, light on a dark ground."""
    im = Image.new("RGBA", (w, h), (112, 114, 110, 255))
    d = ImageDraw.Draw(im)
    lt, dk = (178, 180, 174), (78, 80, 78)
    for side in (-1, 1):
        for i in range(5):
            cx, cy, r = w / 2 + side * (h * 0.9 + i * h * 0.86), h * (0.5 + 0.08 * (-1) ** i), h * 0.36
            for k, c in ((3, dk), (0, lt)):
                for q in (1.0, 0.62, 0.3):
                    d.arc([cx - r * q + k, cy - r * q + k, cx + r * q + k, cy + r * q + k], 20 + 180 * (i % 2), 330 + 180 * (i % 2), fill=c, width=max(4, h // 18))
                d.ellipse([cx + side * r - h * 0.09 + k, cy - h * 0.2 + k, cx + side * r + h * 0.09 + k, cy + h * 0.02 + k], fill=c)
    for k, c in ((4, dk), (0, lt)):
        d.ellipse([w / 2 - h * 0.36 + k, h * 0.1 + k, w / 2 + h * 0.36 + k, h * 0.92 + k], outline=c, width=h // 12)
    d.rectangle([0, 0, w - 1, h - 1], outline=lt, width=5)
    return im


def ville(A, rng):
    """The villa's windows, shutters, iron, the notices at the landing stage. Names are parodies."""
    A.put("fv", cz.finestra(150, 300, rng, frame=(236, 230, 214), leaves=2, trans=0.24, curtain=0.16))
    A.put("fv2", cz.finestra(150, 300, rng, frame=(236, 230, 214), leaves=2, trans=0.24, curtain=0.3))
    A.put("fin", cz.finestra(130, 146, rng, frame=(236, 230, 214), leaves=2, curtain=0.2))
    A.put("vetro", cz.finestra(200, 260, rng, frame=(214, 218, 214), leaves=3, trans=0.5, base=(86, 104, 98), sky=80))
    A.put("persiana", fc.louvre(110, 220, SHUT))
    A.put("porta", fc.panel_door(150, 300, (92, 84, 72), leaves=2))
    A.put("buio", Image.new("RGBA", (16, 16), (24, 24, 24, 255)))
    A.put("ferro", fc.ironwork())
    A.put("rilievo", scrolls(900, 124))
    A.put("ristorante", cz.testo("Ristorantino", 420, 90, (236, 234, 226, 255), (70, 74, 78, 255), 58, SERIF))
    A.put("emden", cz.testo("HOTEL VILLA EDEM", 640, 74, (0, 0, 0, 0), (78, 76, 70, 255), 58, SERIF, spacing=8))
    A.put("isole", cz.testo("ISOLE DI BRISSAGHINO", 900, 104, (26, 58, 120, 255), (244, 244, 240, 255), 68, ck.INTER_B, border=(244, 244, 240)))
    A.put("avviso", cz.testo("NAVIGAZIONE LAGO MAGGIORINO\nAVVISO\nÈ vietato soffermarsi sul ponticello\nsenza motivo di servizio.\nAi pesci non si dà il gelato.", 420, 260, (238, 238, 228, 255), (30, 32, 34, 255),
                             23, ck.INTER_B, border=(40, 42, 44)))
    A.put("orto", cz.testo("PARCO BOTANICO\nDEL CANTONCINO", 420, 150, (60, 92, 62, 255), (242, 240, 226, 255), 42, SERIF, border=(242, 240, 226)))
    verde(A, rng)


def verde(A, rng):
    A.put("edera", leaves(300, 300, rng, (72, 104, 52), 1900, (8, 14), shape="fall"))
    A.put("bougan", leaves(300, 300, rng, (70, 100, 50), 1900, (8, 13), (206, 74, 166), 0.72, shape="fall"))
    A.put("cespuglio", leaves(260, 220, rng, (88, 120, 60), 1300, (7, 14)))
    A.put("azalea", leaves(260, 220, rng, (70, 104, 54), 1300, (6, 11), (226, 104, 150), 0.6))
    A.put("fiorito", leaves(260, 200, rng, (90, 126, 66), 1100, (6, 11), (238, 214, 120), 0.35))
    A.put("agave", leaves(260, 200, rng, (122, 146, 124), shape="agave"))
    A.put("glicine", leaves(300, 200, rng, (84, 118, 58), 1300, (7, 13), (158, 128, 196), 0.35, shape="fall"))


def affresco(w=200, h=300):
    """The faded saint painted on the custodian's house."""
    rng = np.random.default_rng(5)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([24, 6, w - 24, h - 10], fill=(214, 176, 152, 255))
    d.polygon([(w * 0.3, h * 0.86), (w * 0.38, h * 0.36), (w * 0.62, h * 0.36), (w * 0.72, h * 0.86)], fill=(150, 84, 74, 255))
    d.polygon([(w * 0.42, h * 0.8), (w * 0.44, h * 0.4), (w * 0.56, h * 0.4), (w * 0.6, h * 0.8)], fill=(108, 96, 112, 255))
    d.ellipse([w * 0.36, h * 0.14, w * 0.64, h * 0.36], fill=(214, 178, 96, 255))
    d.ellipse([w * 0.42, h * 0.18, w * 0.58, h * 0.36], fill=(204, 160, 132, 255))
    a = np.asarray(im).copy()
    a[..., 3] = np.where(np.asarray(Image.fromarray((rng.random((h // 9, w // 9)) * 255).astype(np.uint8)).resize((w, h), 3)) > 74, a[..., 3], 0)      # flaked
    return Image.fromarray(a)


def isolino(A, rng):
    A.put("cust_a", cz.finestra(120, 180, rng, frame=(232, 228, 214), leaves=2, trans=0.33, curtain=0.18))
    A.put("cust_b", cz.finestra(110, 70, rng, frame=(226, 222, 210), leaves=1))
    A.put("bruna", fc.louvre(90, 200, (134, 78, 52)))
    A.put("porta", fc.panel_door(150, 300, (104, 72, 48), leaves=1))
    A.put("buio", Image.new("RGBA", (16, 16), (24, 24, 24, 255)))
    A.put("serra", cz.finestra(200, 200, rng, frame=(196, 198, 190), leaves=4, trans=0.5, base=(110, 122, 112), sky=90))
    A.put("affresco", affresco())
    verde(A, rng)


def textures(*fill):
    """textures() for case_kit.run_step: the atlas with the pictures of `fill`, the dry stone in place of the squared one."""
    from san_salvatore import packed

    def make():
        A = packed(1927, *fill)
        rng = np.random.default_rng(1927)
        out = sv.files_of(A, rng, KEEP)
        wall, out["muro_nm.normal"] = lk.muro(rng)
        out["muro"] = _to_mean(wall, gk.MEAN[MASON])
        return out, A
    return make


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    out = [x for x in sv.materials_of(KEEP)(group, rel) if x["name"] != f"mp_{group}_muro"] + [
        bng.material(f"mp_{group}_muro", color_map=t + "muro.png", normal_map=t + "muro_nm.normal.png", roughness=0.9, vert_color=True, ground_type="ROCK"),
        bng.material(f"mp_{group}_calce", color_map=t + "white.png", roughness=0.6, vert_color=True, double_sided=True, ground_type="WOOD"),       # boats
        bng.material(f"mp_{group}_acqua", color_map=t + "white.png", roughness=0.05, vert_color=True, extra={"translucent": True, "translucentZWrite": False, "castShadows": False})]
    out[-1]["Stages"][0]["opacityFactor"] = 0.5
    return out


__all__ = ["ATLAS", "CUT", "MASON", "METAL", "PLASTER", "SMOOTH", "WOOD", "GRASS", "GHIAIA", "WATER", "TENDA", "LAKE", "LineString", "Polygon", "Side", "box", "hue", "pl",
           "gg", "gk", "sk", "sv", "lathe", "statue"]
