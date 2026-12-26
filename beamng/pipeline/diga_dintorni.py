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
FOOT, TERRACE, TOP = 473.6, 478.3, 481.3
ROOM = (-1832.2, -1828.5, 22594.2, 22603.6)     # the upper room: x0, x1, y0, y1
# the outer edge of the car park and of the walk up to the dam (x, y, z)
EDGE = ((-1844.6, 22504.0, 467.10), (-1844.2, 22508.0, 467.30), (-1843.4, 22516.0, 467.95), (-1842.6, 22524.0, 468.95), (-1841.8, 22532.0, 469.64),
        (-1841.0, 22540.0, 470.21), (-1839.8, 22548.0, 470.78), (-1839.0, 22556.0, 471.49), (-1838.2, 22564.0, 472.15), (-1837.4, 22572.0, 472.91),
        (-1836.6, 22580.0, 473.82), (-1836.7, 22584.0, 474.44), (-1837.9, 22588.0, 474.52), (-1841.9, 22596.0, 474.92), (-1845.5, 22604.0, 475.11),
        (-1849.1, 22612.0, 475.06), (-1850.7, 22616.0, 474.95), (-1851.9, 22620.0, 474.82), (-1852.7, 22624.0, 474.65), (-1853.1, 22628.0, 474.46))
SURFACE = []                                  # triangles of the level's own ground shapes on the car park (keep_surface)
CONCRETE, PALE, STEEL, WHITE = (188, 186, 178), (222, 220, 212), (150, 155, 158), (245, 245, 242)
CEMENT, METAL = "mp_kit_cemento", "mp_kit_metal"


def cells(A, rng):
    """The pictures of this side in the group's atlas."""
    A.put("vetrata", kit.curtain_cell(150, 270, rng, mull=2))
    A.put("porta", kit.curtain_cell(110, 230, rng, mull=2, frame=(60, 64, 68)))
    A.put("finestra", kit.window(140, 110, rng, frame=(90, 94, 98), panes=2))
    A.put("info", kit.letters("INFOPOINT DIGA", 760, 90, (0, 0, 0, 0), (58, 62, 66), kit.INTER_B, 72, spacing=8))
    im = Image.new("RGB", (400, 300), (24, 26, 30))
    d = ImageDraw.Draw(im)
    kit.ctext(d, (0, 18, 400, 100), "SALTO NEL", kit.font(kit.INTER_B, 56), (250, 200, 40))
    kit.ctext(d, (0, 92, 400, 190), "VUOTINO", kit.font(kit.INTER_B, 78), (250, 250, 250))
    kit.ctext(d, (0, 190, 400, 240), "220 m · agente 008", kit.font(kit.INTER_B, 34), (250, 200, 40))
    kit.ctext(d, (0, 244, 400, 286), "chiedi all'infopoint", kit.font(kit.INTER_B, 24), (190, 194, 200))
    A.put("salto", im)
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
    """The steel railing of the crest along (x, y, z) points; `inset` metres to the right of their direction."""
    p = np.asarray(pts, float)
    t = np.gradient(p[:, :2], axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    p = p.copy()
    p[:, :2] += np.c_[t[:, 1], -t[:, 0]] * inset
    for z, r in ((h - 0.03, 0.03), (h * 0.62, 0.018), (h * 0.3, 0.018)):
        solid.tube(METAL, p + [0, 0, z], r, STEEL, k=4)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    for q in np.linspace(0.05, s[-1] - 0.05, int(s[-1] / step) + 1):
        c = np.array([np.interp(q, s, p[:, k]) for k in range(3)])
        decor.tube(METAL, [c, c + [0, 0, h]], 0.035, STEEL, k=4)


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
        m, d = self.m, self.d
        m.ring(CEMENT, WALL, FOOT, TERRACE - 0.35, PALE, 12.0)
        out = shapely.Polygon(WALL).buffer(0.35, join_style="mitre")
        out = np.array(shapely.geometry.polygon.orient(out, -1.0).exterior.coords)[:-1]        # clockwise: the inside to the right
        m.prism(CEMENT, out, TERRACE - 0.35, TERRACE, CONCRETE, 12.0, bottom=True)
        fence(m, d, [(*p, TERRACE) for p in [*out, out[0]]], step=1.6, h=1.0, inset=0.2)
        x0, x1, y0, y1 = ROOM
        m.box(CEMENT, x0, x1, y0, y1, TERRACE, TOP - 0.25, PALE, 12.0, skip=("-z", "+z"))
        m.box(CEMENT, x0 - 0.5, x1 + 0.25, y0 - 0.6, y1 + 0.3, TOP - 0.25, TOP, CONCRETE, 12.0)
        for k in range(5):
            d.picture("mp_kit_atlas", x0, y0 + 1.2 + 1.7 * k, TERRACE + 0.1, 1.6, 2.5, "-u", A, "vetrata")
        for k in range(2):
            d.picture("mp_kit_atlas", x0 + 0.95 + 1.75 * k, y0, TERRACE + 0.1, 1.6, 2.5, "-v", A, "vetrata")
        # the west wall along the dam's road: door, windows, name
        a, b = np.array(WALL[0]), np.array(WALL[-1])
        self.on_wall(A, "porta", a, b, 0.62, 474.85, 1.2, 2.35)
        for s in (0.18, 0.34, 0.80):
            self.on_wall(A, "finestra", a, b, s, 475.9, 1.4, 1.1)
        self.on_wall(A, "info", a, b, 0.42, 477.3, 5.4, 0.62, "mp_kit_cut")
        a, b = np.array(WALL[2]), np.array(WALL[1])
        for s in (0.3, 0.55, 0.8):
            self.on_wall(A, "finestra", a, b, s, 475.9, 1.4, 1.1)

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
        """Twenty-six bays, square to the outer edge, the lane beside the road."""
        o, t = np.array([-1843.9, 22507.0]), np.array([0.105, 0.99447])
        n = np.array([t[1], -t[0]])
        for k in range(27):
            p = o + t * 2.4 * k
            self.paint(p + n * 0.4, p + n * 5.2)
        self.paint(o + n * 5.2, o + t * 62.4 + n * 5.2)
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
        x, y, z = -1848.3, 22645.0, 473.7
        self.m.box(METAL, x - 0.17, x + 0.17, y - 0.17, y + 0.17, z - 0.2, z + 1.05, (214, 120, 30), skip=("-z",))
        t = np.array([-0.10, 0.0, 0.995])
        a = np.array([x, y - 0.22, z + 0.9])
        for k in range(7):
            self.d.tube(METAL, [a + t * 0.8 * k, a + t * 0.8 * (k + 1)], 0.045, (200, 40, 36) if k % 2 else (240, 240, 238), k=6)

    def signs(self, A):
        self.board(A, "salto", -1842.4, 22613.6, 474.85, (-0.75, -0.66), 2.0, 1.5, 0.9)
        self.board(A, "pannello", -1846.6, 22660.2, 473.7, (-1.0, -0.15), 2.1, 1.5, 0.75)
        self.board(A, "parcheggio", -1837.2, 22575.4, 473.3, (0.3, -1.0), 0.6, 0.8, 2.0)


def old_paint(P3):
    """The level's yellow crossing in the middle of the car park."""
    return (P3[..., 0] > -1844.5) & (P3[..., 0] < -1831.5) & (P3[..., 1] > 22528) & (P3[..., 1] < 22570) & (P3[..., 2] < 473)
