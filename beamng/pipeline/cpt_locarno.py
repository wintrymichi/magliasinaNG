"""The technical school (CPT) of Locarno and its surroundings by hand (2026-12-25, michi: "puoi modellare manualmente il
cpt di locarno e dintorni?"): the school with its square and dug court (cpt_scuola), the emergency centre and the ambulance
station (cpt_pronto), the exhibition hall with the poster tower (cpt_fiera), the houses of Via alla Morettina, Via alla
Peschiera and Via Nessi with the gym (cpt_case), zone ti_m1_2. Sources and what is assumed: docs/cpt_locarno_foto.md.

A no-op outside its zone: the place is the one of kind "cpt_locarno" in dati/luoghi_ticino.json, whose polygons case_auto
leaves alone. A finishing step of build_level.py (FINISH "cpt_locarno", after "cadenazzo", before case_auto).
"""
import sys

import case_kit as ck
import luoghi

GROUND_Z = 200


def parts():
    import cpt_case
    import cpt_fiera
    import cpt_pronto
    import cpt_scuola
    return {"cpt_scuola": cpt_scuola, "cpt_pronto": cpt_pronto, "cpt_fiera": cpt_fiera, "cpt_case": cpt_case}


def footprints():
    """The outlines of the hand-made buildings in level coordinates: dati/luoghi_ticino.json holds the same."""
    from cpt_kit import level_outline
    return [level_outline(E).buffer(0.6, join_style="mitre") for m in parts().values() for E in m.BUILDINGS]


def cpt_locarno_step(root, report=None):
    if not luoghi.places("cpt_locarno"):
        print("cpt_locarno: not in this build, nothing done", flush=True)
        return 0
    for name, m in parts().items():
        ck.run_step(name, getattr(m, "SHAPES", m.BUILDINGS), m.textures, root, report and str(report).replace(".json", f"_{name}.json"), GROUND_Z, near=75.0, mats=m.materials)
    return 0


if __name__ == "__main__":
    sys.exit(cpt_locarno_step(sys.argv[1]))
