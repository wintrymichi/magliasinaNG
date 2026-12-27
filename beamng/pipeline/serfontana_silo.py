"""The multi-storey car park of the Serfontana (serfontana.py): four decks in the slope over Viale Serfontana, a spiral at each end. One drives in
at the south end, up the southern spiral, along the decks (the aisle by the road goes north, the one by the slope south) and down the
northern spiral, out to the road again. Its outline, the top deck, the cores of the spirals and the ways in and out come
from swisstopo's surface model, the orthophoto and OpenStreetMap; the storeys under the top deck are divided evenly (three of 2.91 m), no
free picture shows them.

The frame is serfontana_kit.SILO: u along the building from its north end, v across it from the road. Every floor falls 1 % to the
south with the road: a point's height is quota0(u) + STOREY * level, level 0 .. 3.
"""
import json
import math
import os

import cadenazzo_kit as k
import case_kit as ck
import lugano_sud_kit as c
import numpy as np
import passaggi as pa
import serfontana_kit as sf
import shapely
import stazioni_kit as sk
import stazioni_sotto as sotto
import tunnels
from cadenazzo_kit import bx
from case_kit import INTER_B, INTER_BL
from config import LEVEL_NAME
from lugano_sud_kit import METAL, lato
from PIL import Image, ImageDraw
from serfontana_kit import CEM, GRIGIO, SCURO, SILO, SOL, WHITE
from shapely.geometry import Point, Polygon, box
from steep_skin import TEX_MEAN

STOREY, SOLAIO, LEVELS = 2.91, 0.3, 3
L, W = 88.9, 21.7
R0, R1 = 2.9, 7.1                                          # the carriageway of a spiral, inside and outside
NORD, SUD = (1.9, 12.8), (94.2, 12.1)                         # the middles of the two spirals
APERTO = 66.0                                                 # degrees of a turn that are level with the floor beside them
VARCO = 12.0                                                  # and how far the level part goes on past the way in
SCALE = (41.0, 0.0, 55.0, 4.8)                                # the house of stairs and lifts by the road
CHIARO = (244, 242, 236)
USCITA, ENTRATA = (-9.5, 2.6, 2.0, 9.9), (88.0, -1.2, 99.0, 5.6)     # the ground in front of the two ways


def quota0(u):
    return 266.44 - 0.0107 * np.asarray(u, float)


def piano(lev):
    """z(u, v) of a floor."""
    return lambda u, v: quota0(u) + STOREY * lev + 0.0 * np.asarray(v, float)


def punto(C, r, a):
    """A point of a spiral: a degrees on from its side by the road, in the driving direction (north first, clockwise seen from above)."""
    t = math.radians(a)
    return C[0] - r * math.sin(t), C[1] - r * math.cos(t)


def livello_sud(a):
    """The level of the southern spiral (up) at a degrees since the first way in."""
    n, q = divmod(a + VARCO, 360.0)
    return min(LEVELS, n + max(0.0, (q - VARCO - APERTO) / (360.0 - VARCO - APERTO)))


def livello_nord(a):
    """The level of the northern spiral (down); a = 0 passes the top deck."""
    n, q = divmod(a + APERTO, 360.0)
    return max(0.0, LEVELS - n - max(0.0, (q - APERTO - VARCO) / (360.0 - VARCO - APERTO)))


def giri():
    """[(middle, level function, from, to, the angles open to a floor)] of the two spirals."""
    end = 360.0 * LEVELS
    return [(SUD, livello_sud, -VARCO, end + APERTO, (0.0, APERTO)), (NORD, livello_nord, -APERTO, end + VARCO, (-APERTO, 0.0))]


def disco(C, r=R1, n=48):
    return Polygon([punto(C, r, i * 360.0 / n) for i in range(n)])


def solaio():
    """The outline of the decks 1 .. 3 (and of the ground floor between the spirals)."""
    return box(0.0, 0.0, L, W).union(box(L - 1, 4.4, SUD[0], 12.0)).difference(disco(NORD)).difference(disco(SUD)).buffer(-0.02).buffer(0.02)


def pianta():
    """Everything at ground level: the decks, the spirals, the ways in and out."""
    return shapely.union_all([box(0.0, 0.0, L, W), box(L - 1, 4.4, SUD[0], 12.0), disco(NORD, R1 + 0.02), disco(SUD, R1 + 0.02)])


def terreno(z):
    """The ground floor: level under the building, up or down to the ground at the ends of the ways in and out."""
    def f(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        g = quota0(u)
        for (u0, _, u1, v1), end in ((USCITA, -1), (ENTRATA, 1)):
            t = np.clip((u0 + 3.5 - u) / 3.5, 0, 1) if end < 0 else np.clip((u - u1 + 3.5) / 3.5, 0, 1)
            t = t * np.clip((v1 + 1.5 - v) / 1.5, 0, 1)                   # only in front of the way: the bank behind the spiral is higher
            if t.max() > 0:
                h = np.array([z(a, b) + 0.02 for a, b in zip(u.ravel(), v.ravel())]).reshape(u.shape)
                g = g * (1 - t) + h * t
        return g
    return f


def fuori():
    """The two ways outside the building, on the ground."""
    P = pianta()
    return [box(*USCITA).difference(P), box(*ENTRATA).difference(P)]


SQUARES = []                                                # the terrain squares to open, found while drawing


def silo(m, d, A, z):
    fl = solaio()
    # ---- the ground floor and the ways in and out
    t0 = terreno(z)
    for g in [pianta(), *fuori()]:
        for p in sk._polys(g):
            pa.surface(m, SOL, shapely.segmentize(p, 3.0), t0, (226, 224, 218), tile=10.0)
    # ---- the decks with their soffits and parapets
    for lev in range(1, LEVELS + 1):
        q = piano(lev)
        for p in sk._polys(fl):
            P = shapely.segmentize(p, 8.0)
            pa.surface(m, SOL, P, q, WHITE, tile=10.0)
            pa.surface(m, CEM, P, q, (236, 232, 224), up=False, tile=5.0, drop=-SOLAIO)
            _bordi(m, p, lev, q)
    for C, f, a0, a1, way in giri():
        _spirale(m, d, C, f, a0, a1, way)
    _muri(m, z)
    _pilastri(m)
    _segni(m, d, A)
    _scale(m, d, A, z)
    _pensiline(m, d, z)
    _cartelli(m, d, A, z)
    _bordo_terreno(m)


def _varco(p):
    """Whether the point p of a deck's edge lies where a spiral opens to it."""
    for C, _, _, _, (a0, a1) in giri():
        du, dv = p[0] - C[0], p[1] - C[1]
        if abs(math.hypot(du, dv) - R1) < 0.35:
            a = math.degrees(math.atan2(-du, -dv))
            if a0 - 1 <= a <= a1 + 1:
                return True
    return False


def _bordi(m, p, lev, q):
    """The edge of a deck: the slab's side, a parapet of white concrete, none where a spiral comes in."""
    P = np.array(shapely.geometry.polygon.orient(p).exterior.coords)
    for a, b in zip(P[:-1], P[1:]):
        if math.dist(a, b) < 0.02:
            continue
        za, zb = float(q(*a)), float(q(*b))
        mid = (a + b) / 2
        if _varco(mid):
            n = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b)
            m.face(CEM, (*a, za - SOLAIO), (*b, zb - SOLAIO), (*b, zb), (*a, za), (*n, 0), GRIGIO, 5.0)
        else:
            sf.muretto(m, a, b, za, zb, 0.95, 0.2, SOLAIO + 0.12, CHIARO)


def _spirale(m, d, C, f, a0, a1, way):
    """The carriageway of a spiral in steps of 6 degrees, its parapet, its round core."""
    n = int(round((a1 - a0) / 6.0))
    A = np.linspace(a0, a1, n + 1)
    Z = lambda p, a: float(quota0(p[0])) + STOREY * f(a)
    lo, hi = f(A[0]), f(A[-1])
    for x, y in zip(A[:-1], A[1:]):
        e = [punto(C, R0, x), punto(C, R1, x), punto(C, R1, y), punto(C, R0, y)]
        h = [Z(e[0], x), Z(e[1], x), Z(e[2], y), Z(e[3], y)]
        top = [(*p, q) for p, q in zip(e, h)]
        ground = max(f(x), f(y)) < 0.01                              # there the ground floor is the way
        if not ground:
            uv = [(p[0] / 10.0, p[1] / 10.0) for p in e]
            m.face(SOL, *top, (0, 0, 1), (236, 234, 228), uvs=uv)
            m.face(CEM, *[(p[0], p[1], p[2] - SOLAIO) for p in top], (0, 0, -1), (236, 232, 224), uvs=uv)
        q = ((x + y) / 2 + 180.0) % 360.0 - 180.0
        level = abs(f(x) - round(f(x))) < 1e-6 and abs(f(y) - round(f(y))) < 1e-6
        if level and way[0] <= q <= way[1] or ground and (way[0] - 40 <= q <= way[1] + 40):
            continue
        r = np.array(punto((0.0, 0.0), 1.0, (x + y) / 2))
        if not ground:                                             # the outer side
            for rr, sg in ((R1, 1), (R1 - 0.18, -1)):
                p0, p1 = punto(C, rr, x), punto(C, rr, y)
                z0, z1 = h[1], h[2]
                m.face(CEM, (*p0, z0 - (SOLAIO + 0.1 if sg > 0 else 0)), (*p1, z1 - (SOLAIO + 0.1 if sg > 0 else 0)), (*p1, z1 + 0.95), (*p0, z0 + 0.95), (*(sg * r), 0), CHIARO, 5.0)
            i0, i1 = punto(C, R1 - 0.18, x), punto(C, R1 - 0.18, y)
            m.face(CEM, (*e[1], h[1] + 0.95), (*e[2], h[2] + 0.95), (*i1, h[2] + 0.95), (*i0, h[1] + 0.95), (0, 0, 1), CHIARO, 5.0)
    # the two ends of the carriageway: a wall across the top one
    a_end = A[-1] if hi > lo else A[0]
    p, q = punto(C, R0, a_end), punto(C, R1, a_end)
    zz = Z(p, a_end)
    s = lato(p, q)
    bx(m, s, 0, s.L, zz - SOLAIO, zz + 0.95, CHIARO, 0.1, -0.1, CEM)
    core = [punto(C, R0, -i * 15.0) for i in range(24)]
    top = float(quota0(C[0])) + STOREY * LEVELS + (1.4 if C is SUD else 2.4)
    sf.blocco(m, core, float(quota0(C[0])) - 0.8, top, (232, 228, 218))
    for i in range(int((a1 - a0) / 90.0)):                          # a light on the core each quarter turn
        x = a0 + 45.0 + i * 90.0
        p, t = punto(C, R0 + 0.06, x), np.array(punto((0.0, 0.0), 1.0, x + 90.0))
        zz = Z(p, x) + 1.9
        s = lato(np.array(p) - t * 0.5, np.array(p) + t * 0.5)
        bx(d, s, 0, s.L, zz, zz + 0.1, (255, 252, 240), 0.05, -0.05, sf.LAMP)


def _muri(m, z):
    """Round the building the ground is higher than its floor: a wall holds it, up to a hand over the ground, both faces."""
    P = np.array(shapely.segmentize(shapely.geometry.polygon.orient(pianta()), 3.0).exterior.coords)
    for a, b in zip(P[:-1], P[1:]):
        if math.dist(a, b) < 0.02:
            continue
        n = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b)
        ga, gb = (max(z(*(p + n * o)) for o in (0.1, 0.8, 1.6)) for p in (a, b))
        fa, fb = float(quota0(a[0])), float(quota0(b[0]))
        mid = (a + b) / 2 + n * 0.3
        if any(g.buffer(0.1).contains(Point(mid)) for g in fuori()) or max(ga - fa, gb - fb) < 0.18:
            continue
        ha, hb = ga + 0.35 - fa, gb + 0.35 - fb
        s = lato(a, b)
        for o, sg in ((0.02, 1), (-0.26, -1)):
            m.face(CEM, s.P(0, fa - 0.8, o), s.P(s.L, fb - 0.8, o), s.P(s.L, fb + hb, o), s.P(0, fa + ha, o), (*(sg * n), 0), SCURO if sg > 0 else GRIGIO, 5.0)
        m.face(CEM, s.P(0, fa + ha, 0.02), s.P(s.L, fb + hb, 0.02), s.P(s.L, fb + hb, -0.26), s.P(0, fa + ha, -0.26), (0, 0, 1), GRIGIO, 5.0)
        for e, h, f, sg in ((0.0, ha, fa, -1), (s.L, hb, fb, 1)):                 # the wall's ends, seen where it begins
            m.face(CEM, s.P(e, f - 0.2, 0.02), s.P(e, f - 0.2, -0.26), s.P(e, f + h, -0.26), s.P(e, f + h, 0.02), (*(sg * s.d), 0), GRIGIO, 5.0)
    # beside the way out the ground stands higher too
    for g in fuori():
        for p in sk._polys(g):
            Q = np.array(shapely.segmentize(shapely.geometry.polygon.orient(p), 2.0).exterior.coords)
            for a, b in zip(Q[:-1], Q[1:]):
                n = np.array([b[1] - a[1], a[0] - b[0]]) / max(1e-6, math.dist(a, b))
                mid = (a + b) / 2 + n * 0.3
                if math.dist(a, b) < 0.05 or abs(n[0]) > 0.7 or pianta().buffer(0.1).contains(Point(mid)):
                    continue
                f = terreno(z)
                fa, fb = float(f(*a)), float(f(*b))
                ga, gb = z(*(a + n * 0.7)), z(*(b + n * 0.7))
                if max(ga - fa, gb - fb) > 0.12:
                    sf.muretto(m, a + n * 0.25, b + n * 0.25, fa, fb, max(ga - fa, gb - fb) + 0.3, 0.25)


def _pilastri(m):
    """The columns, their black and yellow feet, and the beams between them."""
    for u in np.arange(13.4, 88.0, 7.5):
        for v in (0.42, 8.9, 17.7, 21.2):
            if SCALE[0] - 0.4 < u < SCALE[2] + 0.4 and v < 6 or disco(SUD, R1 + 0.4).contains(Point(u, v)):
                continue
            z0, z1 = float(quota0(u)), float(quota0(u)) + STOREY * LEVELS - SOLAIO + 0.02
            m.box(CEM, u - 0.2, u + 0.2, v - 0.2, v + 0.2, z0 - 0.3, z1, (240, 238, 230), skip=("-z", "+z"))
            for lev in range(LEVELS):
                for a, b, col in ((0.3, 0.6, (232, 192, 36)), (0.6, 0.9, (36, 36, 36)), (0.9, 1.2, (232, 192, 36))):
                    m.box(METAL, u - 0.215, u + 0.215, v - 0.215, v + 0.215, z0 + STOREY * lev + a, z0 + STOREY * lev + b, col, skip=("-z", "+z"))
        for lev in range(1, LEVELS + 1):
            if u < 86:
                zz = float(quota0(u)) + STOREY * lev - SOLAIO
                m.box(CEM, u - 0.17, u + 0.17, 0.3 if not SCALE[0] < u < SCALE[2] else SCALE[3], W - 0.3, zz - 0.2, zz + 0.05, (232, 228, 220), skip=("+z", "-v", "+v"))


def _segni(m, d, A):
    """The bays, the arrows and the lit tubes of every floor."""
    for lev in range(LEVELS + 1):
        q = piano(lev)
        for a, n in ((9.4, 12), (57.0, 11)):
            sf.stalli(d, (a, 0.3), (1, 0), n, q, depth=4.5, close=False)
        sf.stalli(d, (15.0, 13.3), (1, 0), 25, q, depth=4.3, skew=1.4, both=True)
        for u in (24.0, 50.0, 76.0):
            sf.freccia(d, (u, 6.9), (-1, 0), q)
            sf.freccia(d, (u - 3, 19.6), (1, 0), q)
        sf.freccia(d, (11.6, 15.6), (0, 1), q, 2.4)
        sf.zebra(d, (48.0, 5.2), (48.0, 8.6), q, 2.4)
        if lev < LEVELS:
            up = piano(lev + 1)
            for u in np.arange(17.0, 86.0, 7.5):
                for v in (6.8, 19.4):
                    sf.neon(d, (u, v), (1, 0), float(up(u, v)) - SOLAIO - 0.01)
            for v in (4.0, 9.0) if lev == 0 else (4.0,):
                sf.neon(d, (6.0, v), (0, 1), float(up(6.0, v)) - SOLAIO - 0.01)


def _scale(m, d, A, z):
    """The house of stairs and lifts: concrete, a strip of windows, a door on every floor."""
    u0, v0, u1, v1 = SCALE
    z0, z1 = float(quota0(48.0)) - 0.8, 278.7
    P = [(u0, v0 - 0.6), (u1, v0 - 0.6), (u1, v1), (u0, v1)]
    sf.blocco(m, P, z0, z1, (238, 234, 226))
    for s in k.sides(P):
        c.coping(m, s, z1 - 0.02, z1 + 0.25, (120, 124, 128), 0.3, 0.05)
    front = next(s for s in k.sides(P) if s.n[1] < -0.9)
    back = next(s for s in k.sides(P) if s.n[1] > 0.9)
    for i in range(4):
        zz = float(quota0(48.0)) + STOREY * i
        x = back.L * 0.42
        back.fill(d, A, "porta", box(x - 0.95, zz + 0.05, x + 0.95, zz + 2.2), 0.03)
        back.fill(d, A, f"piano{i}", box(x + 1.5, zz + 0.7, x + 2.6, zz + 1.8), 0.03)
        if i:
            front.fill(d, A, "scale", box(1.0, zz + 0.4, 5.4, zz + 2.3), 0.03)
    g = z(*front.uv(8.0, 0.6))
    front.fill(d, A, "porta", box(7.2, g + 0.05, 10.0, g + 2.45), 0.04)
    bx(m, front, 6.6, 10.6, g + 2.7, g + 2.85, (60, 64, 68), 1.6, 0.0)
    c.insegna(m, d, A, front, 7.0, 275.9, 11.6, 1.7, "autosilo", 0.16)


def _pensiline(m, d, z):
    """The two shelters over the pavement by the road: posts and beams of wood, white sloping sheets."""
    wood = (150, 110, 74)
    for a, b in ((25.6, 38.6), (57.4, 70.8)):
        n = 5
        for i in range(n + 1):
            u = a + (b - a) * i / n
            g = z(u, -2.6)
            m.box(METAL, u - 0.07, u + 0.07, -2.75, -2.61, g - 0.3, g + 2.6, wood, skip=("-z",))
            m.box(METAL, u - 0.05, u + 0.05, -3.2, -0.05, g + 2.6, g + 2.78, wood)
        zz = z((a + b) / 2, -2.0) + 2.78
        for v in (-2.7, -1.5, -0.4):
            m.box(METAL, a - 0.3, b + 0.3, v - 0.05, v + 0.05, zz, zz + 0.14, wood)
        for i in range(n):
            if i == 2:
                continue
            u0, u1 = a + (b - a) * i / n + 0.05, a + (b - a) * (i + 1) / n - 0.05
            q = [(u0, -3.3, zz + 0.2), (u1, -3.3, zz + 0.2), (u1, -0.1, zz + 0.5), (u0, -0.1, zz + 0.5)]
            for sg in (1, -1):
                m.face(METAL, *q, (0, -0.1 * sg, sg), (236, 236, 232))


def _cartelli(m, d, A, z):
    """The signs at the way in, at the way out, on the front."""
    front = lato((0.0, 0.0), (L, 0.0))
    zz = float(quota0(76.0)) + STOREY * 2 + 0.12
    c.insegna(m, d, A, front, 76.0, zz - 0.35, 9.0, 1.1, "autosilo", 0.12)
    for u, v, cell, n in ((92.6, -1.9, "entrata", 1), (-2.6, 2.1, "uscita", -1)):
        g = z(u, v)
        k.tube(m, [(u, v, g - 0.3), (u, v, g + 3.6)], 0.06, (130, 134, 138), 8)
        s = lato((u, v - 0.55), (u, v + 0.55)) if n > 0 else lato((u, v + 0.55), (u, v - 0.55))
        bx(m, s, 0, s.L, g + 2.2, g + 3.6, (20, 60, 150), 0.1, 0.03)
        s.fill(d, A, cell, box(0.02, g + 2.22, s.L - 0.02, g + 3.58), 0.11)


def _bordo_terreno(m):
    """The terrain inside is opened: what is left of its squares round the building, drawn again at the ground's own height."""
    root = sf.ROOT[0]
    SQUARES.clear()
    if root is None:
        return
    ter = tunnels.Terrain(os.path.join(root, "levels", LEVEL_NAME))
    G = lambda u, v: np.array([sf.quota(SILO)(a, b) for a, b in zip(np.ravel(u), np.ravel(v))]).reshape(np.shape(u))
    cells = [pa.Cell(p, terreno(lambda a, b: float(G(a, b)))) for g in [pianta(), *fuori()] for p in sk._polys(g)]
    SQUARES[:] = pa.open_ground(ter, SILO, cells)
    base = tunnels.ground_colours(root, ter)
    for t in pa.rim(ter, SILO, cells, SQUARES):
        x, y = t[:, :2].mean(0)
        r, q = int((y - ter.y0) // ter.sq), int((x - ter.x0) // ter.sq)
        col = (150, 148, 142) if base is None else tuple(int(TEX_MEAN * e) for e in np.clip(base(np.array([ter.lay[r, q]]), np.array([r]), np.array([q]))[0], 0, 1.3))   # on a white texture
        m.tri(sk.STONE_M, list(t), (0, 0, 1), [(e[0], e[1]) for e in t], col)


def after(root, group):
    """The old paving and walls inside cut, the terrain opened, the lights under the ceilings."""
    lv = f"levels/{LEVEL_NAME}"
    D = []
    for g in [pianta(), *fuori()]:
        k_ = sotto.Deck(g, quota0_uv)
        k_.hi, k_.lo, k_.close = 9.0, 1.5, False
        D.append(k_)
    sotto.clear(root, lv, SILO, D, group, terrain=False)
    ter = tunnels.Terrain(os.path.join(root, lv))
    for r, q in SQUARES:
        ter.lay[r, q] = 255
    ter.save()
    f = os.path.join(root, lv, "main", "MissionGroup", "props", group, "items.level.json")
    rows = open(f, encoding="utf-8").read()
    n = 0
    for lev in range(LEVELS):
        for u, v in ((20.0, 6.8), (45.0, 6.8), (70.0, 6.8), (32.0, 19.0), (58.0, 19.0), (82.0, 17.0)):
            p = SILO.W(u, v, float(quota0(u)) + STOREY * (lev + 1) - SOLAIO - 0.2)
            o = dict(tunnels.tunnel_light(p), range=12.0, intensity=900.0, color=[1.0, 0.96, 0.88, 1.0], __parent=group)
            rows += json.dumps(o, separators=(",", ":")) + "\n"
            n += 1
    sotto._replace(f, rows.encode("utf-8"))
    print(f"{group}: {len(SQUARES)} terrain squares opened, {n} lights", flush=True)


def quota0_uv(u, v):
    return quota0(u)


CONTORNO = list(shapely.geometry.polygon.orient(pianta()).exterior.coords)[:-1]
# OpenStreetMap's outline (frame PIANTA) of the block that the level had there
VECCHIO = [(175.0, 123.5), (227.5, 51.9), (229.6, 47.2), (230.0, 42.7), (227.3, 38.6), (225.2, 37.1), (220.2, 38.1), (213.9, 37.1), (209.2, 42.6), (207.6, 41.1), (157.4, 111.1), (162.4, 114.6),
           (160.6, 119.2), (161.3, 122.8), (163.3, 126.0), (165.1, 127.4), (168.6, 128.2), (172.0, 126.5)]
BUILDINGS = [("Autosilo", CONTORNO, 262.0, 300.0, silo, SILO),
             ("Pensilina", [(24.0, -4.0), (72.0, -4.0), (72.0, 0.0), (24.0, 0.0)], 262.0, 300.0, lambda m, d, A, z: None, SILO),
             ("VecchioSilo", VECCHIO, 255.0, 300.0, lambda m, d, A, z: None),
             ("VecchioAngolo", [(151.0, 109.0), (163.0, 109.0), (163.0, 121.0), (151.0, 121.0)], 263.0, 300.0, lambda m, d, A, z: None)]
PLAIN = ("Pensilina",)


# ------------------------------------------------------------------ pictures
def _cartello(kind):
    im = Image.new("RGBA", (150, 190), (16, 62, 156, 255))
    q = ImageDraw.Draw(im)
    q.rectangle([4, 4, 145, 185], outline=(255, 255, 255), width=3)
    q.text((75, 58), "P" if kind == "ENTRATA" else "U", font=k.font(INTER_BL, 92), fill=(255, 255, 255), anchor="mm")
    q.text((75, 124), kind, font=k.font(INTER_B, 25), fill=(255, 255, 255), anchor="mm")
    q.text((75, 160), "max 2.0 m" if kind == "ENTRATA" else "Ciao!", font=k.font(INTER_B, 22), fill=(255, 220, 60), anchor="mm")
    return im


def textures():
    rng = np.random.default_rng(1975)

    def fill(A, rng):
        A.put("autosilo", c.scritta("AUTOSILO Serfontena", 900, 124, (240, 240, 236), (30, 32, 36), 76, INTER_BL))
        A.put("entrata", _cartello("ENTRATA"))
        A.put("uscita", _cartello("USCITA"))
        for i, col in enumerate(((30, 110, 190), (40, 150, 80), (226, 120, 30), (190, 36, 48))):
            A.put(f"piano{i}", c.scritta(str(i), 110, 110, col, (255, 255, 255), 84, INTER_BL))
        A.put("scale", ck.curtain_cell(260, 120, rng, frame=(90, 94, 98), mull=5, base=(60, 72, 82), sky=54))
        c.negozi(A, rng)
    A = c.atlante(rng, fill)
    return sf.files_of(A, rng), A
