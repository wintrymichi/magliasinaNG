"""Liceo cantonale di Lugano 2 at Savosa by hand (2026-12-25, michi: "puoi modellare manualmente i licei di lugano?").

From swisstopo's orthophoto and the survey's volumes: a long flat main block of 1972 with rows of blue-grey roof lights,
two pairs of wings stepping down the slope to the north-west, three classroom blocks and two cream half-round stairs on the
garden side, a gym with a ridge of blue-green glass, a long low annex, covered ways, the red sports court's neighbour. No
free photo shows the fronts: pale concrete with bands of windows and a white roof edge is an ASSUMPTION, to be corrected
when a photo turns up. Company names: none.
"""
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
import case_kit as kit
import facciate as fc
import licei_kit as lk
import lugano_riva as lr
from breno import Frame
from facciate import DEPTH, STONE, rect
from licei_kit import ATLAS, METAL, House, bays, plain

PALE, WHITE, CREAM, ORANGE = (212, 208, 196), (238, 238, 234), (238, 226, 196), (206, 84, 44)
HALL = [(4978.88, 2971.30), (5037.6, 3040.9), (5055.56, 3025.69), (4996.80, 2956.15)]
UPPER = ([(4973.2, 2976.1), (4998.0, 3005.3), (5003.6, 3000.6), (4978.9, 2971.3)],
         [(4996.5, 3015.5), (5021.2, 3044.7), (5032.7, 3035.1), (5008.0, 3005.8)])
LOWER = ([(4972.3, 2986.7), (4992.1, 3010.3), (4998.0, 3005.3), (4978.2, 2981.8)],
         [(4990.7, 3020.4), (5015.5, 3049.6), (5021.3, 3044.7), (4996.6, 3015.5)])
ROOMS = ([(4998.8, 2958.5), (5011.4, 2973.5), (5020.6, 2965.4), (5009.6, 2948.9)],
         [(5030.6, 2980.5), (5022.9, 2987.1), (5035.6, 3002.1), (5041.5, 2997.0)],
         [(5046.1, 3004.7), (5041.2, 3008.8), (5052.1, 3021.7), (5055.7, 3018.7)])
STAIRS = (((5014.2, 2977.0), (5016.6, 2974.9)), ((5038.4, 3005.4), (5040.9, 3003.3)))
ENTRANCE = [(5043.5, 3035.9), (5048.4, 3041.7), (5055.1, 3036.1), (5050.1, 3030.2)]
GYM = [(5053.6, 2969.6), (5065.7, 2983.8), (5100.1, 2954.7), (5088.0, 2940.4)]
GYM_SIDE = [(5048.1, 2963.1), (5053.6, 2969.6), (5088.0, 2940.4), (5082.6, 2934.0)]
ANNEX = [(5034.9, 2961.9), (5041.0, 2969.1), (5080.6, 2935.7), (5074.4, 2928.5)]
PAVILION = [(5063.4, 2999.9), (5069.7, 3011.1), (5098.0, 2995.0), (5093.6, 2987.1)]
WAYS = (([(5019.1, 2982.5), (5021.1, 2984.9), (5040.9, 2968.6), (5038.8, 2966.2)], 374.0),
        ([(5053.3, 3027.6), (5049.9, 3030.5), (5082.9, 3069.8), (5086.3, 3067.0)], 374.1),
        ([(4991.1, 2961.0), (4994.5, 2958.1), (4985.5, 2947.7), (4982.2, 2950.6)], 374.1))
LONG = np.array([5037.6 - 4978.88, 3040.9 - 2971.30]) / 91.06      # along the main block, to the north-east
ACROSS = np.array([LONG[1], -LONG[0]])                               # towards the garden
ORIGIN = np.array(HALL[0])


def ribbon(f):
    bays(f, PALE, fascia=WHITE)


def high(f):
    """The gym: closed walls, a band of glass under the roof."""
    n = int(f.L / 3.4)
    w = f.L / n
    f.wall(f.z0, f.z1, PALE, lk.BOARDS, [(rect((i + 0.5) * w, f.z1 - 2.6, w - 0.5, 1.7), "nastro") for i in range(n)])
    f.band(f.z1 - 0.45, 0.47, 0.05, WHITE)
    for i in range(1, n, 2):                                 # the ends of the red beams
        f.d.box(METAL, i * w - 0.16, i * w + 0.16, DEPTH, DEPTH + 0.55, f.z1 - 0.95, f.z1 - 0.5, ORANGE, 2.0, skip=("-v",))


def doors(f):
    n = max(2, int(f.L / 2.0))
    w = f.L / n
    f.wall(f.z0, f.z1, PALE, lk.BOARDS, [(rect((i + 0.5) * w, f.z1 - 3.4, w - 0.14, 2.6), "vetri") for i in range(n)] if f.L > 5 else [])
    f.band(f.z1 - 0.45, 0.47, 0.05, WHITE)


class LiceoDue(House):
    PTS = (HALL, *UPPER, *LOWER, *ROOMS, *([tuple(p) for p in lk.capsule(a, b, 3.0)] for a, b in STAIRS), ENTRANCE,
           GYM, GYM_SIDE, ANNEX, [(5062.4, 2999.4), (5069.2, 3012.3), (5099.4, 2995.2), (5092.4, 2982.8)],
           [tuple(p) for p in lk.capsule((5051.2, 2968.2), (5088.5, 2937.0), 2.2)], *(w for w, _ in WAYS))
    ZLO, ZHI = 355.0, 386.0

    def draw(self, p):
        half = [(lk.capsule(a, b, 2.9), 376.3) for a, b in STAIRS]
        p.plan([(HALL, 378.7)] + [(q, 373.8) for q in UPPER] + [(q, 368.8) for q in LOWER] + [(q, 374.9) for q in ROOMS] + half
               + [(ENTRANCE, 370.3), (GYM, 379.9), (GYM_SIDE, 379.9), (ANNEX, 377.3)])
        foot = lambda P: min(p.low_ground(*q) for q in P) - 1.2
        for P, z in [(HALL, 378.7)] + [(q, 373.8) for q in UPPER] + [(q, 368.8) for q in LOWER]:
            p.volume(P, foot(P), z, ribbon, rim=WHITE)
        for P in ROOMS:
            p.volume(P, foot(P), 374.9, lambda f: bays(f, PALE, step=2.6, h=1.95, sill=0.7, fascia=WHITE), rim=WHITE)
        p.volume(ENTRANCE, foot(ENTRANCE), 370.3, doors, rim=WHITE)
        for P, _ in half:
            p.slab(P, 370.6, 376.3, CREAM)
        for a, b in STAIRS:                                  # a dome and a slot of glass on the round stairs
            p.slab(np.array(Point(b).buffer(0.75, quad_segs=3).exterior.coords)[:-1], 376.3, 376.75, (206, 214, 218), METAL)
            t = np.subtract(b, a) / np.linalg.norm(np.subtract(b, a))
            c = np.asarray(b) + t * 2.9
            p.at(Frame(tuple(c + np.array([-t[1], t[0]])), tuple(c)))
            p.d.picture(ATLAS, 1.0, 0.0, 372.0, 0.9, 3.7, "+v" if p.d.F.N @ t > 0 else "-v", p.A, "vetri", off=0.05)
        self.gym(p, foot)
        p.volume(PAVILION, foot(PAVILION), 377.45, lambda f: bays(f, PALE, h=1.9, top=0.6, fascia=WHITE), rim=WHITE)
        for P, z in WAYS:
            p.canopy(P, z, PALE)
        self.lights(p)
        a = np.array(HALL[1])                                # the name over the entrance, towards the car park
        p.at(Frame(tuple(a), tuple(HALL[2])))
        s = 1.0 if p.d.F.N @ LONG > 0 else -1.0
        p.d.picture("mp_kit_cut", 11.7, s * 0.02, 374.8, 9.0, 0.95, "+v" if s > 0 else "-v", p.A, "liceo", off=0.06)

    @staticmethod
    def gym(p, foot):
        p.volume(GYM, foot(GYM), 379.9, high, rim=WHITE)
        p.volume(GYM_SIDE, foot(GYM_SIDE), 379.9, plain(PALE, fascia=WHITE), rim=WHITE)
        p.volume(ANNEX, foot(ANNEX), 377.3, lambda f: bays(f, PALE, step=3.0, storey=3.4, fascia=WHITE), rim=WHITE)
        a, b = np.array((5051.6, 2967.9)), np.array((5087.0, 2938.25))   # the glass ridge between the two roofs
        F = Frame(tuple(a), tuple(b))
        p.at(F)
        L, w, z, h = float(np.linalg.norm(b - a)), 1.75, 379.7, 2.45
        n = int(round(L / 3.0))
        for i in range(n):
            u0, u1 = L * i / n, L * (i + 1) / n
            for s in (-1, 1):
                p.m.face(ATLAS, (u0, s * w, z), (u1, s * w, z), (u1, 0, z + h), (u0, 0, z + h), (0, s * h, w), (255, 255, 255), uvs=p.A.uv("cresta"))
        for u, s in ((0, -1), (L, 1)):
            p.m.tri(METAL, [F.W(u, -w, z), F.W(u, w, z), F.W(u, 0, z + h)], (*(s * F.T), 0), [(0, 0), (1, 0), (0, 1)], (92, 140, 146))
        p.at(Frame(ANNEX[1], ANNEX[2]))                      # the red pipes between annex and gym
        s = 1.0 if p.d.F.N @ np.subtract(GYM[1], GYM[0]) > 0 else -1.0
        for u in np.arange(12.0, 50.0, 4.6):
            p.d.tube(METAL, [p.d.F.W(u, -s * 0.5, 377.0), p.d.F.W(u, -s * 0.5, 378.1), p.d.F.W(u, s * 0.9, 378.1)], 0.2, ORANGE, k=7)

    @staticmethod
    def lights(p):
        """The roof lights, where the orthophoto has them: small ones in a row along both edges, long ones in the middle."""
        at = lambda u, v: ORIGIN + LONG * u + ACROSS * v
        for i in range(24):
            p.shed(at(4.6 + 3.56 * i, 3.4), ACROSS, 2.8, 1.6, 0.85, 378.35)
        for i in (1, 2, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14, 17):
            p.shed(at(5.4 + 3.56 * i, 9.6), ACROSS, 5.2, 1.6, 0.85, 378.35)
        for i in (0, 1, 2, 3, 4, 5, 10, 11, 12, 13, 18, 19, 20, 21, 22):
            p.shed(at(6.4 + 3.56 * i, 18.0), ACROSS, 2.8, 1.6, 0.85, 378.35)
        for W, z in [(q, 373.45) for q in UPPER] + [(q, 368.45) for q in LOWER]:
            a, b, c = np.array(W[0]), np.array(W[1]), np.array(W[2])
            L, D = np.linalg.norm(b - a), np.linalg.norm(c - b)
            for i in range(int(L / 4.3)):
                for v in ((D * 0.27, D * 0.75) if D > 12 else (D * 0.68,)):
                    p.shed(a + LONG * (2.6 + 4.3 * i) + ACROSS * v, ACROSS, 2.8, 1.6, 0.85, z)
        F = Frame(tuple(at(43.0, 21.6)), tuple(at(60.0, 21.6)))
        p.at(F)
        p.d.pv_rows(0, 13.5, -0.8, 0.8, 378.3, 1)
        for i in range(4):
            p.at(Frame(tuple(at(66.5 + 3.4 * i, 8.5)), tuple(at(66.5 + 3.4 * i, 14.5))))
            p.d.pv_rows(0, 5.6, -0.7, 0.7, 378.3, 1)
        rng = np.random.default_rng(3)
        for P, z, n in [(q, 374.6, 6) for q in ROOMS[:2]] + [(ROOMS[2], 374.6, 3), (ANNEX, 377.0, 14)]:
            A = np.array(P[0]), np.array(P[1]), np.array(P[3])
            lengthwise = np.linalg.norm(A[2] - A[0]) > np.linalg.norm(A[1] - A[0])
            for i in range(n):                               # the little domes
                s, t = (i // 2 + 0.6) / (n / 2 + 0.3), 0.3 + 0.36 * (i % 2)
                s, t = (t, s) if lengthwise else (s, t)
                q = A[0] + (A[1] - A[0]) * s + (A[2] - A[0]) * t + rng.normal(0, 0.15, 2)
                p.post(q, z, z + 0.4, 0.42, (222, 226, 226))


def pictures(A, rng):
    cell = kit.curtain_cell
    A.put("nastro", cell(480, 280, rng, frame=(86, 82, 78), mull=3, trans=0.3, base=(56, 68, 78), sky=52))
    A.put("vetri", cell(260, 360, rng, frame=(74, 72, 70), mull=2, trans=0.25, base=(48, 58, 64), sky=40))
    A.put("shed", cell(420, 130, rng, frame=(150, 162, 176), mull=4, base=(96, 116, 136), sky=60))
    A.put("cresta", cell(300, 300, rng, frame=(118, 146, 150), mull=5, trans=0.5, base=(86, 122, 130), sky=60))
    lr.text(A, "liceo", "LICEO LUGANO 2", 760, 80, (70, 70, 72), 72, sp=6)


def textures():
    rng = np.random.default_rng(1972)
    return lk.files(rng), lr.atlas(rng, pictures)


def savosa_step(root, report=None):
    return kit.run_step("liceo_savosa", (LiceoDue,), textures, root, report, origin_z=371.0, near=110.0, mats=lk.materials)


def footprints():
    return {"liceo_lugano_2": LiceoDue.footprint()}
