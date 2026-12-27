"""The centre of Chiasso by hand from free photos (2026-12-26, michi's choice from the list of places: "Chiasso: la dogana e
Corso San Gottardo"): the road crossing with its canopy and the Italian side (chiasso_dogana.py), the Corso (chiasso_corso.py),
Piazza Indipendenza (chiasso_piazza.py), San Vitale and the town hall (chiasso_nord.py), the wall of the dome at the motorway
(chiasso_cupola.py). The railway station is a step of its own (stazioni_ticino). Each part writes its own shape and does nothing on a level that has it. A no-op outside the zone of
Chiasso: the places are the ones of kind "chiasso" in dati/luoghi_ticino.json, which case_auto leaves alone.
Photos: docs/chiasso_foto.md.

A finishing step of build_level.py (FINISH "chiasso", after "bellinzona_centro").
"""
import importlib
import sys
import luoghi

PARTS = ("dogana", "corso", "piazza", "nord", "cupola")


def chiasso_step(root, report=None, parts=PARTS):
    if not luoghi.places("chiasso"):
        print("chiasso: not in this build, nothing done", flush=True)
        return 0
    for k in parts:
        part = importlib.import_module(f"chiasso_{k}")
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(chiasso_step(sys.argv[1]))
