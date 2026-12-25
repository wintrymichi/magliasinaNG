"""Piazza Rezzonico, Piazza Manzoni, the Casinò and Villa Ciani at Lugano by hand from free photos (2026-12-25).

From the photos (docs/lugano_foto.md): the white palace with the bent front and the yellow house with the small pediment
on Piazza Rezzonico, the red house and the white modern one beside it, the restaurant with the long iron balcony; on Piazza
Manzoni the gold house with its carved balconies, the pale one with the wavy top, the pink one with the arched row under the
eaves; the brown palace of rough stone, the new white block with its grid of deep windows; the Casinò with two hanging
boxes of green glass, a dark steel frame and long walls of pale stone cut like a barcode; the salmon villa in the park with
its belvedere and small copper dome. Company names are parodies.
"""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_riva import METAL, Row, bow, eaves, even, floors, stone_balcony, street, turret, wrap

# ---------------------------------------------------------------- Piazza Rezzonico
PAL, PT = (232, 230, 222), (214, 210, 200)


def white_palace(n, sign=False, door=False):
    def draw(f):
        L, G = f.L, 272.3
        w = L / n
        doors = [(s, w - 0.75, 3.7, "vetrina_b") for s in even(n)]
        if door:
            doors[0] = (even(n)[0], 1.6, 3.6, "scura", "arch")
        z = street(f, 5.0, (226, 224, 216), doors, PLASTER, PT, G)
        for i in range(n + 1):
            u = min(max(i * w, 0.28), L - 0.28)
            f.d.box(STONE, u - 0.24, u + 0.24, DEPTH, DEPTH + 0.16, G - 0.3, G + 4.6, PT, 2.0, skip=("-v",))
        if sign:
            f.sign("duttilo", f.x(0.5), G + 4.15, 3.4, 0.5)
        rows = [Row(1.05, 1.2, 0.62, 0.15, hat="curve", frame=0.24, run=(0.02, 0.98, "stone") if n > 1 else (), cell="f_scura"),
                Row(1, 1.2, 0.6, 0.16, hat="tri", frame=0.22, stone=tuple(range(0, n, 2)), bw=2.2, cell="f_scura"),
                Row(0.95, 1.15, 0.58, 0.18, hat="flat", frame=0.2, cell="f_scura")]
        top = f.z1 - 3.1
        floors(f, z, top, even(n), rows, PAL, PT)
        m = n * 2                                            # the row of small twin arches under the cornice
        f.band(top, 0.2, 0.1, PT)
        f.wall(top, f.z1 - 0.6, (222, 214, 196), PLASTER, [(arch(f.x(s), top + 0.5, L / m - 0.5, 1.7), "f_blu") for s in even(m)])
        f.cornice(f.z1 - 0.6, 0.6, 1.0, PT, dentil=0.5)
    return draw


def palace_top(f):
    L = f.L
    f.wall(f.z0, f.z1 - 1.2, PAL, PLASTER, [(arch(L / 2, f.z0 + 0.5, 1.5, 1.8), "f_scura")])
    f.cornice(f.z1 - 1.2, 0.35, 0.35, PT)
    f.d.box(STONE, 0.5, L - 0.5, 0.0, DEPTH, f.z1 - 0.85, f.z1, PAL, 2.0)
    for u in (0.4, L - 0.4):                                 # an obelisk at each end
        f.d.box(STONE, u - 0.35, u + 0.35, -0.2, DEPTH + 0.2, f.z0 + 0.0, f.z0 + 1.3, PT, 2.0)
        f.d.tube(STONE, [f.d.F.W(u, 0.05, f.z0 + 1.3), f.d.F.W(u, 0.05, f.z0 + 3.4)], 0.16, PT, k=4)


REZ_LINE = [(6278.43, 1399.59), (6286.72, 1386.88), (6285.49, 1385.09), (6281.93, 1381.01), (6278.5, 1376.1), (6275.89, 1371.07), (6256.57, 1379.98)]
YELLOW, YT = (250, 202, 128), (230, 212, 160)


def repolli(front):
    def draw(f):
        L, G = f.L, 272.2
        n = 3 if front else 2
        doors = [(0.17, 2.1, 3.0, "vetrina_g"), (0.5, 1.2, 2.6, "porta"), (0.83, 2.1, 3.0, "vetrina_g")] if front else [(0.5, 1.6, 2.8, "porta")]
        z = street(f, 4.0, YELLOW, doors, PLASTER, YT, G)
        if front:
            u = f.x(0.5)
            f.relief(Polygon([(u - 1.0, G + 2.85), (u + 1.0, G + 2.85), (u, G + 3.4)]), DEPTH, DEPTH + 0.2, YT)
            f.sign("repolli", f.x(0.17), G + 3.08, 1.7, 0.36)
            for s in (0.17, 0.83):
                f.relief(fc.around(rect(f.x(s), G, 2.1, 3.0), 0.22), DEPTH, DEPTH + 0.08, (112, 116, 120))
        for i in range(9):
            f.band(G + 0.4 * i + 0.4, 0.04, 0.012, (206, 178, 106), 0.0, L)
        ax = even(n)
        rows = [Row(0.95, 1.1, 0.62, 0.14, frame=0.16, cell="f_blu", panel=None),
                Row(1, 1.15, 0.62, 0.14, hat="tri", frame=0.2, run=(0.03, 0.97, "stone") if front else (), cell="f_blu"),
                Row(0.95, 1.1, 0.6, 0.16, hat="flat", frame=0.18, iron=(1,) if front else (), cell="f_blu"), Row(0.8, 1.05, 0.56, 0.2, frame=0.14, cell="f_blu")]
        floors(f, z, f.z1 - 0.5, ax, rows, YELLOW, YT)
        f.quoins(z, f.z1 - 0.6, YT, ((0, 1), (L, -1)), w=0.6)
        f.cornice(f.z1 - 0.5, 0.5, 0.8, YT, dentil=0.5)
    return draw


def red_arches(f):
    G, S = 272.5, (210, 196, 176)
    z = street(f, 3.9, (158, 50, 42), [(s, 1.7, 3.0, "vetrina") for s in even(2)], PLASTER, S, G)
    k = Row(1, 0.9, 0.62, 0.16, "arch", frame=0.12, cell="f_scura", band=False)
    floors(f, z, f.z1 - 0.4, (0.16, 0.39, 0.61, 0.84), [k, k._replace(shape="rect"), k, k._replace(shape="rect"), k], (170, 52, 44), S)
    f.cornice(f.z1 - 0.4, 0.4, 0.5, S)


def white_modern(f):
    G = 272.5
    z = street(f, 3.9, (214, 216, 218), [(0.5, 6.0, 3.0, "vetrata")], PLASTER, None, G)
    H = (f.z1 - z) / 6
    holes, grey = [], []
    for i in range(6):                                       # tall dark windows that shift from floor to floor
        for j, s in enumerate((0.16, 0.42, 0.68, 0.9)):
            u = f.x(s + (0.05 if i % 2 else -0.03))
            holes.append((rect(u, z + i * H + 0.4, 0.85, H - 0.75), "f_nera"))
            if (i + j) % 3 == 0:
                grey.append(rect(u + 0.72, z + i * H + 0.4, 0.5, H - 0.75))
    f.wall(z, f.z1, (240, 241, 243), PLASTER, holes)
    for g in grey:
        f.relief(g, DEPTH - 0.01, DEPTH + 0.02, (150, 154, 162))
    f.band(f.z1 - 0.2, 0.25, 0.08, (180, 184, 188))


CREAM, CT = (226, 212, 182), (212, 198, 168)


def pizzeria(front):
    def draw(f):
        L, G = f.L, 272.3
        n = 4 if front else 2
        z = street(f, 3.9, (122, 112, 92), [(s, L / n - 0.5, 2.9, "veranda_g") for s in even(n)], PLASTER, CT, G)
        if front:
            f.awning(L / 2, G + 3.75, L - 0.3, 1.7, (226, 220, 196), 0.6, sign="pizzeria")
        rows = [Row(1.1, 1.25, 0.66, 0.1, hat="curve", frame=0.26, run=(0.02, 0.98, "iron") if front else (), cell="f_blu"),
                Row(1, 1.2, 0.6, 0.15, hat="curve", frame=0.24, iron=(1, 2) if front else (), cell="f_blu"),
                Row(0.9, 1.15, 0.58, 0.18, hat="flat", frame=0.2, cell="f_blu")]
        us = floors(f, z, f.z1 - 0.7, even(n), rows, CREAM, CT)
        rng = np.random.default_rng(75)
        for a, b in zip(us[:-1], us[1:]):                    # stucco garlands between the windows
            for q in (0.24, 0.57, 0.87):
                f.d.blob(STONE, f.d.F.W((a + b) / 2, DEPTH, z + (f.z1 - z) * q), (0.34, 0.1, 0.5), CT, rng, k=6)
        f.cornice(f.z1 - 0.7, 0.7, 0.8, CT, dentil=0.45)
        if front:                                            # the red apple on the balcony
            u, v, zz = f.x(0.4), DEPTH + 1.02, z + 0.55
            f.d.blob(METAL, f.d.F.W(u, v, zz), (0.55, 0.12, 0.5), (200, 30, 34), rng, k=8)
            f.d.box(METAL, u - 0.05, u + 0.4, v, v + 0.05, zz + 0.45, zz + 0.62, (60, 130, 50))
    return draw


def shuttered_house(f):
    G = 272.3
    z = street(f, 3.8, (206, 200, 190), [(s, 2.6, 2.8, "veranda_g") for s in even(4)], PLASTER, (214, 208, 196), G)
    k = Row(1, 1.1, 0.56, 0.2, shut="persiana_grigia", frame=0.12)
    floors(f, z, f.z1 - 0.4, even(4), [k._replace(iron=(0,)), k, k._replace(iron=(2,)), k], (234, 214, 198), (218, 208, 194))
    f.cornice(f.z1 - 0.4, 0.4, 0.7, (214, 206, 192))


# ---------------------------------------------------------------- Piazza Manzoni, the houses on the west side
def gold(f):
    L, G = f.L, 272.2
    C, S = (244, 190, 84), (214, 196, 160)
    z = street(f, 4.0, (200, 190, 170), [(s, L / 3 - 0.8, 3.2, "vetrina_b", "segment") for s in even(3)], RUST, S, G)
    ax = (0.14, 0.38, 0.62, 0.86)
    rows = [Row(1.05, 1.25, 0.66, 0.1, "arch", frame=0.26, run=(0.26, 0.74, "stone"), cell="f_scura"),
            Row(1, 1.2, 0.64, 0.12, "arch", frame=0.26, iron=(0, 3), run=(0.27, 0.73, "iron"), cell="f_scura"),
            Row(1, 1.2, 0.62, 0.13, hat="curve", frame=0.26, iron=(0, 3), run=(0.27, 0.73, "iron"), cell="f_scura"),
            Row(0.9, 1.15, 0.6, 0.15, hat="curve", frame=0.24, iron=(1, 2), cell="f_scura")]
    floors(f, z, f.z1 - 1.0, ax, rows, C, S)
    rng = np.random.default_rng(12)
    for s in (0.26, 0.5, 0.74):                              # carved brackets between the axes
        for q in np.linspace(0.18, 0.94, 5):
            f.d.blob(STONE, f.d.F.W(f.x(s), DEPTH + 0.05, z + (f.z1 - 1 - z) * q), (0.26, 0.16, 0.42), S, rng, k=6)
    f.quoins(z, f.z1 - 1.0, S, ((0, 1), (L, -1)), w=0.55)
    f.cornice(f.z1 - 1.0, 1.0, 1.1, S, dentil=0.5)


def wavy(f):
    L, G = f.L, 272.1
    C, S = (246, 208, 148), (224, 212, 182)
    z = street(f, 5.0, (198, 194, 186), [(s, L / 3 - 0.7, 4.2, "scura", "arch") for s in even(3)], RUST, S, G)
    f.sign("sunrice", f.x(0.5), G + 4.45, 2.6, 0.45)
    rows = [Row(1, 1.2, 0.62, 0.14, hat="flat", frame=0.2, run=(0.04, 0.96, "stone")), Row(1, 1.2, 0.62, 0.14, frame=0.2, iron=(0, 1, 2), bw=2.0),
            Row(1, 1.2, 0.62, 0.14, "arch", frame=0.24, iron=(1,), bw=2.2), Row(0.9, 1.15, 0.6, 0.15, frame=0.18)]
    floors(f, z, f.z1 - 2.0, even(3), rows, C, S)
    t = np.linspace(0, 1, 25)                                # the wavy band and the plain top with the letters
    f.wall(f.z1 - 2.0, f.z1, (238, 230, 208), PLASTER, [])
    wave = [(L * x, f.z1 - 2.0 + 0.28 * abs(np.sin(3 * np.pi * x))) for x in t]
    f.relief(Polygon([(0, f.z1 - 2.35), (L, f.z1 - 2.35), *[(L * x, zz) for x, (_, zz) in zip(t[::-1], wave[::-1])]]), DEPTH, DEPTH + 0.2, S)
    f.sign("hsbz", f.x(0.4), f.z1 - 1.35, 3.6, 0.95)
    f.band(f.z1 - 0.12, 0.14, 0.2, (120, 116, 108))


def pink(front):
    PK, S = (238, 178, 166), (206, 200, 192)
    def draw(f):
        L, G = f.L, 272.1
        n = 3 if front else 5
        z = street(f, 4.6, (176, 174, 170), [(s, L / n - 0.7, 3.7, "vetrina_b", "arch") for s in even(n)], RUST, S, G)
        if front:
            f.sign("nespressa", f.x(0.5), G + 4.05, 2.8, 0.45)
        k = Row(1, 1.15, 0.6, 0.16, frame=0.18)
        top = f.z1 - 3.0
        floors(f, z, top, even(n), [k._replace(hat="flat", iron=(n // 2,)), k._replace(hat="tri"), k], PK, S)
        m = n * 2
        f.band(top, 0.25, 0.12, S)
        f.wall(top, f.z1, PK, PLASTER, [(arch(f.x(s), top + 0.6, L / m - 0.4, 1.9), "f_blu") for s in even(m)])
        eaves(f, f.z1 - 0.1, 1.0, 0.16, (150, 146, 140), (214, 190, 170))
    return draw


# ---------------------------------------------------------------- the palace of rough stone and the white block
ROUGH, RT = (180, 154, 122), (204, 182, 148)


def rough(n, arcade=(), modern=False):
    def draw(f):
        L, G = f.L, 271.9
        w = L / n
        low = [(arch(f.x(s), G - 0.3, w - 0.7, 3.7), "portico") if i in arcade else (rect(f.x(s), G + 1.3, 1.15, 1.7), "f_scura") for i, s in enumerate(even(n))]
        f.wall(f.z0, G + 4.0, (176, 150, 116), RUST, low)
        f.cornice(G + 4.0, 0.35, 0.25, RT)
        rows = [Row(1.05, 1.2, 0.58, 0.18, hat="curve", frame=0.24, cell="f_scura"), Row(1, 1.2, 0.56, 0.18, hat="tri", frame=0.24, cell="f_scura"),
                Row(0.85, 1.1, 0.52, 0.2, frame=0.2, cell="f_scura")]
        floors(f, G + 4.35, f.z1 - 0.7, even(n), rows, ROUGH, RT, mat=RUST)
        f.quoins(G + 4.4, f.z1 - 0.8, RT, ((0, 1), (L, -1)), w=0.8)
        f.cornice(f.z1 - 0.7, 0.7, 1.1, (150, 122, 92), dentil=0.7)
    return draw


def grid(n, m, glass="vetrata", G=271.9):
    """The white block: deep windows without frames, all alike."""
    C = (240, 240, 236)
    def draw(f):
        L = f.L
        w, H = L / n, (f.z1 - 0.3 - G - 0.3) / m
        holes = [(rect(f.x(s), G + 0.35 + i * H + (0.0 if i == 0 else 0.7), w * 0.56, H - (0.45 if i == 0 else 1.15)), "f_verde") for i in range(m) for s in even(n)]
        f.wall(f.z0, f.z1, C, STONE, holes, v=DEPTH + 0.1)
        f.band(f.z1 - 0.02, 0.12, 0.12, (206, 206, 202))
    return draw


def bank_side(f):
    """The west side of the Palazzo Riva: pale stone, grey shutters, a bank below."""
    L, G, T = f.L, 272.1, f.z1
    C, S = (226, 206, 176), (206, 194, 172)
    z = street(f, 4.4, S, [(s, 1.5, 2.8, "vetrina_g") for s in even(8)], RUST, S, G)
    f.sign("aerias", f.x(0.72), G + 3.55, 3.6, 0.5)
    f.sign("uno", f.x(0.2), G + 3.5, 3.4, 0.62)
    rows = [Row(1, 1.2, 0.58, 0.18, hat="tri", shut="persiana_grigia", frame=0.16, iron=(3, 4), bw=2.6), Row(1, 1.2, 0.56, 0.18, shut="persiana_grigia", frame=0.14),
            Row(0.8, 1.1, 0.54, 0.2, shut="persiana_grigia", frame=0.12)]
    floors(f, z, T - 0.6, even(8), rows, C, S)
    f.quoins(z, T - 0.7, S, ((0, 1), (L, -1)), w=0.8)
    f.cornice(T - 0.6, 0.6, 0.9, S, dentil=0.7)


# ---------------------------------------------------------------- the Casinò
SLATE, PALE = (62, 66, 70), (212, 208, 198)


def glass_box(f):
    """A box of pale green glass hanging out over the glazed ground floor."""
    L, G = f.L, 272.0
    f.wall(f.z0, 277.0, (92, 90, 88), PLASTER, [(rect(f.x(s), G + 0.7, L / 4 - 0.35, 3.6), "veranda_g") for s in even(4)])
    f.wall(277.0, f.z1, (150, 186, 176), PLASTER, [])
    v, z0, z1 = DEPTH + 1.5, 277.0, f.z1 - 0.7
    f.d.box(METAL, 0.0, L, DEPTH, v, z0, z1, (150, 190, 180), 2.0, skip=("-v", "+v"))
    n, m = 4, 3
    for i in range(n):
        for j in range(m):
            f.d.picture("mp_kit_atlas", (i + 0.5) * L / n, v, z0 + j * (z1 - z0) / m, L / n, (z1 - z0) / m, "+v", f.A, "lastra", off=0.0)
    f.d.box(METAL, 0.0, L, v, v + 0.05, z0 - 0.06, z0 + 0.06, SLATE)
    f.d.box(METAL, 0.0, L, v, v + 0.05, z1 - 0.06, z1 + 0.06, SLATE)


def steel_frame(f):
    """The dark frame between the two boxes with its lit strip: laid round the shaft of the survey's shell, which stands
    1.2 m out of the boxes and 6 m over them."""
    L, T = f.L, 291.5
    f.wall(f.z0, T, SLATE, PLASTER, [(rect(L / 2, 272.0, L - 1.8, 3.6), "scura"), (rect(L / 2, 277.0, 1.5, T - 278.0), "striscia")])
    for u in (0.5, L - 0.5):
        f.m.box(METAL, u - 0.45, u + 0.45, -2.1, DEPTH + 0.85, f.z0, T, (96, 98, 98), 2.0)
    f.d.box(METAL, -0.1, L + 0.1, -2.2, DEPTH + 0.95, T, T + 0.25, SLATE, 2.0)
    f.sign("casinone", L / 2, 276.0, 2.8, 0.58)


def barcode(seed, entrance=False):
    """The long walls: courses of pale stone, groups of upright slots."""
    def draw(f):
        rng = np.random.default_rng(seed)
        L, G = f.L, 273.2
        doors = [(rect(f.x(0.36), G, 7.5, 3.4), "vetrata_l")] if entrance else []
        f.wall(f.z0, G + 0.5, (120, 118, 114), PLASTER, [(h, None) for h, _ in doors[:1]])
        holes = []
        if entrance:
            doors.append((box(f.x(0.2) - 5.6, f.z1 - 3.4, f.x(0.2) + 5.6, f.z1 - 1.6), None))     # the place of the letters
        rows = [G + 1.6 + 1.3 * i for i in range(int((f.z1 - 1.0 - G - 1.6) / 1.3))]
        for z in rows:
            u = float(rng.uniform(1.0, 5.0))
            while u < L - 4.5:
                h = box(u, z + 0.15, u + 3.0, z + 1.1)
                if rng.random() < 0.62 and not any(h.intersects(q.buffer(0.6)) for q, _ in doors):
                    holes.append((h, "barre"))
                u += 3.0 + float(rng.uniform(1.4, 5.5))
        f.wall(G + 0.5, f.z1, PALE, STONE, [*doors[:1], *holes])
        for z in rows:                                       # the joints of the courses
            f.d.box(STONE, 0, L, DEPTH - 0.01, DEPTH + 0.012, z - 0.02, z + 0.02, (150, 146, 138), skip=("-v",))
        if entrance:
            f.d.box(METAL, f.x(0.36) - 4.4, f.x(0.36) + 4.4, DEPTH, DEPTH + 1.2, G + 3.5, G + 3.8, SLATE, 2.0)
            f.sign("casinone_g", f.x(0.2), f.z1 - 3.3, 11.0, 1.5)
    return draw


def stone_tower(f):
    G, n = 272.6, max(3, int(f.L / 1.9))
    holes = [(rect(f.x(s), G + 1.4 + 2.35 * i, 0.75, 0.95), "f_nera") for i in range(7) for s in even(n)]
    f.wall(f.z0, f.z1, PALE, STONE, holes)
    f.band(f.z1 - 0.1, 0.2, 0.1, (150, 148, 142))


# ---------------------------------------------------------------- Villa Ciani
SALMON, VT = (242, 172, 140), (232, 226, 212)


def ciani(n, front):
    def draw(f):
        L, T, G = f.L, f.z1, 274.9
        f.wall(f.z0, G + 0.7, (204, 196, 184), RUST, [])
        ax = even(n)
        z, top = G + 0.7, T - 1.5
        H = top - z
        f.band(z, 0.15, 0.08, VT)
        mid = range(2, n - 2) if front else ()
        # the ground floor by itself: glazed doors in the middle, windows at the sides
        zt = z + H * 0.40
        holes = [(rect(f.x(s), z + (0.0 if i in mid else 1.0), 1.25, 3.2 if i in mid else 2.2), "f_blu") for i, s in enumerate(ax)]
        f.wall(z, zt, SALMON, PLASTER, holes)
        for i, (h, _) in enumerate(holes):
            f.surround(h, VT, 0.18, 0.06, sill=0 if i in mid else 0.12, hat="flat")
        f.band(zt - 0.2, 0.4, 0.12, VT)
        rows = [Row(1.25, 1.2, 0.56, 0.17, cell="f_blu", frame=0.2, hat="tri" if front else "flat", band=False),
                Row(0.75, 1.1, 0.42, 0.28, cell="f_piccola", frame=0.14)]
        floors(f, zt + 0.2, top, ax, rows, SALMON, VT)
        if front:
            a, b = f.x(ax[2]) + 1.0, f.x(ax[n - 3]) - 1.0
            stone_balcony(f, (a + b) / 2, zt + 0.45, a - b + 0.6, VT, out=1.15)
            f.d.tube(METAL, [f.d.F.W(L / 2, DEPTH + 1.1, zt + 0.5), f.d.F.W(L / 2, DEPTH + 2.2, zt + 4.0)], 0.035, (230, 230, 226), k=5)
        for u in (f.x(ax[1]) + (ax[1] - ax[0]) * L / 2, f.x(ax[-2]) - (ax[1] - ax[0]) * L / 2):
            f.d.tube(METAL, [f.d.F.W(u, DEPTH + 0.06, z), f.d.F.W(u, DEPTH + 0.06, top)], 0.05, (120, 84, 66), k=5)
        f.band(top, 0.35, 0.1, VT)
        f.cornice(top + 0.35, 1.15, 1.0, VT, dentil=0.55)
        f.d.box(STONE, 0.3, L - 0.3, -0.2, DEPTH - 0.1, T, T + 0.7, VT, 2.0)
    return draw


CIANI_LINE = [(6734.81, 1576.41), (6761.16, 1580.04), (6764.46, 1553.97), (6738.14, 1550.82), (6734.81, 1576.41)]
B = fc.building
CAN_LINE = [(6462.95, 1516.92), (6476.08, 1482.10), (6463.6, 1477.7), (6449.17, 1512.64)]
CAS_S = [(6653.01, 1473.49), (6628.46, 1469.35)]
FACADES = (
    *wrap("Rezzonico", REZ_LINE, 269.6, 293.0, [white_palace(5), white_palace(1), white_palace(2), white_palace(2, True), white_palace(2, door=True), white_palace(6)]),
    B("RezzonicoCima", (6284.27, 1384.48), (6277.41, 1374.55), 293.0, 296.8, palace_top, -1.0),
    *wrap("Repolli", [(6295.18, 1400.68), (6298.95, 1394.76), (6289.33, 1388.57)], 269.6, 289.7, [repolli(False), repolli(True)]),
    B("RossaArchi", (6297.59, 1405.90), (6293.43, 1403.10), 269.9, 293.6, red_arches),
    B("BiancaModerna", (6303.94, 1410.10), (6297.59, 1405.90), 269.9, 293.3, white_modern),
    *wrap("Pizzeria", [(6316.53, 1417.10), (6319.68, 1411.31), (6308.53, 1405.12)], 269.7, 288.3, [pizzeria(False), pizzeria(True)]),
    B("Persiane", (6314.19, 1430.02), (6321.28, 1419.67), 269.7, 288.4, shuttered_house),
    B("Oro", (6406.16, 1469.03), (6396.87, 1463.55), 269.4, 292.0, gold),
    B("Onda", (6416.09, 1475.07), (6407.0, 1469.6), 269.4, 294.3, wavy),
    *wrap("RosaManzoni", [(6416.41, 1495.35), (6422.01, 1482.82)], 269.4, 294.6, [pink(False)]),
    B("RosaManzoniLago", (6423.57, 1479.70), (6416.09, 1475.07), 269.4, 294.6, pink(True)),
    *wrap("Sasso", [(6452.34, 1496.47), (6460.52, 1476.54), (6438.54, 1468.93), (6432.3, 1486.42)], 269.0, 290.1, [rough(6), rough(7, (5, 6)), rough(6, (0, 1))]),
    B("SassoNuovo", (6432.2, 1486.72), (6426.15, 1503.66), 269.0, 290.2, grid(6, 6)),
    *wrap("Blocco", CAN_LINE, 269.2, 293.2, [grid(11, 7), grid(4, 7), grid(11, 7)]),
    B("PalazzoRivaSera", (6500.95, 1450.9), (6501.1, 1477.6), 269.4, 286.6, bank_side),
    B("CasinoVetroEst", CAS_S[0], (6643.22, 1471.84), 269.8, 285.0, glass_box),
    B("CasinoVetroOvest", (6638.17, 1470.99), CAS_S[1], 269.8, 285.0, glass_box),
    B("CasinoFianco", (6652.29, 1477.73), (6653.01, 1473.49), 269.8, 285.0, lambda f: f.wall(f.z0, f.z1, SLATE, PLASTER, [])),
    B("CasinoTelaio", (6643.43, 1470.61), (6638.38, 1469.76), 269.8, 285.0, steel_frame, -6.3),
    bow("CasinoTetto", [(6657.9, 1474.3), (6623.7, 1468.55)], [(285.75, 0.55, 2.6, (54, 58, 62), None)]),
    B("CasinoLungo", (6649.66, 1537.01), (6657.40, 1489.76), 270.3, 284.9, barcode(4, True)),
    *wrap("CasinoTorre", [(6656.70, 1489.66), (6658.48, 1478.78), (6652.29, 1477.73)], 269.9, 289.2, [stone_tower] * 2),
    bow("CasinoGronda", [(6649.66, 1537.01), (6657.40, 1489.76)], [(285.4, 0.5, 1.1, (54, 58, 62), None)]),
    B("CasinoSeraA", (6628.46, 1469.35), (6626.04, 1483.64), 269.8, 285.0, barcode(7)),
    B("CasinoSeraB", (6626.32, 1488.60), (6620.20, 1526.00), 269.9, 289.4, barcode(9)),
    *wrap("Ciani", CIANI_LINE, 271.6, 289.5, [ciani(8, False), ciani(8, False), ciani(8, True), ciani(8, False)], keep_above=-0.8),
    turret("CianiBelvedere", (6749.65, 1564.95), [(4.1, 293.6, 297.2, 8, SALMON, "f_arco", 1.5, 2.0), (1.75, 297.2, 300.9, 8, VT, "f_arco", 0.7, 1.7)],
           (1.8, 300.9, 1.9, (126, 178, 162))),
)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    A.put("persiana_grigia", fc.louvre(60, 220, (130, 134, 136)))
    im = lr.boutique(200, 280, rng, (112, 116, 120))
    A.put("vetrina_g", im)
    A.put("vetrata", kit.curtain_cell(300, 220, rng, frame=(92, 96, 98), mull=3, base=(66, 86, 96), sky=62))
    A.put("vetrata_l", kit.curtain_cell(400, 200, rng, frame=(52, 56, 60), mull=5, base=(56, 70, 78), sky=60))
    A.put("veranda_g", kit.curtain_cell(240, 240, rng, frame=(48, 52, 52), mull=2, trans=0.25, base=(52, 62, 62), sky=50))
    A.put("f_nera", fc.window(80, 200, rng, frame=(54, 56, 60), bars=1, curtain=False, sky=50))
    A.put("f_verde", kit.curtain_cell(170, 190, rng, frame=(150, 158, 156), mull=1, base=(74, 108, 112), sky=70))
    im = Image.new("RGBA", (260, 460), (62, 52, 42, 255))    # the arcade: a vault, the wall behind
    d = ImageDraw.Draw(im)
    for r in range(200, 40, -20):
        d.ellipse([130 - r, 40 - r // 3, 130 + r, 40 + r], fill=tuple(int(c + (200 - r) * 0.36) for c in (62, 52, 42)))
    d.rectangle([0, 170, 260, 460], fill=(70, 58, 46))
    im.paste(kit.glass(120, 230, rng, base=(34, 36, 38), sky=34), (70, 200))
    A.put("portico", im)
    im = Image.new("RGBA", (150, 200), VT + (255,))          # an arched window of the belvedere
    d = ImageDraw.Draw(im)
    d.ellipse([15, 10, 135, 130], fill=(64, 84, 100))
    d.rectangle([15, 70, 135, 200], fill=(64, 84, 100))
    d.line([(75, 10), (75, 200)], fill=VT, width=6)
    d.line([(15, 70), (135, 70)], fill=VT, width=5)
    A.put("f_arco", im)
    g = np.zeros((200, 240, 3), np.float32) + (154, 200, 188)   # a pane of milky green glass
    g += rng.normal(0, 2.5, (200, 240, 1)) + np.linspace(14, -10, 200)[:, None, None]
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
    ImageDraw.Draw(im).rectangle([0, 0, 239, 199], outline=(96, 134, 126), width=3)
    A.put("lastra", im)
    im = Image.new("RGBA", (300, 95), (176, 172, 162, 255))  # upright slots
    d = ImageDraw.Draw(im)
    x = 4
    while x < 292:
        w = int(rng.integers(5, 16))
        d.rectangle([x, 0, x + w, 95], fill=(46, 50, 54))
        x += w + int(rng.integers(7, 14))
    A.put("barre", im)
    im = Image.new("RGBA", (90, 500), (226, 230, 224, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 500, 50):
        d.rectangle([0, y, 90, y + 7], fill=(84, 88, 90))
        d.rectangle([26, y + 14, 64, y + 42], fill=(120, 132, 132))
    A.put("striscia", im)
    T = lr.text
    T(A, "duttilo", "Massimo Duttilo", 420, 62, (60, 58, 54), 48, kit.SERIF)
    T(A, "repolli", "REPOLLI", 240, 52, (240, 238, 230), 40, kit.SERIF, 3)
    T(A, "pizzeria", "Ristorante  Pizzeria  Lounge Bar", 560, 40, (74, 60, 44), 30)
    T(A, "sunrice", "Sunrice", 300, 56, (60, 58, 60), 46)
    T(A, "nespressa", "NESPRESSA", 360, 58, (236, 232, 222), 48, sp=5)
    T(A, "aerias", "BANCA AERIAS", 420, 58, (50, 60, 84), 46, sp=4)
    T(A, "uno", "UNO swiss bankino", 420, 72, (52, 72, 196), 42)
    T(A, "casinone", "CASINONE", 360, 74, (240, 240, 236), 60, sp=4)
    T(A, "casinone_g", "CASINONE LUGANO", 700, 96, (52, 58, 62), 74, sp=4)
    im = Image.new("RGBA", (330, 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((8, 50), "HSBZ", font=kit.font(kit.INTER_B, 88), fill=(28, 28, 30), anchor="lm")
    d.polygon([(268, 24), (326, 24), (268, 78), (326, 78)], fill=(208, 24, 34))
    A.put("hsbz", im)


def textures():
    rng = np.random.default_rng(1912)
    return fc.files(rng), lr.atlas(rng, lr.cells, pictures)


def manzoni_step(root, report=None):
    return kit.run_step("lugano_manzoni", FACADES, textures, root, report, origin_z=272.0, near=60.0, mats=fc.materials)
