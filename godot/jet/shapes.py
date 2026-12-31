"""Lofts and cutting for the jet. Everything is given in the game's axes (x right, y up, -z forward, metres) and handed to
Blender in its own (x, -z, y), so that the exported glTF has the game's again."""
import math

import bpy
import numpy as np
from scipy.interpolate import PchipInterpolator


def to_b(p):
    p = np.asarray(p, float)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)


def curve(table):
    """[(at, a, b, ...)] -> function giving all the values at any place, without overshoot."""
    t = np.array(table, float)
    f = PchipInterpolator(t[:, 0], t[:, 1:], axis=0)
    return lambda z: f(np.clip(z, t[0, 0], t[-1, 0]))


def mesh(name, verts, faces, mats, face_mats=None, uvs=None, smooth=True):
    """uvs: one (u, v) for each corner, in the order of the faces."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in to_b(verts)], [], [tuple(int(i) for i in f) for f in faces])
    for m in mats:
        me.materials.append(m)
    if face_mats is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_mats, np.int32))
    if uvs is not None:
        lay = me.uv_layers.new(name="UVMap")
        lay.data.foreach_set("uv", np.asarray(uvs, np.float32).ravel())
    if smooth:
        me.shade_smooth()
    me.validate()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def tube(name, rings, mats, face_mat=None, uv=None, closed=True, caps=True, cap_mat=0):
    """Rings of points (n, k, 3) joined to a surface; the normals point outwards for rings that turn the way `ring` does.
    face_mat(i, j) -> index of the material; uv(i, j) -> (u, v) of a grid point, j may be k for the seam."""
    R = np.asarray(rings, float)
    n, k, _ = R.shape
    faces, fm, uvs = [], [], []
    ks = k if closed else k - 1
    for i in range(n - 1):
        for j in range(ks):
            q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            faces.append([a * k + b % k for a, b in q])
            fm.append(face_mat(i, j) if face_mat else 0)
            uvs += [uv(a, b) if uv else (0.0, 0.0) for a, b in q]
    if caps:
        for i, order in ((0, range(k - 1, -1, -1)), (n - 1, range(k))):
            faces.append([i * k + b for b in order])
            fm.append(cap_mat)
            uvs += [uv(i, b) if uv else (0.0, 0.0) for b in order]
    o = mesh(name, R.reshape(-1, 3), faces, mats, fm, uvs)
    outward(o)
    return o


def outward(o):
    """All normals to the outside of a closed body."""
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    if b.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(b, faces=b.faces)
    b.to_mesh(o.data)
    b.free()


def ring(w, top, mid, bottom, p, k, x0=0.0, z=0.0):
    """A rounded section round (x0, mid): p = 2 an ellipse, more is squarer. Point 0 is the bottom, k/2 the top; +x first."""
    a = -np.pi / 2 + np.arange(k) / k * 2 * np.pi
    c, s = np.cos(a), np.sin(a)
    x = np.sign(c) * np.abs(c) ** (2 / p) * w
    y = np.sign(s) * np.abs(s) ** (2 / p)
    y = mid + np.where(y > 0, y * (top - mid), y * (mid - bottom))
    return np.stack([x0 + x, y, np.full(k, z)], 1)


def prism(name, outline, low, high, axis, mat):
    """A straight body over an outline of (a, b) points: axis 'y' (outline in x, z), 'x' (in y, z) or 'z' (in x, y)."""
    o = np.asarray(outline, float)
    k = len(o)

    def at(h):
        h = np.full(k, h)
        return {"y": np.stack([o[:, 0], h, o[:, 1]], 1), "x": np.stack([h, o[:, 0], o[:, 1]], 1), "z": np.stack([o[:, 0], o[:, 1], h], 1)}[axis]
    ob = tube(name, [at(low), at(high)], [mat])
    ob.data.shade_flat()
    return ob


def box(name, centre, size, mat, bevel=0.0):
    c, s = np.array(centre, float), np.array(size, float) / 2
    ob = prism(name, [(c[0] - s[0], c[2] - s[2]), (c[0] + s[0], c[2] - s[2]), (c[0] + s[0], c[2] + s[2]), (c[0] - s[0], c[2] + s[2])],
               c[1] - s[1], c[1] + s[1], "y", mat)
    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width = bevel
        m.segments = 3
        apply(ob)
        sharp(ob, 40)
    return ob


def rod(name, a, b, r, mat, k=20, r2=None):
    """A round bar from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 0, 1] if abs(d[2]) < .9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    t = np.arange(k) / k * 2 * np.pi
    circle = np.cos(t)[:, None] * u + np.sin(t)[:, None] * v
    o = tube(name, [a + circle * r, b + circle * (r if r2 is None else r2)], [mat])
    sharp(o, 40)
    return o


def turned(name, profile, centre, axis, mats, face_mat=None, k=48, uv=None):
    """A body turned on a lathe: profile [(along, radius)], closed on itself when its ends are on the axis or meet."""
    c = np.array(centre, float)
    t = np.arange(k) / k * 2 * np.pi
    d, u, v = {"x": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "z": ((0, 0, 1), (1, 0, 0), (0, 1, 0)), "y": ((0, 1, 0), (0, 0, 1), (1, 0, 0))}[axis]
    d, u, v = np.array(d, float), np.array(u, float), np.array(v, float)
    rings = [c + d * a + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v) for a, r in profile]
    o = tube(name, rings, mats, face_mat, uv, caps=profile[0] != profile[-1])
    sharp(o, 35)
    return o


# ---------------------------------------------------------------- cutting
def active(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def apply(o):
    active(o)
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def cut(o, cutter, how="DIFFERENCE", keep=False):
    m = o.modifiers.new("cut", "BOOLEAN")
    m.object = cutter
    m.operation = how
    m.solver = "EXACT"
    m.material_mode = "TRANSFER"
    apply(o)
    if not keep:
        bpy.data.objects.remove(cutter, do_unlink=True)
    return o


def copy(o, name):
    n = o.copy()
    n.data = o.data.copy()
    n.name = name
    bpy.context.scene.collection.objects.link(n)
    return n


def sharp(o, degrees):
    """Smooth, but for the edges that bend more than this."""
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(degrees))


def join(name, objects):
    active(objects[0])
    for o in objects:
        o.select_set(True)
    bpy.ops.object.join()
    objects[0].name = name
    objects[0].data.name = name
    return objects[0]


def keep_faces(o, test):
    """Only the faces for which test(centre in the game's axes, normal, material's name) is true."""
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    names = [m.name for m in o.data.materials]
    bad = []
    for f in b.faces:
        c, n = f.calc_center_median(), f.normal
        if not test((c.x, c.z, -c.y), (n.x, n.z, -n.y), names[f.material_index]):
            bad.append(f)
    bmesh.ops.delete(b, geom=bad, context="FACES")
    b.to_mesh(o.data)
    b.free()


def pivot(o, at):
    """Moves the object's origin to `at`; the shape stays where it is."""
    from mathutils import Matrix, Vector
    v = Vector(to_b(at)) - o.location
    o.data.transform(Matrix.Translation(-v))
    o.location += v
    return o


def mirrored(o, name):
    """The same on the other side (x -> -x); the texture's place stays."""
    import bmesh
    n = copy(o, name)
    b = bmesh.new()
    b.from_mesh(n.data)
    for v in b.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(b, faces=b.faces)
    b.to_mesh(n.data)
    b.free()
    n.location.x = -o.location.x
    return n
