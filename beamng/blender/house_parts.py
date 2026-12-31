"""The kit of parts for the generated houses, modelled in Blender (2026-12-31, michi: "usa Blender per le case, fai delle case un po'
più carine, quelle generate proceduralmente").

Run it where Blender's Python module is installed (pip install bpy; no window needed). It writes beamng/dati/case_pezzi/parts.npz,
which pipeline/house_parts.py puts on the houses, so the build itself does not need Blender:
    python beamng/blender/house_parts.py [--sheet picture.png]

A part is a set of quads with a class (what it is made of) and an occlusion value per corner, baked here by rays, so that the pieces sit in
their own shade in every engine. Front view, as Blender has it: x to the right along the wall, -y out of the wall, z up, metres; the
origin is said at each part. Everything is our own drawing, no asset of others.
"""
import math, os, random, sys
import bpy              # first: it makes bmesh and mathutils importable
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "case_pezzi", "parts.npz")
CLASSES = ("paint", "stone", "plaster", "wood", "piode", "roof", "clay", "metal", "glass", "window", "cloth", "wall")
RAYS, REACH = 48, 0.8


class Part:
    def __init__(self):
        self.bm = bmesh.new()

    def _new(self, verts, cls, bevel=0.0, seg=1, rough=0.0, skip=()):
        faces = {f for v in verts for f in v.link_faces}
        for f in list(faces):
            n = f.normal
            for ax, s in skip:
                if n[ax] * s > 0.99:
                    faces.discard(f)
                    self.bm.faces.remove(f)
                    break
        for f in faces:
            f.material_index = CLASSES.index(cls)
        if bevel:
            ed = [e for e in {e for f in faces for e in f.edges} if len(e.link_faces) == 2 and e.calc_face_angle() > 0.6]
            r = bmesh.ops.bevel(self.bm, geom=ed, offset=bevel, segments=seg, affect="EDGES", profile=0.5)
            for f in r["faces"]:
                f.material_index = CLASSES.index(cls)
            verts = {v for f in r["faces"] for v in f.verts} | {v for v in verts if v.is_valid}
        if rough:
            for v in verts:
                if v.is_valid:
                    v.co += Vector([random.uniform(-rough, rough) for _ in range(3)])

    def box(self, cls, x0, x1, y0, y1, z0, z1, bevel=0.0, rough=0.0, skip=(), rot=None):
        m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        if rot:
            m = m @ Matrix.Rotation(rot[0], 4, rot[1])
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
        self.bm.normal_update()
        self._new(r["verts"], cls, bevel, rough=rough, skip=skip)

    def beam(self, cls, a, b, w, h, ends=True):
        """A bar from a to b, w wide (across), h high."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector((0, 0, 1)))
        s = s.normalized() if s.length > 1e-4 else Vector((1, 0, 0))
        t = s.cross(d)
        p = [[c + s * (w / 2 * i) + t * (h / 2 * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for c in (a, b)]
        v = [[self.bm.verts.new(q) for q in ring] for ring in p]
        fs = [self.bm.faces.new((v[0][i], v[0][(i + 1) % 4], v[1][(i + 1) % 4], v[1][i])) for i in range(4)]
        if ends:
            fs += [self.bm.faces.new(v[0][::-1]), self.bm.faces.new(v[1])]
        for f in fs:
            f.material_index = CLASSES.index(cls)
        self._out(fs, (a + b) / 2)

    def _out(self, fs, c):
        for f in fs:
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - c) < 0:
                f.normal_flip()

    def tube(self, cls, a, b, r0, r1=None, n=8, cap=True):
        """A round piece from a to b, radius r0 to r1."""
        a, b = Vector(a), Vector(b)
        r1 = r0 if r1 is None else r1
        d = (b - a).normalized()
        s = d.orthogonal().normalized()
        t = d.cross(s)
        ring = lambda c, r: [self.bm.verts.new(c + (s * math.cos(k * math.tau / n) + t * math.sin(k * math.tau / n)) * r) for k in range(n)]
        A, B = ring(a, r0), ring(b, max(r1, 1e-3))
        fs = [self.bm.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])) for k in range(n)]
        if cap:
            fs.append(self.bm.faces.new(B))
        for f in fs:
            f.material_index = CLASSES.index(cls)
        self._out(fs, (a + b) / 2)

    def sweep(self, cls, prof, x0, x1, ends=True):
        """A moulding: the profile [(out of the wall, z)] from top to bottom, along x."""
        A = [self.bm.verts.new((x0, -o, z)) for o, z in prof]
        B = [self.bm.verts.new((x1, -o, z)) for o, z in prof]
        fs = [self.bm.faces.new((A[k + 1], B[k + 1], B[k], A[k])) for k in range(len(prof) - 1)]
        if ends:
            fs += [self.bm.faces.new(A), self.bm.faces.new(B[::-1])]
        for f in fs:
            f.material_index = CLASSES.index(cls)

    def sheet(self, cls, P, both=False):
        v = [self.bm.verts.new(p) for p in P]
        self.bm.faces.new(v).material_index = CLASSES.index(cls)
        if both:
            w = [self.bm.verts.new(p) for p in P[::-1]]
            self.bm.faces.new(w).material_index = CLASSES.index(cls)

    def coppo(self, a, b, r=0.09, n=4, cls="clay"):
        """A canal tile lying from a (low end) to b (high end), its back up."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized()
        t = s.cross(d)
        arc = lambda c, q: [self.bm.verts.new(c + (s * math.cos(k * math.pi / n) + t * math.sin(k * math.pi / n)) * q) for k in range(n + 1)]
        A, B = arc(a, r), arc(b, r * 0.85)
        fs = [self.bm.faces.new((A[k], A[k + 1], B[k + 1], B[k])) for k in range(n)] + [self.bm.faces.new(A)]
        for f in fs:
            f.material_index = CLASSES.index(cls)
        self._out(fs, (a + b) / 2 - t * 0.05)

    def done(self):
        """(quads (n, 4, 3), class (n,), occlusion (n, 4) 0..1)"""
        bm = self.bm
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.join_triangles(bm, faces=[f for f in bm.faces if len(f.verts) == 3], angle_face_threshold=0.05,
                                 angle_shape_threshold=3.1, cmp_materials=True)
        bm.normal_update()
        bm.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(bm)
        Q, K, A = [], [], []
        for f in bm.faces:
            n = f.normal
            if f.calc_area() < 1e-6:
                continue
            s = n.orthogonal().normalized()
            t = n.cross(s)
            c = f.calc_center_median()
            ao = []
            for v in f.verts:
                p = v.co + (c - v.co) * 0.08 + n * 0.004
                hit = 0.0
                for i in range(RAYS):                          # a cosine-weighted hemisphere, the same every run
                    r, a = math.sqrt((i + 0.5) / RAYS), i * 2.399963
                    w = (s * math.cos(a) + t * math.sin(a)) * r + n * math.sqrt(1 - r * r)
                    h = tree.ray_cast(p, w, REACH)
                    if h[0] is not None:
                        hit += 1 - 0.6 * h[3] / REACH
                ao.append(1 - 0.75 * hit / RAYS)
            P = [tuple(v.co) for v in f.verts]
            if len(P) == 3:
                P.append(P[2]), ao.append(ao[2])
            Q.append(P), K.append(f.material_index), A.append(ao)
        return np.round(np.array(Q, np.float32), 3), np.array(K, np.uint8), np.round(np.array(A) * 255).astype(np.uint8)


KIT = {}


def part(f):
    KIT[f.__name__] = f
    return f


DOWN = ((2, -1),)
WALL = ((1, 1),)


# ------------------------------------------------------------------ chimney heads: on a stack 1 x 1 m (x, y scaled to the stack), z = 0 its top
@part
def head_slabs(p):
    """Rustico: four stubs of stone, a rough slab, a stone on it."""
    for x, y in ((-.36, -.34), (.34, -.36), (.36, .34), (-.34, .36)):
        p.box("stone", x - .12, x + .12, y - .12, y + .12, 0.07, 0.30, rough=0.02, skip=DOWN)
    p.box("piode", -.66, .64, -.66, .67, 0.29, 0.345, rough=0.025)
    p.box("stone", -.16, .2, -.13, .15, 0.34, 0.45, rough=0.03, skip=DOWN)


@part
def head_coppi(p):
    """Village house: little piers and a gabled hat of canal tiles."""
    p.box("plaster", -.56, .56, -.56, .56, 0.05, 0.12, skip=DOWN)
    for x in (-.4, .4):
        for y in (-.4, .4):
            p.box("plaster", x - .11, x + .11, y - .11, y + .11, 0.12, 0.36, skip=((2, -1), (2, 1)))
    for s in (-1, 1):
        for y in (-.5, -.17, .17, .5):
            p.coppo((s * .68, y, 0.33), (s * .02, y, 0.60), r=.17, n=3)
    p.coppo((0, -.7, 0.60), (0, .7, 0.605), r=.15, n=3)


@part
def head_cowl(p):
    """Recent house: a sheet collar, a steel pipe with its hat."""
    p.box("metal", -.6, .6, -.6, .6, 0.05, 0.11, skip=DOWN)
    p.tube("metal", (0, 0, 0.1), (0, 0, 0.55), .24, n=10, cap=False)
    p.tube("metal", (0, 0, 0.60), (0, 0, 0.74), .40, .02, n=10, cap=False)
    p.tube("metal", (0, 0, 0.62), (0, 0, 0.60), .40, .02, n=10, cap=False)
    for k in range(3):
        a = k * math.tau / 3
        x, y = .23 * math.cos(a), .23 * math.sin(a)
        p.beam("metal", (x, y, .5), (x, y, .63), .03, .03, ends=False)


@part
def head_pots(p):
    """Two clay pots on a cement bed."""
    p.box("stone", -.58, .58, -.58, .58, 0.04, 0.12, skip=DOWN)
    for x in (-.26, .26):
        p.tube("clay", (x, 0, .12), (x, 0, .5), .19, .15, n=8, cap=False)
        p.tube("clay", (x, 0, .5), (x, 0, .58), .21, .20, n=8)


@part
def head_rings(p):
    """Block of flats and houses of the sixties: the prefabricated head of cement louvres."""
    for i in range(4):
        z = 0.1 + i * 0.15
        p.box("stone", -.52, .52, -.52, .52, z, z + 0.075, skip=DOWN)
    for x in (-.4, .4):
        for y in (-.4, .4):
            p.box("stone", x - .06, x + .06, y - .06, y + .06, 0.05, 0.6, skip=((2, -1), (2, 1)))
    p.box("stone", -.62, .62, -.62, .62, 0.70, 0.79)


@part
def stack(p):
    """A chimney stack for the houses that have none: 1 x 1 x 1 m (scaled), z = 0 its foot under the roof, with its collar."""
    p.box("wall", -.5, .5, -.5, .5, 0, .94, skip=((2, -1), (2, 1)))
    p.box("wall", -.58, .58, -.58, .58, .93, 1.0, skip=())


# ------------------------------------------------------------------ dormers: front of the window wall at y = 0, x centred, z = 0 the sill of the window;
# the body runs 3.4 m into the roof (+y) and 1.3 m under the sill: the roof hides what is behind it. "wall" takes the plaster of the house, "roof" its roof
@part
def dormer_gable(p):
    w, h, L = .62, 1.12, 3.4
    top = h + .60
    f = [(-w, 0, -1.3), (w, 0, -1.3), (w, 0, h + .14), (0, 0, top), (-w, 0, h + .14)]
    p.sheet("wall", f)
    for s in (-1, 1):
        q = [(s * w, 0, -1.3), (s * w, L, -1.3), (s * w, L, h + .14), (s * w, 0, h + .14)]
        p.sheet("wall", q if s > 0 else q[::-1])
    p.sheet("window", [(-.42, -.03, 0), (.42, -.03, 0), (.42, -.03, 1.05), (-.42, -.03, 1.05)])
    for x0, x1, z0, z1 in ((-.52, -.42, -.06, 1.15), (.42, .52, -.06, 1.15), (-.42, .42, 1.05, 1.15)):
        p.box("wood", x0, x1, -.07, 0, z0, z1, skip=WALL)
    p.box("stone", -.58, .58, -.13, 0, -.11, -.05, skip=WALL)
    for s in (-1, 1):                                       # the two slopes, 9 cm thick, 22 cm over the wall
        a, b = Vector((s * (w + .22), 0, h - .05)), Vector((0, 0, top + .09))
        t = Vector((0, 0, -.09))
        for q, c in (([a + Vector((0, -.25, 0)), b + Vector((0, -.25, 0)), b + Vector((0, L, 0)), a + Vector((0, L, 0))], "roof"),
                     ([a + t + Vector((0, -.25, 0)), a + t + Vector((0, L, 0)), b + t + Vector((0, L, 0)), b + t + Vector((0, -.25, 0))], "wood"),
                     ([a + Vector((0, -.25, 0)), a + Vector((0, L, 0)), a + t + Vector((0, L, 0)), a + t + Vector((0, -.25, 0))], "wood"),
                     ([b + Vector((0, -.25, 0)), a + Vector((0, -.25, 0)), a + t + Vector((0, -.25, 0)), b + t + Vector((0, -.25, 0))], "wood")):
            p.sheet(c, q if s < 0 else q[::-1])
    p.beam("clay", (0, -.26, top + .09), (0, L, top + .09), .16, .06)


@part
def dormer_shed(p):
    """The wide one with one gentle slope, of the houses turned into flats."""
    w, h, L = 1.25, 1.1, 3.4
    for s in (-1, 1):
        q = [(s * w, 0, -1.3), (s * w, L, -1.3), (s * w, L, h + .6), (s * w, 0, h + .12)]
        p.sheet("wall", q if s > 0 else q[::-1])
    p.sheet("wall", [(-w, 0, -1.3), (w, 0, -1.3), (w, 0, h + .12), (-w, 0, h + .12)])
    for x in (-.58, .58):
        p.sheet("window", [(x - .42, -.03, 0), (x + .42, -.03, 0), (x + .42, -.03, 1.0), (x - .42, -.03, 1.0)])
        for x0, x1, z0, z1 in ((x - .50, x - .42, -.06, 1.08), (x + .42, x + .50, -.06, 1.08), (x - .42, x + .42, 1.0, 1.08)):
            p.box("wood", x0, x1, -.06, 0, z0, z1, skip=WALL)
    p.box("metal", -w, w, -.10, 0, -.10, -.05, skip=WALL)
    z = lambda y: h + .12 + .14 * y
    x = w + .18
    p.sheet("roof", [(-x, -.3, z(-.3) + .1), (x, -.3, z(-.3) + .1), (x, L, z(L) + .1), (-x, L, z(L) + .1)])
    p.sheet("wood", [(-x, L, z(L)), (x, L, z(L)), (x, -.3, z(-.3)), (-x, -.3, z(-.3))])
    p.sheet("metal", [(-x, -.3, z(-.3)), (x, -.3, z(-.3)), (x, -.3, z(-.3) + .1), (-x, -.3, z(-.3) + .1)])
    for s in (-1, 1):
        q = [(s * x, -.3, z(-.3)), (s * x, L, z(L)), (s * x, L, z(L) + .1), (s * x, -.3, z(-.3) + .1)]
        p.sheet("metal", q if s > 0 else q[::-1])


@part
def skylight(p):
    """A roof window: lies on the slope (x along the eave, y up the slope, z out of the roof), origin its middle."""
    w, h = .40, .60
    for x0, x1, y0, y1 in ((-w - .08, -w, -h - .08, h + .08), (w, w + .08, -h - .08, h + .08), (-w, w, -h - .08, -h), (-w, w, h, h + .08)):
        p.box("metal", x0, x1, y0, y1, -.02, .09, skip=DOWN + (() if x1 - x0 < .2 else ((0, 1), (0, -1))) + (
            ((0, -1),) if x0 == w else ((0, 1),) if x1 == -w else ((1, -1),) if y0 == h else ((1, 1),) if y1 == -h else ()))
    p.sheet("glass", [(-w, -h, .06), (w, -h, .06), (w, h, .06), (-w, h, .06)])


# ------------------------------------------------------------------ over the doors: origin on the wall, middle, underside of the lintel's top
@part
def canopy_wood(p):
    """Two brackets with their struts, rafters and a little roof in the tiles of the house."""
    L, D = .85, .95
    for x in (-L + .12, L - .12):
        p.beam("wood", (x, 0, .12), (x, -D + .1, .12), .09, .11)
        p.beam("wood", (x, -.02, -.52), (x, -D + .22, .07), .08, .08)
        p.box("wood", x - .045, x + .045, -.08, 0, -.62, .55, skip=WALL)
    p.beam("wood", (-L, -D + .1, .20), (L, -D + .1, .20), .09, .09)
    up = lambda y: .28 + (y + D) * .34
    for x in (-L + .05, -.28, .28, L - .05):
        p.beam("wood", (x, -D - .02, up(-D) - .05), (x, 0, up(0) - .05), .06, .07)
    x = L + .1
    y0 = -D - .1
    a, b = up(y0), up(0)
    p.sheet("roof", [(-x, y0, a + .05), (x, y0, a + .05), (x, 0, b + .05), (-x, 0, b + .05)])
    p.sheet("wood", [(-x, 0, b), (x, 0, b), (x, y0, a), (-x, y0, a)])
    p.sheet("wood", [(-x, y0, a), (x, y0, a), (x, y0, a + .05), (-x, y0, a + .05)])
    for s in (-1, 1):
        q = [(s * x, y0, a), (s * x, 0, b), (s * x, 0, b + .05), (s * x, y0, a + .05)]
        p.sheet("wood", q if s > 0 else q[::-1])


@part
def canopy_slab(p):
    """The thin concrete slab of the fifties and sixties."""
    p.box("stone", -.95, .95, -1.0, 0, .14, .26, skip=WALL)
    p.box("metal", -.96, .96, -1.02, 0, .26, .285, skip=WALL + DOWN)


@part
def canopy_glass(p):
    """A pane hung on two steel rods."""
    p.sheet("glass", [(-.9, -1.0, .20), (.9, -1.0, .20), (.9, 0, .26), (-.9, 0, .26)])
    p.sheet("glass", [(-.9, 0, .24), (.9, 0, .24), (.9, -1.0, .18), (-.9, -1.0, .18)])
    for x in (-.65, .65):
        p.beam("metal", (x, 0, .22), (x, -.95, .17), .035, .05)
        p.beam("metal", (x, -.01, .85), (x, -.85, .2), .02, .02, ends=False)
        p.box("metal", x - .05, x + .05, -.02, 0, .78, .92, skip=WALL)
    p.beam("metal", (-.9, -1.0, .19), (.9, -1.0, .19), .02, .04)


@part
def canopy_stone(p):
    """Rustico: a slab of gneiss on two corbels."""
    p.box("piode", -.85, .85, -.62, 0, .13, .20, rough=0.018, skip=WALL)
    for x in (-.6, .6):
        p.sweep("stone", [(0, .13), (.42, .13), (.40, .05), (.10, -.12), (0, -.12)], x - .08, x + .08)


# ------------------------------------------------------------------ on the walls
@part
def corbel(p):
    """The stone bracket under a balcony of an old house: origin on the wall under the slab. Scaled in depth (y)."""
    p.sweep("stone", [(0, 0), (1.0, 0), (1.0, -.09), (.92, -.16), (.68, -.18), (.38, -.31), (.14, -.33), (0, -.40)], -.085, .085)


@part
def corbel_wood(p):
    p.beam("wood", (0, 0, -.07), (0, -1.0, -.07), .12, .13)
    p.beam("wood", (0, -.02, -.62), (0, -.72, -.12), .10, .10)


@part
def grille(p):
    """The iron grille before a ground floor window, for an opening 1 x 1 m, origin its lower left corner."""
    for i in range(1, 7):
        p.beam("metal", (i / 7, -.05, .02), (i / 7, -.05, .98), .016, .016, ends=False)
    for z in (.03, .36, .67, .97):
        p.beam("metal", (0, -.05, z), (1, -.05, z), .03, .012, ends=False)


@part
def lamp(p):
    """The lantern by the door: origin on the wall at the bracket."""
    p.box("metal", -.05, .05, -.02, 0, -.10, .10, skip=WALL)
    p.beam("metal", (0, 0, .06), (0, -.20, .10), .02, .02, ends=False)
    p.tube("metal", (0, -.20, .03), (0, -.20, .12), .11, .02, n=6)
    p.tube("glass", (0, -.20, -.17), (0, -.20, .03), .055, .085, n=6, cap=False)
    p.tube("metal", (0, -.20, -.17), (0, -.20, -.20), .06, .03, n=6)


@part
def letterbox(p):
    p.box("metal", -.19, .19, -.13, 0, -.16, .14, skip=WALL)
    p.box("metal", -.15, .15, -.145, -.12, .04, .075, skip=WALL)


@part
def condenser(p):
    """The outdoor unit of an air conditioner on its two arms."""
    p.box("paint", -.42, .42, -.40, -.09, 0, .60, bevel=0.02)
    for i in range(6):
        a, b = i * math.tau / 6, (i + 1) * math.tau / 6
        p.sheet("glass", [(-.10, -.403, .30), (-.10 + .23 * math.cos(a), -.403, .30 + .23 * math.sin(a)),
                          (-.10 + .23 * math.cos(b), -.403, .30 + .23 * math.sin(b))])
    for x in (-.28, .28):
        p.beam("metal", (x, 0, -.03), (x, -.42, -.03), .04, .04)
        p.beam("metal", (x, -.01, -.33), (x, -.36, -.04), .03, .03, ends=False)


@part
def awning(p):
    """The sun awning over a balcony, half out: 1 m wide (scaled in x), origin on the wall at its box."""
    p.box("paint", 0, 1, -.16, 0, -.07, .09, skip=WALL)
    for k in range(3):
        y0, y1 = -.12 - .36 * k, -.12 - .36 * (k + 1)
        z = lambda y: -.02 + (y + .12) * .42 - .035 * math.sin(math.pi * (-(y + .12)) / 1.08)
        a, b = z(y0), z(y1)
        p.sheet("cloth", [(0, y1, b), (1, y1, b), (1, y0, a), (0, y0, a)], both=True)
    e = -.12 - .36 * 3
    p.sheet("cloth", [(0, e, z(e) - .20), (1, e, z(e) - .20), (1, e, z(e)), (0, e, z(e))], both=True)
    p.box("paint", 0, 1, e - .03, e + .02, z(e) - .02, z(e) + .03)
    for x in (.02, .98):
        p.beam("metal", (x, 0, -.25), (x, e, z(e)), .02, .035, ends=False)


@part
def hood(p):
    """The stone hood over a window of a town house: 1 m wide (scaled in x), origin middle, on the top of the frame."""
    p.sweep("stone", [(0, .20), (.20, .16), (.21, .12), (.13, .055), (.05, 0), (0, 0)], -.5, .5)


@part
def cornice(p):
    """The moulding under the eaves of a town house: 1 m, origin the top of the wall."""
    p.sweep("plaster", [(.30, 0), (.30, -.06), (.25, -.09), (.20, -.17), (.10, -.24), (.05, -.32), (.05, -.42), (0, -.44)], 0, 1, ends=False)


@part
def band(p):
    """The string course between two floors: 1 m, origin its middle."""
    p.sweep("plaster", [(0, .10), (.07, .08), (.07, .035), (.04, .0), (.035, -.08), (0, -.095)], 0, 1, ends=False)


for i in range(4):
    def quoin(p, i=i):
        """A corner stone of a rustico: the corner is the vertical edge at x = 0 of the front (y = 0); +y goes along the other wall."""
        a, b = ((.52, .26), (.28, .50), (.46, .24), (.25, .44))[i]
        h = (.30, .27, .33, .29)[i]
        p.box("stone", -.028, a, -.028, b, .012, h - .012, rough=.009, skip=((1, 1), (0, 1)))
    KIT[f"quoin{i}"] = quoin


@part
def garage_frame(p):
    """The lintel and jambs round a garage door 1 x 1 m (scaled), origin its lower middle."""
    p.box("stone", -.5, .5, -.06, 0, 1.0, 1.085, skip=WALL)
    for s in (-1, 1):
        x0, x1 = sorted((s * .5, s * .555))
        p.box("stone", x0, x1, -.06, 0, 0, 1.085, skip=WALL + DOWN)


# the simple shapes for the far level (130 to 600 m)
@part
def far_head(p):
    p.box("stone", -.55, .55, -.55, .55, .04, .5, skip=DOWN)


@part
def far_stack(p):
    p.box("wall", -.5, .5, -.5, .5, 0, 1, skip=((2, -1), (2, 1)))


@part
def far_dormer(p):
    w, h, L = .7, 1.12, 3.4
    p.sheet("wall", [(-w, 0, -1.3), (w, 0, -1.3), (w, 0, h + .1), (0, 0, h + .6), (-w, 0, h + .1)])
    p.sheet("window", [(-.45, -.05, 0), (.45, -.05, 0), (.45, -.05, 1.05), (-.45, -.05, 1.05)])
    for s in (-1, 1):
        q = [(s * w, 0, -1.3), (s * w, L, -1.3), (s * w, L, h + .1), (s * w, 0, h + .1)]
        p.sheet("wall", q if s > 0 else q[::-1])
        q = [(s * (w + .15), -.25, h), (0, -.25, h + .68), (0, L, h + .68), (s * (w + .15), L, h)]
        p.sheet("roof", q if s < 0 else q[::-1])


def sheet(parts, path):
    """A picture of the whole kit, rendered here."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tone = dict(paint=(.8, .8, .78), stone=(.42, .42, .40), plaster=(.75, .68, .5), wood=(.28, .15, .07), piode=(.35, .36, .35), roof=(.45, .2, .12),
                clay=(.5, .2, .1), metal=(.12, .12, .13), glass=(.05, .08, .1), window=(.05, .08, .1), cloth=(.7, .3, .1), wall=(.8, .7, .5))
    mats = []
    for c in CLASSES:
        m = bpy.data.materials.new(c)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = tone[c] + (1,)
        mats.append(m)
    n = 8
    for i, (k, (Q, K, A)) in enumerate(parts.items()):
        V = [tuple(v) for q in Q for v in q]
        F = [(4 * j, 4 * j + 1, 4 * j + 2) + (() if (Q[j][2] == Q[j][3]).all() else (4 * j + 3,)) for j in range(len(Q))]
        me = bpy.data.meshes.new(k)
        me.from_pydata(V, [], F)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", K.astype(np.int32))
        o = bpy.data.objects.new(k, me)
        ext = max(np.ptp(Q.reshape(-1, 3), axis=0).max(), .2)
        c = (Q.reshape(-1, 3).min(0) + Q.reshape(-1, 3).max(0)) / 2
        s = 1.7 / ext
        o.scale = (s,) * 3
        o.location = (i % n * 2.2 - c[0] * s, -c[1] * s, -(i // n) * 2.2 - c[2] * s)
        bpy.context.scene.collection.objects.link(o)
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 18.5
    r = (len(parts) - 1) // n
    d = Vector((-.55, -1, .45)).normalized()
    cam.location = Vector((n * 1.1 - 1.1, 0, -r * 1.1)) + d * 40
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(50), 0, math.radians(-50))
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.6, .7, .85, 1)
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 1500, int(1500 * (r + 1.4) / n)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parts = {}
    for k, f in KIT.items():
        random.seed(k)
        p = Part()
        f(p)
        parts[k] = p.done()
        print(f"{k:14s} {len(parts[k][0]):4d} quads")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    np.savez_compressed(OUT, classes=np.array(CLASSES), **{f"{k}.{n}": a for k, v in parts.items() for n, a in zip("qka", v)})
    print(OUT, os.path.getsize(OUT))
    if "--sheet" in sys.argv:
        sheet(parts, os.path.abspath(sys.argv[sys.argv.index("--sheet") + 1]))
