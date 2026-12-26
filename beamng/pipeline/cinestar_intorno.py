"""Round the Cinestar of Lugano by hand: the glass entrance and the car park behind its wall, the ticket gates of the ice
rink across Via Ciani, the pale yellow house beside them (cinestar.py).

The forecourt and the gates are drawn in level metres less trevano_kit.ORIGIN (frame F0), the entrance in the cinema's
frame, the house in its own.
"""
import cadenazzo_kit as k
import cinestar_palazzo as cp
import da_renato as dr
import numpy as np
import shapely
import stazioni_kit as sk
import trevano_kit as t
from case_kit import INTER_B, font
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import PLASTER, Side, pl, rect
from trevano_kit import METAL, lati, rett

F0 = t.frame(0, 0, 0)
BLUE = (34, 44, 66)
STEEL, WHITE = (168, 172, 174), (240, 240, 236)
ORANGE = (226, 104, 34)
CONC = (158, 154, 146)

# ------------------------------------------------------------------ the glass entrance
ENTRANCE = rett(-25.3, -19.3, 4.5, 15.5)


def entrance(m, d, A, z):
    g = min(z(u, v) for u, v in ENTRANCE)
    for n, s in lati(ENTRANCE).items():
        if n == "E":
            continue
        k_ = max(2, int(round(s.L / 1.85)))
        w = s.L / k_
        s.panel(m, METAL, box(0, g - 0.6, s.L, g + 0.14), BLUE)
        for i in range(k_):
            c = "vetro_porta" if n == "W" and i in (1, 2) else f"vetro{i % 2}"
            s.fill(m, A, c, box(i * w, g + 0.14, (i + 1) * w, g + 2.6), -0.03)
        for i in range(k_ + 1):
            x = min(max(i * w, 0.05), s.L - 0.05)
            s.box(m, x - 0.05, x + 0.05, g, g + 2.6, BLUE, 0.05, -0.06, METAL)
    roof = ENTRANCE + [(-0.35, -0.35), (0, -0.35), (0, 0.35), (-0.35, 0.35)]
    m.ring(METAL, roof, g + 2.55, g + 2.9, BLUE)
    for zz, up in ((g + 2.55, False), (g + 2.9, True)):
        t.m_flat(m, METAL, Polygon(roof), zz, (74, 98, 140) if up else (200, 202, 204), up=up)
    for x in np.arange(-25.0, -19.5, 0.75):
        m.box(METAL, x, x + 0.06, 4.3, 15.7, g + 2.9, g + 2.95, (62, 84, 122), skip=("-z",))
    for s in (lati(ENTRANCE)["N"], lati(ENTRANCE)["W"]):
        x = s.L - 1.7 if s.L < 8 else 1.7
        s.box(m, x - 1.5, x + 1.5, g + 2.9, g + 3.62, (26, 30, 42), 0.35, 0.2, METAL)
        s.fill(d, A, "ingresso", box(x - 1.46, g + 2.93, x + 1.46, g + 3.59), 0.365)
    for u, v in ((-22.2, 2.4), (-22.4, -2.6)):
        zz = z(u, v)
        x, y = m.F.W(u, v, 0)[:2]
        m.tube("mp_kit_bark", [(x, y, zz - 0.3), (x, y, zz + 2.3)], 0.13, (96, 78, 60), 6)
        m.blob("mp_kit_leaf", (x, y, zz + 3.2), (1.75, 1.75, 1.35), (70, 104, 48), np.random.default_rng(4))


# ------------------------------------------------------------------ the wall, the gate, the car park
WALL = np.array([(234.0, -201.5), (236.0, -201.95), (259.4, -210.75), (277.4, -218.05), (294.6, -225.7), (299.3, -229.8), (301.0, -234.8),
                 (300.9, -241.0), (298.2, -249.6), (294.4, -255.6), (290.3, -258.4)])


def walk(P, step):
    """Points along the line P about every `step`, corners kept."""
    out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(round(np.hypot(*(b - a)) / step)))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return np.array(out)


def fence(m, d, A, z):
    P = walk(WALL, 2.4)
    H = np.array([z(*p) for p in P])
    for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
        s = Side(a, b)
        h = 0.75
        W = m.F.W
        for o in (0.12, -0.12):                            # the wall follows the ground
            q = 1 if o > 0 else -1
            m.quad(t.CEM, [W(*s.P(0, H[i] - 0.5, o)), W(*s.P(s.L, H[i + 1] - 0.5, o)), W(*s.P(s.L, H[i + 1] + h, o)), W(*s.P(0, H[i] + h, o))],
                   s._world(m, (0, q, 0)), [(0, 0), (s.L / 4, 0), (s.L / 4, 0.3), (0, 0.3)], t.cem(CONC))
            u0, v0, u1, v1 = A.uv("rete")[0] + A.uv("rete")[2]
            d.quad(sk.CUT, [W(*s.P(0, H[i] + h, 0)), W(*s.P(s.L, H[i + 1] + h, 0)), W(*s.P(s.L, H[i + 1] + h + 1.35, 0)), W(*s.P(0, H[i] + h + 1.35, 0))],
                   s._world(m, (0, q, 0)), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], WHITE)
        m.quad(t.CEM, [W(*s.P(0, H[i] + h, 0.12)), W(*s.P(s.L, H[i + 1] + h, 0.12)), W(*s.P(s.L, H[i + 1] + h, -0.12)), W(*s.P(0, H[i] + h, -0.12))],
               (0, 0, 1), [(0, 0), (0.5, 0), (0.5, 0.05), (0, 0.05)], t.cem((176, 172, 164)))
        m.tube(METAL, [W(*a, H[i] + 0.4), W(*a, H[i] + h + 1.45)], 0.032, STEEL, 6)
        d.tube(METAL, [W(*a, H[i] + h + 1.35), W(*b, H[i + 1] + h + 1.35)], 0.018, STEEL, 4)


def forecourt(m, d, A, z):
    fence(m, d, A, z)
    W = m.F.W
    # the steel posts with their chain, before the wall
    P = np.array([p for p in walk(WALL[:4], 2.6)])
    e = np.gradient(P, axis=0)
    e /= np.hypot(e[:, 0], e[:, 1])[:, None]
    P = (P + 0.42 * np.stack([-e[:, 1], e[:, 0]], 1))[1:-1]
    for i, p in enumerate(P):
        h = z(*p)
        m.tube(METAL, [W(*p, h - 0.1), W(*p, h + 0.95)], 0.04, STEEL, 6)
        if i % 2:
            d.tube(METAL, [W(*p, h + 0.62), W(*p, h + 0.8)], 0.045, (232, 226, 40), 6)
        if i + 1 < len(P):
            q = P[i + 1]
            hq = z(*q)
            d.tube(METAL, [W(*p, h + 0.88), W(*(0.5 * p + 0.5 * q), (h + hq) / 2 + 0.6), W(*q, hq + 0.88)], 0.014, (150, 154, 156), 4)
    # the gate, open against the wall's end
    a, b = np.array([233.7, -201.6]), np.array([231.9, -206.0])
    s = Side(a, b)
    h = min(z(*a), z(*b))
    for x in np.linspace(0, s.L, 4):
        s.box(m, x - 0.035, x + 0.035, h + 0.05, h + 2.2, STEEL, 0.035, -0.035, METAL)
    for zz in (0.12, 1.1, 2.14):
        s.box(m, 0, s.L, h + zz, h + zz + 0.06, STEEL, 0.03, -0.03, METAL)
    for S in (s, Side(b, a)):
        S.fill(d, A, "rete", box(0, h + 0.15, S.L, h + 2.14), 0.0, sk.CUT)
        c = S.L / 2
        S.fill(d, A, "divieto", box(c - 0.45, h + 0.9, c + 0.45, h + 1.9), 0.05)
    # the orange barriers of the car park
    for u, v, arm in ((237.6, -205.2, 3.0), (229.6, -203.4, 0.0)):
        h = z(u, v)
        m.box(METAL, u - 0.17, u + 0.17, v - 0.17, v + 0.17, h - 0.05, h + 1.15, ORANGE, skip=("-z",))
        m.box(METAL, u - 0.19, u + 0.19, v - 0.19, v + 0.19, h + 1.15, h + 1.2, (60, 62, 64), skip=("-z",))
        if arm:                                            # lifted, so the lane is free
            for i in range(6):
                m.tube(METAL, [W(u + 0.1 * i / 2, v, h + 1.0 + 0.5 * i), W(u + 0.1 * (i + 1) / 2, v, h + 1.0 + 0.5 * (i + 1))], 0.04, (220, 40, 36) if i % 2 else WHITE, 6)
    # the sign of the car park
    u, v = 268.6, -217.6
    h = z(u, v)
    f = Side((u - 0.55, v + 0.2), (u + 0.5, v - 0.15))
    for S in (f, Side(f.b, f.a)):
        S.box(m, 0.05, S.L - 0.05, h - 0.1, h + 2.6, (44, 48, 54), 0.06, 0.0, METAL)
        S.fill(d, A, "pilone", box(0.08, h + 0.5, S.L - 0.08, h + 2.55), 0.072)
    lines(d, z)


def lines(d, z):
    """The bays of the eastern car park, read off the orthophoto."""
    e = np.array([0.949, -0.316])
    n = np.array([0.316, 0.949])

    def row(p, count, w, depth, out, back=True):
        p, out = np.array(p, float), np.asarray(out)
        L = [t.striscia([p + e * w * i, p + e * w * i + out * depth], 0.1) for i in range(count + 1)]
        if back:
            L.append(t.striscia([p, p + e * w * count], 0.1))
        return L
    L = row((270.6, -234.0), 9, 2.5, 4.3, n) + row((272.9, -234.8), 8, 2.5, 4.3, -n, False) + row((267.0, -247.8), 8, 2.5, 4.4, -n, False) \
        + row((278.6, -220.0), 7, 2.5, 4.4, -n, False)
    t.posa(d, sk.PLASTER, shapely.union_all(L), z, pl((250, 250, 246)), 0.04, 4.0, 2.5)


# ------------------------------------------------------------------ the ticket gates of the ice rink
GATES = np.array([(233, -138), (238.3, -138.7), (238, -142.3), (242, -143), (245.5, -140), (244.3, -139), (247.7, -136), (251, -139), (247.8, -142.5),
                  (246.3, -141.5), (243, -145), (237.5, -144.5), (237.2, -146), (232.3, -145.2)], float)
BLACK = (34, 35, 38)


def gates(m, d, A, z):
    g = z(243, -146)
    P = k.ccw(GATES)
    poly = Polygon(P)
    t.m_flat(m, sk.RIB, poly, g + 3.75, (188, 190, 192), 1.0)
    t.m_flat(m, METAL, poly, g + 3.0, (206, 206, 202), up=False)
    m.ring(METAL, P, g + 3.0, g + 3.85, BLACK)
    m.ring(METAL, P, g + 3.75, g + 3.85, BLACK, inward=True)
    # the two booths under it
    for Q, tick in ((np.array([(233.4, -142.2), (237.6, -142.7), (237.9, -139.2), (233.5, -138.5)]), False),
                    (np.array([(246.9, -140.9), (249.9, -138.6), (247.6, -136.6), (244.9, -139.0)]), True)):
        for i, s in enumerate(k.sides(Q)):
            s.panel(m, PLASTER, box(0, g - 0.6, s.L, g + 3.0), pl((206, 204, 196)))
            if i == 0:                                     # the front to the square
                if tick:
                    for j in range(3):
                        w = s.L / 3
                        s.fill(d, A, f"cassa{j + 1}", box(j * w + 0.08, g + 0.02, (j + 1) * w - 0.08, g + 2.85), 0.03)
                else:
                    s.fill(d, A, "bacheca", box(0.4, g + 0.7, s.L - 0.4, g + 2.4), 0.03)
    # the grille between them, posts
    for a, b in (((237.8, -142.9), (242.4, -143.2)), ((242.4, -143.2), (246.7, -140.9))):
        s = Side(a, b)
        for S in (s, Side(s.b, s.a)):
            S.fill(d, A, "cancello", box(0, g + 0.03, S.L, g + 2.95), 0.0, sk.CUT)
        s.box(m, 0, s.L, g + 0.03, g + 0.12, BLACK, 0.03, -0.03, METAL)
        s.box(m, 0, s.L, g + 2.0, g + 2.08, BLACK, 0.03, -0.03, METAL)
    for u, v in ((232.8, -144.6), (236.9, -145.4), (242.7, -144.4), (247.6, -141.9), (250.4, -139.2), (242.4, -143.2)):
        m.box(METAL, u - 0.07, u + 0.07, v - 0.07, v + 0.07, g - 0.1, g + 3.0, BLACK, skip=("-z", "+z"))
    # the writings on the fascias
    for a, b, c, w, z0, z1 in (((232.3, -145.2), (237.2, -146), "arena_g", 4.4, 3.25, 5.0), ((237.5, -144.5), (243, -145), "piste", 4.6, 3.08, 3.78),
                               ((243, -145), (246.3, -141.5), "arena", 4.2, 3.25, 4.6), ((247.8, -142.5), (251, -139), "piste2", 4.2, 3.08, 3.78)):
        s = Side(a, b)
        s.box(m, s.L / 2 - w / 2, s.L / 2 + w / 2, g + z0, g + z1, BLACK, 0.16, 0.02, METAL)
        s.fill(d, A, c, box(s.L / 2 - w / 2 + 0.05, g + z0 + 0.04, s.L / 2 + w / 2 - 0.05, g + z1 - 0.04), 0.175)
    for (u, v), cols in zip(((240.0, -141.6), (241.4, -141.7), (242.8, -141.0), (244.1, -139.9)),
                            (((206, 30, 40), (206, 30, 40)), ((206, 30, 40), (30, 60, 150)), ((206, 30, 40), WHITE, (206, 30, 40)), ((28, 34, 40), (28, 34, 40)))):
        k.flag(m, d, u, v, g, 7.4, cols, (1.0, 0.35))
    for u, v in ((249.9, -148.7), (251.6, -147.0), (253.2, -145.1), (254.9, -143.2), (256.6, -141.6), (258.2, -140.1), (259.7, -138.4)):
        sk.bollard(m, u, v, z(u, v), 0.3)


# ------------------------------------------------------------------ the pale yellow house
FH = t.frame(263.6, -122.2, 46.9)
HOUSE = rett(-7.2, 7.2, -5.7, 5.7)
YELLOW = (226, 214, 166)


def house(m, d, A, z):
    g = min(z(*p) for p in HOUSE * 0.97)
    G = max(g, z(0, -6.5) - 0.2)
    rng = np.random.default_rng(12)
    tops = [G + 0.95 + 3.05 * i for i in range(4)]
    for n, s in lati(HOUSE).items():
        xs = {"S": (1.9, 5.4, 9.0, 12.5), "N": (1.9, 5.4, 9.0, 12.5), "W": (2.6, 8.6), "E": (2.8, 8.6)}[n]
        op = []
        for j, y in enumerate(tops):
            for x in xs:
                if n == "S" and j == 0 and x == 5.4:
                    continue
                if n == "S" and x == 12.5 and j:
                    op.append((rect(x, y - 0.8, 1.7, 2.25), "balcone"))
                else:
                    op.append((rect(x, y, 1.25, 1.45), f"finestra{int(rng.integers(4))}"))
        if n == "S":
            op.append((rect(5.4, G + 0.1, 1.3, 2.3), "portoncino"))
        s.wall(m, d, A, [(g - 1.0, G + 0.45, (170, 164, 150)), (G + 0.45, G + 12.6, YELLOW)], op, reveal=0.16, reveal_col=(236, 232, 214))
        for o, c in op:
            if c.startswith("finestra"):
                a, b, e, _ = o.bounds
                s.box(m, a - 0.1, e + 0.1, b - 0.08, b, pl((214, 208, 192)), 0.09)
        if n == "S":
            for y in tops[1:]:
                k.balcony(m, d, A, s, 11.1, 14.1, y - 0.85, 1.2, 1.0, rail=True)
            s.box(m, 4.4, 6.4, G + 2.7, G + 2.84, pl((214, 208, 192)), 0.9)
        for x in (0.25, s.L - 0.25):
            if n in "SN":
                k.downpipe(d, s, x, G, G + 12.5, (120, 96, 76))
    sk.hip(m, -7.2, 7.2, -5.7, 5.7, G + 12.6, G + 14.6, (112, 92, 78), 0.95, (110, 86, 68))
    k.chimney(m, -3.6, 0.8, G + 13.2, G + 15.7, 0.9, (150, 96, 74))


# ------------------------------------------------------------------ pictures
def rete(w=256, h=140, step=14):
    """Chain-link wire."""
    im = Image.new("RGBA", (w * 2, h * 2), (150, 154, 156, 0))
    d = ImageDraw.Draw(im)
    for x in range(-2 * h, 2 * w + 1, step * 2):
        d.line([(x, 0), (x + 2 * h, 2 * h)], fill=(150, 154, 156, 255), width=3)
        d.line([(x + 2 * h, 0), (x, 2 * h)], fill=(150, 154, 156, 255), width=3)
    return im.resize((w, h), Image.LANCZOS)


def sbarre(w=300, h=200, n=26):
    im = Image.new("RGBA", (w, h), (*BLACK, 0))
    d = ImageDraw.Draw(im)
    for i in range(n + 1):
        x = int(i * (w - 4) / n)
        d.rectangle([x, 0, x + 3, h], fill=(*BLACK, 255))
    return im


def scritte(w, h, bg, rows):
    """Lines of text: (text, centre y as a fraction, size, colour)."""
    im = Image.new("RGBA", (w, h), (*bg, 255))
    d = ImageDraw.Draw(im)
    for s, y, px, c in rows:
        f = font(INTER_B, px)
        while f.getlength(s) > w * 0.94 and px > 8:
            px -= 1
            f = font(INTER_B, px)
        d.text((w / 2, h * y), s, fill=(*c, 255), font=f, anchor="mm")
    return im


def arena(w, h):
    """The board of the rink: a red bow over the name, white below and black under it."""
    im = scritte(w, h, (246, 246, 244), [("cornur", 0.36, int(h * 0.42), (24, 34, 92)), ("arena", 0.74, int(h * 0.27), (208, 30, 48))])
    ImageDraw.Draw(im).arc([w * 0.2, h * 0.06, w * 0.8, h * 0.6], 200, 330, fill=(208, 30, 48, 255), width=5)
    return im


def textures():
    rng = np.random.default_rng(100)
    A = dr.Atlas()
    for i in range(2):
        A.put(f"vetro{i}", k.vetrina(200, 270, rng, BLUE, 1, trans=0.0))
    A.put("vetro_porta", k.vetrina(200, 270, rng, BLUE, 2, trans=0.16))
    A.put("ingresso", scritte(300, 70, (26, 30, 42), [("CINEMA MULTISALA", 0.5, 34, (240, 240, 240))]))
    A.put("rete", rete())
    A.put("cancello", sbarre())
    im = scritte(90, 100, (232, 232, 228), [("ACCESSO", 0.82, 16, (40, 40, 44)), ("VIETATO", 0.94, 14, (40, 40, 44))])
    dd = ImageDraw.Draw(im)
    dd.ellipse([14, 6, 76, 68], fill=(206, 26, 34, 255))
    dd.ellipse([22, 14, 68, 60], fill=(30, 70, 160, 255))
    dd.line([(26, 18), (64, 56)], fill=(206, 26, 34, 255), width=8)
    A.put("divieto", im)
    im = scritte(100, 230, (24, 78, 168), [("P", 0.24, 110, (250, 250, 250)), ("CineStur", 0.56, 22, (250, 250, 250)), ("clienti", 0.68, 18, (250, 250, 250)),
                                          ("a pagamento", 0.86, 14, (250, 226, 60))])
    A.put("pilone", im)
    A.put("arena_g", arena(300, 118))
    A.put("arena", arena(300, 96))
    A.put("piste", scritte(420, 64, BLACK, [("PISTE DEL GHIACCIO", 0.5, 38, (240, 240, 240))]))
    A.put("piste2", scritte(400, 64, BLACK, [("CASSA  1  2  3", 0.5, 38, (240, 240, 240))]))
    for i in (1, 2, 3):
        im = scritte(110, 230, (206, 150, 52), [(str(i), 0.1, 26, (250, 250, 246))])
        dd = ImageDraw.Draw(im)
        dd.rectangle([8, 46, 102, 134], fill=(222, 172, 72, 255), outline=(120, 88, 34, 255), width=3)
        for y in range(56, 130, 9):
            dd.line([(12, y), (98, y)], fill=(178, 128, 44, 255), width=2)
        dd.rectangle([0, 138, 110, 146], fill=(180, 182, 182, 255))
        A.put(f"cassa{i}", im)
    im = scritte(260, 130, (238, 238, 232), [("ORARI PATTINAGGIO", 0.14, 20, (24, 34, 92))])
    dd = ImageDraw.Draw(im)
    for i in range(6):
        dd.rectangle([16, 34 + i * 15, 110 + (i * 37) % 60, 40 + i * 15], fill=(120, 124, 130, 255))
        dd.rectangle([190, 34 + i * 15, 240, 40 + i * 15], fill=(206, 60, 60, 255))
    A.put("bacheca", im)
    for i in range(4):
        A.put(f"finestra{i}", k.finestra(150, 175, rng, blind=(0.0, 0.35, 0.6, 0.0)[i], blind_col=(236, 236, 232), curtain=(0.4, 0.0, 0.0, 0.0)[i]))
    A.put("balcone", k.finestra(200, 260, rng, blind=0.2, blind_col=(236, 236, 232), leaves=2))
    A.put("portoncino", cp.porta(140, 250, (96, 66, 44), 3))
    return t.files_of(A, rng), A


BUILDINGS = [
    t.edificio("Ingresso", cp.F, [ENTRANCE], 290.0, 325.0, entrance, cut=1.6),
    t.edificio("Cancelli", F0, [GATES], 290.0, 325.0, gates, cut=1.2, prop=2.5),
    t.edificio("CasaGialla", FH, [HOUSE], 290.0, 330.0, house, cut=1.5),
]
PIAZZALE = shapely.LineString(WALL).buffer(0.3, cap_style="flat")
GROUND_PARTS = [t.edificio("Piazzale", F0, [np.array(PIAZZALE.exterior.coords)[:-1]], 290.0, 291.0, forecourt, cut=0.1)]
__all__ = ["BUILDINGS", "GROUND_PARTS", "textures"]
