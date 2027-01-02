"""Pictures with Cycles on the processor:  python3 preview.py <file.blend> <out folder> [view ...]   (RES=1600x900 for bigger ones)"""
import os
import sys

import bpy

import hull                                                          # noqa: F401
VIEWS = {"hero": ((-5.6, 2.1, -6.6), (0, .35, -.3), 50), "stern": ((5.0, 2.3, 6.8), (0, .3, .5), 48), "side": ((-11, 1.0, -.2), (0, .4, -.2), 42),
         "top": ((-.01, 9.5, .3), (0, 0, -.2), 52), "inside": ((-1.9, 2.3, 2.6), (.1, .3, -.5), 58), "eye": ((-.38, 1.2, .35), (-.2, .75, -3), 78),
         "low": ((-4.5, -1.6, 5.2), (0, 0, .5), 52)}

if __name__ == "__main__":
    import importlib.util
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jet", "preview.py")
    sp = importlib.util.spec_from_file_location("jet_preview", f)
    P = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(P)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(sys.argv[1]))
    P.world((50, 215))
    bpy.data.objects["ground"].location.z = -1.2
    P.VIEWS.update(VIEWS)
    res = [int(a) for a in os.environ.get("RES", "960x540").split("x")]
    bpy.context.scene.cycles.samples = int(os.environ.get("SAMPLES", "12"))
    for v in sys.argv[3:] or ["hero"]:
        P.shoot(os.path.join(sys.argv[2], v + ".png"), v, res)
        bpy.data.objects["ground"].hide_render = v == "low"
