"""The Madonna del Sasso over Locarno and its funicular by hand from free photos (2026-12-26, number 2 of michi's list: "la Madonna del
Sasso con la funicolare, con i dintorni"): the sanctuary, terrace and convent (sasso_chiesa.py), the funicular's stations, stops and cars
(sasso_funicolare.py), the chapels round it (sasso_cappelle.py). Each part writes its own shape and does nothing on a level that has it. A no-op outside the zone of
Locarno: the places are the ones of kind "madonna_sasso" in dati/luoghi_ticino.json, which case_auto leaves alone. Photos:
docs/madonna_sasso_foto.md.

A finishing step of build_level.py (FINISH "madonna_sasso", after "locarno_centro").
"""
import importlib
import json
import sys
import numpy as np
import shapely
import bellinzona_kit as bk
import bng
import da_renato as dr
import facade_relief as fr
import luoghi
import sasso_cappelle
import sasso_chiesa
import sasso_funicolare

PARTS = (("sasso_chiesa", "santuario_step"), ("sasso_funicolare", "funicolare_step"), ("sasso_cappelle", "cappelle_step"))
DECK = "mp_rail_deck"


def old_pieces(root, only=None):
    """What the level drew by itself in the way: the footpath's tunnel through the terrace (it has its own walk inside its wall)
    and the concrete deck of the track where the stone viaduct stands."""
    tunnel = shapely.Polygon(sasso_chiesa.C.W(*np.array(sasso_chiesa.TUNNEL).T, 0)[:, :2])
    deck = sasso_funicolare.deck_area()
    rules = {"tunnels": (tunnel, lambda C, mat: shapely.contains_xy(tunnel, C[:, 0], C[:, 1]) & (C[:, 2] > 335.0)),
             "railway": (deck, lambda C, mat: shapely.contains_xy(deck, C[:, 0], C[:, 1]) & (mat is None or mat == DECK))}
    st = sasso_funicolare.station_area()
    rules["walls"] = (st, lambda C, mat: shapely.contains_xy(st, C[:, 0], C[:, 1]))
    posts = sasso_funicolare.canopy_posts()
    rules["buildings"] = (st, lambda C, mat: (shapely.contains_xy(st, C[:, 0], C[:, 1]) & str(mat).startswith("mp_post_")) |
                          (shapely.contains_xy(posts, C[:, 0], C[:, 1]) & (C[:, 2] > 202.0) & (C[:, 2] < 205.5)))
    zi, new = bng.LevelFiles(root), {}
    for group, (area, rule) in rules.items():
        if only and group not in only:
            continue
        n = 0
        for f in zi.namelist():
            if not f.endswith("items.level.json") or f"/MissionGroup/{group}/" not in f:
                continue
            for ln in zi.read(f).decode("utf-8").splitlines():
                o = json.loads(ln) if ln.strip() else {}
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo:
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), float)
                if area.distance(shapely.Point(pos[:2])) > 800.0:
                    continue
                text = zi.read(sn).decode("utf-8")
                W = fr.parse_near(text)[0] + pos
                if not shapely.contains_xy(area, W[:, 0], W[:, 1]).any():
                    continue
                text, k, _ = dr.rewrite_dae(text, pos, rule, by_mat=True)
                if k:
                    new[sn], n = text.encode("utf-8"), n + k
        print(f"madonna_sasso: {n} triangles of the level's own {group} taken out", flush=True)
    bk._rewrite(zi, new)


def passage_step(root, report=None):
    """In a full build the tunnels come after the buildings: the footpath's tunnel through the terrace goes once more, then."""
    if luoghi.places("madonna_sasso"):
        old_pieces(root, ("tunnels",))
    return 0


def madonna_step(root, report=None):
    if not luoghi.places("madonna_sasso"):
        print("madonna_sasso: not in this build, nothing done", flush=True)
        return 0
    if not bk.has(root, "sasso_santuario"):
        old_pieces(root)
        bk.clear_plants(root, [*sasso_chiesa.cleared(), *sasso_funicolare.cleared(), *sasso_cappelle.cleared()])
    for mod, fn in PARTS:
        getattr(importlib.import_module(mod), fn)(root, report and str(report).replace(".json", f"_{mod}.json"))
    return 0


if __name__ == "__main__":
    sys.exit(madonna_step(sys.argv[1]))
