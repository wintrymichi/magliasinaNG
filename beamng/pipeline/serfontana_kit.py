"""What the parts of the Serfontana shopping centre at Morbio share (serfontana.py, zone ti_1_m2): the plan, the raw concrete,
the white wall panels, the deck of the car parks, the painted bays. Built on lugano_sud_kit, cadenazzo_kit and stazioni_kit.

Two frames: PIANTA, u = x - 11600, v = y + 16100 (metres east and north), for the shopping centre and its yard; SILO, u along the
multi-storey car park from its north end, v across it from the road, for that one. z is absolute in both.
"""
import bng
import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import stazioni_kit as sk
from case_kit import INTER_BL, Frame
from config import LEVEL_NAME
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import Side

O = (11600.0, -16100.0)
PIANTA = Frame(O, (O[0] + 1.0, O[1]))
SILO = Frame((11757.4, -15988.9), (11757.4 + 0.588, -15988.9 - 0.809))
AREA = (11560.0, -16251.0, 11900.0, -15940.0)       # the paved ground read for heights
CEM, PAN, SOL, LAMP = "mp_kit_cemento", "mp_kit_pannelli", "mp_kit_solaio", "mp_kit_lamp"
RAMPI, RETE = "mp_kit_rampi", "mp_kit_rete"          # climbing plants and the steel net: only a part that brings the pictures has them
WHITE = (255, 255, 255)
GRIGIO = (226, 222, 212)                            # tint of the raw concrete
SCURO = (196, 190, 178)
GIALLO = (244, 206, 24)
BRUNO = (64, 46, 38)
ANTRACITE = (52, 55, 60)
COPERTINA = (226, 228, 228)                         # the metal caps of the parapets
ROOT = [None]                                       # the level folder, while serfontana.py builds
GROUND = [None]                                     # serfontana.py puts the height function here (level coordinates)


def quota(F):
    """z(u, v) of the level's ground in the frame F."""
    def z(u, v):
        p = F.W(u, v, 0.0)
        return GROUND[0](float(p[0]), float(p[1]))
    return z


def edificio(name, P, zlo, zhi, draw, grow=0.5, prop=2.0, F=PIANTA):
    """The class case_kit.run_step wants, in the frame F: what the level has within P (grown) between zlo and zhi goes."""
    class E:
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return Polygon(P).buffer(grow, join_style="mitre")

        def prop_outline(self):
            return Polygon(P).buffer(prop, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A, quota(F))
    E.F, E.__name__ = F, name
    return E


# ------------------------------------------------------------------ surfaces
def cemento(m, s, z0, z1, x0=0.0, x1=None, o=0.0, col=GRIGIO, holes=None):
    """Raw concrete on the side s, the marks of its boards every 2.5 m."""
    g = box(x0, z0, s.L if x1 is None else x1, z1)
    s.panel(m, CEM, g if holes is None else g.difference(holes), col, o, uvs=lambda x, z: (x / 5.0, (z - z1) / 5.0))


def blocco(m, P, z0, z1, col=GRIGIO, mat=CEM, top=True, bottom=False):
    """An upright block of concrete on the outline P."""
    for s in k.sides(P):
        s.panel(m, mat, box(0, z0, s.L, z1), col, 0.0, uvs=lambda x, z: (x / 5.0, (z - z1) / 5.0))
    if top:
        m.poly_flat(mat, k.ccw(P), z1, True, col, 5.0)
    if bottom:
        m.poly_flat(mat, k.ccw(P), z0, False, col, 5.0)


def muretto(m, a, b, za, zb, h, th=0.2, foot=0.5, col=GRIGIO):
    """A low concrete wall from a to b (its outside to the right), its foot at za .. zb: both faces, the top, the ends."""
    s = Side(a, b)
    lo, hi = (za - foot, zb - foot), (za + h, zb + h)
    P = lambda x, z, o: s.P(x, z, o)
    L = s.L
    for o, sg in ((0.0, 1), (-th, -1)):
        m.face(CEM, P(0, lo[0], o), P(L, lo[1], o), P(L, hi[1], o), P(0, hi[0], o), (*(sg * s.n), 0), col, 5.0)
    m.face(CEM, P(0, hi[0], 0), P(L, hi[1], 0), P(L, hi[1], -th), P(0, hi[0], -th), (0, 0, 1), col, 5.0)
    for x, i, sg in ((0.0, 0, -1), (L, 1, 1)):
        m.face(CEM, P(x, lo[i], 0), P(x, lo[i], -th), P(x, hi[i], -th), P(x, hi[i], 0), (*(sg * s.d), 0), col, 5.0)


def stalli(d, a, along, n, z, w=2.5, depth=5.0, skew=0.0, side=1, both=False, close=False, col=(238, 238, 234)):
    """n parking bays from a along `along`, their depth to its left (side 1) or right (-1), slanted by skew metres; both: a row on either side;
    z: a height or a function of (u, v). Returns the middle of each bay."""
    a, t = np.asarray(a, float), np.asarray(along, float) / np.hypot(*along)
    q = np.array([-t[1], t[0]]) * side
    out = []
    for sg in ((1, -1) if both else (1,)):
        for i in range(n + 1):
            p = a + t * i * w
            e = p + q * sg * depth + t * skew * sg
            linea(d, p, e, z, col=col)
            if i < n:
                out.append((p + e) / 2 + t * w / 2)
    linea(d, a - t * 0.06, a + t * (n * w + 0.06), z, col=col)
    if close:
        linea(d, a + q * depth + t * skew, a + q * depth + t * (n * w + skew), z, col=col)
    return out


def linea(d, p, q, z, w=0.12, col=(238, 238, 234), over=0.012):
    """A painted line from p to q on a floor z (a height, or a function: the paint follows a slope)."""
    s = Side(p, q)
    c4 = [s.uv(0, -w / 2), s.uv(s.L, -w / 2), s.uv(s.L, w / 2), s.uv(0, w / 2)]
    h = [(z(*e) if callable(z) else z) + over for e in c4]
    d.face(sk.STONE_M, *[(*e, y) for e, y in zip(c4, h)], (0, 0, 1), col)


def freccia(d, p, along, z, L=3.0, col=(238, 238, 234)):
    """A painted arrow, its foot at p."""
    s = Side(p, np.asarray(p, float) + np.asarray(along, float) / np.hypot(*along) * L)
    h = lambda e: (*e, (z(*e) if callable(z) else z) + 0.013)
    linea(d, s.uv(0), s.uv(L * 0.62), z, 0.18, col)
    d.tri(sk.STONE_M, [d.F.W(*h(e)) for e in (s.uv(L * 0.6, 0.42), s.uv(L), s.uv(L * 0.6, -0.42))], (0, 0, 1), [(0, 0)] * 3, col)


def zebra(d, p, q, z, w=3.0, col=(240, 196, 28)):
    """A yellow crossing for people from p to q, its bars across."""
    s = Side(p, q)
    n = max(1, int(s.L / 1.0))
    for i in range(n):
        x = (i + 0.25) * s.L / n
        linea(d, s.uv(x, -w / 2), s.uv(x, w / 2), z, 0.5, col)


def ringhiera(m, pts, z, h=1.0, col=(232, 234, 234), r=0.035, bars=(1.0, 0.55), step=2.0):
    """White tube railings along pts; z: a height or a function."""
    f = z if callable(z) else lambda u, v: z
    for a, b in zip(pts[:-1], pts[1:]):
        s = Side(a, b)
        n = max(1, int(round(s.L / step)))
        for i in range(n + 1):
            p = s.uv(i * s.L / n)
            k.tube(m, [(*p, f(*p) - 0.05), (*p, f(*p) + h)], r, col, 6)
        for q in bars:
            k.tube(m, [(*s.uv(0), f(*s.uv(0)) + q * h), (*s.uv(s.L), f(*s.uv(s.L)) + q * h)], r, col, 6)


def neon(d, p, along, z, L=1.5):
    """A lit tube under a ceiling."""
    t = np.asarray(along, float) / np.hypot(*along)
    s = Side(np.asarray(p) - t * L / 2, np.asarray(p) + t * L / 2)
    s.box(d, 0, L, z - 0.08, z, (255, 252, 240), 0.08, -0.08, LAMP)


# ------------------------------------------------------------------ pictures
def _nuvole(rng, n, step, amp):
    """Soft stains that repeat at the edges of the picture."""
    g = rng.normal(0, 1, (step, step))
    im = Image.fromarray(np.tile(g, (3, 3)).astype(np.float32)).resize((3 * n, 3 * n), Image.BICUBIC)
    return np.asarray(im)[n:2 * n, n:2 * n] * amp


def cemento_im(rng, n=512):
    """Raw concrete, 5 m a tile: two boards of 2.5 m, tie holes, streaks that run down."""
    g = 186 + _nuvole(rng, n, 7, 5) + _nuvole(rng, n, 30, 3) + rng.normal(0, 3.0, (n, n))
    g += np.asarray(Image.fromarray(rng.normal(0, 4.5, (1, 48)).astype(np.float32)).resize((n, 1), Image.BICUBIC))
    for i in range(2):
        g[:, i * n // 2:i * n // 2 + 2] -= 34
        g[i * n // 2:i * n // 2 + 2, :] -= 26
    a = np.stack([g * 1.0, g * 0.985, g * 0.95], -1)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    q = ImageDraw.Draw(im)
    for x in (0.12, 0.38, 0.62, 0.88):
        for y in (0.12, 0.38, 0.62, 0.88):
            q.ellipse([x * n - 2, y * n - 2, x * n + 2, y * n + 2], fill=(120, 118, 112))
    return im


def pannelli_im(rng, n=1024):
    """The white panels of the facade, two of them wide and the whole height of the wall: joints, dirt under the top edge."""
    y = np.arange(n)[:, None] / n
    g = 236 + _nuvole(rng, n, 5, 2.5) + rng.normal(0, 1.4, (n, n))
    drip = np.asarray(Image.fromarray(np.abs(rng.normal(0, 1, (1, 90))).astype(np.float32)).resize((n, 1), Image.BICUBIC))
    g = g - drip * 9 * np.exp(-y * 9) - drip * 5 * np.exp(-np.maximum(y - 0.68, 0) * 16) * (y > 0.68)
    g[int(0.675 * n):int(0.675 * n) + 4] = 132
    g[:4] = 150
    for i in range(2):
        x = i * n // 2
        g[:, x:x + 7] = 128
        g[:, x + 7:x + 10] = 212
    a = np.stack([g, g * 0.997, g * 0.982], -1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def solaio_im(rng, n=1024):
    """The worn concrete deck of the car parks, 10 m a tile: slabs of 5 m, tyre marks, oil."""
    g = 176 + _nuvole(rng, n, 6, 6) + _nuvole(rng, n, 40, 3) + rng.normal(0, 4.0, (n, n))
    for i in range(2):
        g[i * n // 2:i * n // 2 + 3] -= 46
        g[:, i * n // 2:i * n // 2 + 3] -= 46
    im = Image.fromarray(np.clip(np.stack([g, g * 0.985, g * 0.95], -1), 0, 255).astype(np.uint8))
    q = ImageDraw.Draw(im, "RGBA")
    for _ in range(26):
        x, y, r = *rng.uniform(40, n - 40, 2), rng.uniform(4, 15)
        q.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(60, 58, 54, int(rng.uniform(14, 46))))
    return im


def rampicanti_im(rng, n=1024):
    """Climbing plants, 12 m a tile and as high as the net: hanging thick from the top, thin in the middle, coming up in clumps from
    the foot; ivy and vines, some red leaves, the violet of the clematis. Repeats sideways."""
    im = Image.new("RGBA", (n, n), (74, 92, 44, 0))
    q = ImageDraw.Draw(im)
    x = np.arange(n) / n * 2 * np.pi
    hang = 0.25 + 0.13 * np.sin(3 * x + 1) + 0.12 * np.sin(7 * x + 2) + 0.09 * np.sin(13 * x)              # how far down, share of the height
    grow = 0.23 + 0.16 * np.sin(4 * x + 4) + 0.13 * np.sin(9 * x + 1) + 0.08 * np.sin(17 * x + 3)
    P = []
    for _ in range(26000):
        u, v = rng.integers(n), rng.uniform()
        a, b = hang[u], grow[u]
        keep = np.exp(-max(0.0, v - a) * 16) + np.exp(-max(0.0, (1 - v) - b) * 16)
        if rng.uniform() < min(1.0, keep) * 0.8 + 0.035:
            P.append((u, v * n))
    greens = [(70, 92, 40), (92, 116, 48), (112, 134, 58), (56, 78, 36), (128, 142, 70), (86, 104, 60)]
    for i, (u, v) in enumerate(P):
        r = rng.uniform(4.5, 10.0)
        col = greens[rng.integers(6)]
        p = rng.uniform()
        if p < 0.05:
            col = (156, 74, 42)
        elif p < 0.075:
            col = (180, 128, 50)
        elif p < 0.13 and np.sin(5 * x[u] + v / 170) > 0.35:
            col, r = (136, 92, 176), r * 0.7
        f = rng.uniform(0.72, 1.16) * (0.8 + 0.2 * i / len(P))
        a = rng.uniform(0, np.pi)
        t, w = np.array([np.cos(a), np.sin(a)]) * r, np.array([-np.sin(a), np.cos(a)]) * r * 0.62
        for dx in (-n, 0, n):
            if -20 < u + dx < n + 20:
                e = np.array([u + dx, v])
                q.polygon([tuple(e - t), tuple(e + w), tuple(e + t), tuple(e - w)], fill=(*(int(min(255, k_ * f)) for k_ in col), 255))
    return im


def rete_im(n=512):
    """The steel net, 2 m a tile: a lattice of diamonds."""
    im = Image.new("RGBA", (n, n), (226, 224, 214, 0))
    q = ImageDraw.Draw(im)
    p = n // 8
    for i in range(-9, 18):
        q.line([(i * p, 0), (i * p + n // 2, n)], fill=(226, 224, 214, 255), width=6)
        q.line([(i * p, 0), (i * p - n // 2, n)], fill=(226, 224, 214, 255), width=6)
    return im


def files_of(A, rng):
    out = c.files_of(A, rng)
    out["cemento"], out["pannelli"], out["solaio"] = cemento_im(rng), pannelli_im(rng), solaio_im(rng)
    return out


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    green = [bng.material(f"mp_{group}_{n}", color_map=f"{t}{n}.png", roughness=0.75, vert_color=True, alpha_test=ref, double_sided=True, ground_type="GRASS")
             for n, ref in (("rampi", 110), ("rete", 80))] if group == "serfontana_centro" else []
    return c.materials(group, rel) + green + [
        bng.material(f"mp_{group}_cemento", color_map=t + "cemento.png", roughness=0.85, vert_color=True, ground_type="CONCRETE"),
        bng.material(f"mp_{group}_pannelli", color_map=t + "pannelli.png", roughness=0.5, vert_color=True, ground_type="METAL"),
        bng.material(f"mp_{group}_solaio", color_map=t + "solaio.png", roughness=0.8, vert_color=True, ground_type="CONCRETE"),
        bng.material(f"mp_{group}_lamp", base_color=[1.0, 0.98, 0.92, 1], roughness=0.4,
                     detail={"emissiveFactor": [1.0, 0.96, 0.88], "instanceEmissive": True})]


def scritta_libera(text, w, h, fg, edge, size, fnt=INTER_BL, stroke=5):
    """Cut-out letters with a dark edge."""
    im = Image.new("RGBA", (w, h), (*edge, 0))
    q = ImageDraw.Draw(im)
    f = k.font(fnt, size)
    while q.textlength(text, font=f) > w - 2 * stroke - 8:
        size -= 2
        f = k.font(fnt, size)
    q.text((w / 2, h / 2), text, font=f, fill=(*fg, 255), anchor="mm", stroke_width=stroke, stroke_fill=(*edge, 255))
    return im
