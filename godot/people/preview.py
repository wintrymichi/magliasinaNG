"""Pictures of parts or whole figures with Cycles: python3 preview.py <name of cast|head> <out.png> [view]"""
import sys, math
import numpy as np
import bpy


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_blender(part, shape=None, amount=1.0):
    me = bpy.data.meshes.new(part.name)
    p = part.p
    for s in (shape or {}):
        if s in part.shapes:
            p = p + (part.shapes[s] - part.p) * shape[s]
    me.from_pydata(p.tolist(), [], part.f.tolist())
    c = color_of(part)
    a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4), np.ones((len(c), 1))], 1).astype(np.float32).ravel())
    for q in me.polygons:
        q.use_smooth = True
    me.normals_split_custom_set_from_vertices(part.n.tolist())
    ob = bpy.data.objects.new(part.name, me)
    m = bpy.data.materials.new(part.name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    v = m.node_tree.nodes.new("ShaderNodeVertexColor")
    v.layer_name = "Color"
    m.node_tree.links.new(v.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = {8: 0.1, 5: 0.35, 16: 0.08, 11: 0.3, 0: 0.5, 7: 0.3}.get(part.kind, 0.8)
    if part.kind == 0:
        b.inputs["Subsurface Weight"].default_value = 0.12
        b.inputs["Subsurface Radius"].default_value = (0.02, 0.008, 0.004)
    ob.data.materials.append(m)
    bpy.context.collection.objects.link(ob)
    return ob


def color_of(part):
    c = part.color(part.p) if callable(part.color) else np.tile(np.array(part.color, float), (len(part.p), 1))
    if part.kind == 8:
        z = part.extra[:, 2]
        iris = np.array(part.color)
        c = np.where(z[:, None] > 0.965, 0.02, np.where(z[:, None] > 0.83, iris, 0.93))
    return np.clip(c, 0, 1)


def stage(at, dist, yaw=25, pitch=4, lens=70, size=(700, 800), samples=24):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.78, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 3.0; sun.data.angle = 0.1
    sun.rotation_euler = (math.radians(-48), math.radians(28), 0)
    sun.data.color = (1, 0.93, 0.82)
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.lens = lens
    y, p = math.radians(yaw), math.radians(pitch)
    d = np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])
    cam.location = np.array(at) + d * dist
    from mathutils import Vector
    cam.rotation_euler = Vector(-d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(cam); sc.camera = cam


def shoot(out):
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    import time
    t0 = time.time()
    reset()
    which, out = sys.argv[1:3]
    yaw = float(sys.argv[3]) if len(sys.argv) > 3 else 25
    if which == "head":
        import face as F
        skin = (0.87, 0.66, 0.54)
        sets = [(dict(skin=skin), lambda: F.hair_quiff((0.20, 0.13, 0.09)) + [F.brows((0.16, 0.10, 0.07))], {}),
                (dict(skin=(0.84, 0.60, 0.50), old=1.0, nose=1.35, hook=0.5, cheeks=1.2, ears=1.2, double=1, eye=(0.2, 0.35, 0.5)), lambda: F.hair_bald((0.8, 0.8, 0.78)) + [F.brows((0.75, 0.74, 0.72), 1.5, 0.5, 1), F.moustache((0.82, 0.81, 0.78), 1.25)], {}),
                (dict(skin=(0.90, 0.70, 0.60), jaw=0.82, chin=0.85, nose=0.8, lips=1.25, brow=0.6, lip_color=(0.72, 0.25, 0.28)), lambda: F.hair_long((0.36, 0.20, 0.10)) + [F.brows((0.28, 0.16, 0.09), 0.7, 1.4)], {"open": 1})]
        for i, (kw, more, sh) in enumerate(sets):
            parts, _ = F.head(**kw)
            for part in parts + more():
                ob = to_blender(part, sh)
                ob.location.x = (i - 1) * 0.27
        print("made", time.time() - t0)
        stage((0, 0.02, 1.63), 2.3, yaw, 3, 85, (1200, 560), 20)
    else:
        import cast
        names = which.split(",")
        for i, n in enumerate(names):
            parts = cast.make(n)
            print(n, sum(len(a.p) for a in parts), "points", sum(len(a.f) for a in parts), "triangles", round(time.time() - t0, 1))
            for part in parts:
                ob = to_blender(part)
                ob.location.x = (i - (len(names) - 1) / 2) * 0.95
        bpy.ops.mesh.primitive_plane_add(size=30)
        stage((0, 0, 0.88), 6.2 + 1.2 * len(names), yaw, 6, 75, (300 + 330 * len(names), 860), 20)
    shoot(out)
    print("done", time.time() - t0)
