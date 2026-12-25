"""The fried chicken restaurant of Mendrisio by hand (mendrisio.py): the concrete block on Via Borromini at the motorway
exit, with its mirror glass front, the glazed veranda, the stair tower and the canopy over the drive. Read off street
photos of 2017 (docs/mendrisio_foto.md), the orthophoto and the surface model; the restaurant opened later, so where
its signs hang is a guess. The company name is a parody (KFG, as the automatic shop fronts have it).

Frame: u along the south-west side from the west corner, v along the north-west side towards the roundabouts, z absolute.
"""
import cadenazzo_kit as k
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_kit import METAL, PLASTER, Side, bx, finestra, flat, font, pl, rect, sides, testo, vetrina
from case_kit import INTER_B, INTER_BL, Frame
from PIL import Image, ImageDraw
from shapely.geometry import box
from stazioni_kit import WHITE

FRAME = Frame((8675.3, -13021.2), (8694.8, -13035.4))
G = 317.0                                   # the yard round the house
ROOF, TOP = 327.25, 327.95                  # the flat roof and its concrete rim
BODY = [(0, 0), (24.1, 0), (24.1, 30), (0, 30)]
VERANDA = [(-7.0, 1.2), (0, 1.2), (0, 29.4), (-7.0, 29.4)]
TOWER = [(-5.6, -0.6), (0.4, -0.6), (0.4, 5.2), (-5.6, 5.2)]
CANOPY = [(24.1, 9.0), (31.0, 7.0), (37.4, 6.2), (36.9, 20.6), (24.1, 20.2)]
CONCRETE, JOINT = (186, 185, 178), (150, 149, 143)
BLACK, RED, KFG_RED = (34, 36, 38), (116, 66, 56), (200, 16, 30)


def outline():
    """What the new house takes the place of (frame polygon)."""
    return shapely.unary_union([shapely.Polygon(p).buffer(0.9, join_style="mitre") for p in (BODY, VERANDA, TOWER, CANOPY)]
                               + [box(-1, -1.5, 28.2, 31)])


def formwork(m, s, z0, z1, holes, pitch=3.0):
    """The joints of the concrete forms: one at each floor, uprights every `pitch` m."""
    lines = [box(0, z - 0.02, s.L, z + 0.02) for z in (320.55, 323.9, 327.2) if z0 < z < z1]
    lines += [box(x - 0.015, z0, x + 0.015, z1) for x in np.arange(pitch, s.L - 0.5, pitch)]
    g = shapely.unary_union(lines)
    s.panel(m, PLASTER, g.difference(holes) if holes is not None else g, pl(JOINT), 0.008)


def mullions(d, s, a, b, z0, z1, n, rows, o):
    """The slim frames standing before a glass front of n x rows panes."""
    for i in range(n + 1):
        x = a + (b - a) * i / n
        s.box(d, x - 0.03, x + 0.03, z0, z1, (44, 50, 58), o + 0.05, o, METAL)
    for i in range(rows + 1):
        z = z0 + (z1 - z0) * i / rows
        s.box(d, a, b, z - 0.03, z + 0.03, (44, 50, 58), o + 0.05, o, METAL)


def corpo(m, d, A):
    """The block: concrete round big sheets of mirror glass, dark shop glass along the ground floor."""
    zb, zg = 314.5, 320.15
    S = sides(BODY)                          # 0: south-west, 1: south-east (street), 2: north-east, 3: north-west
    glass = {1: [(3.0, 27.0, 11, 5)], 2: [(2.6, 21.6, 7, 5)], 3: [(12.0, 24.0, 5, 5)], 0: []}
    for i, s in enumerate(S):
        op = []
        for a, b, n, r in glass[i]:
            op.append((box(a, 320.95, b, 326.95), f"specchio{i}"))
        if i in (1, 2):
            a, b = glass[i][0][:2]
            n = int(round((b - a) / 3.4))
            op += [(rect(a + (b - a) * (j + 0.5) / n, G + 0.08, (b - a) / n - 0.16, 2.95), ("ingresso" if j == n // 2 else f"vet{j % 3}")) for j in range(n)]
        if i == 3:
            op += [(rect(x, G + 0.08, 3.0, 2.7), f"vet{j % 3}") for j, x in enumerate((6, 10, 14, 18, 22))]
        if i == 0:
            op += [(rect(x, z, 1.5, 1.35), "fin") for x in (17.5, 20.3) for z in (321.9, 325.0)]
            op += [(rect(x, 318.0, 1.5, 1.35), "fin") for x in (14.0, 20.3)]
        s.wall(m, d, A, [(zb, TOP, CONCRETE)], op, reveal=0.34)
        formwork(d, s, G, TOP, shapely.unary_union([o for o, _ in op]) if op else None)
        for a, b, n, r in glass[i]:
            mullions(d, s, a, b, 320.95, 326.95, n, r, -0.34)
        if i in (1, 2):                      # the thin dark ledge between the shop and the glass front
            a, b = glass[i][0][:2]
            bx(m, s, a - 0.1, b + 0.1, zg, zg + 0.16, BLACK, 0.95, -0.02)
    flat(m, BODY, ROOF, TOP - ROOF, CONCRETE, (128, 126, 120))


def attico(m, d, A):
    """The plant floor on the roof: raw concrete with a toothed rim, the lift head and the machines."""
    P = [(3.2, 18.8), (13.4, 18.8), (13.4, 27.0), (3.2, 27.0)]
    for i, s in enumerate(sides(P)):
        op = [(rect(s.L * t, 328.35, 1.1, 1.2), "fin_blu") for t in ((0.3, 0.7) if s.L > 9 else (0.5,))]
        s.wall(m, d, A, [(ROOF, 330.4, (168, 164, 154))], op, reveal=0.2)
        n = int(s.L / 0.62)
        for j in range(n):
            s.box(m, (j + 0.18) * s.L / n, (j + 0.82) * s.L / n, 330.4, 330.72, pl((160, 156, 146)), 0.24, -0.02)
        s.box(m, -0.24, s.L + 0.24, 330.72, 331.05, pl((172, 168, 158)), 0.3, -0.3)
    m.poly_flat(PLASTER, P, 330.5, True, pl((140, 136, 128)))
    L = [(11.2, 0.4), (17.2, 0.4), (17.2, 6.9), (11.2, 6.9)]
    for s in sides(L):
        s.wall(m, d, A, [(ROOF, 329.2, (176, 173, 164))], [(rect(s.L / 2, 327.5, 1.2, 1.4), "griglia")], reveal=0.08)
    flat(m, L, 329.2, 0.25, (176, 173, 164), (128, 126, 120))
    for u, v, w, e, h in ((17.6, 8.0, 2.2, 1.6, 1.3), (9.5, 7.4, 1.6, 1.2, 0.9), (18.4, 21.5, 2.6, 1.8, 1.2)):
        m.box(METAL, u, u + w, v, v + e, ROOF, ROOF + h, (190, 192, 192), skip=("-z",))
        d.box(METAL, u + 0.15, u + w - 0.15, v - 0.02, v + e + 0.02, ROOF + 0.25, ROOF + h - 0.2, (92, 95, 97), skip=("-z", "+z"))


def veranda(m, d, A):
    """The low glazed room along the north-west side: a black steel frame, a sloped roof, the lattice over its edge."""
    S = sides(VERANDA)
    z1 = lambda u: 320.35 + (u + 7.0) * 0.05
    for i, s in enumerate(S):
        if i == 1:                           # against the house
            continue
        n = max(2, int(round(s.L / 1.75)))
        s.box(m, 0, s.L, 314.8, G + 0.25, BLACK, 0.0, -0.15, METAL)
        bx(m, s, 0, s.L, 319.72, 320.35, BLACK, 0.05, -0.12)
        for j in range(n + 1):
            x = 0.05 + (s.L - 0.1) * j / n
            bx(m, s, x - 0.05, x + 0.05, G, 319.75, BLACK, 0.03, -0.1)
        for j in range(n):
            a, b = s.L * j / n, s.L * (j + 1) / n
            door = (i == 3 and j in (n // 2, n // 2 + 1)) or (i == 2 and j == 1)
            g = box(a, G + (0.02 if door else 0.25), b, 319.74)
            s.fill(d, A, "ver_porta" if door else f"ver{j % 3}", g, -0.03)
            s.panel(m, METAL, g, (30, 33, 36), -0.06)
    u0, u1, v0, v1 = -7.25, 0.0, 1.0, 29.6
    m.face(METAL, (u0, v0, z1(u0)), (u1, v0, z1(u1)), (u1, v1, z1(u1)), (u0, v1, z1(u0)), (-0.05, 0, 1), (48, 50, 52))
    m.face(METAL, (u0, v0, z1(u0) - 0.12), (u1, v0, z1(u1) - 0.12), (u1, v1, z1(u1) - 0.12), (u0, v1, z1(u0) - 0.12), (0, 0, -1), (60, 62, 64))
    s = Side((u0 + 0.1, v1), (u0 + 0.1, v0))
    bx(d, s, 0, s.L, 320.35, 320.47, BLACK, 0.03, -0.03)
    bx(d, s, 0, s.L, 320.98, 321.05, BLACK, 0.03, -0.03)
    n = 16                                   # the zigzag of the lattice
    for j in range(n):
        x0, x1 = s.L * j / n, s.L * (j + 1) / n
        p, q = s.uv(x0), s.uv(x1)
        za, zb = (320.45, 321.0) if j % 2 else (321.0, 320.45)
        d.tube(METAL, [d.F.W(*p, za), d.F.W(*q, zb)], 0.025, BLACK, 4)
    # the red band with the name over the entrance
    bx(m, s, s.L / 2 - 4.2, s.L / 2 + 4.2, 319.66, 320.42, KFG_RED, 0.2, 0.02)
    s.fill(d, A, "banda", box(s.L / 2 - 4.15, 319.68, s.L / 2 + 4.15, 320.4), 0.212)


def torre(m, d, A):
    """The red-brown steel stair tower at the west corner."""
    for s in sides(TOWER):
        s.wall(m, d, A, [(314.8, 329.4, RED)], [], reveal=0.1)
        for z in np.arange(318.0, 329.2, 1.4):
            s.box(d, 0, s.L, z, z + 0.05, pl((86, 48, 42)), 0.03, 0.0)
        for x in (0.06, s.L / 2, s.L - 0.06):
            s.box(d, x - 0.05, x + 0.05, G, 329.4, pl((86, 48, 42)), 0.05, 0.0)
        if s.L > 5.9 and s.n[1] < 0:
            s.fill(d, A, "porta", rect(3.0, G + 0.02, 1.1, 2.2), 0.06)
    flat(m, TOWER, 329.3, 0.25, RED, (120, 118, 112))


def pensilina(m, d, A):
    """The white canopy over the drive on the street side, with the exchange kiosk under it."""
    P = k.ccw(CANOPY)
    zt, th = 322.35, 0.75
    m.ring(METAL, P, zt - th, zt, (238, 240, 240))
    m.poly_flat(METAL, P, zt, True, (206, 208, 206))
    m.poly_flat(METAL, P, zt - th, False, (226, 228, 226))
    for s in sides(P):
        s.box(d, 0, s.L, zt - th + 0.02, zt - th + 0.17, (30, 130, 74), 0.03, 0.0, METAL)
    for u, v in ((26.9, 9.6), (26.9, 18.9), (35.5, 8.0), (35.5, 19.2)):
        m.box(METAL, u - 0.16, u + 0.16, v - 0.16, v + 0.16, 314.5, zt - th, (236, 238, 238), skip=("-z", "+z"))
        d.box(METAL, u - 0.18, u + 0.18, v - 0.18, v + 0.18, G, G + 0.9, (30, 130, 74), skip=("-z",))
    for u in (29.0, 33.0):
        for v in (10.5, 14.0, 17.5):
            d.box(METAL, u - 0.3, u + 0.3, v - 0.3, v + 0.3, zt - th - 0.03, zt - th - 0.005, (252, 252, 246), skip=("+z",))
    # the kiosk: a glass box beside the wall
    K = [(24.1, 9.8), (26.2, 9.8), (26.2, 15.4), (24.1, 15.4)]
    for i, s in enumerate(sides(K)):
        if i != 3:
            s.wall(m, d, A, [(314.8, 319.9, (226, 228, 226))], [(rect(s.L / 2, G + 0.9, s.L - 0.5, 1.7), "cambio_vetro")], reveal=0.06)
    flat(m, K, 319.9, 0.0, (226, 228, 226), (150, 150, 146))
    s = sides(K)[1]
    s.fill(d, A, "cambio", box(0.2, 319.05, s.L - 0.2, 319.75), 0.03)
    sE = max(sides(P), key=lambda q: q.n[0])
    s.fill(d, A, "drive", box(0.2, 319.9, s.L - 0.2, 320.6), 0.03)
    sE.fill(d, A, "banda", box(sE.L / 2 - 3.2, zt - th + 0.2, sE.L / 2 + 3.2, zt - 0.04), 0.03)


def insegne(m, d, A):
    """The signs: the red squares of the restaurant, the board of the house's firms, the poster at the corner."""
    S = sides(BODY)
    ne, nw, se = S[2], S[3], S[1]
    for s, x, z, w in ((ne, 12.1, 324.55, 3.6), (nw, 4.0, 324.4, 3.0), (se, 15.0, 324.55, 3.6)):
        o = 0.0 if s is nw else -0.1
        bx(m, s, x - w / 2, x + w / 2, z - w / 2, z + w / 2, KFG_RED, o + 0.26, o)
        s.fill(d, A, "logo", box(x - w / 2 + 0.04, z - w / 2 + 0.04, x + w / 2 - 0.04, z + w / 2 - 0.04), o + 0.272)
    for x, t in ((8.3, 0),):
        k.flat_sign(m, d, A, nw, x, 321.6, 2.3, 4.4, "ditte", 0.06, (30, 32, 34))
    k.flat_sign(m, d, A, ne, 23.1, 317.9, 1.3, 1.9, "poster", 0.05, (30, 32, 34))
    ne.fill(d, A, "banda", box(4.0, 320.33, 20.2, 320.9), 0.02)
    # flags along the yard's edge
    for u, v, n in ((-9.0, 27.5, 0), (-9.0, 20.5, 1), (4.0, 35.2, 0), (13.0, 36.4, 1)):
        z = GROUND[0](u, v)
        W = d.F.W
        d.tube(METAL, [W(u, v, z - 0.1), W(u, v, z + 3.9)], 0.03, (210, 212, 214), 6)
        s = Side((u + 0.04, v), (u + 0.95, v + 0.25))
        for q in (s, Side(s.b, s.a)):
            q.fill(d, A, f"bandiera{n}", box(0, z + 0.7, q.L, z + 3.85), 0.004, "mp_kit_cloth")


def terrazza(m, d, A):
    """Tables with red parasols between the veranda and the car park."""
    for u, v in ((3.5, 33.6), (8.0, 34.2), (12.5, 34.6)):
        z = GROUND[0](u, v)
        sk.umbrella(d, u, v, z, 1.4, KFG_RED)
        d.box(METAL, u - 0.45, u + 0.45, v - 0.45, v + 0.45, z + 0.7, z + 0.75, (60, 60, 62))
        for a, b in ((-0.95, 0), (0.95, 0), (0, -0.95), (0, 0.95)):
            d.box(METAL, u + a - 0.2, u + a + 0.2, v + b - 0.2, v + b + 0.2, z, z + 0.45, (44, 44, 46), skip=("-z",))


GROUND = [None]                             # height(u, v) of the ground; mendrisio.py


class Kfc:
    F = FRAME
    ZLO, ZHI = 312.0, 340.0

    def outline(self):
        return outline()

    def prop_outline(self):
        return outline().buffer(2.0)

    def build(self, A, g):
        F = self.F
        GROUND[0] = GROUND[0] or (lambda u, v: float(g(*F.W(u, v, 0)[:2])))
        for part in (corpo, attico, veranda, torre, pensilina, insegne, terrazza):
            part(self.m, self.d, A)


# ------------------------------------------------------------------ pictures
def specchio(w, h, n, rows, rng, hill=0.42):
    """A front of mirror glass: the sky and the dark hill across the valley, a little shifted from pane to pane."""
    y = np.linspace(0, 1, h)[:, None]
    sky = np.array([150, 178, 196]) * (1 - y) + np.array([196, 210, 214]) * y
    im = np.repeat(sky[:, None], w, 1).reshape(h, w, 3)
    x = np.arange(w) / w
    ridge = hill + 0.10 * np.sin(x * 5.1 + rng.uniform(0, 6)) + 0.05 * np.sin(x * 13 + 1)
    pane = np.minimum((x * n).astype(int), n - 1)
    ridge = ridge + rng.uniform(-0.05, 0.05, n)[pane]
    dark = np.arange(h)[:, None] / h > ridge[None]
    im[dark] = np.array([38, 56, 70])
    low = np.arange(h)[:, None] / h > (ridge + 0.38)[None]
    im[low] = np.array([54, 66, 74])
    k_ = rng.uniform(0.9, 1.08, (rows, n))
    R = np.minimum((np.arange(h) / h * rows).astype(int), rows - 1)
    im = im * k_[R][:, pane][..., None]
    p = Image.fromarray(np.clip(im * 0.86, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(p)
    for i in range(n + 1):
        d.line([(w * i / n, 0), (w * i / n, h)], fill=(34, 40, 48), width=4)
    for i in range(rows + 1):
        d.line([(0, h * i / rows), (w, h * i / rows)], fill=(34, 40, 48), width=4)
    return p


def logo(n=512):
    """The red square with the name and three white stripes."""
    im = Image.new("RGBA", (n, n), KFG_RED + (255,))
    d = ImageDraw.Draw(im)
    for x in (0.12, 0.42, 0.72):
        d.polygon([(n * x, 0), (n * (x + 0.16), 0), (n * (x + 0.13), n * 0.36), (n * (x + 0.03), n * 0.36)], fill=(250, 250, 248))
    d.text((n / 2, n * 0.62), "KFG", font=font(INTER_BL, int(n * 0.36)), fill=(250, 250, 248), anchor="mm")
    d.text((n / 2, n * 0.87), "POLLO FRITTISSIMO", font=font(INTER_B, int(n * 0.078)), fill=(250, 250, 248), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(6850)
    from mendrisio_foxtown import atlante
    A = atlante()
    A.put("specchio1", specchio(1500, 400, 11, 5, rng))
    A.put("specchio2", specchio(1200, 400, 7, 5, rng, 0.38))
    A.put("specchio3", specchio(800, 400, 5, 5, rng, 0.5))
    for i in range(3):
        A.put(f"vet{i}", vetrina(420, 360, rng, (34, 36, 40), 2))
        A.put(f"ver{i}", vetrina(260, 380, rng, (30, 32, 34), 1, trans=0.24, base=(64, 72, 74), sky=50))
    A.put("ingresso", vetrina(420, 360, rng, (34, 36, 40), 4, posters=(((0.03, 0.4, 0.22, 0.85), KFG_RED), ((0.78, 0.4, 0.97, 0.85), KFG_RED))))
    A.put("ver_porta", vetrina(260, 420, rng, (30, 32, 34), 2, base=(70, 78, 80), sky=50, posters=(((0.06, 0.42, 0.44, 0.7), KFG_RED),)))
    A.put("fin", finestra(200, 180, rng, (70, 74, 80), 2))
    A.put("fin_blu", finestra(150, 160, rng, (70, 84, 110), 1, base=(40, 62, 104), sky=80))
    A.put("griglia", sk.louvre(150, 170, (150, 152, 152)))
    A.put("porta", Image.new("RGBA", (110, 220), (86, 40, 34, 255)))
    A.put("logo", logo())
    A.put("banda", testo("KFG   ·   POLLO FRITTISSIMO   ·   KFG", 1500, 120, KFG_RED + (255,), WHITE, 74))
    A.put("cambio", testo("CAMBIO  ·  CHANGE", 700, 90, (24, 110, 60, 255), WHITE, 58))
    A.put("drive", testo("DRIVE", 700, 90, KFG_RED + (255,), WHITE, 66))
    A.put("cambio_vetro", vetrina(500, 200, rng, (220, 222, 220), 4))
    im = Image.new("RGBA", (460, 880), (24, 26, 28, 255))
    q = ImageDraw.Draw(im)
    L = (("SHOP", (60, 170, 90)), ("UFFICIO CAMBIO", (240, 210, 40)), ("STUDIO LEGALE", (240, 210, 40)), ("STUDIO TERAPIE", (240, 210, 40)),
         ("FARMACIA", (60, 170, 90)), ("SALE EVENTI", (240, 210, 40)), ("SNACK BAR", (240, 210, 40)))
    for i, (t, c) in enumerate(L):
        y = 14 + i * 124
        q.rectangle([12, y, 448, y + 108], fill=(12, 13, 14), outline=(70, 72, 74), width=3)
        q.text((230, y + 54), t, font=font(INTER_B, 44), fill=c, anchor="mm")
    A.put("ditte", im)
    im = Image.new("RGBA", (300, 440), (28, 20, 18, 255))
    q = ImageDraw.Draw(im)
    q.text((150, 46), "Drive in", font=font(INTER_BL, 54), fill=(240, 214, 40), anchor="mm")
    q.polygon([(70, 200), (230, 200), (208, 400), (92, 400)], fill=(244, 244, 240))
    for i in range(3):
        q.polygon([(84 + 52 * i, 200), (110 + 52 * i, 200), (108 + 46 * i, 400), (90 + 44 * i, 400)], fill=KFG_RED)
    for x, y, r in ((100, 178, 34), (150, 160, 40), (200, 180, 33), (126, 196, 28), (178, 198, 30)):
        q.ellipse([x - r, y - r, x + r, y + r], fill=(190, 118, 44), outline=(142, 80, 28), width=4)
    A.put("poster", im)
    for i, (bg, fg) in enumerate(((KFG_RED, WHITE), (WHITE, KFG_RED))):
        im = Image.new("RGBA", (620, 190), bg + (255,))
        ImageDraw.Draw(im).text((310, 95), "KFG  APERTO", font=font(INTER_BL, 84), fill=fg, anchor="mm")
        A.put(f"bandiera{i}", im.rotate(90, expand=True))
    return k.files_of(A, rng), A
