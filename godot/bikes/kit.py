"""Shapes for the motorbikes, in Blender (bpy). x to the right, y forwards, z up, metres; the ground is z = 0, the middle between the axles y = 0.
A Part collects pieces of any material and becomes one object of the .glb, with its own origin."""
import math
import os
import sys

import bpy                                 # first: it brings the other two
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "game", "bike", "models")

# name: r, g, b (linear), roughness, metal, more (two: seen from both sides)
TABLE = {
    "paint": (.01, .05, .42, .16, .2, {"coat": 1}),                # the colour of the menu
    "base": (.006, .006, .007, .10, 0, {"coat": 1}),               # the bike's second colour
    "white": (.72, .73, .74, .2, 0, {"coat": 1}),
    "silver": (.42, .43, .45, .30, .75, {}),
    "black": (.014, .014, .015, .58, 0, {"two": 1}),               # plastic
    "satin": (.018, .018, .020, .36, .35, {}),                     # lacquered metal
    "engine": (.040, .041, .044, .46, .55, {}),
    "cover": (.11, .112, .118, .36, .8, {}),
    "alu": (.50, .51, .53, .32, 1, {}),
    "chrome": (.74, .75, .77, .09, 1, {}),
    "steel": (.33, .31, .29, .28, 1, {}),
    "gold": (.55, .30, .07, .28, .9, {}),
    "disc": (.36, .36, .37, .32, 1, {"two": 1}),
    "chain": (.13, .12, .10, .42, .9, {}),
    "tyre": (.014, .014, .014, .86, 0, {}),
    "rubber": (.012, .012, .012, .78, 0, {}),
    "rim": (.01, .05, .42, .2, .3, {"coat": 1}),                   # takes the paint's colour unless the bike says another
    "seat": (.013, .013, .014, .62, 0, {}),
    "gap": (.003, .003, .003, .95, 0, {"two": 1}),
    "radiator": (.020, .020, .022, .6, .5, {}),
    "lens": (.06, .065, .07, .03, 0, {"alpha": .12}),
    "screen": (.02, .022, .025, .03, 0, {"alpha": .45, "two": 1}),
    "bowl": (.012, .012, .014, .22, .3, {}),
    "lamp_front": (.95, .97, 1.0, .25, 0, {"glow": (1.0, .98, .95, 1.4)}),
    "lamp_rear": (.36, .006, .006, .12, 0, {"glow": (1, .02, .01, .30)}),
    "amber": (.75, .22, .01, .15, 0, {}),
    "dial": (.006, .008, .012, .12, 0, {"glow": (.02, .035, .06, .5)}),
    "ui": (.8, .8, .8, .4, 0, {"glow": (.85, .92, 1.0, 1.1)}),
    "mirror": (.85, .86, .88, .03, 1, {}),
    "plate": (.86, .86, .85, .45, 0, {"two": 1}),
    "accent": (.45, .012, .010, .35, 0, {}),
    # the rider
    "helmet": (.70, .71, .72, .12, 0, {"coat": 1}),
    "visor": (.010, .012, .016, .04, .4, {}),
    "leather": (.016, .016, .018, .50, 0, {}),
    "leather2": (.60, .61, .62, .46, 0, {}),
    "jeans": (.022, .030, .050, .92, 0, {}),
    "boot": (.012, .012, .013, .55, 0, {}),
}


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    r, g, b, rough, metal, x = TABLE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (r, g, b, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if "coat" in x:
        p.inputs["Coat Weight"].default_value = 1
    if "alpha" in x:
        p.inputs["Alpha"].default_value = x["alpha"]
    if "glow" in x:
        p.inputs["Emission Color"].default_value = (*x["glow"][:3], 1)
        p.inputs["Emission Strength"].default_value = x["glow"][3]
    if name == "plate" and os.path.exists(os.path.join(MODELS, "bike_plate.png")):
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(MODELS, "bike_plate.png"), check_existing=True)
        m.node_tree.links.new(t.outputs[0], p.inputs["Base Color"])
    m.use_backface_culling = "two" not in x
    return m


def V(*a):
    return Vector(a)


def smooth(points, n):
    """Catmull-Rom through the points (any dimension), n steps between two."""
    p = np.array(points, float)
    if len(p) < 3:
        return np.array([p[0] + (p[-1] - p[0]) * t for t in np.linspace(0, 1, n + 1)])
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])


class Part:
    def __init__(self, name, at=(0, 0, 0)):
        self.name, self.at, self.bits = name, Vector(at), []

    # ---- pieces. Each returns its bmesh so that it can be changed
    def add(self, bm, mat, mirror=False, sharp=32):
        for m in [False, True][:2 if mirror else 1]:
            b = bm.copy() if m else bm
            if m:
                for v in b.verts:
                    v.co.x = -v.co.x
                bmesh.ops.reverse_faces(b, faces=b.faces)
            self.bits.append([b, mat, sharp])
        return bm

    def grid(self, rows, mat, close=True, caps=(True, True), mirror=False, sharp=32):
        """Rows of points, joined to a skin."""
        bm = bmesh.new()
        vs = [[bm.verts.new(p) for p in r] for r in rows]
        n = len(rows[0])
        for a, b in zip(vs, vs[1:]):
            for i in range(n if close else n - 1):
                j = (i + 1) % n
                q = [a[i], a[j], b[j], b[i]]
                try:
                    bm.faces.new(q)
                except ValueError:
                    pass
        if caps[0]:
            bm.faces.new(vs[0][::-1])
        if caps[1]:
            bm.faces.new(vs[-1])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, mat, mirror, sharp)

    def tube(self, path, r, mat, n=12, steps=8, mirror=False, caps=True):
        """A tube along a smooth line; r a number or one for each point."""
        k = len(path)
        r = [r] * k if np.isscalar(r) else r
        p = smooth([(*a, b) for a, b in zip(path, r)], steps if k > 2 else 1)
        rows, side = [], None
        for i, q in enumerate(p):
            t = Vector(p[min(i + 1, len(p) - 1)][:3] - p[max(i - 1, 0)][:3]).normalized()
            side = (side - t * side.dot(t)).normalized() if side else t.orthogonal().normalized()
            up = t.cross(side)
            rows.append([Vector(q[:3]) + (side * math.cos(a) + up * math.sin(a)) * q[3] for a in np.linspace(0, math.tau, n, endpoint=False)])
        return self.grid(rows, mat, caps=(caps, caps), mirror=mirror)

    def rod(self, a, b, r, mat, n=12, mirror=False, bevel=0.0):
        a, b = Vector(a), Vector(b)
        if bevel:
            d = (b - a).normalized() * bevel
            return self.turn([(r - bevel, 0), (r, bevel), (r, (b - a).length - bevel), (r - bevel, (b - a).length)], mat, a, b - a, n, mirror)
        return self.tube([a, b], r, mat, n, mirror=mirror)

    def turn(self, profile, mat, at=(0, 0, 0), axis=(1, 0, 0), n=32, mirror=False, closed=False, sharp=32, smooth_n=0, caps=True):
        """Turned on a lathe: profile of (radius, way along the axis). closed: a ring."""
        ax = Vector(axis).normalized()
        s = ax.orthogonal().normalized()
        u = ax.cross(s)
        pr = smooth(profile, smooth_n) if smooth_n else profile
        rows = [[Vector(at) + ax * h + (s * math.cos(a) + u * math.sin(a)) * max(r, 0) for a in np.linspace(0, math.tau, n, endpoint=False)] for r, h in pr]
        if closed:
            rows.append(rows[0])
        ends = (caps and not closed and pr[0][0] > 1e-5, caps and not closed and pr[-1][0] > 1e-5)
        return self.grid(rows, mat, caps=ends, mirror=mirror, sharp=sharp)

    def plate(self, outline, x, thick, mat, bevel=.003, mirror=False, seg=2, holes=()):
        """A flat piece seen from the side: outline [(y, z)] or [(y, z, x)], from x outwards by `thick`."""
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((p[2] if len(p) > 2 else x, p[0], p[1])) for p in outline])
        if f.normal.length == 0:
            f.normal_update()
        out = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, verts=[v for v in out["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(thick, 0, 0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, affect="EDGES", profile=.6, clamp_overlap=True)
        return self.add(bm, mat, mirror)

    def box(self, size, at, mat, bevel=.003, turn=None, mirror=False, seg=2):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.transform(bm, matrix=Matrix.Diagonal((*size, 1)), verts=bm.verts)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * .45), segments=seg, affect="EDGES", profile=.6, clamp_overlap=True)
        m = Matrix.Translation(at) @ (turn.to_4x4() if turn else Matrix())
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
        return self.add(bm, mat, mirror)

    def loft(self, sections, mat, n=36, steps=6, axis="y", mirror=False, caps=(True, True), sharp=50):
        """Skin over sections (y, z of the middle, half width, up, down, roundness of the upper half, of the lower half[, x of the middle[, pinch]]).
        Roundness 2 is an ellipse, more is boxier. Pinch draws the sides in under the widest line."""
        s = [tuple(q) + (0,) * (9 - len(q)) for q in sections]
        rows = []
        for y, z, w, up, dn, e1, e2, x, pinch in smooth(s, steps):
            row = []
            for a in np.linspace(0, math.tau, n, endpoint=False):
                c, d = math.cos(a), math.sin(a)
                e = e1 if d >= 0 else e2
                px = math.copysign(abs(c) ** (2 / max(e, .5)), c) * max(w, 0)
                pz = math.copysign(abs(d) ** (2 / max(e, .5)), d)
                if pz < 0:
                    px *= 1 - pinch * -pz
                pz *= max(up if d >= 0 else dn, 0)
                row.append((x + px, y, z + pz) if axis == "y" else (x + px, z + pz, y))
            rows.append(row)
        return self.grid(rows, mat, caps=caps, mirror=mirror, sharp=sharp)

    def bolt(self, at, r=.006, mat="alu", side=1):
        self.turn([(r, 0), (r, .004), (r * .7, .0052), (r * .45, .0052), (r * .45, .002)], mat, at, (side, 0, 0), 10)

    def decal(self, bm, polygons, mat, side=1, lift=.0006):
        """Cuts convex figures [(y, z)...], seen from the side, out of a skin and lays them on it."""
        for poly in polygons:
            b = bm.copy()
            c = np.mean(poly, 0)
            for p, q in zip(poly, poly[1:] + poly[:1]):
                n = Vector((0, q[1] - p[1], p[0] - q[0])).normalized()
                if n.dot(Vector((0, c[0] - p[0], c[1] - p[1]))) > 0:
                    n = -n
                bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, *p), plane_no=n, clear_outer=True)
            b.normal_update()
            bmesh.ops.delete(b, geom=[f for f in b.faces if f.normal.x * side < .12], context="FACES")
            b.normal_update()
            for v in b.verts:
                v.co += v.normal * lift
            if b.faces:
                self.add(b, mat)

    def cut(self, bm, polygons, lining="black"):
        """Takes convex figures, seen from the side, out of a skin that was added before; the skin gets a lining."""
        for poly in polygons:
            c = np.mean(poly, 0)
            planes = []
            for p, q in zip(poly, poly[1:] + poly[:1]):
                n = Vector((0, q[1] - p[1], p[0] - q[0])).normalized()
                if n.dot(Vector((0, c[0] - p[0], c[1] - p[1]))) > 0:
                    n = -n
                planes.append((Vector((0, *p)), n))
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, *p), plane_no=n)
            gone = [f for f in bm.faces if all((f.calc_center_median() - a).dot(n) < 1e-6 for a, n in planes)]
            bmesh.ops.delete(bm, geom=gone, context="FACES")
        if lining:
            inner = bm.copy()
            inner.normal_update()
            for v in inner.verts:
                v.co -= v.normal * .004
            self.add(inner, lining)
        return bm

    # ---- the whole
    def build(self):
        mats, me = [], bpy.data.meshes.new(self.name)
        whole = bmesh.new()
        uv = whole.loops.layers.uv.new("UVMap")
        for bm, mat, sharp in self.bits:
            if mat not in mats:
                mats.append(mat)
            bm.normal_update()
            own = bm.loops.layers.uv.active
            for e in bm.edges:
                e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(sharp)
            vs = [whole.verts.new(v.co - self.at) for v in bm.verts]
            bm.verts.index_update()
            for f in bm.faces:
                try:
                    g = whole.faces.new([vs[v.index] for v in f.verts])
                except ValueError:
                    continue
                g.smooth = True
                g.material_index = mats.index(mat)
                for a, b in zip(g.loops, f.loops):
                    co = b.vert.co
                    a[uv].uv = b[own].uv if own else (co.y, co.z)
                for a, b in zip(g.edges, f.edges):
                    a.smooth = b.smooth
        whole.to_mesh(me)
        for m in mats:
            me.materials.append(material(m))
        o = bpy.data.objects.new(self.name, me)
        o.location = self.at
        bpy.context.scene.collection.objects.link(o)
        return o


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def export(parts, name):
    os.makedirs(MODELS, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    made = [p.build() for p in parts]
    for o in made:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(MODELS, name + ".glb"), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False)
    n = 0
    for o in made:
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
        print("  %-10s %6d triangles" % (o.name, len(o.data.loop_triangles)))
    print(name, n, "triangles")
    return made


def table():
    """The materials as the game reads them."""
    rows = []
    for n, (r, g, b, rough, metal, x) in TABLE.items():
        more = ", ".join('"%s": %s' % (k, list(v) if isinstance(v, tuple) else v) for k, v in x.items())
        rows.append('\t"%s": [%g, %g, %g, %g, %g, {%s}],' % (n, r, g, b, rough, metal, more))
    with open(os.path.join(HERE, "..", "game", "bike", "bike_materials.gd"), "w", newline="\n") as f:
        f.write("class_name BikeMaterials\n## Written by godot/bikes/export.py from kit.py: do not change it here.\n\n"
                "## name: [red, green, blue (linear), roughness, metal, more]\nconst TABLE := {\n" + "\n".join(rows) + "\n}\n")


def picture(path, eye, look, res=(960, 640), samples=10, lens=60, parts=None):
    """A quick picture for the eye, with Cycles on the processor."""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.render.resolution_x, s.render.resolution_y = res
    s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.8, .85, .95, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .55
    s.world = w
    if "ground" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=40)
        g = bpy.context.object
        g.name = "ground"
        m = bpy.data.materials.new("ground")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.35, .35, .35, 1)
        g.data.materials.append(m)
        for n, at, size, e in [("a", (3, 3, 4), 3, 260), ("b", (-4, 2, 3), 2, 160), ("c", (0, -4, 4), 3, 140)]:
            d = bpy.data.lights.new(n, "AREA")
            d.size, d.energy = size, e
            o = bpy.data.objects.new(n, d)
            o.location = at
            o.rotation_euler = (Vector((0, 0, .5)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
            s.collection.objects.link(o)
    c = bpy.data.objects.get("cam")
    if not c:
        c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        s.collection.objects.link(c)
    c.data.lens = lens
    c.location = eye
    c.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    s.camera = c
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
