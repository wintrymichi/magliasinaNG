"""The houses round the bus terminal of Lugano by hand from free photos (2026-12-25), and the two green spots beside it.

From the photos (docs/lugano_foto.md): Botta's block of red brick with its prow over the corner entrance and deep recesses
behind black steel blades; the office block of glass and concrete columns opposite; the pale concrete honeycomb of
Corso Pestalozzi 9; the pink hotel behind its garden wall and chestnuts; the cream house with blue-grey shutters over the
restaurant and the salmon one with the pharmacy; the orange house with carved stone round every window and its yellow
neighbour; the palace of rough stone with red-brown shutters; the brown bands of the bank on the south side of the car
park. Company names are parodies.
"""
import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Polygon
import bng
import case_kit as kit
import facciate as fc
import lugano_riva as lr
from config import LEVEL_NAME
from facciate import DEPTH, PLASTER, RUST, STONE, arch, rect
from lugano_lago import plant
from lugano_riva import METAL, Extra, Row, eaves, even, floors, stone_balcony, street, wrap

BRICK, ROUGH = "mp_kit_mattone", "mp_kit_rustico"
ATLAS = "mp_kit_atlas"
B = fc.building


# ---------------------------------------------------------------- the block of red brick
RED, COPPER, BLACK = (204, 118, 88), (150, 190, 168), (38, 38, 40)
RANSILA = [(6379.4, 1729.6), (6348.3, 1737.7), (6351.8, 1751.3), (6369.3, 1747.2), (6371.7, 1757.1), (6377.8, 1755.7), (6385.1, 1754.0)]


class Ransila:
    """Both street sides start at the corner: a brick tower, its foot cut away over the entrance; a recess behind steel
    blades that grows wider from floor to floor downwards; a brick wall with square windows."""
    F = kit.Frame(RANSILA[0], RANSILA[1])                    # u along the Corso from the corner, v out to the street
    ZLO, ZHI = 272.5, 304.0
    G, T = 274.75, 297.9
    TOWER, NOTCH, DEEP, FLOORS = 8.2, 4.4, 2.8, 6

    def outline(self):
        u, v = self.F.uv(np.asarray(RANSILA, float))
        body = Polygon(np.c_[u, v])
        street = shapely.LineString([(u[1], v[1]), (u[0], v[0]), (u[-1], v[-1])]).buffer(1.2, cap_style="flat", join_style="mitre")
        return body.buffer(-0.12).union(street)              # the walls towards the neighbours stay

    def build(self, A, g):
        P = np.asarray(RANSILA, float)
        for end, right, narrow, wide in ((P[1], False, 12.2, 20.5), (P[-1], True, 11.0, 17.5)):
            t = (end - P[0]) / np.hypot(*(end - P[0]))
            n = np.array([t[1], -t[0]]) if right else np.array([-t[1], t[0]])
            F = kit.Frame(tuple(P[0] - n * DEPTH), tuple(P[0] - n * DEPTH + t), right=right)
            m, d = kit.Mesh(F), kit.Mesh(F)
            self.side(fc.Front(m, d, A, float(np.hypot(*(end - P[0]))), self.G - 2, self.T), narrow, wide)
            for src, dst in ((m, self.m), (d, self.d)):
                for mat, L in src.parts.items():
                    D = dst.parts.setdefault(mat, ([], [], [], []))
                    for k in range(4):
                        D[k].extend(L[k])
        self.entrance(A)
        self.top(A)

    def levels(self):
        return [self.G - 2.0, *[self.G + 4.6 + i * (self.T - self.G - 4.6) / (self.FLOORS - 1) for i in range(self.FLOORS)]]

    def side(self, f, narrow, wide):
        m, d, L, V, z = f.m, f.d, f.L, DEPTH, self.levels()
        tw, nt, back = self.TOWER, self.NOTCH, DEPTH - self.DEEP
        f.wall(z[1] - 0.1, self.T, RED, BRICK, u0=0.0, u1=nt, v=V)
        f.wall(z[0], self.T, RED, BRICK, u0=nt, u1=tw, v=V)
        for k in range(1, 4):                                # the stepped jambs of the entrance
            d.box(BRICK, nt - 0.16 * k, nt - 0.16 * (k - 1), V - 0.16 * k - 0.5, V - 0.16 * k, z[0], z[1] - 0.1, RED, 2.0)
        m.face(BRICK, (tw, back, z[0]), (tw, V, z[0]), (tw, V, self.T), (tw, back, self.T), (1, 0, 0), RED, 2.0)
        edge = [wide - (wide - narrow) * i / (self.FLOORS - 1) for i in range(self.FLOORS)]
        for i in range(self.FLOORS):
            a, b, e = z[i], z[i + 1], edge[i]
            n = max(1, int((L - e) / 4.0))
            holes = [(rect(e + (L - e) * (k + 0.5) / n, a + 1.0, 1.9, 1.75), "r_finestra") for k in range(n)] if i else \
                [(rect(e + (L - e) * 0.5, self.G + 0.2, min(L - e - 1.0, 6.0), 3.2), "vetrina_b")]
            f.wall(a, b, RED, BRICK, holes, u0=e, u1=L, v=V)
            m.face(BRICK, (e, V, a), (e, back, a), (e, back, b), (e, V, b), (-1, 0, 0), RED, 2.0)
            if i + 1 < self.FLOORS:                          # what the next floor stands out over this one
                q = edge[i + 1]
                m.face(BRICK, (q, V, b), (e, V, b), (e, back, b), (q, back, b), (0, 0, -1), RED, 2.0)
            nb = max(1, round((e - tw) / 2.9))
            for k in range(nb):                              # the glass at the back of the recess
                u = tw + (e - tw) * (k + 0.5) / nb
                d.picture(ATLAS, u, back, a if i else self.G - 0.1, (e - tw) / nb, b - (a if i else self.G - 0.1), "+v", f.A, "r_vetrata" if i else "r_righe", off=0.02)
            m.face(METAL, (tw, back, a), (e, back, a), (e, back, b), (tw, back, b), (0, 1, 0), BLACK)
            if i:                                            # the steel: a floor edge, three blades, posts
                m.box(METAL, tw, e, back, V - 0.35, a - 0.2, a + 0.2, BLACK)
                for h in (0.28, 0.52, 0.76):
                    d.box(METAL, tw, e, V - 0.62, V - 0.38, a + (b - a) * h, a + (b - a) * h + 0.09, BLACK)
                for u in np.linspace(tw + 0.06, e - 0.06, nb + 1):
                    d.box(METAL, u - 0.06, u + 0.06, V - 0.5, V - 0.38, a, b, BLACK)
        d.box(METAL, -0.06 if L > 30 else 0.0, L, V - 0.35, V + 0.06, self.T, self.T + 0.14, COPPER)
        for k in range(int(L / 1.7)):                        # the row of skylights along the edge of the roof
            d.box(METAL, 1.0 + k * 1.7, 2.5 + k * 1.7, V - 2.9, V - 0.6, self.T, self.T + 0.22, (228, 230, 230), skip=("-z",))
        f.sign("ranzilla", nt / 2 + 0.2, z[1] + 0.15, 3.4, 0.6, V)

    def entrance(self, A):
        """The hall under the prow: a soffit, black and white stripes at the back."""
        m, d, n, z0, z1 = self.m, self.d, self.NOTCH, self.G - 2.0, self.levels()[1] - 0.1
        e = np.array(self.F.uv(np.asarray(RANSILA[-1], float)[None])).ravel() / 25.05        # the other street in this frame
        p = lambda a, b: (a + b * e[0], b * e[1])
        q = [p(0, 0), p(n, 0), p(n, n), p(0, n)]
        m.face(BRICK, *[(*x, z1) for x in q], (0, 0, -1), RED, 2.0)
        cell = A.uv("r_righe")
        for (a, b), nf in (((p(n, 0), p(n, n)), (-1, 0, 0)), ((p(n, n), p(0, n)), (0, 1, 0))):
            m.face(METAL, (*a, z0), (*b, z0), (*b, z1), (*a, z1), nf, BLACK)
            k = lambda x: (x[0] + nf[0] * 0.03, x[1] + nf[1] * 0.03)
            d.face(ATLAS, (*k(a), self.G - 0.05), (*k(b), self.G - 0.05), (*k(b), z1), (*k(a), z1), nf, (255, 255, 255), uvs=cell)

    def top(self, A):
        u, v = self.F.uv(np.asarray(RANSILA, float))
        self.m.poly_flat(METAL, list(zip(u, v)), self.T + 0.02, True, (112, 88, 68))
        hexa = np.array([(6373.0, 1746.1), (6379.0, 1744.8), (6377.8, 1738.8), (6371.9, 1735.3), (6365.5, 1737.0), (6366.9, 1742.8)])
        u, v = self.F.uv(hexa)
        self.m.ring(METAL, list(zip(u, v)), self.T, self.T + 0.7, COPPER)
        c = hexa.mean(0)
        for a, b in zip(hexa, np.roll(hexa, -1, 0)):
            self.m.wtri(METAL, [(*a, self.T + 0.7), (*b, self.T + 0.7), (*c, self.T + 1.9)], COPPER, [(0, 0), (1, 0), (0.5, 1)])


# ---------------------------------------------------------------- the glass block and the concrete honeycomb
CONC, PALE = (150, 146, 138), (226, 214, 190)


def glass_corso(f):
    L, G, T = f.L, 274.5, f.z1
    f.wall(f.z0, G + 3.9, (74, 72, 70), PLASTER, [(rect(f.x(s), G, 4.6, 3.2), "vetrina_u") for s in even(6)])
    f.wall(G + 3.9, T, (70, 78, 86), PLASTER, [(rect(f.x(s), G + 4.7, L / 7 - 0.12, T - G - 5.0), "facciata") for s in even(7)])
    f.band(G + 3.9, 0.7, 0.35, PALE)
    f.band(T - 0.3, 0.45, 0.12, PALE)
    f.m.tube(PLASTER, [f.m.F.W(L * 0.52, -2.4, G + 4.2), f.m.F.W(L * 0.52, -2.4, T + 1.3)], 3.7, kit.tint(PALE, kit.PLASTER_MEAN), k=28)
    for u in np.linspace(0.6, L - 0.6, 8):
        f.d.tube(STONE, [f.d.F.W(u, DEPTH + 0.05, G - 0.4), f.d.F.W(u, DEPTH + 0.05, G + 3.9)], 0.27, CONC, k=10)


def glass_pretorio(f):
    L, G, T = f.L, 274.6, f.z1
    n = 8
    f.wall(f.z0, G + 3.9, (60, 58, 56), PLASTER, [(rect(f.x(s), G, L / n - 0.9, 3.2), "vetrina_u") for s in even(n)])
    f.wall(G + 3.9, T, (44, 48, 54), PLASTER, [(rect(f.x(s), G + 4.7, L / n - 0.5, T - G - 5.0), "facciata") for s in even(n)])
    f.band(G + 3.9, 0.7, 0.3, CONC)
    f.d.box(METAL, 0.0, L, DEPTH, DEPTH + 0.9, G + 3.35, G + 3.5, (170, 44, 40))
    for i in range(n + 1):                                   # the concrete columns in front, up to the parapet
        u = min(max(L * i / n, 0.3), L - 0.3)
        f.m.box(STONE, u - 0.28, u + 0.28, DEPTH, DEPTH + 0.75, G - 0.5, T + 0.2, CONC, 2.0, skip=("-v",))
    f.band(T - 0.4, 0.6, 0.75, CONC)


def honeycomb(n, shops=True):
    """Deep windows between fins and parapets of pale concrete, the fins standing over the roof."""
    def draw(f):
        L, G, T = f.L, 274.3, f.z1
        low = [(rect(f.x(s), G, L / n - 0.35, 3.0), "vetrina_u") for s in even(n)] if shops else []
        f.wall(f.z0, G + 4.2, (70, 62, 54) if shops else PALE, PLASTER, low)
        if shops:
            f.awning(L / 2, G + 4.1, L - 0.6, 1.1, (90, 74, 62), 0.35, sign="multi")
            for u in (0.35, L - 0.35):
                f.m.box(STONE, u - 0.35, u + 0.35, DEPTH, DEPTH + 0.8, G - 0.4, G + 4.2, PALE, 2.0, skip=("-v",))
        m = 6
        H = (T - G - 4.2) / m
        f.wall(G + 4.2, T, PALE, STONE, [(rect(f.x(s), G + 4.2 + i * H + 0.95, L / n - 0.6, H - 1.25), "f_bruna") for i in range(m) for s in even(n)])
        for i in range(m + 1):                               # parapets, slanting out at the top
            z = G + 4.2 + i * H
            f.d.box(STONE, 0, L, DEPTH, DEPTH + 0.62, z - 0.12, z + (0.78 if i < m else 0.3), PALE, 2.0, skip=("-v",))
        for i in range(n + 1):
            u = min(max(L * i / n, 0.18), L - 0.18)
            f.d.box(STONE, u - 0.18, u + 0.18, DEPTH, DEPTH + 1.05, G + 3.9, T + 0.5, PALE, 2.0, skip=("-v",))
    return draw


def blank(f):
    """The windowless end wall: big plates with thin joints."""
    G = 274.2
    f.wall(f.z0, f.z1, PALE, STONE, [])
    for z in np.arange(G + 4.2, f.z1 - 1, 3.2):
        f.d.box(STONE, 0, f.L, DEPTH - 0.01, DEPTH + 0.01, z - 0.02, z + 0.02, (172, 162, 142), skip=("-v",))
    f.d.box(STONE, f.L * 0.35 - 0.02, f.L * 0.35 + 0.02, DEPTH - 0.01, DEPTH + 0.01, G, f.z1, (172, 162, 142), skip=("-v",))
    f.band(f.z1 - 0.15, 0.3, 0.1, PALE)


# ---------------------------------------------------------------- the hotel
PINK, PT = (238, 208, 214), (232, 226, 222)


def hotel(n, gable=False):
    def draw(f):
        G = 274.6
        z = street(f, 3.9, PINK, [] if gable else [(s, 1.3, 2.5, "f_blu" if i % 4 else "porta") for i, s in enumerate(even(n))], PLASTER, None, G)
        f.band(z, 0.16, 0.06, PT)
        top = f.z1 - 0.2
        if gable:
            f.wall(z, top, PINK, PLASTER, [(rect(f.x(s), z + h, 0.35, 0.4), "f_scura") for s in (0.3, 0.5, 0.7) for h in (1.2, 3.4, 5.6, 7.8)])
            return
        k = Row(1.1, 1.15, 0.6, 0.18, cell="f_blu", frame=0.1, shut="persiana_chiara")
        floors(f, z, top, even(n), [k._replace(iron=tuple(range(2, n, 5))), k._replace(iron=tuple(range(2, n, 5))), Row(0.6, 0.8, 0.5, 0.2, cell="f_piccola", frame=0.06, band=False)], PINK, PT)
        eaves(f, top, 0.7, 0.14, (150, 146, 140), (214, 206, 200))
        f.sign("hotel", f.x(0.5), z + 3.55, 5.2, 0.6)
    return draw


# ---------------------------------------------------------------- the cream house over the restaurant, the pharmacy
CREAM, CT, LOWER = (248, 236, 192), (226, 208, 184), (224, 224, 214)


def orologio(front):
    def draw(f):
        L, G = f.L, 274.1
        if front:                                            # towards the terminal, from the corner on the viewer's left
            doors = [(0.055, 2.2, 2.7, "vetrina_u"), (0.15, 1.7, 3.0, "porta_legno", "arch"), (0.245, 2.0, 2.7, "vetrina_u"), (0.33, 1.4, 2.7, "porta_grigia"),
                     (0.43, 1.7, 3.0, "porta_legno"), (0.55, 2.4, 2.8, "vetrina_g"), (0.68, 2.6, 2.8, "vetrina_g"), (0.80, 2.4, 2.8, "vetrina_g"), (0.92, 2.2, 2.8, "vetrina_g")]
            ax = even(11)
        else:
            doors = [(0.12, 2.2, 2.7, "vetrina_u"), (0.32, 2.0, 2.7, "vetrina_u"), (0.55, 1.6, 2.9, "porta_legno"), (0.78, 2.2, 2.7, "vetrina_u")]
            ax = even(6)
        z = street(f, 4.0, LOWER, doors, RUST, (214, 210, 198), G)
        rows = [Row(1.1, 1.1, 0.62, 0.12, frame=0.13, shut="persiana_azzurra", cell="f_blu", iron=(1, 7) if front else (), bw=2.6, hat="flat"),
                Row(1, 1.1, 0.6, 0.15, frame=0.12, shut="persiana_azzurra", cell="f_blu", iron=(1, 9) if front else (3,), bw=2.2),
                Row(1, 1.1, 0.58, 0.17, frame=0.12, shut="persiana_azzurra", cell="f_blu"), Row(0.8, 1.05, 0.54, 0.2, frame=0.1, shut="persiana_azzurra", cell="f_blu")]
        floors(f, z, f.z1 - 0.2, ax, rows, CREAM, CT)
        eaves(f, f.z1 - 0.2, 0.9, 0.16, (140, 130, 120), (220, 206, 180))
        if front:
            v = DEPTH
            f.sign("orologino", f.x(0.15), G + 3.3, 3.4, 0.5)
            f.sign("ristorante", f.x(0.055), G + 3.35, 2.6, 0.36)
            f.sign("enoteca", f.x(0.245), G + 3.35, 2.2, 0.36)
            for s, w, c, sg in ((0.055, 2.5, (176, 34, 44), None), (0.245, 2.3, (176, 34, 44), None), (0.55, 2.8, (40, 70, 124), "barbiera"), (0.68, 3.0, (44, 44, 46), "baretto")):
                f.awning(f.x(s), G + 3.25, w, 0.75 if s < 0.5 else 1.5, c, 0.4 if s < 0.5 else 0.6, sign=sg)
            rng = np.random.default_rng(3)
            for s in (0.02, 0.105, 0.195, 0.29):             # clipped box trees beside the doors
                u = f.x(s)
                f.m.box(METAL, u - 0.22, u + 0.22, v + 0.4, v + 0.84, G - 0.3, G + 0.55, (52, 52, 54))
                for h, r in ((0.85, 0.3), (1.25, 0.24), (1.6, 0.17)):
                    f.d.blob("mp_kit_leaf", f.d.F.W(u, v + 0.62, G + h), (r, r, r * 0.8), (54, 88, 46), rng, k=6)
    return draw


def white_balconies(n, runs):
    W, S = (236, 234, 224), (222, 220, 210)
    def draw(f):
        G = 273.9
        if n == 1:
            z = street(f, 4.0, S, [(0.5, 1.8, 3.0, "vetrina_g")], RUST, S, G)
        else:
            z = street(f, 4.0, S, [(s, f.L / n - 1.0, 2.9, "vetrina_g") for s in even(n)], RUST, S, G)
        k = Row(1, 1.15, 0.64, 0.1, frame=0.16, shut="persiana_verde", hat="flat", cell="f_blu")
        floors(f, z, f.z1 - 0.3, even(n), [k._replace(stone=runs, bw=2.4) for _ in range(3)] + [k._replace(h=0.85, hat=None)], W, S)
        f.cornice(f.z1 - 0.3, 0.35, 0.7, S)
    return draw


SALMON, ST = (242, 164, 138), (232, 226, 214)


def pharmacy(n, corner=True):
    def draw(f):
        L, G = f.L, 274.0
        TR = (206, 200, 188)
        z = street(f, 3.9, TR, [(s, L / n * (1.35 if corner and i % 2 == 0 else 0.62), 2.55, "farma" if i % 2 == 0 else "porta_grigia") for i, s in enumerate(even(n))] if corner else
                   [(s, 1.8, 2.6, "vetrina_g") for s in even(n)], STONE, None, G)
        f.d.box(METAL, -0.7, L + 0.7, DEPTH, DEPTH + 1.1, G + 3.45, G + 3.8, (52, 50, 50), skip=("-v",))      # the flat canopy
        if corner:
            f.sign("farmacia", f.x(0.5 if n > 5 else 0.42), G + 2.72, 5.4, 0.62)
        k = Row(1, 1.15, 0.62, 0.15, frame=0.17, shut="persiana_grigia2", cell="f_blu")
        floors(f, z, f.z1 - 0.3, even(n), [k._replace(hat="flat", iron=(n // 2,)), k, k, k._replace(h=0.85)], SALMON, ST)
        eaves(f, f.z1 - 0.3, 0.9, 0.18, (120, 104, 92), (214, 190, 170))
    return draw


# ---------------------------------------------------------------- the orange house of 1900 and its neighbours
ORANGE, OT = (240, 188, 122), (246, 240, 226)


def carved(n, corner):
    def draw(f):
        L, G = f.L, 274.7
        z = street(f, 4.5, (238, 200, 140), [(s, 1.75 if i % 2 else 2.3, 3.5, "porta_liberty", "arch") for i, s in enumerate(even(n))], PLASTER, None, G)
        rng = np.random.default_rng(1900 + n)
        us = sorted(f.x(s) for s in even(n))
        for a, b in zip([-1.0, *us], [*us, L + 1.0]):        # the joints of the ground floor, between the doors
            for i in range(9):
                f.d.box(STONE, max(a + 1.1, 0.0), min(b - 1.1, L), DEPTH - 0.01, DEPTH + 0.012, G + 0.55 + i * 0.44, G + 0.59 + i * 0.44, (150, 122, 84), skip=("-v",))
        for i, s in enumerate(even(n)):                      # carved arches over the shop doors
            u, w = f.x(s), 1.75 if i % 2 else 2.3
            f.relief(fc.around(arch(u, G, w, 3.5), 0.26), DEPTH, DEPTH + 0.14, OT)
            for k in np.linspace(-1, 1, 7):
                f.d.blob(STONE, f.d.F.W(u + k * (w / 2 + 0.2), DEPTH + 0.12, G + 3.62 - 0.45 * k * k), (0.2, 0.14, 0.18), OT, rng, k=6)
        f.cornice(z - 0.1, 0.45, 0.35, OT, dentil=0.3)
        z += 0.35
        mid = (n // 2,) if n % 2 else (n // 2 - 1, n // 2)
        k = Row(1, 1.15, 0.62, 0.13, hat="curve", frame=0.26, cell="f_scura", band=False)
        top = f.z1 - 0.6
        us = floors(f, z, top, even(n), [k._replace(h=1.08, stone=(0, *mid, n - 1), bw=2.3), k._replace(iron=(0, n - 1), bw=2.0), k._replace(h=0.92)], ORANGE, OT)
        for u in us:                                         # shells and leaves on every window head, keystones under the sills
            for q in (0.33, 0.66, 0.955):
                zz = z + (top - z) * q
                for a, r in ((0, 0.3), (-0.55, 0.2), (0.55, 0.2)):
                    f.d.blob(STONE, f.d.F.W(u + a, DEPTH + 0.12, zz - abs(a) * 0.25), (r, 0.14, r), OT, rng, k=6)
        for q in (0.36, 0.69):
            f.band(z + (top - z) * q, 0.14, 0.08, OT)
        for u in (0.25, L - 0.25):
            f.d.box(STONE, u - 0.25, u + 0.25, DEPTH, DEPTH + 0.08, z, top, (232, 178, 112), 2.0, skip=("-v",))
        f.cornice(top, 0.6, 1.0, OT, dentil=0.45)
    return draw


def yellow_low(n, sign):
    Y, S = (244, 224, 172), (214, 206, 188)
    def draw(f):
        G = 274.7
        z = street(f, 4.2, (200, 196, 186), [(s, 2.0, 3.0, "vetrina_g") for s in even(n)], STONE, S, G)
        if sign:
            f.sign("banchetta", f.x(0.5), G + 3.45, 4.2, 0.55)
        k = Row(1, 1.15, 0.62, 0.14, frame=0.15, shut="persiana_verde", hat="flat", cell="f_scura")
        floors(f, z, f.z1 - 0.4, even(n), [k._replace(iron=(1,)), k, k._replace(h=0.9, hat=None)], Y, S)
        f.cornice(f.z1 - 0.4, 0.4, 0.8, S, dentil=0.6)
    return draw


RIVA, RS = (188, 178, 156), (170, 160, 140)


def rough_palace(n, front):
    def draw(f):
        L, G = f.L, 274.6
        w = L / n
        m = n // 2
        holes = []
        for i, s in enumerate(even(n)):
            holes.append((arch(f.x(s), G, 1.9, 3.5), "porta_liberty") if front and i == m else (rect(f.x(s), G + 0.1, w - 0.75, 2.75), "vetrina_b"))
        f.wall(f.z0, G + 4.3, RIVA, ROUGH, holes)
        f.band(G + 4.2, 0.25, 0.1, RS)
        for i, s in enumerate(even(n)):
            if front and i == m:
                f.relief(fc.around(arch(f.x(s), G, 1.9, 3.5), 0.35), DEPTH, DEPTH + 0.25, RS)
                stone_balcony(f, f.x(s), G + 4.6, 4.0, RS, out=1.2)
                continue
            f.awning(f.x(s), G + 3.2, w - 0.5, 1.5, (36, 46, 96), 0.9, sign=("montebianco" if i % 3 else "bijoux"))
            f.relief(fc.around(fc.lunette(f.x(s), G + 3.45, 0.42), 0.12), DEPTH, DEPTH + 0.08, RS)
        k = Row(1, 1.15, 0.58, 0.16, frame=0.2, shut="persiana_mattone", cell="f_blu")
        floors(f, G + 4.45, f.z1 - 0.3, even(n), [k._replace(hat="curve"), k._replace(h=0.95, iron=tuple(range(n)), bw=1.7)], RIVA, RS, mat=ROUGH)
        for u in (0.2, L * 0.24, L * 0.78, L - 0.2):         # the drain pipes
            f.d.tube(METAL, [f.d.F.W(u, DEPTH + 0.08, G), f.d.F.W(u, DEPTH + 0.08, f.z1 - 0.2)], 0.055, (92, 84, 76), k=6)
        eaves(f, f.z1 - 0.3, 1.1, 0.22, (64, 58, 54), (96, 84, 74))
    return draw


# ---------------------------------------------------------------- the bank on the south side of the car park
PORPHYRY, PD = (142, 108, 104), (112, 84, 82)


def bank(n, slot=None):
    def draw(f):
        L, G, T = f.L, 274.0, f.z1
        f.wall(f.z0, G + 3.7, PD, STONE, [(rect(f.x(s), G + 0.3, L / n - 0.8, 2.9), "vetrina_u") for s in even(n)])
        m = 5
        H = (T - G - 3.7) / m
        holes = [(rect(f.x(s), G + 3.7 + i * H + 1.25, L / n - 0.28, H - 1.55), "nastro") for i in range(m) for s in even(n)
                 if slot is None or abs(s - slot) > 0.6 / n]
        f.wall(G + 3.7, T, PORPHYRY, STONE, holes)
        for i in range(m):
            z = G + 3.7 + i * H
            f.d.box(STONE, 0, L, DEPTH, DEPTH + 0.12, z + 0.05, z + 1.15, PORPHYRY, 2.0, skip=("-v",))
            for u in np.arange(1.5, L, 1.5):                 # the joints of the plates
                f.d.box(STONE, u - 0.012, u + 0.012, DEPTH + 0.1, DEPTH + 0.13, z + 0.05, z + 1.15, PD, skip=("-v",))
        if slot is not None:
            f.d.box(METAL, f.x(slot) - 1.9, f.x(slot) + 1.9, DEPTH, DEPTH + 0.45, G, T + 0.8, (74, 64, 64), skip=("-v",))
            f.sign("ubx", f.x(slot) + 6.0, G + 4.0, 2.0, 0.8, DEPTH + 0.13)
        f.d.box(METAL, -0.6, L + 0.6, 0.0, DEPTH + 0.7, T, T + 0.35, (128, 164, 146), 2.0)
    return draw


# ---------------------------------------------------------------- the garden of the hotel
GARDEN = [(6461.4, 1721.5), (6461.4, 1709.9), (6480.0, 1704.1), (6486.4, 1702.0), None, (6490.0, 1700.8), (6498.0, 1698.2), (6505.0, 1695.4), (6511.0, 1695.7),
          (6516.3, 1699.4), (6519.0, 1705.6), (6519.0, 1711.5)]


class Garden(Extra):
    """The wall of field stones with its iron fence, bushes behind it, the oval sign of the hotel."""
    F = kit.Frame((6461.4, 1709.9), (6462.4, 1709.9))

    def build(self, A, g):
        rng = np.random.default_rng(58)
        for a, b in zip(GARDEN[:-1], GARDEN[1:]):
            if a is None or b is None:
                continue
            a, b = np.asarray(a, float), np.asarray(b, float)
            n = max(1, int(np.hypot(*(b - a)) / 3.0))
            t = (b - a) / np.hypot(*(b - a))
            s = np.array([-t[1], t[0]]) * 0.2                # towards the garden
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                zp, zq = g(*p), g(*q)
                z0, z1 = min(zp, zq) - 0.5, (zp + zq) / 2 + 0.95
                up, uq = [np.array(self.F.uv(np.array([[*x, 0.0]]))).ravel() for x in (p, q)]
                sv = np.array([s @ self.F.T, s @ self.F.N])
                self.m.prism(ROUGH, [tuple(up - sv), tuple(uq - sv), tuple(uq + sv), tuple(up + sv)], z0, z1, (196, 188, 170), 2.0)
                self.m.prism(STONE, [tuple(up - sv * 1.3), tuple(uq - sv * 1.3), tuple(uq + sv * 1.3), tuple(up + sv * 1.3)], z1, z1 + 0.1, (176, 172, 162), 2.0)
                for e in np.arange(0, 1, 0.2 / np.hypot(*(uq - up))):
                    c = up + (uq - up) * e
                    self.d.box(METAL, c[0] - 0.012, c[0] + 0.012, c[1] - 0.012, c[1] + 0.012, z1 + 0.1, z1 + 1.05, (44, 46, 46), skip=("-z", "+z"))
                for h in (0.2, 0.9):
                    self.d.tube(METAL, [self.F.W(*up, z1 + h), self.F.W(*uq, z1 + h)], 0.018, (44, 46, 46), k=4)
                m = (up + uq) / 2 + sv * 5.5
                self.d.blob("mp_kit_leaf", self.F.W(*m, z1 + 0.5), (1.4, 1.0, 1.3 + rng.uniform(0, 0.4)), ((70, 104, 50), (56, 90, 46), (84, 112, 62))[i % 3], rng, k=7)
        for x, y, h in ((6462.6, 1708.4, 274.4), (6507.5, 1694.2, 274.2)):
            u, v = np.array(self.F.uv(np.array([[x, y, 0.0]]))).ravel()
            z = g(x, y)
            self.m.box(METAL, u - 0.05, u + 0.05, v - 0.05, v + 0.05, z, z + 2.7, (90, 90, 92))
            for f, o in (("-v", -0.05), ("+v", 0.05), ):
                self.d.picture("mp_kit_cut", u, v + o, z + 1.6, 2.2, 1.15, f, A, "cartello_hotel", off=0.02)


FACADES = (
    Ransila,
    *wrap("PretorioVetro", [(6426.6, 1717.1), (6395.1, 1725.4), (6404.1, 1764.8)], 271.8, 297.6, [glass_corso, glass_pretorio], keep_above=-0.3),
    B("Pestalozzi9", (6453.2, 1710.2), (6426.6, 1717.1), 271.6, 297.3, honeycomb(8), -0.6),
    B("Pestalozzi9Testa", (6456.0, 1721.9), (6453.2, 1710.2), 271.6, 297.3, blank),
    B("Pestalozzi9Est", (6458.6, 1751.1), (6452.5, 1726.6), 271.6, 296.6, honeycomb(7, False)),
    *wrap("Hotel", [(6521.2, 1725.1), (6518.9, 1714.8), (6460.7, 1728.0), (6463.0, 1738.3)], 272.0, 289.4, [hotel(3, True), hotel(17), hotel(3, True)]),
    *wrap("Orologio", [(6469.6, 1653.8), (6479.3, 1690.6), (6499.3, 1685.3)], 271.4, 293.0, [orologio(True), orologio(False)]),
    *wrap("Balconi", [(6499.8, 1649.8), (6470.1, 1642.6), (6467.4, 1645.4), (6469.6, 1653.8)], 271.2, 290.2, [white_balconies(8, (1, 4, 6)), white_balconies(1, (0,)), white_balconies(2, (0, 1))]),
    *wrap("Farmacia", [(6499.3, 1685.3), (6515.3, 1681.1), (6504.8, 1657.2), (6502.3, 1651.7)], 271.2, 293.1, [pharmacy(5), pharmacy(7), pharmacy(2, False)]),
    *wrap("Liberty", [(6355.0, 1723.2), (6376.4, 1717.6), (6372.1, 1699.7)], 272.0, 292.3, [carved(6, True), carved(5, True)]),
    *wrap("Gialla", [(6368.5, 1700.6), (6364.9, 1688.3), (6348.7, 1691.4)], 272.0, 290.8, [yellow_low(4, True), yellow_low(5, False)]),
    *wrap("PalazzoRiva", [(6342.5, 1684.5), (6363.5, 1679.7), (6359.4, 1653.8)], 272.0, 291.0, [rough_palace(7, False), rough_palace(9, True)]),
    *wrap("Banca", [(6368.4, 1633.8), (6372.8, 1652.5), (6417.7, 1641.9), (6415.1, 1630.7)], 271.4, 295.0, [bank(5), bank(12, 0.875), bank(3)], keep_above=-0.6),
    Garden,
)


# ------------------------------------------------------------------ pictures
def pictures(A, rng):
    for name, col in (("persiana_azzurra", (128, 156, 176)), ("persiana_verde", (56, 88, 70)), ("persiana_grigia2", (150, 150, 146)),
                      ("persiana_mattone", (150, 88, 66)), ("persiana_chiara", (206, 208, 208))):
        A.put(name, fc.louvre(60, 220, col))
    A.put("vetrina_g", lr.boutique(260, 280, rng, (112, 116, 120)))
    A.put("vetrina_u", kit.curtain_cell(330, 250, rng, frame=(40, 40, 42), mull=3, trans=0.22, base=(48, 54, 58), sky=44, inside=kit.office_inside))
    A.put("facciata", _curtain(260, 880, rng))
    A.put("f_bruna", fc.window(210, 150, rng, frame=(108, 74, 50), bars=1, curtain=True, sky=70))
    A.put("nastro", kit.curtain_cell(300, 130, rng, frame=(168, 160, 152), mull=3, base=(110, 116, 116), sky=70))
    A.put("r_finestra", kit.curtain_cell(190, 175, rng, frame=(30, 30, 32), mull=1, base=(52, 62, 70), sky=60))
    A.put("r_vetrata", kit.curtain_cell(290, 280, rng, frame=(28, 28, 30), mull=2, trans=0.3, base=(56, 68, 76), sky=70, inside=kit.office_inside))
    im = Image.new("RGBA", (290, 300), (30, 30, 32, 255))    # stripes in black and white, a glass door
    d = ImageDraw.Draw(im)
    for y in range(24, 300, 24):
        d.rectangle([0, y, 290, y + 9], fill=(214, 214, 208))
    im.paste(kit.curtain_cell(150, 190, rng, frame=(24, 24, 26), mull=2, inside=kit.shop_inside), (70, 106))
    A.put("r_righe", im)
    A.put("porta_legno", fc.panel_door(180, 300, (96, 66, 44)))
    A.put("porta_grigia", fc.panel_door(140, 260, (150, 156, 158), 1))
    im = fc.panel_door(230, 350, (70, 50, 38))               # the shop door of 1900: brown wood, bent glazing bars
    d = ImageDraw.Draw(im)
    im.paste(kit.glass(196, 110, rng, base=(56, 60, 62), sky=60), (17, 16))
    for x in (17, 122):
        im.paste(kit.glass(92, 130, rng, base=(150, 146, 136), sky=40), (x, 140))
    d.arc([40, 20, 190, 200], 180, 360, fill=(70, 50, 38), width=8)
    d.line([(115, 0), (115, 350)], fill=(60, 42, 32), width=10)
    A.put("porta_liberty", im)
    im = kit.curtain_cell(330, 250, rng, frame=(196, 164, 98), mull=2, base=(120, 134, 128), sky=60, inside=kit.shop_inside)
    d = ImageDraw.Draw(im)
    d.rectangle([6, 196, 324, 244], fill=(36, 116, 88))
    A.put("farma", im)
    T = lr.text
    T(A, "ranzilla", "Ranzilla", 300, 54, (40, 36, 34), 44, kit.SERIF)
    T(A, "multi", "MULTIBOTTEGA", 300, 30, (240, 234, 220), 24, sp=2)
    T(A, "hotel", "HOTEL BERNA E ZURIGHESE", 520, 56, (92, 60, 66), 38, kit.SERIF, 2)
    T(A, "orologino", "OROLOGINO", 360, 56, (166, 36, 44), 48, kit.SERIF, 3)
    T(A, "ristorante", "RISTORANTE", 280, 40, (54, 54, 54), 32, sp=2)
    T(A, "enoteca", "ENOTECA", 240, 40, (54, 54, 54), 32, sp=2)
    T(A, "barbiera", "Il Barbierone", 300, 30, (240, 240, 236), 25)
    T(A, "baretto", "Bar dal Pendolare", 300, 30, (240, 240, 236), 24)
    T(A, "farmacia", "FARMACIA  POLLI  +", 560, 64, (42, 92, 70), 50, sp=4)
    T(A, "banchetta", "BANCHETTA", 360, 50, (222, 100, 24), 42, sp=2)
    T(A, "montebianco", "MONTE BIANCO", 300, 30, (236, 236, 236), 24, sp=2)
    T(A, "bijoux", "bijoux ciao", 300, 30, (236, 236, 236), 25)
    T(A, "ubx", "UBX", 200, 80, (206, 40, 40), 66)
    im = Image.new("RGBA", (280, 146), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 278, 144], fill=(238, 238, 236, 255), outline=(40, 70, 130, 255), width=5)
    d.text((140, 56), "HOTEL ZURIGHESE", font=kit.font(kit.SERIF, 25), fill=(40, 70, 130), anchor="mm")
    d.rectangle([122, 82, 158, 118], fill=(30, 80, 170))
    d.text((140, 100), "P", font=kit.font(kit.INTER_B, 30), fill=(255, 255, 255), anchor="mm")
    A.put("cartello_hotel", im)


def _curtain(w, h, rng):
    """Six floors of blue glass in dark frames, the sky brighter at the top."""
    im = Image.new("RGBA", (w, h), (40, 44, 50, 255))
    r, c = 12, 3
    for j in range(r):
        for i in range(c):
            t = 1 - j / r
            pane = kit.glass(w // c - 6, h // r - 6, rng, base=(int(46 + 36 * t), int(58 + 46 * t), int(70 + 54 * t)), sky=46)
            im.paste(pane, (i * w // c + 3, j * h // r + 3))
    return im


def files(rng):
    out = fc.files(rng)
    n = 1024                                                 # 2 m of thin red bricks, 28 courses, half bond
    y, x = np.mgrid[0:n, 0:n]
    row = (y * 28) // n
    fy = (y * 28 / n) % 1
    fx = (x * 8 / n + 0.5 * (row % 2)) % 1
    k = ((x * 8 / n + 0.5 * (row % 2)) // 1).astype(int) % 8
    b = 214 + (rng.random((28, 8))[row, k] - 0.5) * 52 + rng.normal(0, 7, (n, n))
    b = np.where((fy < 0.17) | (fx < 0.035), 118, b)
    out["mattone"] = Image.fromarray(np.clip(np.repeat(b[..., None], 3, -1), 0, 255).astype(np.uint8))
    m, s = 512, 150                                          # 2 m of rough stones: the cells of scattered points
    P = rng.random((s, 2)) * m
    Y, X = np.mgrid[0:m, 0:m]
    one, two, who = np.full((m, m), 1e9), np.full((m, m), 1e9), np.zeros((m, m), int)
    for i, (px, py) in enumerate(P):
        dx, dy = np.abs(X - px), np.abs(Y - py)
        d = np.hypot(np.minimum(dx, m - dx) * 0.75, np.minimum(dy, m - dy) * 1.2)
        near = d < one
        two = np.where(near, one, np.minimum(two, d))
        who, one = np.where(near, i, who), np.where(near, d, one)
    tone = rng.uniform(150, 250, s)[who] + rng.normal(0, 9, (m, m))
    tone = np.where(two - one < 5, 196, tone)
    warm = rng.uniform(-9, 9, s)[who]
    out["rustico"] = Image.fromarray(np.clip(np.stack([tone + warm, tone, tone - warm], -1), 0, 255).astype(np.uint8))
    return out


def textures():
    rng = np.random.default_rng(1908)
    return files(rng), lr.atlas(rng, lr.cells, pictures)


def materials(group, rel):
    base = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return fc.materials(group, rel) + [
        bng.material(f"mp_{group}_mattone", color_map=base + "mattone.png", roughness=0.85, vert_color=True, ground_type="ASPHALT"),
        bng.material(f"mp_{group}_rustico", color_map=base + "rustico.png", roughness=0.9, vert_color=True, ground_type="ASPHALT"),
    ]


# (x, y, height in m): the chestnuts of the hotel, the trees of the car park, the young ones on Via Pretorio
TREES = tuple((*t, 1) for t in ((6464.5, 1712.5, 13), (6471.0, 1709.5, 14), (6481.5, 1711.0, 14), (6477.5, 1706.5, 10), (6465.0, 1721.0, 8), (6492.5, 1713.0, 7), (6493.0, 1706.0, 8),
         (6504.5, 1704.0, 15), (6506.5, 1711.0, 8), (6514.0, 1706.5, 7), (6402.0, 1669.0, 14), (6412.0, 1666.0, 9), (6430.0, 1663.0, 7), (6385.0, 1682.0, 7),
         (6388.0, 1656.5, 7), (6406.0, 1654.5, 8), (6416.0, 1652.0, 7), (6366.8, 1676.0, 7), (6392.5, 1733.0, 7), (6394.6, 1742.0, 7), (6396.8, 1751.0, 7)))


def case_step(root, report=None):
    kit.run_step("pensilina_case", FACADES, textures, root, report, origin_z=275.0, near=90.0, mats=materials)
    lr.clear_trees(root, FACADES)
    print("pensilina_case: %d trees planted" % plant(root, TREES), flush=True)
    return 0
