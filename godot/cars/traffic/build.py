"""Builds the vehicles of the traffic and writes one .glb for each kind beside this file. In Blender (5.3):

    blender --background --python godot/cars/traffic/build.py -- [hatch ...]

Nodes body_0..2 and wheel_fl_0.. (origin at the hub); the materials are only names, the game's shader has the colours.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
KINDS = ("city", "hatch", "estate", "saloon", "suv", "van", "lorry", "bus", "police_estate", "police_suv", "coach")
# only for pictures in Blender: linear colour, roughness, metal, alpha
LOOK = {"paint": (.45, .46, .47, .2, 0, 1), "glass": (.012, .016, .017, .03, 0, .45), "black": (.014, .014, .014, .6, 0, 1), "head": (.9, .92, .95, .1, 0, 1),
        "tail": (.35, .008, .01, .12, 0, 1), "blink_left": (.6, .2, .02, .2, 0, 1), "blink_right": (.6, .2, .02, .2, 0, 1), "tyre": (.012, .012, .012, .85, 0, 1),
        "rim": (.42, .43, .45, .3, .9, 1), "metal": (.5, .5, .52, .2, 1, 1), "under": (.008, .008, .008, .95, 0, 1), "plate": (.8, .8, .79, .4, 0, 1),
        "box": (.7, .71, .71, .45, 0, 1), "gap": (.004, .004, .004, .95, 0, 1), "interior": (.045, .045, .048, .8, 0, 1), "seat": (.08, .082, .09, .95, 0, 1),
        "blue": (.01, .07, .45, .08, 0, 1), "display": (.3, .12, .01, .4, 0, 1), "driver": (.45, .26, .18, .6, 0, 1)}


def material(name):
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    r, g, b, rough, metal, alpha = LOOK[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (r, g, b, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Alpha"].default_value = alpha
    if name == "paint":
        p.inputs["Coat Weight"].default_value = 1
    m.use_backface_culling = True
    return m


def one(kind, out=HERE):
    import bpy
    import carlib as c
    import light
    import preview
    v = importlib.import_module(kind).make()
    parts = light.build(v)
    preview.clear()
    made = [c.to_object(n, m, material, at=at) for n, (m, at) in parts.items()]
    count = [sum(len(o.data.polygons) for o in made if o.name.endswith("_%d" % i)) for i in range(3)]
    P = [(o.matrix_world.translation + x.co) for o in made if o.name == "body_0" for x in o.data.vertices]
    box = [round(max(p[i] for p in P) - min(p[i] for p in P), 3) for i in range(3)]
    print(kind, "triangles", count, "box with mirrors: wide, long, high", box, "wanted", v.size)
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    if out:
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, kind + ".glb"), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                                  export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False)
    return parts


if __name__ == "__main__":
    want = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
    for k in want or KINDS:
        one(k)
