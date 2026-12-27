"""The yard in front of the Serfontana shopping centre (serfontana.py): the five footbridges from the plaza over the lane of the
car park, the glass shelters of the shopping trolleys, the green bays where electric cars charge, the white canopy of the old
filling station, the lamps with their light at night, the flags. Places from swisstopo's orthophoto and surface model.

The level's ground under the footbridges lies up to 1.8 m higher than the real lane (the build smoothed the steps between the
plaza and the car park), and the build had walled the bridges up to the deck: nobody could drive along that lane. The new decks
stand on piers and rise 0.6 m over the lane, so that 2.3 m stay free under them.
"""
import json
import os

import aree_a2_kit as a2
import cadenazzo_kit as k
import lugano_sud_kit as c
import numpy as np
import serfontana_kit as sf
import shapely
import stazioni_kit as sk
import stazioni_sotto as sotto
import tunnels
from breno import Ground
from cadenazzo_kit import bx
from case_kit import INTER_BL
from config import LEVEL_NAME
from lugano_sud_kit import CUT, METAL
from PIL import Image, ImageDraw
from serfontana_kit import CEM, GRIGIO, PIANTA, SCURO, WHITE
from stazioni_kit import Side

# ------------------------------------------------------------------ the footbridges
PONTI = [((62.3, -27.9), (76.6, -47.6)), ((91.6, -24.5), (105.6, -43.8)), ((121.0, -21.4), (134.9, -40.7)), ((150.2, -18.1), (164.5, -37.7)), ((179.6, -14.6), (193.5, -33.9))]
LARGO, SPESSO = 2.3, 0.32
CREMA = (240, 235, 216)                             # the steel of the renovation
VIA = (3.0, 20.0)                                   # the lane and its bays lie between these metres along each bridge
SPALLA = 256.05                                     # the deck there
FINE = 34.0                                         # where the deck comes down to the planted strip
PILE = (3.0, 20.0, 27.0)


def asse(i):
    a, b = (np.array(p) for p in PONTI[i])
    return a, (b - a) / np.hypot(*(b - a))


def pianta_ponte(i, grow=0.0):
    a, t = asse(i)
    return shapely.LineString([a - t * 1.5, a + t * FINE]).buffer(LARGO / 2 + grow, cap_style="flat")


def quota_ponte(i, z):
    """z(s) of the deck, s metres from the plaza: up to the lane, level over it, down to the strip."""
    a, t = asse(i)
    g0, g1 = float(z(*(a - t * 1.5))) + 0.05, float(z(*(a + t * FINE))) + 0.05
    return lambda s: float(np.interp(s, (-1.5, VIA[0], (VIA[0] + VIA[1]) / 2, VIA[1] - 2.0, FINE), (g0, SPALLA, SPALLA + 0.06, SPALLA, g1)))


def ponte(i):
    def draw(m, d, A, z):
        a, t = asse(i)
        s = Side(a, a + t)
        h = quota_ponte(i, z)
        S = [-1.5, 0.0, 1.5, 3.0, 7.0, 11.5, 15.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, FINE]
        w = LARGO / 2
        for p, q in zip(S[:-1], S[1:]):
            zp, zq = h(p), h(q)
            m.face(sf.SOL, s.P(p, zp, w), s.P(q, zq, w), s.P(q, zq, -w), s.P(p, zp, -w), (0, 0, 1), WHITE, 10.0)
            m.face(CEM, s.P(p, zp - SPESSO, w), s.P(q, zq - SPESSO, w), s.P(q, zq - SPESSO, -w), s.P(p, zp - SPESSO, -w), (0, 0, -1), SCURO, 5.0)
            for o, sg in ((w, 1), (-w, -1)):
                foot = [x - SPESSO if x - SPESSO - g > 0.5 else min(g, x - SPESSO) - 0.4 for x, g in ((zp, z(*s.uv(p, o))), (zq, z(*s.uv(q, o))))]
                if p < VIA[0] - 0.1 or max(foot[0] - zp, foot[1] - zq) < -SPESSO - 0.05:          # the abutments: walls down to the ground
                    foot = [min(x - SPESSO, z(*s.uv(e, o)) - 0.4) for x, e in ((zp, p), (zq, q))]
                m.face(CEM, s.P(p, foot[0], o), s.P(q, foot[1], o), s.P(q, zq, o), s.P(p, zp, o), (*(sg * s.n), 0), GRIGIO, 5.0)
        e = VIA[0]                                  # the face of the abutment towards the lane
        m.face(CEM, s.P(e, z(*s.uv(e)) - 0.6, -w), s.P(e, z(*s.uv(e)) - 0.6, w), s.P(e, h(e) - SPESSO + 0.02, w), s.P(e, h(e) - SPESSO + 0.02, -w), (*s.d, 0), GRIGIO, 5.0)
        for x in PILE[1:]:
            if h(x) - SPESSO - z(*s.uv(x)) > 0.4:
                P = [s.uv(x - 0.2, -0.8), s.uv(x + 0.2, -0.8), s.uv(x + 0.2, 0.8), s.uv(x - 0.2, 0.8)]
                sf.blocco(m, P, z(*s.uv(x)) - 0.5, h(x) - SPESSO + 0.02, GRIGIO, top=False)
        for o in (w - 0.08, -w + 0.08):
            X = np.linspace(-1.5, FINE, 18)
            up = lambda x, e: (*s.uv(x, o), h(x) + e)
            for e, r in ((1.08, 0.045), (0.12, 0.03)):
                k.tube(d if e < 1 else m, [up(x, e) for x in X], r, CREMA, 6)
            for x0, x1 in zip(X[:-1], X[1:]):                                      # posts and slanting bars, like a truss
                k.tube(d, [up(x0, -0.05), up(x0, 1.08)], 0.03, CREMA, 6)
                k.tube(d, [up(x0, 0.12), up((x0 + x1) / 2, 1.06)], 0.02, CREMA, 5)
                k.tube(d, [up((x0 + x1) / 2, 1.06), up(x1, 0.12)], 0.02, CREMA, 5)
        for sg in (1, -1):                          # the height signs on the sides of the deck, over the lane
            q = Side(s.uv(9.0, sg * (w + 0.0)), s.uv(10.0, sg * w))
            if q.n @ s.n * sg < 0:
                q = Side(q.b, q.a)
            q.fill(d, A, "altezza", shapely.box(0.15, SPALLA - 0.32, 0.85, SPALLA + 0.38), 0.07, CUT)
    return draw


# ------------------------------------------------------------------ the trolley shelters: middle, direction, length
CARRELLI = [((67.0, -21.4), (0.42, 0.9)), ((87.6, -19.4), (-0.42, 0.9)), ((97.2, -19.4), (0.42, 0.9)), ((116.2, -16.4), (-0.42, 0.9)), ((126.4, -16.0), (0.42, 0.9)), ((156.0, -13.4), (0.35, 0.93)),
            ((113.4, -64.2), (0.6, -0.8)), ((133.0, -66.6), (1.0, 0.0)), ((143.4, -64.4), (0.6, -0.8)), ((160.4, -62.6), (1.0, 0.0)), ((210.6, -117.6), (0.5, 0.87))]


def carrelli(p, t):
    """A shelter of bent glass on a steel frame, two rows of trolleys pushed together in it."""
    def draw(m, d, A, z):
        t_ = np.array(t, float) / np.hypot(*t)
        s = Side(np.array(p) - t_ * 2.6, np.array(p) + t_ * 2.6)
        q = [s.uv(x, o) for x, o in ((0, -1.2), (s.L, -1.2), (s.L, 1.2), (0, 1.2))]
        g = [z(*e) for e in q]
        top = max(g) + 0.1
        sf.blocco(m, q, min(g) - 0.3, top, (206, 202, 192))
        arch = [(1.15, 0.0), (1.15, 1.75), (0.95, 2.1), (0.5, 2.32), (0.0, 2.38), (-0.5, 2.32), (-0.95, 2.1), (-1.15, 1.75), (-1.15, 0.0)]
        for x in (0.1, s.L / 2, s.L - 0.1):
            k.tube(m, [(*s.uv(x, o), top + h) for o, h in arch], 0.035, (176, 182, 186), 6)
        for o, h in (arch[1], arch[4], arch[7]):
            k.tube(m, [(*s.uv(0.1, o), top + h), (*s.uv(s.L - 0.1, o), top + h)], 0.028, (176, 182, 186), 6)
        for (o0, h0), (o1, h1) in zip(arch[1:-2], arch[2:-1]):
            n = np.array([h0 - h1, o0 - o1])
            n = (*(s.n * -n[0] * np.sign(o1 - o0)), abs(n[1])) if abs(h0 - h1) > 1e-6 else (0, 0, 1)
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
            for sg in (1, -1):
                d.face("mp_kit_tenda", s.P(0.1, top + h0, o0), s.P(s.L - 0.1, top + h0, o0), s.P(s.L - 0.1, top + h1, o1), s.P(0.1, top + h1, o1), tuple(sg * e for e in n),
                       (186, 206, 206), uvs=uv)
        for sg in (1, -1):
            w = Side(s.uv(0.1, sg * 1.13), s.uv(s.L - 0.1, sg * 1.13))
            for e, r in ((w, 1), (Side(w.b, w.a), -1)):
                e.fill(d, A, "carrello", shapely.box(0.1, top + 0.02, e.L - 0.3, top + 1.05), -0.35 * sg * r, CUT)
        for o in (0.55, -0.55):
            sg = Side(s.uv(0.4, o), s.uv(s.L - 0.5, o))
            sg.box(d, 0.1, sg.L - 0.1, top + 0.34, top + 0.38, (130, 136, 140), 0.24, -0.24, METAL)
        e = Side(s.uv(s.L - 0.05, 0.5), s.uv(s.L - 0.05, -0.5))
        for w in (e, Side(e.b, e.a)):
            w.fill(d, A, "carrelli", shapely.box(0.0, top + 1.72, e.L, top + 2.12), 0.03)
    return draw


def pianta_carrelli(p, t):
    t_ = np.array(t, float) / np.hypot(*t)
    return list(shapely.LineString([np.array(p) - t_ * 2.7, np.array(p) + t_ * 2.7]).buffer(1.3, cap_style="flat").exterior.coords)[:-1]


# ------------------------------------------------------------------ the bays of the electric cars
EV = [(88.8, -51.8), (119.8, -95.0)], 4.6, 12      # the west edge, how deep to the east, how many


def ricarica(m, d, A, z):
    (a, b), depth, n = EV
    s = Side(b, a)                                  # its outside looks east, over the bays
    if s.n[0] < 0:
        s = Side(a, b)
    w = s.L / n
    H = lambda p: (*p, z(*p) + 0.028)
    for i in range(n):
        x0, x1 = i * w + 0.08, (i + 1) * w - 0.08
        for y0, y1 in zip((0.35, 1.8, 3.2), (1.8, 3.2, depth)):         # it follows the ground
            d.face(sk.STONE_M, H(s.uv(x0, y0)), H(s.uv(x1, y0)), H(s.uv(x1, y1)), H(s.uv(x0, y1)), (0, 0, 1), (46, 160, 82))
        q = [s.uv(x, y) for x, y in ((x1 - 0.7, 1.4), (x1 - 0.7, 3.4), (x0 + 0.7, 3.4), (x0 + 0.7, 1.4))]
        up = [(e[0], e[1], z(*e) + 0.045) for e in q]
        uv = A.uv("ev")
        d.face(CUT, *up, (0, 0, 1), WHITE, uvs=[uv[1], uv[0], uv[3], uv[2]])
        if i % 2 == 0:
            p = s.uv((i + 1) * w, 0.0)
            a2.colonnina(m, d, A, p, s.n, max(z(*p), z(*s.uv((i + 1) * w, 0.4))) + 0.02, "carica", 0.7, 1.95)
            for sg in (-1, 1):
                a2.paletto(m, *s.uv((i + 1) * w + sg * 0.8, 0.35), z(*s.uv((i + 1) * w, 0.35)), 0.8, (222, 60, 40))
    p = s.uv(s.L + 1.0, 0.0)
    c.totem(m, d, A, tuple(p), tuple(p + s.n * 2.4), z(*p), [(1.1, 1.2, "ricarica", 1.0)])


# ------------------------------------------------------------------ the old filling station
TETTOIA = [(170.0, -110.4), (180.0, -109.6), (196.2, -132.2), (186.2, -133.2)]


def tettoia(m, d, A, z):
    P = k.ccw(TETTOIA)
    zc, zt = 254.25, 254.95
    d.poly_flat(sk.RIB, P, zc, False, (236, 238, 236))
    m.poly_flat(METAL, P, zt - 0.12, True, (214, 212, 204))
    a2.fascia(m, P, [((0.0, zc), (0.0, zt - 0.22), (240, 240, 236)), ((0.0, zt - 0.22), (0.06, zt - 0.16), (182, 118, 104)), ((0.06, zt - 0.16), (0.06, zt), (182, 118, 104))])
    a, b, e, f = (np.array(p) for p in TETTOIA)
    for q in (0.1, 0.37, 0.63, 0.9):
        for w in (0.22, 0.78):
            p = (a + (f - a) * q) * (1 - w) + (b + (e - b) * q) * w
            g = z(*p)
            a2.pilastro(m, tuple(p), g, zc + 0.02, (236, 236, 232), 0.34)
            m.box(CEM, p[0] - 0.42, p[0] + 0.42, p[1] - 0.42, p[1] + 0.42, g - 0.3, g + 0.18, GIALLO_CORDOLO, skip=("-z",))
    for r, q in ((Side(a, b), "tetto_a"), (Side(e, f), "tetto_a")):
        for s in (r, Side(r.b, r.a)):
            if s.n @ (np.array(P).mean(0) - s.a) < 0:
                s.fill(d, A, q, shapely.box(s.L / 2 - 1.9, zc + 0.03, s.L / 2 + 1.9, zt - 0.23), 0.02)


GIALLO_CORDOLO = (238, 200, 40)

# ------------------------------------------------------------------ lamps along the planted strips, and flags at the way in
LAMPIONI = [((118.0, -58.5), 1), ((133.5, -80.5), 1), ((147.5, -58.5), 1), ((162.5, -80.0), 1), ((178.0, -59.0), 1), ((194.5, -82.0), 1), ((211.5, -106.0), 1), ((208.5, -55.0), 1),
            ((225.0, -78.0), 1), ((88.5, -56.0), 0), ((108.0, -87.0), 0)]
LUNGO = np.array([0.587, -0.81])                    # the strips run that way
ALTO = 8.5
BANDIERE = [((52.0, -23.5), "b_serfontena"), ((54.5, -23.2), "b_mmn"), ((57.0, -22.9), "b_serfontena")]


def lampioni(m, d, A, z):
    out = np.array([-LUNGO[1], LUNGO[0]])
    for p, two in LAMPIONI:
        k.lamp(m, d, *p, z(*p), ALTO, tuple(out), 1.5, two=bool(two))
    for p, cell in BANDIERE:
        c.bandiera(m, d, A, *p, z(*p), 7.5, cell)


SCALINATA = (135.5, -18.6), (0.13, -0.99), 3.0       # the head of the stairs from the plaza down to the car park, their way, their width


def scalinata(m, d, A, z):
    """Concrete steps in the green bank between two of the bridges."""
    p, t, w = SCALINATA
    s = Side(p, np.array(p) + np.array(t))
    z0 = z(*s.uv(-0.6)) + 0.03
    L = next(x for x in np.arange(1.0, 12.0, 0.1) if z0 - z(*s.uv(x)) <= x * 0.5)          # where the flight meets the ground
    n = max(3, int(round((z0 - z(*s.uv(L))) / 0.16)))
    r, e = (z0 - z(*s.uv(L)) - 0.02) / n, L / n
    bx(m, s, -1.0, 0.0, z0 - 0.6, z0, GRIGIO, w / 2, -w / 2, CEM)
    m.face(CEM, s.P(-1.0, z0, w / 2), s.P(0, z0, w / 2), s.P(0, z0, -w / 2), s.P(-1.0, z0, -w / 2), (0, 0, 1), GRIGIO, 5.0)
    top = []
    for i in range(n):                              # never under the bank, which bulges between head and foot
        g = max(z(*s.uv(x, o)) for x in (i * e, (i + 0.5) * e, (i + 1) * e) for o in (-w / 2, 0, w / 2))
        top.append(min(top[-1] if top else z0, max(z0 - (i + 1) * r, g + 0.05)))
        sf.blocco(m, [s.uv(i * e, -w / 2), s.uv((i + 1) * e, -w / 2), s.uv((i + 1) * e, w / 2), s.uv(i * e, w / 2)], z(*s.uv(L)) - 0.6, top[-1])
    for o in (w / 2 - 0.1, -w / 2 + 0.1):
        P = [(*s.uv(x, o), h + 0.95) for x, h in ((-0.8, z0), (0.0, z0), (L * 0.5, top[n // 2]), (L, top[-1]))]
        k.tube(m, P, 0.03, CREMA, 6)
        for q in P:
            k.tube(d, [(q[0], q[1], q[2] - 1.1), q], 0.028, CREMA, 6)


# the lane between the low western part of the car park and the rest: a bank of 1.7 m stood there, hidden by the old bridge's walls
RACCORDO, CORSIA = [(61.2, -50.0), (60.6, -43.5), (63.2, -38.6), (69.6, -35.2), (77.0, -33.4)], 5.4


def linea_raccordo():
    return np.array(c.liscia([(u, v, 0.0) for u, v in RACCORDO], 5))[:, :2]


def pianta_raccordo(grow=0.0):
    return shapely.LineString(linea_raccordo()).buffer(CORSIA / 2 + grow, cap_style="flat")


def raccordo(m, d, A, z):
    G = Ground(sf.ROOT[0], f"levels/{LEVEL_NAME}")
    z = lambda u, v: G(u + sf.O[0], v + sf.O[1])            # the bare ground: the paving read by the kit has the old path over the bridge
    P = linea_raccordo()
    T = np.gradient(P, axis=0)
    T /= np.hypot(*T.T)[:, None]
    q = np.stack([-T[:, 1], T[:, 0]], 1) * CORSIA / 2
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    g = np.array([max(z(*(p + e * k_)) for k_ in (-1, -0.5, 0, 0.5, 1)) for p, e in zip(P, q)]) + 0.04
    # flat on the ground as far as the car park's lane goes (tlm_7851 ends there), then an even slope up the bank
    i, j = np.argmin(np.hypot(*(P - (62.6, -38.4)).T)), np.argmin(np.abs(P[:, 0] - 71.5))
    h = np.maximum(g, np.interp(s, (s[i], s[j]), (g[i], g[j]), left=0.0, right=0.0))
    for _ in range(3):                                                          # no step in it
        h[1:-1] = np.maximum(g[1:-1], (h[:-2] + 2 * h[1:-1] + h[2:]) / 4)
    a2.soletta(m, [(*(p + e), y) for p, e, y in zip(P, q, h)], [(*(p - e), y) for p, e, y in zip(P, q, h)], 1.9)


BUILDINGS = [*[(f"Ponte{i}", list(pianta_ponte(i).exterior.coords)[:-1], 251.0, 262.0, ponte(i)) for i in range(len(PONTI))],
             *[(f"Carrelli{i}", pianta_carrelli(*e), 249.0, 260.0, carrelli(*e)) for i, e in enumerate(CARRELLI)],
             ("Ricarica", [(88.0, -51.2), (92.4, -48.4), (124.4, -92.6), (120.0, -96.0)], 249.0, 258.0, ricarica),
             ("Tettoia", TETTOIA, 249.0, 260.0, tettoia),
             ("Scalinata", [(133.5, -17.6), (137.0, -17.2), (138.0, -23.8), (134.4, -24.2)], 249.0, 260.0, scalinata),
             ("Raccordo", list(pianta_raccordo().exterior.coords)[:-1], 249.0, 255.0, raccordo),
             ("Lampioni", [(118.0, -59.0), (118.6, -59.0), (118.6, -58.4), (118.0, -58.4)], 249.0, 262.0, lampioni)]
PLAIN = tuple(b[0] for b in BUILDINGS if b[0] != "Tettoia")


def after(root, group):
    """The light of the lamps, only at night like the street lamps of the level."""
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "props", group, "items.level.json")
    rows = open(f, encoding="utf-8").read()
    z = sf.quota(PIANTA)
    for (u, v), _ in LAMPIONI:
        o = dict(tunnels.tunnel_light(PIANTA.W(u, v, z(u, v) + ALTO)), range=34.0, innerAngle=120.0, outerAngle=165.0, intensity=7000.0, brightness=1.2, color=[1.0, 0.86, 0.68, 1.0],
                 isEnabled=False, nightLight="1", __parent=group)
        rows += json.dumps(o, separators=(",", ":")) + "\n"
    sotto._replace(f, rows.encode("utf-8"))
    print(f"{group}: {len(LAMPIONI)} night lights", flush=True)


# ------------------------------------------------------------------ pictures
def _carrello(w=640, h=128):
    """A row of trolleys pushed into each other, from the side: wire baskets, orange handles, wheels."""
    im = Image.new("RGBA", (w, h), (150, 156, 160, 0))
    q = ImageDraw.Draw(im)
    for i in range(17):
        x = 10 + i * 32
        q.line([(x, 24), (x + 92, 34)], fill=(196, 202, 206, 255), width=4)
        q.line([(x, 24), (x + 18, 84)], fill=(196, 202, 206, 255), width=4)
        q.line([(x + 18, 84), (x + 92, 80)], fill=(176, 182, 186, 255), width=4)
        q.line([(x + 92, 34), (x + 92, 80)], fill=(196, 202, 206, 255), width=3)
        for j in range(1, 5):
            q.line([(x + 4 * j, 24 + 12 * j), (x + 92, 34 + 9 * j)], fill=(166, 172, 176, 255), width=2)
        q.line([(x + 18, 84), (x + 8, 108), (x + 88, 108)], fill=(150, 156, 160, 255), width=4)
        q.rectangle([x - 8, 16, x + 8, 25], fill=(238, 120, 24, 255))
        for e in (x + 12, x + 86):
            q.ellipse([e - 7, 108, e + 7, 122], fill=(38, 38, 40, 255))
    return im


def _ev():
    im = Image.new("RGBA", (200, 200), (240, 242, 238, 0))
    q = ImageDraw.Draw(im)
    b = (240, 242, 238, 255)
    q.rounded_rectangle([24, 92, 176, 138], 14, fill=b)
    q.polygon([(52, 94), (72, 60), (132, 60), (152, 94)], fill=b)
    q.polygon([(66, 90), (78, 68), (98, 68), (98, 90)], fill=(0, 0, 0, 0)), q.polygon([(106, 90), (106, 68), (126, 68), (138, 90)], fill=(0, 0, 0, 0))
    for x in (60, 140):
        q.ellipse([x - 17, 122, x + 17, 156], fill=b), q.ellipse([x - 7, 132, x + 7, 146], fill=(0, 0, 0, 0))
    q.line([(100, 14), (100, 44)], fill=b, width=7), q.line([(90, 8), (90, 22)], fill=b, width=6), q.line([(110, 8), (110, 22)], fill=b, width=6)
    q.text((100, 180), "AUTO", font=k.font(INTER_BL, 34), fill=b, anchor="mm")
    return im


def _altezza():
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    q = ImageDraw.Draw(im)
    q.ellipse([2, 2, 125, 125], fill=(204, 20, 30, 255)), q.ellipse([18, 18, 109, 109], fill=(250, 250, 248, 255))
    q.text((64, 64), "2.2m", font=k.font(INTER_BL, 32), fill=(20, 20, 20, 255), anchor="mm")
    return im


def _stendardo(text, bg, fg):
    im = Image.new("RGBA", (420, 106), (*bg, 255))
    ImageDraw.Draw(im).text((210, 53), text, font=k.font(INTER_BL, 60), fill=(*fg, 255), anchor="mm")
    return im.rotate(90, expand=True)


def textures():
    rng = np.random.default_rng(1976)

    def fill(A, rng):
        A.put("carrello", _carrello())
        A.put("carrelli", c.scritta("CARRELLI", 260, 104, (240, 122, 20), WHITE, 44, INTER_BL))
        A.put("ev", _ev())
        A.put("altezza", _altezza())
        A.put("carica", a2.carica("RICARICA", (30, 120, 60)))
        A.put("ricarica", c.scritta("AUTO ELETTRICHE\n12 posti", 330, 158, (30, 130, 66), WHITE, 34, INTER_BL))
        A.put("tetto_a", c.scritta("SERFONTENA PARK", 520, 60, (240, 240, 236), (40, 42, 48), 42, INTER_BL))
        A.put("b_serfontena", _stendardo("Serfontena", (22, 22, 24), (244, 206, 24)))
        A.put("b_mmn", _stendardo("MMN MIGRUS", (240, 122, 20), WHITE))
        c.negozi(A, rng)
    A = a2.atlante(rng, fill)
    return sf.files_of(A, rng), A
