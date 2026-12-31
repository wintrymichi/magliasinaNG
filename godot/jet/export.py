"""Builds the jet and writes it for the game:

    python3 godot/jet/skin.py                          # the picture, only when it changes
    python3 godot/jet/export.py [FILE.blend]           # game/air/models/jet.glb and game/air/jet_materials.gd

Needs Blender 5.3 as a Python module (`pip install bpy scipy pillow`), or `blender --background --python`.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
AIR = os.path.join(HERE, "..", "game", "air")


def table(M):
    rows = []
    for n, (r, g, b, rough, metal, x) in M.TABLE.items():
        extra = []
        if "alpha" in x:
            extra.append('"alpha": %g' % x["alpha"])
        if "glow" in x:
            extra.append('"glow": [%g, %g, %g, %g]' % x["glow"])
        extra += ['"%s": 1' % k for k in ("two", "maps") if k in x]
        rows.append('\t"%s": [%g, %g, %g, %g, %g, {%s}],' % (n, r, g, b, rough, metal, ", ".join(extra)))
    with open(os.path.join(AIR, "jet_materials.gd"), "w", newline="\n") as f:
        f.write("class_name JetMaterials\n## Written by godot/jet/export.py from materials.py: do not change it here.\n\n"
                "## name: [red, green, blue (linear), roughness, metal, more]\nconst TABLE := {\n" + "\n".join(rows) + "\n}\n")


def main():
    import bpy
    import jet
    import materials as M
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    parts = jet.build()
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts.values():
        o.select_set(True)
    os.makedirs(M.MODELS, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(M.MODELS, "jet.glb"), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False,
                              export_morph=True, export_morph_normal=True)
    table(M)
    n = 0
    for o in parts.values():
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
    print("triangles", n)
    if len(sys.argv) > 1 and sys.argv[-1].endswith(".blend"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[-1]))


if __name__ == "__main__":
    main()
