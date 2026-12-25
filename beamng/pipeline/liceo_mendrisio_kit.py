"""The pieces of the school of Mendrisio modelled by hand (liceo_mendrisio.py): the facades of prefabricated panels and
window rows of the 1970s, their flat gravel roofs with skylights, the galvanised escape stair, the pictures.

Frame of the whole campus (FRAME): u runs along the north front of the main block (east-north-east), v to its left, z
absolute. A block is the rectangle (u0, u1, v0, v1); its sides are S, E, N, W (0..3), s from left to right as seen.
"""
import math

import case_kit as ck
import numpy as np
import stazioni_kit as sk
from case_kit import Frame, tint
from PIL import Image, ImageDraw
from shapely.geometry import box
from stazioni_kit import METAL, STONE_M, Side

FRAME = Frame((8740.6, -14214.4), (8768.7, -14202.6))
S, E, N, W = 0, 1, 2, 3
PANEL = (214, 220, 226)          # the enamelled panels, a cold white
ALU = (190, 196, 200)
BAND = (170, 172, 170)           # the grey band under the top floor
CONCRETE = (182, 178, 170)
CREAM = (240, 233, 214)
PLASTER_W = (228, 224, 214)
GRAVEL = (134, 128, 121)
GRAVEL_MAT, GRAVEL_MEAN = "mp_kit_gravel", (150, 150, 150)
GALV = (146, 151, 154)
JOINT = (118, 124, 128)


def grow(r, o):
    return (r[0] - o, r[1] + o, r[2] - o, r[3] + o)


def shade(c, k):
    return tuple(int(min(255, max(0, q * k))) for q in c)


class Pen:
    """The two meshes, the atlas and the dice of one building."""

    def __init__(self, m, d, A, seed=1):
        self.m, self.d, self.A = m, d, A
        self.rng = np.random.default_rng(seed)

    def side(self, r, i):
        P = sk.box_outline(*r)
        return Side(P[i], P[(i + 1) % 4])

    def flat(self, geom, z, col, up=True, mat=STONE_M, tile=1.0):
        sk.m_flat(self.m, mat, geom, z, col, tile, up)

    def units(self, s, a, b, n, rows, reveal=0.1, joints=True):
        """The facade from a to b in n bays. rows, from the bottom: (z0, z1, colour) a panel in every bay, (z0, z1, cells)
        a window in every bay (a name, or a list with one name a bay)."""
        w = (b - a) / n
        for z0, z1, what in rows:
            cells = [what] * n if isinstance(what, str) else what if isinstance(what, list) else None
            for i in range(n):
                g = box(a + i * w, z0, a + (i + 1) * w, z1)
                if cells is None:
                    s.panel(self.m, STONE_M, g, shade(what, self.rng.uniform(0.965, 1.03)))
                    continue
                hole = box(a + i * w + 0.06, z0 + 0.04, a + (i + 1) * w - 0.06, z1 - 0.05)
                s.panel(self.m, STONE_M, g.difference(hole), ALU)
                s.rims(self.m, STONE_M, g.buffer(0.5, join_style="mitre").difference(hole), shade(ALU, 0.8), -reveal, 0.0, holes_only=True)
                s.fill(self.m, self.A, cells[i], hole, -reveal)
        if joints:
            z0, z1 = rows[0][0], rows[-1][1]
            for i in range(n + 1):
                x = a + i * w
                s.panel(self.d, STONE_M, box(x - 0.016, z0, x + 0.016, z1), JOINT, 0.014)

    def spans(self, s, spans, **kw):
        for a, b, n, rows in spans:
            self.units(s, a, b, n, rows, **kw)

    def awning(self, s, a, b, z, out=0.6, col=(226, 224, 214)):
        """The thin pale sun screen over a ribbon window."""
        P = s.P
        for q in (1, -1):
            self.d.face(STONE_M, P(a, z, 0.02), P(b, z, 0.02), P(b, z - 0.14, out), P(a, z - 0.14, out), (0, 0, q), shade(col, 1.0 if q > 0 else 0.75))
        s.box(self.d, a, b, z - 0.2, z - 0.13, col, out + 0.03, out - 0.02, STONE_M)

    def roof(self, r, zg, ze, rim=0.34, col=(232, 234, 234), gravel=GRAVEL):
        """The gravel at zg and the metal coping at ze."""
        out, inn = box(r[0], r[2], r[1], r[3]), box(r[0] + rim, r[2] + rim, r[1] - rim, r[3] - rim)
        self.m.poly_flat(GRAVEL_MAT, sk.box_outline(r[0] + rim, r[1] - rim, r[2] + rim, r[3] - rim), zg, True, tint(gravel, GRAVEL_MEAN), 2.5)
        self.flat(out.difference(inn), ze, col)
        self.m.ring(STONE_M, sk.box_outline(r[0] + rim, r[1] - rim, r[2] + rim, r[3] - rim), zg, ze, shade(col, 0.85), inward=True)

    def walls(self, r, z0, z1, col, skip=(), step=2.6):
        """Four plain walls, in panels when step is set."""
        for i in range(4):
            if i not in skip:
                s = self.side(r, i)
                self.units(s, 0, s.L, max(1, round(s.L / step)) if step else 1, [(z0, z1, col)], joints=bool(step))

    def upstand(self, r, zr, zt, slits=()):
        """The raised middle of a pavilion's roof; slits: the sides with the low strip of glass under the fascia."""
        for i in range(4):
            s = self.side(r, i)
            n = max(1, round(s.L / 2.6))
            rows = [(zr, zr + 0.12, PANEL), (zr + 0.12, zr + 0.5, "lou"), (zr + 0.5, zt, PANEL)] if i in slits else [(zr, zt, PANEL)]
            self.units(s, 0, s.L, n, rows, reveal=0.06)
        self.roof(r, zt - 0.12, zt)

    def skylight(self, u, v, z, w=1.2):
        """A white dome on its curb."""
        h = w / 2
        self.m.box(STONE_M, u - h, u + h, v - h, v + h, z, z + 0.28, (206, 208, 206), skip=("-z",))
        q = h - 0.07
        R = [(u + a * q, v + b * q, z + 0.29) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        T = [(u + a * q * 0.55, v + b * q * 0.55, z + 0.47) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        c = (242, 244, 242)
        for i, nn in enumerate(((0, -1, 1), (1, 0, 1), (0, 1, 1), (-1, 0, 1))):
            j = (i + 1) % 4
            self.d.face(METAL, R[i], R[j], T[j], T[i], tuple(x / math.sqrt(2) for x in nn), shade(c, 0.95 if i % 2 else 1.0))
        self.d.face(METAL, *T, (0, 0, 1), c)

    def vent(self, u, v, z):
        W = self.m.F.W
        for a, b, r in ((0, 0.35, 0.2), (0.35, 0.42, 0.34), (0.5, 0.57, 0.3), (0.65, 0.75, 0.22)):
            self.d.tube(METAL, [W(u, v, z + a), W(u, v, z + b)], r, (228, 230, 228), 8)
            t = np.linspace(0, 2 * math.pi, 9)[:-1]
            self.d.poly_flat(METAL, [(u + r * math.cos(x), v + r * math.sin(x)) for x in t], z + b, True, (228, 230, 228))
        self.d.tube(METAL, [W(u, v, z + 0.4), W(u, v, z + 0.7)], 0.16, (190, 192, 190), 6)

    def slab(self, r, z0, z1, col, mat=STONE_M):
        self.m.box(mat, r[0], r[1], r[2], r[3], z0, z1, col)

    def post(self, u, v, z0, z1, r=0.05, col=GALV):
        self.m.tube(METAL, [self.m.F.W(u, v, z0), self.m.F.W(u, v, z1)], r, col, 8)

    def flight(self, u0, u1, a, b):
        """A steel flight of stairs between the frame heights a = (v, z) and b: two stringers, open treads, the rails."""
        (va, za), (vb, zb) = a, b
        W = self.m.F.W
        nn = np.array([0, -(zb - za), vb - va]) / math.hypot(zb - za, vb - va)
        nn = nn * (1 if nn[2] > 0 else -1)
        for q in (1, -1):                      # what a car or a walker touches: one sloped plate under the treads
            self.m.face(METAL, (u0, va, za - 0.06), (u1, va, za - 0.06), (u1, vb, zb - 0.06), (u0, vb, zb - 0.06), tuple(q * nn), shade(GALV, 0.72))
        n = 10
        for i in range(n):
            v, z = va + (vb - va) * (i + 0.5) / n, za + (zb - za) * (i + 1) / n
            self.d.box(METAL, u0, u1, v - 0.15, v + 0.15, z - 0.04, z, GALV)
        for u in (u0, u1):
            for x in (0, 1):
                self.d.face(METAL, (u, va, za - 0.2), (u, vb, zb - 0.2), (u, vb, zb + 0.04), (u, va, za + 0.04), (1 - 2 * x, 0, 0), GALV)
            for h in (1.0, 0.68, 0.36):
                self.d.tube(METAL, [W(u, va, za + h), W(u, vb, zb + h)], 0.02, shade(GALV, 1.12), 5)
            for t in (0.02, 0.35, 0.67, 0.98):
                p = (u, va + (vb - va) * t, za + (zb - za) * t)
                self.d.tube(METAL, [W(*p), W(p[0], p[1], p[2] + 1.0)], 0.02, shade(GALV, 1.12), 5)

    def landing(self, r, z, rails):
        """A steel landing; rails: the rail lines [(p, q)]."""
        self.m.box(METAL, r[0], r[1], r[2], r[3], z - 0.14, z, GALV)
        for p, q in rails:
            sk.rail(self.d, self.d, [p, q], z, 1.05, shade(GALV, 1.12), post=1.2)


# ------------------------------------------------------------------ pictures
def veneziana(w, h, rng, col=(170, 172, 176), down=1.0, gaps=0.0, pitch=5):
    """A window behind its outside venetian blind, let down to the share `down` of its height; gaps: the share of the slats
    that stand open and shine."""
    im = ck.glass(w, h, rng, base=(44, 50, 54), sky=40)
    d = ImageDraw.Draw(im)
    if down < 1.0:
        classe(d, (0, int(h * down), w, h), rng)
    y1 = int(h * down)
    d.rectangle([0, 0, w, y1], fill=col)
    for y in range(0, y1, pitch):
        k = rng.uniform(0.95, 1.05)
        d.rectangle([0, y, w, y + pitch - 2], fill=shade(col, k))
        d.line([(0, y + pitch - 1), (w, y + pitch - 1)], fill=shade(col, 0.72))
        if rng.random() < gaps:
            d.rectangle([0, y, w, y + pitch - 2], fill=shade(col, 1.32))
    for x in (0.18, 0.5, 0.82):
        d.line([(w * x, 0), (w * x, y1)], fill=shade(col, 0.88))
    d.rectangle([0, y1 - 5, w, y1], fill=shade(col, 0.62))
    d.rectangle([0, 0, w - 1, h - 1], outline=(150, 156, 160), width=3)
    return im


def classe(d, r, rng):
    """A classroom behind the glass: a dim wall, desks, lamps."""
    x0, y0, x1, y1 = r
    h = y1 - y0
    if h < 12:
        return
    d.rectangle([x0, y0 + h * 0.62, x1, y1], fill=(58, 60, 58))
    for i in range(3):
        x = x0 + (x1 - x0) * (0.08 + 0.33 * i + rng.uniform(-0.04, 0.04))
        d.polygon([(x, y0 + h * 0.74), (x + 58, y0 + h * 0.72), (x + 66, y0 + h * 0.79), (x + 6, y0 + h * 0.81)], fill=(150, 146, 134))
        d.line([(x + 10, y0 + h * 0.81), (x + 10, y0 + h * 0.95)], fill=(96, 98, 98), width=2)
    for i in range(2):
        d.rectangle([x0 + (x1 - x0) * (0.12 + 0.5 * i), y0 + h * 0.1, x0 + (x1 - x0) * (0.36 + 0.5 * i), y0 + h * 0.13], fill=(214, 216, 204))


def vetro(w, h, rng, leaves=2, curtain=None, frame=(196, 201, 204), inside=classe, bar=5):
    """Clear glass in its aluminium frame; curtain: the share of every leaf behind a pale curtain."""
    im = ck.glass(w, h, rng, base=(48, 56, 58), sky=46)
    d = ImageDraw.Draw(im)
    if inside:
        inside(d, (0, 0, w, h), rng)
    if curtain:
        for i in range(leaves):
            x1 = w * (i + 1) / leaves
            x0 = x1 - w / leaves * curtain
            d.rectangle([x0, 0, x1, h], fill=(176, 178, 168))
            for x in range(int(x0), int(x1), 7):
                d.line([(x, 0), (x, h)], fill=(146, 149, 141), width=2)
    for i in range(leaves + 1):
        x = w * i / leaves
        d.rectangle([x - bar, 0, x + bar, h], fill=frame)
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=bar)
    return im


def nastro(w, h, rng, col=None):
    """A bay of the ribbon window of the top floor: two sashes; col: its blind."""
    if col:
        im = Image.new("RGBA", (w, h), col + (255,))
        d = ImageDraw.Draw(im)
        for x in range(0, w, 9):
            d.line([(x, 0), (x, h)], fill=shade(col, 0.92))
    else:
        im = vetro(w, h, rng, 2, 0.0, inside=None, bar=1)
        d = ImageDraw.Draw(im)
        a = rng.uniform(0.6, 0.8)
        for x in range(int(w * a), int(w * 0.96), 6):
            d.rectangle([x, 0, x + 4, h], fill=shade((158, 164, 148), rng.uniform(0.85, 1.1)))
        d.rectangle([w * 0.06, h * 0.72, w * 0.3, h * 0.78], fill=(120, 122, 116))
    for x in (0, w / 2, w):
        d.rectangle([x - 4, 0, x + 4, h], fill=(186, 191, 194))
    d.rectangle([0, 0, w - 1, h - 1], outline=(186, 191, 194), width=4)
    return im


def porta(w, h, rng, col=(120, 128, 132), leaves=2):
    im = vetro(w, h, rng, leaves, None, frame=col, inside=None, bar=8)
    d = ImageDraw.Draw(im)
    d.rectangle([0, h * 0.8, w, h], fill=col)
    for i in range(leaves):
        d.rectangle([w * (i + 0.5) / leaves - w * 0.12, h * 0.5, w * (i + 0.5) / leaves + w * 0.12, h * 0.52], fill=(206, 208, 208))
    return im


def pannello_rosa(w, h, rng):
    """The faded red panel of the blocks at the south: rust red run out over white."""
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1)
    f = np.asarray(Image.fromarray((rng.random((24, 12)) * 255).astype(np.uint8)).resize((w, h), 3), float) / 255
    f = f * 0.5 + 0.5 * np.asarray(Image.fromarray((rng.random((3, 40)) * 255).astype(np.uint8)).resize((w, h), 3), float) / 255
    k = np.clip(0.55 + 0.5 * f - 0.55 * np.abs(y - 0.42), 0.15, 0.95)[..., None]
    c = k * np.array([214, 158, 142]) + (1 - k) * np.array([226, 214, 208])
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).convert("RGBA")


def atleta(w, h):
    """The runner in three lines on the wall of the gymnasium."""
    k = 2
    im = Image.new("RGBA", (w * k, h * k), (96, 92, 84, 0))
    d = ImageDraw.Draw(im)
    c = (96, 92, 84, 255)
    for i in range(3):
        o = i * 0.035
        P = [(0.04, 0.9 - o), (0.27 + o, 0.9 - o), (0.4 + o, 0.5 + o), (0.36 + o, 0.24 + o), (0.5 - o, 0.16 + o), (0.62 - o, 0.46 - o), (0.98, 0.46 - o)]
        d.line([(x * w * k, y * h * k) for x, y in P], fill=c, width=5, joint="curve")
    d.ellipse([w * k * 0.68, h * k * 0.14, w * k * 0.8, h * k * 0.34], outline=c, width=6)
    return im.resize((w, h), Image.LANCZOS)


def oblo(n, rng):
    im = Image.new("RGBA", (n, n), (40, 40, 42, 0))
    g = ck.glass(n, n, rng, base=(30, 36, 40), sky=50).convert("RGBA")
    mk = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mk).ellipse([1, 1, n - 2, n - 2], fill=255)
    im.paste(g, (0, 0), mk)
    ImageDraw.Draw(im).ellipse([2, 2, n - 3, n - 3], outline=(96, 98, 100, 255), width=9)
    return im


def graffiti(w, h, rng, base):
    """The scribbled side of a pillar."""
    im = Image.new("RGBA", (w, h), base + (255,))
    d = ImageDraw.Draw(im)
    for _ in range(26):
        x, y = rng.uniform(0, w), rng.uniform(h * 0.15, h)
        c = [(232, 234, 238), (28, 60, 128), (30, 30, 34), (176, 40, 52)][int(rng.integers(0, 4))]
        P = [(x, y)]
        for _ in range(5):
            P.append((P[-1][0] + rng.normal(0, w * 0.16), P[-1][1] + rng.normal(0, h * 0.03)))
        d.line(P, fill=c, width=int(rng.integers(2, 5)), joint="curve")
    return im


def scuro(w, h, rng):
    """A dark pane of the gymnasium's monitors: smoked glass in front of the timber of the roof."""
    a = np.linspace(0, 1, h)[:, None] * 24 + rng.normal(0, 3, (h, w))
    c = np.stack([58 + a, 46 + a * 0.8, 38 + a * 0.7], -1)
    im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    for x in range(0, 2 * w, 22):
        d.line([(x, 0), (x - w * 0.6, h)], fill=(44, 34, 28), width=3)
    d.rectangle([0, 0, w - 1, h - 1], outline=(30, 28, 28), width=4)
    return im


def textures():
    from case_kit import dr
    rng = np.random.default_rng(1977)
    A = dr.Atlas(2048)
    w, h = 250, 240
    G, D, L = (168, 170, 175), (136, 139, 146), (206, 208, 210)
    for k in range(3):
        A.put(f"vg{k}", veneziana(w, h, rng, shade(G, 0.95 + 0.06 * k)))
    for k in range(2):
        A.put(f"vd{k}", veneziana(w, h, rng, shade(D, 1 + 0.07 * k)))
    A.put("vw", veneziana(w, h, rng, L))
    A.put("vs0", veneziana(w, h, rng, shade(G, 0.92), gaps=0.12))
    A.put("vs1", veneziana(w, h, rng, shade(G, 0.95), gaps=0.22))
    A.put("vh", veneziana(w, h, rng, L, down=0.4))
    A.put("vb", veneziana(w, h, rng, G, down=0.8))
    A.put("gl0", vetro(w, h, rng))
    A.put("gl1", vetro(w, h, rng))
    A.put("gc", vetro(w, h, rng, 2, 0.35))
    A.put("gp", vetro(w, h, rng, 2, 0.8))
    A.put("big", vetro(300, 240, rng, 1))
    A.put("ingresso", porta(300, 260, rng))
    A.put("porta", porta(200, 260, rng))
    A.put("porta_c", porta(130, 260, rng, (74, 78, 80), 1))
    for k in range(3):
        A.put(f"nas{k}", nastro(280, 120, rng))
    A.put("gia", nastro(280, 120, rng, (226, 178, 66)))
    A.put("lou", vetro(220, 44, rng, 2, None, frame=(150, 156, 160), inside=None, bar=3))
    A.put("strip", vetro(512, 40, rng, 6, None, frame=(120, 124, 126), inside=None, bar=3))
    A.put("scur", scuro(150, 150, rng))
    A.put("oblo", oblo(180, rng))
    A.put("atleta", atleta(256, 128))
    A.put("rosa", pannello_rosa(200, 400, rng))
    A.put("graf_b", graffiti(90, 360, rng, (54, 104, 160)))
    A.put("graf_w", graffiti(60, 360, rng, (222, 224, 226)))
    import cadenazzo_kit as k
    return k.files_of(A, rng), A
