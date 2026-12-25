"""Cadenazzo by hand (2026-12-25, michi: the place of the new traffic lights "deve essere proprio riconoscibile e
perfetta"): the Cantonale from the station junction over the Centro roundabout to Al Ponte, zone ti_1_2. Buildings,
petrol stations and shops as the street photos show them (cadenazzo_ovest, _centro, _ponte, _silo), the road with its lights,
lanes, signs and trees (cadenazzo_strada). Credits: docs/cadenazzo_foto.md.

A no-op outside its zone: the place is the one of kind "cadenazzo" in dati/luoghi_ticino.json, whose polygons case_auto
leaves alone. A finishing step of build_level.py (FINISH "cadenazzo", after "stazioni_ticino", before case_auto).
"""
import json
import sys

import bng
import case_kit as ck
import luoghi
from config import LEVEL_NAME

LAMPS_FILE = "semafori_a_mano.json"       # read by traffic_lights: the lenses of the hand-made heads


def parts():
    import cadenazzo_centro
    import cadenazzo_ovest
    import cadenazzo_ponte
    import cadenazzo_silo
    return {"ovest": cadenazzo_ovest, "centro": cadenazzo_centro, "ponte": cadenazzo_ponte, "silo": cadenazzo_silo}


def footprints():
    """The outlines of the hand-made buildings (frame polygons): dati/luoghi_ticino.json holds the same."""
    from shapely.geometry import Polygon
    return [Polygon(b[1]).buffer(0.6) for m in parts().values() for b in m.BUILDINGS if b[0] not in ("Isola", "Passerella")]


def cadenazzo_step(root, report=None):
    if not luoghi.places("cadenazzo"):
        print("cadenazzo: not in this build, nothing done", flush=True)
        return 0
    lv = f"levels/{LEVEL_NAME}"
    if f"{lv}/{LAMPS_FILE}" in bng.LevelFiles(root).NameToInfo:
        print("cadenazzo: the level has it already, nothing done", flush=True)
        return 0
    import cadenazzo_kit as k
    import cadenazzo_ovest
    import cadenazzo_strada as st
    out = lambda n: report and str(report).replace(".json", f"_{n}.json")
    fp = footprints()
    st.clean(root, fp)
    st.road_shapes(root)
    z = k.ground(root)
    cadenazzo_ovest.GROUND[0] = z
    for n, m in parts().items():
        ck.run_step(f"cadenazzo_{n}", [cadenazzo_ovest.edificio(*b) for b in m.BUILDINGS], m.textures, root, out(n), 206, mats=k.materials)
    st.Strada.HEIGHT = staticmethod(z)
    ck.run_step("cadenazzo_strada", [st.Strada], st.textures, root, out("strada"), 206, near=0, mats=k.materials)
    st.plant(root, fp, z)
    st.ai_roads(root)
    lamps = [{"at": [round(float(q), 3) for q in p], "dir": [round(-n[0], 4), round(-n[1], 4)], "lamp": c, "arrow": a} for p, n, c, a in k.LAMPS]
    st.write(bng.LevelFiles(root), {f"{lv}/{LAMPS_FILE}": json.dumps({"lamps": lamps}, indent=1).encode("utf-8")})
    print(f"cadenazzo: {len(lamps)} lenses in {len(lamps) // 3} heads", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(cadenazzo_step(sys.argv[1]))
