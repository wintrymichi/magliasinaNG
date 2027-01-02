"""Solids for the tank, each with bevelled edges, gathered into one mesh that remembers which node and material every face has.

All coordinates are Godot's: x right, y up, -z forwards, metres.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

NODES = []                 # names, in the order of the face layer "node"
TO_BLENDER = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


class Kit:
    def __init__(self, materials):
        self.materials = list(materials)
        self.bm = bmesh.new()
        self.node_layer = self.bm.faces.layers.int.new("node")
        self.node = "hull"

    def _add(self, b, mat, bevel, at=None, segments=1, sharp=28.0):
        if at is not None:
            b.transform(at)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        if bevel > 0:
            edges = [e for e in b.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(sharp)]
            if edges:
                bmesh.ops.bevel(b, geom=edges, offset=bevel, offset_type="OFFSET", segments=segments, profile=.5, affect="EDGES",
                                clamp_overlap=True, material=-1)
        if self.node not in NODES:
            NODES.append(self.node)
        n, k = NODES.index(self.node), self.materials.index(mat)
        new = {}
        for v in b.verts:
            new[v] = self.bm.verts.new(v.co)
        for f in b.faces:
            try:
                g = self.bm.faces.new([new[v] for v in f.verts])
            except ValueError:
                continue
            g.material_index = k
            g[self.node_layer] = n
        b.free()

    # --- solids
    def hull(self, mat, pts, bevel=.012, at=None):
        """The convex body round some points."""
        b = bmesh.new()
        for p in pts:
            b.verts.new(p)
        r = bmesh.ops.convex_hull(b, input=b.verts)
        junk = [v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.delete(b, geom=list(set(junk)), context="VERTS")
        bmesh.ops.dissolve_limit(b, angle_limit=math.radians(1.0), verts=b.verts, edges=b.edges)
        self._add(b, mat, bevel, at)

    def box(self, mat, c, size, bevel=.008, rot=None, at=None):
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        m = Matrix.Translation(c) @ (rot.to_4x4() if rot else Matrix()) @ Matrix.Diagonal((*size, 1))
        self._add(b, mat, min(bevel, min(size) * .3), at @ m if at else m)

    def prism(self, mat, zy, x0, x1, bevel=.012, at=None):
        """An outline seen from the side, drawn out across."""
        b = bmesh.new()
        v = [b.verts.new((x0, y, z)) for z, y in zy]
        f = b.faces.new(v)
        r = bmesh.ops.extrude_face_region(b, geom=[f])
        bmesh.ops.translate(b, vec=(x1 - x0, 0, 0), verts=[q for q in r["geom"] if isinstance(q, bmesh.types.BMVert)])
        self._add(b, mat, bevel, at)

    def lathe(self, mat, prof, a, way, n=24, bevel=0.0, turn=0.0, at=None, ring=False):
        """prof: (along, radius) from `a` in the direction `way`; the ends are closed, or with `ring` joined to each other."""
        b = bmesh.new()
        q = Vector((0, 0, 1)).rotation_difference(Vector(way).normalized()).to_matrix()
        a = Vector(a)
        rings = []
        for s, r in prof:
            if r < 1e-5:
                rings.append([b.verts.new(a + q @ Vector((0, 0, s)))])
            else:
                rings.append([b.verts.new(a + q @ Vector((r * math.cos(turn + math.tau * i / n), r * math.sin(turn + math.tau * i / n), s))) for i in range(n)])
        for u, v in zip(rings, rings[1:] + (rings[:1] if ring else [])):
            for i in range(n):
                j = (i + 1) % n
                p = [u[i], u[j], v[j], v[i]] if len(u) > 1 and len(v) > 1 else ([u[0], v[j], v[i]] if len(u) == 1 else [u[i], u[j], v[0]])
                b.faces.new(p)
        for r in () if ring else (rings[0], rings[-1]):
            if len(r) > 2:
                b.faces.new(r)
        self._add(b, mat, bevel, at)

    def rod(self, mat, a, b, r, n=12, bevel=.004, r2=None, turn=0.0, at=None):
        a, b = Vector(a), Vector(b)
        d = (b - a).length
        self.lathe(mat, [(0, r), (d, r if r2 is None else r2)], a, b - a, n, bevel, turn, at)

    def tube(self, mat, path, r, n=8, at=None):
        """A bent pipe or rope."""
        b = bmesh.new()
        p = [Vector(q) for q in path]
        up = None
        rings = []
        for i, c in enumerate(p):
            t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
            if up is None:
                up = t.orthogonal().normalized()
            up = (up - t * up.dot(t)).normalized()
            s = t.cross(up)
            rings.append([b.verts.new(c + (up * math.cos(math.tau * k / n) + s * math.sin(math.tau * k / n)) * r) for k in range(n)])
        for u, v in zip(rings, rings[1:]):
            for k in range(n):
                b.faces.new([u[k], u[(k + 1) % n], v[(k + 1) % n], v[k]])
        b.faces.new(rings[0])
        b.faces.new(rings[-1])
        self._add(b, mat, 0, at)

    def bolts(self, mat, where, way, r=.014, h=.010):
        for p in where:
            a = Vector(p)
            self.rod(mat, a - Vector(way) * .004, a + Vector(way).normalized() * h, r, 6, .002)

    # --- to Blender
    def objects(self):
        """One joined object with our axes turned to Blender's; split() takes it apart."""
        self.bm.transform(TO_BLENDER.to_4x4())
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new("tank")
        self.bm.to_mesh(me)
        for m in self.materials:
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        o = bpy.data.objects.new("tank", me)
        bpy.context.scene.collection.objects.link(o)
        return o


def bend(pts, r=.08, n=5):
    """Rounds the corners of a path."""
    p = [Vector(q) for q in pts]
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = (a - b), (c - b)
        k = min(r, u.length * .45, v.length * .45)
        s, e = b + u.normalized() * k, b + v.normalized() * k
        for i in range(n + 1):
            t = i / n
            out.append(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t)
    return out + [p[-1]]
