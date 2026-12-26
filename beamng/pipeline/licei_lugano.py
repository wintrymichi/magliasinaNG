"""The two cantonal high schools of Lugano by hand (2026-12-25, michi: "puoi modellare manualmente i licei di lugano?").

liceo_uno.py: Liceo 1 on viale Cattaneo (Palazzo degli Studi) with the cantonal library and the science building in the
park. liceo_due.py: Liceo 2 at Savosa. licei_kit.py: the pieces they share. Photos: docs/lugano_foto.md.

A finishing step of build_level.py (FINISH "licei_lugano", after "lugano_riva"); a no-op outside the zone of Lugano.
"""
import glob
import json
import os
import sys
import numpy as np
import shapely
import luoghi
from config import LEVEL_NAME
from lugano_lago import _replace


def footprints():
    import liceo_due
    import liceo_uno
    return {**liceo_uno.footprints(), **liceo_due.footprints()}


def clear_trees(root, gap=1.5):
    """Trees that stand in the new buildings or against their walls go."""
    area = shapely.union_all(list(footprints().values())).buffer(gap)
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "tree_*.forest4.json")):
        L = [l for l in open(f).read().splitlines() if l.strip()]
        P = np.array([json.loads(l)["pos"] for l in L]).reshape(-1, 3)
        bad = shapely.contains_xy(area, P[:, 0], P[:, 1])
        if bad.any():
            _replace(f, "\n".join(l for l, b in zip(L, bad) if not b) + "\n")
            n += int(bad.sum())
    print(f"licei_lugano: {n} trees in the schools taken away", flush=True)
    return n


def licei_step(root, report=None):
    if not luoghi.places("lugano"):
        print("licei_lugano: not in this build, nothing done", flush=True)
        return 0
    import liceo_due
    import liceo_uno
    part = lambda k: report and str(report).replace(".json", f"_{k}.json")
    liceo_uno.studi_step(root, part("studi"))
    liceo_uno.parco_step(root, part("parco"))
    liceo_due.savosa_step(root, part("savosa"))
    clear_trees(root)
    return 0


if __name__ == "__main__":
    sys.exit(licei_step(sys.argv[1]))
