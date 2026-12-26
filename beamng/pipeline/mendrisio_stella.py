"""Via San Damiano, Via Stella and the oratory by the convent of San Giovanni at Mendrisio by hand from free photos
(2026-12-26): the coloured houses of the old streets with their arches and shop fronts, the stone house of Piazza del Ponte 4,
the painted lanterns of the Holy Week processions over the street, the oratory of the Madonna delle Grazie, the museum's wing.

Photos: docs/mendrisio_centro_foto.md. Nothing of them is a texture; every shop has a made-up name.
"""
import shapely
from shapely.geometry import LineString, box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from bellinzona_piazza import cafe
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, lunette, rect
from locarno_case import GRANITE, PALE, corners, house
from locarno_nord import grooves
from lugano_riva import METAL, eaves, even, text
from mendrisio_case import BOARDS, ORIGIN_Z, across, beside, casa, cells, drawn, lastrico, materials, ponticello, shops, take_props, tinta, trasparente, vasi
from mendrisio_ponte import CREAM, D, LOW, N, OCHRE, PINK, TRIM, WHITE, YELLOW, joints

ROT, BLUSH, BEIGE, SALMON, PALEROSE = (214, 128, 112), (240, 200, 186), (232, 218, 188), (238, 184, 156), (244, 220, 210)
BRICK, TRAV, GREY, FIELD = (186, 112, 92), (206, 192, 164), (206, 206, 202), (196, 190, 178)
OLIVE = (172, 150, 106)
P2 = ("negozio_a", "negozio_b")


def _porte(n, w=1.9, h=2.7, door=1, kind="rect", cs=P2):
    """n shop windows evenly spread, the one numbered `door` the house door."""
    return [(s, 1.3, 2.75, "porta", "arch") if i == door else (s, w, h, cs[i % len(cs)], kind) for i, s in enumerate(even(n))]


def c(rows, n, col, trim, low, **kw):
    return casa(rows, even(n), col, trim, low, **kw)


# ------------------------------------------------------------------ Via San Damiano, the side of the tower
MENDRISINO = house("Mendrisino", (9496.64, -13278.75), (9506.57, -13284.9), 355.6, 369.5, c(
    [N, N, N], 4, CREAM, WHITE, shops((236, 160, 132), [(0.13, 1.8, 2.6, "bar"), (0.37, 1.8, 2.6, "bar"), (0.62, 1.3, 2.7, "bar"), (0.87, 1.8, 2.6, "bar")], trim=WHITE, signs=[("s_mendrisino", 0.45, 4.2, 0.5, 2.95)]),
    high=3.9, shut="g_rosso"), back=0.8)
OLIVA = corners("Olivastra", [(9473.24, -13278.12), (9478.5, -13274.86), (9482.9, -13272.92), (9486.65, -13272.6), (9496.6, -13278.72)], 354.2, 367.1, [
    c([N, N], n, OLIVE, (196, 184, 150), shops(OLIVE, d, ring=(172, 170, 162)), high=3.9, shut="g_petrolio") for n, d in (
        (2, [(0.3, 1.9, 2.7, "portone", "arch"), (0.76, 1.6, 2.4, "f_vetrina", "arch", 0.3)]), (1, [(0.5, 2.0, 2.7, "negozio_a", "arch")]), (1, [(0.5, 2.0, 2.7, "negozio_b", "arch")]),
        (4, [(0.13, 2.0, 2.7, "negozio_a", "arch"), (0.38, 2.0, 2.7, "negozio_b", "arch"), (0.63, 1.4, 2.7, "porta", "arch"), (0.87, 2.0, 2.7, "negozio_a", "arch")]))], back=0.8)


def _angolo(n, doors):
    """The orange corner house: green shutters over a grey-green ground floor."""
    return c([N, N], n, (240, 166, 84), (248, 208, 150), shops((168, 172, 156), doors, trim=(192, 194, 180)), high=3.9, shut="g_smeraldo")


ORAFO = corners("Orafo", [(9477.2, -13258.75), (9483.41, -13267.98), (9476.7, -13272.68)], 354.8, 366.6, [
    _angolo(4, [(0.12, 1.1, 1.4, "f_scura", "rect", 1.1), (0.38, 1.3, 2.6, "negozio_b"), (0.62, 1.1, 1.4, "f_scura", "rect", 1.1), (0.87, 1.1, 1.4, "f_scura", "rect", 1.1)]),
    _angolo(3, [(0.2, 1.1, 1.4, "f_scura", "rect", 1.1), (0.5, 1.7, 2.8, "porta_v", "arch"), (0.82, 1.1, 1.4, "f_scura", "rect", 1.1)])], back=1.6)
ROSSA = house("Rossa", (9468.2, -13245.42), (9477.2, -13258.75), 356.4, 369.3, c(
    [N, N, N], 5, ROT, (232, 214, 200), shops(ROT, [(0.1, 2.2, 2.9, "negozio_a", "arch"), (0.32, 2.2, 2.9, "negozio_b", "arch"), (0.53, 1.5, 2.9, "portone", "arch"), (0.73, 2.0, 2.9, "negozio_a", "arch"), (0.92, 1.6, 2.6, "porta", "arch")],
                                              ring=GRANITE), high=3.9, shut="g_scuro"), back=1.6)


def _portale(f, z):
    """Three shop windows and the tall stone portal."""
    shops(CREAM, [(0.2, 2.2, 2.8, "negozio_b"), (0.55, 1.6, 3.0, "portone", "arch"), (0.85, 1.9, 2.8, "negozio_a")])(f, z)
    f.relief(fc.around(arch(f.x(0.55), f.G, 1.6, 3.0), 0.38, foot=True), DEPTH - 0.01, DEPTH + 0.12, GRANITE)
    f.d.box(STONE, f.x(0.55) - 1.35, f.x(0.55) + 1.35, DEPTH, DEPTH + 0.28, f.G + 3.42, f.G + 3.58, GRANITE, 2.0, skip=("-v",))


CANTONI = [house("Cantoni", (9464.65, -13237.59), (9468.17, -13246.26), 357.3, 368.3, c([N._replace(hat="flat"), N], 3, CREAM, TRIM, _portale, high=3.9, shut="g_grigio",
                                                                                          extra=lambda f, z: f.quoins(z, f.z1 - 0.3, PALE, ((0.0, 1), (f.L, -1)))), back=0.8),
           *corners("Croci", [(9440.27, -13227.84), (9447.2, -13226.58), (9457.95, -13222.9), (9465.32, -13237.97)], 357.8, 371.1, [
               c([N, N, N], n, BEIGE, WHITE, shops(BEIGE, _porte(n, door=k), trim=WHITE, ring=TRIM), high=4.0, shut="g_bruno") for n, k in ((2, 0), (4, 2), (6, 3))], back=0.8)]


def _basso(f):
    """The low shop before the beige house."""
    f.wall(f.z0, f.z1, (150, 158, 146), PLASTER, [(rect(f.x(s), f.G + 0.3, 1.9, 2.3), k) for s, k in ((0.18, "f_vetrina"), (0.8, "f_vetrina"))] + [(arch(f.x(0.5), f.G, 1.3, 2.7), "porta")])
    f.band(f.z1 - 0.25, 0.25, 0.12, (190, 188, 178))


ARANCIO = [house("Arancio", (9475.0, -13268.36), (9460.94, -13281.82), 354.0, 368.2, c(
    [N, N, N], 6, BEIGE, TRIM, shops((158, 164, 150), _porte(6, 1.6, 2.4, 4), trim=(190, 188, 178)), high=3.7, shut="g_scuro"), back=0.8),
    house("ArancioBasso", (9469.78, -13277.33), (9461.56, -13282.85), 353.5, 359.3, _basso, back=0.5)]


# ------------------------------------------------------------------ Via San Damiano, the other side
def _nere(n, arches, stone=False):
    """The white house on the wide dark arches of the shops."""
    def low(f, z):
        cs = even(arches)
        w = min(3.4, f.L / arches - 0.9)
        shops(WHITE, [(s, w, 3.0, P2[i % 2], "segment") for i, s in enumerate(cs)])(f, z)
        for s in cs:
            h = fc.segment_arch(f.x(s), f.G, w, 3.0, w * 0.18)
            f.relief(fc.around(h, 0.2), DEPTH - 0.01, DEPTH + 0.06, (52, 50, 50))
        if stone:                                            # where the plaster was left off
            f.relief(box(0.1, f.G - 0.4, 1.3, z - 0.3), DEPTH, DEPTH + 0.015, FIELD, mat="mp_kit_pietrame", tile=4.0)
    return c([N, N], n, WHITE, (222, 220, 212), low, high=3.9, shut="g_grigio", base=None)


NERA = corners("Nera", [(9516.09, -13273.03), (9513.85, -13283.72), (9500.43, -13276.65), (9493.69, -13272.43), (9488.25, -13267.85), (9481.6, -13260.02)], 355.8, 367.2, [
    _nere(4, 1), _nere(5, 4, True), _nere(2, 2), _nere(2, 2), _nere(3, 2)], back=0.8)
EST = [
    house("Grigiobianca", (9481.47, -13260.24), (9476.9, -13252.9), 356.3, 370.1, c([N, N, N], 3, (228, 228, 222), WHITE, shops(GREY, _porte(3), mat=STONE), high=3.9, shut="g_bianco"), back=0.9),
    house("Marmo", (9477.24, -13252.76), (9471.48, -13242.28), 356.8, 370.9, c(
        [N._replace(iron=(1,), bw=1.7), N, N], 4, OCHRE, (238, 212, 162), shops((128, 92, 70), [(0.15, 2.4, 2.4, "f_vetrina", "rect", 0.4), (0.4, 1.4, 2.8, "negozio_b"), (0.64, 2.4, 2.4, "f_vetrina", "rect", 0.4), (0.9, 1.4, 2.7, "porta", "arch")],
                                                                              mat=STONE, signs=[("s_marmo", 0.4, 4.6, 0.5, 3.0)]), high=3.9, shut="g_bruno"), back=0.8),
    house("Cancello", (9470.86, -13241.19), (9468.39, -13236.85), 357.4, 370.7, c([N, N, N], 2, CREAM, TRIM, shops(CREAM, [(0.5, 2.5, 3.2, "cancello", "arch")], ring=GRANITE), high=4.0, shut="g_verdino"), back=0.8),
    *corners("Centralina", [(9468.42, -13236.83), (9467.09, -13233.27), (9465.08, -13223.73), (9475.81, -13221.44)], 357.4, 369.0, [
        c([N, N], n, (226, 200, 152), TRIM, shops((214, 190, 146), d, ring=(176, 170, 156), signs=s), high=3.9, shut="g_verde") for n, d, s in (
            (1, [(0.5, 1.5, 2.7, "bar", "arch")], ()), (3, [(0.2, 1.9, 2.7, "bar", "arch"), (0.5, 1.4, 2.7, "bar"), (0.8, 1.9, 2.7, "bar", "arch")], [("s_centralina", 0.5, 5.2, 0.5, 3.05)]),
            (4, _porte(4, 1.5, 2.2, 2, "arch", ("f_scura",)), ()))], back=0.8),
    house("Muraglia", (9475.85, -13221.8), (9496.59, -13218.11), 358.3, 370.2, c([N, N], 7, WHITE, TRIM, shops(WHITE, [(s, 1.1, 1.3, "f_scura", "rect", 1.3) if i != 3 else (s, 2.4, 2.9, "portone", "arch") for i, s in enumerate(even(7))],
                                                                                                         ring=GREY), high=3.8, shut="g_grigio"), back=0.8)]


# ------------------------------------------------------------------ the little square and Via Stella, west side
def _trenta(n, bal):
    return c([D._replace(stone=bal, bw=2.4, cell="f_rolle"), N._replace(stone=bal, bw=2.4, cell="f_rolle"), N._replace(cell="f_rolle")], n, (246, 224, 150), (176, 176, 158),
             shops((184, 180, 164), [(s, min(2.6, 0.75 * 3.2), 2.8, P2[i % 2]) for i, s in enumerate(even(n))], mat=STONE, trim=(196, 194, 188)), high=4.0)


def _stellina(f, z):
    shops(WHITE, [(0.18, 2.0, 2.7, "bar", "arch"), (0.5, 1.4, 2.7, "bar", "arch"), (0.82, 2.0, 2.7, "bar", "arch")], signs=[("s_stellina", 0.5, 5.4, 0.46, 3.05)])(f, z)
    grooves(f, f.G + 0.5, z - 0.1, 0, f.L, 0.4, [rect(f.x(s), f.G, w, 3.6) for s, w in ((0.18, 2.2), (0.5, 5.6), (0.82, 2.2))])


def _maspuli(f, z):
    """The hardware shop's old front of grey stone, its long board over it."""
    shops((166, 168, 166), [(s, 2.1, 2.7, "f_vetrina" if i != 2 else "negozio_a", "rect", 0.25 if i != 2 else 0.0) for i, s in enumerate(even(5))], mat=STONE, ring=(136, 138, 138), trim=(186, 186, 182))(f, z)
    f.d.box(METAL, 0.3, f.L - 0.3, DEPTH, DEPTH + 0.1, f.G + 3.12, f.G + 3.66, (46, 48, 50), 2.0, skip=("-v",))
    f.sign("s_maspuli", f.x(0.5), f.G + 3.16, 9.6, 0.46, DEPTH + 0.1)


def _androne(f, z):
    a = arch(f.x(0.3), f.G, 3.2, 3.5)
    shops(YELLOW, [(0.08, 1.9, 2.6, "negozio_a"), (0.3, 3.2, 3.5, "cancello", "arch"), (0.5, 2.0, 2.6, "f_vetrina", "rect", 0.3), (0.64, 2.0, 2.6, "negozio_b"), (0.79, 1.3, 2.7, "porta", "arch"), (0.92, 2.0, 2.6, "negozio_a")])(f, z)
    f.relief(fc.around(a, 0.42), DEPTH - 0.01, DEPTH + 0.08, (128, 148, 158))


OVEST = [
    *corners("Trenta", [(9453.74, -13201.02), (9456.3, -13215.75), (9455.0, -13217.75), (9432.05, -13223.51)], 357.4, 371.5, [_trenta(4, (1, 2)), _trenta(1, ()), _trenta(6, (1, 4))], back=0.8),
    *corners("Biancogrigia", [(9457.99, -13189.88), (9457.75, -13197.76), (9452.07, -13198.67)], 359.0, 371.4, [
        c([D._replace(iron=(1,), bw=1.7), N._replace(iron=(1,), bw=1.7), N], 3, WHITE, GREY, shops((214, 214, 208), [(0.2, 1.4, 2.7, "porta", "arch"), (0.62, 3.0, 2.9, "negozio_b", "arch")], ring=GREY), high=3.8, shut="g_bruno"),
        c([N, N, N], 1, WHITE, GREY, shops(WHITE, [(0.5, 1.2, 1.3, "f_scura", "rect", 1.2)]), high=3.8, shut="g_bruno")], back=0.8),
    house("Arcogiallo", (9456.98, -13179.91), (9458.03, -13189.88), 359.4, 371.2, c([D._replace(iron=(1,), bw=2.2), N, LOW], 3, (244, 190, 112), WHITE, shops((244, 190, 112), _porte(3, 2.3, 2.9, 1, "arch"), ring=WHITE), high=3.9, shut="g_verdino"), back=0.8),
    house("Rosarchi", (9455.65, -13170.83), (9456.96, -13179.91), 359.6, 371.6, c([N, N, N], 3, PINK, WHITE, shops(PINK, _porte(3, 2.2, 2.8, 2, "arch"), ring=WHITE, trim=WHITE), high=3.8, shut="g_grigio"), back=0.8),
    house("Stellina", (9454.42, -13160.09), (9455.55, -13170.84), 359.6, 371.8, c([N._replace(iron=(1,), bw=1.7), N, N], 4, YELLOW, WHITE, _stellina, high=3.8, shut="g_verdino"), back=0.8),
    house("Borghetto", (9452.48, -13145.51), (9454.58, -13160.04), 359.7, 371.6, c(
        [N._replace(iron=(1, 3), bw=1.6), N, N], 5, SALMON, WHITE, shops((156, 158, 156), [(0.1, 2.2, 2.8, "negozio_a"), (0.3, 2.2, 2.4, "f_vetrina", "rect", 0.4), (0.5, 1.4, 2.8, "porta"), (0.7, 2.2, 2.4, "f_vetrina", "rect", 0.4), (0.9, 2.0, 2.8, "negozio_b")],
                                                                     mat=STONE, signs=[("s_borghetto", 0.32, 5.4, 0.5, 3.05)]), high=3.8, shut="g_bianco"), back=0.8),
    house("Maspuli", (9451.65, -13130.4), (9452.4, -13145.5), 359.7, 371.5, c([D._replace(stone=(1, 3), bw=2.1), N, N], 5, PALEROSE, PALE, _maspuli, high=4.0, shut="g_grigio"), back=0.8),
    house("Androne", (9450.01, -13106.4), (9451.65, -13130.4), 359.8, 371.6, c([N._replace(iron=(2, 5), bw=1.7), N, N], 8, YELLOW, WHITE, _androne, high=4.1, shut="g_petrolio"), back=0.8),
    house("Avorio", (9449.11, -13093.27), (9450.01, -13106.4), 359.9, 371.6, c([N, N, N], 4, BEIGE, WHITE, shops(BEIGE, _porte(4, 1.8, 2.5, 2), trim=WHITE), high=3.9, shut="g_bruno"), back=0.8),
    *corners("Mattone", [(9432.67, -13082.37), (9445.12, -13079.7), (9448.82, -13079.53), (9449.26, -13093.26)], 359.2, 372.4, [
        c([N, N, N], n, BRICK, (226, 208, 190), shops((104, 106, 108), _porte(n, 1.9, 2.7, k), mat=STONE, trim=(150, 150, 148)), high=4.0, shut="g_bianco") for n, k in ((4, 2), (1, 9), (4, 1))], back=0.8)]


# ------------------------------------------------------------------ Via Stella, east side
def _hotel(n, signs=(), w=1.8):
    return c([D._replace(iron=(n // 2,), bw=2.0), N, N, LOW], n, (242, 240, 226), (214, 214, 200), shops((236, 234, 220), _porte(n, w, 2.7, 1, cs=("bar",)), trim=WHITE, signs=signs), high=4.0, shut="g_verde")


def _cieco(f):
    """The hotel's blind side towards the little square: three small windows at the foot, three above."""
    f.wall(f.z0, f.z1, (242, 240, 226), PLASTER, [(rect(f.x(s), f.G + 1.1, 1.3, 1.1), "f_scura") for s in (0.2, 0.5, 0.8)] + [(rect(f.x(0.85), f.G + z, 0.9, 1.4), "f_media") for z in (5.0, 8.2, 11.2)])
    f.d.box(STONE, 0, f.L, DEPTH, DEPTH + 0.05, f.z0, f.G + 0.4, (178, 176, 170), 2.0, skip=("-v",))
    f.sign("s_camere", f.x(0.12), f.G + 4.2, 2.0, 0.4)
    eaves(f, f.z1, 0.65, 0.12, (120, 84, 66))


def _portale_rosa(n, door):
    def low(f, z):
        shops(BLUSH, [(s, 1.0, 1.4, "f_scura", "rect", 1.2) for s in even(n)] if not door else [(0.5, 1.7, 2.9, "portone", "arch")])(f, z)
        if door:                                             # the portal of big rough blocks
            h, a = arch(f.x(0.5), f.G, 1.7, 2.9), arch(f.x(0.5), f.G, 2.7, 3.45)
            f.relief(a.difference(h), DEPTH - 0.01, DEPTH + 0.1, (190, 184, 170))
            grooves(f, f.G + 0.2, f.G + 2.2, f.x(0.5) - 1.3, f.x(0.5) + 1.3, 0.4, [h])
    return c([N, N, N, LOW], n, BLUSH, WHITE, low, high=3.8, shut="g_grigio")


ROSA_RING = [(9462.07, -13198.69), (9462.15, -13196.21), (9462.88, -13191.46), (9465.49, -13190.09), (9470.54, -13188.3), (9473.54, -13188.23)]
STELLA = [
    *corners("Sportivo", [(9475.0, -13213.13), (9464.0, -13215.42), (9462.8, -13206.29)], 358.8, 373.7, [_cieco, _hotel(3, [("s_sportivo", 0.5, 4.6, 0.5, 3.1)])], back=0.8),
    house("Verdolina", (9462.89, -13206.27), (9462.1, -13198.69), 359.0, 373.6, c([N, N, N, LOW], 3, PALEROSE, WHITE, shops(GREY, _porte(3, 1.7, 2.6, 0), mat=STONE), high=3.9, shut="g_verdino"), back=0.8),
    *corners("Rosa", ROSA_RING, 359.2, 373.6, [_portale_rosa(1, False), _portale_rosa(2, True), _portale_rosa(1, False), _portale_rosa(2, False), _portale_rosa(1, False)], back=0.8),
    *corners("Beigeangolo", [(9465.15, -13184.2), (9461.2, -13184.08), (9459.65, -13169.42), (9463.97, -13169.01)], 359.4, 370.0, [
        c([N, N], n, BEIGE, WHITE, shops(BEIGE, d, ring=TRIM, trim=TRIM), high=3.8, shut="g_bruno") for n, d in (
            (1, [(0.5, 1.4, 1.6, "f_scura", "rect", 1.0)]), (5, _porte(5, 1.9, 2.6, 2)), (1, [(0.5, 1.4, 1.6, "f_scura", "rect", 1.0)]))], back=0.8),
    *corners("Mezzaluna", [(9476.09, -13164.77), (9465.95, -13166.15), (9459.56, -13166.78), (9458.74, -13161.91)], 359.5, 370.0, [
        c([N, N], n, (206, 84, 68), CREAM, joints(shops((206, 84, 68), d, ring=CREAM, trim=CREAM, signs=s, awns=a)), high=3.8, shut="g_bianco", extra=lambda f, z: f.quoins(z, f.z1 - 0.3, CREAM, ((0.0, 1), (f.L, -1)))) for n, d, s, a in (
            (3, _porte(3, 1.7, 2.5, 0, cs=("bar",)), (), ()), (2, [(0.28, 1.8, 2.7, "bar"), (0.74, 1.8, 2.7, "bar")], [("s_mezza", 0.5, 4.4, 0.5, 3.05)], ()), (1, [(0.5, 2.2, 2.7, "bar")], (), [(0.5, 3.4, 1.2, CREAM, None)]))], back=0.8),
    house("Lunga", (9458.87, -13161.89), (9457.41, -13138.95), 359.6, 369.8, c([N, N], 8, (236, 196, 118), WHITE, shops((236, 196, 118), _porte(8, 1.9, 2.7, 3, "arch"), ring=(200, 190, 166)), high=3.7, shut="g_petrolio"), back=1.0),
    house("Travertina", (9457.38, -13138.95), (9456.25, -13129.5), 359.7, 371.2, c([N, N, N], 3, BEIGE, TRIM, shops(TRAV, _porte(3, 2.0, 2.7, 1), mat=STONE, trim=(178, 164, 138)), high=3.8, shut="g_verdino"), back=0.9),
    house("Pasta", (9456.4, -13129.51), (9454.95, -13112.9), 359.7, 371.4, c([N, N, N], 6, BRICK, (230, 206, 184), shops((178, 104, 84), [(0.09, 1.9, 2.6, "negozio_a"), (0.26, 1.9, 2.6, "f_vetrina", "rect", 0.3), (0.43, 1.3, 2.7, "porta", "arch"),
        (0.6, 1.9, 2.6, "f_vetrina", "rect", 0.3), (0.76, 1.3, 2.7, "negozio_b"), (0.92, 1.8, 2.6, "f_vetrina", "rect", 0.3)], ring=(214, 188, 166), signs=[("s_pasta", 0.72, 4.8, 0.5, 3.0)]), high=3.8, shut="g_verdino"), back=0.9),
    house("Ultima", (9454.96, -13112.9), (9454.9, -13107.7), 359.8, 371.4, c([N, N, N], 2, CREAM, WHITE, shops(CREAM, [(0.3, 1.2, 1.5, "f_scura", "rect", 1.1), (0.74, 1.3, 2.7, "porta", "arch")]), high=3.8, shut="g_verdino"), back=0.8)]


def _muro(gate=None, rail=True):
    """The garden wall of field stone under its granite slabs, a wooden rail on it."""
    def draw(f):
        h = [(arch(f.x(gate), f.G, 1.7, 2.7), "portone")] if gate else []
        f.wall(f.z0, f.z1, FIELD, "mp_kit_pietrame", h, tile=4.0)
        for a, _ in h:
            f.relief(fc.around(a, 0.24), DEPTH - 0.01, DEPTH + 0.06, GRANITE)
        f.d.box(STONE, 0, f.L, -0.5, DEPTH + 0.08, f.z1, f.z1 + 0.1, GRANITE, 2.0)
        if rail:
            for k in range(int(f.L / 1.6) + 1):
                u = min(f.L - 0.06, 0.06 + 1.6 * k)
                f.d.box(STONE, u - 0.05, u + 0.05, 0.0, 0.1, f.z1 + 0.1, f.z1 + 1.0, (112, 78, 52), 2.0)
            for q in (0.5, 0.95):
                f.d.box(STONE, 0, f.L, 0.0, 0.08, f.z1 + q, f.z1 + q + 0.09, (112, 78, 52), 2.0)
    return draw


MURI = [house("Giardino", (9454.83, -13108.23), (9454.27, -13102.9), 359.9, 367.0, _muro(0.5, False), back=0.7), house("Muro1", (9454.9, -13102.83), (9454.82, -13090.77), 360.0, 364.25, _muro(), back=0.4),
        house("Muro2", (9454.91, -13090.78), (9455.91, -13080.71), 360.0, 364.25, _muro(0.35), back=0.4)]


# ------------------------------------------------------------------ San Giovanni
ROUGH = (224, 218, 194)


def _oratorio(front):
    """The oratory's rough plaster: towards the street the wooden door under its lunette, beside it a small barred window and what is
    left of a fresco; the other sides bare."""
    def draw(f):
        G, m = f.G, f.L / 2
        if front:
            p = f.x(0.74)
            door, w = rect(p, G + 0.1, 1.9, 2.7), rect(f.x(0.4), G + 1.1, 0.75, 0.8)
            fan = lunette(p, G + 3.05, 1.0)
            f.wall(f.z0, f.z1, ROUGH, PLASTER, [(door, "portone"), (w, "cancello"), (fan, "f_scura"), (rect(f.x(0.3), G + 6.4, 0.8, 1.3), "f_scura")])
            for h in (door, w):
                f.relief(fc.around(h, 0.2), DEPTH - 0.01, DEPTH + 0.07, GRANITE)
            f.relief(fc.around(fan, 0.18), DEPTH - 0.01, DEPTH + 0.09, GRANITE)
            f.d.box(STONE, p - 1.35, p + 1.35, DEPTH, DEPTH + 0.2, G + 2.88, G + 3.04, GRANITE, 2.0, skip=("-v",))
            f.d.picture("mp_kit_atlas", f.x(0.3), DEPTH, G + 2.5, 1.7, 2.0, "+v", f.A, "affresco", off=0.02)
        else:
            f.wall(f.z0, f.z1, ROUGH, PLASTER, [(rect(m, G + 1.6, 0.8, 0.9), "cancello")] if f.L > 5 else [])
        f.cornice(f.z1 - 0.35, 0.35, 0.3, TRIM)
        eaves(f, f.z1, 0.45, 0.1, (124, 86, 66))
    return draw


def _museo(n):
    """The long white wing: tall barred windows below, white shutters above."""
    ax = even(n)
    return casa([N._replace(w=1.1, k=0.52), N._replace(w=1.1, k=0.5)], ax, (236, 230, 214), PALE, shops((236, 230, 214), [(s, 1.1, 2.1, "cancello", "rect", 1.1) for s in ax], ring=PALE, trim=PALE), high=4.3, shut="g_bianco")


def _arco(f):
    a = arch(f.x(0.5), f.G, 2.6, 2.9)
    f.wall(f.z0, f.z1, ROUGH, PLASTER, [(a, "cancello")])
    f.relief(fc.around(a, 0.28), DEPTH - 0.01, DEPTH + 0.08, GRANITE)
    f.d.box(STONE, 0, f.L, -0.6, DEPTH + 0.12, f.z1, f.z1 + 0.12, (150, 104, 80), 2.0)


GIOVANNI = [*corners("Oratorio", [(9469.6, -13071.08), (9458.31, -13073.89), (9455.81, -13073.43), (9454.85, -13066.6)], 360.2, 369.6, [_oratorio(False), _oratorio(False), _oratorio(True)], back=0.8),
            *corners("Museo", [(9455.29, -13066.4), (9453.35, -13047.32), (9449.3, -13024.35), (9448.16, -13016.74)], 359.6, 370.4, [_museo(6), _museo(7), _museo(2)], back=0.8),
            house("Arco", (9457.95, -13079.39), (9464.13, -13075.81), 360.6, 365.0, _arco, back=0.4)]

WEST = [MENDRISINO, *OLIVA, *ORAFO, ROSSA, *CANTONI, *ARANCIO, *OVEST]
FACADES = [*WEST, *NERA, *EST, *STELLA, *MURI, *GIOVANNI]
BY = {f.__name__: f for f in FACADES}

# ------------------------------------------------------------------ the other sides of the houses
PIETRA = tinta("Pietra", [(9498.0, -13279.6), (9506.57, -13284.9), (9511.73, -13289.32), (9517.92, -13296.3), (9517.2, -13302.4), (9505.4, -13303.6), (9497.8, -13303.0), (9497.0, -13296.0)], (204, 198, 184), [MENDRISINO],
               mat="mp_kit_pietrame", tile=4.0)
TINTE = [PIETRA, tinta("OrafoDietro", [(9477.2, -13258.75), (9483.41, -13267.98), (9476.7, -13272.68), (9473.4, -13267.6), (9474.0, -13262.0)], (240, 166, 84), ORAFO)]

# ------------------------------------------------------------------ over and on the street
LANTERNE = [trasparente("Lanterna0", *across(MENDRISINO, 0.2, BY["Nera1"]), "tela0"), trasparente("Lanterna1", *across(BY["Centralina1"], 0.45, BY["Croci2"]), "tela1"),
            trasparente("Lanterna2", *across(BY["Rosarchi"], 0.4, BY["Beigeangolo1"]), "tela2"), trasparente("Lanterna3", *across(BY["Pasta"], 0.85, BY["Androne"]), "tela0"),
            ponticello("Telaio", *across(BY["Sportivo0"], 0.8, BY["Centralina2"]))]
VASI = [vasi("VasiNera", BY["Nera1"], [(0.03, 0.75), (0.27, 0.75), (0.5, 0.75), (0.74, 0.75)]), vasi("VasiLunga", BY["Lunga"], [(0.06, 0.7), (0.31, 0.7), (0.69, 0.7)], col=(168, 104, 74)),
        vasi("VasiMuseo", BY["Museo0"], [(0.18, 0.8), (0.5, 0.8), (0.82, 0.8)]), vasi("VasiMaspuli", BY["Maspuli"], [(0.2, 0.7), (0.8, 0.7)], bloom=(228, 224, 216))]
TAVOLI = [cafe("TavoliMendrisino", (9497.6, -13279.0), (9505.4, -13283.8), 1, 4, (120, 60, 48), [(236, 226, 196)], [(2.0, 1.2, 2.0, (240, 200, 70))]),
          cafe("TavoliCentralina", (9466.8, -13231.9), (9465.3, -13224.9), 1, 3, (92, 70, 52), [(230, 226, 216)], [(1.2, 1.15, 1.9, (190, 40, 44))])]
STRADE = box(9446.0, -13290.0, 9515.8, -13079.2)
ASSE = LineString([(9511.0, -13286.3), (9498.6, -13278.2), (9490.0, -13271.6), (9485.3, -13267.4), (9479.3, -13259.4), (9469.8, -13243.4), (9466.2, -13235.0), (9461.2, -13222.8), (9460.1, -13214.5), (9458.2, -13203.0), (9459.9, -13195.0),
                   (9459.8, -13188.0), (9458.6, -13180.0), (9457.4, -13170.0), (9456.5, -13160.0), (9455.1, -13145.0), (9454.0, -13130.0), (9452.6, -13112.0), (9451.9, -13095.0), (9452.0, -13081.0)]).buffer(0.38, cap_style="flat")
Selciato = lastrico("SelciatoStella", shapely.union(beside([f for f in (*WEST, *NERA, *EST, *STELLA, *MURI) if f.__name__ not in ("Muraglia", "ArancioBasso")], 1.0), ASSE))
BUILDINGS = [*FACADES, *TINTE, Selciato, *LANTERNE, *VASI, *TAVOLI]


# ------------------------------------------------------------------ pictures
def fresco(A, rng):
    from mendrisio_chiesa import station
    A.put("affresco", station(rng, 1))


def signs(A, rng):
    text(A, "s_mendrisino", "BAR MENDRISINO", 420, 52, (120, 36, 34), 40, font=kit.SERIF, sp=2)
    text(A, "s_marmo", "Profumi di Boccetta", 440, 50, (240, 222, 190), 38, font=kit.SERIF)
    text(A, "s_centralina", "OSTERIA CENTRALINA", 500, 50, (110, 40, 32), 40, font=kit.SERIF, sp=3)
    text(A, "s_stellina", "RISTORANTE STELLINA", 520, 46, (60, 60, 66), 38, font=kit.SERIF, sp=3)
    text(A, "s_maspuli", "ANGELO MASPULI   FERRAMENTINA   CHINCAGLIOTTI", 960, 46, (232, 224, 200), 36, sp=2)
    text(A, "s_borghetto", "VECCHIO BORGHETTO", 520, 50, (120, 34, 40), 40, font=kit.SERIF, sp=3)
    text(A, "s_camere", "CAMERINE", 260, 50, (40, 90, 60), 38, sp=4)
    text(A, "s_sportivo", "BAR SPORTIVELLO", 440, 50, (40, 90, 60), 42, sp=3)
    text(A, "s_mezza", "PIZZERIA LUNETTA", 420, 50, (250, 238, 210), 38, font=kit.SERIF, sp=2)
    text(A, "s_pasta", "PASTA FRESCHISSIMA", 460, 50, (250, 238, 214), 38, font=kit.SERIF, sp=2)


textures = drawn(1798, cells, fresco, signs)


def stella_step(root, report=None):
    group = "mendrisio_stella"
    if not bk.has(root, group):
        Selciato.parts = bk.take_ground(root, STRADE, ("mp_road_sett",))
        bk.clear_plants(root, [ASSE.buffer(1.6), beside(GIOVANNI, 2.0)])
        take_props(root, beside(FACADES, 2.5).buffer(0.8), BOARDS)
    return bk.step(group, BUILDINGS, textures, root, report, origin_z=ORIGIN_Z, near=60.0, mats=materials)

