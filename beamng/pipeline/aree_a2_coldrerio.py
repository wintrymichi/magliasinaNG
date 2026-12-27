"""The two service areas of Coldrerio by hand (aree_a2.py): the western one towards Chiasso with the green canopies, the eastern
one towards the Gotthard with the yellow edges. The same owner built both shops with the same dark cladding of leaning ribs,
round corners and a higher round head with a white edge."""
import aree_a2_kit as a
import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
from aree_a2_kit import BIANCO, GIALLO, ONDA, TURCHESE, VELO, VERDE, Pianta
from cadenazzo_kit import bx
from case_kit import INTER_BL, PLASTER
from lugano_sud_kit import METAL, WHITE
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
from stazioni_kit import Side, pl

# western area: outlines from swisstopo's surface model
TETTO_O = Pianta((9046.3, -15511.6), (9061.3, -15565.4))
LARGO_O = 12.1
CAMION_O = [(9024.0, -15491.4), (9015.6, -15505.0), (9028.8, -15512.4), (9036.6, -15499.0)]
CORPO_O = a.smussa([(9029.0, -15511.0), (9018.0, -15533.0), (9020.6, -15546.2), (9022.8, -15550.4), (9044.0, -15562.4), (9047.4, -15562.0), (9051.8, -15551.6), (9046.0, -15547.4), (9042.6, -15546.0), (9035.0, -15511.4)],
                   [1.0, 1.0, 2.0, 1.0, 2.0, 2.0, 2.5, 0.5, 1.0, 1.0])
TESTA_O = a.smussa([(9028.4, -15512.0), (9018.2, -15531.6), (9019.6, -15535.0), (9028.2, -15535.0), (9035.0, -15515.6), (9034.4, -15510.4)], [2.2, 1.5, 1.5, 3.0, 2.0, 2.0])
FOTOV_O = [(8999.6, -15539.0), (9005.0, -15539.0), (9005.0, -15521.6), (8999.6, -15521.6)]
# eastern area
TETTO_E = Pianta((9276.2, -15549.6), (9297.4, -15571.6))
LARGO_E = 10.4
CAMION_E = [(9262.9, -15526.6), (9265.0, -15543.2), (9280.4, -15541.0), (9278.0, -15524.8)]
CORPO_E = a.smussa([(9261.0, -15548.8), (9249.2, -15551.0), (9248.0, -15557.0), (9280.8, -15589.4), (9285.0, -15591.0), (9293.8, -15589.0), (9295.6, -15585.4), (9290.0, -15578.0)],
                   [0.6, 3.0, 2.0, 1.5, 2.5, 2.5, 2.5, 1.0])
TESTA_E = a.smussa([(9288.6, -15577.0), (9279.6, -15587.2), (9280.8, -15589.4), (9285.0, -15591.0), (9293.8, -15589.0), (9295.6, -15585.4)], [0.2, 0.2, 1.5, 2.5, 2.5, 2.5])
PASSO = (2.0, 3.0)                       # m: the tile of the ribs


def orlo_pb(zc, zt):
    """White edge with a turquoise and a green band."""
    h = zt - zc
    return [((0.0, zc), (0.26, zc), BIANCO), ((0.26, zc), (0.26, zc + 0.24 * h), BIANCO), ((0.31, zc + 0.24 * h), (0.31, zc + 0.52 * h), TURCHESE),
            ((0.31, zc + 0.52 * h), (0.31, zc + 0.74 * h), VERDE), ((0.26, zc + 0.74 * h), (0.26, zt), BIANCO), ((0.26, zt), (-0.35, zt), BIANCO), ((-0.35, zt), (-0.35, zt - 0.12), BIANCO)]


def orlo_ene(zc, zt):
    """A grey edge that leans out, a round yellow band, a light slope over it."""
    h, g, y = zt - zc, (206, 210, 212), GIALLO
    return [((0.0, zc), (0.05, zc + 0.08 * h), y), ((0.05, zc + 0.08 * h), (0.5, zc + 0.5 * h), g), ((0.5, zc + 0.5 * h), (0.6, zc + 0.58 * h), y), ((0.6, zc + 0.58 * h), (0.6, zc + 0.68 * h), y),
            ((0.6, zc + 0.68 * h), (0.5, zc + 0.76 * h), y), ((0.5, zc + 0.76 * h), (0.0, zt), (214, 224, 230)), ((0.0, zt), (-0.4, zt), BIANCO), ((-0.4, zt), (-0.4, zt - 0.12), BIANCO)]


def distributore(m, d, A, z, F, W, zt, us, vs, L, edge, key, tondo, targa, col=BIANCO):
    """A fuel canopy L x W in the plan F with islands of length L at us x vs, a post in the middle of each."""
    P = F.rect(0, 0, F.L, W)
    G = float(np.median([z(*F(u, v)) for u in us for v in vs]))
    zc = max(zt - 0.98, G + a.CLEAR)
    a.pensilina(m, d, P, zc, zt, edge(zc, zt))
    for i, (u, v) in enumerate((u, v) for v in vs for u in us):
        p = F(u, v)
        a.isola(f"{key}_{i}", F, p, L, z, 2, "pump_b", extras=i % 3 == 0)
        a.pilastro(m, p, z(*p), zc, col, 0.5 if tondo else 0.4, tondo)
        for x in (-L / 2 - 0.6, L / 2 + 0.6):
            a.archetto(m, F(u + x, v), F.t, z(*F(u + x, v)))
        for x, q in ((0.3, 1), (-0.3, -1)):
            r = F.side(u + x, v - 0.42 * q, u + x, v + 0.42 * q)
            bx(m, r, 0, 0.84, z(*p) + 2.5, z(*p) + 3.7, (236, 236, 232), 0.03, -0.03)
            r.fill(d, A, targa, box(0.02, z(*p) + 2.52, 0.82, z(*p) + 3.68), 0.042)
    return P, G, zc


def tetto_camion(m, d, A, z, P, zt, axis, edge, key, tondo, col=BIANCO):
    """The lorries' canopy: one island in the middle, along the lane `axis`."""
    q = np.mean(P, 0)
    G = z(*q)
    zc = zt - 0.9
    a.pensilina(m, d, P, zc, zt, edge(zc, zt))
    F = Pianta(q, q + np.asarray(axis, float))
    a.isola(key, F, q, 8.6, z, 2, "pump_a", False)
    for x in (0.0, -5.6, 5.6):
        p = F(x, 0)
        if x:
            a.archetto(m, p, F.t, z(*p))
        else:
            a.pilastro(m, p, G, zc, col, 0.55, tondo)
    for p in (F(-3.7, 0), F(3.7, 0)):
        a.pilastro(m, p, z(*p), zc, col, 0.32, tondo)
    campi(m, P, zt - 0.1, F.t, 2, 1.0)


def campi(m, P, z, along, n, inset, rows=5, gap=0.8):
    """Solar panels all over the roof P in n fields along `along`."""
    t = np.asarray(along, float) / np.hypot(*along)
    q = np.array([-t[1], t[0]])
    R = np.asarray(P, float)
    x, y = R @ t, R @ q
    L, D = np.ptp(x) - 2 * inset, np.ptp(y) - 2 * inset
    w = (L - (n - 1) * gap) / n
    for i in range(n):
        c.solare(m, (x.min() + inset + i * (w + gap)) * t + (y.min() + inset) * q, t, w, D, z, rows, 3.0, 0.05)


def ombra(m, d, P, z0, zr, zt, holes=(), white=None):
    """The dark building P: ribs from z0 up to the roof zr, the same ribs standing free up to zt (holes: {side: outline}),
    or a white edge up to zt."""
    P = k.ccw(P)
    x = 0.0
    top = white if white else zr
    base = 1.6 if not white else 0.0              # the concrete foot: the round head stands on the roof
    for i in range(len(P)):
        s = Side(P[i], P[(i + 1) % len(P)])
        g = box(0, z0 + (0.4 if base else -0.1), s.L, top)
        h = [q for j, q in holes if j == i]
        for q in h:
            g = g.difference(q)
        s.panel(m, ONDA, g, WHITE, 0.0, uvs=lambda q, zz, x=x: ((x + q) / PASSO[0], (zz - top) / PASSO[1]))
        if base:
            f = box(-0.03, z0 - base, s.L + 0.03, z0 + 0.4)
            for q in h:
                f = f.difference(q)
            s.plate(m, f, pl((206, 206, 200)), 0.0, 0.06)
        if white:
            s.panel(m, METAL, box(0, white, s.L, zt), BIANCO)
            Side(s.b, s.a).panel(m, METAL, box(0, zr, s.L, zt), GRIGIO, -0.25)
        else:
            s.panel(d, VELO, box(0, zr, s.L, zt), WHITE, 0.0, uvs=lambda q, zz, x=x: ((x + q) / PASSO[0], (zz - top) / PASSO[1]))
            d.tube(METAL, [d.F.W(*s.a, zt), d.F.W(*s.b, zt)], 0.05, (70, 70, 74), 5)
        x += s.L
    c.tetto(m, P, zr if white else zr - 0.02, (150, 150, 146))
    return P


GRIGIO = (190, 192, 192)


def lato_di(P, p, q):
    """The index of the side of the counterclockwise outline P that lies along p -> q."""
    m_ = (np.asarray(p, float) + q) / 2
    P = k.ccw(P)
    D = []
    for i in range(len(P)):
        s = Side(P[i], P[(i + 1) % len(P)])
        t = np.clip((m_ - s.a) @ s.d, 0, s.L)
        D.append(np.hypot(*(s.a + t * s.d - m_)) + (0 if s.L > 6 else 5))
    return int(np.argmin(D))


def ingresso(m, d, A, s, x0, x1, G, h=3.3, depth=1.7, cells=("n0", "porta", "n1", "n2"), sign="izi_s"):
    """A recess in the dark front with the doors and windows of the shop, its board over it."""
    g = box(x0, G - 0.1, x1, G + h)
    s.rims(m, PLASTER, box(x0 - 1, G - 0.5, x1 + 1, G + h + 1).difference(g), pl((58, 58, 62)), -depth, 0.0, holes_only=True)
    n = len(cells)
    w = (x1 - x0) / n
    s.panel(m, METAL, g, (44, 46, 50), -depth)
    for i, cell in enumerate(cells):
        s.fill(d, A, cell, box(x0 + i * w + 0.06, G + 0.05, x0 + (i + 1) * w - 0.06, G + h - 0.35), -depth + 0.03)
    m.poly_flat(PLASTER, [tuple(s.uv(x, o)) for x, o in ((x0, 0.0), (x1, 0.0), (x1, -depth), (x0, -depth))], G + 0.05, True, pl((150, 150, 146)))
    k.flat_sign(m, d, A, s, (x0 + x1) / 2, G + h + 0.15, 4.6, 0.85, sign, 0.16, (240, 240, 238))


def vetri(m, d, A, P, z0, z1, idx, cells):
    """Behind the ribs of a round front the glass shines through: windows, and the ribs before them."""
    P = k.ccw(P)
    x = 0.0
    for i in range(len(P)):
        s = Side(P[i], P[(i + 1) % len(P)])
        if i in idx:
            s.fill(d, A, cells[i % len(cells)], box(0, z0, s.L, z1), 0.02)
            s.panel(d, VELO, box(0, z0, s.L, z1), WHITE, 0.16, uvs=lambda q, zz, x=x: ((x + q) / PASSO[0] / 0.8, (zz - z1) / PASSO[1]))
        x += s.L


def macchine(m, spots, z, along):
    for x, y, L, W, h in spots:
        a.condizionatore(m, c.rett((x, y), along, L, W), z, h, (214, 216, 216))


# ------------------------------------------------------------------ the western area
def ovest(m, d, A, z):
    _, _, zc = distributore(m, d, A, z, TETTO_O, LARGO_O, 317.2, (5.6, 14.5, 23.4, 32.3, 41.2, 50.1), (2.7, 9.4), 6.0, orlo_pb, "ovest", False, "ultima")
    campi(m, TETTO_O.rect(6.0, 0.6, 43.0, LARGO_O - 0.6), 317.15, TETTO_O.t, 4, 0.7, 6)
    F, W = TETTO_O, LARGO_O
    for s, xs in ((F.side(F.L, W, 0, W), (2.4, F.L - 2.4)), (F.side(0, 0, F.L, 0), (2.4, F.L - 2.4)), (F.side(F.L, 0, F.L, W), (2.0,)), (F.side(0, W, 0, 0), (W - 2.0,))):
        for x in xs:
            g = Point(x, (zc + 317.2) / 2).buffer(0.78, quad_segs=8)
            s.plate(m, g, BIANCO, 0.0, 0.4, METAL)
            s.fill(d, A, "pb", g, 0.412)
    tetto_camion(m, d, A, z, CAMION_O, 317.1, (8.4, 13.7), orlo_pb, "ovest_camion", False)


def ovest_negozio(m, d, A, z):
    """The shop and restaurant of the western area."""
    G = float(np.median([z(x, y) for x, y in ((9044, -15530), (9042, -15518), (9047, -15545), (9016, -15541))]))
    zr, zt = 316.35, 317.45
    i = lato_di(CORPO_O, (9042.6, -15546.0), (9035.0, -15511.4))
    s = k.sides(CORPO_O)[i]
    door = box(6.0, G - 0.1, 19.0, G + 3.3)
    P = ombra(m, d, CORPO_O, G, zr, zt, [(i, door)])
    ingresso(m, d, A, s, 6.0, 19.0, G)
    a.marciapiede(m, CORPO_O, z, which=lambda x, y: x > 9034.0 and y > -15553.0)
    # the restaurant behind its ribs, towards the lorries and the pumps
    j = [n for n in range(len(P)) if P[n][0] > 9040 and P[n][1] < -15549]
    vetri(m, d, A, CORPO_O, G + 0.5, G + 3.9, j, ("bar0", "bar1", "bar2"))
    ombra(m, d, TESTA_O, zr, 319.35, 319.7, white=318.7)
    campi(m, [(9024.0, -15534.0), (9029.0, -15534.0), (9034.0, -15514.0), (9029.0, -15514.0)], 319.4, (0.3, 0.95), 1, 0.6, 4)
    for x, y, L, W in ((9037.6, -15530.4, 6.0, 5.0), (9038.8, -15541.5, 7.0, 4.6), (9025.5, -15543.0, 5.0, 4.6), (9031.5, -15548.2, 7.0, 3.0), (9045.5, -15553.0, 6.0, 5.0)):
        campi(m, c.rett((x, y), (0.27, -0.96) if y > -15545 else (0.86, -0.5), L, W), zr, (0.27, -0.96) if y > -15545 else (0.86, -0.5), 1, 0.1, 3)
    macchine(m, ((9037.0, -15552.4, 5.0, 2.4, 1.6), (9033.0, -15539.5, 3.0, 1.6, 1.1), (9036.0, -15526.0, 2.0, 1.4, 1.0), (9042.0, -15558.0, 2.2, 1.2, 0.9)), zr, (0.86, -0.5))
    c.lettere(d, A, (9029.8, -15513.6), (9022.6, -15527.6), 319.75, 321.75, "izi_l")
    c.lettere(d, A, (9026.0, -15551.0), (9035.0, -15556.2), 317.5, 319.3, "izi_l")
    # the shed with solar panels by the wood
    g = min(z(*q) for q in FOTOV_O)
    m.poly_flat(METAL, FOTOV_O, 314.75, True, GRIGIO)
    m.poly_flat(METAL, FOTOV_O, 314.6, False, GRIGIO)
    m.ring(METAL, k.ccw(FOTOV_O), 314.6, 314.95, BIANCO)
    campi(m, FOTOV_O, 314.8, (0, 1), 3, 0.3, 4, 0.4)
    for y in (-15538.6, -15532.9, -15527.4, -15521.9):
        for x in (8999.9, 9004.7):
            m.box(METAL, x - 0.07, x + 0.07, y - 0.07, y + 0.07, z(x, y) - 0.4, 314.6, (120, 124, 128), skip=("-z", "+z"))
    c.pelle(m, Side(FOTOV_O[3], FOTOV_O[0]), g - 0.5, 314.6, (170, 174, 176), c.LAMIERA, tile=(1.0, 1.0))


# The ramp from the motorway down to the western area (the middle of the lane on OpenStreetMap: 9152,-15503 and 9156,-15510): the
# bridges of the build begin at its end and beside it, so its right half stood 0.8 m lower, then open over the way out. Heights of the
# carriageway around it, measured on the level (v39).
RAMPA_O = ([(9145.4, -15497.6, 316.60), (9146.9, -15501.2, 316.56), (9148.4, -15505.6, 316.49), (9149.6, -15510.0, 316.40), (9150.6, -15514.4, 316.32), (9151.4, -15518.9, 316.25)],
           [(9152.0, -15498.6, 316.53), (9153.8, -15501.2, 316.49), (9156.0, -15504.8, 316.38), (9157.2, -15508.4, 316.42), (9158.0, -15512.4, 316.40), (9158.4, -15518.0, 316.24)])


def ovest_insegne(m, d, A, z):
    """The curved price pillar in its bed of stones, white globes, flags, chargers, bins."""
    a.soletta(m, *RAMPA_O, parapet=(1, 5))
    p = np.array([9072.8, -15573.8])
    t = np.array([0.92, 0.39]) * 0.95
    a.prezzi(m, d, A, tuple(p - t), tuple(p + t), z(*p), 7.0, "pil_pb")
    for x, y, r in ((9080.4, -15556.9, 0.45), (9081.6, -15559.0, 0.3), (9079.9, -15567.6, 0.5), (9066.0, -15571.4, 0.35)):
        m.blob(METAL, m.F.W(x, y, z(x, y) + r * 0.85), (r, r, r), (240, 240, 236), _Liscio(), k=7)
    for i, (x, y) in enumerate(((9079.6, -15554.4), (9081.2, -15556.0), (9036.8, -15490.4), (9039.0, -15494.2), (9040.6, -15489.0), (9042.2, -15492.4))):
        c.bandiera(m, d, A, x, y, z(x, y), 7.2, "b_ecza" if i != 3 else "b_izi", WHITE, (0.95, -0.3), 1.15, 4.0)
    for x, y in ((9132.4, -15546.9), (9139.3, -15545.3)):
        a.colonnina(m, d, A, (x, y), (-0.25, -0.97), z(x, y), "gofest", 1.3, 2.1, 0.9)
    for x, y in ((9084.2, -15527.2), (9091.4, -15546.6), (9098.4, -15561.6), (9112.2, -15565.0), (9058.0, -15571.2)):
        a.cestino(m, x, y, z(x, y), (206, 44, 40))


class _Liscio:
    """A random generator that gives none: smooth balls."""
    uniform = staticmethod(lambda lo, hi, size=None: np.full(size, (lo + hi) / 2) if size else (lo + hi) / 2)
    random = staticmethod(lambda size=None: np.full(size, 0.5) if size else 0.5)
    standard_normal = staticmethod(lambda size=None: np.zeros(size) if size else 0.0)


# ------------------------------------------------------------------ the eastern area
def est(m, d, A, z):
    F, W = TETTO_E, LARGO_E
    _, _, zc = distributore(m, d, A, z, F, W, 319.55, (5.2, 15.2, 25.2), (2.3, 8.1), 6.0, orlo_ene, "est", True, "ene_p", (206, 210, 212))
    campi(m, F.rect(7.0, 0.8, 24.0, W - 0.8), 319.5, F.t, 2, 0.7, 5)
    for s, x in ((F.side(F.L, W, 0, W), 3.6), (F.side(F.L, 0, F.L, W), 2.6), (F.side(0, W, 0, 0), W - 2.6), (F.side(0, 0, F.L, 0), 3.6)):
        k.letters3d(d, A, s, x, zc + 0.16, 3.2, 1.0, "ene_l", 0.68)
    tetto_camion(m, d, A, z, CAMION_E, 319.4, (1.0, 0.14), orlo_ene, "est_camion", True, (206, 210, 212))


def est_negozio(m, d, A, z):
    """The shop and restaurant of the eastern area, its round head to the south."""
    G = float(np.median([z(x, y) for x, y in ((9280, -15564), (9268, -15552), (9296, -15576), (9262, -15572))]))
    zr, zt = 318.4, 319.55
    i = lato_di(CORPO_E, (9290.0, -15578.0), (9261.0, -15548.8))
    s = k.sides(CORPO_E)[i]
    door = box(2.4, G - 0.1, 14.4, G + 3.3)
    P = ombra(m, d, CORPO_E, G, zr, zt, [(i, door)])
    ingresso(m, d, A, s, 2.4, 14.4, G)
    j = [n for n in range(len(P)) if min(P[n][1], P[(n + 1) % len(P)][1]) < -15580 and P[n][0] > 9281 and n != i]
    vetri(m, d, A, CORPO_E, G + 0.4, G + 4.2, j, ("bar0", "bar1", "bar2"))
    ombra(m, d, TESTA_E, zr, 320.5, 320.9, white=319.75)
    for x, y, L, W in ((9262.8, -15563.4, 15.0, 5.0), (9269.6, -15557.4, 13.0, 4.4), (9276.4, -15574.6, 8.0, 4.4), (9281.6, -15569.6, 9.0, 4.4)):
        campi(m, c.rett((x, y), (0.7, -0.71), L, W), zr, (0.7, -0.71), 1, 0.1, 3)
    macchine(m, ((9256.4, -15553.6, 4.4, 2.2, 1.0), (9264.6, -15555.0, 2.6, 1.4, 0.9), (9280.4, -15580.6, 4.6, 2.4, 1.1)), zr, (0.7, -0.71))
    c.lettere(d, A, (9285.6, -15589.4), (9293.0, -15586.8), 320.95, 322.6, "izi_l")
    c.lettere(d, A, (9258.4, -15550.6), (9250.8, -15552.0), 319.6, 321.2, "izi_l")


def est_insegne(m, d, A, z):
    """The price pillar on the green strip, five flags by the picnic lawn, bins, the barrier of the staff car park."""
    p, t = np.array([9320.6, -15563.6]), np.array([0.72, 0.69]) * 0.85
    a.prezzi(m, d, A, tuple(p - t), tuple(p + t), z(*p), 5.2, "pil_ene")
    for i, cell in enumerate(("b_izi", "b_ecza", "b_globo", "b_ecza", "b_izi")):
        q = np.array([9326.8, -15584.6]) + i * np.array([-3.55, -2.95])
        c.bandiera(m, d, A, *q, z(*q), 7.6, cell, WHITE, (0.7, -0.7), 1.2, 4.2)
    for q in ((9327.8, -15587.0), (9315.6, -15597.0), (9331.6, -15574.6), (9341.6, -15586.0)):
        a.cestino(m, *q, z(*q))
    for q in ((9335.0, -15593.6), (9336.4, -15595.2), (9337.8, -15596.8)):
        c.scatola(m, c.rett(q, (0.7, -0.7), 0.9, 1.0), z(*q) - 0.3, z(*q) + 2.0, (236, 238, 238), METAL, (226, 228, 228))
    q = np.array([9311.4, -15570.4])
    g = z(*q)
    bx(m, Side(q - (0.2, 0), q + (0.2, 0)), 0, 0.4, g - 0.2, g + 1.1, (90, 94, 98), 0.2, -0.2)
    r = np.array([9312.6, -15575.6])
    k.tube(m, [m.F.W(*q, g + 0.95), m.F.W(*r, g + 0.95)], 0.05, (240, 240, 238), 6)


FUEL_OLD = (9063.0, -15549.0, 9083.0, -15535.0)          # the small canopy the build put beside the real one
OVEST_B = [
    ("Distributore", c.impronta(TETTO_O.rect(0, 0, TETTO_O.L, LARGO_O), vecchi=[FUEL_OLD]), 310.0, 320.0, ovest),
    ("Camion", c.impronta(CAMION_O), 310.4, 320.0, lambda m, d, A, z: None),
    ("Negozio", list(Polygon(CORPO_O).union(Polygon(TESTA_O)).buffer(0.6).union(box(9030.0, -15512.5, 9034.5, -15508.1)).simplify(0.1).exterior.coords)[:-1], 309.0, 324.0, ovest_negozio),
    ("Fotovoltaico", c.impronta(FOTOV_O, vecchi=[(8997.6, -15539.4, 9005.3, -15521.7)]), 308.0, 318.0, lambda m, d, A, z: None),
    ("Insegne", [(9072, -15573), (9073, -15573), (9073, -15574), (9072, -15574)], 310.0, 320.0, ovest_insegne),
]
EST_B = [
    ("Distributore", c.impronta(TETTO_E.rect(0, 0, TETTO_E.L, LARGO_E)), 312.4, 323.0, est),
    ("Camion", c.impronta(CAMION_E, vecchi=[(9261.8, -15543.6, 9265.3, -15527.1)]), 312.4, 323.0, lambda m, d, A, z: None),
    ("Negozio", list(Polygon(CORPO_E).buffer(0.6).simplify(0.1).exterior.coords)[:-1], 311.0, 326.0, est_negozio),
    ("Insegne", [(9320, -15563), (9321, -15563), (9321, -15564), (9320, -15564)], 312.0, 320.0, est_insegne),
]


# ------------------------------------------------------------------ pictures
def textures():
    rng = np.random.default_rng(2)

    def fill(A, rng):
        rosso, verde = (196, 30, 60), (0, 118, 66)
        A.put("pb", a.stemma("pb"))
        im = Image.new("RGBA", (110, 150), (252, 224, 40, 255))
        q = ImageDraw.Draw(im)
        q.polygon([(0, 0), (110, 0), (0, 96)], fill=(110, 186, 44)), q.text((55, 118), "ultimo", font=k.font(INTER_BL, 27), fill=verde, anchor="mm")
        A.put("ultima", im)
        im = Image.new("RGBA", (110, 150), (250, 208, 20, 255))
        q = ImageDraw.Draw(im)
        q.text((55, 32), "ene", font=k.font(INTER_BL, 42), fill=(26, 26, 26), anchor="mm"), q.rectangle([0, 62, 110, 106], fill=(0, 130, 66)), q.text((55, 84), "diesel +", font=k.font(INTER_BL, 23), fill=WHITE, anchor="mm")
        q.rectangle([0, 106, 110, 150], fill=(240, 240, 236)), q.text((55, 128), "self", font=k.font(INTER_BL, 26), fill=(40, 40, 40), anchor="mm")
        A.put("ene_p", im)
        im = Image.new("RGBA", (440, 138), (0, 0, 0, 0))
        q = ImageDraw.Draw(im)
        im.alpha_composite(a.stemma("ene").resize((130, 130), Image.LANCZOS), (4, 4)), q.text((152, 66), "ene", font=k.font(INTER_BL, 150), fill=(120, 124, 128, 255), anchor="lm")
        A.put("ene_l", im)
        A.put("izi_l", a.izi(620, 150, (150, 26, 50, 0), (150, 26, 50, 255)))
        A.put("izi_s", a.izi(420, 78, (240, 240, 238, 255), rosso + (255,)))
        sub = a.izi(260, 86, (240, 240, 238, 255), rosso + (255,))
        A.put("pil_pb", a.pilone(260, 930, "pb", verde, verde, "pb", a.PREZZI + (("Ad-blu", "0.83"),), (90, 255, 120), sub, ("ultimo", (252, 224, 40), verde)))
        A.put("pil_ene", a.pilone(300, 860, "ene", (232, 232, 226), (40, 40, 40), "ene", a.PREZZI[:4], (255, 140, 40)))
        A.put("b_izi", a.izi(130, 460, rosso + (255,), WHITE, True))
        A.put("b_ecza", c.scritta("ecza", 460, 130, (246, 246, 244), rosso, 112, INTER_BL).rotate(90, expand=True))
        A.put("b_globo", c.scritta("Globo Blu", 460, 130, (44, 56, 130), WHITE, 72, INTER_BL).rotate(90, expand=True))
        A.put("gofest", a.carica("GOFEST", (0, 140, 190)))
        for i in range(3):
            A.put(f"n{i}", a.interno(260, 230, rng, "shop"))
            A.put(f"bar{i}", a.interno(200, 260, rng, "bar", panes=2))
    A = a.atlante(rng, c.negozi, fill)
    return a.files_of(A, rng), A
