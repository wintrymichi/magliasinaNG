"""Gandria, the old village on the lake east of Lugano, by hand from free photos (2026-12-26, number 11 of michi's list): the houses that
stand in the water (gandria_ovest.py, gandria_est.py), San Vigilio and the houses behind (gandria_alto.py), the quay with its landing
stage, boats and terraces (gandria_riva.py). Each part writes its own shape and does nothing on a level that has it. A no-op outside the
zone of Gandria (ti_1_0): the places are the ones of kind "gandria" in dati/luoghi_ticino.json, which case_auto leaves alone.
Photos: docs/gandria_foto.md.

A finishing step of build_level.py (FINISH "gandria", after "morcote").
"""
import importlib
import sys
import lugano_riva as lr
import luoghi

FRONTS, PARTS = ("ovest", "est", "alto"), ("ovest", "est", "alto", "riva")


def gandria_step(root, report=None):
    if not luoghi.places("gandria"):
        print("gandria: not in this build, nothing done", flush=True)
        return 0
    import bellinzona_kit as bk
    if bk.has(root, "gandria_riva"):
        print("gandria: the level has it already, nothing done", flush=True)
        return 0
    facades = []
    for k in PARTS:
        part = importlib.import_module(f"gandria_{k}")
        if k == "riva":
            lr.clear_trees(root, facades)
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
        facades += getattr(part, "FACADES", ())
    return 0


if __name__ == "__main__":
    sys.exit(gandria_step(sys.argv[1]))
