"""The old centre of Mendrisio by hand from free photos (2026-12-26, number 13 of michi's list "vai tutti 5 alla volta"): the
church of Santi Cosma e Damiano on its hill with the medieval tower (mendrisio_chiesa.py), Piazza del Ponte and the Corso Bello
(mendrisio_ponte.py), Via San Damiano and Via Stella with the painted lanterns of the processions, up to the convent of San
Giovanni (mendrisio_stella.py). Each part writes its own shape and does nothing on a level that has it. A no-op outside the
zone of Mendrisio: the places are the ones of kind "mendrisio_centro" in dati/luoghi_ticino.json, which case_auto leaves alone.
Photos: docs/mendrisio_centro_foto.md.

A finishing step of build_level.py (FINISH "mendrisio_centro", after "locarno_centro").
"""
import importlib
import sys
import luoghi

PARTS = ("chiesa", "ponte", "stella")


def centro_step(root, report=None):
    if not luoghi.places("mendrisio_centro"):
        print("mendrisio_centro: not in this build, nothing done", flush=True)
        return 0
    for k in PARTS:
        part = importlib.import_module(f"mendrisio_{k}")
        getattr(part, f"{k}_step")(root, report and str(report).replace(".json", f"_{k}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(centro_step(sys.argv[1]))
