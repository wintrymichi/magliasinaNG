"""What stands on the squares of Ticino, modelled in Blender (2026-12-31, michi: "le piazze vuote ... più belle, realistico e ticinese").

Run it where Blender's Python module is installed (pip install bpy). It writes beamng/dati/piazze/: parts.npz (every thing in three levels
of detail) and the pictures all of them share (atlas_b/_nm/_r.png). pipeline/piazze.py puts them on the squares; the build needs no Blender.
    python beamng/blender/square_parts.py

z up, metres, origin on the ground in the middle; a thing that has a front looks to -y. Everything is our own drawing: no asset, photo or
brand of others. The things are the ones of a Ticino square: granite fountain, benches of granite and of slats, café tables under parasols,
lanterns, granite bollards, geraniums, camellias and oleanders in pots, the flags before the town hall.
"""
import math, os, random
import bpy              # noqa: F401  first: it makes bmesh and mathutils importable
import bmesh
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
import house_parts as hp

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "piazze")
S, G = 2048, 4                          # px of the atlas, cells a side
CELL = S // G
# class: (cell, metres a cell shows, tint 0..255, leaf = cut out by alpha)
CLASSES = {"granite": (0, 1.6, (205, 203, 198)), "gneiss": (0, 1.6, (158, 158, 156)), "wood": (1, 1.6, (150, 108, 72)), "iron": (2, 1.0, (44, 47, 48)),
           "green": (2, 1.0, (44, 66, 54)), "bronze": (2, 1.0, (120, 92, 56)), "steel": (2, 1.0, (168, 170, 170)), "cloth": (3, 1.6, (255, 255, 255)),
           "clay": (4, 1.0, (190, 112, 78)), "water": (5, 2.0, (255, 255, 255)), "soil": (6, 1.0, (255, 255, 255)), "glass": (7, 0, (255, 250, 236)),
           "geranium": (8, 0, (255, 255, 255)), "camellia": (9, 0, (255, 255, 255)), "oleander": (10, 0, (255, 255, 255)),
           "flag_ch": (11, 0, (255, 255, 255)), "flag_ti": (12, 0, (255, 255, 255)), "board": (13, 0, (255, 255, 255)), "jet": (14, 0, (255, 255, 255))}
NAMES = tuple(CLASSES)
LEAF = ("geranium", "camellia", "oleander", "jet", "flag_ch", "flag_ti")
hp.CLASSES = NAMES
random.seed(5)


class Part(hp.Part):
    def lathe(self, cls, prof, n=12, turn=0.0, at=(0, 0), top=False, bottom=False, sx=1.0, sy=1.0):
        """The profile [(radius, z)] from the bottom up, turned round the upright axis."""
        ring = lambda r, z: [self.bm.verts.new((at[0] + sx * r * math.cos(turn + k * math.tau / n), at[1] + sy * r * math.sin(turn + k * math.tau / n), z))
                             for k in range(n)]
        R = [ring(max(r, 1e-3), z) for r, z in prof]
        fs = [self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for a, b in zip(R[:-1], R[1:]) for k in range(n)]
        if top:
            fs.append(self.bm.faces.new(R[-1]))
        if bottom:
            fs.append(self.bm.faces.new(R[0][::-1]))
        for f in fs:
            f.material_index = NAMES.index(cls)

    def disc(self, cls, r, z, n=12, turn=0.0, at=(0, 0)):
        self.bm.faces.new([self.bm.verts.new((at[0] + r * math.cos(turn + k * math.tau / n), at[1] + r * math.sin(turn + k * math.tau / n), z))
                           for k in range(n)]).material_index = NAMES.index(cls)

    def path(self, cls, P, r, n=6):
        for a, b in zip(P[:-1], P[1:]):
            self.tube(cls, a, b, r, n=n, cap=False)

    def leaves(self, cls, c, size, n, w):
        """n cards of w m on an egg of the half axes `size` round c, looking outward: a bush that is full from every side."""
        for k in range(n):
            z = 1 - 1.75 * (k + 0.5) / n
            a, q = k * 2.39996 + random.uniform(-.3, .3), math.sqrt(1 - z * z)
            d = Vector((math.cos(a) * q, math.sin(a) * q, z))
            p = Vector(c) + Vector([d[i] * size[i] * random.uniform(.72, .95) for i in range(3)])
            nn = (d + Vector([random.uniform(-.45, .45) for _ in range(3)])).normalized()
            s = nn.cross(Vector((0, 0, 1)))
            s = s.normalized() if s.length > .05 else Vector((1, 0, 0))
            t = s.cross(nn) * -1
            s, t = s * w / 2, t * w / 2
            self.sheet(cls, [p - s - t, p + s - t, p + s + t, p - s + t])


# ------------------------------------------------------------------ the things: f(part, level of detail 0..2)
def basin(p, lod, r, h, w, n, turn, step=True):
    if step:
        p.lathe("gneiss", [(r + .42, -.25), (r + .42, .11), (r + .39, .14), (r - .1, .14)], n, turn)
    prof = [(r - .02, .1), (r - .02, .22), (r - .07, .27), (r - .07, h - .17), (r, h - .12), (r + .02, h - .03), (r - .01, h), (r - w, h), (r - w - .02, h - .04), (r - w - .02, .3)]
    p.lathe("granite", prof if lod == 0 else [(r - .03, .1), (r - .03, h), (r - w, h), (r - w, .3)], n, turn)
    p.disc("water", r - w - .01, h - .13, n, turn)


def jet(p, a, d, z0, z1, reach, lod):
    P = [Vector((a[0] + d[0] * reach * t, a[1] + d[1] * reach * t, z0 + (z1 - z0) * t * t)) for t in (0, .35, .6, .8, 1)]
    s = Vector((-d[1], d[0], 0)) * .022
    for u, v in zip(P[:-1], P[1:]) if lod == 0 else [(P[0], P[-1])]:
        p.sheet("jet", [u - s, u + s, v + s, v - s], both=True)


def fountain(p, lod):
    """The village fountain: an eight-sided granite basin, a pillar with four spouts and a ball."""
    t = math.pi / 8
    basin(p, lod, 1.6, .74, .17, 8, t)
    q = math.pi / 4
    p.lathe("granite", [(.42, .2), (.42, .82), (.36, .9), (.30, .92), (.27, 1.62), (.35, 1.68), (.38, 1.76), (.36, 1.8), (.16, 1.92)][:: 1 if lod < 2 else 2], 4, q)
    if lod < 2:
        n = 14 if lod == 0 else 8
        p.lathe("granite", [(.09, 1.9), (.07, 1.95), (.13, 2.0), (.185, 2.08), (.2, 2.17), (.18, 2.26), (.12, 2.33), (.02, 2.37)], n)
        for k in range(4):
            d = (math.cos(k * math.pi / 2), math.sin(k * math.pi / 2))
            a, b = (d[0] * .19, d[1] * .19, 1.36), (d[0] * .42, d[1] * .42, 1.36)
            p.path("bronze", [a, b, (d[0] * .47, d[1] * .47, 1.31)], .018, 6 if lod == 0 else 4)
            if lod == 0:
                p.tube("bronze", (d[0] * .185, d[1] * .185, 1.36), (d[0] * .215, d[1] * .215, 1.36), .06, .05, 10)
            jet(p, b, d, 1.3, .62, .42, lod)


def trough(p, lod):
    """The washing trough of a small square: a block of granite hollowed out, a pillar with a spout at its end."""
    b = .02 if lod == 0 else 0
    L, W, H = 2.3, .92, .66
    for x0, x1, y0, y1 in ((-L / 2, L / 2, -W / 2, -W / 2 + .13), (-L / 2, L / 2, W / 2 - .13, W / 2), (-L / 2, -L / 2 + .14, -W / 2 + .13, W / 2 - .13), (L / 2 - .14, L / 2, -W / 2 + .13, W / 2 - .13)):
        p.box("granite", x0, x1, y0, y1, .08, H, b)
    p.box("gneiss", -L / 2 - .2, L / 2 + .6, -W / 2 - .32, W / 2 + .3, -.25, .09, b)
    p.sheet("water", [(-L / 2 + .13, -W / 2 + .12, H - .1), (L / 2 - .13, -W / 2 + .12, H - .1), (L / 2 - .13, W / 2 - .12, H - .1), (-L / 2 + .13, W / 2 - .12, H - .1)])
    x = L / 2 + .24
    p.box("granite", x - .2, x + .2, -.2, .2, .05, 1.52, b)
    p.box("granite", x - .25, x + .25, -.25, .25, 1.52, 1.62, b)
    p.lathe("granite", [(.34, 1.62), (.03, 1.86)], 4, math.pi / 4, at=(x, 0))
    if lod < 2:
        p.path("bronze", [(x - .19, 0, 1.12), (x - .42, 0, 1.12), (x - .47, 0, 1.07)], .02, 6)
        jet(p, (x - .46, 0), (-1, 0), 1.07, H - .1, .16, lod)


def bowl(p, lod):
    """A round basin with a bowl on a foot, for the bigger squares."""
    n = 28 if lod == 0 else 16 if lod == 1 else 10
    basin(p, lod, 1.95, .58, .2, n, 0)
    p.lathe("granite", [(.4, .2), (.4, .62), (.24, .72), (.17, .95), (.19, 1.15), (.34, 1.22), (.72, 1.32), (.95, 1.48), (.97, 1.54), (.91, 1.55), (.86, 1.48)][:: 1 if lod == 0 else 2], n)
    p.disc("water", .88, 1.5, n)
    if lod < 2:
        p.lathe("bronze", [(.05, 1.45), (.04, 1.7), (.02, 1.72)], 8)
        for k in range(12 if lod == 0 else 6):
            a = k * math.tau / (12 if lod == 0 else 6)
            d = (math.cos(a), math.sin(a))
            jet(p, (d[0] * .95, d[1] * .95), d, 1.52, .46, .22, lod)


def bench_granite(p, lod):
    """Two blocks and a slab, as before the churches and along the lanes."""
    b = .015 if lod == 0 else 0
    for x in (-.72, .56):
        p.box("gneiss", x, x + .16, -.17, .17, -.15, .37, b)
    p.box("granite", -.95, .95, -.23, .23, .36, .47, b)


def bench_wood(p, lod):
    """Slats on cast iron, with a back."""
    b = .006 if lod == 0 else 0
    for x in (-.72, .72):
        if lod < 2:
            p.path("green", [(x, -.24, 0), (x, -.2, .2), (x, -.22, .4), (x, .18, .38), (x, .24, .2), (x, .3, 0)], .02, 6 if lod == 0 else 4)
            p.path("green", [(x, .18, .38), (x, .25, .6), (x, .33, .86)], .02, 6 if lod == 0 else 4)
            p.path("green", [(x, -.22, .4), (x, -.24, .58), (x, -.14, .64), (x, .24, .6)], .016, 6 if lod == 0 else 4)
        else:
            p.box("green", x - .02, x + .02, -.22, .28, 0, .4)
    if lod < 2:
        for y in (-.22, -.12, -.02, .08):
            p.box("wood", -.9, .9, y, y + .075, .405, .44, b)
        for k in range(3):
            z, y = .52 + k * .13, .2 + k * .042
            p.box("wood", -.9, .9, y, y + .03, z, z + .09, b, rot=(-.28, "X"))
    else:
        p.box("wood", -.9, .9, -.22, .16, .405, .44)
        p.box("wood", -.9, .9, .26, .29, .52, .87)


def table(p, lod):
    n = 20 if lod == 0 else 10
    p.lathe("steel", [(.35, .715), (.36, .725), (.36, .745), (.35, .75)][:: 1 if lod == 0 else 3], n, top=True, bottom=True)
    p.tube("iron", (0, 0, .02), (0, 0, .72), .028, n=8 if lod == 0 else 4, cap=False)
    p.lathe("iron", [(.22, 0), (.21, .025), (.05, .05)], 12 if lod == 0 else 6)


def chair(p, lod):
    """The slatted folding chair of the grotti and cafés."""
    r, n = .011, 5 if lod == 0 else 3
    for x in (-.2, .2):
        p.path("green", [(x, -.2, 0), (x, .08, .45), (x, .2, .84)], r, n)
        p.path("green", [(x, .2, 0), (x, -.19, .44)], r, n)
    for y in ((-.2, -.11, -.02, .07) if lod == 0 else (-.2, -.02)):
        p.box("wood", -.2, .2, y, y + (.075 if lod == 0 else .16), .44, .458)
    for k in range(3 if lod == 0 else 1):
        z = .58 + k * .09
        p.box("wood", -.2, .2, .11 + k * .028, .125 + k * .028, z, z + (.065 if lod == 0 else .25), rot=(-.3, "X"))


def umbrella(p, lod):
    """A square parasol, 2.6 m, ivory: its valance hangs down."""
    a, z0, z1 = 1.3, 2.18, 2.72
    p.box("gneiss", -.27, .27, -.27, .27, 0, .09, .01 if lod == 0 else 0)
    p.tube("wood", (0, 0, .05), (0, 0, z1 + .06), .024, n=8 if lod == 0 else 4)
    C = [(-a, -a), (a, -a), (a, a), (-a, a)]
    for k in range(4):
        u, v = Vector((*C[k], z0)), Vector((*C[(k + 1) % 4], z0))
        m = (u + v) / 2 + Vector((0, 0, .05))
        top = Vector((0, 0, z1))
        for q in ([[u, m, top], [m, v, top]] if lod < 2 else [[u, v, top]]):
            p.sheet("cloth", q, both=True)
        d = Vector((0, 0, -.2))
        for q in ([[u + d, m + d, m, u], [m + d, v + d, v, m]] if lod < 2 else [[u + d, v + d, v, u]]):
            p.sheet("cloth", q, both=True)
        if lod == 0:
            p.tube("wood", (0, 0, z1 - .06), u * .98 + Vector((0, 0, .02)), .011, n=4)
            p.tube("wood", (0, 0, 1.75), u * .5 + Vector((0, 0, (z0 + z1) / 4 + .0)), .009, n=4)


def umbrella_closed(p, lod):
    p.box("gneiss", -.27, .27, -.27, .27, 0, .09, .01 if lod == 0 else 0)
    p.tube("wood", (0, 0, .05), (0, 0, 2.75), .024, n=6)
    n = 10 if lod == 0 else 6
    p.lathe("cloth", [(.17, 1.05), (.15, 1.25), (.08, 1.62), (.12, 1.75), (.1, 2.2), (.04, 2.68)], n)


def lamp(p, lod):
    """The lantern of the old centres: a cast-iron post, a four-sided lantern with a hood."""
    n = 10 if lod == 0 else 6 if lod == 1 else 4
    prof = [(.17, 0), (.17, .1), (.14, .14), (.14, .5), (.1, .58), (.11, .62), (.065, .72), (.06, 1.1), (.075, 1.13), (.055, 1.18), (.04, 3.1), (.06, 3.14), (.06, 3.18), (.03, 3.24)]
    p.lathe("iron", prof if lod == 0 else [(.16, 0), (.13, .55), (.06, .72), (.04, 3.24)], n)
    q = math.pi / 4
    p.lathe("iron", [(.05, 3.22), (.17, 3.3), (.18, 3.32)], 4, q)
    p.lathe("glass", [(.165, 3.32), (.265, 3.78)], 4, q)
    p.lathe("iron", [(.3, 3.78), (.3, 3.81), (.13, 3.98), (.12, 4.05), (.05, 4.1), (.02, 4.2)], 4, q)
    if lod == 0:
        for k in range(4):
            a = q + k * math.pi / 2
            p.tube("iron", (.168 * math.cos(a), .168 * math.sin(a), 3.32), (.272 * math.cos(a), .272 * math.sin(a), 3.8), .012, n=4, cap=False)
        p.path("iron", [(-.24, 0, 3.02), (.24, 0, 3.02)], .012, 5)


def bollard(p, lod):
    n = 12 if lod == 0 else 8 if lod == 1 else 5
    p.lathe("granite", [(.155, -.2), (.15, .1), (.13, .66), (.12, .74), (.08, .8), (.02, .82)] if lod == 0 else [(.15, -.1), (.13, .7), (.03, .82)], n)


def planter(p, lod):
    """A granite tub with geraniums."""
    b = .012 if lod == 0 else 0
    for x0, x1, y0, y1 in ((-.62, .62, -.26, -.19), (-.62, .62, .19, .26), (-.62, -.55, -.19, .19), (.55, .62, -.19, .19)):
        p.box("granite", x0, x1, y0, y1, .05, .5, b)
    for x in (-.45, .33):
        p.box("gneiss", x, x + .12, -.22, .22, 0, .06)
    p.sheet("soil", [(-.56, -.2, .45), (.56, -.2, .45), (.56, .2, .45), (-.56, .2, .45)])
    for x in ((-.4, -.13, .14, .4) if lod < 2 else (-.28, .28)):
        p.leaves("geranium", (x, 0, .56), (.24 if lod < 2 else .36, .27, .22), (13, 7, 5)[lod], (.27, .36, .48)[lod])


def _pot(p, lod, r=.33, h=.52):
    n = 18 if lod == 0 else 10 if lod == 1 else 6
    p.lathe("clay", [(r * .66, 0), (r * .9, h * .7), (r * .92, h * .8), (r * 1.06, h * .82), (r * 1.08, h * .97), (r, h), (r * .9, h), (r * .88, h * .88)] if lod == 0
            else [(r * .66, 0), (r * .92, h * .8), (r * 1.07, h * .85), (r * 1.07, h), (r * .88, h), (r * .88, h * .88)], n)
    p.disc("soil", r * .89, h * .89, n)


def tree_pot_camellia(p, lod):
    _pot(p, lod)
    p.tube("wood", (0, 0, .4), (0, 0, .95), .022, .015, n=5 if lod < 2 else 3, cap=False)
    p.leaves("camellia", (0, 0, 1.2), (.44, .44, .62), (54, 26, 12)[lod], (.33, .44, .62)[lod])


def tree_pot_oleander(p, lod):
    _pot(p, lod, .36, .5)
    for k in range(4 if lod < 2 else 0):
        a = k * 1.6
        p.tube("wood", (.05 * math.cos(a), .05 * math.sin(a), .42), (.25 * math.cos(a), .25 * math.sin(a), 1.2), .014, .01, n=4, cap=False)
    p.leaves("oleander", (0, 0, 1.38), (.56, .56, .72), (52, 26, 12)[lod], (.42, .56, .78)[lod])


def tree_pot_tub(p, lod):
    """A wide dark tub with a small tree and flowers under it, for the big modern squares."""
    n = 20 if lod == 0 else 12 if lod == 1 else 8
    p.lathe("iron", [(.52, 0), (.72, .3), (.82, .56), (.8, .6), (.75, .6), (.73, .5)] if lod == 0 else [(.52, 0), (.82, .58), (.75, .58), (.73, .5)], n)
    p.disc("soil", .74, .5, n)
    p.tube("wood", (0, 0, .4), (.03, .02, 1.75), .04, .03, n=7 if lod == 0 else 4, cap=False)
    if lod == 0:
        for k in range(5):
            a = k * 1.25
            p.tube("wood", (.03, .02, 1.6), (.5 * math.cos(a), .5 * math.sin(a), 2.3), .022, .01, n=4, cap=False)
    p.leaves("camellia", (0, 0, 2.35), (.85, .85, .72), (84, 38, 16)[lod], (.48, .68, 1.0)[lod])
    for k in range((8, 5, 0)[lod]):
        a = k * math.tau / (8, 5, 1)[lod]
        p.leaves("geranium", (.5 * math.cos(a), .5 * math.sin(a), .56), (.17, .17, .14), 4, .3)


def metal_bin(p, lod):
    n = 14 if lod == 0 else 8
    p.lathe("green", [(.17, .12), (.2, .16), (.21, .78), (.225, .8), (.225, .84), (.19, .84), (.18, .5)], n)
    p.disc("iron", .18, .55, n)
    p.lathe("iron", [(.23, .98), (.2, 1.03), (.02, 1.07)], n)
    for x in (-.215, .215):
        p.tube("iron", (x, 0, -.05), (x, 0, 1.0), .014, n=5 if lod == 0 else 3)


def _flag(p, lod, cls):
    p.lathe("gneiss", [(.2, -.1), (.2, .08), (.14, .12)], 8)
    p.lathe("steel", [(.055, .1), (.035, 6.9), (.05, 6.95), (.05, 7.02), (.01, 7.07)], 8 if lod == 0 else 5)
    k = (8, 4, 2)[lod]
    y = lambda t: .1 * math.sin(t * 7.0) * t
    for i in range(k):
        a, b = i / k, (i + 1) / k
        P = [(.05 + 1.15 * a, y(a), 5.62 - .1 * a), (.05 + 1.15 * b, y(b), 5.62 - .1 * b), (.05 + 1.15 * b, y(b), 6.78 - .16 * b), (.05 + 1.15 * a, y(a), 6.78 - .16 * a)]
        p.flag.append((cls, P, a, b))


def flagpole_ch(p, lod):
    _flag(p, lod, "flag_ch")


def flagpole_ti(p, lod):
    _flag(p, lod, "flag_ti")


def noticeboard(p, lod):
    """The board of the notices beside the church or the town hall."""
    for x in (-.72, .72):
        p.box("wood", x - .045, x + .045, -.045, .045, -.1, 2.15)
    p.box("wood", -.7, .7, -.03, .05, .85, 1.95)
    p.box("wood", -.85, .85, -.2, .2, 2.14, 2.19, rot=(.12, "X"))
    p.sheet("board", [(-.64, -.034, .91), (.64, -.034, .91), (.64, -.034, 1.89), (-.64, -.034, 1.89)])


def bike_rack(p, lod):
    n = 6 if lod == 0 else 4
    for x in (-1.2, -.4, .4, 1.2):
        p.path("steel", [(x, -.35, 0), (x, -.35, .68), (x, -.24, .8), (x, .24, .8), (x, .35, .68), (x, .35, 0)], .022, n)


def tree_ring(p, lod):
    """The round of granite and the flowers at the foot of a tree of the square."""
    n = 20 if lod == 0 else 12 if lod == 1 else 8
    p.lathe("granite", [(1.0, -.1), (1.0, .13), (.97, .16), (.8, .16), (.78, .13), (.78, .05)] if lod == 0 else [(1.0, -.1), (1.0, .16), (.78, .16), (.78, .05)], n)
    p.disc("soil", .79, .07, n)


THINGS = {"fountain": (fountain, 45, 160, 420), "fountain_trough": (trough, 40, 130, 350), "fountain_bowl": (bowl, 45, 160, 420),
          "bench_granite": (bench_granite, 35, 90, 180), "bench_wood": (bench_wood, 22, 70, 180), "table": (table, 20, 55, 140), "chair": (chair, 18, 50, 120),
          "umbrella": (umbrella, 35, 120, 400), "umbrella_closed": (umbrella_closed, 30, 80, 220), "lamp": (lamp, 35, 110, 350), "bollard": (bollard, 20, 60, 160),
          "planter": (planter, 25, 75, 220), "tree_pot_camellia": (tree_pot_camellia, 28, 80, 260), "tree_pot_oleander": (tree_pot_oleander, 28, 80, 260),
          "tree_pot_tub": (tree_pot_tub, 30, 90, 320), "metal_bin": (metal_bin, 20, 60, 140), "flagpole_ch": (flagpole_ch, 40, 130, 400), "flagpole_ti": (flagpole_ti, 40, 130, 400),
          "noticeboard": (noticeboard, 30, 80, 200), "bike_rack": (bike_rack, 25, 70, 150), "tree_ring": (tree_ring, 30, 90, 200)}   # metres each level is drawn to


def cell_box(i, pad=3):
    x, y = i % G, i // G
    return np.array([(x * CELL + pad) / S, (y * CELL + pad) / S, ((x + 1) * CELL - pad) / S, ((y + 1) * CELL - pad) / S])


def arrays(name, fn, lod):
    """positions, normals, uvs (v down the picture), colours, triangles, leaf (per triangle)."""
    random.seed(name)
    p = Part()
    p.flag = []
    fn(p, lod)
    q, k, a = p.done()
    q, a = np.asarray(q, float), np.asarray(a, float) / 255
    k = np.asarray(k)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) + np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 0])
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area, 1e-12)[:, None]
    # smooth normals over edges under 40 degrees
    P = q.reshape(-1, 3)
    _, inv = np.unique(np.c_[np.round(P * 2000).astype(int)], axis=0, return_inverse=True)
    inv = inv.ravel()
    N = np.repeat(n, 4, 0)
    order = np.argsort(inv, kind="stable")
    cuts = np.split(order, np.flatnonzero(np.diff(inv[order])) + 1)
    M = N.copy()
    for g in cuts:
        c = N[g] @ N[g].T > 0.77
        s = c @ (N[g] * area[g // 4][:, None])
        M[g] = s / np.maximum(np.linalg.norm(s, axis=1), 1e-9)[:, None]
    U, C = np.zeros((len(P), 2)), np.zeros((len(P), 4))
    leaf = np.zeros(len(q), bool)
    rng = np.random.default_rng(3)
    for i in range(len(q)):
        cls = NAMES[k[i]]
        cell, m, tint = CLASSES[cls]
        b = cell_box(cell)
        leaf[i] = cls in LEAF
        if m == 0:                                                # one picture over the whole face
            uv = np.array([(0, 1), (1, 1), (1, 0), (0, 0)], float)
        else:
            t = np.array([-n[i][1], n[i][0], 0.0]) if math.hypot(*n[i][:2]) > .05 else np.array([1.0, 0, 0])
            if cls == "wood":
                e = [q[i][1] - q[i][0], q[i][2] - q[i][1]]
                t = e[int(np.linalg.norm(e[1]) > np.linalg.norm(e[0]))]
            t = t / np.linalg.norm(t)
            uv = np.stack([q[i] @ t, -(q[i] @ np.cross(n[i], t))], 1)
            if cls != "water":
                uv = uv - uv.min(0)
                ext = uv.max(0)
                f = np.minimum(1, m / np.maximum(ext, 1e-6))
                uv = (uv * f + rng.random(2) * (m - ext * f)) / m
            else:
                uv = np.clip(uv / 4 + .5, 0, 1)
        U[i * 4:i * 4 + 4] = b[:2] + uv * (b[2:] - b[:2])
        shade = np.clip(a[i], .86 if leaf[i] else .3, 1)[:, None] if cls not in ("water", "jet", "glass") else np.ones((4, 1))
        C[i * 4:i * 4 + 4, :3] = np.array(tint) * shade
        if leaf[i] and cls in ("geranium", "camellia", "oleander"):
            c = q.reshape(-1, 3)[np.repeat(k, 4) == k[i]].mean(0)       # lit as one round bush, not as cards
            d = q[i] - c + [0, 0, .15]
            M[i * 4:i * 4 + 4] = d / np.linalg.norm(d, axis=1)[:, None]
            C[i * 4:i * 4 + 4, :3] *= rng.uniform(.82, 1.0)
    C[:, 3] = 255
    T = (np.arange(len(q))[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3)
    L = np.repeat(leaf, 2)
    for cls, Q, u0, u1 in p.flag:                                   # both sides, the cloth is thin
        b = cell_box(CLASSES[cls][0])
        nn = np.cross(np.subtract(Q[1], Q[0]), np.subtract(Q[2], Q[0]))
        nn /= np.linalg.norm(nn)
        uv = np.array([(u0, 1), (u1, 1), (u1, 0), (u0, 0)])
        for s, idx in ((1, (0, 1, 2, 3)), (-1, (3, 2, 1, 0))):
            j = len(P)
            P, M = np.r_[P, np.array(Q)[list(idx)]], np.r_[M, [nn * s] * 4]
            U = np.r_[U, (b[:2] + uv * (b[2:] - b[:2]))[list(idx)]]
            C, T, L = np.r_[C, [(255, 255, 255, 255)] * 4], np.r_[T, [(j, j + 1, j + 2), (j, j + 2, j + 3)]], np.r_[L, [True, True]]
    good = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-8
    return P.astype(np.float32), M.astype(np.float32), U.astype(np.float32), np.clip(C, 0, 255).astype(np.uint8), T[good].astype(np.int32), L[good]


# ------------------------------------------------------------------ the shared pictures
def noise(rng, n, k):
    a = rng.random((k, k), np.float32)
    im = Image.fromarray(np.pad(a, 2, mode="wrap")).resize((n * (k + 4) // k,) * 2, Image.BICUBIC)
    o = 2 * n // k
    return np.asarray(im)[o:o + n, o:o + n]


def leaf_cell(rng, n, leaf, tone, count, flowers=(), fcount=0, fsize=0):
    """Leaves of (length, width) px over nothing, darker behind; flowers of the colours on top."""
    im = Image.new("RGBA", (n, n), (tone[0] // 2, tone[1] // 2, tone[2] // 2, 0))
    d = ImageDraw.Draw(im)

    def oval(c, a, L, W, col):
        e, f = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        P = [tuple(c + e * L * math.cos(t) + f * W * math.sin(t) * (1 - .35 * math.cos(t))) for t in np.linspace(0, math.tau, 14)]
        d.polygon(P, fill=(*[int(np.clip(v, 0, 255)) for v in col], 255))
        return e
    R = n * .46
    for i in range(count):
        r, a = R * math.sqrt(rng.random()) * .93, rng.random() * math.tau
        c = np.array([n / 2 + r * math.cos(a), n / 2 + r * math.sin(a)])
        q = (.5 + .5 * i / count) * rng.uniform(.8, 1.15)
        ang = a + rng.uniform(-.9, .9)
        e = oval(c, ang, leaf[0], leaf[1], np.array(tone) * q)
        d.line([tuple(c - e * leaf[0] * .8), tuple(c + e * leaf[0] * .8)], fill=(*[int(min(255, v * q * 1.25)) for v in tone], 255), width=2)
    for i in range(fcount):
        r, a = R * math.sqrt(rng.random()) * .8, rng.random() * math.tau
        c = np.array([n / 2 + r * math.cos(a), n / 2 + r * math.sin(a)])
        col = np.array(flowers[int(rng.integers(len(flowers)))])
        for k in range(9):
            b = k * math.tau / 5 + rng.uniform(-.2, .2)
            s = fsize * (1.0 if k < 5 else .55)
            oval(c + np.array([math.cos(b), math.sin(b)]) * s * (.7 if k < 5 else .3), b, s * .62, s * .5, col * rng.uniform(.78, 1.1))
    return im


def atlas():
    rng = np.random.default_rng(31)
    n = CELL
    B, H, R, A = np.ones((S, S, 3), np.float32), np.zeros((S, S), np.float32), np.full((S, S), .85, np.float32), np.ones((S, S), np.float32)

    def put(i, b, h=None, r=.85, a=None):
        s = np.s_[(i // G) * n:(i // G + 1) * n, (i % G) * n:(i % G + 1) * n]
        B[s], R[s] = np.clip(b, 0, 1), r
        if h is not None:
            H[s] = h
        if a is not None:
            A[s] = a
    g = rng.normal(0, 1, (n, n)).astype(np.float32)
    f = gaussian_filter(g, 1.1, mode="wrap") * 3
    grain = .9 + .055 * f - .28 * (f < -1.35) + .1 * (noise(rng, n, 6) - .5) - .18 * np.clip(noise(rng, n, 9) - .62, 0, 1)
    put(0, grain[..., None] * np.array([1, .995, .98]), f * .5, .82)
    y = np.arange(n)[:, None] / n
    fib = np.asarray(Image.fromarray(rng.normal(0, 1, (n, n)).astype(np.float32)).resize((n * 14, n)).crop((0, 0, n, n)))
    w = .86 + .09 * fib + .07 * np.sin((y * 34 + noise(rng, n, 5) * 2.2) * math.tau)
    put(1, w[..., None] * np.array([1, .97, .93]), fib * .8, .7)
    put(2, (.93 + .05 * f)[..., None] * np.ones(3), f * .35, .48)
    th = np.sin(np.arange(n) * math.tau / 4)
    put(3, (.95 + .02 * th[None] + .02 * th[:, None] - .06 * (noise(rng, n, 4) - .3))[..., None] * np.array([1, .985, .95]), None, .95)
    put(4, (.88 + .06 * f + .2 * (noise(rng, n, 5) - .5))[..., None] * np.ones(3), f * .3, .85)
    wv = noise(rng, n, 12) + noise(rng, n, 25) * .5
    put(5, np.array([.19, .27, .25]) + .06 * (wv - .7)[..., None], wv * 9, .06)
    put(6, np.array([.25, .185, .13]) * (.8 + .22 * f)[..., None], f * 2, .97)
    yy, xx = np.mgrid[0:n, 0:n] / n
    put(7, (.86 + .14 * np.exp(-((xx - .5) ** 2 + (yy - .55) ** 2) * 9))[..., None] * np.ones(3), None, .12)
    for i, args in ((8, ((30, 27), (98, 146, 62), 260, ((206, 32, 34), (222, 48, 52), (232, 92, 120)), 26, 24)),
                    (9, ((40, 20), (78, 124, 62), 300, ((214, 40, 66), (236, 150, 170)), 11, 27)),
                    (10, ((62, 11), (122, 152, 98), 330, ((238, 142, 166), (246, 196, 206)), 20, 20))):
        im = np.asarray(leaf_cell(rng, n, *args), np.float32) / 255
        put(i, im[..., :3], None, .6, im[..., 3])
    c = np.empty((n, n, 3))
    c[:] = np.array([213, 43, 30]) / 255                      # the Swiss flag: a cross of 5 squares of 6 of 32
    u = n / 32
    c[int(6 * u):int(26 * u), int(13 * u):int(19 * u)] = 1
    c[int(13 * u):int(19 * u), int(6 * u):int(26 * u)] = 1
    put(11, c, None, .9)
    c = np.empty((n, n, 3))
    c[:n // 2], c[n // 2:] = np.array([218, 37, 29]) / 255, np.array([0, 82, 165]) / 255     # Ticino: red over blue, as flown
    put(12, c, None, .9)
    im = Image.new("RGB", (n, n), (96, 74, 52))
    d = ImageDraw.Draw(im)
    for q in range(3):
        for j in range(2):
            x, z = 26 + q * 160, 24 + j * 240
            d.rectangle((x, z, x + 138, z + 212), fill=((244, 243, 236), (236, 240, 244), (246, 240, 214))[(q + j) % 3])
            d.rectangle((x + 12, z + 12, x + 126, z + 34), fill=((40, 60, 96), (120, 34, 34), (40, 84, 60))[(q + 2 * j) % 3])
            for t in range(9):
                d.line((x + 14, z + 56 + t * 16, x + 124 - (t * 37) % 50, z + 56 + t * 16), fill=(120, 120, 122), width=3)
    put(13, np.asarray(im, np.float32) / 255, None, .35)
    j = np.clip(1.1 - np.abs(xx - .5) * 2.4 + .35 * (noise(rng, n, 30) - .5), 0, 1)
    put(14, np.full((n, n, 3), .93), None, .1, (j > .35).astype(np.float32))
    gx, gy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * .16, (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * .16
    l = 1 / np.sqrt(gx * gx + gy * gy + 1)
    N = np.stack([-gx * l, gy * l, l], -1) * .5 + .5
    png = lambda a: Image.fromarray(np.clip(a * 255 + .5, 0, 255).astype(np.uint8))
    png(B).save(f"{OUT}/atlas_b.png", optimize=True)
    png(A).resize((1024, 1024), Image.BOX).save(f"{OUT}/atlas_o.png", optimize=True)
    png(N).resize((1024, 1024), Image.BOX).save(f"{OUT}/atlas_nm.png", optimize=True)
    png(R).resize((512, 512), Image.BOX).save(f"{OUT}/atlas_r.png", optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    out = {}
    for name, (fn, *ends) in THINGS.items():
        for lod in range(3):
            for key, v in zip(("p", "n", "u", "c", "t", "l"), arrays(name, fn, lod)):
                out[f"{name}.{lod}.{key}"] = v
        out[f"{name}.ends"] = np.array(ends, np.float32)
        print(name, [len(out[f"{name}.{lod}.t"]) for lod in range(3)], np.ptp(out[f"{name}.0.p"], axis=0).round(2))
    np.savez_compressed(f"{OUT}/parts.npz", **out)
    atlas()


if __name__ == "__main__":
    main()
