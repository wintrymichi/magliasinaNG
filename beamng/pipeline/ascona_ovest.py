"""Ascona by hand from free photos (2026-12-26), the west end of the lake front: the houses from the boat harbour to the
narrow lane after the yellow house with the arcade, and the bell tower of Santi Pietro e Paolo behind them.

From the photos (docs/ascona_foto.md), west to east: the white house with grey corner stones; the yellow one over a shop;
the dark red one; the light blue one that stands forward over two arches; the salmon town hall with stone windows over its
arcade; the pink hotel with the green glazed veranda and the wisteria; the pale green one with the round bay; the big
yellow one with green shutters. Company names are parodies.
"""
import math
import numpy as np
from shapely.geometry import box
from PIL import Image, ImageDraw
import ascona_kit as ak
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from ascona_kit import GRANITE, WHITE, side
from breno import Frame
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, even, floors, turret

B = fc.building
CASA_BIANCA, PIETRA = (232, 232, 230), (160, 164, 170)
GIALLA, ROSSA, AZZURRA = (246, 196, 44), (176, 44, 48), (130, 190, 228)
COTTO, COTTO_E, ROSA = (228, 142, 120), (192, 70, 62), (218, 134, 136)
VERDE, OCRA = (166, 206, 176), (244, 196, 112)
STONEW = (206, 198, 182)


def bianca(f):
    G = 196.4
    f.wall(f.z0, G + 2.9, CASA_BIANCA, PLASTER, [(rect(f.x(s), G + 1.1, 1.0, 1.1), "f_piccola") for s in (0.18, 0.5, 0.82)])
    rows = [Row(1.05, 1.1, 0.62, 0.06, shut="p_bianca", run=(0.03, 0.97, "iron"), frame=0.12),
            Row(1.0, 1.1, 0.5, 0.2, shut="p_bianca", iron=(0, 3), bw=1.8, frame=0.12)]
    floors(f, G + 2.9, f.z1 - 0.4, even(4), rows, CASA_BIANCA, PIETRA)
    f.quoins(G + 0.2, f.z1 - 0.5, PIETRA, ((0, 1), (f.L, -1)))
    f.cornice(f.z1 - 0.4, 0.3, 0.2, PIETRA)


def gialla(f):
    G = 196.6
    f.wall(f.z0, G + 3.7, GIALLA, PLASTER, [(rect(f.x(s), G + 0.1, 3.4, 2.8), c) for s, c in ((0.17, "vetrina"), (0.5, "vetrina"), (0.83, "sala"))])
    f.d.box(METAL, f.x(0.52), f.L - 0.4, DEPTH, DEPTH + 0.1, G + 3.0, G + 3.6, (62, 60, 58), 2.0)
    f.sign("belotti", f.x(0.24), G + 3.03, 3.4, 0.5, DEPTH + 0.1)
    f.awning(f.x(0.3), G + 2.95, 7.6, 1.6, (214, 204, 178), 0.6)
    w = dict(w=1.15, k=0.66, up=0.05, shut="p_bianca", frame=0.1, bw=2.3, band=False)
    rows = [Row(run=(0.02, 0.98, "iron"), **w), Row(iron=(0, 1, 2), **w), Row(iron=(0, 1, 2), **w)]
    floors(f, G + 3.7, f.z1 - 0.25, even(3), rows, GIALLA, WHITE)


def rossa(f):
    G = 196.7
    f.wall(f.z0, G + 3.3, ROSSA, PLASTER, [(rect(f.L / 2, G + 0.1, f.L - 0.9, 2.7), "sala")])
    ak.striped_awning(f, f.L / 2, G + 3.2, f.L - 0.3, 2.2, (70, 96, 132), (196, 206, 214))
    w = dict(w=1.05, k=0.66, up=0.05, shut=None, frame=0.12, band=False, cell="p_bianca_chiusa")
    rows = [Row(**w), Row(iron=(1,), bw=1.9, **w), Row(run=(0.02, 0.98, "iron"), **w)]
    floors(f, G + 3.3, f.z1 - 0.2, even(3), rows, ROSSA, WHITE)


def azzurra(f):
    G = 196.4
    hs = [arch(f.x(s), G, 2.9, 3.1) for s in (0.27, 0.73)]
    f.wall(f.z0, G + 3.6, AZZURRA, PLASTER, [(h, "sala") for h in hs])
    for h in hs:
        f.surround(h, WHITE, 0.25, 0.05, sill=0)
    w = dict(w=1.1, k=0.68, up=0.04, shut="p_grigia", frame=0.1, bw=1.8, band=False)
    rows = [Row(run=(0.06, 0.94, "iron"), **w), Row(iron=(0, 1), **w), Row(h=0.45, w=0.95, k=0.55, up=0.2, frame=0.08, cell="f_scura", band=False)]
    floors(f, G + 3.6, f.z1 - 0.1, [0.34, 0.76], rows, AZZURRA, WHITE)
    f.sign("tavernetta", f.x(0.22), G + 4.35, 1.9, 0.75)


def municipio(f):
    G = 196.4
    ax = even(4)
    hs = [arch(f.x(s), G, 2.7, 3.7) for s in ax]
    f.wall(f.z0, G + 4.4, COTTO, PLASTER, [(h, "scura") for h in hs])
    for h in hs:
        f.surround(h, STONEW, 0.22, 0.05, sill=0)
    rows = [Row(1.0, 1.3, 0.6, 0.14, "rect", "f_media", 0.26, band=False), Row(0.95, 1.3, 0.6, 0.16, "rect", "f_media", 0.26, band=False)]
    floors(f, G + 4.4, f.z1 - 0.55, ax, rows, COTTO, STONEW)
    f.wall(f.z1 - 0.55, f.z1, COTTO)
    f.cornice(f.z1 - 0.5, 0.35, 0.3, STONEW)
    f.quoins(G + 0.2, f.z1 - 0.7, STONEW, ((0, 1),))
    for s, c in ((0.56, "ticino"), (0.66, "svizzera"), (0.76, "ascona")):
        ak.flag(f, f.x(s), G + 5.3, c)
    for u in (f.x(0.5),):
        f.d.box(METAL, u - 0.05, u + 0.05, DEPTH, DEPTH + 0.05, G + 4.6, f.z1 - 0.6, (120, 60, 48))


def _green_front(f, n, G, H):
    """The glazed veranda: green posts and arches, glass, a dark plinth."""
    w = f.L / n
    f.wall(f.z0, H, ROSA, PLASTER, [(arch(f.x(s), G + 0.15, w - 0.35, 3.3), "veranda") for s in even(n)])
    for i in range(n + 1):
        u = min(max(i * w, 0.14), f.L - 0.14)
        f.d.box(STONE, u - 0.14, u + 0.14, DEPTH, DEPTH + 0.08, G, G + 3.6, (36, 142, 122), 2.0, skip=("-v",))


def elvezia_bassa(f):
    G = 196.5
    _green_front(f, 6, G, f.z1 - 0.35)
    f.band(f.z1 - 0.35, 0.3, 0.12, GRANITE)
    ak.rail(f, f.L / 2, f.z1 - 0.05, f.L - 0.2, DEPTH + 0.05, 1.0)
    f.d.box(METAL, f.L * 0.12, f.L * 0.9, DEPTH + 0.1, DEPTH + 0.16, f.z1 + 0.05, f.z1 + 0.85, (52, 44, 42))
    f.sign("elvezia", f.L * 0.51, f.z1 + 0.1, 14.6, 0.72, DEPTH + 0.17)
    f.awning(f.L * 0.46, G + 4.5, f.L * 0.9, 3.0, (240, 234, 214), 1.1)
    ak.vine(f, [(f.L - 0.3, G + 0.4), (f.L - 0.4, G + 5.6), (f.L * 0.66, G + 6.3)], 0.5, 0.55, 5, 0.25)


def elvezia_bassa_o(f):
    _green_front(f, 1, 196.5, f.z1 - 0.35)
    f.band(f.z1 - 0.35, 0.3, 0.12, GRANITE)
    ak.rail(f, f.L / 2, f.z1 - 0.05, f.L - 0.1, DEPTH + 0.05, 1.0)


def elvezia(f):
    rows = [Row(1.0, 1.15, 0.6, 0.04, shut="p_verde", frame=0.1, run=(0.0, 0.62, "iron"), iron=(4, 5), bw=1.9, band=False),
            Row(0.52, 0.8, 0.5, 0.3, shut=None, frame=0.08, cell="f_scura", band=False)]
    floors(f, f.z0, f.z1 - 0.15, even(6), rows, ROSA, (222, 160, 156))
    ak.vine(f, [(f.L, f.z0 + 2.7), (f.L * 0.75, f.z0 + 3.0), (f.L * 0.45, f.z0 + 2.8)], 0.55, 0.5, 9, 0.4, DEPTH + 0.8)


def verde(f):
    G = 197.0
    f.wall(f.z0, G + 3.6, VERDE, PLASTER, [(arch(f.x(0.3), G, 2.2, 3.0), "porta"), (rect(f.x(0.74), G + 0.4, 1.8, 2.4), "vetrina")])
    rows = [Row(1, 1.05, 0.6, 0.12, shut="p_bianca", frame=0.14, iron=(0,), bw=1.7), Row(1, 1.05, 0.6, 0.12, shut="p_bianca", frame=0.14, iron=(0,), bw=1.7),
            Row(0.8, 1.05, 0.6, 0.15, shut="p_bianca", frame=0.14)]
    floors(f, G + 3.6, f.z1 - 0.3, [0.27, 0.76], rows, VERDE, WHITE)
    f.cornice(f.z1 - 0.3, 0.25, 0.25, WHITE)


ERKER = turret("VerdeErker", (-8141.9, 17954.75), [(1.45, 200.9, 204.3, 10, (150, 196, 166), "f_erker", 0.72, 2.2),
                                                  (1.45, 204.3, 207.9, 10, (150, 196, 166), "f_erker", 0.72, 2.2)], (1.6, 207.9, 0.9, (120, 128, 124)))


def grande(f):
    G = 196.2
    ax = even(5)
    hs = [arch(f.x(s), G, 2.35, 3.3) for s in ax]
    f.wall(f.z0, G + 4.2, OCRA, PLASTER, [(h, "sala" if i % 2 else "vetrina") for i, h in enumerate(hs)])
    f.d.box(RUST, 0, f.L, DEPTH, DEPTH + 0.07, G - 0.4, G + 0.02, (150, 146, 138), 2.0, skip=("-v",))
    for i in range(6):                                       # the stone feet of the arcade
        u = min(max(i * f.L / 5, 0.35), f.L - 0.35)
        f.d.box(RUST, u - 0.34, u + 0.34, DEPTH, DEPTH + 0.07, G, G + 1.4, (150, 146, 138), 2.0, skip=("-v",))
    rows = [Row(1, 1.15, 0.52, 0.2, shut="p_verde", frame=0.1, band=False)] * 2 + [Row(0.95, 1.15, 0.5, 0.2, shut="p_verde", frame=0.1, band=False)]
    floors(f, G + 4.2, f.z1 - 0.1, ax, rows, OCRA, (232, 220, 186))


def _grid(shares, sills, w=1.1, h=1.55):
    return [(s, z, w, h) for z in sills for s in shares]


# ------------------------------------------------------------------ the bell tower of Santi Pietro e Paolo
SHAFT, SHAFT_D = (150, 144, 132), (122, 118, 110)
TOWER = [(-8150.64, 17997.53), (-8146.23, 17996.99), (-8145.68, 18001.34), (-8150.02, 18001.88)]


class Campanile:
    """The tower anew over the core of the old one: rubble shaft with corner stones, string courses, the clock on every side,
    the belfry with its arches, the eight-sided drum with openings, the terracotta spire with ball and cross."""
    F = Frame(TOWER[1], TOWER[0])
    KEEP_WALLS = False
    ZLO, ZHI = 211.0, 260.0

    def outline(self):
        return box(-0.9, -6.4, 6.1, 1.0)

    def build(self, A, g):
        P = [np.array(p) for p in TOWER]
        top = 230.4
        for i in range(4):                                   # the sides, the outside on the left
            a, b = P[(i + 1) % 4], P[i]
            fr = Frame(tuple(a), tuple(b))
            L = float(np.hypot(*(b - a)))
            m, d = kit.Mesh(fr), kit.Mesh(fr)
            f = fc.Front(m, d, A, L, 196.0, top)
            h = arch(L / 2, 226.5, 1.55, 2.95)
            f.wall(196.0, top, SHAFT, RUST, [(h, "campana")], u0=-DEPTH)
            f.surround(h, STONEW, 0.22, 0.08, sill=0.14)
            for z, hh, o in ((211.2, 0.22, 0.1), (218.6, 0.22, 0.1), (225.7, 0.35, 0.2), (229.75, 0.2, 0.12)):
                f.band(z, hh, o, SHAFT_D)
            f.cornice(top - 0.35, 0.75, 0.5, STONEW, dentil=0.5)
            f.quoins(197.0, 225.6, (170, 164, 150), ((-DEPTH, 1), (L, -1)), w=0.8, h=0.6, out=0.05)
            f.quoins(226.1, 229.7, (170, 164, 150), ((-DEPTH, 1), (L, -1)), w=0.95, h=0.6, out=0.07)
            d.picture("mp_kit_cut", L / 2, DEPTH, 221.9, 2.5, 2.5, "+v", A, "orologio", off=0.05)
            for z in (206.0, 213.5):
                d.picture("mp_kit_atlas", L / 2, DEPTH, z, 0.4, 1.3, "+v", A, "feritoia", off=0.02)
            for src, dst in ((m, self.m), (d, self.d)):
                for mat, X in src.parts.items():
                    D = dst.parts.setdefault(mat, ([], [], [], []))
                    for k in range(4):
                        D[k].extend(X[k])
        c = np.mean(P, 0)
        G = Frame(tuple(c), tuple(c + self.F.T))
        F0 = self.m.F, self.d.F
        self.m.F = self.d.F = G
        m, d, W = self.m, self.d, G.W
        r4 = 3.05
        m.prism(STONE, [(r4 * s, r4 * t) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], top + 0.36, top + 0.5, STONEW, 2.0)
        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):    # small obelisks on the corners
            p = (s * 2.45, t * 2.45)
            d.box(STONE, p[0] - 0.3, p[0] + 0.3, p[1] - 0.3, p[1] + 0.3, top + 0.5, top + 1.1, STONEW, 2.0)
            d.tube(STONE, [W(*p, top + 1.1), W(*p, top + 2.3)], 0.14, STONEW, k=4)
            d.blob(STONE, W(*p, top + 2.4), (0.2, 0.2, 0.22), STONEW, np.random.default_rng(4), k=5)
        a = np.arange(8) * math.pi / 4 + math.pi / 8
        ring = lambda r: np.c_[r * np.cos(a), r * np.sin(a)]
        z0, z1 = top + 0.5, 235.6
        m.prism(STONE, ring(1.95), z0, z1, (176, 168, 152), 2.0)
        d.prism(STONE, ring(2.12), z0, z0 + 0.45, SHAFT_D, 2.0)
        for z, r in ((z1 - 0.5, 2.1), (z1 - 0.25, 2.35)):
            d.prism(STONE, ring(r), z, z + 0.26, (150, 108, 88), 2.0, bottom=True)
        for i in range(8):
            t = math.pi / 4 * (i + 1)
            n, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
            p = n * (1.95 * math.cos(math.pi / 8) + 0.03)
            q = [W(*(p - e * 0.5), z0 + 0.7), W(*(p + e * 0.5), z0 + 0.7), W(*(p + e * 0.5), z0 + 3.6), W(*(p - e * 0.5), z0 + 3.6)]
            nw = n[0] * G.T + n[1] * G.N
            d.quad("mp_kit_cut", q, (*nw, 0), A.uv("tamburo"), (255, 255, 255))
            k = np.array([math.cos(t + math.pi / 8), math.sin(t + math.pi / 8)]) * 2.0
            d.tube(STONE, [W(*k, z0 + 0.45), W(*k, z1 - 0.5)], 0.13, (186, 178, 162), k=5)
        prof = [(2.25, z1), (1.75, z1 + 1.1), (1.2, z1 + 2.7), (0.62, z1 + 4.1), (0.16, z1 + 5.0)]
        for (r0, h0), (r1, h1) in zip(prof[:-1], prof[1:]):
            A0, A1 = ring(r0), ring(r1)
            for i in range(8):
                j = (i + 1) % 8
                n = (A0[i] + A0[j]) / np.hypot(*(A0[i] + A0[j]))
                nw = (n[0] * G.T + n[1] * G.N) * (h1 - h0)
                shade = tuple(int(x * (0.93 if i % 2 else 1.0)) for x in (170, 88, 62))
                m.quad(RUST, [W(*A0[i], h0), W(*A0[j], h0), W(*A1[j], h1), W(*A1[i], h1)], (*nw, r0 - r1), [(0, 0), (1.4, 0), (1.0, 1.4), (0.4, 1.4)], shade)
        z = z1 + 5.0
        d.tube(METAL, [W(0, 0, z - 0.2), W(0, 0, z + 2.2)], 0.05, (70, 74, 74), k=5)
        d.blob(METAL, W(0, 0, z + 0.45), (0.36, 0.36, 0.42), (176, 150, 84), np.random.default_rng(1), k=6)
        d.box(METAL, -0.4, 0.4, -0.03, 0.03, z + 1.6, z + 1.68, (70, 74, 74))
        self.m.F, self.d.F = F0


W2 = [(0.35, z, 1.0, 1.5) for z in (200.4, 203.8)]
FACADES = (
    B("Bianca", (-8211.0, 17991.64), (-8221.57, 17998.89), 195.0, 206.75, bianca),
    side("BiancaOvest", (-8221.57, 17998.89), (-8210.85, 18013.09), [(0, 206.9), (17.6, 206.9)], 195.0, CASA_BIANCA,
         _grid((0.2, 0.5, 0.8), (199.9, 203.4), 1.05, 1.6), "a", "p_bianca", PIETRA, quoins=PIETRA),
    B("Gialla", (-8195.88, 17990.11), (-8207.44, 17996.85), 195.0, 210.4, gialla),
    side("GiallaOvest", (-8208.8, 17996.9), (-8201.02, 18008.17), [(0, 210.2), (6.85, 212.9), (13.7, 210.2)], 199.9, GIALLA,
         [(0.35, 207.6, 0.9, 1.4)], "a", "p_bianca"),
    B("Rossa", (-8190.68, 17987.08), (-8195.88, 17990.11), 195.0, 209.9, rossa),
    B("Azzurra", (-8185.52, 17976.94), (-8193.44, 17981.66), 195.0, 208.05, azzurra),
    side("AzzurraOvest", (-8193.44, 17981.66), (-8190.32, 17986.59), [(0, 208.05), (5.83, 211.4)], 195.0, AZZURRA,
         [(0.5, 204.6, 0.8, 1.2)], "a"),
    side("MunicipioOvest", (-8185.52, 17976.94), (-8182.19, 17983.25), [(0, 211.3), (6.6, 214.2), (7.13, 214.0)], 208.0, COTTO, (), "a"),
    B("Municipio", (-8171.72, 17968.75), (-8185.52, 17976.94), 195.0, 211.3, municipio),
    side("MunicipioEst", (-8162.46, 17984.11), (-8171.72, 17968.75), [(0, 211.2), (17.9, 211.2)], 195.0, COTTO_E,
         _grid((0.16, 0.5, 0.82), (201.6, 206.9), 1.25, 2.0), "b", None, STONEW, quoins=STONEW),
    B("ElveziaBassa", (-8149.63, 17953.69), (-8165.61, 17965.28), 195.0, 201.7, elvezia_bassa, -1.2),
    B("ElveziaBassaOvest", (-8165.61, 17965.28), (-8163.85, 17967.71), 195.0, 201.7, elvezia_bassa_o),
    B("Elvezia", (-8146.52, 17956.73), (-8164.87, 17968.35), 201.7, 209.0, elvezia),
    side("ElveziaOvest", (-8164.87, 17968.35), (-8157.35, 17978.75), [(0, 209.0), (1.2, 209.5), (12.8, 209.5)], 196.0, ROSA,
         _grid((0.2, 0.5, 0.8), (202.5, 206.2), 1.0, 1.5), "a", "p_verde"),
    B("Verde", (-8140.08, 17953.93), (-8146.44, 17957.81), 195.0, 209.6, verde),
    ERKER,
    B("Grande", (-8132.71, 17935.22), (-8143.96, 17945.8), 194.8, 209.7, grande),
    side("GrandeOvest", (-8143.96, 17945.8), (-8137.95, 17953.47), [(0, 209.8), (9.74, 209.8)], 195.0, OCRA,
         _grid((0.27, 0.72), (201.2, 204.4, 207.2)), "a", "p_verde"),
    side("GrandeEst", (-8126.77, 17942.84), (-8132.71, 17935.22), [(0, 209.6), (9.66, 209.6)], 195.0, OCRA,
         _grid((0.27, 0.72), (201.2, 204.4, 207.2)), "b", "p_verde"),
    Campanile,
)


def pictures(A, rng):
    im = Image.new("RGBA", (300, 340), (30, 134, 114, 255))  # the veranda: glass between green bars
    d = ImageDraw.Draw(im)
    im.paste(ak.sala(280, 250, rng), (10, 80))
    im.paste(kit.glass(280, 66, rng, base=(58, 66, 62), sky=60), (10, 8))
    for x in (0, 98, 195, 290):
        d.rectangle([x, 0, x + 9, 340], fill=(30, 134, 114))
    d.rectangle([0, 72, 300, 80], fill=(30, 134, 114))
    A.put("veranda", im)
    A.put("f_erker", fc.window(90, 230, rng, frame=(238, 240, 234), bars=3, sky=80))
    im = Image.new("RGBA", (160, 300), (26, 24, 22, 255))    # the bell in its arch
    d = ImageDraw.Draw(im)
    d.rectangle([0, 96, 160, 106], fill=(74, 58, 44))
    d.polygon([(58, 110), (102, 110), (112, 176), (126, 200), (34, 200), (48, 176)], fill=(106, 92, 62))
    d.rectangle([76, 100, 84, 112], fill=(60, 50, 40))
    A.put("campana", im)
    A.put("feritoia", Image.new("RGBA", (40, 130), (34, 32, 30, 255)))
    im = Image.new("RGBA", (100, 290), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 0, 96, 92], fill=(32, 30, 28, 255))
    d.rectangle([4, 46, 96, 290], fill=(32, 30, 28, 255))
    A.put("tamburo", im)
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))         # the clock
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 298, 298], fill=(92, 88, 82, 255))
    d.ellipse([14, 14, 286, 286], fill=(238, 236, 228, 255))
    for i in range(12):
        t = math.pi * i / 6
        d.line([(150 + r * math.sin(t), 150 - r * math.cos(t)) for r in (92, 126)], fill=(28, 28, 30), width=13)
    for t, r, w in ((math.radians(310), 74, 15), (math.radians(62), 112, 10)):
        d.line([(150, 150), (150 + r * math.sin(t), 150 - r * math.cos(t))], fill=(28, 28, 30), width=w)
    A.put("orologio", im)
    im = Image.new("RGBA", (140, 140), (36, 84, 164, 255))   # the town's colours
    ImageDraw.Draw(im).rectangle([44, 40, 96, 104], fill=(238, 214, 96))
    A.put("ascona", im)
    T = lr.text
    T(A, "belotti", "BELLOTTINI", 420, 62, (240, 232, 210), 44, sp=8)
    T(A, "elvezia", "ALBERGO  ELVEZIONA  RISTORANTE", 1500, 76, (250, 226, 196), 62, kit.SERIF, 5)
    T(A, "tavernetta", "Tavernetta al Porticciolo", 260, 100, (60, 80, 100), 24, bg=(222, 236, 244, 255))


def ovest_step(root, report=None):
    return kit.run_step("ascona_ovest", FACADES, lambda: ak.textures(1532, pictures), root, report, origin_z=196.0, near=60.0, mats=fc.materials)
