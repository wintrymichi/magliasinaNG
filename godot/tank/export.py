"""Builds the tank, bakes its shade and its worn edges, and writes it for the game. Needs Blender 5.3, or `pip install bpy==5.3.0`:

    python godot/tank/export.py [--draft] [--picture=<file.png>]
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(os.path.dirname(HERE), "game", "tank", "models")
SIZE = 2048

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import parts  # noqa: E402
import tank as T  # noqa: E402

ORIGINS = {"hull": (0, 0, 0), "turret": T.RING, "gun": T.TRUNNION, "barrel": T.TRUNNION, "road": (0, 0, 0), "idler": (0, 0, 0), "sprocket": (0, 0, 0), "shoe": (0, 0, 0)}
LOOSE = ("road", "idler", "sprocket", "shoe")


def finish(o):
    """Soft edges: the bevels' normals lean on the big faces."""
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(50))
    w = o.modifiers.new("n", "WEIGHTED_NORMAL")
    w.keep_sharp = True
    w.weight = 90
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="n")


def split(o):
    """The joined mesh in its nodes, each about its own origin."""
    import bmesh
    out = {}
    for i, n in enumerate(parts.NODES):
        q = o.copy()
        q.data = o.data.copy()
        q.name = n
        bpy.context.scene.collection.objects.link(q)
        b = bmesh.new()
        b.from_mesh(q.data)
        lay = b.faces.layers.int["node"]
        bmesh.ops.delete(b, geom=[f for f in b.faces if f[lay] != i], context="FACES")
        at = parts.TO_BLENDER @ parts.Vector(ORIGINS[n])
        bmesh.ops.translate(b, vec=-at, verts=b.verts)
        b.to_mesh(q.data)
        b.free()
        q.location = at
        out[n] = q
    bpy.data.objects.remove(o)
    return out


def bake(o, size, samples):
    """R: shade in the corners, G: worn edges. Out of the same flat picture for the whole tank."""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = False
    s.render.bake.margin = 6
    im = bpy.data.images.new("bake", size, size, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    kept = list(o.data.materials)
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = .55
    ao.samples = 16
    bv = nt.nodes.new("ShaderNodeBevel")
    bv.samples = 8
    bv.inputs["Radius"].default_value = .022
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(bv.outputs[0], dot.inputs[0])
    nt.links.new(geo.outputs["True Normal"], dot.inputs[1])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(dot.outputs["Value"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 7.0
    nt.links.new(inv.outputs[0], mul.inputs[0])
    col = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(ao.outputs["AO"], col.inputs[0])
    nt.links.new(mul.outputs[0], col.inputs[1])
    nt.links.new(col.outputs[0], em.inputs[0])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = im
    nt.nodes.active = tx
    o.data.materials.clear()
    o.data.materials.append(m)
    idx = np.zeros(len(o.data.polygons), dtype=np.int32)
    old = np.zeros_like(idx)
    o.data.polygons.foreach_get("material_index", old)
    o.data.polygons.foreach_set("material_index", idx)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="EMIT")
    o.data.materials.clear()
    for k in kept:
        o.data.materials.append(k)
    o.data.polygons.foreach_set("material_index", old)
    os.makedirs(OUT, exist_ok=True)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(size, size, 4)
    from PIL import Image
    Image.fromarray((np.clip(a[::-1, :, :3], 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, "tank_wear.png"), optimize=True)


def unwrap(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0012, area_weight=0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def main():
    args = sys.argv[1:]
    draft = "--draft" in args
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = T.build().objects()
    finish(o)
    print("triangles", sum(len(p.vertices) - 2 for p in o.data.polygons), flush=True)
    if not draft:
        # the wheels stand in the middle of the hull here: out of the way while the light is measured
        unwrap(o)
        layer = o.data.attributes["node"].data
        far = {}
        for p in o.data.polygons:
            n = parts.NODES[layer[p.index].value]
            if n in LOOSE:
                for v in p.vertices:
                    far[v] = 20.0 + 5.0 * LOOSE.index(n)
        for v, d in far.items():
            o.data.vertices[v].co.x += d
        bake(o, SIZE, 24)
        for v, d in far.items():
            o.data.vertices[v].co.x -= d
    made = split(o)
    for n, q in made.items():
        print(n, sum(len(p.vertices) - 2 for p in q.data.polygons))
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for q in made.values():
        q.select_set(True)
        a = q.data.attributes.get("node")
        if a:
            q.data.attributes.remove(a)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "tank.glb"), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False)
    for a in args:
        if a.startswith("--picture="):
            import preview
            preview.picture(made, a.split("=", 1)[1])


if __name__ == "__main__":
    main()
