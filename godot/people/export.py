"""Writes the figures for the game: python3 export.py [name ...] -> ../game/people/models/<name>.glb, one mesh with one surface each.

What the shader (person.gdshader) reads at a point: COLOR its colour and, as alpha, how open to the sky it is; UV the place before any
movement (x, z), for the weave of the cloth; UV2 (y, the cloth's number + 0.9 x how far the wind moves it). Of an eye UV and UV2.x say where on the ball.
"""
import os, sys
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import cast, figure as G, preview

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../game/people/models")
SHAPES = ["open", "smile", "sad", "blink", "brow_up"]


def join(parts):
    p, n, f, b, w, c, kind, wind, uv, y = [[] for _ in range(10)]
    shapes = {s: [] for s in SHAPES}
    at = 0
    for a in parts:
        p.append(a.p); n.append(a.n); f.append(a.f + at); b.append(a.bones[0]); w.append(a.bones[1])
        col = np.tile(np.array(a.color, float), (len(a.p), 1)) if a.kind == 8 else preview.color_of(a)
        c.append(col)
        kind.append(np.full(len(a.p), a.kind)); wind.append(np.clip(a.wind, 0, 1))
        e = a.extra if a.kind == 8 else np.stack([a.p[:, 0], a.p[:, 2], a.p[:, 1]], 1)
        uv.append(e[:, :2]); y.append(e[:, 2])
        for s in SHAPES:
            shapes[s].append(a.shapes.get(s, a.p))
        at += len(a.p)
    cat = lambda q: np.concatenate(q)
    return cat(p), cat(n), cat(f), cat(b), cat(w), cat(c), cat(kind), cat(wind), cat(uv), cat(y), {s: cat(q) for s, q in shapes.items()}


TRUNK = ("hips", "spine", "chest", "shoulder_r", "shoulder_l", "arm_r", "arm_l")


def covered(p, n, f, b, w, wind, parts):
    """Without what lies under another piece for good: cloth under cloth would come through when the figure bends, and nobody sees it. Two rings of triangles
    stay along every edge, and nothing goes under a piece that the wind lifts. Returns which points to keep and the triangles."""
    part = np.concatenate([np.full(len(a.p), i) for i, a in enumerate(parts)])
    bone = b[np.arange(len(b)), w.argmax(1)]
    group = np.array([0 if k in TRUNK else 1 + i for i, k in enumerate(G.NAMES)])[bone]
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    tree = BVHTree.FromPolygons(p.tolist(), f.tolist())
    hid = np.zeros(len(p), bool)
    body = np.array([k not in ("head", "neck") and not k.startswith(("hand", "fingers", "foot", "toe")) for k in G.NAMES])[bone] & (p[:, 2] < 1.43)
    for i in np.nonzero(body)[0]:
        o, d = Vector(p[i] + n[i] * 0.0004), Vector(n[i])
        gone, first = 0.0004, True
        for _ in range(6):
            at, _n, j, h = tree.ray_cast(o, d, 0.036 - gone)
            if at is None:
                break
            gone += h + 1e-5
            k = f[j, 0]
            if part[k] != part[i] and group[k] == group[i] and wind[f[j]].max() < 0.7:
                leaves = fn[j] @ n[i] > 0
                if leaves or first and gone < 0.012:
                    hid[i] = True
                    break
            first = False
            o = at + d * 1e-5
    for _ in range(2):
        open_ = ~hid[f].all(1)
        near = np.zeros(len(p), bool)
        near[f[open_].ravel()] = True
        hid &= ~near
    f = f[~hid[f].any(1)]
    keep = np.zeros(len(p), bool)
    keep[f.ravel()] = True
    return keep, (np.cumsum(keep) - 1)[f]


def openness(p, n, f, rays=20, far=0.35):
    """1: nothing near, 0: shut in."""
    tree = BVHTree.FromPolygons(p.tolist(), f.tolist())
    k = np.arange(rays) + 0.5
    z = np.sqrt(1 - k / rays)
    a = k * 2.39996
    d = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1)
    out = np.ones(len(p))
    for i in range(len(p)):
        m = n[i]
        t = np.cross(m, [0, 0, 1] if abs(m[2]) < 0.9 else [1, 0, 0]); t /= np.linalg.norm(t) + 1e-9
        u = np.cross(m, t)
        dirs = d @ np.stack([t, u, m])
        o = Vector(p[i] + m * 0.004)
        hit = 0.0
        for v in dirs:
            h = tree.ray_cast(o, Vector(v), far)[3]
            if h is not None:
                hit += 1 - (h / far) ** 0.5 * 0.9
        out[i] = 1 - hit / rays
    return out


def write(name):
    preview.reset()
    parts = cast.make(name)
    p, n, f, b, w, c, kind, wind, uv, y, shapes = join(parts)
    ao = openness(p, n, f)
    keep, f = covered(p, n, f, b, w, wind, parts)
    p, n, b, w, c, kind, wind, uv, y, ao = [q[keep] for q in (p, n, b, w, c, kind, wind, uv, y, ao)]
    shapes = {k: q[keep] for k, q in shapes.items()}
    me = bpy.data.meshes.new(name)
    me.from_pydata(p.tolist(), [], f.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    # as sRGB numbers, the shader makes them linear: eight bits are too few for dark linear colours
    me.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate([c, ao[:, None]], 1).astype(np.float32).ravel())
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    u0 = me.uv_layers.new(name="UVMap")
    u0.data.foreach_set("uv", np.stack([uv[:, 0], 1 - uv[:, 1]], 1)[li].astype(np.float32).ravel())
    u1 = me.uv_layers.new(name="UV2")
    u1.data.foreach_set("uv", np.stack([y, 1 - (kind + 0.9 * wind)], 1)[li].astype(np.float32).ravel())
    me.normals_split_custom_set_from_vertices(n.tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    arm = bpy.data.objects.new("rig", bpy.data.armatures.new("rig"))
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for k, (par, at) in G.BONES.items():
        e = arm.data.edit_bones.new(k)
        e.head = at
        e.tail = np.array(at) + [0, 0.05, 0]            # all alike: then a bone's axes are the model's, and poses are plain turns
        e.roll = 0
        if par:
            e.parent = arm.data.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = [ob.vertex_groups.new(name=k) for k in G.NAMES]
    for j, g in enumerate(groups):
        ww = (w * (b == j)).sum(1)
        for i in np.nonzero(ww > 0.004)[0]:
            g.add([int(i)], float(ww[i]), "REPLACE")
    ob.parent = arm
    ob.modifiers.new("rig", "ARMATURE").object = arm
    ob.shape_key_add(name="Basis")
    for s in SHAPES:
        ob.shape_key_add(name=s).data.foreach_set("co", shapes[s].astype(np.float32).ravel())
    os.makedirs(OUT, exist_ok=True)
    m = bpy.data.materials.new("person")
    me.materials.append(m)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", export_yup=True, export_animations=False, export_skins=True, export_morph=True,
                              export_morph_normal=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True, export_tangents=False)
    print(name, len(p), "points", len(f), "triangles", os.path.getsize(os.path.join(OUT, name + ".glb")) // 1024, "KB")


if __name__ == "__main__":
    for q in sys.argv[1:] or cast.TALL:
        write(q)
