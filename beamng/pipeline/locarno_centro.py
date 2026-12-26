"""The centre of Locarno by hand from free photos (2026-12-26, number 1 of michi's list: "Piazza Grande e Castello Visconteo"):
the castle (locarno_castello.py), the arcades of the north side of Piazza Grande (locarno_nord.py), its west side (locarno_ovest.py), the
post, the bank and the paving of river cobbles (locarno_sud.py). Each part writes its own shape and does nothing on a level that has it. A
no-op outside the zone of Locarno: the places are the ones of kind "locarno" in dati/luoghi_ticino.json, which case_auto leaves
alone. Photos: docs/locarno_foto.md.

A finishing step of build_level.py (FINISH "locarno_centro", after "bellinzona_centro").
"""
import importlib
import sys
import luoghi

PARTS = ("castello", "ovest", "nord", "sud")


def centro_step(root, report=None):
    if not luoghi.places("locarno"):
        print("locarno_centro: not in this build, nothing done", flush=True)
        return 0
    for k in PARTS:
        part = importlib.import_module(f"locarno_{k}")
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(centro_step(sys.argv[1]))
