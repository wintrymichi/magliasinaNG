"""build_level.py for jobs shorter than the whole build (malcantone_main_test.yml), without a change to build_level.py.

  build_in_parts.py stages        the stages, no finishing step
  build_in_parts.py rest <min>    the finishing steps the level's record does not have, no new one after <min> minutes;
                                  the last line is "steps left: <n>"
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import build_level
import finish_guard as fg

if sys.argv[1] == "stages":
    build_level.finish = lambda *a, **k: None
    sys.argv = ["build_level.py"]
    build_level.main()
else:
    end = time.time() + 60 * float(sys.argv[2])
    fg.require_order(build_level.FINISH)
    reg = fg.load(build_level.LEVEL_DIR)
    if reg is None:
        sys.exit("no record: run the stages first")
    todo = [f[0] for f in build_level.FINISH if fg.state(reg, f[0]) != "done"]
    while todo and time.time() < end:
        build_level.finish([todo.pop(0)])
    print("steps left:", len(todo), *todo, flush=True)
