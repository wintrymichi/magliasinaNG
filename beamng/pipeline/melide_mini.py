"""The kit of the miniature park of Melide (melide_parco.py): textures and models at 1:25, all drawn by code.

Mini places a model at (x, y, z) turned by `ang` degrees; its parts take local metres (a along the model, b to its left,
h up) at the size of the model, so a 50 m church is 2 m long. The facades are cells of one atlas, tinted by the vertex
colours. Everything goes through Out.tris in arrays: a park of 100 models would take minutes triangle by triangle.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

import bng
from cadenazzo_kit import testo
from config import LEVEL_NAME

ATLAS, PLAIN, METAL, LEAF = "mp_kit_atlas", "mp_kit_stone", "mp_kit_metal", "mp_kit_leaf"
GRASS, PATH, ROCK, WATER, PERG, CUT = "mp_kit_prato", "mp_kit_vialetto", "mp_kit_roccia", "mp_kit_acqua", "mp_kit_pergola", "mp_kit_cut"
WHITE = (255, 255, 255)
TEGOLE, BRUNO, ARDESIA, RAME = (206, 122, 90), (150, 112, 92), (142, 146, 154), (150, 196, 176)
CREMA, BIANCO, SASSO, GRIGIO = (240, 228, 200), (250, 248, 242), (214, 202, 182), (206, 206, 204)


# ------------------------------------------------------------------ textures
def _noise(n, rng, blur, amp):
    a = rng.normal(0, 1, (n, n))
    f = np.fft.rfft2(a)
    k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None])
    a = np.fft.irfft2(f * np.exp(-2 * (math.pi * blur * k) ** 2), (n, n))          # blurred, still seamless
    return a / a.std() * amp


def _rgb(base, v):
    return Image.fromarray(np.clip(np.asarray(base, float)[None, None] + v[..., None] * np.array([1.0, 1.0, 0.85]), 0, 255).astype(np.uint8))


def tiles(rng):
    """The seamless textures: lawn, asphalt path, rock and snow, water, the glazing of the pergolas."""
    n = 512
    f = {"prato": _rgb((196, 200, 176), _noise(n, rng, 0.8, 26) + _noise(n, rng, 9, 9)),
         "vialetto": _rgb((214, 212, 208), _noise(n, rng, 0.6, 15) + _noise(n, rng, 14, 6)),
         "acqua": _rgb((222, 226, 214), _noise(n, rng, 10, 9))}
    r = _noise(n, rng, 1.2, 14) + _noise(n, rng, 7, 16) - 26 * (np.abs(_noise(n, rng, 5, 1.0)) < 0.09)
    f["roccia"] = _rgb((216, 214, 210), r)
    im = Image.new("RGB", (256, 256), (52, 138, 126))
    d = ImageDraw.Draw(im)
    for x in range(0, 256, 8):
        d.line([(x, 0), (x, 256)], fill=(44, 124, 112) if x % 16 else (70, 156, 144))
    for x in (0, 1, 2, 3, 128, 129, 130, 131):
        d.line([(x, 0), (x, 256)], fill=(206, 222, 224))
    a = np.asarray(im, np.float32) + _noise(256, rng, 12, 9)[..., None]
    f["pergola"] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return f


def _wall(w, h, rng, base=236, amp=7):
    a = np.clip(base + rng.normal(0, amp, (h, w)) + rng.normal(0, 3, (1, w)), 0, 255)
    return Image.fromarray(np.repeat(a[..., None], 3, -1).astype(np.uint8)).convert("RGBA")


def _windows(im, cols, rows, ww, hh, y0=0.12, y1=0.9, shut=None, frame=(250, 250, 248), arch=False, sill=True):
    d = ImageDraw.Draw(im)
    W, H = im.size
    for i in range(cols):
        for j in range(rows):
            cx, cy = W * (i + 0.5) / cols, H * (y0 + (y1 - y0) * (j + 0.5) / rows)
            b = [cx - ww / 2, cy - hh / 2, cx + ww / 2, cy + hh / 2]
            if shut:
                d.rectangle([b[0] - ww * 0.62, b[1], b[0], b[3]], fill=shut)
                d.rectangle([b[2], b[1], b[2] + ww * 0.62, b[3]], fill=shut)
            d.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=frame)
            if arch:
                d.ellipse([b[0] - 2, b[1] - ww / 2 - 2, b[2] + 2, b[1] + ww / 2 + 2], fill=frame)
                d.ellipse([b[0], b[1] - ww / 2, b[2], b[1] + ww / 2], fill=(38, 44, 54))
            d.rectangle(b, fill=(38 + (i * 7 + j * 5) % 14, 46, 58))
            d.line([(cx, b[1]), (cx, b[3])], fill=frame)
            d.line([(b[0], cy), (b[2], cy)], fill=frame)
            if sill:
                d.line([(b[0] - 3, b[3] + 3), (b[2] + 3, b[3] + 3)], fill=(150, 146, 140), width=2)
    return im


def _stones(w, h, rng, base=212, size=13):
    im = _wall(w, h, rng, base, 5)
    d = ImageDraw.Draw(im)
    y = 0
    while y < h:
        k, x = int(rng.integers(size - 4, size + 3)), -int(rng.integers(0, size))
        while x < w:
            q = int(rng.integers(size, size * 2))
            g = int(base + rng.normal(0, 17))
            d.rectangle([x, y, x + q, y + k], fill=(g, g - 3, g - 9, 255), outline=(150, 145, 136, 255))
            x += q
        y += k
    return im


def _tiles(w, h, rng, row=8, col=7, base=214):
    im = _wall(w, h, rng, base, 13)
    d = ImageDraw.Draw(im)
    for j, y in enumerate(range(0, h, row)):
        d.line([(0, y), (w, y)], fill=(118, 112, 108), width=2)
        for x in range((j % 2) * col // 2, w, col):
            d.line([(x, y), (x, y + row)], fill=(170, 164, 158))
    return im


def _coach(w, h, body, band, rng, n=9):
    im = Image.new("RGBA", (w, h), body + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(h * 0.24), w, int(h * 0.6)], fill=band)
    for i in range(n):
        x = w * (i + 0.5) / n
        d.rectangle([x - w / n * 0.36, h * 0.28, x + w / n * 0.36, h * 0.56], fill=(36, 42, 52))
    for x in (0.06, 0.5, 0.94):
        d.rectangle([w * x - 6, h * 0.2, w * x + 6, h * 0.9], outline=(110, 110, 110))
    d.rectangle([0, int(h * 0.9), w, h], fill=(52, 52, 54))
    return im


def cells(A, rng):
    """The cells of the atlas. Facades: about 1 m of a model each, repeated along the walls."""
    P = A.put
    P("bianco", Image.new("RGBA", (16, 16), WHITE + (255,)))
    P("muro", _wall(128, 128, rng))
    P("case", _windows(_wall(256, 128, rng), 5, 2, 15, 26, shut=(70, 104, 84)))
    P("case3", _windows(_wall(256, 160, rng), 6, 3, 13, 25, shut=(122, 74, 58)))
    P("palazzo", _windows(_wall(256, 192, rng, 240, 4), 7, 3, 15, 34, arch=False))
    d = ImageDraw.Draw(A.im)
    x0, y0 = A.x - 260, A.y
    for y in (6, 64, 122, 184):
        d.line([(x0, y0 + y), (x0 + 255, y0 + y)], fill=(178, 176, 170), width=3)
    P("arcate", _windows(_wall(256, 96, rng), 7, 1, 21, 46, 0.3, 0.98, arch=True, sill=False))
    leg = Image.new("RGBA", (256, 128), (172, 122, 82, 255))
    d = ImageDraw.Draw(leg)
    for y in range(0, 128, 7):
        d.line([(0, y), (256, y)], fill=(120, 80, 52), width=2)
    _windows(leg, 5, 2, 17, 21)
    d.rectangle([0, 58, 256, 70], fill=(112, 72, 46))
    for x in range(4, 256, 9):
        d.rectangle([x, 50, x + 4, 58], fill=((206, 50, 48), (238, 220, 226), (222, 92, 130))[x // 9 % 3])
    d.rectangle([0, 112, 256, 128], fill=(214, 210, 200))
    P("chalet", leg)
    P("assi", _tiles(128, 128, rng, 9, 300, 205))
    P("pietra", _stones(256, 128, rng))
    P("castello", _windows(_stones(256, 128, rng), 5, 2, 8, 17, 0.12, 0.8, frame=(176, 168, 152), arch=True, sill=False))
    P("rocca", _windows(_stones(256, 128, rng, 206, 9), 3, 1, 5, 20, 0.2, 0.7, frame=(150, 142, 128), sill=False))
    got = _stones(256, 192, rng, 214, 8)
    _windows(got, 6, 1, 17, 96, 0.22, 0.92, frame=(238, 234, 222), arch=True, sill=False)
    d = ImageDraw.Draw(got)
    for i in range(7):
        x = 256 * i / 6
        d.rectangle([x - 7, 0, x + 7, 192], fill=(196, 190, 176), outline=(150, 145, 134))
    P("gotico", got)
    A.x, A.y, A.row = 0, A.y + A.row + 4, 0
    P("campanile", _windows(_stones(96, 128, rng, 216, 8), 2, 1, 15, 52, 0.2, 0.95, frame=(240, 236, 226), arch=True, sill=False))
    mod = Image.new("RGBA", (256, 96), (228, 230, 232, 255))
    d = ImageDraw.Draw(mod)
    for y in (10, 52):
        d.rectangle([0, y, 256, y + 28], fill=(58, 78, 96))
        for x in range(0, 256, 16):
            d.line([(x, y), (x, y + 28)], fill=(196, 202, 206), width=2)
    P("moderno", mod)
    gl = Image.new("RGBA", (128, 96), (70, 104, 118, 255))
    d = ImageDraw.Draw(gl)
    for x in range(0, 128, 16):
        d.line([(x, 0), (x, 96)], fill=(188, 200, 204), width=2)
    for y in range(0, 96, 24):
        d.line([(0, y), (128, y)], fill=(188, 200, 204), width=2)
    P("vetro", gl)
    P("tegole", _tiles(256, 256, rng))
    P("lamiera", _tiles(128, 128, rng, 300, 12, 226))
    ck = _stones(96, 96, rng, 220, 9)
    d = ImageDraw.Draw(ck)
    d.ellipse([10, 10, 86, 86], fill=(28, 40, 74), outline=(214, 172, 74), width=6)
    for k in range(12):
        c, s = math.cos(k * math.pi / 6), math.sin(k * math.pi / 6)
        d.line([(48 + 27 * c, 48 + 27 * s), (48 + 33 * c, 48 + 33 * s)], fill=(238, 204, 110), width=3)
    d.line([(48, 48), (48, 24)], fill=(238, 204, 110), width=4)
    d.line([(48, 48), (64, 56)], fill=(238, 204, 110), width=4)
    P("orologio", ck)
    bz = _wall(128, 96, rng, 162, 26)
    d = ImageDraw.Draw(bz)
    for x in range(3, 128, 9):
        d.rectangle([x, 20, x + 4, 76], fill=(104, 84, 70))
    for y in (32, 60):
        d.rectangle([0, y, 128, y + 4], fill=(196, 196, 200))
        d.line([(0, y + 5), (128, y + 5)], fill=(84, 78, 74))
    P("binario", bz)
    P("rosso", _coach(256, 56, (196, 34, 40), (182, 30, 36), rng))
    P("crema", _coach(256, 56, (226, 226, 222), (40, 44, 52), rng))
    P("verde", _coach(256, 56, (52, 88, 66), (60, 98, 74), rng))
    P("blu", _coach(256, 56, (44, 86, 150), (222, 214, 190), rng))
    merci = Image.new("RGBA", (256, 56), (150, 96, 62, 255))
    d = ImageDraw.Draw(merci)
    for x in range(0, 256, 12):
        d.line([(x, 0), (x, 50)], fill=(116, 72, 48), width=2)
    d.rectangle([0, 50, 256, 56], fill=(50, 50, 52))
    P("merci", merci)
    cr = Image.new("RGBA", (96, 96), (196, 44, 46, 255))
    a = np.asarray(cr).copy()
    a[..., :3] = np.clip(a[..., :3] + rng.normal(0, 16, (96, 96, 1)), 0, 255)
    cr = Image.fromarray(a)
    d = ImageDraw.Draw(cr)
    d.rectangle([40, 20, 56, 76], fill=(244, 244, 240))
    d.rectangle([20, 40, 76, 56], fill=(244, 244, 240))
    P("croce", cr)
    tenda = Image.new("RGBA", (128, 32), (246, 246, 242, 255))
    d = ImageDraw.Draw(tenda)
    for x in range(0, 128, 16):
        d.rectangle([x, 0, x + 8, 32], fill=(208, 44, 46))
    P("tenda", tenda)
    st = Image.new("RGBA", (128, 128), (104, 106, 110, 255))
    d = ImageDraw.Draw(st)
    for x in (4, 58, 66, 122):
        d.line([(x, 0), (x, 128)], fill=(236, 236, 232), width=2)
    for x in (31, 94):
        d.line([(x, 0), (x, 70)], fill=(236, 236, 232), width=2)
    d.rectangle([60, 0, 64, 128], fill=(150, 160, 150))
    P("autostrada", st)
    P("targa", testo("CASTELLO\nDI CHILLONE", 128, 80, (238, 232, 212), (60, 50, 40), 19))
    P("oblo", _windows(_wall(128, 40, rng, 246, 3), 8, 1, 8, 12, 0.2, 0.8, sill=False))
    rete = Image.new("RGBA", (128, 128), (120, 128, 122, 0))
    d = ImageDraw.Draw(rete)
    for k in range(-128, 256, 16):
        d.line([(k, 0), (k + 128, 128)], fill=(120, 130, 122, 255), width=2)
        d.line([(k, 128), (k + 128, 0)], fill=(120, 130, 122, 255), width=2)
    P("rete", rete)


def materials(group, rel):
    """The materials, named mp_<group>_*: the atlas and the tiles all take the vertex colours."""
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    n = lambda k: f"mp_{group}_{k}"
    M = bng.material
    return [
        M(n("atlas"), color_map=t("atlas"), roughness=0.75, vert_color=True, ground_type="ASPHALT"),
        M(n("cut"), color_map=t("atlas"), roughness=0.6, alpha_test=70, double_sided=True, ground_type="METAL"),
        M(n("stone"), color_map=t("white"), roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        M(n("metal"), color_map=t("white"), roughness=0.45, metallic=0.3, vert_color=True, ground_type="METAL"),
        M(n("leaf"), color_map=t("leaf"), roughness=0.9, vert_color=True, ground_type="GRASS"),
        M(n("prato"), color_map=t("prato"), roughness=0.95, vert_color=True, ground_type="GRASS"),
        M(n("vialetto"), color_map=t("vialetto"), roughness=0.9, vert_color=True, ground_type="ASPHALT"),
        M(n("roccia"), color_map=t("roccia"), roughness=0.9, vert_color=True, ground_type="ROCK"),
        M(n("acqua"), color_map=t("acqua"), roughness=0.06, vert_color=True, ground_type="WATER"),
        M(n("pergola"), color_map=t("pergola"), roughness=0.2, double_sided=True, ground_type="METAL"),
        M(n("pv"), color_map=t("pv"), roughness=0.15, metallic=0.5, ground_type="METAL"),
    ]


# ------------------------------------------------------------------ geometry
class Out:
    """Triangles in arrays into a mesh of the kit."""

    def __init__(self, mesh, A):
        self.mesh, self.A = mesh, A

    def tris(self, mat, P, uv=None, col=WHITE, N=None):
        """P (n, 3, 3) world points, wound outwards; col one colour or (n, 3, 3) sRGB; N the normals or the flat ones."""
        P = np.asarray(P, float).reshape(-1, 3, 3)
        if N is None:
            N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            L = np.linalg.norm(N, axis=1)
            k = L > 1e-10
            P, N = P[k], N[k] / L[k, None]
            uv = np.asarray(uv, float).reshape(-1, 3, 2)[k] if uv is not None else None
            if np.ndim(col) > 1:
                col = np.asarray(col)[k]
            N = np.repeat(N[:, None], 3, 1)
        if not len(P):
            return
        uv = np.zeros((len(P), 3, 2)) if uv is None else np.asarray(uv, float).reshape(-1, 3, 2)
        C = np.ones((len(P), 3, 4))
        C[..., :3] = np.asarray(col, float) / 255.0
        d = self.mesh.parts.setdefault(mat, ([], [], [], []))
        for a, b in zip(d, (P, np.asarray(N, float), uv, C)):
            a.append(b.reshape(-1, b.shape[-1]))

    def quads(self, mat, Q, uv=None, col=WHITE):
        """Q (n, 4, 3): the corners in order, counterclockwise seen from outside."""
        Q = np.asarray(Q, float).reshape(-1, 4, 3)
        T = Q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3)
        if uv is not None:
            uv = np.broadcast_to(np.asarray(uv, float), (len(Q), 4, 2))[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 2)
        self.tris(mat, T, uv, col)

    def cell(self, name):
        return np.array(self.A.uv(name))


class Mini:
    """A model: local (a, b, h) at (x, y, z), a turned by ang degrees from east."""

    def __init__(self, out, x, y, z, ang=0.0, mat=ATLAS):
        self.o, self.c = out, np.array([x, y, z], float)
        t = math.radians(ang)
        self.R = np.array([[math.cos(t), math.sin(t), 0], [-math.sin(t), math.cos(t), 0], [0, 0, 1.0]])
        self.mat = mat

    def W(self, P):
        return np.asarray(P, float) @ self.R + self.c

    def at(self, a, b, h=0.0, ang=0.0):
        """A model standing on this one."""
        x, y, z = self.W((a, b, h))
        return Mini(self.o, x, y, z, ang + math.degrees(math.atan2(self.R[0, 1], self.R[0, 0])))

    def panel(self, p, q, z0, z1, cell="muro", col=WHITE, size=1.0):
        """An upright wall from p to q (seen from outside: p on the left), the cell repeated about every `size` metres."""
        n = max(1, int(round(math.dist(p, q) / size)))
        t = np.linspace(0, 1, n + 1)[:, None]
        L = np.asarray(p, float)[None] * (1 - t) + np.asarray(q, float)[None] * t
        Q = np.stack([np.c_[L[:-1], np.full(n, z0)], np.c_[L[1:], np.full(n, z0)], np.c_[L[1:], np.full(n, z1)], np.c_[L[:-1], np.full(n, z1)]], 1)
        self.o.quads(self.mat, self.W(Q), self.o.cell(cell), col)

    def walls(self, pts, z0, z1, cell="muro", col=WHITE, size=1.0):
        """The walls round a counterclockwise outline."""
        for p, q in zip(pts, [*pts[1:], pts[0]]):
            self.panel(p, q, z0, z1, cell, col, size)

    def slab(self, pts, z, col=WHITE, cell="muro"):
        """A flat convex top, facing up."""
        P = np.array([(*p, z) for p in pts], float)
        uv = self.o.cell(cell)
        lo, sp = P[:, :2].min(0), np.ptp(P[:, :2], 0) + 1e-9
        U = uv[0] + (P[:, :2] - lo) / sp * (uv[2] - uv[0])
        k = np.array([(0, i, i + 1) for i in range(1, len(P) - 1)])
        self.o.tris(self.mat, self.W(P[k]), U[k], col)

    @staticmethod
    def rect(a0, a1, b0, b1):
        return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]

    def box(self, a0, a1, b0, b1, z0, z1, cell="muro", col=WHITE, top=None, top_col=None, size=1.0):
        r = self.rect(a0, a1, b0, b1)
        self.walls(r, z0, z1, cell, col, size)
        self.slab(r, z1, top_col or col, top or "muro")

    def _roof(self, faces, cell, col):
        """Pitched faces, 3 or 4 corners each (eaves first), the tiles along them."""
        uv = self.o.cell(cell)
        for f in faces:
            P = np.array(f, float)
            if len(P) == 4:
                self.o.quads(self.mat, self.W(P[None]), uv, col)
            else:
                self.o.tris(self.mat, self.W(P[None]), np.array([uv[0], uv[1], (uv[2] + uv[3]) / 2])[None], col)

    def gable(self, a0, a1, b0, b1, ze, zr, col=TEGOLE, cell="tegole", wall=WHITE, wcell="muro", over=0.06):
        """A roof with its ridge along a, the gable walls under it and the undersides of its eaves."""
        m, s = (b0 + b1) / 2, (zr - ze) / ((b1 - b0) / 2)
        for a, q in ((a0, 1), (a1, -1)):
            P = np.array([(a, b1, ze), (a, b0, ze), (a, m, zr)][::q], float)
            uv = self.o.cell(wcell)
            self.o.tris(self.mat, self.W(P[None]), np.array([uv[0], uv[1], (uv[2] + uv[3]) / 2])[None], wall)
        x0, x1, y0, y1, e = a0 - over, a1 + over, b0 - over, b1 + over, ze - over * s
        r = zr + 0.012
        F = [[(x0, y0, e), (x1, y0, e), (x1, m, r), (x0, m, r)], [(x1, y1, e), (x0, y1, e), (x0, m, r), (x1, m, r)]]
        self._roof(F, cell, col)
        self._roof([[f[1], f[0], f[3], f[2]] for f in F], "assi", (120, 100, 86))

    def hip(self, a0, a1, b0, b1, ze, zr, col=TEGOLE, cell="tegole", over=0.06, ridge=None):
        """A hipped roof; ridge: its length (0 a pyramid)."""
        x0, x1, y0, y1 = a0 - over, a1 + over, b0 - over, b1 + over
        L, B, m, c = x1 - x0, y1 - y0, (y0 + y1) / 2, (x0 + x1) / 2
        r = max(0.0, L - B) if ridge is None else ridge
        p, q = (c - r / 2, m, zr), (c + r / 2, m, zr)
        if r < 1e-6:
            F = [[(x0, y0, ze), (x1, y0, ze), p], [(x1, y0, ze), (x1, y1, ze), p], [(x1, y1, ze), (x0, y1, ze), p], [(x0, y1, ze), (x0, y0, ze), p]]
        else:
            F = [[(x0, y0, ze), (x1, y0, ze), q, p], [(x1, y0, ze), (x1, y1, ze), q], [(x1, y1, ze), (x0, y1, ze), p, q], [(x0, y1, ze), (x0, y0, ze), p]]
        self._roof(F, cell, col)

    def ring(self, a, b, r, k=10):
        t = np.arange(k) * 2 * math.pi / k
        return [(a + r * math.cos(x), b + r * math.sin(x)) for x in t]

    def round(self, a, b, r, z0, z1, cell="rocca", col=WHITE, k=10, top=True, r1=None):
        """A round tower, wider or narrower at the top with r1."""
        P, Q = self.ring(a, b, r, k), self.ring(a, b, r1 or r, k)
        uv = self.o.cell(cell)
        n = 2 if r > 0.2 else 1                                     # the cell goes n times round
        F, U = [], []
        for i in range(k):
            j = (i + 1) % k
            F.append([(*P[i], z0), (*P[j], z0), (*Q[j], z1), (*Q[i], z1)])
            s0, s1 = (i * n % k) / k, (i * n % k + n) / k
            s1 = min(s1, 1.0)
            u = uv[0, 0] + np.array([s0, s1, s1, s0]) * (uv[1, 0] - uv[0, 0])
            U.append(np.c_[u, uv[:, 1]])
        self.o.quads(self.mat, self.W(np.array(F)), np.array(U), col)
        if top:
            self.slab(Q, z1, col)

    def cone(self, a, b, r, z0, z1, col=TEGOLE, k=10, cell="tegole"):
        P = self.ring(a, b, r, k)
        self._roof([[(*P[i], z0), (*P[(i + 1) % k], z0), (a, b, z1)] for i in range(k)], cell, col)

    def dome(self, a, b, r, z, col=RAME, k=10, m=4, h=None, cell="lamiera"):
        """Half a ball of radius r and height h on z."""
        h = h or r
        t = np.linspace(0, math.pi / 2, m + 1)
        f = np.linspace(0, 2 * math.pi, k + 1)
        P = np.stack([a + r * np.cos(t)[:, None] * np.cos(f), b + r * np.cos(t)[:, None] * np.sin(f), z + h * np.sin(t)[:, None] * np.ones(k + 1)], -1)
        self.smooth(P, cell, col)

    def smooth(self, P, cell, col, mat=None):
        """A grid (i up, j round, counterclockwise) with smooth normals."""
        dj = np.roll(P[:, :-1], -1, 1) - np.roll(P[:, :-1], 1, 1)
        di = np.gradient(P[:, :-1], axis=0)
        N = np.cross(dj, di)
        L = np.linalg.norm(N, axis=-1, keepdims=True)
        N = np.where(L > 1e-9, N / np.maximum(L, 1e-9), [0, 0, 1.0])
        N = np.concatenate([N, N[:, :1]], 1)
        uv = self.o.cell(cell)
        i, j = np.meshgrid(np.linspace(0, 1, P.shape[0]), np.linspace(0, 1, P.shape[1]), indexing="ij")
        U = uv[0] + np.stack([j * (uv[1, 0] - uv[0, 0]), i * (uv[3, 1] - uv[0, 1])], -1)
        g = lambda X: np.concatenate([np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:]], 2), np.stack([X[:-1, :-1], X[1:, 1:], X[1:, :-1]], 2)]).reshape(-1, 3, X.shape[-1])
        T, M = self.W(g(P)), g(N) @ self.R
        k = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-9
        self.o.tris(mat or self.mat, T[k], g(U)[k], col, M[k])

    def merli(self, pts, z, h=0.06, w=0.07, col=SASSO):
        """Battlements along a closed outline: small blocks."""
        for p, q in zip(pts, [*pts[1:], pts[0]]):
            p, q = np.asarray(p, float), np.asarray(q, float)
            L = float(np.linalg.norm(q - p))
            d = (q - p) / max(L, 1e-9)
            n = np.array([-d[1], d[0]])
            for s in np.arange(w, L - w / 2, 2 * w):
                c = [p + d * (s - w / 2), p + d * (s + w / 2)]
                self.box_at(c[0], c[1], n * 0.04, z, z + h, col)

    def box_at(self, p, q, n, z0, z1, col, cell="muro"):
        """A box on the segment p-q, thick by the vector n (to its left)."""
        r = [tuple(p), tuple(q), tuple(np.add(q, n)), tuple(np.add(p, n))]
        self.walls(r, z0, z1, cell, col, 9.0)
        self.slab(r, z1, col)


# ------------------------------------------------------------------ plants
def bush(o, x, y, z, r, h, col, rng, k=8, m=5):
    """A clipped bush: a ball standing on the ground."""
    t = np.linspace(-0.45 * math.pi, math.pi / 2, m)
    f = np.linspace(0, 2 * math.pi, k + 1)
    R = 1 + 0.05 * rng.standard_normal((m, k + 1))
    R[:, -1] = R[:, 0]
    P = np.stack([r * R * np.cos(t)[:, None] * np.cos(f), r * R * np.cos(t)[:, None] * np.sin(f), h / 2 + h / 2 * np.sin(t)[:, None] * np.ones(k + 1)], -1)
    s = Mini(o, x, y, z, rng.uniform(0, 360), LEAF)
    s.o.A.cells.setdefault("_foglia", (0.0, 0.0, 2.0, 1.0))
    s.smooth(P, "_foglia", tuple(np.clip(np.array(col) * rng.uniform(0.88, 1.12), 0, 255)))


def conifer(o, x, y, z, h, rng, col=(58, 92, 56)):
    """A dwarf fir: three cones."""
    s = Mini(o, x, y, z, rng.uniform(0, 360), LEAF)
    s.o.A.cells.setdefault("_foglia", (0.0, 0.0, 2.0, 1.0))
    c = tuple(np.clip(np.array(col) * rng.uniform(0.85, 1.2), 0, 255))
    for a, b, r in ((0.05, 0.55, 0.28), (0.3, 0.8, 0.21), (0.55, 1.0, 0.13)):
        s.cone(0, 0, r * h, a * h, b * h, c, 7, "_foglia")
