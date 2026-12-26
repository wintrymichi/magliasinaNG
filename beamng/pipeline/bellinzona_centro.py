"""The old town of Bellinzona under Castelgrande by hand from free photos (2026-12-26, michi's choice from the list of places:
"Castelgrande e Piazza Collegiata"): the church of the Collegiata with its steps (bellinzona_collegiata.py), the houses round
its square (bellinzona_piazza.py), the town hall on Piazza Nosetto (bellinzona_nosetto.py) and the finish of the castle's towers and
museum wing (bellinzona_castello.py). Each part writes its own shape and does nothing on a level that has it. A no-op outside
the zone of Bellinzona: the places are the ones of kind "bellinzona" in dati/luoghi_ticino.json, which case_auto leaves alone.
Photos: docs/bellinzona_foto.md.

A finishing step of build_level.py (FINISH "bellinzona_centro", after "lugano_riva").
"""
import importlib
import sys
import luoghi

PARTS = ("collegiata", "piazza", "nosetto", "castello")


def centro_step(root, report=None):
    if not luoghi.places("bellinzona"):
        print("bellinzona_centro: not in this build, nothing done", flush=True)
        return 0
    for k in PARTS:
        part = importlib.import_module(f"bellinzona_{k}")
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(centro_step(sys.argv[1]))
