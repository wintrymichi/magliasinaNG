"""Parts that the boats share, built with the tools of ../jet/shapes.py."""
import glob
import math

import bpy
import numpy as np

import hull                                                          # noqa: F401  (puts ../jet on the path)
import materials as M
import shapes as s

TAU = 2 * math.pi


def sweep(name, path, r, mat, k=10, closed=False, flat=1.0):
    """A bar of radius r along the points; flat < 1 presses it in height."""
    P = np.asarray(path, float)
    n = len(P)
    rings = []
    for i in range(n):
        a = P[(i - 1) % n] if closed or i else P[i]
        b = P[(i + 1) % n] if closed or i < n - 1 else P[i]
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        side = np.cross(d, [0, 1, 0])
        if np.linalg.norm(side) < 1e-3:
            side = np.array([1.0, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, d)
        t = np.arange(k) / k * TAU
        rr = r[i] if isinstance(r, (list, tuple, np.ndarray)) else r
        rings.append(P[i] + rr * (np.cos(t)[:, None] * side + flat * np.sin(t)[:, None] * up))
    if closed:
        rings.append(rings[0])
    o = s.tube(name, rings, [M.make(mat)], caps=not closed)
    s.sharp(o, 50)
    return o


def smooth_path(points, n=60, closed=False):
    """A soft line through the points (Catmull-Rom)."""
    P = np.asarray(points, float)
    m = len(P)
    out = []
    segs = m if closed else m - 1
    per = max(n // segs, 2)
    for i in range(segs):
        q = [P[(i + j) % m] if closed else P[min(max(i + j, 0), m - 1)] for j in (-1, 0, 1, 2)]
        for t in np.arange(per) / per:
            out.append(.5 * ((2 * q[1]) + (-q[0] + q[2]) * t + (2 * q[0] - 5 * q[1] + 4 * q[2] - q[3]) * t * t
                             + (-q[0] + 3 * q[1] - 3 * q[2] + q[3]) * t ** 3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


def round_outline(points, r, k=6):
    """(x, z) corners -> outline with rounded corners of radius r."""
    P = np.asarray(points, float)
    n = len(P)
    out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = (a - b), (c - b)
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        d = min(r, lu * .45, lv * .45)
        for t in np.linspace(0, 1, k + 1):
            p, q = b + u * d, b + v * d
            out.append((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q)
    return np.array(out)


def pit(o, outline, floor, top, walls, bottom):
    """Cuts a well with this outline into the body."""
    q = np.asarray(outline, float)
    k = len(q)
    ring = lambda y: np.stack([q[:, 0], np.full(k, y), q[:, 1]], 1)
    c = s.tube("pit", [ring(floor), ring(top)], [M.make(walls), M.make(bottom)], lambda i, j: 0, cap_mat=1)
    c.data.shade_flat()
    return s.cut(o, c)


def band(o, name, low, high, only="paint", into="stripe", below=None):
    """The faces of `only` between two heights get another colour; `below`: the colour under them."""
    import bmesh
    me = o.data
    for n in (into, below):
        if n and n not in [m.name for m in me.materials]:
            me.materials.append(M.make(n))
    names = [m.name for m in me.materials]
    b = bmesh.new()
    b.from_mesh(me)
    for y in (low, high):
        fs = [f for f in b.faces if names[f.material_index] in only]
        geom = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
        bmesh.ops.bisect_plane(b, geom=geom, plane_co=(0, 0, y), plane_no=(0, 0, 1), dist=1e-4)
    for f in b.faces:
        if names[f.material_index] in only:
            y = f.calc_center_median().z
            if low < y < high:
                f.material_index = names.index(into)
            elif below and y <= low:
                f.material_index = names.index(below)
    b.to_mesh(me)
    b.free()


def lay_uv(o):
    """Pictures of wood by the place: metres over what the picture shows; decks from above, sides from the side."""
    me = o.data
    names = [m.name for m in me.materials]
    maps = {i: M.TABLE[n][5]["map"] for i, n in enumerate(names) if "map" in M.TABLE[n][5]}
    lay = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for f in me.polygons:
        if f.material_index not in maps:
            continue
        _, wide, long = maps[f.material_index]
        n = f.normal
        for li, vi in zip(f.loop_indices, f.vertices):
            c = me.vertices[vi].co                                # Blender: x, -z, y
            a = c.x if abs(n.z) > .72 else (c.z if abs(n.y) < .8 else c.z)
            b = c.y if abs(n.y) < .8 else c.x
            lay.data[li].uv = (a / wide + .5, b / long)


def text(name, words, size, mat, font="Inter-SemiBoldItalic"):
    """Flat letters as a mesh, in the plane x (right), y (up), middle at 0. Inter (SIL Open Font License)."""
    c = bpy.data.curves.new(name, "FONT")
    f = glob.glob("/usr/share/fonts/**/%s.*" % font, recursive=True)
    if f:
        c.font = bpy.data.fonts.load(f[0], check_existing=True)
    c.body, c.size, c.align_x, c.align_y = words, size, "CENTER", "CENTER"
    c.resolution_u = 3
    o = bpy.data.objects.new(name, c)
    bpy.context.scene.collection.objects.link(o)
    s.active(o)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.view_layer.objects.active
    o.data.materials.clear()
    o.data.materials.append(M.make(mat))
    return o


def on_side(body, words, size, mat, z, y, side, name="letters", font="Inter-SemiBoldItalic", reach=3.0):
    """Letters laid on the side of the hull: side +1 right, -1 left."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    o = text(name, words, size, mat, font)
    b = bmesh.new()
    b.from_mesh(o.data)
    for e in range(8):
        cut = -size * 8 + e * size * 2
        bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(cut, 0, 0), plane_no=(1, 0, 0), dist=1e-5)
    bmesh.ops.triangulate(b, faces=b.faces)
    hb = bmesh.new()
    hb.from_mesh(body.data)
    tree = BVHTree.FromBMesh(hb)
    for v in b.verts:
        u, h = v.co.x, v.co.y
        gz = z - u * side                                           # read from outside
        at = Vector((side * reach, -gz, y + h))
        hit = tree.ray_cast(at, Vector((-side, 0, 0)))
        x = hit[0].x if hit[0] else side * .5
        v.co = Vector((x + side * .004, -gz, y + h))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    for f in b.faces:
        f.normal_update()
        if f.normal.x * side < 0:
            f.normal_flip()
    b.to_mesh(o.data)
    b.free()
    hb.free()
    return o


def put(o, at, rot=(0, 0, 0)):
    """Turns (degrees round the game's x, y, z) and moves the mesh itself."""
    from mathutils import Euler, Matrix, Vector
    r = [math.radians(a) for a in rot]
    o.data.transform(Euler((r[0], -r[2], r[1]), "XYZ").to_matrix().to_4x4())
    o.data.transform(Matrix.Translation(Vector(s.to_b(at))))
    return o


def cushion(name, centre, size, mat, rolls=5, axis=0, soft=.035, rot=(0, 0, 0)):
    """An upholstered piece of parallel rolls."""
    out = []
    n = rolls
    for i in range(n):
        sz = list(size)
        c = [0, 0, 0]
        sz[axis] = size[axis] / n - .002
        c[axis] = (i - (n - 1) / 2) * size[axis] / n
        out.append(s.box(name + str(i), c, sz, M.make(mat), min(soft, min(sz) * .45)))
    o = s.join(name, out)
    s.sharp(o, 60)
    return put(o, centre, rot)


def cleat(at, mat="chrome", k=1.0):
    x, y, z = at
    a = s.rod("cl", (x, y + .045 * k, z - .09 * k), (x, y + .045 * k, z + .09 * k), .011 * k, M.make(mat), 10)
    b = s.rod("cl", (x, y - .01, z - .03 * k), (x, y + .045 * k, z - .03 * k), .011 * k, M.make(mat), 10)
    c = s.rod("cl", (x, y - .01, z + .03 * k), (x, y + .045 * k, z + .03 * k), .011 * k, M.make(mat), 10)
    return s.join("cleat", [a, b, c])


def torus(name, centre, r, thick, mat, k=40, j=10):
    """Lies in x, y; put() turns it."""
    t = np.arange(k) / k * TAU
    p = [(r * math.cos(a), r * math.sin(a), 0) for a in t]
    o = ring_bar(name, np.array(p), thick, mat, j)
    return put(o, centre)


def ring_bar(name, P, r, mat, k=10):
    """A closed bar in the plane x, y."""
    n = len(P)
    t = np.arange(k) / k * TAU
    rings = []
    for i in range(n + 1):
        p = P[i % n]
        d = P[(i + 1) % n] - P[i - 1]
        d /= np.linalg.norm(d)
        side = np.cross(d, [0, 0, 1])
        rings.append(p + r * (np.cos(t)[:, None] * side + np.sin(t)[:, None] * np.array([0, 0, 1.0])))
    return s.tube(name, rings, [M.make(mat)], caps=False)


def wheel(centre, r, lean, rim="gloss", spokes="chrome", n=3):
    """The steering wheel, an object of its own whose z axis is the column."""
    parts = [torus("rim", (0, 0, 0), r, .013, rim)]
    for i in range(n):
        a = TAU * i / n - math.pi / 2
        parts.append(s.rod("sp", (0, 0, .018), (r * math.cos(a), r * math.sin(a), 0), .008, M.make(spokes), 8))
    parts.append(s.turned("hub", [(-.01, 0), (-.01, .035), (.022, .035), (.034, .02), (.036, 0)], (0, 0, 0), "z", [M.make(spokes)], k=20))
    o = s.join("wheel", parts)
    o.rotation_euler = (math.radians(lean), 0, 0)
    o.location = s.to_b(centre)
    return o


def gauge(at, r, lean, hand=-40):
    """Dial with a chrome ring, seen from behind (+z)."""
    face = s.turned("g", [(0, 0), (0, r), (-.02, r)], (0, 0, 0), "z", [M.make("gauge")], k=24)
    ring = torus("g", (0, 0, .002), r, .005, "chrome", 28, 8)
    a = math.radians(hand)
    nd = s.rod("g", (0, 0, .004), (math.sin(a) * r * .8, math.cos(a) * r * .8, .004), .0022, M.make("needle"), 6)
    ticks = []
    for i in range(9):
        b = math.radians(-120 + 30 * i)
        ticks.append(s.rod("g", (math.sin(b) * r * .76, math.cos(b) * r * .76, .003), (math.sin(b) * r * .92, math.cos(b) * r * .92, .003), .0016, M.make("needle"), 5))
    o = s.join("gauge", [face, ring, nd] + ticks)
    return put(o, at, (lean, 0, 0))


def glass(name, low, high, mat, rim=None, r=.011):
    """A pane between two lines of the same length, and a bar on its free edges."""
    L, H = np.asarray(low, float), np.asarray(high, float)
    o = s.tube(name, [L, H], [M.make(mat)], closed=False, caps=False)
    parts = [o]
    if rim:
        parts.append(sweep("r", np.concatenate([L[:1], H, L[-1:]]), r, rim, 8))
    return parts


def propeller(name, r, blades, mat):
    """An object of its own that turns round z."""
    parts = [s.turned("h", [(-.09, 0), (-.085, .018), (-.04, .032), (.05, .032), (.06, 0)], (0, 0, 0), "z", [M.make(mat)], k=18)]
    for b in range(blades):
        rings = []
        for t in np.linspace(0, 1, 9):
            rad = .025 + (r - .025) * t
            w = r * (.28 + 1.5 * t * (1 - t) ** .6) * (1 if t < .97 else .6)
            pitch = math.atan(.9 * r / max(rad * 1.6, .02))
            e = np.linspace(-.5, .5, 7)
            a = TAU * b / blades + e * w / max(rad, .05) * math.cos(pitch) + .35 * t
            z = e * w * math.sin(pitch)
            up = np.stack([rad * np.cos(a), rad * np.sin(a), z + .004 * (1 - 4 * e * e)], 1)
            lo = np.stack([rad * np.cos(a), rad * np.sin(a), z - .004 * (1 - 4 * e * e) - .0008], 1)[::-1]
            rings.append(np.concatenate([up, lo[1:-1]]))
        parts.append(s.tube("bl", rings, [M.make(mat)]))
    o = s.join(name, parts)
    return o


def flag(at, wide=.42, high=.42, mat="flag"):
    """The cloth: u 0 at the pole, v from the top; the game moves it and paints the cross."""
    nu, nv = 14, 6
    V, F, uv = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            V.append((at[0], at[1] - high * j / nv, at[2] + wide * i / nu))
    for j in range(nv):
        for i in range(nu):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            F.append([b * (nu + 1) + a for a, b in q])
            uv += [(a / nu, 1 - b / nv) for a, b in q]
    return s.mesh("flag", V, F, [M.make(mat)], uvs=uv)


def rope(path, r=.011):
    return sweep("rope", path, r, "rope", 7)


def fender(at, mat="fender"):
    x, y, z = at
    return s.turned("fender", [(-.27, 0), (-.265, .03), (-.21, .085), (.21, .085), (.265, .03), (.30, .02), (.30, 0)], (x, y, z), "y", [M.make(mat)], k=18)


def deck_line(h, points, up=0.0):
    """(x, z) -> points on the deck."""
    q = np.asarray(points, float)
    return np.stack([q[:, 0], h.deck(q[:, 0], q[:, 1]) + up, q[:, 1]], 1)


def edge(h, z0, z1, n, inn=0.0, up=0.0, side=1, drop=0.0):
    """Points along the deck's edge from z0 to z1."""
    z = np.linspace(z0, z1, n)
    w, y = h.sheer_at(z)
    return np.stack([side * np.maximum(w - inn, 0), y + up - drop, z], 1)


def finish(name, objects):
    """All parts that do not move become one object."""
    for o in objects:
        lay_uv(o)
    return s.join(name, objects)
