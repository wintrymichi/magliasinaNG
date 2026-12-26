"""The Cinestar cinema of Lugano by hand (2026-12-25, michi: "Bella anche il cinestar di Lugano."), zone ti_1_0, Via Ciani: the
old power station that is a cinema since 1999 (cinestar_palazzo), its glass entrance, wall and car park, the ticket gates
of the ice rink and the house beside them (cinestar_intorno). Outlines from OpenStreetMap, heights from the survey of
swisstopo, facades read off photos (docs/cinestar_foto.md).

A no-op outside its zone: the place is the one of kind "cinestar" in dati/luoghi_ticino.json, whose polygons case_auto leaves
alone. A finishing step of build_level.py (FINISH "cinestar", after "trevano", before case_auto).
"""
import sys

import bng
import case_kit as ck
import luoghi
from config import LEVEL_NAME


def parts():
    import cinestar_intorno
    import cinestar_palazzo
    return {"palazzo": cinestar_palazzo, "intorno": cinestar_intorno}


def footprints():
    """The outlines of the hand-made buildings in level coordinates: dati/luoghi_ticino.json holds the same."""
    import trevano_kit
    return [trevano_kit.level_plan(b).buffer(0.6, join_style="mitre") for m in parts().values() for b in m.BUILDINGS]


def cinestar_step(root, report=None):
    if not luoghi.places("cinestar"):
        print("cinestar: not in this build, nothing done", flush=True)
        return 0
    if any(f"levels/{LEVEL_NAME}/art/shapes/cinestar_palazzo/cinestar_palazzo.{e}" in bng.LevelFiles(root).NameToInfo for e in ("dae", "cdae")):
        print("cinestar: the level has it already, nothing done", flush=True)
        return 0
    import cadenazzo_kit
    import shapely
    import trevano
    import trevano_kit
    z = cadenazzo_kit.ground(root, trevano_kit.ORIGIN, (200, -270, 320, -90))
    trevano_kit.GROUND[0] = lambda x, y: z(x - trevano_kit.ORIGIN[0], y - trevano_kit.ORIGIN[1])
    trevano.clear_forest(root, footprints(), shapely.Polygon(), "cinestar")
    for n, m in parts().items():
        ck.run_step(f"cinestar_{n}", m.BUILDINGS + m.GROUND_PARTS, m.textures, root, report and str(report).replace(".json", f"_{n}.json"), 299, mats=trevano_kit.materials)
    return 0


if __name__ == "__main__":
    sys.exit(cinestar_step(sys.argv[1]))
