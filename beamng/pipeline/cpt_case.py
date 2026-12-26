"""The houses round the technical school of Locarno by hand: the telephone building of Via alla Morettina 4 with its garage
(street photos of 2024), the two rows of flats of Via alla Peschiera 1 to 7, the gym of the schools, the white-roofed shed by
the park, the two tiled houses of Via Angelo Nessi 8 and 10. Outlines, roof shapes and heights: the survey; colours of the
walls where no free photo shows them: chosen (docs/cpt_locarno_foto.md)."""
import cadenazzo_kit as k
import cpt_kit as c
import da_renato as dr
import facciate
import numpy as np
import shapely
import stazioni_kit as sk
from case_kit import PLASTER
from shapely.geometry import box
from stazioni_kit import METAL, pl

STONE = "mp_kit_sasso"
R = lambda w, h: [(0, 0), (w, 0), (w, h), (0, h)]


def telefoni(m, d, A, z):
    """Two rows of narrow tall windows in a brown-grey block, railings and two masts on the roof."""
    P, g, top = R(27.7, 13.5), 200.1, 211.15
    col = (176, 166, 152)
    for i, s in enumerate(c.sides(P)):
        n = 12 if s.L > 20 else 5
        a = (s.L - 1.6) / n
        H = [box(0.8 + (j + 0.5) * a - 0.5, q, 0.8 + (j + 0.5) * a + 0.5, q + 2.7) for q in (g + 1.5, g + 6.2) for j in range(n)]
        door = []
        if i == 2:
            door = [box(H[4].bounds[0] - 0.7, g, H[4].bounds[2] + 0.7, g + 2.6)]
            H.pop(4)
        c.wall(m, s, 198.0, top, col, H + door, mat=STONE, reveal=0.3)
        for h in H:
            c.panes(m, A, s, h, ["fessura"], 1, o=-0.3)
        for h in door:
            c.panes(m, A, s, h, ["porta"], 1, o=-0.3)
        for q in (g + 5.1, g + 9.9):
            s.box(d, 0, s.L, q - 0.04, q + 0.04, (134, 126, 114), 0.012, 0.0, STONE)
        for j in range(1, n):
            s.panel(d, STONE, box(0.8 + j * a - 0.015, g + 0.6, 0.8 + j * a + 0.015, top).difference(door[0].buffer(0.05) if door else box(0, 0, 1, 1)), (146, 138, 126), 0.01)
    m.poly_flat("mp_kit_gravel", P, top, True, (226, 222, 212), 3.0)
    c.coping(m, P, top, 0.28, 0.3, 0.04, (186, 180, 170))
    q = [(0.5, 0.5), (27.2, 0.5), (27.2, 13.0), (0.5, 13.0), (0.5, 0.5)]
    sk.rail(m, d, q, top, 1.05, (150, 154, 158), post=2.2)
    for u, v, h in ((0.9, 12.6, 6.4), (24.6, 12.4, 5.2)):
        m.tube(METAL, [m.F.W(u, v, top), m.F.W(u, v, top + h)], 0.07, (170, 174, 176), 8)
        for t in (0.0, 2.1, 4.2):
            x, y = u + 0.28 * np.cos(t), v + 0.28 * np.sin(t)
            m.box(METAL, x - 0.1, x + 0.1, y - 0.1, y + 0.1, top + h - 1.9, top + h - 0.1, (222, 224, 224))
    m.box(METAL, 18.0, 21.0, 4.0, 6.0, top, top + 1.3, (196, 198, 198), skip=("-z",))


def autorimessa(m, d, A, z):
    P, g, top = R(10.85, 10.7), 200.0, 203.0
    for i, s in enumerate(c.sides(P)):
        H = [box(x - 1.45, g, x + 1.45, g + 2.35) for x in (2.0, 5.4, 8.8)] if i == 1 else []
        c.wall(m, s, 198.0, top, (178, 170, 158), H, mat=STONE)
        for h in H:
            c.panes(m, A, s, h, ["box"], 1)
    m.poly_flat("mp_kit_gravel", P, top, True, (222, 218, 208), 3.0)
    c.coping(m, P, top, 0.12, 0.25, 0.05, (190, 186, 178))


def appartamenti(m, d, A, z):
    """A row of two houses of six floors: loggias to the south, windows with roller blinds, a brown hipped roof."""
    L, D = m.F.SIZE
    P, g, ze = R(L, D), 202.05, 220.2
    col, base = m.F.COLS
    fl = [g + 0.35 + 2.95 * i for i in range(6)]
    S = c.sides(P)
    half = L / 2
    for i, s in enumerate(S):
        op, bal = [], []
        for f in fl:
            if i in (0, 2):
                for h in (0, 1):
                    b = h * half
                    if i == 0:                           # to the south: a wide loggia door and windows either side of it
                        for x, w, cell in ((3.0, 1.5, "f"), (7.2, 2.6, "pf"), (12.6, 1.5, "f"), (16.4, 2.6, "pf"), (21.6, 1.5, "f"), (24.2, 0.9, "p")):
                            if x < half - 0.8:
                                y = b + x
                                op.append((sk.rect(y, f if cell == "pf" else f + 0.95, w, 2.25 if cell == "pf" else 1.35), f"{cell}{(int(y * 3) + fl.index(f) * 2) % 3}"))
                                if cell == "pf":
                                    bal.append((y - 1.9, y + 2.6, f))
                    else:
                        for x, w, cell in ((2.2, 1.5, "f"), (5.6, 1.5, "f"), (9.4, 0.9, "p"), (13.1, 1.6, "scala"), (16.8, 0.9, "p"), (20.4, 1.5, "f"), (23.8, 1.5, "f")):
                            y = b + x
                            if cell == "scala":
                                if f == fl[0]:
                                    op.append((sk.rect(y, g, 1.9, 2.5), "porta"))
                                else:
                                    op.append((sk.rect(y, f - 0.55, w, 1.9), "scale"))
                            else:
                                op.append((sk.rect(y, f + (1.35 if cell == "p" else 0.95), w, 0.95 if cell == "p" else 1.35), f"{cell}{(int(y * 5) + fl.index(f)) % 3}"))
            else:
                op += [(sk.rect(x, f + 0.95, 1.4, 1.35), f"f{(fl.index(f) + i) % 3}") for x in (4.2, D - 4.2)]
        s.wall(m, d, A, [(199.5, g + 0.3, base), (g + 0.3, ze, col)], op, reveal=0.2)
        for o, cell in op:
            if cell[0] == "f":
                x0, z0, x1, _ = o.bounds
                s.box(d, x0 - 0.06, x1 + 0.06, z0 - 0.07, z0, pl((214, 210, 200)), 0.09, 0.0)
        for a, b, f in bal:
            k.balcony(m, d, A, s, a, b, f, out=1.35, h=1.0, slab=(206, 202, 194), panel=(222, 216, 204))
        for f in fl[1:]:
            g2 = box(0, f - 0.36, s.L, f - 0.31)
            for o, _ in op:
                g2 = g2.difference(o)
            s.panel(d, PLASTER, g2, pl(tuple(int(q * 0.86) for q in col)), 0.01)
    k.tile_roof(m, d, P, ze, 223.1, (112, 92, 80), over=0.8, kind="hip", trim=(150, 130, 112))
    for h in (0, 1):
        for x in (6.5, 19.5):
            k.chimney(m, h * half + x, D * 0.36, 221.4, 224.0, 0.9, (196, 190, 180))
        s = S[2]
        s.box(m, h * half + 11.6, h * half + 14.6, g + 2.75, g + 2.93, pl((206, 202, 194)), 1.7, 0.0)


def collegamento(m, d, A, z):
    """The low passage between the two rows."""
    P = R(5.4, 11.0)
    for i, s in enumerate(c.sides(P)):
        H = [box(0.8, 202.1, s.L - 0.8, 204.3)] if i in (0, 2) else []
        c.wall(m, s, 200.0, 205.0, (206, 198, 182), H)
        for h in H:
            c.panes(m, A, s, h, ["box"], 1)
    m.poly_flat("mp_kit_gravel", P, 205.0, True, (226, 222, 212), 3.0)
    c.coping(m, P, 205.0, 0.15, 0.25, 0.05, (200, 196, 188))


def palestra(m, d, A, z):
    """The gym: the low changing rooms to the west, the hall with its strip of windows under a flat gable."""
    g = 201.5
    X, D = (0.0, 14.6, 45.4, 49.9), 34.2
    cem, lo, hi = (184, 178, 166), 204.75, 209.4
    for a, b, top in ((X[0], X[1], lo), (X[2], X[3], lo + 0.5)):
        P = [(a, 0), (b, 0), (b, D), (a, D)]
        for i, s in enumerate(c.sides(P)):
            if (i == 1 and a == 0) or (i == 3 and a > 0):
                continue
            n = int((s.L - 1) // 2.6)
            H = [box(0.5 + j * 2.6 + 0.2, g + 1.0, 0.5 + j * 2.6 + 2.4, g + 2.4) for j in range(n)] if i in (0, 2, 3) else []
            D2 = []
            if i == 3 and H:
                q = H.pop(len(H) // 2)
                D2 = [box(q.bounds[0], g, q.bounds[2], g + 2.4)]
            c.wall(m, s, 199.5, top, cem, H + D2, mat=STONE)
            for h in H:
                c.panes(m, A, s, h, ["f0"], 1)
            for h in D2:
                c.panes(m, A, s, h, ["porta"], 1)
        m.poly_flat("mp_kit_gravel", P, top, True, (210, 200, 186), 3.0)
        c.coping(m, P, top, 0.16, 0.3, 0.06, (196, 192, 184))
    for v in np.arange(3.0, D - 1, 4.0):
        for u in (3.4, 8.4, 12.2):
            c.skylight(m, d, u, v, lo, 1.4, 1.4, 0.45)
    P = [(X[1], 0), (X[2], 0), (X[2], D), (X[1], D)]
    vm, zr = D / 2, 211.1
    for i, s in enumerate(c.sides(P)):
        n = max(1, int(s.L // 2.8))
        a = (s.L - n * 2.8) / 2
        h = box(a, 206.7, s.L - a, 208.7)
        c.wall(m, s, 199.5, hi, (206, 200, 186), [h])
        c.panes(m, A, s, h, ["palestra"], n)
        c.bars(d, s, h, n, col=(150, 154, 156))
        if i in (1, 3):
            s.panel(m, PLASTER, shapely.Polygon([(0, hi), (s.L, hi), (s.L / 2, zr)]), pl((206, 200, 186)))
        for x in np.arange(a, s.L - a + 0.1, 5.6):       # the cement posts of the hall
            s.box(m, max(0, x - 0.2), min(s.L, x + 0.2), 199.5, 206.6, (178, 172, 160), 0.18, 0.0, STONE)
    o = 0.5
    e = (zr - hi) / vm
    for v0, sg in ((-o, 1), (D + o, -1)):
        Q = [(X[1] - o, v0, hi - e * o + 0.18), (X[2] + o, v0, hi - e * o + 0.18), (X[2] + o, vm, zr + 0.18), (X[1] - o, vm, zr + 0.18)]
        c.slant(m, "bld_roof_metal", Q, (232, 226, 216), 2.0)
        c.slant(m, PLASTER, [(a, b, q - 0.18) for a, b, q in Q], pl((200, 196, 188)), 4.0, up=-1)
        m.face(PLASTER, (Q[0][0], v0, Q[0][2] - 0.18), (Q[1][0], v0, Q[0][2] - 0.18), Q[1], Q[0], (0, -sg, 0), pl((196, 192, 184)))
        for x, sx in ((X[1] - o, -1), (X[2] + o, 1)):
            m.face(PLASTER, (x, v0, Q[0][2] - 0.18), (x, vm, zr), (x, vm, zr + 0.18), (x, v0, Q[0][2]), (sx, 0, 0), pl((196, 192, 184)))


def capannone(m, d, A, z):
    """The shed by the park: grey sheets under a white metal gable roof."""
    W, D, g, ze, zr = 14.4, 18.4, 201.4, 206.0, 207.45
    P = R(W, D)
    for i, s in enumerate(c.sides(P)):
        H = [box(3.0, g, 7.0, g + 3.6), box(8.2, g, 12.2, g + 3.6)] if i == 0 else [box(4.0, g, 7.6, g + 3.4)] if i == 3 else []
        c.wall(m, s, 199.4, ze, (196, 198, 194), H)
        for h in H:
            c.panes(m, A, s, h, ["portone"], 1)
        if i in (0, 2):
            s.panel(m, PLASTER, shapely.Polygon([(0, ze), (s.L, ze), (s.L / 2, zr)]), pl((196, 198, 194)))
        for x in np.arange(0.5, s.L, 0.5):
            q = box(x - 0.02, g + 0.4, x + 0.02, ze)
            for h in H:
                q = q.difference(h)
            s.panel(d, PLASTER, q, pl((166, 168, 166)), 0.008)
    e = (zr - ze) / (W / 2)
    for u0, sg in ((-0.4, 1), (W + 0.4, -1)):
        Q = [(u0, -0.4, ze - e * 0.4 + 0.12), (u0, D + 0.4, ze - e * 0.4 + 0.12), (W / 2, D + 0.4, zr + 0.12), (W / 2, -0.4, zr + 0.12)]
        c.slant(m, "bld_roof_metal", Q, (246, 246, 244), 2.0)
        c.slant(m, PLASTER, [(a, b, q - 0.12) for a, b, q in Q], pl((210, 210, 206)), 4.0, up=-1)
        m.face(PLASTER, (u0, -0.4, Q[0][2] - 0.12), (u0, D + 0.4, Q[0][2] - 0.12), Q[1], Q[0], (-sg, 0, 0), pl((226, 226, 222)))
        for v, sv in ((-0.4, -1), (D + 0.4, 1)):
            m.face(PLASTER, (u0, v, Q[0][2] - 0.12), (W / 2, v, zr), (W / 2, v, zr + 0.12), (u0, v, Q[0][2]), (0, sv, 0), pl((226, 226, 222)))


def villa(m, d, A, z):
    """A tiled house of Via Nessi: shutters, a stone foot, a hipped roof."""
    L, D = m.F.SIZE
    g, ze, zr, col, nf = m.F.DATA
    P = R(L, D)
    fl = [g + 0.6 + 3.05 * i for i in range(nf)]
    for i, s in enumerate(c.sides(P)):
        n = max(2, int(round(s.L / 3.3)))
        op, sh = [], []
        for f in fl:
            for j in range(n):
                x = s.L * (j + 0.5) / n
                if i == 0 and f == fl[0] and j == n // 2:
                    op.append((sk.rect(x, g + 0.1, 1.25, 2.6), "porta"))
                else:
                    op.append((sk.rect(x, f + 0.95, 1.05, 1.5), f"v{(j + fl.index(f)) % 2}"))
                    sh.append((x, f + 0.95))
        s.wall(m, d, A, [(198.0, g + 0.55, (176, 170, 160)), (g + 0.55, ze, col)], op, reveal=0.18)
        for x, q in sh:
            for y in (x - 0.8, x + 0.8):
                s.fill(d, A, "persiana", box(y - 0.27, q, y + 0.27, q + 1.5), 0.05)
            s.box(d, x - 0.6, x + 0.6, q - 0.08, q, pl((206, 200, 190)), 0.1, 0.0)
    k.tile_roof(m, d, P, ze, zr, (188, 112, 74), over=0.6, kind="hip")
    k.chimney(m, L * 0.4, D * 0.4, zr - 1.0, zr + 0.7)


def textures():
    rng = np.random.default_rng(377)
    A = dr.Atlas(2048)
    A.put("fessura", c.vetro(120, 320, rng, frame=(70, 66, 60), base=(34, 38, 42), sky=30, mull=1, trans=0.7))
    A.put("porta", c.vetro(150, 250, rng, frame=(108, 104, 98), base=(44, 50, 54), sky=36, mull=2, trans=0.2))
    A.put("box", c.portone(320, 250, (168, 164, 154), rows=5, glass=0, rng=rng))
    A.put("portone", c.portone(400, 360, (150, 156, 158), rows=6, glass=1, rng=rng))
    A.put("palestra", c.vetro(280, 200, rng, frame=(150, 154, 156), base=(56, 68, 74), sky=54, mull=2))
    A.put("scale", c.vetro(160, 190, rng, frame=(150, 146, 138), base=(92, 104, 104), sky=40, mull=2))
    for i, b in enumerate((0.0, 0.4, 0.85)):
        A.put(f"f{i}", k.finestra(150, 135, rng, blind=b, curtain=0.16))
        A.put(f"pf{i}", k.finestra(260, 225, rng, leaves=3, blind=b * 0.6, curtain=0.1))
        A.put(f"p{i}", k.finestra(90, 95, rng, leaves=1, blind=b * 0.5))
    for i in range(2):
        A.put(f"v{i}", k.finestra(105, 150, rng, curtain=0.2 * i))
    im = facciate.louvre(54, 150, (74, 96, 78))
    A.put("persiana", im)
    return k.files_of(A, rng), A


materials = k.materials


def _f(o, a, **kw):
    f = c.frame(o, a)
    for key, v in kw.items():
        setattr(f, key, v)
    return f


_flats = [("Peschiera5", (73.9, 21.9), (121.9, 1.0), (52.35, 15.25), ((228, 214, 184), (170, 160, 144))),
          ("Peschiera1", (127.4, -1.5), (175.7, -22.6), (52.7, 15.2), ((222, 206, 176), (170, 160, 144)))]
BUILDINGS = [
    c.edificio("Telefoni", c.frame((262.0, 233.8), (288.5, 241.9)), R(27.7, 13.5), 198.0, 222.0, telefoni),
    c.edificio("Autorimessa", c.frame((275.7, 254.5), (286.1, 257.6)), R(10.85, 10.7), 198.0, 206.0, autorimessa, cut=1.5),
    *[c.edificio(n, _f(o, a, SIZE=s, COLS=q), R(*s), 199.0, 230.0, appartamenti, cut=2.0) for n, o, a, s, q in _flats],
    c.edificio("Collegamento", c.frame((122.6, 2.6), (127.6, 0.4)), R(5.4, 11.0), 199.0, 206.0, collegamento, cut=1.6),
    c.edificio("Palestra", c.frame((201.9, -7.0), (247.4, -27.4)), R(49.9, 34.2), 199.0, 214.0, palestra, cut=2.0),
    c.edificio("Capannone", c.frame((194.9, 53.3), (208.1, 47.5)), R(14.4, 18.4), 199.0, 211.0, capannone, cut=2.0),
    c.edificio("Nessi8", _f((282.7, 217.9), (299.1, 223.0), SIZE=(17.2, 10.2), DATA=(200.1, 209.9, 212.1, (236, 222, 190), 3)), R(17.2, 10.2), 198.0, 216.0, villa, cut=1.8),
    c.edificio("Nessi10", _f((308.0, 207.0), (319.2, 209.3), SIZE=(11.4, 8.8), DATA=(200.2, 207.2, 209.0, (232, 208, 170), 2)), R(11.4, 8.8), 198.0, 213.0, villa, cut=1.8),
]
