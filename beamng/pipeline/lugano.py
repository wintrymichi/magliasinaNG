"""Lugano by hand from free photos (2026-12-23): the square of the town hall and the Riva Albertolli (lugano_riforma.py),
the LAC (lugano_lac.py) and the lake promenade with its trees (lugano_lago.py). Each part writes its own shape and does
nothing on a level that has it. A no-op outside the zone of Lugano (the Malcantone, the other zones of Ticino): the places
are the ones of kind "lugano" in dati/luoghi_ticino.json, which case_auto leaves alone.

A finishing step of build_level.py (FINISH "lugano", after "luoghi").
"""
import sys
import luoghi


def lugano_step(root, report=None):
    if not luoghi.places("lugano"):
        print("lugano: not in this build, nothing done", flush=True)
        return 0
    import lugano_lac
    import lugano_lago
    import lugano_riforma
    part = lambda k: report and str(report).replace(".json", f"_{k}.json")
    lugano_riforma.riforma_step(root, part("riforma"))
    lugano_lac.lac_step(root, part("lac"))
    return lugano_lago.lago_step(root, part("lago"))


if __name__ == "__main__":
    sys.exit(lugano_step(sys.argv[1]))
