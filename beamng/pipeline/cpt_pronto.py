"""The emergency centre (fire brigade and police, Via alla Morettina 9, Livio Vacchini 1995-98) and the ambulance station
beside it (Studio Vacchini 2011) by hand. The centre from the free street photos of 2024: two ends of exposed concrete with
twelve ribs and the big faded blue disc, the long sides behind tilted dark glass slats, the chamfered concrete rooms on the
roof; the station from its written description (glass slats along the sides, metal sheets and gates at the ends, a roof full
of solar panels) and the aerial photo. Outlines and heights: the survey."""

import cadenazzo_kit as k
import case_kit as ck
import cpt_kit as c
import da_renato as dr
import numpy as np
from case_kit import INTER_BL
from PIL import Image, ImageDraw
from shapely.geometry import box
from stazioni_kit import METAL, Side

STONE = "mp_kit_sasso"
CPI_F = c.frame((105.6, 92.2), (105.6 + 0.919, 92.2 - 0.394))
W, L = 22.6, 55.3
END, HIGH, MID = 8.6, 221.35, 217.9
BETON = (172, 167, 157)
AMB_F = c.frame((150.9, 83.2), (150.9 + 0.918, 83.2 - 0.396))
AW, AL = 20.3, 44.3
CPI_P = [(0, 0), (W, 0), (W, L), (0, L)]
AMB_P = [(0, 0), (AW, 0), (AW, AL), (0, AL)]


def slats(m, d, A, s, a, b, z0, z1, cell="scaglie", pitch=0.74, o0=0.28, o1=0.92, tile=6.9):
    """Rows of glass slats before a facade, their lower edge out, with the frame that carries them."""
    n = int(round((z1 - z0) / pitch))
    h = (z1 - z0) / n
    q = max(1, int(round((b - a) / tile)))
    t = (b - a) / q
    u0, v0, u1, v1 = A.uv(cell)[0] + A.uv(cell)[2]
    nn = s._world(m, (0, o1 - o0, 0)) + np.array([0, 0, 0.0])
    for i in range(n):
        z = z0 + i * h
        for j in range(q):
            x0, x1 = a + j * t, a + (j + 1) * t
            P = [m.F.W(*s.P(x0, z, o1)), m.F.W(*s.P(x1, z, o1)), m.F.W(*s.P(x1, z + h + 0.1, o0)), m.F.W(*s.P(x0, z + h + 0.1, o0))]
            nn = np.cross(P[1] - P[0], P[3] - P[0])
            m.quad("mp_kit_atlas", P, nn, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (255, 255, 255))
        s.box(d, a, b, z - 0.03, z + 0.03, (96, 116, 132), o1 + 0.015, o1 - 0.03, METAL)
        for x, sg in ((a, -1), (b, 1)):                    # the slats' ends
            T = [m.F.W(*s.P(x, z, o1)), m.F.W(*s.P(x, z + h, o0)), m.F.W(*s.P(x, z, o0))]
            m.tri(METAL, T, s._world(m, (sg, 0, 0)), [(0, 0)] * 3, (52, 66, 76))
    for x in np.linspace(a, b, q + 1):
        s.box(d, max(a, x - 0.05), min(b, x + 0.05), z0 - 0.1, z1, (70, 84, 94), o0 + 0.05, 0.0, METAL)
    c.slant(m, METAL, [s.P(a, z0, 0.0), s.P(b, z0, 0.0), s.P(b, z0, o1), s.P(a, z0, o1)], (48, 58, 66), up=-1)
    c.slant(m, METAL, [s.P(a, z1 + 0.1, 0.0), s.P(b, z1 + 0.1, 0.0), s.P(b, z1 + 0.1, o0), s.P(a, z1 + 0.1, o0)], (120, 128, 134))


def centro(m, d, A, z):
    S = c.sides(CPI_P)
    g = 202.2
    for i in (0, 2):                                     # the two concrete ends
        s = S[i]
        doors = [box(s.L / 2 - 1.1, g, s.L / 2 + 1.1, g + 2.5)] if i == 0 else []
        face = box(0, 199.5, s.L, HIGH)
        s.fill(m, A, "testata", face.difference(doors[0]) if doors else face, 0.0)
        if doors:
            s.fill(m, A, "porta", doors[0], -0.02)
        n = 11
        for j in range(n + 1):
            x = min(max(s.L * j / n, 0.17), s.L - 0.17)
            if doors and abs(x - s.L / 2) < 1.2:
                s.box(m, x - 0.17, x + 0.17, g + 2.6, HIGH + 0.45, BETON, 0.75, 0.0, STONE)
                continue
            s.box(m, x - 0.17, x + 0.17, 199.5, HIGH + 0.45, BETON, 0.75, 0.0, STONE)
        for q in (206.1, 209.9, 213.7, 217.5):
            s.box(d, 0, s.L, q - 0.05, q + 0.05, (118, 113, 105), 0.02, 0.0, STONE)
    for i in (1, 3):                                     # the long sides: glass, the slats, the garage under them
        s = S[i]
        west = i == 3
        gates = [box(x - 2.0, g, x + 2.0, g + 3.7) for x in np.linspace(5.0, s.L - 5.0, 10)] if west else \
            [box(x - 2.2, g + 0.9, x + 2.2, g + 3.5) for x in np.linspace(5.0, s.L - 5.0, 9)]
        c.wall(m, s, 199.5, 206.4, BETON, gates, mat=STONE, reveal=0.35)
        for h in gates:
            c.panes(m, A, s, h, ["garage" if west else "vetro"], 1 if west else 3, o=-0.35)
        for a, b, top in ((0, END, HIGH), (END, s.L - END, MID), (s.L - END, s.L, HIGH)):
            s.panel(m, METAL, box(a, 206.4, b, top), (34, 42, 50))
        slats(m, d, A, s, 0.0, END, 206.5, HIGH - 0.1, tile=4.3)
        slats(m, d, A, s, END, s.L - END, 206.5, MID, tile=6.35)
        slats(m, d, A, s, s.L - END, s.L, 206.5, HIGH - 0.1, tile=4.3)
    # the roofs: gravel in the middle, the two ends higher, their inner walls
    mid = [(0, END), (W, END), (W, L - END), (0, L - END)]
    m.poly_flat("mp_kit_gravel", mid, MID - 0.25, True, (236, 230, 218), 3.0)
    for x in (0.0, W - 0.3):
        m.box(STONE, x, x + 0.3, END, L - END, MID - 0.3, MID + 0.12, BETON, skip=("-z",))
    d.box("mp_kit_stone", 9.0, 13.6, END + 0.2, L - END - 0.2, MID - 0.25, MID - 0.2, (188, 184, 176), skip=("-z",))
    for v0, v1, inner in ((0, END, 1), (L - END, L, -1)):
        m.poly_flat("mp_kit_gravel", [(0, v0), (W, v0), (W, v1), (0, v1)], HIGH - 0.3, True, (222, 216, 204), 3.0)
        v = END if inner > 0 else L - END
        m.wall(STONE, (0, v), (W, v), MID - 0.3, HIGH, (0, inner), BETON)
        c.coping(m, [(0, v0), (W, v0), (W, v1), (0, v1)], HIGH, 0.12, 0.35, 0.0, (178, 173, 164))
        stanze(m, d, v0, v1, inner)


def stanze(m, d, v0, v1, inner):
    """The two concrete rooms on an end of the roof, their outer corners cut away and their tops falling outwards."""
    y = lambda t: v0 + t if inner > 0 else v1 - t       # t from the outside edge inwards
    for sg in (-1, 1):
        x = lambda q: W / 2 + sg * q
        P = [(x(0.7), y(1.6)), (x(5.0), y(1.6)), (x(7.6), y(4.0)), (x(7.6), y(7.9)), (x(0.7), y(7.9))]
        top = lambda p: 224.25 - 0.27 * max(0.0, abs(p[0] - W / 2) - 4.2)
        C = k.ccw(P)
        for i in range(len(C)):
            a, b = C[i], C[(i + 1) % len(C)]
            s = Side(a, b)
            q = [m.F.W(a[0], a[1], HIGH - 0.4), m.F.W(b[0], b[1], HIGH - 0.4), m.F.W(b[0], b[1], top(b)), m.F.W(a[0], a[1], top(a))]
            m.quad(STONE, q, s._world(m, (0, 1, 0)), [(0, 0), (s.L, 0), (s.L, 3), (0, 3)], (166, 161, 151))
        U = sorted({4.2, 0.7, 7.6, 5.0})
        for a, b in zip(U[:-1], U[1:]):
            lo = lambda q: 1.6 + max(0.0, q - 5.0) * 2.4 / 2.6
            c.slant(m, STONE, [(x(a), y(lo(a)), top((x(a),))), (x(b), y(lo(b)), top((x(b),))), (x(b), y(7.9), top((x(b),))), (x(a), y(7.9), top((x(a),)))], (176, 171, 160))
        d.box(METAL, x(3.0) - 0.45, x(3.0) + 0.45, y(7.92) - 0.02, y(7.92) + 0.02, HIGH - 0.3, HIGH + 1.8, (90, 98, 104))
        m.tube(METAL, [m.F.W(x(7.0), y(1.0), HIGH - 0.3), m.F.W(x(7.0), y(1.0), HIGH + 6.2)], 0.045, (150, 154, 158), 6)
    m.tube(METAL, [m.F.W(W / 2, y(4.5), HIGH), m.F.W(W / 2, y(4.5), HIGH + 5.2)], 0.06, (150, 154, 158), 6)
    m.tube(METAL, [m.F.W(W / 2 - 1.6, y(1.3), HIGH + 1.0), m.F.W(W / 2 - 1.75, y(1.1), HIGH + 1.05)], 0.42, (226, 228, 228), 12)


def soccorso(m, d, A, z):
    """The ambulance station: a low glass and metal box, its side courts a storey below the street."""
    S = c.sides(AMB_P)
    lo, floor, top = 197.4, 202.35, 206.75
    for i in (1, 3):
        s = S[i]
        n = 16
        w = (s.L - 1.2) / n
        low = [box(0.6 + j * w + 0.08, 199.9, 0.6 + (j + 1) * w - 0.08, 201.9) for j in range(n) if j % 4 != 3]
        up = box(0.6, floor + 0.35, s.L - 0.6, top - 0.45)
        c.wall(m, s, lo, floor, (150, 154, 156), low, mat=METAL, reveal=0.2)
        for x in np.arange(0.3, s.L, 0.3):               # the upright sheets of the lower floor
            g = box(x - 0.03, lo, x + 0.03, floor - 0.05)
            for h in low:
                g = g.difference(h)
            s.panel(d, METAL, g, (118, 122, 125), 0.01)
        for h in low:
            c.panes(m, A, s, h, ["vetro"], 1, o=-0.2)
        c.wall(m, s, floor, top, (176, 180, 182), [up], mat=METAL, reveal=0.25)
        c.panes(m, A, s, up, ["ufficio0", "ufficio1", "ufficio0"], 14, o=-0.25)
        s.box(m, 0, s.L, floor - 0.12, floor + 0.12, (168, 164, 156), 0.5, 0.0, STONE)
        r = 9
        for j in range(r):                               # the glass slats that shade the upper floor
            zz = up.bounds[1] + 0.1 + j * (up.bounds[3] - up.bounds[1] - 0.2) / (r - 1)
            s.box(d, 0.5, s.L - 0.5, zz - 0.02, zz + 0.02, (126, 156, 158), 0.5, 0.12, METAL)
        for x in np.linspace(0.6, s.L - 0.6, 15):
            s.box(m, x - 0.04, x + 0.04, floor + 0.1, top - 0.1, (190, 194, 196), 0.42, 0.06, METAL)
    for i in (0, 2):
        s = S[i]
        north = i == 2
        gates = [box(x - 1.9, 201.95, x + 1.9, 205.35) for x in ((4.6, 9.0, 13.4) if north else (6.0, 10.6))]
        doors = [box(17.0, 201.95, 18.4, 204.3)]
        for z0, z1, q in ((lo, 203.25, (182, 186, 188)), (203.25, 205.0, (158, 162, 165)), (205.0, top, (182, 186, 188))):
            c.wall(m, s, z0, z1, q, [h.intersection(box(0, z0 - 5, 99, z1 + 5)) for h in gates + doors], mat=METAL, reveal=0.25)
        for h in gates:
            c.panes(m, A, s, h, ["portale"], 1, o=-0.25)
        c.panes(m, A, s, doors[0], ["porta"], 1, o=-0.25)
        for x in np.arange(1.45, s.L, 1.45):             # the joints of the sheets
            g = box(x - 0.012, 201.0, x + 0.012, top)
            for h in gates + doors:
                g = g.difference(h)
            s.panel(d, METAL, g, (120, 124, 128), 0.008)
        s.fill(d, A, "ambulanza", box(s.L / 2 - 4.4, 205.6, s.L / 2 + 4.4, 206.5), 0.03, "mp_kit_cut")
        if north:                                        # the cement canopy over the gates
            P = [s.uv(2.2, 0), s.uv(9.8, 0), s.uv(9.8, 2.8), s.uv(2.2, 2.8)]
            m.prism(STONE, k.ccw(P), 206.2, 206.6, (186, 182, 174), bottom=True)
    P = k.ccw([(-6.4, 45.4), (-1.4, 45.4), (-1.4, 51.6), (-6.4, 51.6)])
    m.prism(METAL, P, 204.7, 204.85, (214, 218, 220), bottom=True)
    for u, v in P:
        q = np.array([u, v]) * 0.94 + np.mean(P, 0) * 0.06
        m.tube(METAL, [m.F.W(*q, z(*q) - 0.3), m.F.W(*q, 204.7)], 0.07, (170, 174, 176), 8)
    # the roof with the solar panels in long rows
    m.poly_flat("mp_kit_gravel", AMB_P, top, True, (232, 228, 220), 3.0)
    c.coping(m, AMB_P, top, 0.45, 0.5, 0.04, (226, 226, 222))
    for i in range(6):
        u = 4.4 + i * 1.95
        a, b = (u, 3.0, top + 0.32), (u + 1.62, 3.0, top + 0.6)
        q = [m.F.W(a[0], 3.0, a[2]), m.F.W(a[0], 41.0, a[2]), m.F.W(b[0], 41.0, b[2]), m.F.W(b[0], 3.0, b[2])]
        nn = np.cross(q[1] - q[0], q[3] - q[0])
        m.quad("mp_kit_pv", q, nn if nn[2] > 0 else -nn, [(0, 0), (38 / 1.7, 0), (38 / 1.7, 1), (0, 1)], (255, 255, 255))
        m.face(METAL, (b[0], 3.0, top), (b[0], 41.0, top), (b[0], 41.0, b[2]), (b[0], 3.0, b[2]), (1, 0, 0), (120, 124, 128))


RAMP = ([(156.0, 136.6), (152.0, 128.0), (141.6, 105.2), (143.6, 98.6), (149.6, 104.4)], [(162.6, 131.6), (159.6, 126.0), (149.6, 104.4)])


def rampa(m, d, A, z):
    """The cement walls of the ramp down to the garage between the two houses."""
    for P in RAMP:
        q = [np.array(m.F.uv(np.array([[c.BASE[0] + a, c.BASE[1] + b, 0.0]]))).ravel() for a, b in P]
        for a, b in zip(q[:-1], q[1:]):
            s = Side(a, b)
            n = max(1, round(s.L / 3))
            for i in range(n):
                x0, x1 = s.L * i / n, s.L * (i + 1) / n
                h = max(max(z(*s.uv(x, o)) for x in (x0, x1) for o in (-1.6, 1.6)), 201.6) + 0.35
                k.bx(m, s, x0, x1, 196.0, h, (170, 166, 158), 0.14, -0.14, STONE)


# ------------------------------------------------------------------ pictures
def testata(rng, w=814, h=787):
    """An end of the centre: board concrete in panels, the disc and the number painted in blue that the years have worn."""
    im = c.concrete(w, h, rng, (136, 130, 121), 9)
    p = Image.new("L", (w, h), 0)
    q = ImageDraw.Draw(p)
    cx, cy, r = w / 2, h * 0.44, w * 0.37
    q.ellipse([cx - r, cy - r, cx + r, cy + r], outline=190, width=13)
    q.text((cx, cy + 10), "118", font=ck.font(INTER_BL, 270), fill=235, anchor="mm")
    a = np.asarray(im)[..., :3].astype(np.float32)
    worn = np.asarray(c.grain(w, h, rng, (128, 128, 128), 30, 5.0))[..., 0].astype(np.float32) / 128
    f = (np.asarray(p, np.float32) / 255 * np.clip(worn * 2.3 - 1.62, 0.0, 0.66))[..., None]
    a = a * (1 - f) + np.array([62, 116, 196], np.float32) * f
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def scaglie(rng, w=690, h=84):
    """A row of glass slats with the solar cells in them."""
    im = np.asarray(c.grain(w, h, rng, (30, 44, 56), 2, 1.0))[..., :3].astype(np.float32).copy()
    im += np.linspace(26, -4, h)[:, None, None]
    n = 5
    for i in range(n):
        a, b = w * i // n, w * (i + 1) // n
        im[:, a:b] += rng.normal(0, 5)
        im[:, a:a + 3] = (120, 142, 156)
        im[:, a + 3:a + 6] = (18, 24, 30)
        for x in range(a + 14, b - 8, 21):
            im[14:h - 10, x:x + 1] += 26
    im[h - 5:] = (136, 160, 174)
    im[:3] = (20, 26, 32)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).convert("RGBA")


def textures():
    rng = np.random.default_rng(1995)
    A = dr.Atlas(2048)
    A.put("testata", testata(rng))
    A.put("scaglie", scaglie(rng))
    g = c.portone(400, 370, (74, 82, 88), rows=5, glass=3, rng=rng)
    A.put("garage", g)
    A.put("vetro", c.vetro(180, 240, rng, frame=(84, 92, 98), base=(38, 48, 56), sky=40, mull=2))
    for i in range(2):
        A.put(f"ufficio{i}", c.vetro(300, 330, rng, frame=(150, 156, 160), base=(48, 62, 68), sky=46, mull=2, inside=c.interno))
    A.put("portale", c.portone(380, 340, (196, 200, 202), rows=5, glass=2, rng=rng))
    A.put("porta", c.vetro(150, 250, rng, frame=(120, 126, 130), base=(44, 54, 60), sky=40, mull=1, trans=0.2))
    A.put("ambulanza", k.testo("SOCCORSO DEL LOCARDESE  144", 1080, 110, (0, 0, 0, 0), (28, 74, 160), 60, spacing=2))
    return k.files_of(A, rng), A


materials = k.materials
BUILDINGS = [c.edificio("Centro", CPI_F, CPI_P, 199.0, 232.0, centro, cut=3.0), c.edificio("Soccorso", AMB_F, AMB_P, 196.0, 212.0, soccorso, cut=2.0)]
_ramp = c.edificio("Rampa", CPI_F, [(20, 20), (20.5, 20), (20.5, 20.5)], 500.0, 501.0, rampa, cut=0.0)
SHAPES = [*BUILDINGS, _ramp]
