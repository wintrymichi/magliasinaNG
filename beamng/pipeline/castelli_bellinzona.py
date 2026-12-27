"""The two castles over the town of Bellinzona by hand from free photos (2026-12-27, michi's choice from the list of places: "vai falli
tutti"): Montebello (castelli_montebello.py) and Sasso Corbaro (castelli_sasso.py). Castelgrande has its own finish in
bellinzona_centro. Each castle writes its own shape and does nothing on a level that has it. A no-op outside the zone of
Bellinzona: the castles are places of kind "castle" in dati/luoghi_ticino.json, whose walls luoghi.py wrote before.
Photos: docs/castelli_bellinzona_foto.md.

A finishing step of build_level.py (FINISH "castelli_bellinzona", after "bellinzona_centro").
"""
import importlib
import sys
import luoghi

PARTS = {"montebello": "montebello", "sasso": "sasso_corbaro"}           # part: name of its place


def castelli_step(root, report=None):
    here = {p["name"] for p in luoghi.places("castle")}
    todo = [k for k, name in PARTS.items() if name in here]
    if not todo:
        print("castelli_bellinzona: not in this build, nothing done", flush=True)
    for k in todo:
        part = importlib.import_module(f"castelli_{k}")
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(castelli_step(sys.argv[1]))
