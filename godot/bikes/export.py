"""Builds the motorbikes and the rider and writes them for the game: python export.py [gekko ...] [--pictures=folder]
Needs Blender's module (pip install bpy==5.3.1) or Blender itself: blender --background --python export.py -- gekko"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit                                 # noqa: E402

ALL = ("gekko", "rider")
VIEWS = {"left": ((-2.6, 2.9, 1.25), (0, .03, .53)), "right": ((3.0, -1.9, 1.3), (0, -.02, .53)), "back": ((-1.9, -2.9, 1.5), (0, -.1, .5)), "lamp": ((-.5, 2.1, 1.05), (0, .4, .82)), "cockpit": ((.0, -.35, 1.62), (0, .5, .9)), "side": ((-5.5, 0, .75), (0, -.02, .55))}

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--" and not a.endswith(".py")]
    names = [a for a in args if not a.startswith("--")] or ALL
    pics = next((a.split("=")[1] for a in args if a.startswith("--pictures=")), "")
    views = next((a.split("=")[1].split(",") for a in args if a.startswith("--views=")), list(VIEWS))
    for n in names:
        kit.clear()
        kit.export(importlib.import_module(n).build(), n)
        for v in views if pics else []:
            kit.picture(os.path.join(pics, "%s_%s.png" % (n, v)), *VIEWS[v])
    kit.table()
