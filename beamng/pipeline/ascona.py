"""The lake front of Ascona by hand from free photos (2026-12-26, michi's choice of the list of the coordinator): every house
of Piazza Motta from the boat harbour to the castle, the bell tower of Santi Pietro e Paolo (ascona_ovest.py, ascona_centro.py,
ascona_est.py), the quay with its planes and terraces (ascona_riva.py). Each part writes its own shape and does nothing on a
level that has it. A no-op outside the zone of Ascona (ti_m1_2): the places are the ones of kind "ascona" in
dati/luoghi_ticino.json, which case_auto leaves alone. Photos: docs/ascona_foto.md.

A finishing step of build_level.py (FINISH "ascona", after "lugano_riva").
"""
import glob
import json
import os
import sys
import numpy as np
import da_renato
import lugano_riva as lr
import luoghi
from config import LEVEL_NAME
from lugano_lago import _replace


def clear_front(root, facades):
    """The umbrellas and street objects the automatic steps put before the houses: the terraces of the photos stand there."""
    lines = [(b.F, b.outline().bounds[2]) for b in (B() for B in facades) if hasattr(b, "push_back")]
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    n = 0

    def out(P):
        bad = np.zeros(len(P), bool)
        for F, ln in lines:
            u, v = F.uv(P)
            bad |= (u > -1.0) & (u < ln + 1.0) & (v > -1.0) & (v < 9.0)
        return bad
    files = glob.glob(f"{lvl}/forest/prop_italy_*.forest4.json") + glob.glob(f"{lvl}/main/MissionGroup/props/street_life/items.level.json")
    for f in files:
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([o.get("pos") or o.get("position") or (1e7, 1e7, 0) for o in map(json.loads, L)], float).reshape(-1, 3)
        bad = out(P) if len(P) else np.zeros(0, bool)
        if bad.any():
            _replace(f, "".join(ln + "\n" for ln, b in zip(L, bad) if not b))
            n += int(bad.sum())
    print(f"ascona: {n} street objects of the automatic steps taken away before the houses", flush=True)
    return n


def no_boards(root):
    """The billboards of a finished level (swap_buildings) in the old town go; a build puts none there (cartelloni.NO_BOARDS)."""
    from cartelloni import NO_BOARDS
    lvl, n = os.path.join(root, "levels", LEVEL_NAME), 0
    rule = lambda c: np.any([(c[:, 0] > a) & (c[:, 0] < x) & (c[:, 1] > b) & (c[:, 1] < y) for a, b, x, y in NO_BOARDS["ti_m1_2"]], 0)
    for f in glob.glob(f"{lvl}/main/MissionGroup/props/cartelloni/items.level.json"):
        rows, keep = [json.loads(ln) for ln in open(f) if ln.strip()], []
        for o in rows:
            p = os.path.join(root, *o.get("shapeName", "").lstrip("/").split("/"))
            if p.endswith(".dae") and os.path.exists(p):
                s, k, _ = da_renato.rewrite_dae(open(p, encoding="utf-8").read(), np.asarray(o.get("position", [0, 0, 0]), float), rule)
                n += k
                if k and "<triangles" not in s:
                    os.remove(p)
                    continue
                if k:
                    _replace(p, s)
            keep.append(o)
        if len(keep) != len(rows):
            _replace(f, "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in keep))
    print(f"ascona: {n} triangles of billboards in the old town taken away", flush=True)


def ascona_step(root, report=None):
    if not luoghi.places("ascona"):
        print("ascona: not in this build, nothing done", flush=True)
        return 0
    if os.path.exists(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", "ascona_riva")):
        print("ascona: the level has it already, nothing done", flush=True)
        return 0
    import ascona_centro
    import ascona_est
    import ascona_ovest
    import ascona_riva
    part = lambda k: report and str(report).replace(".json", f"_{k}.json")
    ascona_ovest.ovest_step(root, part("ovest"))
    ascona_centro.centro_step(root, part("centro"))
    ascona_est.est_step(root, part("est"))
    fronts = ascona_ovest.FACADES + ascona_centro.FACADES + ascona_est.FACADES
    lr.clear_trees(root, fronts)
    clear_front(root, fronts)
    no_boards(root)
    return ascona_riva.riva_step(root, part("riva"))


if __name__ == "__main__":
    sys.exit(ascona_step(sys.argv[1]))
