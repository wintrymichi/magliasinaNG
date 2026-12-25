"""The school of commerce of Bellinzona (Istituto cantonale di economia e commercio, the old SCC) and what stands round it,
by hand (2026-12-25, michi: "puoi modellare manualmente la scc di bellinzona e dintorni?"): zone ti_1_3, between the river
and Viale Franscini. Shapes from the laser survey, looks from free street photos (docs/icec_foto.md).

A no-op outside its zone: the place is the one of kind "icec" in dati/luoghi_ticino.json, whose polygons case_auto leaves
alone. A finishing step of build_level.py (FINISH "icec", after "cadenazzo", before case_auto).
"""
import sys

import bng
import case_kit as ck
import luoghi
from config import LEVEL_NAME


def parts():
    import icec_dintorni
    import icec_passerella
    import icec_scuola
    return {"scuola": icec_scuola, "dintorni": icec_dintorni, "passerella": icec_passerella}


def footprints():
    """The outlines of the hand-made buildings (frame polygons): dati/luoghi_ticino.json holds the same."""
    from icec_kit import geom
    return [geom(b[1]).buffer(0.6, join_style="mitre") for m in parts().values() for b in m.BUILDINGS if b[2] > 1.0]


def icec_step(root, report=None):
    if not luoghi.places("icec"):
        print("icec: not in this build, nothing done", flush=True)
        return 0
    if f"levels/{LEVEL_NAME}/art/shapes/icec_passerella/icec_passerella.dae" in bng.LevelFiles(root).NameToInfo:
        print("icec: the level has it already, nothing done", flush=True)
        return 0
    import icec_kit as k
    import icec_passerella
    import icec_scuola
    paved = icec_scuola.paved()
    icec_passerella.clean(root)
    icec_passerella.paint(root, paved)
    icec_passerella.weed(root, footprints(), paved)
    icec_passerella.limes(root, footprints())
    k.GROUND[0] = k.ground(root)
    for n, m in parts().items():
        ck.run_step(f"icec_{n}", [k.edificio(*b) for b in m.BUILDINGS], m.textures, root,
                    report and str(report).replace(".json", f"_{n}.json"), 224, near=160.0, mats=k.materials)
    return 0


if __name__ == "__main__":
    sys.exit(icec_step(sys.argv[1]))
