"""The exhibition hall at the corner of Via alla Morettina and Via alla Peschiera, the long low annex before the emergency
centre and the cement poster tower that stands out of it (22 m), from the street photos of 2024 and the survey. The names
are parodies."""

import cadenazzo_kit as k
import case_kit as ck
import cpt_kit as c
import da_renato as dr
import numpy as np
from case_kit import INTER_B, INTER_BL, PLASTER
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
from stazioni_kit import METAL, Side, pl

STONE = "mp_kit_sasso"
F = c.frame((20.0, 28.0), (20.0 + 0.9166, 28.0 - 0.3998))
W, L, HI = 40.35, 80.7, 31.6
P = [(0, 0), (W, 0), (W, L), (0, L)]
SHED_F = c.frame((79.0, 107.3), (118.0, 132.2))
SL, SW = 46.0, 8.8
SHED = [(0, 0), (SL, 0), (SL, SW), (0, SW)]
SHEET = (190, 183, 171)


def padiglione(m, d, A, z):
    """The hall: closed sheet walls over a cement foot, the glazed foyer at the north end and along the terrace."""
    g, hi, lo = 202.0, 214.95, 212.45
    S = c.sides([(0, 0), (HI, 0), (HI, L), (0, L)])
    T = c.sides([(HI, 0), (W, 0), (W, L), (HI, L)])
    def side(s, top, holes, cells, z0=199.8):
        c.wall(m, s, z0, g + 1.1, (168, 163, 154), [h for h in holes if h.bounds[1] < g + 1.1], mat=STONE)
        c.wall(m, s, g + 1.1, top, SHEET, [h.intersection(box(-1, g + 1.1, 200, 400)) for h in holes])
        for h, (cell, n) in zip(holes, cells):
            c.panes(m, A, s, h, [cell], n)
            c.bars(d, s, h, n, col=(120, 124, 126))
        x = 0.6
        while x < s.L - 0.1:                             # the ribs of the sheets
            r = box(x - 0.035, g + 1.1, x + 0.035, top)
            for h in holes:
                r = r.difference(h)
            s.panel(d, PLASTER, r, pl((166, 159, 147)), 0.01)
            x += 1.2
        s.box(d, 0, s.L, 208.9, 208.96, (156, 150, 140), 0.014, 0.0)
    gate = lambda x: (box(x - 2.3, g, x + 2.3, g + 4.4), ("portone", 1))
    door = lambda x: (box(x - 1.0, g, x + 1.0, g + 2.3), ("uscita", 1))
    win = lambda a, b, n, h=3.2: (box(a, g, b, g + h), ("foyer", n))
    for s, top, H in ((S[3], hi, [gate(14.0), door(28.0), gate(44.0), door(60.0)]), (S[0], hi, [gate(8.0), door(20.0)]),
                      (S[2], hi, [win(2.0, 26.0, 8, 3.6)]), (T[0], lo, [door(4.4)]), (T[2], lo, [win(1.0, 7.8, 3, 3.6)]),
                      (T[1], lo, [door(8.0), win(14.0, 30.0, 6), door(37.0), win(48.0, 78.0, 11)])):
        side(s, top, [h for h, _ in H], [q for _, q in H])
    s = S[1]
    c.wall(m, s, lo - 0.3, hi, SHEET, [])
    # a flat canopy over the glass of the north end
    n = S[2]
    m.prism(PLASTER, k.ccw([n.uv(0.8, 0), n.uv(27.4, 0), n.uv(27.4, 2.6), n.uv(0.8, 2.6)]), g + 3.75, g + 4.05, pl((226, 224, 218)), 4.0, bottom=True)
    # the roofs
    m.poly_flat(PLASTER, [(0, 0), (HI, 0), (HI, L), (0, L)], hi - 0.1, True, pl((222, 214, 206)), 4.0)
    m.poly_flat("mp_kit_gravel", [(HI, 0), (W, 0), (W, L), (HI, L)], lo - 0.1, True, (228, 224, 216), 3.0)
    c.coping(m, [(0, 0), (HI, 0), (HI, L), (0, L)], hi, 0.14, 0.25, 0.05, (170, 166, 158))
    c.coping(m, [(HI, 0), (W, 0), (W, L), (HI, L)], lo, 0.14, 0.25, 0.05, (170, 166, 158))
    for v in (12.0, 24.0, 38.0, 52.0, 66.0):
        m.box(METAL, HI + 0.4, HI + 3.2, v - 1.6, v + 1.6, lo - 0.1, lo + 1.7, (196, 198, 196), skip=("-z",))
    # the logo round the north-west corner, high on the wall, and the name over the foyer
    w = S[3]
    n.fill(d, A, "logo", box(n.L - 6.6, hi - 3.6, n.L - 0.3, hi - 0.4), 0.03)
    w.fill(d, A, "logo", box(0.3, hi - 3.6, 6.6, hi - 0.4), 0.03)
    k.letters3d(d, A, n, 13.6, g + 4.75, 12.0, 1.7, "nome", 0.1)
    w.fill(d, A, "nome", box(24.0, 210.2, 38.0, 212.2), 0.04, "mp_kit_cut")


def annesso(m, d, A, z):
    """The low annex: its roof falls to the east; the poster tower goes through it."""
    top = lambda u: 206.0 - 2.05 * u / SL
    g = 201.9
    for i, s in enumerate(c.sides(SHED)):
        ua, ub = s.a[0], s.b[0]
        t = lambda x: top(ua + (ub - ua) * x / s.L)
        face = Polygon([(0, 199.4), (s.L, 199.4), (s.L, t(s.L)), (0, t(0))])
        H = []
        if i == 2:                                       # towards the street
            H = [box(x - 1.9, g, x + 1.9, g + 1.75) for x in (4.0, 9.5, 15.0)] + [box(x - 1.3, g, x + 1.3, g + 2.4) for x in (24.0, 39.5)]
        elif i == 0:
            H = [box(x - 1.6, g, x + 1.6, min(g + 2.5, t(x) - 0.4)) for x in (6.0, 12.0, 24.0, 30.0)]
        for a, b, q in ((190, g + 0.5, (166, 161, 152)), (g + 0.5, 230, (206, 202, 192))):
            r = face.intersection(box(-1, a, 99, b))
            for h in H:
                r = r.difference(h)
            s.panel(m, PLASTER, r, pl(q))
        for h in H:
            s.rims(m, PLASTER, box(*h.buffer(1).bounds).difference(h), pl((196, 192, 184)), -0.2, 0, holes_only=True)
            c.panes(m, A, s, h, ["uscita" if h.bounds[2] - h.bounds[0] < 3 else "portone"], 1, o=-0.2)
    o = 0.35
    E = [(-o, -o), (SL + o, -o), (SL + o, SW + o), (-o, SW + o)]
    c.slant(m, "bld_roof_metal", [(u, v, top(u) + 0.22) for u, v in E], (236, 236, 232), 2.0)
    c.slant(m, PLASTER, [(u, v, top(u)) for u, v in E], pl((190, 188, 182)), 4.0, up=-1)
    for a, b in zip(E, E[1:] + E[:1]):
        s = Side(a, b)
        m.quad(PLASTER, [m.F.W(*a, top(a[0])), m.F.W(*b, top(b[0])), m.F.W(*b, top(b[0]) + 0.22), m.F.W(*a, top(a[0]) + 0.22)],
               s._world(m, (0, 1, 0)), [(0, 0), (s.L / 4, 0), (s.L / 4, 0.05), (0, 0.05)], pl((226, 224, 218)))
    torre(m, d, A)


TOWER = (89.4, 122.0)


def torre(m, d, A):
    q = m.F.uv(np.array([[c.BASE[0] + TOWER[0], c.BASE[1] + TOWER[1], 0.0]]))
    u, v = float(q[0][0]), float(q[1][0])
    w, t = 2.55, 1.0
    z0, z1 = 199.5, 224.2
    Q = [(u - t, v - w), (u + t, v - w), (u + t, v + w), (u - t, v + w)]
    m.prism(STONE, Q, z0, z1, (176, 166, 152), top_col=(150, 142, 132))
    for i, s in enumerate(c.sides(Q)):
        if i in (1, 3):                                  # the broad faces: slabs folded in zigzag, the poster above them
            zs = np.linspace(206.6, 215.2, 6)
            for j, (a, b) in enumerate(zip(zs[:-1], zs[1:])):
                e, f = (0.95, 0.0) if j % 2 else (0.0, 0.95)
                g = Polygon([(0.1, a + 0.06 + f), (s.L - 0.1, a + 0.06 + e), (s.L - 0.1, b - 0.04 + (0.95 - e if j < 4 else 0)), (0.1, b - 0.04 + (0.95 - f if j < 4 else 0))])
                g = g.buffer(0)
                s.plate(m, g, (190, 180, 165), 0.0, 0.16, STONE)
            s.box(m, 0.22, s.L - 0.22, 215.9, 222.6, (214, 214, 208), 0.16, 0.0, METAL)
            s.fill(d, A, "manifesto", box(0.32, 216.0, s.L - 0.32, 222.5), 0.172)
        else:
            for zz in np.arange(203.5, z1, 2.9):
                s.box(d, 0, s.L, zz - 0.03, zz + 0.03, (128, 120, 109), 0.012, 0.0, STONE)
    m.box(METAL, u - 0.25, u + 0.25, v - 1.0, v + 0.6, z1, z1 + 0.35, (170, 172, 172), skip=("-z",))


# ------------------------------------------------------------------ pictures
def logo(n=400):
    im = Image.new("RGBA", (n, n // 2), (246, 246, 244, 255))
    d = ImageDraw.Draw(im)
    for i, q in enumerate(((22, 92, 178), (60, 142, 210), (22, 92, 178))):
        d.arc([n * 0.32 + i * 26, 22 + i * 14, n * 0.68 - i * 26, n / 2 - 22 - i * 14], 40 + i * 70, 300 + i * 70, fill=q, width=15)
    return im


def manifesto(rng, w=420, h=610):
    """The festival's poster: light blue, a picture frame with a spotted cat's coat, the parody's name."""
    im = c.grain(w, h, rng, (128, 192, 214), 3, 2.0)
    d = ImageDraw.Draw(im)
    f = ck.font(INTER_BL, 44)
    d.text((w / 2, 52), "FESTIVAL", font=f, fill=(18, 70, 150), anchor="mm")
    d.text((w / 2, 100), "DEL FILMINO", font=f, fill=(18, 70, 150), anchor="mm")
    x0, y0, x1, y1 = 60, 170, w - 60, 430
    d.rectangle([x0 - 8, y0 - 8, x1 + 8, y1 + 8], fill=(248, 248, 244))
    d.rectangle([x0, y0, x1, y1], fill=(236, 190, 66))
    for _ in range(64):
        x, y, r = rng.uniform(x0 + 16, x1 - 16), rng.uniform(y0 + 16, y1 - 16), rng.uniform(7, 14)
        d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(34, 26, 22))
        d.ellipse([x - r * 0.45, y - r * 0.36, x + r * 0.45, y + r * 0.36], fill=(206, 146, 44))
    d.text((w / 2, 486), "LOCARDO", font=ck.font(INTER_BL, 58), fill=(250, 250, 248), anchor="mm")
    d.text((w / 2, 548), "agosto, Piazza Piccola", font=ck.font(INTER_B, 28), fill=(18, 70, 150), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(2024)
    A = dr.Atlas(2048)
    A.put("portone", c.portone(460, 420, (172, 170, 162), rows=6, glass=0, rng=rng))
    A.put("uscita", c.portone(200, 230, (112, 116, 118), rows=1, glass=0, rng=rng))
    A.put("foyer", c.vetro(280, 330, rng, frame=(70, 76, 80), base=(44, 54, 60), sky=46, mull=2, trans=0.28, inside=c.interno))
    A.put("logo", logo())
    A.put("nome", k.testo("PALESPO", 800, 116, (0, 0, 0, 0), (30, 84, 158), 104, INTER_BL, spacing=14))
    A.put("manifesto", manifesto(rng))
    return k.files_of(A, rng), A


materials = k.materials
BUILDINGS = [c.edificio("Padiglione", F, P, 199.0, 220.0, padiglione, cut=2.4), c.edificio("Annesso", SHED_F, SHED, 199.0, 230.0, annesso, cut=1.8)]
