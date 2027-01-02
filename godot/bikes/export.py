"""Builds the motorbikes and the rider and writes them for the game: python export.py [gekko ...] [--pictures=folder]
Needs Blender's module (pip install bpy==5.3.1) or Blender itself: blender --background --python export.py -- gekko"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit                                 # noqa: E402

ALL = ("gekko", "grillo", "zanzara", "calabrone", "lince", "saetta", "tempesta", "rider")
VIEWS = {"left": ((-2.6, 2.9, 1.25), (0, .03, .53)), "right": ((3.0, -1.9, 1.3), (0, -.02, .53)), "back": ((-1.9, -2.9, 1.5), (0, -.1, .5)), "lamp": ((-.5, 2.1, 1.05), (0, .4, .82)), "cockpit": ((.0, -.35, 1.62), (0, .5, .9)), "side": ((-5.5, 0, .75), (0, -.02, .55))}

# As BikeSpec has them, only for the pictures here: the game paints them itself
COLOURS = {"grillo": {"paint": (.05, .30, .03), "rim": (.02, .02, .022)}, "zanzara": {"paint": (.0, .22, .25), "rim": (.65, .65, .66), "base": (.35, .01, .12)},
           "calabrone": {"paint": (.72, .24, .0), "rim": (.02, .02, .02)}, "lince": {"paint": (.10, .105, .11), "rim": (.62, .11, .0)},
           "saetta": {"paint": (.60, .61, .63), "rim": (.02, .02, .022), "base": (.01, .04, .30)}, "tempesta": {"paint": (.42, .008, .010), "rim": (.02, .02, .022)}}
KEEP = dict(kit.TABLE)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--" and not a.endswith(".py")]
    names = [a for a in args if not a.startswith("--")] or ALL
    pics = next((a.split("=")[1] for a in args if a.startswith("--pictures=")), "")
    views = next((a.split("=")[1].split(",") for a in args if a.startswith("--views=")), list(VIEWS))
    for n in names:
        kit.clear()
        kit.TABLE.update(KEEP)
        for m, c in COLOURS.get(n, {}).items():
            kit.TABLE[m] = (*c, *KEEP[m][3:])
        kit.export(importlib.import_module(n).build(), n)
        for v in views if pics else []:
            kit.picture(os.path.join(pics, "%s_%s.png" % (n, v)), *VIEWS[v])
    kit.TABLE = KEEP
    kit.table()
