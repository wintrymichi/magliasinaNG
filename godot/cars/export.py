"""Builds the cars and writes them for the game. In Blender (5.3), with its MCP or in the background:

    blender --background --python godot/cars/export.py -- [compatta sportiva rally fuoristrada]

Writes car/models/<car>.glb, the two normal maps of each and car/car_materials.gd.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(os.path.dirname(HERE), "game", "car")
CARS = ("compatta", "sportiva", "rally", "fuoristrada")


def one(car, h=.0165, blend=None):
    import bpy
    from mathutils import Matrix
    import carlib as c
    import kit
    import materials
    import preview
    mod = importlib.import_module(car)
    out = os.path.join(GAME, "models") + os.sep
    os.makedirs(out, exist_ok=True)
    kit.SIZE = 2048
    preview.clear()
    p = mod.build(h, out)
    made = []

    def put(name, mesh, at, parent=None):
        o = c.to_object(name, mesh, materials.make, at=at)
        if parent:
            q = bpy.data.objects[parent]
            o.parent = q
            o.location = [a - b for a, b in zip(o.location, q.location)]
        made.append(o)
        return o
    parts = p["parts"]
    for n in sorted(parts, key=lambda n: n.startswith("window_")):
        m, at = parts[n]
        door = "door_" + n[7:] if n.startswith("window_") else None
        put(n, m, at, door if door in parts else None)
    sw, at, tilt = p["steering"]
    o = put("steering_wheel", sw, (0, 0, 0))
    o.location = (at[0], -at[2], at[1])
    import math
    o.rotation_euler = (math.radians(-tilt), 0, 0)        # about x: the same in both systems of axes
    put("wheel", p["wheel"], (0, 0, 0))
    put("caliper", p["calipers"], (0, 0, 0))
    for k in p.get("links", ()):                           # what the suspension moves; where it hangs goes along as extras
        o = put("link_" + k["name"], k["mesh"], (0, 0, 0))
        o.location = (k["at"][0], -k["at"][2], k["at"][1])
        b = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]              # ours to Blender's axes
        M = Matrix(b) @ Matrix(k["M"].tolist()) @ Matrix(b).transposed()
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = M.to_quaternion()
        for n, v in k["data"].items():
            o[n] = v
    n = sum(len(o.data.polygons) for o in made)
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out + car + ".glb", export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False,
                              export_extras="links" in p)
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(blend, car + ".blend"), copy=True, check_existing=False)
    print(car, "triangles", n, "whole car", n + 3 * len(bpy.data.objects["wheel"].data.polygons) + 3 * len(bpy.data.objects["caliper"].data.polygons))
    return p


def table():
    """The materials as the game reads them."""
    import bake
    import materials
    rows = []
    for n, (r, g, b, rough, metal, x) in materials.TABLE.items():
        extra = []
        if "alpha" in x:
            extra.append('"alpha": %g' % x["alpha"])
        if "glow" in x:
            extra.append('"glow": [%g, %g, %g, %g]' % x["glow"])
        if "two" in x:
            extra.append('"two": 1')
        rows.append('\t"%s": [%g, %g, %g, %g, %g, {%s}],' % (n, r, g, b, rough, metal, ", ".join(extra)))
    with open(os.path.join(GAME, "car_materials.gd"), "w", newline="\n") as f:
        f.write("class_name CarMaterials\n## Written by godot/cars/export.py from materials.py: do not change it here.\n"
                "\nconst NORMAL_SCALE := %g\n" % bake.DEPTH + "## name: [red, green, blue (linear), roughness, metal, more]\nconst TABLE := {\n" + "\n".join(rows) + "\n}\n")


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    want = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
    for car in want or CARS:
        one(car)
    table()
