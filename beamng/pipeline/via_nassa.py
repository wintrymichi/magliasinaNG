"""Lugano, Via Nassa with its arcades and the cathedral of San Lorenzo by hand from free photos (2026-12-26): the front, the
tower and the aisle of the cathedral (san_lorenzo.py), the houses from Piazza della Riforma to the little square of Via Cioccaro
(via_nassa_nord.py) and from there to the south end of the street (via_nassa_sud.py). The houses on arcades are portici.py.
Each part writes its own shape and does nothing on a level that has it. Only in the zone of Lugano.

A finishing step of build_level.py (FINISH "via_nassa", after "piazza_dante"). Photos: docs/lugano_foto.md.
"""
import sys
import luoghi


def nassa_step(root, report=None):
    if not luoghi.places("lugano"):
        print("via_nassa: not in this build, nothing done", flush=True)
        return 0
    import san_lorenzo
    import via_nassa_nord
    import via_nassa_sud
    part_ = lambda k: report and str(report).replace(".json", f"_{k}.json")
    san_lorenzo.lorenzo_step(root, part_("lorenzo"))
    via_nassa_nord.nord_step(root, part_("nord"))
    return via_nassa_sud.sud_step(root, part_("sud"))


if __name__ == "__main__":
    sys.exit(nassa_step(sys.argv[1]))
