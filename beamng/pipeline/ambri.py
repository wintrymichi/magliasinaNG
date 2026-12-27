"""FINISH step "ambri" (2026-12-27, michi: "vai falli tutti", number 3 of the second list): the Gottardo Arena of Ambrì by
hand, with what lies round it: platform and stairs, forecourt, advertising mast on the motorway, and the old aerodrome in
front of it (runway, taxiways, driving yard: ambri_campo.py). Zone ti_m2_7; nothing elsewhere, nothing on a level that has it.

The survey has the arena as a white plastered house with rows of windows. The real one (Mario Botta, 2021) is a flat box of
dark, upright ribbed concrete, 96 x 66 m, with a ring of slit windows over a recessed ground floor and a dark barrel vault
covered with solar panels. Frame: u along the south front (to the east), v to the motorway; z: metres above the sea.

Seen on free photos: west, north and east side, the mast. Read from the orthophoto: stairs, platform, terrace, ramp, ducts.
ASSUMED: the south front (no free photo shows it) repeats the others, with a glass front behind the posts; the lettering on
it; the small shed's exact place. Names are parodies.
"""
import json
import math
import os
import sys

import ambri_campo as campo
import cadenazzo_kit as cz
import case_kit as ck
import luoghi
import lugano_tre as tre
import numpy as np
import shapely
import stazioni_kit as sk
from breno import Frame
from case_kit import INTER_BL, font
from config import LEVEL_NAME
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

GROUP = "ambri"
METAL, STONE, ATLAS, CUT = "mp_kit_metal", "mp_kit_stone", "mp_kit_atlas", "mp_kit_cut"
RIBS, SHEET, PV, LAWN = "mp_kit_canne", "mp_kit_aggraffata", "mp_kit_fotovoltaico", "mp_kit_prato"
A0, A1 = (-14343.2, 57691.1), (-14249.2, 57669.7)       # the south-west and the south-east corner
LU, LV = 96.4, 65.8
TOP, UNDER, FOOT, DECK = 995.2, 989.5, 980.3, 985.0      # parapet, underside of the upper storey, foot of the walls, platform
ROOF = 994.2
SLOT_W, SLOT0, SLOT1, PITCH = 0.5, 990.5, 993.5, 1.33
DEEP = 2.5                                              # the ground floor stands back that much
DARK, CONC, LIGHT, STEEL = (26, 27, 29), (150, 148, 142), (186, 184, 178), (58, 60, 63)
SILVER = (190, 194, 198)
FULL = (255, 255, 255)
STAIRS = (14.5, 35.5, 56.0, 76.0)                       # u of the four flights before the south front
MAST = (-14226.0, 57736.0)
V0, V1, SPRING, CROWN, VU0, VU1 = 7.0, 61.0, 995.6, 1002.1, 3.8, 88.4


def vault(v):
    """Height of the vault over v."""
    c, r = (V1 - V0) / 2, CROWN - SPRING
    R = (c * c + r * r) / (2 * r)
    return CROWN - R + math.sqrt(max(R * R - (v - (V0 + V1) / 2) ** 2, 0.0))


# ------------------------------------------------------------------ pictures
def canne(n=512):
    """The dark ribbed concrete, 2 m a tile, 16 upright ribs: (colour, normal map)."""
    rng = np.random.default_rng(21)
    x = np.arange(n) / n * 16 % 1
    h = np.clip(1.6 - np.abs(x - 0.5) * 4, 0, 1)                                  # flat ribs, sloping flanks, a flat groove
    slope = np.gradient(np.concatenate([h, h, h]))[n:2 * n] * n / 16 / 4
    a = np.repeat((62 + 34 * h)[None], n, 0)
    big = np.asarray(Image.fromarray(rng.uniform(0, 255, (8, 8)).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255 - 0.5
    a = a + 10 * big + rng.normal(0, 3.0, (n, n)) + rng.normal(0, 2.5, (1, n))
    im = np.stack([a * 1.03, a * 0.98, a * 0.93], -1)
    nr = np.zeros((n, n, 3), np.uint8)
    nr[..., 0] = np.clip(128 - 92 * np.clip(slope, -1, 1), 0, 255).astype(np.uint8)[None]
    nr[..., 1], nr[..., 2] = 128, 226
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)), Image.fromarray(nr)


def aggraffata(n=256):
    """The dark standing seam roof, 2 m a tile."""
    x = np.arange(n) / n * 4 % 1
    g = np.where(x < 0.06, 250, np.where(x < 0.12, 150, 215.0))
    return Image.fromarray(np.repeat(np.repeat(g[None], n, 0)[..., None], 3, -1).astype(np.uint8))


def fotovoltaico(w=256, h=384):
    """One solar module, 1.15 x 1.75 m: black cells in a silver frame."""
    im = Image.new("RGB", (w, h), (186, 190, 194))
    d = ImageDraw.Draw(im)
    d.rectangle([9, 9, w - 10, h - 10], fill=(17, 20, 30))
    for i in range(1, 6):
        d.line([(9 + (w - 18) * i / 6, 9), (9 + (w - 18) * i / 6, h - 10)], fill=(34, 39, 52), width=2)
    for i in range(1, 20):
        d.line([(9, 9 + (h - 18) * i / 20), (w - 10, 9 + (h - 18) * i / 20)], fill=(30, 34, 46), width=1)
    d.line([(9, h / 2), (w - 10, h / 2)], fill=(70, 74, 84), width=4)
    return im


def prato(n=256):
    rng = np.random.default_rng(5)
    a = np.asarray(Image.fromarray(rng.uniform(0, 255, (64, 64)).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255
    g = rng.uniform(0.7, 1.1, (n, n)) * (0.8 + 0.3 * a)
    return Image.fromarray(np.clip(np.stack([g * 84, g * 116, g * 56], -1), 0, 255).astype(np.uint8))


def round_logo(n=400):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, n - 3, n - 3], fill=(22, 40, 92), outline=(236, 238, 240), width=14)
    d.ellipse([n * 0.2, n * 0.2, n * 0.8, n * 0.8], outline=(236, 238, 240), width=8)
    for r in (45, -45):                                                       # two crossed sticks
        s = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        k = ImageDraw.Draw(s)
        k.rectangle([n * 0.485, n * 0.2, n * 0.515, n * 0.74], fill=(236, 238, 240))
        k.rectangle([n * 0.485, n * 0.71, n * 0.6, n * 0.75], fill=(236, 238, 240))
        im.alpha_composite(s.rotate(r, resample=Image.BICUBIC))
    d.text((n / 2, n * 0.115), "AMBRÒ", font=font(INTER_BL, 42), fill=(236, 238, 240), anchor="mm")
    d.text((n / 2, n * 0.885), "PIATTO", font=font(INTER_BL, 42), fill=(236, 238, 240), anchor="mm")
    return im


def pictures(A, rng):
    A.put("fessura", ck.curtain_cell(60, 330, rng, frame=(30, 31, 33), mull=1, base=(38, 45, 52), sky=44))
    for i in range(2):
        A.put(f"vetro{i}", ck.curtain_cell(300, 420, rng, frame=(34, 35, 37), mull=2, trans=0.3, base=(40, 47, 54), sky=40,
                                           inside=ck.office_inside if i else None))
    p = Image.new("RGBA", (300, 420), (24, 25, 27, 255))                       # a black panel, and the same with two doors
    d = ImageDraw.Draw(p)
    for x in range(0, 300, 25):
        d.line([(x, 0), (x, 420)], fill=(36, 37, 40), width=2)
    A.put("nero", p)
    q = p.copy()
    d = ImageDraw.Draw(q)
    d.rectangle([60, 150, 240, 420], fill=(38, 40, 43), outline=(66, 68, 72), width=5)
    d.line([(150, 150), (150, 420)], fill=(66, 68, 72), width=5)
    for x in (138, 156):
        d.rectangle([x, 290, x + 6, 330], fill=(160, 164, 168))
    d.rectangle([120, 118, 180, 140], fill=(30, 140, 74))
    A.put("porta", q)
    s = Image.new("RGBA", (400, 360), (70, 72, 76, 255))                       # the shutters of the delivery side
    d = ImageDraw.Draw(s)
    for y in range(0, 360, 24):
        d.line([(0, y), (400, y)], fill=(48, 50, 53), width=4)
    A.put("serranda", s)
    A.put("insegna", cz.testo("GOTTARDINA ARENA", 1500, 130, (0, 0, 0, 0), (232, 234, 236, 255), 112, INTER_BL, spacing=16))
    A.put("tondo", round_logo())
    A.put("giallo", cz.testo("CICCO\nD'ORATO", 500, 170, (246, 200, 22, 255), (120, 24, 26, 255), 66, INTER_BL))
    A.put("bianco", cz.testo("EGF\nbanca privatina", 500, 170, (240, 240, 238, 255), (28, 34, 58, 255), 58, INTER_BL))
    A.put("blu", cz.testo("SESSA", 500, 170, (24, 92, 176, 255), (240, 244, 248, 255), 104, INTER_BL, spacing=10))
    for i, (bg, fg, t) in enumerate((((22, 40, 92), (240, 240, 240), "AMBRÒ PIATTO"), ((236, 238, 240), (22, 40, 92), "FORZA BIANCOBLÙ"))):
        b = cz.testo(t, 560, 130, (*bg, 255), (*fg, 255), 54, INTER_BL)
        A.put(f"stendardo{i}", b.rotate(90, expand=True))
    r = Image.new("RGBA", (560, 240), (0, 0, 0, 0))                            # the wire fence, 4.7 m a picture
    d = ImageDraw.Draw(r)
    for x in range(0, 560, 14):
        d.line([(x, 0), (x, 240)], fill=(128, 132, 134, 255), width=2)
    for y in [3, 7, *range(24, 236, 24), 234, 237]:
        d.line([(0, y), (560, y)], fill=(128, 132, 134, 255), width=2)
    A.put("rete", r)


def textures():
    rng = np.random.default_rng(2021)
    A = tre.packed(rng, pictures)
    f = sk.files_of(A, rng)
    f["canne"], f["canne_n.normal"] = canne()
    f["aggraffata"], f["fotovoltaico"], f["prato"] = aggraffata(), fotovoltaico(), prato()
    f["pista"] = campo.picture()
    return f, A


def materials(group, rel):
    import bng
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    mat = lambda k, **kw: bng.material(f"mp_{group}_{k}", color_map=t + k + ".png", vert_color=True, **kw)
    return sk.materials(group, rel) + [
        mat("canne", normal_map=t + "canne_n.normal.png", roughness=0.85, ground_type="ASPHALT"),
        mat("aggraffata", roughness=0.45, metallic=0.4, ground_type="METAL"),
        mat("fotovoltaico", roughness=0.16, metallic=0.4, ground_type="METAL"),
        mat("prato", roughness=0.97, ground_type="GRASS"),
        mat("pista", roughness=0.9, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_segni", color_map=t + "white.png", roughness=0.75, vert_color=True, ground_type="ASPHALT"),
    ]


# ------------------------------------------------------------------ parts
def tilted(m, mat, a, b, za, zb, n, col, tile):
    """The slope between the lines a = (p, q) at za and b = (p, q) at zb."""
    m.face(mat, (*a[0], za), (*a[1], za), (*b[1], zb), (*b[0], zb), n, col, uvs=[
        (0, 0), (math.dist(*a) / tile, 0), (math.dist(*b) / tile, math.dist(a[0], b[0]) / tile), (0, math.dist(a[0], b[0]) / tile)])


def flight(m, u0, u1, v, ztop, zlow, run, rise, col=CONC, cheeks=0.3):
    """Steps u0..u1 wide from the edge v of the platform down to the south, run m long in all. Its foot reaches zlow."""
    n = max(2, int(math.ceil((ztop - zlow) / rise)))
    h, t = (ztop - zlow) / n, run / (n - 1)
    for i in range(n):
        y, z = v - (i - 1) * t, ztop - i * h
        if i:
            m.face(STONE, (u0, y - t, z), (u1, y - t, z), (u1, y, z), (u0, y, z), (0, 0, 1), col, 2.0)
        y1 = y - t if i else v
        m.face(STONE, (u0, y1, z - h), (u1, y1, z - h), (u1, y1, z), (u0, y1, z), (0, -1, 0), tuple(int(c * 0.8) for c in col), 2.0)
    for x0 in ((u0 - cheeks, u1) if cheeks else ()):
        P = [(v, FOOT), (v, ztop + 0.2), (v - 0.5, ztop + 0.2), (v - run - 0.3, zlow + 0.35), (v - run - 0.3, FOOT)]
        for x, q in ((x0, -1), (x0 + cheeks, 1)):
            for k in (1, 2, 3):
                W = [m.F.W(x, *P[0]), m.F.W(x, *P[k]), m.F.W(x, *P[k + 1])]
                m.tri(STONE, W, (*(q * m.F.T), 0), [(p[1] / 2, p[2] / 2) for p in W], col)
        for (y0, z0), (y1, z1) in zip(P[1:4], P[2:5]):
            m.face(STONE, (x0, y0, z0), (x0 + cheeks, y0, z0), (x0 + cheeks, y1, z1), (x0, y1, z1), (0, z0 - z1, y0 - y1 + 1e-6), col, 2.0)


class Arena:
    F = Frame(A0, A1)
    ZLO, ZHI = 976.0, 1012.0

    def outline(self):
        return box(-6.5, -7.5, 109.5, LV + 1.0)

    def wall_outline(self):
        return box(-7.5, -8.5, 110.5, 69.0)

    def build(self, A, g):
        m, d = self.m, self.d
        self.A, self.g = A, lambda u, v: g(*self.F.W(u, v, 0)[:2])
        c = [(0, 0), (LU, 0), (LU, LV), (0, LV)]
        S = [sk.Side(c[i], c[(i + 1) % 4]) for i in range(4)]             # south, east, north, west
        self.pockets = [(10.2, 86.2), (8.9, 59.5), (20.4, 83.4), (6.3, 56.9)]
        for i, s in enumerate(S):
            self.facade(i, s)
        self.storeys()
        self.roof()
        self.plant()
        self.platform()
        self.signs(S[0])

    # -------------------------------------------------------------- the box
    def facade(self, i, s):
        m, d, A = self.m, self.d, self.A
        a, b = self.pockets[i]
        shape = box(0, FOOT, s.L, TOP).difference(box(a, FOOT - 1, b, UNDER))
        n = 41 if i % 2 else 58
        s0 = (s.L - (n - 1) * PITCH) / 2
        holes = [box(s0 + k * PITCH - SLOT_W / 2, SLOT0, s0 + k * PITCH + SLOT_W / 2, SLOT1) for k in range(n)]
        lying = {1: [(s.L - 3.6, 992.4, 1), (s.L - 3.6, 989.3, 1)], 2: [(0.6, 992.4, 1), (0.6, 989.3, 1), (s.L - 3.6, 992.4, 1)],
                 3: [(0.6, 992.4, 1), (s.L - 3.6, 992.5, 0.8)], 0: [(0.6, 992.5, 0.8)]}[i]
        holes += [box(x, z, x + 3.0, z + 0.65 * k) for x, z, k in lying]
        if i in (1, 3):                                                    # the thin slits that go on beside the portico
            holes += [box(a - 3.6, 988.2, a - 0.5, 988.8), box(b + 0.5, 988.2, b + 3.2, 988.8)]
        H = shapely.unary_union(holes)
        s.panel(m, RIBS, shape.difference(H), FULL, 0.0, 2.0)
        for z in (992.12, 990.42):
            s.panel(d, METAL, box(0, z - 0.02, s.L, z + 0.02).difference(H), (34, 32, 30), 0.012)
        for h in holes:
            s.rims(m, STONE, box(*h.buffer(1).bounds).difference(h), (74, 70, 66), -0.42, 0.0, holes_only=True)
            s.fill(m, A, "fessura", h, -0.4)
        # the parapet: its inner face and the light coping
        s.box(m, -0.02, s.L + 0.02, TOP, TOP + 0.07, SILVER, 0.04, -0.62, METAL)
        back = sk.Side(s.b, s.a)
        back.panel(m, STONE, box(0.6, ROOF - 0.1, s.L - 0.6, TOP + 0.02), (112, 108, 104), 0.6, 2.0)
        # the portico: ceiling, side walls, posts, the wall at its back
        p = [s.uv(a), s.uv(b), s.uv(b, -DEEP), s.uv(a, -DEEP)]
        m.poly_flat(METAL, p, UNDER, False, (66, 64, 62))
        for q0, q1 in ((s.uv(a), s.uv(a, -DEEP)), (s.uv(b, -DEEP), s.uv(b))):
            sk.Side(q0, q1).panel(m, RIBS, box(0, FOOT, DEEP, UNDER), FULL, 0.0, 2.0)
        k = int((b - a) // 2.66)
        for j in range(k + 1):
            x = (a + b) / 2 + (j - k / 2) * 2.66
            if a + 0.3 < x < b - 0.3:
                s.box(m, x - 0.07, x + 0.07, FOOT, UNDER, STEEL, -0.2, -0.36, METAL)
        z0 = {0: DECK, 2: 982.55, 3: 982.7, 1: DECK}[i]
        s.panel(m, METAL, box(a, FOOT, b, UNDER), DARK, -DEEP)
        w, r = 2.66, np.random.default_rng(40 + i)
        for j in range(k):
            x = (a + b) / 2 + (j - k / 2) * w
            cell, lo = "nero", z0
            if i == 1 and x > 31.5:                                        # north of the terrace the delivery side lies at the yard's level
                lo, cell = 981.3, "serranda" if j % 3 == 1 else "nero"
            elif i == 3 and x < LV - 21.5:                                 # the west side beyond the platform
                cell = "porta" if j % 4 == 1 else "nero"
            elif i == 0:
                cell = "porta" if j % 7 == 3 else f"vetro{int(r.integers(2))}"
            elif i == 2:
                cell = f"vetro{int(r.integers(2))}"
            elif i in (1, 3):
                lo, cell = DECK, "porta" if j % 3 == 1 else "nero"
            if cell == "serranda":
                s.fill(d, A, cell, box(x + 0.05, lo, x + w - 0.05, lo + 4.2), -DEEP + 0.03)
                s.fill(d, A, "nero", box(x, lo + 4.2, x + w, UNDER), -DEEP + 0.02)
            else:
                s.fill(d, A, cell, box(x + 0.02, lo, x + w - 0.02, UNDER), -DEEP + 0.03)

    def storeys(self):
        m = self.m
        m.poly_flat(STONE, [(0.6, 0.6), (LU - 0.6, 0.6), (LU - 0.6, LV - 0.6), (0.6, LV - 0.6)], ROOF, True, (84, 84, 86), 2.0)
        # the floors of the porticoes at the level of the ground
        for p, z in (([(13, LV - DEEP), (76, LV - DEEP), (76, LV + 0.4), (13, LV + 0.4)], 982.55), ([(-0.4, 20), (DEEP, 20), (DEEP, 59.5), (-0.4, 59.5)], 982.7),
                     ([(LU - DEEP, 30.9), (LU + 0.3, 30.9), (LU + 0.3, 59.5), (LU - DEEP, 59.5)], 981.3)):
            m.prism(STONE, p, FOOT, z, CONC, 2.0)

    # -------------------------------------------------------------- the vault
    def roof(self):
        m, d = self.m, self.d
        over, th, n = 1.1, 0.45, 30
        V = np.linspace(V0 - 0.7, V1 + 0.7, n + 1)
        Z = [vault(v) if V0 <= v <= V1 else SPRING - 0.16 for v in V]
        a, b = VU0 - over, VU1 + over
        L = 0.0
        for v0, v1, z0, z1 in zip(V[:-1], V[1:], Z[:-1], Z[1:]):
            k = math.hypot(v1 - v0, z1 - z0)
            nn = (0, -(z1 - z0) / k, (v1 - v0) / k)
            m.face(SHEET, (a, v0, z0), (b, v0, z0), (b, v1, z1), (a, v1, z1), nn, (66, 66, 70),
                   uvs=[(a / 2, L / 2), (b / 2, L / 2), (b / 2, (L + k) / 2), (a / 2, (L + k) / 2)])
            for u, q in ((a, -1), (b, 1)):
                m.face(METAL, (u, v0, z0 - th), (u, v1, z1 - th), (u, v1, z1), (u, v0, z0), (q, 0, 0), (70, 71, 74))
                i = u - q * (over + 0.02)
                m.face(METAL, (i, v0, z0 - th), (i, v1, z1 - th), (u, v1, z1 - th), (u, v0, z0 - th), (0, -nn[1], -nn[2]), (52, 52, 54))
            L += k
        for v, q in ((V[0], -1), (V[-1], 1)):
            m.face(METAL, (a, v, Z[0] - th), (b, v, Z[0] - th), (b, v, Z[0]), (a, v, Z[0]), (0, q, 0), (70, 71, 74))
        for s in (sk.Side((VU0, V0), (VU1, V0)), sk.Side((VU1, V1), (VU0, V1))):
            s.panel(m, METAL, box(0, ROOF, s.L, SPRING), (44, 45, 48))
        for s, west in ((sk.Side((VU0, V1), (VU0, V0)), True), (sk.Side((VU1, V0), (VU1, V1)), False)):
            v_of = (lambda x: V1 - x) if west else (lambda x: V0 + x)
            X = np.linspace(0, s.L, n + 1)
            G = Polygon([(0, ROOF), (s.L, ROOF), *[(x, vault(v_of(x)) - 0.05) for x in X[::-1]]])
            s.panel(m, METAL, G, (30, 31, 34))
            for x in np.arange(3.0, s.L - 1, 3.0):                         # the joints of the black panels
                s.panel(d, METAL, box(x - 0.03, ROOF, x + 0.03, 1010).intersection(G), (54, 55, 58), 0.02)
            if not west:
                for x in (14, 17, 20, 34, 37, 40):
                    s.fill(d, self.A, "vetro0", box(x, 996.0, x + 2.2, 997.6), 0.03)
        # the solar panels: rows of modules along the vault in six fields, all over it
        arc = [V0 + 0.9]
        step = 1.75
        while True:
            v0 = arc[-1]
            v1 = v0 + step / math.hypot(1, (vault(v0 + 0.5) - vault(v0)) / 0.5)
            if v1 > V1 - 0.9:
                break
            arc += [v1, v1 + 0.28]
        fields = np.linspace(a + 0.8, b - 0.8, 7)
        for v0, v1 in zip(arc[0::2], arc[1::2]):
            z0, z1 = vault(v0) + 0.16, vault(v1) + 0.16
            k = math.hypot(v1 - v0, z1 - z0)
            nn = (0, -(z1 - z0) / k, (v1 - v0) / k)
            for u0, u1 in zip(fields[:-1], fields[1:]):
                q = round((u1 - u0 - 0.7) / 1.15)
                u1 = u0 + q * 1.15
                d.face(PV, (u0, v0, z0), (u1, v0, z0), (u1, v1, z1), (u0, v1, z1), nn, FULL, uvs=[(0, 0), (q, 0), (q, 1), (0, 1)])
                for v, z, w in ((v0, z0, -1), (v1, z1, 1)):
                    d.face(METAL, (u0, v, z - 0.14), (u1, v, z - 0.14), (u1, v, z), (u0, v, z), (0, w, 0), SILVER)
        for u, q in ((fields[0], -1), (fields[-1] - 0.7, 1)):              # the open ends of the rows
            for v0, v1 in zip(arc[0::2], arc[1::2]):
                z0, z1 = vault(v0) + 0.16, vault(v1) + 0.16
                d.face(METAL, (u, v0, z0 - 0.12), (u, v1, z1 - 0.12), (u, v1, z1), (u, v0, z0), (q, 0, 0), SILVER)

    def plant(self):
        """The ducts and boxes on the flat strip of roof between the parapet and the vault, the railing on the parapet."""
        m, d = self.m, self.d
        W = self.F.W
        DUCT = (176, 184, 192)
        for v0, v1 in ((1.6, 21.5), (37.5, 50.0), (51.5, 63.6)):           # nested loops on the east side
            for k in range(3):
                o = k * 1.05
                z = ROOF + 0.75
                P = [(VU1 + 1.8, v0 + o), (94.8 - o, v0 + o), (94.8 - o, v1 - o), (VU1 + 1.8, v1 - o)]
                m.tube(METAL, [W(*p, z) for p in P], 0.36, DUCT, 8)
                for p in P[1:3]:
                    m.box(METAL, p[0] - 0.4, p[0] + 0.4, p[1] - 0.4, p[1] + 0.4, z - 0.4, z + 0.4, DUCT)
        for u0, u1, v0, v1, h in ((89.9, 94.5, 24, 28.5, 1.7), (90.2, 93.8, 30.5, 34.5, 1.4), (6, 14.5, 3.0, 4.8, 1.1), (16.5, 23, 3.2, 4.6, 0.9),
                                  (26, 32, 3.0, 4.8, 1.2), (69, 72, 2.8, 5.2, 1.5), (81, 83, 3, 4.8, 1.3), (4.5, 9, 62.2, 64.4, 1.5), (61, 63.5, 62.4, 64.2, 1.3),
                                  (80, 82, 62.6, 64.2, 1.2)):
            m.box(METAL, u0, u1, v0, v1, ROOF, ROOF + h, (164, 168, 172), skip=("-z",))
            d.box(METAL, u0 + 0.3, u1 - 0.3, v0 + 0.3, v1 - 0.3, ROOF + h, ROOF + h + 0.06, (70, 72, 76), skip=("-z",))
        m.box(METAL, 41.5, 62.5, 3.0, 4.9, ROOF, ROOF + 1.0, (214, 218, 220), skip=("-z",))
        for v in (62.4, 63.1):                                             # the pipes along the north side
            m.tube(METAL, [W(10, v, ROOF + 0.45), W(58, v, ROOF + 0.45)], 0.2, DUCT, 6)
        m.tube(METAL, [W(92.4, 44, ROOF), W(92.4, 44, 1004.5)], 0.42, (206, 210, 213), 12)            # the silver chimney
        m.tube(METAL, [W(92.4, 44, 1004.5), W(92.4, 44, 1005.0)], 0.5, (150, 154, 158), 12)
        for q0, q1 in (((0.9, 0.9), (LU - 0.9, 0.9)), ((LU - 0.9, 0.9), (LU - 0.9, LV - 0.9)), ((LU - 0.9, LV - 0.9), (0.9, LV - 0.9)), ((0.9, LV - 0.9), (0.9, 0.9))):
            tre.rail(d, [q0, q1], TOP - 0.2, h=0.95, col=(170, 174, 178), step=3.0)

    # -------------------------------------------------------------- platform, stairs, terrace
    def platform(self):
        m, d, g = self.m, self.d, self.g
        P = [(-5.3, -2.5), (105.3, -2.5), (105.3, 30.9), (LU, 30.9), (LU, 2.6), (0.0, 2.6), (0.0, 20.0), (-5.3, 20.0)]
        m.prism(STONE, P, FOOT, DECK, LIGHT, 2.0)
        run = 4.2
        for u in STAIRS:
            flight(m, u - 0.95, u + 0.95, -2.5, DECK, min(g(u - 1, -6.9), g(u + 1, -6.9)) - 0.02, run, 0.17)
            z1 = g(u, -6.9)
            for x in (u - 0.85, u + 0.85):
                tre.rail(d, [(x, -2.6), (x, -2.5 - run)], [DECK, z1], h=0.95, bars=(), step=1.6)
        edges = [u + q for u in STAIRS for q in (-1.25, 1.25)]
        for a, b in zip(edges[1:-1:2], edges[2::2]):                       # grass slopes between the flights
            X = np.linspace(a, b, 5)
            for x0, x1 in zip(X[:-1], X[1:]):
                Z = [g(x, -6.9) - 0.05 for x in (x0, x1)]
                m.face(LAWN, (x0, -6.9, Z[0]), (x1, -6.9, Z[1]), (x1, -2.5, DECK - 0.15), (x0, -2.5, DECK - 0.15), (0, -0.55, 0.83), FULL,
                       uvs=[(x0 / 3, 0), (x1 / 3, 0), (x1 / 3, 1.7), (x0 / 3, 1.7)])
        flight(m, 78.6, 105.0, -2.5, DECK, g(92, -7.0) - 0.02, 4.0, 0.45, LIGHT)            # the wide seats down to the car park
        flight(m, 78.6, 81.0, -2.45, DECK, g(80, -7.0), 3.98, 0.225, CONC, 0)
        # the light ramp along the terrace
        u0, u1, v0, v1 = 105.3, 108.0, -1.0, 22.0
        zl = g(106.6, -1.4)
        m.face(STONE, (u0, v0, zl), (u1, v0, zl), (u1, v1, DECK), (u0, v1, DECK), (0, 0, 1), (206, 204, 198), 2.0)
        m.box(STONE, u0, u1, v1, 24.4, FOOT, DECK, (206, 204, 198), 2.0, skip=("-z",))
        for u, q in ((u0, -1), (u1, 1)):
            W = [self.F.W(u, v0, FOOT), self.F.W(u, v1, FOOT), self.F.W(u, v1, DECK), self.F.W(u, v0, zl)]
            for t in ((0, 1, 2), (0, 2, 3)):
                m.tri(STONE, [W[i] for i in t], (*(q * self.F.T), 0), [(W[i][1] / 2, W[i][2] / 2) for i in t], LIGHT)
        R = (150, 154, 158)
        rail = lambda P, z=DECK, **kw: tre.rail(m, P, z, h=1.05, col=R, step=2.0, bars=(0.35, 0.7), **kw)
        rail([(u1 - 0.1, v0), (u1 - 0.1, v1)], [zl, DECK])
        rail([(u1 - 0.1, v1), (u1 - 0.1, 24.3), (u0, 24.3), (u0, 30.8), (LU, 30.8)])
        rail([(u0 - 0.1, -2.4), (u0 - 0.1, 21.9)])
        rail([(0.0, 19.9), (-5.2, 19.9), (-5.2, -2.4), (edges[0], -2.4)])
        for a, b in zip(edges[1:-1:2], edges[2::2]):
            rail([(a, -2.4), (b, -2.4)])
        # the kerb that holds the yard's edge on the west, with the wire fence on it
        X = np.linspace(-9.5, 70, 18)
        for y0, y1 in zip(X[:-1], X[1:]):
            z0, z1 = g(-9.2, y0), g(-9.2, y1)
            m.face(STONE, (-9.0, y0, z0 - 0.6), (-9.0, y1, z1 - 0.6), (-9.0, y1, z1 + 0.25), (-9.0, y0, z0 + 0.25), (1, 0, 0), CONC, 2.0)
            m.face(STONE, (-9.3, y0, z0 - 0.6), (-9.3, y1, z1 - 0.6), (-9.3, y1, z1 + 0.25), (-9.3, y0, z0 + 0.25), (-1, 0, 0), CONC, 2.0)
            m.face(STONE, (-9.3, y0, z0 + 0.25), (-9.0, y0, z0 + 0.25), (-9.0, y1, z1 + 0.25), (-9.3, y1, z1 + 0.25), (0, 0, 1), CONC, 2.0)
            for q in (1, -1):
                uv = self.A.uv("rete")
                d.face(CUT, (-9.15, y0, z0 + 0.25), (-9.15, y1, z1 + 0.25), (-9.15, y1, z1 + 2.25), (-9.15, y0, z0 + 2.25), (q, 0, 0), FULL, uvs=uv)
            m.tube(METAL, [self.F.W(-9.15, y0, z0), self.F.W(-9.15, y0, z0 + 2.3), self.F.W(-9.5, y0, z0 + 2.65)], 0.035, (140, 144, 146), 6)
            for o, h in ((-9.27, 2.42), (-9.39, 2.54), (-9.5, 2.65)):
                d.tube(METAL, [self.F.W(o, y0, z0 + h), self.F.W(o, y1, z1 + h)], 0.01, (120, 122, 124), 3)

    def signs(self, south):
        m, d, A = self.m, self.d, self.A
        south.fill(d, A, "insegna", box(LU / 2 - 9.5, 993.72, LU / 2 + 9.5, 995.02), 0.05, CUT)
        u, v = self.F.uv(np.array([[*MAST, 0.0]]))
        u, v = float(u[0]), float(v[0])
        z = self.g(u, v)
        m.box(METAL, u - 0.28, u + 0.28, v - 0.55, v + 0.55, z - 0.5, 996.4, (196, 200, 204), skip=("-z",))
        for cell, z0 in (("giallo", 994.6), ("bianco", 992.75), ("blu", 990.9)):
            sk.two_faced(m, d, A, cell, u, v, z0, 5.0, 1.7, "u", 0.75, (222, 224, 226))
        a = self.F.W(u - 0.3, v, 997.7), self.F.W(u + 0.3, v, 997.7)
        m.tube(METAL, a, 1.25, (22, 40, 92), 24)
        for f, q in (("+u", 1), ("-u", -1)):
            d.picture(CUT, u + q * 0.3, v, 996.45, 2.5, 2.5, f, A, "tondo", off=0.02)


class Dintorni:
    """Lamp posts with banners, the small shed at the foot of the motorway."""
    F = Arena.F
    ZLO, ZHI = 976.0, 1000.0

    def outline(self):
        return box(-8.6, 67.5, 4.0, 74.0)

    def build(self, A, g):
        m, d = self.m, self.d
        G = lambda u, v: g(*self.F.W(u, v, 0)[:2])
        for i, (u, v, out) in enumerate([(-7.8, 5, (1, 0)), (-7.8, 24, (1, 0)), (-7.8, 43, (1, 0)), (-7.8, 62, (1, 0)), (24, -9.6, (0, 1)), (46, -9.6, (0, 1)), (68, -9.6, (0, 1))]):
            z = G(u, v)
            cz.lamp(m, d, u, v, z, 8.0, out, 1.2, (62, 64, 68))
            f = 1 if out[0] else 0
            c = (u, v - 0.45) if f else (u - 0.45, v)
            for face in (("+u", "-u") if f else ("+v", "-v")):
                d.picture(ATLAS, *c, z + 3.4, 0.72, 3.1, face, A, f"stendardo{i % 2}", off=0.012)
            for h in (3.38, 6.52):
                a = (u, v - 0.85) if f else (u - 0.85, v)
                m.tube(METAL, [self.F.W(u, v, z + h), self.F.W(*a, z + h)], 0.02, (62, 64, 68), 5)
        z = min(G(-8, 68), G(3, 68), G(-8, 73.4)) - 0.4
        s, zt = [(-8.2, 68.0), (3.4, 68.0), (3.4, 73.4), (-8.2, 73.4)], G(-2, 70) + 2.7
        m.ring(METAL, s, z, zt, (38, 39, 42))
        for q, h in ((1, 0.0), (-1, -0.1)):                                # one low pitch, over the edge all round
            m.face(SHEET, (-8.7, 67.5, zt + 0.1 + h), (3.9, 67.5, zt + 0.1 + h), (3.9, 73.9, zt + 0.75 + h), (-8.7, 73.9, zt + 0.75 + h), (0, -0.1 * q, q), (66, 67, 70),
                   uvs=[(0, 0), (6.3, 0), (6.3, 3.2), (0, 3.2)])
        for a, b in ((-8.2, -1), (3.4, 1)):
            W = [self.F.W(a, 68.0, zt), self.F.W(a, 73.4, zt), self.F.W(a, 73.4, zt + 0.7), self.F.W(a, 68.0, zt + 0.12)]
            m.quad(METAL, W, (*(b * self.F.T), 0), [(0, 0)] * 4, (38, 39, 42))
        m.face(METAL, (-8.2, 73.4, zt), (3.4, 73.4, zt), (3.4, 73.4, zt + 0.7), (-8.2, 73.4, zt + 0.7), (0, 1, 0), (38, 39, 42))
        for u in (-5.8, -1.0):
            d.picture(ATLAS, u, 68.0, zt - 2.5, 2.6, 2.4, "-v", A, "serranda", off=0.02)


PARTS = [Arena, Dintorni]


def no_trees():
    """Where the level's trees go: what is built, and the strip along the motorway that is bare since the noise wall works."""
    F = Arena.F
    P = lambda *q: Polygon([F.W(*p, 0)[:2] for p in q])
    return [tre.area_of(Arena()), P((-125, 80), (-46, 78), (-46, 66), (-2, 66), (-2, 92), (-46, 95), (-125, 100)), P((-10, -10), (109, -10), (109, 72), (-10, 74))]


def ambri_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("ambri"):
        print("ambri: not in this level, nothing done", flush=True)
        return None
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("ambri: the level has the place already, nothing done", flush=True)
        return None
    rep = {"ground": campo.ground(root)}
    rep["trees"] = tre.clear_trees(root, no_trees() + [campo.area().buffer(0.6)])
    ck.run_step(GROUP, PARTS, textures, root, None, origin_z=985.0, near=130.0, mats=materials)
    rep["campo_triangles"] = campo.place(root, GROUP)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    ambri_step(sys.argv[1])
