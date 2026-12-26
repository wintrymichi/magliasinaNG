"""Piazza del Ponte and the Corso Bello at Mendrisio by hand from free photos (2026-12-26): the salmon palace and the orange one
with its stone arcades, the white and the brown arcaded houses, the pink chemist's, both rows of the Corso up to the bank, the
square in granite slabs, the street in grey setts between strips of slabs.

Photos: docs/mendrisio_centro_foto.md. Nothing of them is a texture; every shop has a made-up name.
"""
import shapely
from shapely.geometry import Polygon, box
import bellinzona_kit as bk
import case_kit as kit
import facciate as fc
from bellinzona_piazza import cafe
from case_kit import PLASTER
from facciate import DEPTH, STONE, arch, rect
from locarno_case import GRANITE, PALE, corners, house
from locarno_nord import grooves
from lugano_riva import METAL, Row, even, text
from mendrisio_case import BOARDS, ORIGIN_Z, arcate, beside, casa, cells, drawn, lastrico, materials, shops, take_props, tinta

SALMON, WHITE, YELLOW, BROWN, ROSE = (244, 186, 156), (240, 238, 230), (248, 204, 124), (176, 132, 94), (242, 214, 204)
CREAM, OCHRE, PEACH, PINK, ORANGE = (246, 232, 196), (222, 184, 124), (246, 208, 172), (240, 178, 160), (238, 158, 96)
TRIM, SLATE, OLIVE, GREYPINK, TAUPE = (236, 230, 216), (112, 116, 120), (186, 178, 142), (214, 198, 190), (190, 176, 158)
SOLDI = (228, 146, 62)
N = Row(1.0, 1.0, 0.58, 0.2, frame=0.12)                   # a plain floor of windows
D = N._replace(k=0.72, up=0.05, sill=None)                 # the floor with the balcony doors
LOW = Row(0.62, 0.9, 0.48, 0.24, frame=0.1)                # the small windows under the roof


def joints(low, step=0.42):
    """A plastered ground floor with the joints of big blocks."""
    def draw(f, z):
        low(f, z)
        for a, b in ((0.0, 0.55), (f.L - 0.55, f.L)):
            grooves(f, f.G + 0.5, z - 0.2, a, b, step)
    return draw


# ------------------------------------------------------------------ round the square
def _svicca(n, doors, bal, signs=(), high=4.0):
    ax = even(n)
    return casa([D._replace(iron=bal, bw=1.7, hat="flat"), N], ax, SALMON, WHITE, joints(shops(WHITE, doors, ring=(206, 204, 198), trim=WHITE, signs=signs)), high=high, shut="g_bianco", edge=(116, 82, 66))


SALMONE = corners("Salmone", [(9560.6, -13320.95), (9559.0, -13328.66), (9554.75, -13330.5), (9549.7, -13330.27), (9549.5, -13323.4), (9552.75, -13321.41), (9555.15, -13320.34)], 354.2, 366.4, [
    _svicca(3, [(0.2, 1.2, 1.7, "f_media", "rect", 1.0), (0.5, 1.3, 2.7, "porta", "arch"), (0.8, 1.2, 1.7, "f_media", "rect", 1.0)], ()),
    _svicca(1, [(0.5, 2.2, 2.9, "negozio_a", "arch")], (0,)),
    _svicca(2, [(0.27, 1.8, 2.9, "negozio_a", "arch"), (0.75, 1.8, 2.9, "negozio_b", "arch")], (0, 1), [("s_svicca", 0.5, 2.6, 0.5, 3.2)]),
    _svicca(3, [(0.17, 1.6, 2.9, "porta", "arch"), (0.5, 1.7, 2.9, "negozio_b", "arch"), (0.83, 1.7, 2.9, "negozio_a", "arch")], (1,), [("s_svicca", 0.6, 2.6, 0.5, 3.2)]),
    _svicca(1, [(0.5, 1.6, 2.8, "negozio_b", "arch")], (0,)),
    _svicca(1, [(0.5, 1.0, 1.7, "f_media", "rect", 1.0)], ())], back=0.8)


def _giallo(n, arches, bal):
    def extra(f, z):
        f.cornice(f.z1 - 0.5, 0.38, 0.4, PALE, dentil=0.5)
        f.quoins(z, f.z1 - 0.55, PALE, ((0.0, 1), (f.L, -1)))
    ax = even(n)
    return casa([D._replace(stone=bal, bw=2.0, hat="flat", cell="f_rolle", frame=0.2), N._replace(cell="f_rolle", frame=0.2, hat="flat"), N._replace(cell="f_rolle", frame=0.16), LOW], ax, SOLDI, PALE,
                arcate(arches, PALE, ["negozio_b", "bar", "negozio_a"], spring=2.35, pier=0.95, ring=(196, 192, 184), mat=STONE), high=4.4, edge=(108, 92, 82), base=None, extra=extra)


GIALLO = corners("Soldi", [(9562.0, -13344.75), (9549.69, -13345.6), (9549.63, -13334.4), (9566.17, -13334.63)], 354.2, 370.3, [_giallo(4, 3, (1, 2)), _giallo(3, 3, (1,)), _giallo(5, 4, (1, 3))], back=0.9)
BIANCO = [house("Bianco", (9532.32, -13352.05), (9541.1, -13348.5), 354.0, 368.4, casa(
    [D._replace(run=(0.06, 0.94, "iron"), hat="flat"), N._replace(iron=(1,)), N], even(3), WHITE, (222, 220, 212),
    arcate(3, WHITE, ["negozio_a", "bar", "negozio_b"], spring=2.2, pier=0.62, column=0.2, ring=(214, 212, 206)), high=4.1, shut="g_grigio", base=None), back=0.8)]


def _bruno(n, arches, paired=True):
    """Pairs of round-headed windows over grey stone arches on columns, wide eaves on brackets."""
    ax = [x + s for x in even(n) for s in ((-0.16 / n, 0.16 / n) if paired else (0.0,))]
    row = Row(1.0, 0.85, 0.6, 0.18, shape="arch", cell="f_scura", frame=0.12)
    return casa([row._replace(iron=(1, 2 * n - 2) if n > 2 else (), bw=1.9), row, row._replace(h=0.86, k=0.55)], ax, BROWN, (196, 188, 174),
                arcate(arches, (178, 176, 168), ["negozio_a", "negozio_b", "bar", "negozio_a"], spring=2.35, pier=0.62, column=0.2, ring=(160, 158, 152), mat=STONE), high=4.0, over=1.1, base=None,
                under=(112, 80, 58))


BRUNO = corners("Bruno", [(9541.0, -13348.45), (9544.42, -13348.89), (9563.82, -13366.22)], 354.0, 368.3, [_bruno(1, 1), _bruno(7, 8)], back=0.8)


def _farmacia(n, doors, signs=(), awn=()):
    def cross(f, z):
        for u in (f.L - 0.35,):
            for w, h in ((0.75, 0.25), (0.25, 0.75)):
                f.d.box(METAL, u - 0.05, u + 0.05, DEPTH + 0.5 - w / 2, DEPTH + 0.5 + w / 2, z - 0.4 - h / 2, z - 0.4 + h / 2, (40, 150, 74), 2.0)
    return casa([N._replace(iron=(n // 2,), bw=1.6), N, Row(0.62, 0.8, 0.55, 0.22, shape="arch", frame=0.1)], even(n), ROSE, WHITE,
                shops(ROSE, doors, ring=(44, 104, 72), trim=WHITE, signs=signs, awns=awn), high=3.9, shut="g_scuro", extra=cross if signs else None)


FARMACIA = corners("Farmacia", [(9523.4, -13342.05), (9529.9, -13340.9), (9531.0, -13348.03), (9521.88, -13351.35)], 353.9, 367.8, [
    _farmacia(2, [(0.3, 2.0, 2.4, "f_vetrina", "rect", 0.4), (0.75, 1.8, 2.8, "negozio_b")], [("s_farma", 0.5, 4.4, 0.46, 3.2)]),
    _farmacia(2, [(0.27, 2.2, 2.4, "f_vetrina", "rect", 0.4), (0.72, 2.2, 2.4, "f_vetrina", "rect", 0.4)], [("s_farma", 0.5, 4.4, 0.46, 3.2)]),
    _farmacia(3, [(0.17, 1.9, 2.4, "f_vetrina", "rect", 0.4), (0.5, 1.3, 2.8, "negozio_b"), (0.83, 1.9, 2.4, "f_vetrina", "rect", 0.4)], [("s_farma", 0.5, 4.4, 0.46, 3.2)])], back=0.8)

# ------------------------------------------------------------------ the Corso, north side (from the square to the west)
VERDE = (70, 104, 84)
NORD = [
    house("CorsoPallido", (9521.84, -13351.28), (9513.2, -13356.67), 353.9, 365.2, casa(
        [N._replace(iron=(1,)), N], even(3), CREAM, WHITE, shops((228, 222, 206), [(0.2, 2.0, 2.6, "negozio_a"), (0.52, 1.2, 2.6, "porta", "arch"), (0.82, 2.0, 2.6, "negozio_b")], signs=[("s_ottica", 0.2, 1.9, 0.4, 2.8)]),
        high=3.8, shut="g_grigio")),
    house("Amplifono", (9513.16, -13356.61), (9495.89, -13364.41), 353.9, 369.3, casa(
        [D._replace(iron=(1, 4), bw=1.7, hat="flat"), N, N, LOW], even(6), ORANGE, (250, 226, 190),
        joints(shops(CREAM, [(0.09, 2.1, 2.7, "negozio_b"), (0.27, 2.1, 2.7, "negozio_b"), (0.45, 1.5, 3.0, "portone", "arch"), (0.63, 2.1, 2.7, "negozio_a"), (0.8, 2.1, 2.7, "negozio_a"), (0.94, 1.0, 2.5, "porta")],
              trim=(250, 226, 190), signs=[("s_ampli", 0.18, 4.4, 0.5, 2.95), ("s_moda", 0.72, 3.6, 0.5, 2.95)])), high=4.0, shut="g_bruno")),
    house("Libreria", (9496.43, -13364.71), (9485.25, -13367.82), 353.9, 363.8, casa(
        [N, N], even(4), PINK, WHITE, shops((66, 98, 132), [(0.14, 2.2, 2.5, "f_vetrina", "rect", 0.35), (0.37, 1.2, 2.8, "negozio_a"), (0.6, 2.2, 2.5, "f_vetrina", "rect", 0.35), (0.86, 1.9, 2.8, "negozio_b")], mat=STONE,
                                                    signs=[("s_libri", 0.36, 5.0, 0.5, 3.0)]), high=3.8, shut="g_bianco")),
    house("Parrucca", (9483.36, -13366.45), (9467.25, -13370.46), 354.2, 364.2, casa(
        [N._replace(iron=(1, 3), bw=1.6), N], even(5), PEACH, WHITE, shops(PEACH, [(s, 2.1, 2.6, c) for s, c in zip(even(5), ("negozio_a", "negozio_b", "bar", "negozio_a", "negozio_b"))], trim=WHITE,
                                                                       awns=[(0.2, 5.0, 1.2, (120, 34, 48), "s_taglio"), (0.62, 5.0, 1.2, (120, 34, 48), None)]), high=3.8, shut="g_bruno")),
]


def _banca(f, z):
    shops((132, 136, 138), [(s, 1.5, 2.7, c, "rect", 0.3 if c != "negozio_b" else 0.0) for s, c in zip(even(6), ("f_scura", "f_scura", "negozio_b", "f_scura", "f_scura", "f_scura"))], mat=STONE)(f, z)
    cuts = [rect(f.x(s), f.G, 1.55, 3.05) for s in even(6)]
    for i in range(1, 9):                                    # stripes of dark slate
        s = box(0, f.G + 0.42 * i, f.L, f.G + 0.42 * i + 0.16)
        for h in cuts:
            s = s.difference(h)
        f.relief(s, DEPTH - 0.01, DEPTH + 0.02, (74, 80, 86))
    f.sign("s_banca", f.x(0.5), f.G + 3.35, 4.2, 0.5, DEPTH + 0.03)


BANCA = [house("Banca", (9456.44, -13371.8), (9440.1, -13377.76), 354.6, 370.1, casa(
    [Row(1.0, 0.85, 0.72, 0.1, cell="f_scura", frame=0.1, hat="flat"), N._replace(w=0.85, k=0.66), N._replace(w=0.85)], even(7), (248, 218, 132), TRIM, _banca, high=4.2, shut="g_grigio"))]


# ------------------------------------------------------------------ the Corso, south side (from the west to the square)
def _grande(f, z):
    shops((206, 200, 188), [(0.14, 2.0, 2.6, "f_scura", "rect", 0.6), (0.5, 3.0, 3.8, "portone", "arch"), (0.86, 2.0, 2.6, "f_scura", "rect", 0.6)], mat=STONE)(f, z)
    f.relief(fc.around(arch(f.x(0.5), f.G, 3.0, 3.8), 0.4), DEPTH - 0.01, DEPTH + 0.12, PALE)
    grooves(f, f.G + 0.5, z - 0.1, 0, f.L, 0.45, [arch(f.x(0.5), f.G, 3.9, 4.3), *[rect(f.x(s), f.G, 2.1, 3.3) for s in (0.14, 0.86)]])


def _bugne(doors, cuts):
    def low(f, z):
        shops(OCHRE, doors, mat=STONE, ring=(204, 168, 112))(f, z)
        grooves(f, f.G + 0.5, z - 0.1, 0, f.L, 0.45, [rect(f.x(s), f.G, w, 3.3) for s, w in cuts])
    return low


def _passo(f, z):
    """The round passage under a room with one balcony."""
    a = arch(f.x(0.5), f.G, 2.5, 3.2)
    f.wall(f.z0, z, WHITE, PLASTER, [(a, "cancello")])
    f.relief(fc.around(a, 0.22), DEPTH - 0.01, DEPTH + 0.05, GRANITE)


SUD = [
    house("Grande", (9426.57, -13395.67), (9439.5, -13388.19), 356.5, 372.6, casa(
        [D._replace(stone=(2,), bw=3.2, hat="tri"), N._replace(hat="flat"), N], even(5), CREAM, PALE, _grande, high=4.8, shut="g_verdino")),
    house("Quattordici", (9437.38, -13386.1), (9445.64, -13383.05), 356.0, 370.8, casa(
        [D._replace(iron=(0, 1, 2), bw=1.6), N._replace(iron=(1,)), N], even(3), OCHRE, (240, 214, 164), _bugne([(0.22, 1.9, 2.7, "negozio_b"), (0.55, 1.3, 2.7, "porta", "arch"), (0.84, 1.7, 2.7, "negozio_a")],
        [(0.22, 2.2), (0.55, 1.7), (0.84, 2.0)]), high=4.1, shut="g_bianco")),
    house("Sedici", (9445.57, -13383.94), (9452.27, -13381.46), 356.0, 371.0, casa(
        [D._replace(iron=(0, 1), bw=1.7), N, N], even(2), (230, 198, 146), (244, 222, 178), _bugne([(0.3, 2.4, 2.7, "negozio_a"), (0.78, 1.3, 2.7, "porta", "arch")], [(0.3, 2.7), (0.78, 1.7)]), high=4.1, shut="g_bianco")),
    house("Risotteria", (9452.22, -13381.33), (9466.53, -13377.23), 355.4, 371.0, casa(
        [D._replace(iron=(2,), bw=2.2), N, N], even(5), WHITE, (220, 222, 222), shops((232, 228, 218), [(0.1, 1.9, 2.7, "bar"), (0.3, 1.9, 2.7, "bar"), (0.5, 1.3, 2.7, "porta", "arch"), (0.7, 2.0, 2.7, "negozio_b"), (0.9, 1.9, 2.7, "negozio_b")],
        trim=WHITE, signs=[("s_medico", 0.8, 3.2, 0.46, 2.95)], awns=[(0.2, 5.2, 1.5, (200, 48, 44), "s_riso")]), high=4.1, shut="g_perla")),
    house("Passaggio", (9466.55, -13377.31), (9470.88, -13376.38), 355.4, 367.8, casa([D._replace(iron=(0,), bw=2.6, w=1.2), N], [0.5], WHITE, (220, 222, 222), _passo, high=4.1, shut="g_perla")),
    house("Crema", (9474.96, -13375.77), (9490.92, -13374.61), 354.8, 367.4, casa(
        [D._replace(iron=(2,), bw=2.0, hat="flat"), N, LOW], even(5), CREAM, WHITE, joints(shops((236, 226, 200), [(0.1, 1.8, 1.7, "f_vetrina", "rect", 0.9), (0.3, 1.8, 1.7, "f_vetrina", "rect", 0.9), (0.5, 1.5, 2.8, "porta", "arch"),
        (0.7, 1.8, 2.5, "negozio_b"), (0.9, 1.8, 1.7, "f_vetrina", "rect", 0.9)], ring=WHITE, trim=WHITE)), high=3.9, shut="g_verdino")),
    house("Vittorio", (9490.89, -13373.47), (9503.16, -13368.94), 354.6, 368.7, casa(
        [D._replace(run=(0.2, 0.8, "iron")), N._replace(iron=(1, 2)), N], even(4), TAUPE, TRIM, shops((110, 92, 78), [(0.14, 2.4, 2.8, "bar"), (0.4, 1.3, 2.8, "bar"), (0.63, 2.4, 2.8, "bar"), (0.89, 1.2, 2.6, "porta")], mat=STONE,
        signs=[("s_vittorio", 0.4, 4.0, 0.5, 3.35)], awns=[(0.4, 8.0, 1.9, (238, 234, 224), None)]), high=4.1, shut="g_bruno")),
    *corners("Fasce", [(9503.18, -13369.01), (9511.94, -13367.44), (9514.16, -13372.12)], 354.6, 367.5, [casa(
        [N._replace(iron=(1,)), N], even(n), GREYPINK, WHITE, shops((190, 172, 164), d, ring=WHITE, trim=WHITE), high=3.9, shut="g_grigio") for n, d in (
        (3, [(0.18, 2.0, 2.7, "negozio_a"), (0.5, 1.4, 2.7, "porta", "arch"), (0.82, 2.0, 2.7, "negozio_b")]), (2, [(0.3, 1.6, 2.5, "f_vetrina", "rect", 0.4)]))], back=0.8),
    *corners("Oliva", [(9514.86, -13361.7), (9523.57, -13356.31), (9531.88, -13352.16)], 354.0, 367.7, [casa(
        [N._replace(iron=b), N, LOW], even(n), OLIVE, (222, 216, 190), joints(shops((198, 192, 164), d, ring=(222, 216, 190), trim=(222, 216, 190), signs=s)), high=3.9, shut="g_grigio") for n, b, d, s in (
        (3, (1,), [(0.2, 2.1, 2.7, "f_vetrina", "rect", 0.3), (0.52, 1.5, 3.0, "portone", "arch"), (0.82, 2.0, 2.7, "negozio_a")], ()),
        (3, (), [(0.2, 2.2, 2.7, "negozio_b"), (0.52, 1.2, 2.7, "negozio_b"), (0.82, 2.2, 2.7, "negozio_a")], [("s_rosso", 0.35, 4.6, 0.55, 2.95)]))], back=0.8),
]
FACADES = [*SALMONE, *GIALLO, *BIANCO, *BRUNO, *FARMACIA, *NORD, *BANCA, *SUD]
TINTE = [tinta("SalmoneDietro", [(9560.6, -13320.95), (9559.0, -13328.66), (9554.75, -13330.5), (9549.7, -13330.27), (9549.4, -13321.0), (9550.0, -13318.0), (9554.3, -13316.6), (9555.2, -13320.3)], SALMON, SALMONE),
         tinta("SoldiDietro", [(9562.0, -13344.75), (9549.69, -13345.6), (9549.63, -13334.4), (9566.2, -13334.63), (9565.9, -13345.96)], SOLDI, GIALLO),
         tinta("BrunoDietro", [(9544.42, -13348.89), (9563.82, -13366.22), (9562.4, -13368.0), (9556.5, -13374.2), (9552.5, -13374.4), (9546.0, -13361.0), (9541.0, -13349.0)], BROWN, BRUNO)]


# ------------------------------------------------------------------ the square and the street
PIAZZA = Polygon([(9504.0, -13310.2), (9520.0, -13305.3), (9526.3, -13331.3), (9504.6, -13333.0)])
CORSO = box(9424.0, -13398.0, 9543.0, -13339.0)
OLD = (*NORD, *BANCA, *SUD, *BIANCO, FARMACIA[-1])
Selciato = lastrico("Selciato", beside(OLD))
GRID = [box(9500 + 4.0 * i, -13340, 9500 + 4.0 * i + 3.6, -13300) for i in range(8)]
Lastre = lastrico("Lastre", PIAZZA.buffer(1).intersection(shapely.unary_union(GRID)), slab=(204, 202, 196))
TAVOLI = cafe("TavoliVittorio", (9491.6, -13372.8), (9500.5, -13369.5), 1, 5, (96, 74, 56), [(232, 230, 224)], [])
BUILDINGS = [*FACADES, *TINTE, Selciato, Lastre, TAVOLI]
POTS = [(9509.5, -13313.0), (9514.5, -13311.6), (9511.0, -13321.0), (9516.6, -13319.4), (9512.0, -13328.6), (9518.4, -13327.0)]
BENCHES = [(9512.0, -13312.3), (9513.8, -13320.2), (9515.2, -13327.8)]


def signs(A, rng):
    text(A, "s_svicca", "SVICCA", 260, 56, (0, 122, 134), 46, sp=4)
    text(A, "s_farma", "FARMACIA AL PONTELLO", 460, 48, (22, 112, 70), 36, sp=2)
    text(A, "s_ottica", "Ottica Bellovedo", 300, 56, (60, 60, 64), 36, font=kit.SERIF)
    text(A, "s_ampli", "amplifono", 360, 50, (206, 26, 46), 44)
    text(A, "s_moda", "MODA CORSETTO", 380, 50, (92, 60, 44), 38, font=kit.SERIF, sp=2)
    text(A, "s_libri", "LIBRERIA AL PUNTE", 480, 50, (244, 240, 226), 40, sp=2)
    text(A, "s_taglio", "Taglio & Pettina", 420, 42, (246, 230, 214), 32, font=kit.SERIF)
    text(A, "s_banca", "BANCA STRADO", 420, 52, (246, 246, 244), 42, sp=3)
    text(A, "s_riso", "RISOTTERIA", 420, 42, (255, 250, 240), 34, sp=6)
    text(A, "s_medico", "MEDICO-CIAO", 380, 54, (36, 92, 140), 42)
    text(A, "s_vittorio", "BAR VITTORIOSO", 400, 50, (244, 226, 180), 38, font=kit.SERIF, sp=2)
    text(A, "s_rosso", "SCARPE GRANDI", 460, 56, (250, 244, 238), 42, sp=3, bg=(178, 34, 38, 255))


textures = drawn(1431, cells, signs)


def ponte_step(root, report=None):
    group = "mendrisio_ponte"
    fresh = not bk.has(root, group)
    if fresh:
        Selciato.parts = bk.take_ground(root, CORSO, ("mp_road_sett",))
        Lastre.parts = bk.take_ground(root, PIAZZA, ("mp_hard_asphalt",))
        bk.clear_plants(root, [PIAZZA, beside(OLD, 2.2)])
        old = Polygon([(9512.0, -13344.5), (9526.0, -13342.0), (9526.0, -13337.0), (9512.0, -13339.5)])      # the level's own chemist's sign next door
        take_props(root, shapely.union(beside(FACADES, 2.5).buffer(0.8), old), BOARDS)
    r = bk.step(group, BUILDINGS, textures, root, report, origin_z=ORIGIN_Z, near=60.0, mats=materials)
    if fresh:
        bk.plant(root, [(x, y, 0.0) for x, y in POTS], "prop_italy_city_tree_pot_wplant")
        bk.plant(root, [(x, y, 0.0) for x, y in BENCHES], "prop_clutter_city_bench_wood")
    return r
