"""What the parts of the shopping centres of Grancia share (lugano_sud.py, zone ti_1_m1): the metal cladding, solar
fields, ramps a car can drive on, boards, totems and shop windows. Built on cadenazzo_kit and stazioni_kit.

The frame is the level itself: u = x, v = y (metres east and north), z absolute. A Side has its outside to the right of
a -> b, so the sides of a counterclockwise outline look out and s = 0 is the left end for who stands before the wall.
"""
import math

import bng
import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, ccw, sides, vetrina
from case_kit import FLAT_MAT, FLAT_MEAN, INTER_B, PLASTER, Frame, tint
from config import LEVEL_NAME
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import ATLAS, CUT, METAL, Side, pl

FRAME = Frame((0.0, 0.0), (1.0, 0.0))
PIEGA, LAMIERA, PV = "mp_kit_piega", "mp_kit_lamiera", "mp_kit_pv"
WHITE = (255, 255, 255)
RED = (212, 26, 36)
BLU = (10, 62, 150)               # the dark blue cladding of the furniture store
GRIGIO = (150, 154, 158)
CEMENTO = (176, 172, 164)
AREA = (4350.0, -2330.0, 4690.0, -1670.0)
GROUND = [None]                   # lugano_sud.py puts the height function here
ASFALTO = (104, 104, 106)


def ground(root):
    """height(x, y): the top of the paved surfaces of the level round the centres, else the terrain."""
    from breno import Ground
    from markings_net import read_items, shape_tris, up_faces
    from road_mesh import TriSurface
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    g = Ground(root, lv)
    x0, y0, x1, y1 = AREA
    T = []
    for grp in ("surfaces", "sidewalks", "islands"):
        f = f"{lv}/main/MissionGroup/roads/{grp}/items.level.json"
        if f in zi.NameToInfo:
            for m, t in shape_tris(zi, lv, read_items(zi, f)).items():
                if not m.startswith(("mp_road_wall", "mp_bridge_parapet", "mp_island_233", "mp_island_pole", "mp_island_bollard")):
                    c = t.mean(1)
                    T.append(up_faces(t[(c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)]))
    S = TriSurface(np.concatenate(T)) if T else None

    def height(x, y):
        z = float(g(float(x), float(y)))
        if S is not None:
            h = S.height(float(x), float(y), "near", np.array([z + 0.3]))[0]
            if np.isfinite(h) and abs(h - z) < 1.6:
                return float(h)
        return z
    return height


def edificio(name, P, zlo, zhi, draw, grow=0.9, prop=2.5):
    """The class case_kit.run_step wants: the old pieces within P (grown) between zlo and zhi go, draw(m, d, A, z) builds."""
    class E:
        F = FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon(P).buffer(grow, join_style="mitre")

        def prop_outline(self):
            return Polygon(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, GROUND[0])
    E.__name__ = name
    return E


def impronta(*polys, vecchi=(), grow=0.6):
    """The outline of a hand-made building; vecchi: boxes (x0, y0, x1, y1) of the old model's low wings and canopies that
    stand outside it and go with it."""
    U = shapely.union_all([Polygon(q).buffer(grow, join_style="mitre") for q in polys] + [box(*b) for b in vecchi])
    U = U if U.geom_type == "Polygon" else U.buffer(1.2, join_style="mitre").buffer(-1.2, join_style="mitre")
    return list(U.exterior.coords)[:-1]


# ------------------------------------------------------------------ walls
def lato(a, b):
    """The side a -> b, its outside to the right."""
    return Side(a, b)


def pelle(m, s, z0, z1, col, mat=PIEGA, x0=0.0, x1=None, o=0.0, tile=(4.0, 3.5), holes=None):
    """Metal cladding on the side s: the texture's horizontal joints count down from the top."""
    x1 = s.L if x1 is None else x1
    g = box(x0, z0, x1, z1)
    if holes is not None:
        g = g.difference(holes)
    s.panel(m, mat, g, col, o, uvs=lambda x, z: (x / tile[0], (z - z1) / tile[1]))


def coping(m, s, z0, z1, col, w=0.4, o=0.07):
    """The top edge of a parapet: inner face, cap and the lip outside."""
    s.box(m, -o, s.L + o, z1 - 0.3, z1, col, o, 0.0, METAL)
    m.face(METAL, s.P(-o, z1, o), s.P(s.L + o, z1, o), s.P(s.L + o, z1, -w), s.P(-o, z1, -w), (0, 0, 1), col)
    m.face(METAL, s.P(0, z0, -w), s.P(s.L, z0, -w), s.P(s.L, z1, -w), s.P(0, z1, -w), (*(-s.n), 0), tuple(int(c * 0.9) for c in col))


def tetto(m, P, z, col=(196, 190, 176)):
    m.poly_flat(FLAT_MAT, P, z, True, tint(col, FLAT_MEAN), tile=4.0)


def scatola(m, P, z0, z1, col, mat=LAMIERA, top=(150, 152, 154), lip=None):
    """A clad box with a flat roof and a low edge."""
    for s in sides(P):
        pelle(m, s, z0, z1, col, mat, tile=(1.0, 1.0) if mat == LAMIERA else (4.0, 3.5))
        coping(m, s, z1 - 0.25, z1, lip or tuple(int(c * 0.85) for c in col), 0.25, 0.05)
    tetto(m, P, z1 - 0.25, top)


def rett(c, along, L, W):
    """The rectangle L x W round c, its length along the direction `along`."""
    c, t = np.asarray(c, float), np.asarray(along, float) / np.hypot(*along)
    n = np.array([-t[1], t[0]])
    return [tuple(c + a * t * L / 2 + b * n * W / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def vetrine(m, d, A, s, z0, h, cells, x0=0.4, x1=None, w=3.6, gap=0.25, o=0.04, seed=0):
    """A row of shop windows on the side s, each a picture of `cells` on a dark frame."""
    x1 = s.L - 0.4 if x1 is None else x1
    n = max(1, int(round((x1 - x0) / (w + gap))))
    st = (x1 - x0) / n
    s.box(m, x0, x1, z0, z0 + h, (40, 43, 48), o * 0.6, 0.0, METAL)
    for i in range(n):
        s.fill(d, A, cells[(i * 7 + seed) % len(cells)], box(x0 + i * st + gap / 2, z0 + 0.12, x0 + (i + 1) * st - gap / 2, z0 + h - 0.08), o)


def insegna(m, d, A, s, x, z, w, h, cell, o=0.22, col=(232, 232, 230)):
    """A board on the side s, its middle at x and its foot at z."""
    k.flat_sign(m, d, A, s, x, z, w, h, cell, o, col)


def bifacciale(m, d, A, p, q, z0, z1, cell, th=0.35, col=(228, 228, 226), back=None):
    """A board that stands free from p to q, its picture on both faces (each reads the right way)."""
    s = Side(p, q)
    bx(m, s, 0, s.L, z0, z1, col, th / 2, -th / 2, METAL)
    for e, c in ((s, cell), (Side(q, p), back or cell)):
        e.fill(d, A, c, box(0.04, z0 + 0.04, s.L - 0.04, z1 - 0.04), th / 2 + 0.012)


def lettere(d, A, p, q, z0, z1, cell):
    """Cut-out letters that stand on a roof from p to q, readable from the right of p -> q; seen from behind too."""
    s, g = Side(p, q), box(0, z0, math.dist(p, q), z1)
    s.fill(d, A, cell, g, 0.06, CUT)
    u0, v0, u1, v1 = A.uv(cell)[0] + A.uv(cell)[2]
    r = Side(q, p)
    r.panel(d, CUT, g, WHITE, 0.06, uvs=lambda x, z: (u1 + (x / r.L) * (u0 - u1), v0 + (z - z0) / (z1 - z0) * (v1 - v0)))


def totem(m, d, A, p, q, z, boards, legs=0.3, col=(170, 174, 178)):
    """Two posts from p to q and boards between them: [(foot over the ground, height, cell or None, share of the width)]."""
    s = Side(p, q)
    top = max(b[0] + b[1] for b in boards if b[3] > 0.5)
    for x in (legs, s.L - legs):
        u, v = s.uv(x)
        m.box(METAL, u - 0.14, u + 0.14, v - 0.14, v + 0.14, z - 0.6, z + top - 0.4, col, skip=("-z",))
    for z0, h, cell, share in boards:
        e = s.L * (1 - share) / 2
        bifacciale(m, d, A, s.uv(e), s.uv(s.L - e), z + z0, z + z0 + h, cell, 0.42)


def bandiera(m, d, A, u, v, z, h, cell=None, col=(230, 232, 234), dr=(1.0, 0.0), w=1.25, L=5.0, pole=(224, 226, 228)):
    """A tall banner on its pole: a picture (both ways round) or a colour."""
    W = m.F.W
    m.tube(METAL, [W(u, v, z - 0.3), W(u, v, z + h)], 0.055, pole, 6)
    e = np.asarray(dr, float) / np.hypot(*dr)
    a, b = np.array([u, v]) + e * 0.08, np.array([u, v]) + e * (0.08 + w)
    for s in (Side(a, b), Side(b, a)):
        g = box(0, z + h - 0.15 - L, s.L, z + h - 0.15)
        if cell:
            s.fill(d, A, cell, g, 0.004, CUT)
        else:
            s.panel(d, "mp_kit_tenda", g, col, 0.004)
    d.tube(METAL, [W(u, v, z + h - 0.12), W(*b, z + h - 0.12)], 0.025, pole, 5)


# ------------------------------------------------------------------ roofs
def solare(m, a, along, L, D, z, rows, tilt=8.0, gap=0.35):
    """A field of solar panels L x D whose corner is a, its rows along `along`, D to its left."""
    a, t = np.asarray(a, float), np.asarray(along, float) / np.hypot(*along)
    n = np.array([-t[1], t[0]])
    st = D / rows
    dz = (st - gap) * math.sin(math.radians(tilt))
    for i in range(rows):
        p0, p1 = a + n * (i * st), a + n * ((i + 1) * st - gap)
        q = [(*p0, z + 0.18), (*(p0 + t * L), z + 0.18), (*(p1 + t * L), z + 0.18 + dz), (*p1, z + 0.18 + dz)]
        m.face(PV, *q, (*(-n * dz), st), WHITE, uvs=[(0, 0), (L / 1.7, 0), (L / 1.7, 1), (0, 1)])


def lucernari(m, pts, z, along, w=1.6, h=0.45):
    for p in pts:
        P = rett(p, along, w, w)
        m.ring(METAL, P, z, z + h, (206, 206, 202))
        m.poly_flat(METAL, P, z + h, True, (228, 230, 228))


def volta(m, a, b, D, ze, zr, n, col=(206, 210, 212), wall=None, zb=None):
    """A roof of n low ridges parallel to a -> b over the strip D wide to its left; wall: the colour of the gable ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (b - a) / np.hypot(*(b - a))
    q = np.array([-t[1], t[0]])
    L, st = float(np.hypot(*(b - a))), D / n
    P = lambda x, y, z: (*(a + x * t + y * q), z)
    for i in range(n):
        for y0, y1, z0, z1 in ((i * st, (i + 0.5) * st, ze, zr), ((i + 0.5) * st, (i + 1) * st, zr, ze)):
            f = math.hypot(st / 2, zr - ze)
            m.face(LAMIERA, P(0, y0, z0), P(L, y0, z0), P(L, y1, z1), P(0, y1, z1), (*(-q * (z1 - z0)), st / 2), col,
                   uvs=[(0, 0), (L, 0), (L, f), (0, f)])
            if wall:
                for x, s in ((0.0, -1), (L, 1)):
                    m.face(LAMIERA, P(x, y0, zb), P(x, y1, zb), P(x, y1, z1), P(x, y0, z0), (*(s * t), 0), wall, 1.0)


# ------------------------------------------------------------------ ways up to the roofs
def rampa(m, pts, w, th=0.5, par=0.95, col=CEMENTO, foot=None, top=ASFALTO, sides_=(True, True), ends=(0, 0)):
    """A driving deck along pts [(x, y, z)] w wide with parapets; foot(x, y): walls down to the ground there.
    ends: that many segments without a parapet at the start and the end (where it meets the ground or a deck)."""
    P = np.asarray(pts, float)
    T = np.gradient(P[:, :2], axis=0)
    T /= np.hypot(*T.T)[:, None]
    R = np.stack([T[:, 1], -T[:, 0]], 1)
    e = [P[:, :2] + R * w / 2, P[:, :2] - R * w / 2]
    n = len(P)
    for i in range(n - 1):
        j = i + 1
        q = lambda s, i, z: (*e[s][i], z)
        z0, z1 = P[i, 2], P[j, 2]
        up = np.array([*(-(z1 - z0) / max(np.hypot(*(P[j, :2] - P[i, :2])), 1e-6) * T[i]), 1.0])
        m.face(sk.ASPHALT, q(0, i, z0), q(0, j, z1), q(1, j, z1), q(1, i, z0), tuple(up), WHITE,
               uvs=[(p[0] / 4, p[1] / 4) for p in (e[0][i], e[0][j], e[1][j], e[1][i])])
        m.face(PLASTER, q(0, i, z0 - th), q(0, j, z1 - th), q(1, j, z1 - th), q(1, i, z0 - th), tuple(-up), pl(col))
        rail = ends[0] <= i < n - 1 - ends[1]
        for s, sg in ((0, 1), (1, -1)):
            o = (*(sg * R[i]), 0)
            pr = par if rail and sides_[s] else 0.0
            b0, b1 = (min(z0 - th, foot(*e[s][i]) - 0.4), min(z1 - th, foot(*e[s][j]) - 0.4)) if foot else (z0 - th, z1 - th)
            m.face(PLASTER, q(s, i, b0), q(s, j, b1), q(s, j, z1 + pr), q(s, i, z0 + pr), o, pl(col), 2.0)
            if pr:
                a0, a1 = e[s][i] - sg * R[i] * 0.2, e[s][j] - sg * R[j] * 0.2
                m.face(PLASTER, (*a0, z0), (*a1, z1), (*a1, z1 + pr), (*a0, z0 + pr), tuple(-np.array(o)), pl(col), 2.0)
                m.face(PLASTER, q(s, i, z0 + pr), q(s, j, z1 + pr), (*a1, z1 + pr), (*a0, z0 + pr), (0, 0, 1), pl(col), 2.0)


def liscia(pts, n=6):
    """A smooth line through pts [(x, y, z)] (Catmull-Rom), n pieces between two of them."""
    P = np.asarray(pts, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, e = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3))
    return np.array(out + [P[-1]])


def strisce(d, segs, z, w=0.12, col=(236, 236, 232)):
    """Painted lines [(p, q)] on a deck at height z."""
    for p, q in segs:
        P = Polygon(shapely.LineString([p, q]).buffer(w / 2, cap_style="flat").exterior)
        sk.m_flat(d, sk.STONE_M, P, z + 0.015, col)


# ------------------------------------------------------------------ pictures
def pieghe(n=512):
    """The pleated white panels, 4 m x 3.5 m a tile: (colour, normal map)."""
    rng = np.random.default_rng(7)
    x = np.arange(n) / n * 4.0
    h = np.abs((x * 4) % 1 - 0.5) * 2                                    # a pleat each 25 cm
    slope = np.where((x * 4) % 1 < 0.5, -1.0, 1.0)
    g = 226 + 16 * h + rng.normal(0, 2.0, n)
    g = np.where((x % 1.0) < 0.02, 168, g)
    a = np.repeat(g[None], n, 0)
    y = np.arange(n)[:, None] / n
    a = a * (0.94 + 0.06 * np.sin(np.pi * y)) + rng.normal(0, 1.2, (n, n))
    a[:7] = a[:7] * 0.72
    im = np.clip(np.stack([a, a * 1.004, a * 1.0], -1), 0, 255).astype(np.uint8)
    nr = np.zeros((n, n, 3), np.uint8)
    nr[..., 0] = np.clip(128 + 40 * slope, 0, 255).astype(np.uint8)[None]
    nr[..., 1], nr[..., 2] = 128, 248
    return Image.fromarray(im), Image.fromarray(nr)


def lamiera(n=256):
    """Corrugated sheet, 1 m a tile, ribs upright."""
    x = np.arange(n) / n * 5 % 1
    g = np.where(x < 0.12, 176, np.where(x < 0.5, 238, np.where(x < 0.62, 196, 224)))
    return Image.fromarray(np.repeat(np.repeat(g[None], n, 0)[..., None], 3, -1).astype(np.uint8))


def files_of(A, rng):
    out = k.files_of(A, rng)
    out["piega"], out["piega_n.normal"] = pieghe()
    out["lamiera"] = lamiera()
    return out


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return k.materials(group, rel) + [
        bng.material(f"mp_{group}_piega", color_map=t + "piega.png", normal_map=t + "piega_n.normal.png", roughness=0.42, metallic=0.1, vert_color=True, ground_type="METAL"),
        bng.material(f"mp_{group}_lamiera", color_map=t + "lamiera.png", roughness=0.5, metallic=0.2, vert_color=True, ground_type="METAL"),
    ]


def atlante(rng, *fill):
    A = ck.dr.Atlas(2048)
    A.put("bianco", Image.new("RGBA", (16, 16), WHITE))
    for f in fill:
        f(A, rng)
    if A.y + A.row > A.S:
        raise ValueError(f"the atlas is too small: {A.y + A.row} of {A.S} rows")
    return A


def scritta(text, w, h, bg, fg, size=None, fnt=INTER_B, pad=0.08, border=None, spacing=0):
    """Text as large as the board takes (lines at \\n)."""
    L = text.split("\n")
    size = size or int(h * 0.86 / len(L))
    dr = ImageDraw.Draw(Image.new("L", (4, 4)))
    while size > 8 and max(dr.textlength(q, font=ck.font(fnt, size)) + spacing * len(q) for q in L) > w * (1 - 2 * pad):
        size -= 2
    return k.testo(text, w, h, bg, fg, size, fnt, spacing, border)


def negozi(A, rng):
    """Shop windows for every part: v0..v5, dark ones s0, s1, the sliding doors `porta`."""
    tones = ((200, 40, 60), (30, 120, 180), (240, 170, 30), (90, 160, 80), (220, 90, 150), (240, 240, 236))
    for i in range(6):
        a = rng.uniform(0.08, 0.55)
        A.put(f"v{i}", vetrina(190, 150, rng, panes=2, posters=[((a, 0.3, a + 0.24, 0.82), tones[i])] if i % 2 == 0 else ()))
    for i in range(2):
        A.put(f"s{i}", ck.curtain_cell(150, 150, rng, frame=(46, 50, 58), mull=2, base=(38, 46, 58), sky=44))
    A.put("porta", vetrina(170, 150, rng, frame=(70, 74, 80), panes=4))


def grata(w=1024, h=48, n=16, col=(206, 198, 178)):
    """A lattice girder, pierced: chords, posts and diagonals."""
    im = Image.new("RGBA", (w, h), col + (0,))
    q = ImageDraw.Draw(im)
    c = col + (255,)
    q.rectangle([0, 0, w, 6], fill=c)
    q.rectangle([0, h - 7, w, h], fill=c)
    st = w / n
    for i in range(n):
        q.line([(i * st, h - 3), ((i + 0.5) * st, 3), ((i + 1) * st, h - 3)], fill=c, width=6)
        q.line([((i + 0.5) * st, 0), ((i + 0.5) * st, h)], fill=c, width=3)
    return im


def prato(m, P, z, col=(112, 122, 70)):
    """A planted roof."""
    m.poly_flat(FLAT_MAT, ccw(P), z, True, tint(col, FLAT_MEAN), tile=4.0)
