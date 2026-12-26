"""The lake front of Morcote and the church over the village by hand from free photos (2026-12-26, number 10 of michi's list): the
arcaded houses along the road (morcote_ovest.py, morcote_centro.py, morcote_est.py), the quay with its umbrella pines, landing stage and
lake terraces (morcote_riva.py), Santa Maria del Sasso with its bell tower and the chapel of Sant'Antonio (morcote_sasso.py). Each part
writes its own shape and does nothing on a level that has it. A no-op outside the zone of Morcote (ti_0_m1): the places are the ones of
kind "morcote" in dati/luoghi_ticino.json, which case_auto leaves alone. Photos: docs/morcote_foto.md.

A finishing step of build_level.py (FINISH "morcote", after "locarno_centro").
"""
import importlib
import sys
import lugano_riva as lr
import luoghi

FRONTS, PARTS = ("ovest", "centro", "est"), ("ovest", "centro", "est", "riva", "sasso")


def morcote_step(root, report=None):
    if not luoghi.places("morcote"):
        print("morcote: not in this build, nothing done", flush=True)
        return 0
    import bellinzona_kit as bk
    if bk.has(root, "morcote_riva"):
        print("morcote: the level has it already, nothing done", flush=True)
        return 0
    facades = []
    for k in PARTS:
        part = importlib.import_module(f"morcote_{k}")
        if k == "riva":
            lr.clear_trees(root, facades)
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
        facades += getattr(part, "FACADES", ())
    return 0


if __name__ == "__main__":
    sys.exit(morcote_step(sys.argv[1]))
