"""The Contra side of the Verzasca dam (zone ti_0_3), part of the step diga_verzasca (diga_verzasca.py): the information
building over the road's fork, the car park with its bays, the railing down to it, the raised barrier of the crest road,
signs and panels.

Plan off the open map (building 400871252, car park 961376321, the railing 1377694405, the barrier); heights of the building
(roof terrace 478.3, upper room 481.5) off the open surface model. Level coordinates, no frame. Business names are parodies.
"""
import math

import numpy as np
import shapely
from PIL import Image, ImageDraw

import case_kit as kit
from breno import Frame

WALL = ((-1840.3, 22606.6), (-1827.9, 22605.6), (-1828.3, 22595.9), (-1829.5, 22593.6), (-1830.7, 22592.9), (-1832.4, 22592.9),
        (-1834.0, 22593.6), (-1834.9, 22594.8), (-1835.3, 22596.5))      # the information building, anticlockwise from the north-west
FOOT, TERRACE, TOP = 473.6, 478.3, 481.7
ROOM = (-1832.1, -1828.3, 22594.2, 22603.6)     # the upper room: x0, x1, y0, y1
# the outer edge of the car park and of the walk up to the dam (x, y, z)
EDGE = ((-1844.6, 22504.0, 467.10), (-1844.2, 22508.0, 467.30), (-1843.4, 22516.0, 467.95), (-1842.6, 22524.0, 468.95), (-1841.8, 22532.0, 469.64),
        (-1841.0, 22540.0, 470.21), (-1839.8, 22548.0, 470.78), (-1839.0, 22556.0, 471.49), (-1838.2, 22564.0, 472.15), (-1837.4, 22572.0, 472.91),
        (-1836.6, 22580.0, 473.82), (-1836.7, 22584.0, 474.44), (-1837.9, 22588.0, 474.52), (-1841.9, 22596.0, 474.92), (-1845.5, 22604.0, 475.11),
        (-1849.1, 22612.0, 475.06), (-1850.7, 22616.0, 474.95), (-1851.9, 22620.0, 474.82), (-1852.7, 22624.0, 474.65), (-1853.1, 22628.0, 474.46))
SURFACE = []                                  # triangles of the level's own ground shapes on the car park (keep_surface)
CONCRETE, PALE, STEEL, WHITE = (188, 186, 178), (222, 220, 212), (150, 155, 158), (245, 245, 242)
CEMENT, METAL, BARS, SHEET = "mp_kit_cemento", "mp_kit_metal", "mp_kit_ringhiera", "mp_kit_lamiera"


def ball(mesh, c, r, col, n=10, k=6):
    """A ball (or a round stone) with the half axes r."""
    c, r = np.asarray(c, float), np.asarray(r, float)
    u, v = np.linspace(0, 2 * np.pi, n + 1), np.linspace(-np.pi / 2, np.pi / 2, k + 1)
    q = lambda i, j: np.array([np.cos(u[i]) * np.cos(v[j]), np.sin(u[i]) * np.cos(v[j]), np.sin(v[j])])
    for i in range(n):
        for j in range(k):
            Q = [q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)]
            tri = [(0, 1, 2), (0, 2, 3)]
            for t in tri[:1] if j == k - 1 else tri[1:] if j == 0 else tri:
                mesh.tri(METAL, [c + Q[e] * r for e in t], sum(Q), [(0, 0), (1, 0), (1, 1)], col)


def bars_picture():
    """Two metres of the steel railing: upright bars between two rails, see-through between them."""
    im = Image.new("RGBA", (512, 256), (150, 154, 156, 0))
    d = ImageDraw.Draw(im)
    for k in range(16):
        x = 16 + 32 * k
        d.rectangle([x - 4, 0, x + 4, 255], fill=(162, 166, 168, 255))
        d.line([(x + 3, 0), (x + 3, 255)], fill=(112, 116, 118, 255), width=2)
    d.rectangle([0, 0, 511, 13], fill=(170, 174, 176, 255))
    d.rectangle([0, 240, 511, 255], fill=(150, 154, 156, 255))
    return im


def sheet_picture():
    """One metre of corrugated metal, the ribs upright."""
    x = np.arange(256)
    k = 214 + 30 * np.sin(x / 256 * 2 * np.pi * 10)
    return Image.fromarray(np.repeat(np.repeat(k[None, :, None], 64, 0), 3, 2).astype(np.uint8))


def cells(A, rng):
    """The pictures of this side in the group's atlas."""
    im = Image.new("RGB", (150, 230), (150, 156, 160))                  # a roller shutter
    d = ImageDraw.Draw(im)
    for y in range(0, 230, 10):
        d.line([(0, y), (149, y)], fill=(112, 118, 122), width=2)
    d.rectangle([0, 0, 149, 229], outline=(96, 100, 104), width=5)
    A.put("serranda", im)
    A.put("porta", kit.curtain_cell(110, 230, rng, mull=2, frame=(60, 64, 68)))
    im = Image.new("RGBA", (900, 300), (0, 0, 0, 0))                    # the name painted on the metal, under two waves
    d = ImageDraw.Draw(im)
    teal = (62, 176, 190, 255)
    for y0, x0, x1 in ((46, 20, 560), (92, 80, 330)):
        d.line([(x, y0 + 14 * math.sin((x - x0) / 62)) for x in range(x0, x1, 6)], fill=teal, width=9, joint="curve")
    kit.ctext(d, (250, 110, 900, 230), "Valle Verzasca", kit.font(kit.INTER_B, 84), teal)
    kit.ctext(d, (560, 20, 900, 90), "infopoint", kit.font(kit.INTER_B, 52), teal)
    A.put("onde", im)
    im = Image.new("RGB", (200, 200), (28, 118, 190))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 6, 200, 130), "i", kit.font(kit.INTER_B, 120), (255, 255, 255))
    kit.ctext(d, (0, 136, 200, 164), "Ente Turistichino", kit.font(kit.INTER_B, 19), (255, 255, 255))
    kit.ctext(d, (0, 164, 200, 190), "Tourist Office", kit.font(kit.INTER_B, 19), (255, 255, 255))
    A.put("info", im)
    im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))                    # the round window
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 117, 117], fill=(196, 200, 202, 255))
    d.ellipse([16, 16, 103, 103], fill=(70, 82, 92, 255))
    A.put("oblo", im)
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))                    # the old valve wheel
    d = ImageDraw.Draw(im)
    rust = (96, 60, 40, 255)
    d.ellipse([4, 4, 195, 195], outline=rust, width=18)
    for t in (0, 90):
        c, q = math.cos(math.radians(t)), math.sin(math.radians(t))
        d.line([(100 - 92 * c, 100 - 92 * q), (100 + 92 * c, 100 + 92 * q)], fill=rust, width=22)
    d.ellipse([80, 80, 119, 119], fill=(70, 46, 34, 255))
    A.put("ruota", im)
    im = Image.new("RGB", (1000, 420), (246, 246, 242))                 # the banner of the bungee jump
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 189, 419], fill=(28, 28, 30))
    kit.ctext(d, (0, 20, 190, 260), "008", kit.font(kit.INTER_B, 92), (250, 250, 250))
    kit.ctext(d, (0, 250, 190, 330), "SALTA!", kit.font(kit.INTER_B, 46), (240, 120, 30))
    kit.ctext(d, (0, 330, 190, 390), "VERZASCA", kit.font(kit.INTER_B, 30), (250, 250, 250))
    d.text((214, 18), "220 m", font=kit.font(kit.INTER_B, 34), fill=(60, 60, 64))
    kit.ctext(d, (200, 50, 1000, 160), "Gianni Bondi", kit.font(kit.INTER_B, 56), (70, 70, 74))
    kit.ctext(d, (200, 130, 1000, 240), "OCCHIO DORATO", kit.font(kit.INTER_B, 84), (150, 170, 40))
    kit.ctext(d, (200, 236, 1000, 320), "Sei pronto?", kit.font(kit.INTER_B, 62), (30, 30, 34))
    kit.ctext(d, (200, 316, 1000, 390), "Il salto più famoso della valle", kit.font(kit.INTER_B, 42), (30, 30, 34))
    A.put("salto", im)
    im = Image.new("RGB", (200, 160), (214, 30, 38))
    d = ImageDraw.Draw(im)
    d.rectangle([84, 30, 116, 130], fill=(255, 255, 255))
    d.rectangle([50, 64, 150, 96], fill=(255, 255, 255))
    A.put("bandiera", im)
    im = Image.new("RGB", (420, 300), (236, 234, 226))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 419, 52], fill=(44, 82, 112))
    kit.ctext(d, (0, 4, 420, 50), "DIGA DI CONTRA · 1965", kit.font(kit.INTER_B, 30), (250, 250, 250))
    d.polygon([(24, 90), (196, 90), (150, 210), (110, 262), (72, 210)], fill=(186, 184, 176), outline=(90, 90, 88))
    for i, t in enumerate(("altezza 220 m", "coronamento 380 m", "calcestruzzo", "660 000 m³", "lago 470 m s.l.m.")):
        d.text((214, 78 + 38 * i), t, font=kit.font(kit.INTER_B, 22), fill=(50, 54, 58))
    A.put("pannello", im)
    im = Image.new("RGB", (120, 160), (20, 80, 170))
    kit.ctext(ImageDraw.Draw(im), (0, 0, 120, 160), "P", kit.font(kit.INTER_B, 120), (255, 255, 255))
    A.put("parcheggio", im)


def keep_surface(P3):
    """The car park's triangles (n, 3, 3) of a ground shape: the paint is laid on them."""
    c = P3.mean(1)
    k = (c[:, 0] > -1848) & (c[:, 0] < -1826) & (c[:, 1] > 22498) & (c[:, 1] < 22580) & (c[:, 2] < 476)
    if k.any():
        SURFACE.append(P3[k])


def lot_z(x, y):
    """The car park's height at (x, y); beside it, that of its nearest corner."""
    T = np.concatenate(SURFACE)
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    D = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(D) > 1e-3
    D = np.where(ok, D, 1.0)
    u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / D
    v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / D
    k = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    if k.any():
        return float((u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[k].max())
    P = T.reshape(-1, 3)
    return float(P[np.argmin(np.hypot(P[:, 0] - x, P[:, 1] - y)), 2])


def fence(solid, decor, pts, step=2.0, h=1.1, inset=0.15):
    """The steel railing along (x, y, z) points, `inset` metres to the right of their direction: a hand rail, a curtain of
    upright bars (a see-through picture, solid for cars) and a post every `step` metres."""
    p = np.asarray(pts, float)
    t = np.gradient(p[:, :2], axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.c_[t[:, 1], -t[:, 0], 0 * t[:, 0]]
    p = p + n * inset
    solid.tube(METAL, p + [0, 0, h - 0.03], 0.035, STEEL, k=4)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    lo, hi = np.array([0, 0, 0.09]), np.array([0, 0, h - 0.05])
    for i in range(len(p) - 1):
        a, b, u0, u1 = p[i], p[i + 1], s[i] / 2, s[i + 1] / 2
        for k in (-1, 1):
            o = (n[i] + n[i + 1]) / 2 * k
            solid.quad(BARS, [a + lo + o * 0.01, b + lo + o * 0.01, b + hi + o * 0.01, a + hi + o * 0.01], o, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)],
                       (255, 255, 255))
    for q in np.linspace(0.05, s[-1] - 0.05, int(s[-1] / step) + 1):
        c = np.array([np.interp(q, s, p[:, k]) for k in range(3)])
        decor.tube(METAL, [c - [0, 0, 0.05], c + [0, 0, h]], 0.045, STEEL, k=4)


class ContraSide:
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = 473.0, 484.5

    def outline(self):
        return shapely.Polygon(WALL).buffer(0.9)

    def build(self, A, g):
        self.info(A)
        self.lot(A)
        fence(self.m, self.d, EDGE)
        self.gate(A)
        self.signs(A)

    def info(self, A):
        """Two drums of corrugated metal: the low one round the nose of the fork, over it the room under a quarter of a vault."""
        m, d = self.m, self.d
        grey = (200, 206, 212)
        m.ring(SHEET, WALL, FOOT, TERRACE + 0.45, grey, 1.0)
        m.ring(SHEET, np.array(shapely.Polygon(WALL).buffer(-0.12, join_style="mitre").exterior.coords)[:-1], TERRACE, TERRACE + 0.45, grey, 1.0, inward=True)
        m.poly_flat(CEMENT, WALL, TERRACE + 0.02, True, (120, 118, 114), 12.0)
        x0, x1, y0, y1 = ROOM
        t = np.linspace(0, np.pi / 2, 9)
        arc = np.c_[x0 + (x1 - x0) * np.sin(t), TERRACE + 0.3 + (TOP - TERRACE - 0.3) * np.cos(t)]
        m.wall(SHEET, (x0, y0), (x0, y1), TERRACE, TOP, (-1, 0), grey)
        for (xa, za), (xb, zb) in zip(arc[:-1], arc[1:]):
            n = np.array([zb - za, 0.0, xa - xb]) * -1.0
            m.quad(SHEET, [(xa, y0, za), (xa, y1, za), (xb, y1, zb), (xb, y0, zb)], n / np.linalg.norm(n), [(0, 0), (y1 - y0, 0), (y1 - y0, 1), (0, 1)], grey)
            for y, s in ((y0, -1.0), (y1, 1.0)):
                m.quad(SHEET, [(xa, y, TERRACE), (xb, y, TERRACE), (xb, y, zb), (xa, y, za)], (0, s, 0), [(xa, TERRACE), (xb, TERRACE), (xb, zb), (xa, za)], grey)
        d.picture("mp_kit_cut", x0 + 1.0, y0, TERRACE + 0.9, 0.8, 0.8, "-v", A, "oblo")
        d.picture("mp_kit_atlas", x0 + 2.15, y0, TERRACE + 0.55, 1.25, 1.25, "-v", A, "info", off=0.05)
        # the wall along the dam's road: shutters under a glass and steel canopy, a door
        a, b = np.array(WALL[0]), np.array(WALL[-1])
        for s in (0.30, 0.46, 0.62):
            self.on_wall(A, "serranda", a, b, s, 474.95, 1.6, 2.4)
        self.on_wall(A, "porta", a, b, 0.80, 474.9, 1.1, 2.3)
        e = (b - a) / np.linalg.norm(b - a)
        n = np.array([e[1], -e[0]])
        n = n if n[0] < 0 else -n
        q = lambda s, o, z: np.array([*(a + (b - a) * s + n * o), z])
        for up in (1, -1):
            m.quad(METAL, [q(0.2, 0, 478.0 + up * 0.03), q(0.74, 0, 478.0 + up * 0.03), q(0.74, 2.3, 477.7 + up * 0.03), q(0.2, 2.3, 477.7 + up * 0.03)],
                   (0, 0, up), [(0, 0), (1, 0), (1, 1), (0, 1)], (176, 190, 198))
        for s in np.linspace(0.2, 0.74, 5):
            d.tube(METAL, [q(s, 0, 477.85), q(s, 2.3, 477.62)], 0.04, STEEL, k=4)
        d.tube(METAL, [q(0.2, 2.3, 477.66), q(0.74, 2.3, 477.66)], 0.04, STEEL, k=4)
        # the name on the round nose
        nose = np.array(WALL[2:])[::-1]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(nose, axis=0), axis=1))]
        f0, f1 = 0.04 * L[-1], 0.74 * L[-1]
        cuts = np.unique(np.r_[f0, L[(L > f0) & (L < f1)], f1])
        pt = lambda v: np.array([np.interp(v, L, nose[:, 0]), np.interp(v, L, nose[:, 1])])
        (ua, va), (ub, _), _, (_, vb) = A.uv("onde")
        c = np.array(shapely.Polygon(WALL).centroid.coords[0])
        for v0, v1 in zip(cuts[:-1], cuts[1:]):
            p, r = pt(v0), pt(v1)
            o = np.array([(r - p)[1], -(r - p)[0]]) / np.linalg.norm(r - p)
            o = o if np.dot(p - c, o) > 0 else -o
            u = [ua + (ub - ua) * (v - f0) / (f1 - f0) for v in (v0, v1)]
            z0, z1 = 475.9, 475.9 + (f1 - f0) / 3.0
            d.quad("mp_kit_cut", [[*(p + o * 0.05), z0], [*(r + o * 0.05), z0], [*(r + o * 0.05), z1], [*(p + o * 0.05), z1]], [*o, 0.0],
                   [(u[0], va), (u[1], va), (u[1], vb), (u[0], vb)], (255, 255, 255))
        # the bed of stones in front of it, with the old valve wheel and the three balls
        rng = np.random.default_rng(1965)
        c, z = np.array([-1831.4, 22592.6]), 474.45
        bed = [(c[0] + 3.1 * math.cos(t), c[1] - 0.1 + 1.9 * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 12)]
        m.prism(CEMENT, bed, z - 0.3, z + 0.28, CONCRETE, 6.0)
        for _ in range(26):
            t, q_ = rng.uniform(math.pi * 1.04, math.pi * 1.96), rng.uniform(0.3, 0.88)
            w = rng.uniform(0.25, 0.5)
            x, y = c[0] + 3.1 * q_ * math.cos(t), c[1] - 0.1 + 1.9 * q_ * math.sin(t)
            g = int(rng.uniform(120, 176))
            ball(d, (x, y, z + 0.3), (w, w * 0.8, w * 0.6), (g, g + 2, g + 4), 6, 4)
        for x, y, zz, r, col in ((-1832.6, 22591.9, 0.62, 0.34, (60, 130, 110)), (-1831.8, 22591.8, 0.6, 0.32, (50, 90, 150)),
                                 (-1832.2, 22591.9, 1.2, 0.36, (80, 150, 130))):
            ball(d, (x, y, z + zz), (r, r, r), col, 10, 6)
        for s in ("-v", "+v"):
            d.picture("mp_kit_cut", -1830.4, 22591.7, z + 0.35, 1.7, 1.7, s, A, "ruota", off=0.04)

    def on_wall(self, A, cell, a, b, s, z, w, h, mat="mp_kit_atlas"):
        """A picture on the wall from a to b (the building on the left), its middle at the fraction s."""
        t = (b - a) / np.linalg.norm(b - a)
        inside = np.array(shapely.Polygon(WALL).centroid.coords[0])
        n = np.array([t[1], -t[0]])
        n = n if np.dot((a + b) / 2 - inside, n) > 0 else -n
        r = np.array([-n[1], n[0]])                                    # to the right of who looks at it
        c = a + (b - a) * s + n * 0.03
        P = [np.array([*(c + r * k * w / 2), zz]) for k, zz in ((-1, z), (1, z), (1, z + h), (-1, z + h))]
        self.d.quad(mat, P, np.array([*n, 0.0]), A.uv(cell), (255, 255, 255))

    def paint(self, p, q, w=0.12, col=WHITE):
        """A painted line on the car park, laid on its slope in pieces."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        n = max(1, int(np.linalg.norm(q - p) / 0.8))
        t = (q - p) / np.linalg.norm(q - p)
        s = np.array([-t[1], t[0]]) * w / 2
        L = [p + (q - p) * k / n for k in range(n + 1)]
        at = lambda v: np.array([*v, lot_z(v[0], v[1]) + 0.025])
        for a, b in zip(L[:-1], L[1:]):
            self.d.quad(METAL, [at(a - s), at(b - s), at(b + s), at(a + s)], (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], col)

    def lot(self, A):
        """The bays as they are on the aerial picture: aslant north of the yellow crossing, square to the edge south of it."""
        o, t = np.array([-1844.35, 22506.0]), np.array([0.105, 0.99447])
        n = np.array([t[1], -t[0]])
        for k in range(17):
            p = o + t * 2.5 * k
            self.paint(p + n * 0.4, p + n * 5.2)
        self.paint(o + n * 5.2, o + t * 40.0 + n * 5.2)
        for k in range(8):
            p = o + t * (52.6 + 3.0 * k)
            self.paint(p + n * 0.5, p + n * 4.4 - t * 3.9)

        # the ticket machine
        x, y = -1838.2, 22571.0
        z = lot_z(x, y)
        self.m.box(METAL, x - 0.2, x + 0.2, y - 0.17, y + 0.17, z, z + 1.65, (70, 78, 84), skip=("-z",))
        self.m.box(METAL, x + 0.2, x + 0.21, y - 0.12, y + 0.12, z + 1.05, z + 1.4, (190, 205, 215), skip=("-z", "-u"))

    def board(self, A, cell, x, y, z, face, w, h, low=1.0):
        """A board on two posts whose picture looks along the direction `face`."""
        f = np.asarray(face, float) / np.hypot(*face)
        r = np.array([-f[1], f[0]])
        c = np.array([x, y], float)
        for s in (-1, 1):
            b = np.array([*(c + r * s * (w / 2 - 0.08)), z])
            self.m.tube(METAL, [b, b + [0, 0, low + h]], 0.04, STEEL, k=6)
        q = lambda s, off, zz: np.array([*(c + r * s * w / 2 + f * off), zz])
        self.d.quad("mp_kit_atlas", [q(-1, 0.07, z + low), q(1, 0.07, z + low), q(1, 0.07, z + low + h), q(-1, 0.07, z + low + h)],
                    np.array([*f, 0.0]), A.uv(cell), (255, 255, 255))
        self.d.quad(METAL, [q(1, 0.045, z + low), q(-1, 0.045, z + low), q(-1, 0.045, z + low + h), q(1, 0.045, z + low + h)],
                    np.array([*-f, 0.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], (120, 124, 128))

    def gate(self, A):
        """The barrier at the start of the crest road: its arm stands up, the road is open."""
        x, y, z = -1853.0, 22645.0, 473.75
        self.m.box(METAL, x - 0.17, x + 0.17, y - 0.17, y + 0.17, z - 0.2, z + 1.05, (150, 154, 156), skip=("-z",))
        t = np.array([-0.10, 0.0, 0.995])
        a = np.array([x, y - 0.22, z + 0.9])
        for k in range(7):
            self.d.tube(METAL, [a + t * 0.8 * k, a + t * 0.8 * (k + 1)], 0.045, (200, 40, 36) if k % 2 else (240, 240, 238), k=6)

    def signs(self, A):
        self.board(A, "pannello", -1846.6, 22660.2, 473.7, (-1.0, -0.15), 2.1, 1.5, 0.75)
        self.board(A, "parcheggio", -1837.2, 22575.4, 473.3, (0.3, -1.0), 0.6, 0.8, 2.0)
