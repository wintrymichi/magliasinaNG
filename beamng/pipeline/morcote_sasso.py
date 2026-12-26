"""Santa Maria del Sasso over Morcote by hand from free photos (2026-12-26): the stone bell tower with its triple openings, octagon and
copper dome, the church on its high substructure of rubble with the pointed niches, the stone rectory, the white and ochre octagon
of Sant'Antonio da Padova, the Gothic chapel of the cemetery, the cypresses. Photos: docs/morcote_foto.md.

The shapes of the church, the rectory and the chapel are the survey's (their walls are written again in stone or in their colours); the
tower of the survey is a bare shaft and is taken out whole.
"""
import math
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image, ImageDraw
import bellinzona_kit as bk
import bng
import case_kit as kit
import facciate as fc
import locarno_case as lc
import lugano_riva as lr
import morcote_kit as mk
from case_kit import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE, arch
from locarno_castello import rubble
from lugano_riva import METAL

RUBBLE, LIME = "mp_kit_pietrame", "mp_kit_calce"         # both two-sided: the survey's walls are not all wound outwards
TOWER, WARM, TRIM = (196, 188, 174), (196, 174, 146), (206, 200, 186)
OCHRE, CHALK, COPPER = (212, 168, 96), (238, 234, 224), (112, 158, 142)
SHAFT = lc.inset([(3650.13, -7548.27), (3646.09, -7553.61), (3640.75, -7549.57), (3644.79, -7544.23)], 0.72)    # clockwise, the wall line
MID = np.mean(SHAFT, 0)
Z0, BASE, TOP = 334.0, 346.0, 366.4                         # the foot of the shaft, its first string course, its cornice


# ------------------------------------------------------------------ the bell tower
def _side(f):
    """One side of the shaft from the bottom: blind foot, one window, two, three round holes, the bells behind three arches."""
    c, d = f.L / 2, f.d
    one, two = arch(c, 347.6, 0.8, 2.0), [arch(c + s * 0.75, 351.6, 0.75, 2.1) for s in (-1, 1)]
    holes = [shapely.Point(c + s * 1.05, 356.0).buffer(0.3, quad_segs=4) for s in (-1, 0, 1)]
    bells = [arch(c + s * 1.12, 358.9, 0.86, 3.1) for s in (-1, 0, 1)]
    f.wall(Z0, BASE, tuple(int(x * 0.95) for x in TOWER), RUBBLE, u0=-DEPTH, tile=4.0)
    f.wall(BASE, TOP, TOWER, RUBBLE, [(one, "t_buio"), *[(h, "t_buio") for h in two], *[(h, "t_buio") for h in holes], *[(h, "t_campana") for h in bells]], u0=-DEPTH, tile=4.0)
    for z in (BASE, 350.4, 354.6, 357.6):                    # string courses with little hanging arches
        f.band(z, 0.2, 0.12, TRIM, -DEPTH - 0.12, f.L)
        if z > BASE:
            for u in np.arange(0.35, f.L - 0.1, 0.52):
                d.box(STONE, u - 0.07, u + 0.07, DEPTH, DEPTH + 0.1, z - 0.32, z, TRIM, 2.0, skip=("-v", "+z"))
    for s in (-1, 1):                                        # flat corner strips
        u = c + s * (f.L / 2 - 0.12)
        f.relief(box(u - 0.45, BASE + 0.2, u + 0.45, 364.9), DEPTH - 0.01, DEPTH + 0.09, tuple(int(x * 0.97) for x in TOWER), RUBBLE, tile=4.0)
    for u in (c - 0.56, c + 0.56):                           # the columns between the bells
        bk.lathe(d, STONE, u, DEPTH - 0.06, [(0.17, 358.9), (0.1, 359.05), (0.09, 361.2), (0.2, 361.5)], TRIM, 8)
    for h in (one, *two, *bells):
        f.relief(fc.around(h, 0.13), DEPTH - 0.01, DEPTH + 0.05, (188, 150, 126))
    for u in np.arange(0.3, f.L, 0.62):                      # the frieze and the brackets of the cornice
        f.relief(shapely.Point(u, 363.6).buffer(0.16, quad_segs=2), DEPTH - 0.01, DEPTH + 0.04, TRIM)
        d.box(STONE, u - 0.09, u + 0.09, DEPTH, DEPTH + 0.5, TOP - 0.5, TOP - 0.1, TRIM, 2.0, skip=("-v", "+z"))
    f.band(362.9, 0.14, 0.08, TRIM, -DEPTH - 0.08, f.L)


def _drum(m, d, F, A, r, z0, z1, col, cell, w, h, up, out=0.35, pilasters=0.0, n=8):
    """An eight-sided storey: walls, a window picture on each side, pilasters on its corners, a cornice on brackets."""
    a = np.arange(n) * 2 * math.pi / n + math.pi / n
    P = np.c_[r * np.cos(a), r * np.sin(a)] / math.cos(math.pi / n)
    m.prism(STONE, P, z0, z1, col, 2.0)
    for k, (o, dz) in enumerate(((out * 0.5, 0.3), (out, 0.14))):
        d.prism(STONE, P * (1 + o / r), z1 - dz, z1 - (0.14 if not k else 0.0), TRIM, 2.0, bottom=True)
    for i in range(n):
        t = 2 * math.pi * (i + 1) / n
        q, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        p = q * (r + 0.03)
        Q = [F.W(*(p - e * w / 2), z0 + up), F.W(*(p + e * w / 2), z0 + up), F.W(*(p + e * w / 2), z0 + up + h), F.W(*(p - e * w / 2), z0 + up + h)]
        nn = q[0] * F.T + q[1] * F.N
        d.quad("mp_kit_cut", Q, (*nn, 0), A.uv(cell), (255, 255, 255))
        if pilasters:
            d.tube(STONE, [F.W(*(P[i] * 1.01), z0), F.W(*(P[i] * 1.01), z1 - 0.3)], pilasters, TRIM, k=6)


def _dome(d, F, r, z, H, col, n=16, k=7):
    prof = [(r * math.cos(t) ** 0.85, z + H * math.sin(t)) for t in np.linspace(0, math.pi / 2 * 0.95, k)]
    bk.lathe(d, METAL, 0, 0, prof, col, n)
    for i in range(8):
        t = 2 * math.pi * i / 8
        d.tube(METAL, [F.W(p * math.cos(t), p * math.sin(t), q + 0.02) for p, q in prof], 0.04, tuple(int(c * 0.85) for c in col), k=4)


class Campanile(bk.Reskin):
    poly = Polygon(lc.inset(SHAFT, -1.05))
    F = Frame(tuple(MID), tuple(MID + (np.array(SHAFT[1]) - SHAFT[0]) / np.hypot(*(np.array(SHAFT[1]) - SHAFT[0]))))

    @classmethod
    def takes(cls, c, mat):
        if not mat.startswith(("bld_", "mp_house", "mp_far")):
            return np.zeros(len(c), bool)
        k = shapely.contains_xy(cls.poly, c[:, 0], c[:, 1])
        low = shapely.contains_xy(cls.poly.buffer(-0.55, join_style="mitre"), c[:, 0], c[:, 1])
        return k & (c[:, 2] > 351.5) | low & (c[:, 2] > 334.0)  # the church's roof leans against the foot

    def build(self, A, g):
        d, F = self.d, self.F
        for i in range(4):
            sub, dec = kit.Mesh(Frame(SHAFT[i], SHAFT[(i + 1) % 4])), kit.Mesh(Frame(SHAFT[i], SHAFT[(i + 1) % 4]))
            f = fc.Front(sub, dec, A, float(np.hypot(*np.subtract(SHAFT[(i + 1) % 4], SHAFT[i]))), Z0, TOP)
            _side(f)
            bk.merge(self.m, sub)
            bk.merge(d, dec)
        h = np.hypot(*np.subtract(SHAFT[1], SHAFT[0])) / 2 + DEPTH
        sq = lambda e: [(-e, -e), (e, -e), (e, e), (-e, e)]
        self.m.prism(STONE, sq(h + 0.3), TOP - 0.1, TOP + 0.08, TRIM, 2.0, bottom=True)
        self.m.prism(STONE, sq(h + 0.62), TOP + 0.08, TOP + 0.24, (150, 142, 128), 2.0, bottom=True)
        z = TOP + 0.24
        _drum(self.m, d, F, A, 2.45, z, z + 5.0, (216, 202, 184), "t_ottagono", 1.7, 4.0, 0.45, 0.6, 0.14)
        for r, z1 in ((2.95, z + 5.1), (2.2, z + 5.25)):
            d.prism(STONE, [(r * math.cos(t), r * math.sin(t)) for t in np.arange(8) * math.pi / 4 + math.pi / 8], z1 - 0.12, z1, (150, 142, 128), 2.0)
        z += 5.2
        _drum(self.m, d, F, A, 1.95, z, z + 1.5, (206, 178, 160), "t_occhio", 0.55, 0.9, 0.2, 0.25)
        z += 1.5
        _dome(d, F, 1.95, z, 1.85, COPPER)
        z += 1.8
        bk.lathe(d, STONE, 0, 0, [(0.62, z - 0.15), (0.62, z + 0.12), (0.4, z + 0.15), (0.4, z + 0.95), (0.62, z + 1.0), (0.66, z + 1.1)], TRIM, 8)
        _dome(d, F, 0.56, z + 1.1, 0.5, COPPER, 8, 4)
        d.blob(METAL, F.W(0, 0, z + 1.85), (0.24, 0.24, 0.24), (92, 88, 82), np.random.default_rng(2), k=6)
        d.tube(METAL, [F.W(0, 0, z + 1.5), F.W(0, 0, z + 3.3)], 0.035, fc.IRON, k=5)
        d.tube(METAL, [F.W(-0.4, 0, z + 2.8), F.W(0.4, 0, z + 2.8)], 0.03, fc.IRON, k=5)


# ------------------------------------------------------------------ the church
def picture(cls, a, b, s, z, w, h, cell, mat="mp_kit_cut", off=0.06):
    """A picture on the wall between a and b (seen from outside from left to right), at the share s."""
    P, Q = np.array(a, float), np.array(b, float)
    F = Frame(tuple(Q), tuple(P))
    m = kit.Mesh(F)
    m.picture(mat, float(np.hypot(*(Q - P))) * (1 - s), 0.0, z, w, h, "+v", cls.A, cell, off=off)
    bk.merge(cls.d, m)


class Chiesa(bk.Reskin):
    poly = Polygon([(3647.6, -7557.0), (3645.3, -7566.2), (3648.9, -7567.3), (3646.0, -7575.0), (3643.6, -7574.0), (3640.7, -7581.9), (3627.5, -7577.3), (3621.0, -7570.7),
                    (3623.2, -7567.7), (3617.2, -7565.7), (3619.4, -7558.4), (3625.8, -7560.3), (3627.6, -7555.0), (3631.2, -7549.6), (3635.2, -7548.4), (3640.0, -7550.0), (3642.3, -7552.0)])
    F = Frame((3633.0, -7564.0), (3634.0, -7564.0))
    MAT, COL, TILE = RUBBLE, WARM, 4.0

    def colour(self, c):
        """Grey stone at the foot, warmer brick and plaster higher up."""
        t = np.clip((c[:, 2:3] - 330.0) / 12.0, 0, 1)
        return np.array((186, 180, 168), float) * (1 - t) + np.array((210, 192, 168), float) * t

    def dress(self, A):
        self.A = A
        S1, E1 = ((3628.07, -7577.15), (3640.1, -7581.3)), ((3640.2, -7581.5), (3643.5, -7573.6))
        picture(self, *S1, 0.74, 326.5, 3.0, 7.6, "t_nicchia")
        picture(self, *S1, 0.25, 343.6, 0.9, 1.3, "f_grata", "mp_kit_atlas")
        picture(self, *E1, 0.5, 327.0, 2.8, 7.6, "t_nicchia")
        for s in (0.3, 0.72):
            picture(self, *E1, s, 340.6, 0.8, 1.1, "f_grata", "mp_kit_atlas")
        picture(self, (3643.7, -7573.9), (3646.0, -7567.0), 0.5, 340.0, 0.8, 1.1, "f_grata", "mp_kit_atlas")
        picture(self, (3621.75, -7570.9), (3627.16, -7573.73), 0.5, 337.0, 0.9, 1.2, "f_grata", "mp_kit_atlas")


class Canonica(bk.Reskin):
    """The rectory: bare stone, its windows with the green shutters stay as the level draws them."""
    poly = Polygon([(3619.9, -7551.6), (3602.8, -7541.2), (3608.3, -7532.9), (3625.2, -7543.0)])
    F = Frame((3613.0, -7542.0), (3614.0, -7541.4))
    MAT, COL, TILE, DROP = RUBBLE, (206, 194, 172), 4.0, ()

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (mat == "bld_plaster")


BALCONY = ((3594.5, -7535.4), (3596.0, -7533.2), (3600.4, -7537.7), (3595.8, -7546.6), (3589.4, -7546.8), (3590.4, -7543.1))
CHAPEL = Polygon([(3579.3, -7538.8), (3584.4, -7530.8), (3601.3, -7532.0), (3601.3, -7547.6), (3588.0, -7547.6)])


class Oratorio(bk.Reskin):
    """Sant'Antonio da Padova: chalk white walls."""
    poly, F = CHAPEL, Frame((3590.5, -7537.6), (3591.5, -7537.6))
    MAT, COL, TILE, DROP = LIME, CHALK, 2.0, ()

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) & (mat != "bld_ashlar")


class OratorioOcra(Oratorio):
    """Its pilasters and bands in ochre."""
    COL = OCHRE

    @classmethod
    def takes(cls, c, mat):
        return bk.Reskin.takes.__func__(cls, c, mat) & (mat == "bld_ashlar")

    def dress(self, A):
        self.A = A
        c = np.array([3590.3, -7538.2])
        for i in range(8):                                   # an oval window and a door-sized one on every free side
            t = math.radians(i * 45 - 28)
            n, e = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
            p = c + n * 5.35
            if i in (0, 6, 7):
                picture(self, p - e, p + e, 0.5, 345.0, 1.5, 1.05, "t_ovale", off=0.05)
        d, W = self.d, self.F.W                              # the balustrade on the roof of the portico (the kit takes the survey's parapet out)
        for a, b in zip(BALCONY[:-1], BALCONY[1:]):
            a, b = (np.ravel(self.F.uv(np.array([(*q, 0.0)]))) for q in (a, b))
            n = max(2, int(np.hypot(*(b - a)) / 0.34))
            for z, r in ((343.66, 0.1), (344.42, 0.1)):
                d.tube(STONE, [W(*a, z), W(*b, z)], r, TRIM, k=4)
            for t in np.linspace(0, 1, n + 1):
                bk.lathe(d, STONE, *(a + (b - a) * t), [(0.05, 343.7), (0.1, 343.95), (0.045, 344.2), (0.07, 344.4)], TRIM, 5)


# ------------------------------------------------------------------ the Gothic chapel of the cemetery
class Fossati(bk.Reskin):
    poly = Polygon([(3672.8, -7519.7), (3675.2, -7525.6), (3670.2, -7527.6), (3667.9, -7521.6)])
    F = Frame((3671.6, -7523.6), (3672.5, -7526.1))          # u to the lake
    MAT, COL, TILE = bk.ASHLAR, (222, 214, 198), 4.0

    def dress(self, A):
        self.A, d = A, self.d
        W = self.F.W
        for u, v, h, r in ((-2.5, -2.0, 344.5, 0.3), (-2.5, 2.0, 344.5, 0.3), (2.5, -2.0, 345.5, 0.34), (2.5, 2.0, 345.5, 0.34), (0.0, 0.0, 351.0, 0.55)):
            bk.lathe(d, STONE, u, v, [(r, h - (9.0 if u else 1.5)), (r, h), (r * 1.35, h + 0.1), (r * 0.8, h + 0.35), (0.02, h + (2.6 if u else 5.0))], (226, 218, 204), 6)
        a, b = W(2.75, -2.2, 0)[:2], W(2.75, 2.2, 0)[:2]
        left_, right_ = (a, b) if np.linalg.det([np.subtract(b, a), np.subtract(a, W(0, 0, 0)[:2])]) < 0 else (b, a)
        picture(self, right_, left_, 0.5, 334.6, 2.6, 7.4, "t_gotica", off=0.12)


class Tomba(bk.Reskin):
    """The chapel with the pointed roof: grey stone instead of a red house."""
    poly = Polygon([(3680.3, -7513.6), (3687.9, -7514.6), (3687.2, -7523.2), (3679.4, -7522.4)])
    F = Frame((3683.3, -7518.4), (3683.9, -7521.0))
    MAT, COL, TILE = bk.ASHLAR, (206, 198, 182), 4.0
    DROP = (*bk.Reskin.DROP, "bld_shutters", "bld_frames")


class Tempietto(bk.Reskin):
    """The round tomb with the pink columns: no windows, no red."""
    poly = Polygon([(3686.9, -7518.0), (3693.0, -7517.4), (3692.8, -7510.6), (3686.6, -7511.0)])
    F = Frame((3689.7, -7514.2), (3690.7, -7514.2))
    MAT, COL, TILE = bk.ASHLAR, (222, 196, 178), 4.0

    @classmethod
    def takes(cls, c, mat):
        return super().takes(c, mat) if not mat.startswith("mp_auto") else shapely.contains_xy(cls.poly, c[:, 0], c[:, 1])


# ------------------------------------------------------------------ pictures, materials
def arched(w, h, frame, dark, point=False, ring=16, bars=None):
    """A dark opening with a round or pointed head in its frame of stone, clear outside."""
    im = Image.new("RGBA", (w * 2, h * 2), frame + (0,))
    d = ImageDraw.Draw(im)

    def shape(o, col):
        a, b, r = o, 2 * w - o, w - o
        if point:
            k = np.linspace(0, math.pi / 3, 12)
            R = 2 * r
            P = [(b - R + R * math.cos(t), o + R * 0.866 - R * math.sin(t)) for t in k] + [(a + R - R * math.cos(t), o + R * 0.866 - R * math.sin(t)) for t in k[::-1]]
            d.polygon([(b, 2 * h), *P, (a, 2 * h)], fill=col)
        else:
            d.pieslice([a, o, b, o + 2 * r], 180, 360, fill=col)
            d.rectangle([a, o + r, b, 2 * h], fill=col)
    shape(0, frame + (255,))
    shape(ring * 2, dark + (255,))
    if bars:
        for x in np.linspace(2 * w * 0.25, 2 * w * 0.75, bars):
            d.line([(x, h * 0.6), (x, 2 * h)], fill=frame + (255,), width=ring)
    return im.resize((w, h), Image.LANCZOS)


def pictures(A, rng):
    mk.cells(A, rng)
    A.put("t_buio", Image.new("RGBA", (40, 80), (34, 32, 32, 255)))
    b = Image.new("RGBA", (86, 310), (40, 36, 34, 255))      # a bell in the shade
    d = ImageDraw.Draw(b)
    d.rectangle([0, 40, 86, 60], fill=(70, 54, 40, 255))
    d.polygon([(30, 60), (56, 60), (66, 140), (76, 168), (10, 168), (20, 140)], fill=(126, 104, 62, 255))
    A.put("t_campana", b)
    o = Image.new("RGBA", (170, 400), (0, 0, 0, 0))          # a side of the octagon: arch, two little arches, the round window
    for x, w, h, y, r in ((45, 80, 190, 210, 12),):
        o.alpha_composite(arched(w, h, (176, 160, 142), (44, 40, 38), ring=r), (x, y))
    d = ImageDraw.Draw(o)
    d.arc([5, 14, 165, 174], 180, 360, fill=(176, 160, 142, 255), width=9)
    d.ellipse([53, 50, 117, 114], fill=(176, 160, 142, 255))
    d.ellipse([64, 61, 106, 103], fill=(50, 44, 42, 255))
    for x in (30, 62, 94, 126):
        d.arc([x, 158, x + 20, 184], 180, 360, fill=(150, 134, 118, 255), width=6)
    A.put("t_ottagono", o)
    A.put("t_occhio", arched(60, 100, (176, 150, 134), (54, 46, 44), ring=8))
    A.put("t_nicchia", arched(200, 480, (172, 150, 128), (58, 50, 44), point=True, ring=14))
    A.put("t_gotica", arched(150, 400, (236, 228, 214), (60, 56, 56), point=True, ring=14, bars=2))
    v = Image.new("RGBA", (150, 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(v)
    d.ellipse([0, 0, 149, 99], fill=OCHRE + (255,))
    d.ellipse([13, 12, 136, 87], fill=(214, 206, 192, 255))
    A.put("t_ovale", v)


def textures():
    rng = np.random.default_rng(1758)
    f = fc.files(rng)
    f["pietrame"], f["concio"], f["calce"] = rubble(rng), bk.ashlar(rng), f["sasso"]
    return f, lr.atlas(rng, pictures)


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return fc.materials(group, rel) + [bng.material(f"mp_{group}_{k}", color_map=f"{t}{k}.png", roughness=0.92, vert_color=True, ground_type="ASPHALT", extra=lc.WALL_TWO_SIDED)
                                       for k in ("pietrame", "concio", "calce")]


# x, y, height: the cypresses of the photos round the church, the chapel and the cemetery
CYPRESSES = ((3616.0, -7573.5, 17.0), (3612.5, -7582.5, 15.0), (3609.0, -7592.0, 13.0), (3653.5, -7551.5, 18.0), (3656.5, -7545.5, 14.0), (3659.5, -7540.5, 17.0), (3663.0, -7538.5, 16.0),
             (3666.0, -7541.5, 14.0), (3625.0, -7555.6, 12.0), (3599.5, -7549.5, 9.0), (3594.0, -7551.0, 10.0), (3679.0, -7529.5, 13.0), (3683.5, -7533.0, 12.0), (3690.0, -7527.5, 14.0),
             (3696.0, -7524.0, 13.0), (3676.0, -7538.0, 8.0), (3687.0, -7538.5, 9.0), (3699.0, -7533.0, 8.0))
CYPRESS = 7.18                                               # m, the height of the level's cypress_tree at scale 1

BUILDINGS = (Campanile, Chiesa, Canonica, Oratorio, OratorioOcra, Fossati, Tomba, Tempietto)


def sasso_step(root, report=None):
    if bk.has(root, "morcote_sasso"):
        print("morcote_sasso: the level has it already, nothing done", flush=True)
        return 0
    bk.step("morcote_sasso", BUILDINGS, textures, root, report, origin_z=340.0, near=60.0, mats=materials)
    for x, y, h in CYPRESSES:
        bk.plant(root, [(x, y, -0.1)], "cypress_tree", round(h / CYPRESS, 3))
    return 0
