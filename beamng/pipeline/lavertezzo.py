"""FINISH step "lavertezzo" (2026-12-26, michi: number 4 of the Ticino places by hand): the Ponte dei Salti
(lavertezzo_ponte.py), the gorge of the Verzasca with its pale rock and green pools (lavertezzo_gola.py), the church, its
tower and the stone houses of the village (lavertezzo_chiesa.py, lavertezzo_case.py). Zone ti_0_4; nothing elsewhere,
nothing on a level that has it."""
import json
import os
import sys

import bng
import case_kit as ck
import lavertezzo_kit as lk
import luoghi
import numpy as np
from config import LEVEL_NAME
from da_renato import Atlas

GROUP = lk.GROUP


def textures():
    rng = np.random.default_rng(4)
    A = Atlas(2048)
    return lk.files_of(A, rng), A


def pieces():
    from lavertezzo_ponte import PIECES
    return list(PIECES)


def lavertezzo_step(root, report=None):
    """The whole place; report: a json file for what was done."""
    if not luoghi.places("lavertezzo"):
        print("lavertezzo: not in this level, nothing done", flush=True)
        return None
    lv = f"levels/{LEVEL_NAME}"
    if os.path.isdir(os.path.join(root, lv, "art", "shapes", GROUP)):
        print("lavertezzo: the level has the place already, nothing done", flush=True)
        return None
    from cadenazzo_strada import write
    from lavertezzo_gola import gorge_in
    from lavertezzo_ponte import old_bridge
    rep = {"gorge": gorge_in(root)}
    zi = bng.LevelFiles(root)
    new, rep["old_pieces"] = lk.clean(zi, lv, old_bridge)
    write(zi, new)
    rep["triangles"] = ck.run_step(GROUP, pieces(), textures, root, None, origin_z=540.0, near=90.0, mats=lk.materials)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    lavertezzo_step(sys.argv[1])
