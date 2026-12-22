"""Roofs drawn from both sides (v3.4, michi 2026-12-19: "fixxare questi tetti che da sotto non si vedono", and
"certi anche da sopra ma da sotto si vedono").

The game draws a face from its front only, and every roof material of the level was one-sided: a roof was a sheet
seen from above alone. Wherever nothing closes a roof from below, one sees the sky through it from the street:
- the eaves: buildings_mesh.soffits closes the roof plan outside the building's ground plan, but the ground plan is the
  survey's floor, which on many houses reaches out to the eaves along their long sides. Measured on the v3.3 zip
  (highest detail, roof plan over no down-facing face and outside every ring of walls): about 2,800 eaves and
  canopies, 45,000 m2 of roof seen through from below; from under the eaves only the rim boards of roof_details
  stood against the sky, as a frame;
- the roofs facing down (a few hundred m2 in v3.3), seen from below but gone from above.
Here every roof material of the level gets doubleSided with invertBackFaceNormals, as the walls have had since v2.8
(buildings_mesh.WALL_TWO_SIDED): a roof's underside is drawn in its own covering, lit as a face turned down (dark, as
an eave is). Only the materials change, not the meshes: the step patches a built or released level in seconds, and
it is idempotent. The cost is the culling of the roofs' back faces, which mostly stand behind their own front faces.

A finishing step of build_level.py (FINISH, last: the hand-made houses write their own materials); alone:
    python build_level.py --finish roofs_two_sided
"""
import json, os, re, time
import bng
from config import LEVEL_NAME

TWO_SIDED = {"doubleSided": True, "invertBackFaceNormals": True}
# the covering of a roof: the buildings' bld_roof_*, the hand-made houses' mp_<site>_roof / _tiles / _tile, the
# canopies of the fuel stations and shelters; a box standing on a roof (mp_roofbox) is closed and stays one-sided
ROOF = re.compile(r"(^bld_roof_|roof|_tiles?$)")
NOT_ROOF = re.compile(r"roofbox")


def is_roof(name):
    return bool(ROOF.search(name)) and not NOT_ROOF.search(name)


def roofs_two_sided_step(root, report=None):
    t0 = time.time()
    files = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}/art/shapes/"
    rep = {"files": 0, "materials": {}, "already": 0}
    for name in files.namelist():
        if not (name.startswith(lv) and name.endswith(".materials.json")):
            continue
        mats = json.loads(files.read(name))
        changed = False
        for k, m in mats.items():
            if not isinstance(m, dict) or not is_roof(k):
                continue
            if all(m.get(f) == v for f, v in TWO_SIDED.items()):
                rep["already"] += 1
                continue
            m.update(TWO_SIDED)
            rep["materials"][k] = name[len(lv):]
            changed = True
        if changed:
            p = files.path(name)
            tmp = p + ".tmp"
            with open(tmp, "w") as f:
                json.dump(mats, f, indent=1)
            os.replace(tmp, p)                  # a new file: a hard-linked copy of the level keeps the old one
            rep["files"] += 1
    rep["seconds"] = round(time.time() - t0, 1)
    print("roofs_two_sided: %d roof materials two-sided in %d files, %d already" % (len(rep["materials"]), rep["files"],
                                                                                    rep["already"]), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    import sys
    roofs_two_sided_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
