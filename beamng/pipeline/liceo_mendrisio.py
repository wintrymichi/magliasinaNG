"""The Liceo cantonale of Mendrisio by hand (michi 2026-12-25: "puoi modellare manualmente il liceo di mendrisio?"), zone
ti_1_m2: the main block on its pillars with the escape stair, the low pavilions round it, the two blocks of the school at
the south, the gymnasiums and the car park deck. Plan and heights from the survey (swissSURFACE3D, swissBUILDINGS3D), the
facades from the drone picture on the school's own site (seen from the west and the north; the sides it does not show repeat
those it does). Pieces and pictures: liceo_mendrisio_kit.py. Credits: docs/mendrisio_foto.md.

A no-op outside its zone: the place is the one of kind "liceo_mendrisio" in dati/luoghi_ticino.json, whose polygons
case_auto leaves alone. A finishing step of build_level.py (FINISH "liceo_mendrisio", after "cadenazzo", before case_auto).
"""
import json
import sys

import bng
import cadenazzo_kit as ck_kit
import case_kit as ck
import luoghi
import numpy as np
import shapely
import stazioni_kit as sk
from cadenazzo_strada import write
from config import LEVEL_NAME
from liceo_mendrisio_kit import (
    BAND,
    CONCRETE,
    CREAM,
    FRAME,
    GALV,
    PANEL,
    PLASTER_W,
    E,
    N,
    Pen,
    S,
    W,
    grow,
    shade,
    textures,
)
from shapely.geometry import Polygon, box
from stazioni_kit import CUT, METAL, STONE_M, Side

GROUND_Z = 349.24                              # the yard
MAIN = (-0.55, 30.15, -32.65, -1.95)           # the body of the main block; its top floor stands out by 0.4 m
PAV_N = (30.0, 61.1, -20.3, 10.4)
PAV_PICCOLO = (11.7, 27.3, 2.6, 12.9)
PAV_S = (11.4, 42.6, -63.7, -32.6)
BLOCCO_1 = (31.4, 62.3, -94.8, -63.9)
BLOCCO_2 = (51.1, 82.0, -126.0, -95.0)
CURVA = [(82.0, -117.5), (84.0, -117.5), (85.4, -112.0), (85.4, -107.0), (84.0, -102.0), (82.0, -102.0)]
PALESTRE = (7.5, 54.2, 25.0, 52.9)
MONITORI = [(19.8, 25.8, 21.9, 53.8), (35.9, 41.8, 21.9, 53.8)]
ATRIO = (2.5, 56.8, 15.4, 25.0)
SILO = [(57.9, 91.7), (14.9, 97.1), (12.1, 97.4), (7.3, 65.1), (44.0, 60.9), (54.4, 59.7)]
GREY_BLUE = (164, 174, 190)


def ring(r):
    return sk.box_outline(*r)


def corpo_principale(m, d, A):
    """Three floors of panels on pillars, the ribbon window of the top floor, the gravel roof."""
    p = Pen(m, d, A, 3)
    g, z0 = GROUND_Z, 352.2
    low = ["vh", "vs1", "vs0", "vg0", "vg1", "vd0", "vg2", "vg1", "vd1", "vg2", "vd0", "vg0"]
    high = ["vd0", "vs1", "vs0", "vd0", "vd1", "vg0", "gl0", "gl1", "gp", "gc", "gl0", "vb"]
    nas = ["nas0", "nas1", "nas2", "nas0", "nas2", "nas1", "nas2", "nas0", "nas1", "nas0", "nas2", "nas1"]
    storeys = lambda a, b: [(z0, 353.9, PANEL), (353.9, 356.3, a), (356.3, 357.6, PANEL), (357.6, 359.7, b), (359.7, 360.0, PANEL)]
    full = lambda a, b, c, z=348.8: [(z, 350.15, PANEL), (350.15, 352.15, c), (352.15, 353.9, PANEL), *storeys(a, b)[1:]]
    # west: over the open ground floor
    s = p.side(MAIN, W)
    p.spans(s, [(0, 0.45, 1, [(z0, 360.0, PANEL)]), (0.45, 30.25, 12, storeys(low, high)), (30.25, s.L, 1, [(z0, 360.0, PANEL)])])
    # north, and south as its mirror: a bay, a concrete wall, six bays, a concrete wall, a bay
    six = (["vg0", "vw", "gp", "vg1", "vg2", "vd0"], ["gl0", "vw", "vg2", "vg1", "vd0", "gl1"], ["vg1", "vg0", "porta_c", "vg2", "vg1", "vg0"])
    s = p.side(MAIN, N)
    conc = lambda z: [(z, 360.0, CONCRETE)]
    p.spans(s, [(0, 0.2, 1, [(348.8, 360.0, PANEL)]), (0.2, 2.6, 1, full("vg0", "vd0", "vg1")), (2.6, 7.55, 2, conc(348.8)), (7.55, 22.4, 6, full(*six)),
                (22.4, 27.4, 2, conc(348.8)), (27.4, 29.9, 1, storeys("vg0", "vg2")), (29.9, s.L, 1, [(z0, 360.0, PANEL)])])
    s.fill(d, A, "porta", box(23.2, 349.35, 25.0, 351.8), 0.014)
    s = p.side(MAIN, S)
    p.spans(s, [(0, 0.8, 1, [(z0, 360.0, PANEL)]), (0.8, 3.3, 1, storeys("vg0", "porta_c")), (3.3, 8.15, 2, conc(z0)),
                (8.15, 23.0, 6, storeys(six[1][::-1], six[0])), (23.0, 28.1, 2, conc(z0)), (28.1, 30.5, 1, storeys("vd0", "vg1")),
                (30.5, s.L, 1, [(z0, 360.0, PANEL)])])
    s = p.side(MAIN, E)
    p.spans(s, [(0, 0.45, 1, [(348.8, 360.0, PANEL)]), (0.45, 12.0, 4, [(348.8, 349.3, CONCRETE), (349.3, 352.15, ["ingresso", "big", "ingresso", "big"]), (352.15, 353.9, PANEL)]),
                (12.0, 30.25, 1, [(348.8, 353.9, PANEL)]), (30.25, s.L, 1, [(348.8, 360.0, PANEL)])], joints=False)
    p.units(s, 0.45, 30.25, 12, storeys(low[::-1], ["vg0", "gc", "vg1", "vd0", "vg2", "gl1", "vs0", "vg1", "vd1", "vg0", "gl0", "vg2"])[1:])
    # the open ground floor: soffit, back wall, pillars, the painted floor
    p.flat(box(MAIN[0], MAIN[2], 7.6, MAIN[3]), z0, (150, 152, 148), up=False)
    for v0, v1, n, rows in ((MAIN[2], -26.0, 2, None), (-26.0, -21.0, 2, "ingresso"), (-21.0, -13.0, 3, None), (-13.0, -8.0, 2, "ingresso"), (-8.0, MAIN[3], 2, None)):
        q = Side((7.6, v1), (7.6, v0))
        p.units(q, 0, q.L, n, [(348.8, 349.5, CONCRETE), (349.5, z0, rows)] if rows else [(348.8, z0, CONCRETE)])
    q = Side((MAIN[0] + 8.15, MAIN[2]), (30.15, MAIN[2]))
    p.units(q, 0, q.L, 8, [(348.8, z0, CONCRETE)])
    q = Side((2.75, MAIN[3] - 0.25), (7.6, MAIN[3] - 0.25))
    p.units(q, 0, q.L, 2, [(348.8, z0, CONCRETE)])
    q = Side((2.75, MAIN[3]), (2.75, MAIN[3] - 0.25))
    p.units(q, 0, q.L, 1, [(348.8, z0, CONCRETE)], joints=False)
    zf = 349.53
    green = (112, 126, 116)
    for x0, x1, a, b in ((-1.35, 1.4, GROUND_Z + 0.02, zf), (1.4, 7.6, zf, zf)):
        m.face(STONE_M, (x0, MAIN[2], a), (x1, MAIN[2], b), (x1, MAIN[3], b), (x0, MAIN[3], a), (0, 0, 1), green)
        for v, nn in ((MAIN[2], -1), (MAIN[3], 1)):
            m.face(STONE_M, (x0, v, 348.8), (x1, v, 348.8), (x1, v, b), (x0, v, a), (0, nn, 0), CONCRETE)
    for v in (-27.6, -20.0, -12.4, -4.8):
        p.d.poly_flat(STONE_M, [(1.5, v), (7.4, v - 1.6), (7.4, v - 1.5), (1.5, v + 0.1)], zf + 0.015, True, (168, 58, 52))
    for v in (-2.3, -9.9, -17.5, -25.0, -32.3):
        for u0, u1 in ((MAIN[0] + 0.05, 0.35),):
            m.box(STONE_M, u0, u1, v - 0.19, v + 0.19, 348.8, z0, (226, 229, 231))
            for a, b in (((u0, v - 0.19), (u1, v - 0.19)), ((u1, v + 0.19), (u0, v + 0.19))):
                Side(a, b).fill(d, A, "graf_b", box(0, 349.2, u1 - u0, z0 - 0.05), 0.012)
            Side((u0, v + 0.19), (u0, v - 0.19)).fill(d, A, "graf_w", box(0, 349.2, 0.38, 351.2), 0.012)
    # the top floor, 0.4 m out all round
    T = grow(MAIN, 0.4)
    sk.m_flat(m, STONE_M, box(T[0], T[2], T[1], T[3]).difference(box(MAIN[0], MAIN[2], MAIN[1], MAIN[3])), 360.0, shade(PANEL, 0.8), 1.0, up=False)
    rib = lambda c, band: [(360.0, 361.3, band), (361.3, 362.42, c), (362.42, 364.35, PANEL)]
    for i in (W, E):
        s = p.side(T, i)
        p.units(s, 0, s.L, 12, rib(nas, BAND))
        p.awning(s, 0.1, s.L - 0.1, 362.62)
    for i, mid in ((N, ["nas0", "nas1", "gia", "gia", "gia", "nas2"]), (S, ["nas2", "nas0", "nas1", "nas2", "nas0", "nas1"])):
        s = p.side(T, i)
        plain = [(360.0, 362.42, PANEL), (362.42, 364.35, PANEL)]
        a, b, c, e = (0.25, 2.75, 7.95, 22.75) if i == N else (1.2, 3.55, 8.75, 23.55)
        p.spans(s, [(0, a, 1, plain), (a, b, 1, rib(["nas1"], PANEL)), (b, c, 2, plain), (c, e, 6, rib(mid, PANEL)), (e, s.L - 3.5, 2, plain),
                    (s.L - 3.5, s.L - 1.2, 1, rib(["nas2"], PANEL)), (s.L - 1.2, s.L, 1, plain)])
        for q0, q1 in ((a, b), (c, e), (s.L - 3.5, s.L - 1.2)):
            p.awning(s, q0, q1, 362.62)
    p.roof(T, 364.2, 364.35)
    for u in (11, 13.5, 16, 18.5):
        for v in (-21, -18.5, -16, -13.5):
            p.skylight(u, v, 364.2)
    for u, v in ((6, -10.6), (6, -13.3), (6, -17.9), (6, -20.5), (25.5, -11.9)):
        p.vent(u, v, 364.2)
    hut = (3.0, 12.2, -30.1, -26.9)
    p.walls(hut, 364.1, 366.6, PANEL)
    p.roof(hut, 366.48, 366.6, 0.2)
    p.side(hut, E).fill(d, A, "porta_c", box(1.0, 364.3, 1.9, 366.3), 0.014)
    W3 = m.F.W
    d.tube(METAL, [W3(10.6, -29.6, 366.4), W3(10.6, -29.6, 367.6)], 0.2, GALV, 8)
    d.tube(METAL, [W3(10.6, -29.6, 367.6), W3(10.6, -29.6, 367.75)], 0.27, shade(GALV, 0.7), 8)


def scala(m, d, A):
    """The galvanised escape stair at the south-west corner."""
    p = Pen(m, d, A, 5)
    lv = (349.25, 352.9, 356.6, 360.1)
    a0, a1, b0, b1 = -0.4, 0.95, 1.15, 2.5                   # the two lanes along the front
    v0, v1, w0, w1 = -34.3, -33.08, -38.0, -36.8             # the landings at the house and away from it
    for k, z in enumerate(lv):
        if k:
            gap = [((b1, v0), (b1, v1))]
            rails = gap + [((a0, v1), (a0, v0))] + ([((a0, v0), (a1, v0))] if k == 3 else [])
            p.landing((a0, b1, v0, v1), z, rails)
        if k < 3:
            zm = (z + lv[k + 1]) / 2
            p.flight(a0, a1, (v0, z), (w1, zm))
            p.landing((a0, b1, w0, w1), zm, [((a0, w1), (a0, w0)), ((a0, w0), (b1, w0)), ((b1, w0), (b1, w1))])
            p.flight(b0, b1, (w1, zm), (v0, lv[k + 1]))
    for u in (a0 - 0.08, b1 + 0.08):
        for v in (v0 + 0.1, w0 + 0.1):
            m.box(METAL, u - 0.08, u + 0.08, v - 0.08, v + 0.08, 348.8, 361.2 if v > w1 else 360.2, shade(GALV, 0.95))


def padiglione_nord(m, d, A):
    p = Pen(m, d, A, 7)
    g, zt = 348.7, 353.2
    rows = lambda c: [(g, 350.0, PANEL), (350.0, 352.5, c), (352.5, zt, PANEL)]
    s = p.side(PAV_N, N)
    p.spans(s, [(0, 2.6, 1, [(g, zt, CREAM)]), (2.6, s.L, 11, rows(["vg1", "vw", "vg0", "vg2", "gc", "vw", "vg1", "vg0", "vw", "vg2", "vd0"]))])
    s = p.side(PAV_N, W)
    p.spans(s, [(0, 2.4, 1, [(g, zt, PANEL)]), (2.4, 5.0, 1, [(g, zt, CREAM)]), (5.0, 7.5, 1, [(g, zt, PANEL)]), (7.5, 10.1, 1, rows(["vw"])),
                (10.1, 12.2, 1, rows(["vd1"])), (12.2, s.L, 1, [(g, zt, PANEL)])])
    s = p.side(PAV_N, E)
    p.units(s, 0, s.L, 12, rows(["vg0", "vg1", "gl0", "gc", "vg2", "vw", "vg0", "vd0", "gl1", "vg1", "vg0", "vg2"]))
    s = p.side(PAV_N, S)
    p.spans(s, [(0, 7.8, 3, [(g, 349.35, CONCRETE), (349.35, 352.5, ["big", "ingresso", "big"]), (352.5, zt, PANEL)]),
                (7.8, s.L, 9, rows(["vg0", "gl0", "gc", "vg1", "vg2", "gl1", "vg0", "vw", "vg1"]))])
    p.roof(PAV_N, 353.05, zt)
    p.upstand((38.0, 54.1, -12.8, 2.9), 353.05, 354.75, slits=(S, E, N, W))
    # the way in: a canopy on posts between the main block and the court
    can = (30.15, 33.7, -32.6, -20.3)
    p.slab(can, 352.72, 353.1, PANEL)
    for v in (-31.8, -28.2, -24.6, -21.0):
        p.post(33.4, v, 348.9, 352.75, 0.07, (214, 218, 220))
    p.flat(box(MAIN[1], can[2], 33.7, can[3]), 349.5, (150, 146, 138))
    m.ring(STONE_M, ring((MAIN[1], 33.7, can[2], can[3])), 348.9, 349.5, (160, 156, 148))


def padiglione_piccolo(m, d, A):
    """The plastered pavilion with the big window under its worn awning."""
    p = Pen(m, d, A, 9)
    g, zt = 348.7, 353.05
    s = p.side(PAV_PICCOLO, W)
    p.spans(s, [(0, 0.55, 1, [(g, zt, PLASTER_W)]), (0.55, 8.9, 4, [(g, 349.85, PLASTER_W), (349.85, 352.35, ["big", "big", "porta", "big"]), (352.35, zt, PLASTER_W)]),
                (8.9, s.L, 1, [(g, zt, PLASTER_W)])], joints=False)
    for i in range(18):
        x = 0.5 + i * 8.4 / 18
        s.box(d, x, x + 0.4, 352.42 - 0.02 * (i % 3), 352.5, (136, 124, 112), 0.95 - 0.05 * (i % 2), 0.0, STONE_M)
    s.box(d, 0.5, 8.9, 352.32, 352.42, (112, 100, 90), 0.92, 0.84, STONE_M)
    s = p.side(PAV_PICCOLO, N)
    p.spans(s, [(0, 2.5, 1, [(g, zt, PLASTER_W)]), (2.5, 12.6, 1, [(g, 350.7, PLASTER_W), (350.7, 351.2, "strip"), (351.2, zt, PLASTER_W)]), (12.6, s.L, 1, [(g, zt, PLASTER_W)])], joints=False)
    p.walls(PAV_PICCOLO, g, zt, PLASTER_W, skip=(W, N), step=None)
    p.roof(PAV_PICCOLO, 352.93, zt)
    p.slab((27.3, 30.0, 4.7, 8.0), 352.05, 352.4, PLASTER_W)
    p.flat(box(27.3, 4.7, 30.0, 8.0), 349.45, (150, 146, 138))
    for v in (4.7, 8.0):
        q = Side((27.3, v), (30.0, v)) if v < 5 else Side((30.0, v), (27.3, v))
        p.units(q, 0, q.L, 1, [(g, 349.5, PLASTER_W), (349.5, 352.05, "porta")], joints=False)


def padiglione_sud(m, d, A):
    p = Pen(m, d, A, 11)
    zt = 357.0
    rows = lambda a, b: [(348.6, 350.6, PANEL), (350.6, 352.75, a), (352.75, 354.2, PANEL), (354.2, 356.2, b), (356.2, zt, PANEL)]
    lo = ["vg0", "vd0", "gl0", "gl1", "gl0", "gl1", "gc", "vg1", "gl0", "vg0", "vd1", "vg2"]
    hi = ["vg2", "vw", "vd0", "vg0", "vg1", "vg0", "vd1", "vd0", "vg2", "vg1", "vw", "vg0"]
    for i, a, b in ((W, lo, hi), (E, hi[::-1], lo[::-1]), (S, hi, hi[::-1]), (N, lo[::-1], hi)):
        s = p.side(PAV_S, i)
        p.units(s, 0, s.L, 12, rows(a, b))
    p.roof(PAV_S, 356.86, zt)
    up = (19.2, 35.0, -56.0, -40.5)
    p.upstand(up, 356.86, 358.75)
    for u, v in ((25.4, -47.0), (28.8, -47.0), (25.4, -50.4), (28.8, -50.4)):
        p.skylight(u, v, 358.63, 1.1)
    # the fall protection line: low feet with a cable
    P = [(13.6, -34.0), (13.6, -61.5), (40.4, -61.5)]
    for a, b in zip(P[:-1], P[1:]):
        q = Side(a, b)
        d.tube(METAL, [m.F.W(*q.P(0, 357.12)), m.F.W(*q.P(q.L, 357.12))], 0.02, (206, 208, 208), 4)
        for x in np.arange(0.5, q.L, 2.6):
            q.box(d, x - 0.25, x + 0.25, 356.86, 356.93, (92, 90, 88), 0.09, -0.09, METAL)
            q.box(d, x - 0.03, x + 0.03, 356.9, 357.13, GALV, 0.03, -0.03, METAL)


def rosa(p, s, a, b, z0, z1):
    s.fill(p.m, p.A, "rosa", box(a, z0, b, z1), 0.0)


def blocco_1(m, d, A):
    p = Pen(m, d, A, 13)
    zt = 360.85
    top = lambda a, b: [(352.2, 353.6, PANEL), (353.6, 356.2, a), (356.2, 357.95, PANEL), (357.95, 360.1, b), (360.1, zt, PANEL)]
    base, sott = (348.6, 352.2, CONCRETE), [(348.6, 350.3, CONCRETE), (350.3, 352.2, "gl0")]
    s = p.side(BLOCCO_1, W)
    w = s.L / 12
    lo = ["vg0", "vd0", "vg1", "vw", "vg2", "vd1", "vg0", "vg1", "porta", "vd0", "vg2", "vd0"]
    hi = ["vg1", "vg0", "vw", "vg2", "vg0", "vg1", "vw", "vg0", "vd0", "vd1", "gl0", "gc"]
    p.units(s, 0, 6 * w, 6, sott + top(lo[:6], hi[:6]))
    p.units(s, 6 * w, s.L, 6, [base] + top(lo[6:], hi[6:]))
    s = p.side(BLOCCO_1, N)
    six = lambda z, c: [(348.6, 350.4, PANEL), (350.4, 352.2, c)] + z
    p.units(s, 0, 4.5, 2, six(top(["vg0", "vw"], ["vg1", "vw"]), ["vg0", "vg1"]))
    p.units(s, 4.5, 8.3, 1, [(348.6, 353.0, PANEL)])
    rosa(p, s, 4.5, 8.3, 353.0, zt)
    p.units(s, 8.3, 16.1, 3, six(top(["vg0", "vg2", "vg1"], ["vw", "vg0", "vg1"]), ["vg0", "vg1", "vg0"]))
    p.units(s, 16.1, s.L, 6, six(top(["vg0", "vd0", "vg1", "vg2", "vg0", "vg1"], ["gl0", "gl1", "gc", "gl0", "gl1", "gl0"]), ["gl1", "vg1", "gl0", "vg0", "vg2", "vg0"]))
    for i, a, b in ((E, hi[::-1], lo), (S, lo, hi[::-1])):
        s = p.side(BLOCCO_1, i)
        p.units(s, 0, s.L, 12, [base] + top([x.replace("porta", "vg0") for x in a], [x.replace("porta", "vg1") for x in b]))
    p.roof(BLOCCO_1, 360.72, zt)
    p.upstand((39.0, 54.7, -87.1, -71.6), 360.72, 362.5, slits=(W, N, E))
    for u, v in ((45.2, -77.8), (48.5, -77.8), (45.2, -81.0), (48.5, -81.0)):
        p.skylight(u, v, 362.38, 1.1)
    p.slab((36.5, 38.6, -84.4, -83.4), 361.0, 361.5, (150, 152, 150), METAL)


def blocco_2(m, d, A):
    p = Pen(m, d, A, 15)
    g, zt = 351.6, 357.0
    rows = lambda c: [(g, 353.6, PANEL), (353.6, 356.2, c), (356.2, zt, PANEL)]
    c = ["vg0", "vd0", "vg1", "gl0", "vg2", "vd1", "gc", "vg0", "vw", "vd0", "vg2", "vg1"]
    s = p.side(BLOCCO_2, W)
    p.units(s, 0, s.L, 12, rows(c))
    s = p.side(BLOCCO_2, N)
    p.units(s, 0, 4.5, 2, rows(["vg0", "vw"]))
    p.units(s, 4.5, 8.3, 1, [(g, 353.0, PANEL)])
    rosa(p, s, 4.5, 8.3, 353.0, zt)
    p.units(s, 8.3, s.L, 9, rows(c[:9]))
    s = p.side(BLOCCO_2, S)
    p.spans(s, [(0, 15.4, 6, rows(c[:6])), (15.4, 23.2, 3, [(g, 353.1, CONCRETE), (353.1, 356.2, ["big", "ingresso", "big"]), (356.2, zt, PANEL)]), (23.2, s.L, 3, rows(c[6:9]))])
    s = p.side(BLOCCO_2, E)
    p.spans(s, [(0, 8.5, 3, rows(c[:3])), (8.5, 24.0, 1, [(g, zt, PANEL)]), (24.0, s.L, 3, rows(c[5:8]))])
    for a, b in zip(CURVA[:-1], CURVA[1:]):
        q = Side(a, b)
        n = max(1, round(q.L / 2.6))
        p.units(q, 0, q.L, n, [(g, 353.6, PANEL), (353.6, 356.2, ["gl0", "vg0", "gc"][:n]), (356.2, 357.05, PANEL)])
    p.flat(Polygon(CURVA), 357.05, shade(PANEL, 0.72))
    p.roof(BLOCCO_2, 356.86, zt)
    p.upstand((58.8, 74.5, -118.3, -102.7), 356.86, 358.75, slits=(W, N, E))
    for u, v in ((65.0, -108.9), (68.3, -108.9), (65.0, -112.1), (68.3, -112.1)):
        p.skylight(u, v, 358.63, 1.1)
    p.slab((65.9, 74.5, -128.2, -126.0), 356.15, 356.4, PANEL)
    for u in (66.3, 74.1):
        p.post(u, -127.9, 351.8, 356.15, 0.06, (214, 218, 220))


def palestre(m, d, A):
    """The gymnasiums: cream walls, the two long monitors on the roof, the low entrance hall along the lane."""
    p = Pen(m, d, A, 17)
    g, zt = 343.4, 353.5
    s = p.side(PALESTRE, W)
    P = [(52.9 - v, 350.3) for v in (37.4, 34.0, 30.6)]
    holes = shapely.union_all([shapely.Point(x, z).buffer(0.74, quad_segs=6) for x, z in P])
    wall = box(0, g, s.L, zt)
    s.panel(m, STONE_M, wall.difference(holes), CREAM)
    s.rims(m, STONE_M, wall.buffer(1).difference(holes), shade(CREAM, 0.8), -0.16, 0.0, holes_only=True)
    for x, z in P:
        s.fill(m, A, "oblo", box(x - 0.76, z - 0.76, x + 0.76, z + 0.76), -0.16, CUT)
    s.fill(d, A, "atleta", box(0.9, 350.85, 3.8, 352.3), 0.014, CUT)
    p.walls(PALESTRE, g, zt, CREAM, skip=(W,), step=None)
    p.roof(PALESTRE, 353.38, zt, col=(206, 210, 214))
    for r in MONITORI:
        z0, z1 = 353.0, 355.85
        s = p.side(r, W)
        a = r[3] - 49.0
        w = (49.0 - 28.9) / 6
        p.units(s, 0, a, 1, [(z0, z1, GREY_BLUE)], joints=False)
        for i in range(6):
            x = a + i * w
            for x0, x1, c in ((x, x + 0.13, None), (x + 0.13, x + w / 2, "scur"), (x + w / 2, x + w - 0.13, "scur"), (x + w - 0.13, x + w, None)):
                p.units(s, x0, x1, 1, [(z0, 353.9, GREY_BLUE), (353.9, 355.45, c or GREY_BLUE), (355.45, z1, GREY_BLUE)], joints=False)
        p.units(s, a + 6 * w, s.L, 1, [(z0, z1, GREY_BLUE)], joints=False)
        p.walls(r, z0, z1, GREY_BLUE, skip=(W,), step=None)
        for v0, v1 in ((r[2], PALESTRE[2]), (PALESTRE[3], r[3])):
            p.flat(box(r[0], v0, r[1], v1), z0, shade(GREY_BLUE, 0.8), up=False)
        p.roof(r, 355.7, z1, 0.25, col=(214, 220, 228))
        # the wall under the overhang at the hall
        for x in (r[0] + 0.3, r[1] - 0.5):
            m.box(STONE_M, x, x + 0.2, r[2] + 0.4, PALESTRE[2], 351.2, z0, shade(CREAM, 0.95))
    # the hall
    a = ATRIO
    hall = (4.6, 56.6, 16.3, 25.0)
    s = p.side(hall, W)
    p.spans(s, [(0, 1.0, 1, [(346.8, 348.0, PLASTER_W), (348.0, 350.4, "porta_c"), (350.4, 351.0, PLASTER_W)]), (1.0, 6.3, 1, [(346.8, 351.0, PLASTER_W)]),
                (6.3, 8.0, 1, [(346.8, 349.0, PLASTER_W), (349.0, 350.4, "gl1"), (350.4, 351.0, PLASTER_W)]), (8.0, s.L, 1, [(346.8, 351.0, PLASTER_W)])], joints=False)
    s = p.side(hall, S)
    p.units(s, 0, s.L, 20, [(346.8, 349.3, PLASTER_W), (349.3, 350.7, ["gl0", "gl1", "gc", "gl1"] * 5), (350.7, 351.0, PLASTER_W)], joints=False)
    s = p.side(hall, E)
    p.spans(s, [(0, 2.0, 1, [(346.8, 351.0, PLASTER_W)]), (2.0, 5.2, 1, [(346.8, 348.3, PLASTER_W), (348.3, 350.7, "ingresso"), (350.7, 351.0, PLASTER_W)]),
                (5.2, s.L, 1, [(346.8, 351.0, PLASTER_W)])], joints=False)
    m.box(STONE_M, a[0], a[1], a[2], a[3], 350.95, 351.1, shade(PLASTER_W, 0.95), skip=("+z",))
    wing = (a[1], 61.2, 22.0, a[3])
    m.box(STONE_M, *wing, 350.95, 351.1, shade(PLASTER_W, 0.95), skip=("+z",))
    for r in (a, wing):
        p.roof(r, 351.18, 351.27, 0.2, col=(206, 208, 206))
        m.ring(STONE_M, ring(r), 351.08, 351.27, (206, 208, 206))
    # the planted light well and the terrace beside it, between the hall and the north pavilion
    for r, z in (((57.0, 58.0, 11.6, 21.8), 349.0), ((58.0, 61.0, 11.6, 21.8), 349.02)):
        p.flat(box(r[0], r[2], r[1], r[3]), z, (96, 92, 76) if r[0] < 58 else (158, 154, 146))
    m.ring(STONE_M, ring((56.8, 61.2, 11.4, 22.0)), 347.6, 349.02, CONCRETE)
    for r in ((58.0, 58.2, 11.6, 21.8), (56.8, 57.0, 11.6, 21.8), (56.8, 61.2, 11.4, 11.6)):
        m.box(STONE_M, *r, 348.6, 349.9, CONCRETE)
    for v in np.arange(12.4, 21.6, 1.25):
        k = p.rng.uniform(0.8, 1.15)
        m.blob("mp_kit_leaf", m.F.W(57.5, v, 349.5), (0.55, 0.75, 0.75 * k), shade((74, 100, 52), k), p.rng, k=6)
    for u0, u1 in ((38.6, 51.5), (22.5, 36.4), (7.1, 21.1)):
        m.box(STONE_M, u0, u1, 18.1, 18.75, 351.15, 351.42, (226, 228, 226), skip=("-z",))
    for v in (24.3, 19.4):
        m.box(STONE_M, 2.6, 5.0, v - 0.2, v + 0.2, 351.15, 351.4, (226, 228, 226), skip=("-z",))
    for v in (15.8, 19.0, 22.2, 24.7):
        p.post(2.8, v, 347.6, 351.0, 0.05, (96, 142, 104))
    for v in (22.3, 24.6):
        p.post(60.9, v, 347.2, 351.0, 0.05, (96, 142, 104))


def autosilo(m, d, A):
    """The car park north of the gymnasiums: two decks half a floor apart, walls of concrete. The level's ground lies at the
    height of the decks already (the survey takes them for ground)."""
    p = Pen(m, d, A, 19)
    P = [np.array(q) for q in SILO]
    ne, _, nw, sw, sm, se = P
    a, b = np.array([9.6, 81.4]), np.array([56.3, 76.0])          # the step between the decks
    hi, lo = 347.97, 346.55
    grey = (150, 146, 138)
    for poly, z in ((Polygon([sw, sm, se, b, a]), hi), (Polygon([a, b, ne, P[1], nw]), lo)):
        sk.m_flat(m, sk.ASPHALT, poly, z, (214, 212, 210), 4.0)
    wall = lambda q, x0, x1, z0, z1, t=0.24: ck_kit.bx(m, q, x0, x1, z0, z1, grey, t, 0.0, STONE_M)
    # south: a parapet over the open lower floor
    for u, v in ((sw, sm), (sm, se)):
        q = Side(u, v)
        wall(q, 0, q.L, 347.2, 348.75)
        wall(q, 0, q.L, 344.6, 346.0)
        n = max(1, round(q.L / 5.0))
        for i in range(n + 1):
            x = min(max(i * q.L / n - 0.2, 0), q.L - 0.4)
            wall(q, x, x + 0.4, 345.9, 347.3)
        q.panel(m, STONE_M, box(0, 345.9, q.L, 347.3), (34, 34, 36), 0.02)
    q = Side(a, sw)
    wall(q, 0, q.L, 344.6, 348.75)
    q = Side(nw, a)
    wall(q, 0, q.L, 344.6, 347.4)
    for u, v in ((ne, P[1]), (P[1], nw)):
        q = Side(u, v)
        wall(q, 0, q.L, 342.4, 347.4)
    q = Side(b, a)
    for x0, x1 in ((0.0, 1.1), (7.6, q.L - 8.0), (q.L - 2.0, q.L)):          # between the wells of the ramps
        wall(q, x0, x1, 346.0, 348.75)
    # east: a parapet, open where the two stepping stone paths arrive (wide enough for a car)
    for u, v, z in ((se, b, hi), (b, ne, lo)):
        q = Side(u, v)
        x = q.L * (0.42 if z == hi else 0.45)
        wall(q, 0, x - 2.0, z - 2.5, z + 0.8)
        wall(q, x + 2.0, q.L, z - 2.5, z + 0.8)
        m.face(sk.ASPHALT, q.P(x - 2.0, z), q.P(x - 2.0, z - 0.25, 1.8), q.P(x + 2.0, z - 0.25, 1.8), q.P(x + 2.0, z), (0, 0, 1), (214, 212, 210), 4.0)
    # the two ramps to the floor below: walled wells of pale concrete
    for u0, u1, v0, v1, z in ((11.6, 17.6, 76.3, 85.6, hi), (48.6, 55.2, 70.6, 80.0, hi)):
        m.box(STONE_M, u0, u1, v0, v1, lo - 1.0, z + 0.05, (170, 166, 156))
        for r in ((u0, u0 + 0.22, v0, v1), (u1 - 0.22, u1, v0, v1), (u0, u1, v0, v0 + 0.22), (u0, u1, v1 - 0.22, v1), ((u0 + u1) / 2 - 0.1, (u0 + u1) / 2 + 0.1, v0, v1)):
            m.box(STONE_M, *r, z, z + 0.85, (176, 172, 162), skip=("-z",))
        d.poly_flat(STONE_M, ring((u0 + 0.22, (u0 + u1) / 2 - 0.1, v0 + 0.22, v1 - 0.22)), z + 0.07, True, (58, 58, 58))
    # the bays
    white = (222, 222, 216)

    def bays(q, x0, x1, depth, z, o0=0.0):
        n = int((x1 - x0) / 2.5)
        for i in range(n + 1):
            x = x0 + i * 2.5
            c = [q.uv(x - 0.05, -o0), q.uv(x + 0.05, -o0), q.uv(x + 0.05, -o0 - depth), q.uv(x - 0.05, -o0 - depth)]
            d.poly_flat(STONE_M, c, z + 0.015, True, white)
        c = [q.uv(x0, -o0 - depth), q.uv(x0 + n * 2.5, -o0 - depth), q.uv(x0 + n * 2.5, -o0 - depth - 0.1), q.uv(x0, -o0 - depth - 0.1)]
        d.poly_flat(STONE_M, c, z + 0.015, True, white)
    bays(Side(sw, se), 0.4, 45.5, 5.0, hi, 0.4)
    bays(Side(a, b), 9.0, 38.0, 4.6, hi, 0.35)
    bays(Side(b, a), 9.5, 38.5, 4.6, lo, 0.35)
    bays(Side(ne, nw), 3.0, 45.5, 4.8, lo, 0.3)


def edificio(name, outline, zlo, zhi, draw):
    """The class case_kit.run_step wants: outline (cut away between zlo and zhi), draw(m, d, A)."""
    poly = shapely.union_all([Polygon(q).buffer(1.0, join_style="mitre") for q in outline])

    class B:
        F = FRAME
        ZLO, ZHI = zlo, zhi

        def outline(self):
            return poly

        def prop_outline(self):
            return poly.buffer(1.6, join_style="mitre")

        def build(self, A, g):
            draw(self.m, self.d, A)
    B.__name__ = name
    return B


BUILDINGS = [
    ("Corpo", [ring(grow(MAIN, 0.4))], corpo_principale),
    ("Scala", [ring((-0.6, 2.7, -38.1, -33.0))], scala),
    ("PadiglioneNord", [ring(PAV_N), ring((30.15, 33.7, -32.6, -20.3))], padiglione_nord),
    ("PadiglionePiccolo", [ring(PAV_PICCOLO), ring((27.3, 30.0, 4.7, 8.0))], padiglione_piccolo),
    ("PadiglioneSud", [ring(PAV_S)], padiglione_sud),
    ("Blocco1", [ring(BLOCCO_1)], blocco_1),
    ("Blocco2", [ring(BLOCCO_2), CURVA, ring((65.9, 74.5, -128.2, -126.0))], blocco_2),
    ("Palestre", [ring(PALESTRE), ring((2.5, 61.6, 15.4, 25.4)), ring((56.4, 61.8, 10.9, 25.4))] + [ring(r) for r in MONITORI], palestre),
    ("Autosilo", [SILO], autosilo),
]


def footprints():
    """The outlines on the level (x, y): dati/luoghi_ticino.json holds the same."""
    out = []
    for _, polys, _ in BUILDINGS:
        u = shapely.union_all([Polygon(q).buffer(0.6, join_style="mitre") for q in polys])
        out.append(Polygon([tuple(FRAME.W(x, y, 0)[:2]) for x, y in u.exterior.coords]))
    return out


def clear_plants(root):
    """The plants of the forest out of the new walls: all that stands inside, the trees whose crown would reach in."""
    zi = bng.LevelFiles(root)
    solid = shapely.union_all(footprints())
    crown = solid.buffer(2.6)
    new, gone = {}, 0
    for f in zi.namelist():
        if not (f.startswith(f"levels/{LEVEL_NAME}/forest/") and f.endswith(".forest4.json")):
            continue
        name = f.rsplit("/", 1)[1]
        if name.startswith("prop_"):
            continue
        area = crown if name.startswith(("tree_", "far_")) else solid
        a, b, c, e = area.bounds
        rows = [ln for ln in zi.read(f).decode("utf-8").splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in rows]).reshape(-1, 2)
        hit = (P[:, 0] > a) & (P[:, 0] < c) & (P[:, 1] > b) & (P[:, 1] < e)
        hit[hit] = shapely.contains_xy(area, P[hit, 0], P[hit, 1])
        if hit.any():
            gone += int(hit.sum())
            new[f] = "".join(ln + "\n" for ln, h in zip(rows, hit) if not h).encode("utf-8")
    if new:
        write(zi, new)
    print(f"liceo_mendrisio: {gone} plants out of the buildings", flush=True)
    return gone


def liceo_step(root, report=None):
    if not luoghi.places("liceo_mendrisio"):
        print("liceo_mendrisio: not in this build, nothing done", flush=True)
        return 0
    clear_plants(root)
    return ck.run_step("liceo_mendrisio", [edificio(n, o, 342.0, 372.0, f) for n, o, f in BUILDINGS], textures, root, report, 350, mats=ck_kit.materials)


if __name__ == "__main__":
    sys.exit(liceo_step(sys.argv[1]))
