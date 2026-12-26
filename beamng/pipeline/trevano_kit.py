"""The pieces shared by the parts of the Trevano campus modelled by hand (trevano.py): frames, exposed concrete, facades
made of bays and storeys, flat roofs, paving laid on the ground, the pictures of windows.

Each part has a frame of its own, turned as its buildings are (u along their long side, v to its left, z absolute), so
its walls are plain boxes. The facades use stazioni_kit.Side: seen from outside s runs from left to right.
"""
import math

import cadenazzo_kit as k
import case_kit as ck
import numpy as np
import shapely
import stazioni_kit as sk
from case_kit import FLAT_MAT, FLAT_MEAN, INTER_B, Frame, font, tint
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import LineString, Polygon, box
from stazioni_kit import METAL, Side, m_flat, pl, rect

ORIGIN = (7000.0, 4000.0)                  # the drawings below give level coordinates less this
CEM, PORFIDO = "mp_kit_cemento", "mp_kit_porfido"
CEM_MEAN = (186.0, 184.0, 178.0)
GREY = (186, 184, 176)                     # exposed concrete of the 1960s and 70s
WHITE_C = (226, 226, 218)                  # painted concrete
DARK = (46, 50, 54)
GROUND = [None]                            # trevano.py puts height(level x, level y) here


def frame(u0, v0, angle):
    """A frame with its origin at ORIGIN + (u0, v0), u turned `angle` degrees from east to north."""
    o = np.array(ORIGIN) + (u0, v0)
    a = math.radians(angle)
    return Frame(o, o + (math.cos(a), math.sin(a)))


def cem(col=GREY):
    return tint(col, CEM_MEAN)


def rett(u0, u1, v0, v1):
    return np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], float)


def lati(P):
    """The sides of rett(): S, E, N, W of the frame."""
    return dict(zip("SENW", k.sides(P)))


def edificio(name, F, P, zlo, zhi, draw, prop=2.5, cut=0.9):
    """The class case_kit.run_step wants: outline P (a list of rings of the frame), draw(m, d, A, z) with z(u, v). cut: how far
    round the outline the pieces of the old building go."""
    g = shapely.union_all([Polygon(q) for q in P])

    class E:
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return self.plan.buffer(cut, join_style="mitre")

        def prop_outline(self):
            return self.plan.buffer(prop, join_style="mitre")

        def build(self, A, _):
            draw(self.m, self.d, A, lambda u, v: GROUND[0](*self.F.W(u, v, 0)[:2]))
    E.__name__, E.F, E.plan = name, F, g
    return E


def level_plan(b):
    """The outline of an edificio in level coordinates."""
    return shapely.transform(b.plan, lambda q: b.F.W(q[:, 0], q[:, 1], 0)[:, :2])


# ------------------------------------------------------------------ bodies
def corpo(m, P, z0, z1, col=GREY, mat=CEM, skip=""):
    """The plain walls of a box, without the named sides."""
    for n, s in lati(P).items():
        if n not in skip:
            s.panel(m, mat, box(0, z0, s.L, z1), cem(col) if mat == CEM else pl(col) if mat == sk.PLASTER else col)


def tetto(m, P, z, roof, parapet=0.35, wall=GREY, mat=CEM, coping=(196, 198, 198), w=0.3, hole=None):
    """A flat gravel roof with a parapet of the walls' material and a sheet metal coping. hole: a polygon left open."""
    g = Polygon(P)
    c = cem(wall) if mat == CEM else pl(wall)
    m_flat(m, FLAT_MAT, g.difference(hole) if hole is not None else g, z, tint(roof, FLAT_MEAN), 4.0)
    if parapet:
        i = g.buffer(-w, join_style="mitre")
        m.ring(mat, P, z - 0.02, z + parapet, c, 4.0)
        m.ring(mat, np.array(i.exterior.coords)[:-1], z, z + parapet, c, 4.0, inward=True)
        m_flat(m, METAL, g.difference(i), z + parapet, coping)


def cassone(m, u, v, z, a, b, h, col=(204, 206, 206)):
    """A machine on a roof."""
    m.box(METAL, u - a / 2, u + a / 2, v - b / 2, v + b / 2, z, z + h, col, skip=("-z",))


def sfiato(m, u, v, z, r=0.22, h=0.7):
    W = m.F.W
    m.tube(METAL, [W(u, v, z), W(u, v, z + h)], r, (196, 198, 198), 8)
    m.tube(METAL, [W(u, v, z + h), W(u, v, z + h + 0.12)], r * 1.5, (206, 208, 208), 8)
    m.poly_flat(METAL, [(u + r * 1.5 * math.cos(t), v + r * 1.5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)[:-1]], z + h + 0.12, True, (206, 208, 208))


def lucernario(m, u, v, z, a=1.5, b=0.8):
    """A dome light: a white kerb with a pale top."""
    m.box(METAL, u - a / 2, u + a / 2, v - b / 2, v + b / 2, z, z + 0.32, (232, 234, 234), skip=("-z",))


# ------------------------------------------------------------------ facades
def campate(m, A, s, x0, x1, n, rows, pick, o=0.0, z=None):
    """n bays from x0 to x1 in storeys rows [(z0, z1)], each a picture pick(bay, storey) of the atlas. z: the ground; a
    window that would stand half a metre or more in the slope is left out."""
    w = (x1 - x0) / n
    g = [z(*s.uv(x0 + (i + 0.5) * w, 1.0)) if z else -1e9 for i in range(n)]
    for j, (za, zb) in enumerate(rows):
        for i in range(n):
            c = pick(i, j) if g[i] < za + 0.5 else None
            if c:
                s.fill(m, A, c, box(x0 + i * w, za, x0 + (i + 1) * w, zb), o)


def tende(rng, n, storeys, share=0.5):
    """[storey][bay]: True where the outer blinds are down. Classrooms are a few bays wide: runs, not single windows."""
    out = []
    for _ in range(storeys):
        r = []
        while len(r) < n:
            r += [rng.random() < share] * int(rng.integers(2, 7))
        out.append(r[:n])
    return out


def montanti(m, s, xs, z0, z1, w, out, col, mat=METAL, o0=0.0):
    for x in xs:
        s.box(m, x - w / 2, x + w / 2, z0, z1, col, out, o0, mat)


# ------------------------------------------------------------------ on the ground
def posa(m, mat, g, z, col, off=0.035, tile=2.0, cell=1.5):
    """The polygon g (frame) laid on the ground z(u, v), as paving or paint. It follows the ground: where the level's
    terrain has a bump of its own a flat slab would go under it."""
    from road_mesh import triangles_2d
    for p in sk._polys(g):
        T = triangles_2d(p, cell)
        H = {}
        for t in T:
            for q in t:
                H.setdefault((round(q[0], 3), round(q[1], 3)), None)
        a = np.linspace(0, 2 * math.pi, 7)[:-1]
        for q in H:                                       # over the edge of a path of the level that lies under it
            h = z(*q)
            near = [z(q[0] + 0.7 * math.cos(b), q[1] + 0.7 * math.sin(b)) for b in a]
            H[q] = max([h, *[e for e in near if e < h + 0.12]]) + off
        for t in T:
            zz = [H[(round(q[0], 3), round(q[1], 3))] for q in t]
            W = [m.F.W(q[0], q[1], h) for q, h in zip(t, zz)]
            n = np.cross(W[1] - W[0], W[2] - W[0])
            m.tri(mat, W, n if n[2] > 0 else -n, [(q[0] / tile, q[1] / tile) for q in t], col)


def striscia(P, w):
    return LineString(P).buffer(w / 2, cap_style="flat", join_style="mitre")


def panca(m, u, v, z, a=1.8, b=0.45, h=0.45, col=GREY):
    m.box(CEM, u - a / 2, u + a / 2, v - b / 2, v + b / 2, z + h - 0.12, z + h, cem(col), 2.0)
    e, f = (a / 2 - 0.25, 0) if a >= b else (0, b / 2 - 0.25)
    for q in (-1, 1):
        m.box(CEM, u + q * e - 0.1, u + q * e + 0.1, v + q * f - 0.1, v + q * f + 0.1, z - 0.05, z + h - 0.12, cem((140, 138, 132)), 2.0, skip=("-z", "+z"))


# ------------------------------------------------------------------ pictures
def cemento(rng, n=1024):
    """Board-marked concrete, 4 m a tile: boards 20 cm high of slightly different greys, the joints between them, the joint of
    the formwork every 2 m, tie holes, rain marks."""
    im = np.zeros((n, n), np.float32) + 186
    b = n // 20
    for i in range(20):
        x = 0
        while x < n:
            w = int(rng.integers(n // 3, n))
            im[i * b:(i + 1) * b, x:x + w] += rng.normal(0, 4.0)
            x += w
        im[i * b:i * b + 2] -= 13
    grain = np.asarray(Image.fromarray(rng.integers(0, 255, (n, n // 16), dtype=np.uint8)).resize((n, n), Image.BILINEAR), np.float32)
    im += (grain - 127) * 0.07 + rng.normal(0, 3.5, (n, n))
    marks = np.zeros((n, n), np.float32)
    for _ in range(26):                                   # rain runs down from the joints
        x, y, w, h = int(rng.integers(0, n)), int(rng.choice((0, n // 2))), int(rng.integers(5, 40)), int(rng.integers(n // 8, n // 2))
        ys = np.arange(y, min(y + h, n))
        marks[ys[:, None], (np.arange(x, x + w) % n)[None]] -= (15 * (1 - (ys - y) / h))[:, None]
    marks = np.asarray(Image.fromarray((marks + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32) - 128
    im += marks
    im[n // 2:n // 2 + 3] -= 20
    im[:, :3] -= 20
    y, x = np.mgrid[0:n, 0:n]
    for cx in (n // 8, 3 * n // 8, 5 * n // 8, 7 * n // 8):
        for cy in (n // 4, 3 * n // 4):
            im[(x - cx) ** 2 + (y - cy) ** 2 < 20] -= 60
    im *= 186.0 / im.mean()
    return Image.fromarray(np.stack([im, im * 0.989, im * 0.957], -1).clip(0, 255).astype(np.uint8))


def telaio(w, h, rng, cols, rows, frame_col, bar=5, base=(44, 52, 58), sky=54, inside=None, cells=None):
    """Glass in a grid: cols panes, bars at the fractions `rows`; cells {(column, row): colour}: closed panels."""
    im = ck.glass(w, h, rng, base=base, sky=sky)
    d = ImageDraw.Draw(im)
    if inside:
        inside(d, (w, h), rng)
    ys = [0, *[int(h * r) for r in rows], h]
    for (i, j), c in (cells or {}).items():
        d.rectangle([w * i // cols, ys[j], w * (i + 1) // cols, ys[j + 1]], fill=c)
    for i in range(cols + 1):
        x = w * i // cols
        d.rectangle([x - bar // 2 - 1, 0, x + bar // 2, h], fill=frame_col)
    for y in ys:
        d.rectangle([0, y - bar // 2 - 1, w, y + bar // 2], fill=frame_col)
    return im.convert("RGBA")


def tenda_giu(im, y1, col=(204, 204, 198), step=0, side=4):
    """The outer blind drawn down to y1 over a window picture, its shadow under it."""
    d = ImageDraw.Draw(im)
    w = im.size[0]
    d.rectangle([side, 0, w - side, y1], fill=col)
    for y in range(8, y1, step or max(8, y1 // 3)):
        d.line([(side, y), (w - side, y)], fill=tuple(int(c * (0.8 if step else 0.93)) for c in col), width=2)
    d.rectangle([side, y1 - 5, w - side, y1], fill=tuple(int(c * 0.72) for c in col))
    d.rectangle([side, y1 + 1, w - side, y1 + 5], fill=(30, 34, 38))
    return im


def files_of(A, rng):
    out = k.files_of(A, rng)
    out["cemento"] = cemento(rng)
    return out


def materials(group, rel):
    import bng
    from config import LEVEL_NAME
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    sett = "/assets/materials/tileable/stone/italy_cobblestone_patterned/italy_cobblestone_patterned_"
    return k.materials(group, rel) + [
        bng.material(f"mp_{group}_cemento", color_map=t + "cemento.png", roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_porfido", color_map=sett + "d.dds", normal_map=sett + "n.dds", roughness=0.9, vert_color=True, ground_type="ASPHALT"),
    ]


__all__ = ["CEM", "DARK", "FLAT_MAT", "GREY", "INTER_B", "METAL", "PORFIDO", "WHITE_C", "Image", "ImageDraw", "Polygon", "Side", "box", "campate", "cassone",
           "cem", "corpo", "edificio", "files_of", "font", "frame", "lati", "lucernario", "m_flat", "materials", "montanti", "panca", "pl", "posa", "rect",
           "rett", "sfiato", "striscia", "telaio", "tenda_giu", "tende", "tetto", "tint"]
