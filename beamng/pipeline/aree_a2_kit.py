"""What the service areas of the A2 share (aree_a2.py): the fuel canopies with their coloured edges, the pump islands made of
the game's own pieces, price pillars, chargers, the claddings of the shops (corrugated sheet, wood slats, dark ribs) and the
pictures of the made-up brands. Built on lugano_sud_kit and cadenazzo_kit.

The frame is the level itself: u = x, v = y (metres east and north), z absolute. Pianta gives a building its own plan: u from
left to right for who stands before its front, v into the building, so the same drawing serves two areas."""
import math

import benzinai as bz
import bng
import cadenazzo_kit as k
import case_kit as ck
import signs_before
import lugano_sud_kit as c
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import bx, ccw
from case_kit import INTER_B, INTER_BL, PLASTER
from config import LEVEL_NAME
from distributori_magliaso import Frame as BzFrame
from lugano_sud_kit import METAL, WHITE
from PIL import Image, ImageDraw
from shapely.geometry import box
from stazioni_kit import Side, pl

ONDUL, DOGHE, ONDA, VELO, SOFF = "mp_kit_ondul", "mp_kit_doghe", "mp_kit_onda", "mp_kit_velo", "mp_kit_soff"
ASFALTO = "mp_road_asphalt"        # of the level itself
BIANCO = (240, 240, 237)
GIALLO, ROSSO = (252, 196, 12), (216, 34, 30)
VERDE, TURCHESE = (0, 128, 74), (24, 146, 150)
LEGNO = (176, 128, 84)
CLEAR = 4.3                       # m of free height under a canopy at least: a lorry passes
KIT = []                          # (level pieces, refuel points, station) of the group being built: aree_a2.py takes them


class Pianta:
    """The plan of a building: u from o towards `to`, v to its left (into the building for who faces its front)."""

    def __init__(self, o, to):
        self.o = np.asarray(o, float)
        d = np.asarray(to, float) - self.o
        self.L = float(np.hypot(*d))
        self.t = d / self.L
        self.n = np.array([-self.t[1], self.t[0]])

    def __call__(self, u, v=0.0):
        p = self.o + u * self.t + v * self.n
        return float(p[0]), float(p[1])

    def poly(self, *pts):
        return [self(u, v) for u, v in pts]

    def rect(self, u0, v0, u1, v1):
        return self.poly((u0, v0), (u1, v0), (u1, v1), (u0, v1))

    def side(self, u0, v0, u1, v1):
        """The Side from (u0, v0) to (u1, v1): it looks to its right, so a front is drawn with u growing."""
        return Side(self(u0, v0), self(u1, v1))


# ------------------------------------------------------------------ canopies
def bordo(P, o):
    """The corners of the counterclockwise outline P moved o metres out, one for one (mitred)."""
    P = np.asarray(P, float)
    a, b = np.roll(P, 1, 0), np.roll(P, -1, 0)
    d0, d1 = P - a, b - P
    n0 = np.c_[d0[:, 1], -d0[:, 0]] / np.hypot(*d0.T)[:, None]
    n1 = np.c_[d1[:, 1], -d1[:, 0]] / np.hypot(*d1.T)[:, None]
    m = n0 + n1
    return P + m * (o / np.maximum(1e-6, (m * n0).sum(1)))[:, None]


def fascia(m, P, prof):
    """The edge of a flat roof: prof = [((o0, z0), (o1, z1), colour)] round the outline P, o metres out of it."""
    P = ccw(P)
    for (o0, z0), (o1, z1), col in prof:
        A, B = bordo(P, o0), bordo(P, o1)
        for i in range(len(P)):
            j = (i + 1) % len(P)
            e = P[j] - P[i]
            n = np.array([e[1], -e[0]]) / np.hypot(*e)
            nn = (*(n * (z1 - z0)), o0 - o1)
            m.face(METAL, (*A[i], z0), (*A[j], z0), (*B[j], z1), (*B[i], z1), nn, col)


def pensilina(m, d, P, zc, zt, prof, top=(196, 196, 192)):
    """A canopy over a forecourt: lit panels under it at zc, the roof sheet at zt - 0.12, its edge."""
    P = ccw(P)
    d.poly_flat(SOFF, P, zc, False, WHITE, 5.0)
    m.poly_flat(METAL, bordo(P, 0.0), zt - 0.12, True, top)
    fascia(m, P, prof)


def pilastro(m, p, z, zc, col=BIANCO, w=0.42, tondo=False):
    """A post of a canopy with its concrete foot and a guard against bumpers."""
    u, v = p
    if tondo:
        m.tube(METAL, [m.F.W(u, v, z - 0.3), m.F.W(u, v, zc)], w / 2, col, 14)
    else:
        m.box(METAL, u - w / 2, u + w / 2, v - w / 2, v + w / 2, z - 0.3, zc, col, skip=("-z", "+z"))


def isola(key, F, a, L, z, n=2, pump="pump_b", extras=True):
    """A pump island of the game's own pieces (Italy), its middle at `a` along the unit vector F.t: dispensers, card reader and
    extinguisher, and a refuel point on both sides of each dispenser."""
    class Z:
        xy = staticmethod(z)
    st = bz.Station(key, BzFrame(tuple(a), math.degrees(math.atan2(F.t[0], F.t[1]))), Z(), None, None)
    st.island(-L / 2, L / 2, 0.0, pump, n, extras)
    KIT.append((key, st.items, st.pumps))


def archetto(m, p, t, z, w=0.9, h=0.75, col=(150, 152, 154)):
    """The steel hoop that keeps cars off an island's end, across the unit vector t."""
    q = np.array([-t[1], t[0]])
    P = [(*(np.asarray(p) + q * a), b) for a, b in ((-w / 2, z - 0.2), (-w / 2, z + h - 0.12), (-w / 2 + 0.12, z + h), (w / 2 - 0.12, z + h), (w / 2, z + h - 0.12), (w / 2, z - 0.2))]
    k.tube(m, P, 0.045, col, 7)


def soletta(m, W, E, th=0.5, parapet=(0, 0), h=0.85, tile=6.0):
    """A strip of carriageway between the rows of points W (left when looking along it) and E (right), each (x, y, z): the
    asphalt of the roads on a slab th thick, a concrete parapet on W from station parapet[0] to parapet[1]."""
    for i in range(len(W) - 1):
        q = (W[i], E[i], E[i + 1], W[i + 1])
        m.face(ASFALTO, *q, (0, 0, 1), WHITE, tile)
        m.face(PLASTER, *[(x, y, z - th) for x, y, z in q], (0, 0, -1), pl((176, 176, 172)))
        for (a, b, f) in ((W[i], W[i + 1], 1), (E[i], E[i + 1], -1)):
            n = np.array([a[1] - b[1], b[0] - a[0]]) * f / math.dist(a[:2], b[:2])
            m.face(PLASTER, (*a[:2], a[2] - th), (*b[:2], b[2] - th), b, a, (*n, 0), pl((176, 176, 172)))
    for i in range(*parapet):
        a, b = np.array(W[i]), np.array(W[i + 1])
        s = Side(a[:2], b[:2])
        for o, f in ((0.0, 1), (-0.25, -1), (0.0, 0)):
            if f:
                m.face(PLASTER, s.P(0, a[2] - 0.1, o), s.P(s.L, b[2] - 0.1, o), s.P(s.L, b[2] + h, o), s.P(0, a[2] + h, o), (*(s.n * f), 0), pl((196, 196, 190)))
            else:
                m.face(PLASTER, s.P(0, a[2] + h, 0), s.P(s.L, b[2] + h, 0), s.P(s.L, b[2] + h, -0.25), s.P(0, a[2] + h, -0.25), (0, 0, 1), pl((206, 206, 200)))


def marciapiede(m, P, z, w=1.5, dz=0.12, which=lambda x, y: True):
    """The paved strip at the foot of the outline P, w metres wide, on the ground."""
    P = ccw(P)
    A, B = bordo(P, 0.0), bordo(P, w)
    for i in range(len(P)):
        j = (i + 1) % len(P)
        if not (which(*A[i]) and which(*A[j])):
            continue
        ha, hb = max(z(*A[i]), z(*B[i])) + dz, max(z(*A[j]), z(*B[j])) + dz
        n = np.array([B[j][1] - B[i][1], B[i][0] - B[j][0]]) / max(1e-6, math.dist(B[i], B[j]))
        m.face(PLASTER, (*A[i], ha), (*B[i], ha), (*B[j], hb), (*A[j], hb), (0, 0, 1), pl((186, 184, 178)))
        m.face(PLASTER, (*B[i], ha - 0.5), (*B[j], hb - 0.5), (*B[j], hb), (*B[i], ha), (*n, 0), pl((200, 198, 192)))


# ------------------------------------------------------------------ walls
def guscio(m, P, z0, z1, mat, tile, closed=True, o=0.0, col=WHITE):
    """A cladding on the whole outline P, its pattern running on round curves; rows counted down from the top."""
    P = ccw(P) if closed else np.asarray(P, float)
    x = 0.0
    for i in range(len(P) - (0 if closed else 1)):
        s = Side(P[i], P[(i + 1) % len(P)])
        s.panel(m, mat, box(0, z0, s.L, z1), col, o, uvs=lambda q, z, x=x: ((x + q) / tile[0], (z - z1) / tile[1]))
        x += s.L


def veste(m, s, z0, z1, mat, tile, x0=0.0, x1=None, holes=None, o=0.0, col=WHITE):
    """The same on one side, with holes."""
    g = box(x0, z0, s.L if x1 is None else x1, z1)
    s.panel(m, mat, g if holes is None else g.difference(holes), col, o, uvs=lambda q, z: (q / tile[0], (z - z1) / tile[1]))


def arco(cx, cy, r, a0, a1, n=8):
    """Points of an arc, degrees."""
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n + 1)]


def smussa(P, r, n=5):
    """The outline P with its corners rounded; r: one radius or one per corner."""
    P = np.asarray(ccw(P), float)
    R = np.broadcast_to(r, len(P))
    out = []
    for i in range(len(P)):
        a, p, b = P[i - 1], P[i], P[(i + 1) % len(P)]
        ea, eb = (a - p) / np.hypot(*(a - p)), (b - p) / np.hypot(*(b - p))
        q = min(R[i], 0.49 * np.hypot(*(a - p)), 0.49 * np.hypot(*(b - p)))
        if q < 0.05:
            out.append(tuple(p))
            continue
        for t in np.linspace(0, 1, n + 1):
            out.append(tuple((1 - t) ** 2 * (p + ea * q) + 2 * t * (1 - t) * p + t * t * (p + eb * q)))
    return out


# ------------------------------------------------------------------ things on the ground
def prezzi(m, d, A, p, q, z, h, cell, foot=0.25, col=(232, 232, 228), th=0.4):
    """A price pillar from p to q, h high, its picture on both faces."""
    s = Side(p, q)
    bx(m, s, 0.1, s.L - 0.1, z - 0.4, z + foot + 0.05, (120, 122, 122), th / 2 - 0.05, -th / 2 + 0.05)
    c.bifacciale(m, d, A, p, q, z + foot, z + h, cell, th, col)
    s.box(m, 0, s.L, z + h - 0.02, z + h, col, th / 2, -th / 2, METAL)


def colonnina(m, d, A, p, t, z, cell, w=0.75, h=2.1, dp=0.55, col=(244, 244, 242)):
    """A fast charger whose screen looks along the unit vector t."""
    p, t = np.asarray(p, float), np.asarray(t, float) / np.hypot(*t)
    q = np.array([-t[1], t[0]])
    s = Side(p - q * w / 2, p + q * w / 2)
    if s.n @ t < 0:
        s = Side(s.b, s.a)
    bx(m, s, -0.1, w + 0.1, z - 0.3, z + 0.12, (150, 150, 146), dp / 2 + 0.1, -dp / 2 - 0.1, PLASTER)
    bx(m, s, 0, w, z + 0.12, z + h, col, dp / 2, -dp / 2)
    s.box(m, 0, w, z + h - 0.02, z + h, col, dp / 2, -dp / 2, METAL)
    s.fill(d, A, cell, box(0.02, z + 0.16, w - 0.02, z + h - 0.03), dp / 2 + 0.012)


def cestino(m, u, v, z, col=(196, 66, 34), r=0.3, h=1.05):
    """The orange litter bin of the motorway."""
    m.tube(METAL, [m.F.W(u, v, z), m.F.W(u, v, z + h)], r, col, 10)
    m.poly_flat(METAL, [(u + r * math.cos(a), v + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]], z + h, True, (40, 40, 42))


def paletto(m, u, v, z, h=0.95, col=(60, 62, 66)):
    m.tube(METAL, [m.F.W(u, v, z - 0.2), m.F.W(u, v, z + h)], 0.05, col, 7)


def fioriera(m, P, z, h, rng, wall=(214, 212, 204), col=(70, 96, 52)):
    """A long planter of white concrete full of low box bushes; z: the ground's height function."""
    s = Side(P[0], P[1])
    g = min(z(*s.uv(x)) for x in (0, s.L / 2, s.L))
    bx(m, s, 0, s.L, g - 0.3, g + h, pl(wall), 0.6, -0.6, PLASTER)
    for x in np.arange(0.5, s.L - 0.3, 0.8):
        r = rng.uniform(0.42, 0.55)
        q = tuple(int(e * rng.uniform(0.85, 1.15)) for e in col)
        m.blob("mp_kit_leaf", m.F.W(*s.uv(x, rng.uniform(-0.15, 0.15)), g + h + 0.12), (r, r, r * 0.8), q, rng, k=5)


def ombrellone(d, m, u, v, z, r=2.1, col=(244, 242, 234)):
    """A big square parasol of white cloth."""
    sk.umbrella(m, u, v, z, r, col)


def condizionatore(m, P, z, h=1.5, col=(206, 208, 208)):
    c.scatola(m, P, z, z + h, col, METAL, col)


def tubo(m, F, pts, z, w=0.9, h=0.7, col=(188, 192, 196)):
    """A flat air duct on a roof along pts [(u, v)] of the plan F."""
    for (u0, v0), (u1, v1) in zip(pts[:-1], pts[1:]):
        P = shapely.LineString([F(u0, v0), F(u1, v1)]).buffer(w / 2, cap_style="flat")
        c.scatola(m, list(P.exterior.coords)[:-1], z + 0.25, z + 0.25 + h, col, METAL, col)


# ------------------------------------------------------------------ pictures
def _tile(n, h=None):
    return np.zeros((h or n, n, 3), np.float32)


def _im(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _norm(dx, dy):
    a = np.stack([128 + dx, 128 + dy, np.full_like(dx, 244)], -1)
    return _im(a)


def ondulata(n=256):
    """Corrugated sheet with its waves lying down: five waves on a tile of 1 m. (colour, normal map)"""
    y = np.arange(n) / n * 5
    g = 196 + 34 * np.sin(2 * np.pi * y) + 10 * np.sin(4 * np.pi * y)
    g[((y % 1) > 0.6) & ((y % 1) < 0.76)] -= 46
    a = np.repeat(g[:, None], n, 1)[..., None] * np.array([1.0, 1.005, 1.01])
    s = 62 * np.cos(2 * np.pi * y)
    return _im(a), _norm(np.zeros((n, n)), np.repeat(s[:, None], n, 1))


def doghe(rng, n=512):
    """Slats of larch lying one over the other, 2 m x 2 m, 20 of them. (colour, normal map)"""
    p = n / 20
    y = np.arange(n)
    row, f = (y // p).astype(int), (y % p) / p
    tone = rng.uniform(0.86, 1.1, 20)[row]
    grain = np.cumsum(rng.normal(0, 1, (20, n)), 1)
    grain = (grain - np.linspace(0, 1, n) * grain[:, -1:])[row] * 0.35 + rng.normal(0, 3, (n, n))
    a = (np.array([186, 156, 118], np.float32) * tone[:, None])[:, None, :] + grain[..., None]
    a[f > 0.8] *= 0.34
    a[(f > 0.68) & (f <= 0.8)] *= 0.78
    s = np.where(f < 0.15, -50, np.where(f > 0.68, 50, 0)).astype(np.float32)
    return _im(a), _norm(np.zeros((n, n)), np.repeat(s[:, None], n, 1))


def _onde(n=512, slats=10):
    """x of the ribs' phase over a tile of 2 m x 3 m: upright ribs that lean a little one way and the other."""
    y, x = np.mgrid[0:n, 0:n] / n
    return (x * slats + 0.34 * np.sin(2 * np.pi * y) + 0.12 * np.sin(6 * np.pi * y + 1.0)) % 1, y


def onda(rng, n=512):
    """The dark ribbed cladding of Coldrerio. (colour, normal map)"""
    f, y = _onde(n)
    g = np.where(f < 0.44, 58, np.where(f < 0.56, 132, np.where(f < 0.64, 78, 22))).astype(np.float32)
    g *= 1 - 0.35 * ((y * 4) % 1 < 0.03)
    g += rng.normal(0, 2, g.shape)
    s = np.where(f < 0.44, -14, np.where(f < 0.64, 56, 0)).astype(np.float32)
    return _im(g[..., None] * np.array([1.0, 0.98, 1.0])), _norm(s, np.zeros_like(s))


def velo(n=512):
    """The same ribs standing free over the roof's edge: the sky between them."""
    f, y = _onde(n)
    a = np.zeros((n, n, 4), np.uint8)
    a[..., :3] = np.where(f < 0.44, 92, 138)[..., None]
    a[..., 3] = np.where((f < 0.62) | ((y * 4) % 1 < 0.06), 255, 0)
    return Image.fromarray(a)


def soffitto(rng, n=512):
    """The white boards under a canopy, 5 m x 5 m, with a round lamp in the middle."""
    a = _tile(n) + np.array([222, 222, 218])
    a += rng.normal(0, 1.5, (n, n))[..., None]
    a[:, ::32] -= 34
    im = _im(a)
    d = ImageDraw.Draw(im)
    d.ellipse([236, 236, 276, 276], fill=(255, 255, 250), outline=(170, 170, 168), width=3)
    return im


class _Tavola:
    """Takes the pictures in, to lay them down by height: the atlas packs rows, a tall picture among low ones wastes one."""

    def __init__(self):
        self.L = []

    def put(self, name, im):
        self.L.append((name, im))


def atlante(rng, *fill):
    T = _Tavola()
    for f in fill:
        f(T, rng)

    def lay(A, rng):
        for name, im in sorted(T.L, key=lambda q: -q[1].height):
            if im.mode == "RGBA" and im.getextrema()[3][0] == 0:        # a cut-out keeps clear of the white between the cells
                e = 6
                b = Image.new("RGBA", (im.width + 2 * e, im.height + 2 * e), (0, 0, 0, 0))
                b.paste(im, (e, e))
                A.put(name, b)
                u0, v0, u1, v1 = A.cells[name]
                A.cells[name] = (u0 + e / A.S, v0 + e / A.S, u1 - e / A.S, v1 - e / A.S)
            else:
                A.put(name, im)
    return c.atlante(rng, lay)


def files_of(A, rng):
    out = c.files_of(A, rng)
    out["ondul"], out["ondul_n.normal"] = ondulata()
    out["doghe"], out["doghe_n.normal"] = doghe(rng)
    out["onda"], out["onda_n.normal"] = onda(rng)
    out["velo"], out["soff"] = velo(), soffitto(rng)
    return out


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    mat = lambda n, **kw: bng.material(f"mp_{group}_{n}", color_map=f"{t}{n}.png", vert_color=True, **kw)
    return c.materials(group, rel) + [
        mat("ondul", normal_map=t + "ondul_n.normal.png", roughness=0.4, metallic=0.25, ground_type="METAL"),
        mat("doghe", normal_map=t + "doghe_n.normal.png", roughness=0.8, ground_type="WOOD"),
        mat("onda", normal_map=t + "onda_n.normal.png", roughness=0.5, metallic=0.2, ground_type="METAL"),
        mat("velo", roughness=0.5, alpha_test=90, double_sided=True, ground_type="METAL"),
        mat("soff", roughness=0.6, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ the made-up brands
def stemma(kind):
    """The emblem of a brand on a clear ground: 'shall' a snail, 'pb' a daisy, 'ene' the beast of fuel_stations."""
    n = 256
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if kind == "shall":
        d.rounded_rectangle([4, 4, n - 5, n - 5], 26, fill=(250, 250, 246), outline=(212, 212, 206), width=4)
        d.pieslice([28, 120, 240, 262], 180, 360, fill=ROSSO)
        d.ellipse([62, 40, 206, 184], fill=GIALLO, outline=ROSSO, width=11)
        a = np.linspace(0, 4.4 * math.pi, 90)
        d.line([(134 + (6 + 4.0 * t) * math.cos(t), 112 + (6 + 4.0 * t) * math.sin(t)) for t in a], fill=ROSSO, width=10, joint="curve")
        d.line([(44, 176), (30, 116)], fill=ROSSO, width=9), d.line([(56, 176), (52, 112)], fill=ROSSO, width=9)
        d.ellipse([22, 104, 38, 120], fill=ROSSO), d.ellipse([44, 100, 60, 116], fill=ROSSO)
    elif kind == "pb":
        d.ellipse([4, 4, n - 5, n - 5], fill=(248, 248, 246))
        for r, w, col in ((104, 34, (0, 120, 60)), (84, 28, (120, 190, 50)), (62, 22, (250, 224, 60))):
            for i in range(12):
                a = 2 * math.pi * i / 12 + (0.26 if r == 84 else 0)
                x, y = n / 2 + math.cos(a) * r * 0.62, n / 2 + math.sin(a) * r * 0.62
                e = r * 0.36
                d.ellipse([x - e, y - e, x + e, y + e], fill=col)
        d.ellipse([104, 104, 152, 152], fill=(255, 252, 226))
    else:
        d.rounded_rectangle([4, 4, n - 5, n - 5], 18, fill=(252, 206, 20))
        signs_before.emblem(d, "creature", (22, 22, n - 22, n - 22), (26, 26, 26), (215, 40, 25))
    return im


def pilone(w, h, name, bg, fg, kind, rows, led, sub=None, foot=None):
    """The face of a price pillar: emblem and name, the shop's board, the prices in lights."""
    im = Image.new("RGBA", (w, h), bg + (255,))
    d = ImageDraw.Draw(im)
    top = int(h * 0.3)
    d.rectangle([0, 0, w, top], fill=(236, 236, 230))
    e = stemma(kind).resize((int(top * 0.66),) * 2, Image.LANCZOS)
    im.alpha_composite(e, ((w - e.width) // 2, int(top * 0.26)))
    d.text((w * 0.72 if kind == "pb" else w / 2, top * 0.14), name, font=k.font(INTER_BL, int(top * 0.17)), fill=fg, anchor="mm")
    y = top
    if sub:
        b = sub.resize((w, int(w * sub.height / sub.width)), Image.LANCZOS)
        im.paste(b, (0, y))
        y += b.height
    rh = (h - y - (int(h * 0.06) if foot else 0)) / len(rows)
    for i, (t, p) in enumerate(rows):
        yy = y + rh * (i + 0.5)
        d.text((w * 0.05, yy), t, font=k.font(INTER_B, int(min(rh * 0.3, w * 0.062))), fill=WHITE if sum(bg) < 480 else (30, 30, 30), anchor="lm")
        d.rounded_rectangle([w * 0.45, yy - rh * 0.38, w * 0.96, yy + rh * 0.38], 6, fill=(14, 20, 16))
        d.text((w * 0.92, yy), p, font=k.font(INTER_BL, int(min(rh * 0.66, w * 0.19))), fill=led, anchor="rm")
    if foot:
        d.rectangle([0, h * 0.94, w, h], fill=foot[1])
        d.text((w / 2, h * 0.97), foot[0], font=k.font(INTER_BL, int(h * 0.04)), fill=foot[2], anchor="mm")
    return im


PREZZI = (("Senza pb 95", "1.87"), ("Senza pb 98", "2.02"), ("Diesel", "1.97"), ("Diesel plus", "2.12"), ("LPG", "0.97"))


def izi(w, h, bg, fg, vert=False):
    """The shop and restaurant of Coldrerio: 'izi stop' with a fork and a knife crossed."""
    W, H = (h, w) if vert else (w, h)
    im = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(im)
    f = ck.font(ck.SERIF, int(min(H * 0.62, W * 0.2)))
    cx = W * 0.44
    d.text((cx - H * 0.3, H * 0.52), "izi", font=f, fill=fg, anchor="rm"), d.text((cx + H * 0.3, H * 0.52), "stop", font=f, fill=fg, anchor="lm")
    q, w_ = H * 0.3, max(3, int(H * 0.06))
    d.line([(cx - q * 0.7, H / 2 + q), (cx + q * 0.7, H / 2 - q)], fill=fg, width=w_), d.line([(cx + q * 0.7, H / 2 + q), (cx - q * 0.7, H / 2 - q)], fill=fg, width=w_)
    d.ellipse([cx + q * 0.5, H / 2 - q * 1.35, cx + q * 0.95, H / 2 - q * 0.6], fill=fg)
    return im.rotate(90, expand=True) if vert else im


def carica(name, col, w=150, h=420):
    """The face of a fast charger: name, screen, two plugs."""
    im = Image.new("RGBA", (w, h), (244, 244, 242, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 70], fill=col)
    d.text((w / 2, 35), name, font=k.font(INTER_BL, int(w * 1.35 / max(len(name), 5))), fill=WHITE, anchor="mm")
    d.rounded_rectangle([22, 92, w - 22, 190], 8, fill=(20, 28, 40)), d.text((w / 2, 140), "350 kW", font=k.font(INTER_B, 24), fill=(120, 230, 180), anchor="mm")
    for x in (44, w - 44):
        d.rounded_rectangle([x - 16, 226, x + 16, 292], 8, fill=(34, 36, 40)), d.arc([x - 22, 270, x + 22, 400], 0, 180, fill=(30, 30, 32), width=8)
    return im


def interno(w, h, rng, kind="shop", frame=(52, 48, 44), panes=2):
    """A tall window with what stands behind it: 'shop' shelves with goods, 'bar' tables and hanging lamps."""
    def dentro(d, size, rng):
        W, H = size
        d.rectangle([0, 0, W, int(H * 0.2)], fill=(96, 78, 58))
        for x in range(int(rng.integers(8, 26)), W, 46):
            d.rectangle([x, int(H * 0.12), x + 22, int(H * 0.135)], fill=(255, 246, 214))
        if kind == "bar":
            for x in range(int(rng.integers(12, 40)), W, 62):
                d.line([(x, int(H * 0.2)), (x, int(H * 0.36))], fill=(40, 40, 40), width=2), d.ellipse([x - 9, int(H * 0.36), x + 9, int(H * 0.41)], fill=(250, 214, 130))
                d.rectangle([x - 20, int(H * 0.76), x + 20, int(H * 0.78)], fill=(170, 124, 76)), d.line([(x, int(H * 0.78)), (x, H)], fill=(60, 56, 52), width=4)
                d.rectangle([x + 23, int(H * 0.68), x + 34, H], fill=(70, 110, 66))
        else:
            for i in range(4):
                y = int(H * (0.56 + 0.13 * i))
                d.rectangle([0, y, W, y + 3], fill=(120, 118, 112))
                x = 2
                while x < W:
                    q, t = int(rng.integers(6, 15)), int(H * rng.uniform(0.05, 0.1))
                    d.rectangle([x, y - t, x + q, y - 1], fill=tuple(int(v) for v in rng.integers(70, 215, 3)))
                    x += q + 2
    return ck.curtain_cell(w, h, rng, frame=frame, mull=panes, base=(58, 62, 62), sky=26, inside=dentro)
