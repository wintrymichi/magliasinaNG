"""Builds the boats and writes them for the game:

    python3 godot/boats/wood.py                          # the pictures of wood, only when they change
    python3 godot/boats/export.py [name ...] [--blend=FOLDER]

-> game/boat/models/<name>.glb, game/boat/boat_materials.gd, game/boat/boat_lines.gd
Needs Blender 5.3 as a Python module (`pip install bpy==5.3.1 scipy pillow`).
"""
import importlib
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
GAME = os.path.join(HERE, "..", "game", "boat")
ALL = ["classica", "offshore", "pesca"]
STATIONS = 14
HEAD = "## Written by godot/boats/export.py: do not change it here.\n\n"


def table(M):
    rows = []
    for n, (r, g, b, rough, metal, x) in M.TABLE.items():
        extra = []
        if "alpha" in x:
            extra.append('"alpha": %g' % x["alpha"])
        if "glow" in x:
            extra.append('"glow": [%g, %g, %g, %g]' % x["glow"])
        if "map" in x:
            extra.append('"map": "%s"' % x["map"][0])
        extra += ['"%s": 1' % k for k in ("two", "coat", "flag") if k in x]
        rows.append('\t"%s": [%g, %g, %g, %g, %g, {%s}],' % (n, r, g, b, rough, metal, ", ".join(extra)))
    with open(os.path.join(GAME, "boat_materials.gd"), "w", newline="\n") as f:
        f.write("class_name BoatMaterials\n" + HEAD + "## name: [red, green, blue (linear), roughness, metal, more]\nconst TABLE := {\n" + "\n".join(rows) + "\n}\n")


def lines():
    """The hulls for the physics and for the hole in the water."""
    out = []
    for n in ALL:
        try:
            b = importlib.import_module(n)
        except ImportError:
            continue
        h = b.HULL
        z0, z1 = h.s(0.0)[0], h.s(1.0)[0]
        zs = np.linspace(z0 - .02, z1 + .02, STATIONS)
        L = np.array([h.line(z) for z in zs])
        v, mid = h.volume()
        row = lambda a: "[" + ", ".join("%.3f" % x for x in a) + "]"
        vec = lambda a: "Vector3(%g, %g, %g)" % tuple(a)
        out.append('\t"%s": {"z": %s,\n\t\t"keel": %s,\n\t\t"chine_x": %s,\n\t\t"chine_y": %s,\n\t\t"sheer_x": %s,\n\t\t"sheer_y": %s,\n'
                   '\t\t"mass": %.0f, "mid": %.3f, "eye": %s, "bonnet": %s, "drive": %s, "prop": %s},'
                   % (n, row(zs), row(L[:, 0]), row(L[:, 1]), row(L[:, 2]), row(L[:, 3]), row(L[:, 4]), v * 1000, mid, vec(b.EYE), vec(b.BONNET), vec(b.DRIVE), vec(b.PROP)))
        print("%s: floats with %.0f kg, middle of the water it pushes away at z %.2f" % (n, v * 1000, mid))
    with open(os.path.join(GAME, "boat_lines.gd"), "w", newline="\n") as f:
        f.write("class_name BoatLines\n" + HEAD + "## Stations from the stern to the stem; heights over the water on which the boat lies at rest. `mass`: of the water that it\n"
                "## pushes away then (kg), `mid`: where the middle of that water is.\nconst TABLE := {\n" + "\n".join(out) + "\n}\n")


def build(name, blend):
    import bpy
    import materials as M
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    parts = importlib.import_module(name).build()
    bpy.ops.object.select_all(action="DESELECT")
    for k, o in parts.items():
        o.name = o.data.name = k
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(M.MODELS, name + ".glb"), export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False)
    n = 0
    for o in parts.values():
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
    print(name, "triangles", n)
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.abspath(blend), name + ".blend"))


if __name__ == "__main__":
    import materials
    blend = next((a[8:] for a in sys.argv if a.startswith("--blend=")), None)
    os.makedirs(materials.MODELS, exist_ok=True)
    table(materials)
    lines()
    for n in [a for a in sys.argv[1:] if not a.startswith("--")] or ALL:
        build(n, blend)
