"""FINISH step "brissago" (2026-12-27, michi: "vai falli tutti", number 11 of the second list): the Brissago islands by hand. The larger
one: Villa Emden with its terraces, the boathouse and the landing stage (brissago_villa.py), the park (brissago_parco.py); the
smaller one: Sant'Apollinare and the custodian's house (brissago_isolino.py). Zone ti_m1_2; nothing elsewhere, nothing on a level
that has them.

First the ground: the terrain goes under the new floors, old paths, walls and plants on them go (stazioni_sotto.clear), the old landing
stage and the wells drawn from the map go, the asphalt between the lawns becomes gravel. Then the shapes, then the fan palms.

On a finished zone: python swap_buildings.py ROOT --steps brissago
"""
import json
import os
import shutil
import sys

import brissago_isolino as iso
import brissago_kit as bk
import brissago_parco as parco
import brissago_villa as villa
import case_kit as ck
import luoghi
import palms
import salvatore_kit as sv
import shapely
import stazioni_sotto as ss
from bellinzona_kit import take_ground
from breno import Frame
from config import LEVEL_NAME
from mogno import furniture
from san_salvatore import area_of
from shapely.affinity import translate
from shapely.geometry import Polygon, box

O = (-10590.0, 15500.0)
F = Frame(O, (O[0] + 1.0, O[1]))
ISLAND = box(-10745.0, 15285.0, -10525.0, 15560.0)
# group: (its classes, its pictures, the height of its origin, how far it looks for old pieces)
GROUPS = {
    "brissago_villa": ((*villa.VILLA, *villa.PORTO), (bk.ville,), 200.0, 75.0),
    "brissago_parco": (parco.PARCO, (bk.ville,), 196.0, 75.0),
    "brissago_isolino": (iso.ISOLINO, (bk.isolino,), 198.0, 60.0),
}


def laid(c, geom):
    """A shape of the frame of the class c in level coordinates."""
    f = c.F
    return shapely.affinity.affine_transform(geom, [f.T[0], f.N[0], f.T[1], f.N[1], *f.O])


def floors():
    """[(area in level coordinates, height)] of the new floors."""
    v, p = villa, parco
    house = shapely.unary_union([Polygon(v.HOUSE), *(Polygon(q) for q in v.Villa.MORE)]).buffer(0.05)
    return [(laid(v.Villa, house), v.Z0 - 0.35), (laid(v.Terrazza, Polygon(v.Terrazza.AREA)), v.Z0), (laid(v.Ruota, Polygon(v.Ruota.AREA)), v.Ruota.Z),
            (laid(v.Vela, Polygon(v.Vela.AREA)), 196.75), (laid(v.Moli, Polygon(v.Moli.BANCHINA)), v.QUAY), (laid(v.Darsena, Polygon(v.DARSENA)), 197.5),
            (laid(p.Bagno, Polygon(p.BATH).difference(p.POOL)), p.ZL), (laid(p.Bagno, p.POOL.buffer(0.02)), p.ZL - 1.85),
            (laid(p.Lungolago, p.Lungolago.PAVED), p.Lungolago.Z), (laid(p.Bastione, Polygon(p.BAST)), p.Bastione.Z - 0.02)]


def shallows():
    """[area] of the lake before the new walls, where the old ground came out of the water."""
    p, b = parco, shapely.Polygon(parco.BAST)
    quay = shapely.LineString(p.Lungolago.LINE)
    m1, m2 = (shapely.LineString(q).buffer(4.5) for q in (villa.Moli.MOLO1, villa.Moli.MOLO2))
    tip = laid(p.Bastione, b.buffer(9.0).difference(b.buffer(0.02))).intersection(box(-10760.0, 15270.0, -10690.0, 15306.0))
    return [laid(p.Lungolago, quay.buffer(-5.0, single_sided=True).difference(quay.buffer(0.35))), tip,
            laid(villa.Moli, m1.union(m2).difference(Polygon(villa.Moli.BANCHINA).buffer(0.1)).difference(Polygon(villa.DARSENA).buffer(0.1)))]


def decks():
    out = []
    for g, z in floors():
        d = ss.Deck(translate(g, -O[0], -O[1]), z)
        d.hi, d.lo, d.carve, d.close = 6.0, 9.0, 5.0, False               # whatever the level has over or under a new floor goes
        out.append(d)
    for g in shallows():
        d = ss.Deck(translate(g, -O[0], -O[1]), bk.LAKE - 0.35)
        d.hi, d.lo, d.carve, d.close = 4.5, 3.0, 6.0, False
        out.append(d)
    return out


def plant(root):
    """The fan palms; how many."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    for p in palms.MODELS:                                                # palms adds to the file: give it one of its own
        f = os.path.join(lvl, "forest", os.path.basename(p).replace(".dae", ".forest4.json"))
        if os.path.exists(f):
            shutil.copyfile(f, f + ".tmp")
            os.replace(f + ".tmp", f)
    g = ck.Ground(root, f"levels/{LEVEL_NAME}")
    return palms._place(lvl, [(x, y, float(g(x, y)), h) for x, y, h in parco.PALMS], 1885)


def brissago_step(root, report=None):
    if not luoghi.places("brissago"):
        print("brissago: not in this level, nothing done", flush=True)
        return None
    shapes = os.path.join(root, "levels", LEVEL_NAME, "art", "shapes")
    todo = {k: v for k, v in GROUPS.items() if not os.path.isdir(os.path.join(shapes, k))}
    if not todo:
        print("brissago: the level has the islands already, nothing done", flush=True)
        return None
    if len(todo) < len(GROUPS):                                           # the ground is worked once, for the three of them
        print(f"brissago: some shapes are there, only {sorted(todo)} made again", flush=True)
    else:
        rep = {}
        new = shapely.unary_union([g for g, _ in floors()])
        built = shapely.unary_union([area_of(c(), 0.3) for spec in GROUPS.values() for c in spec[0]] + [new.buffer(0.9)])
        rep["plants_out"] = sv.gg.clear_plants(root, built)
        rep["furniture_out"] = furniture(root, new)
        wet = shapely.unary_union(shallows())
        near = lambda area: lambda C, mat: shapely.contains_xy(area, C[:, 0], C[:, 1])
        stage = shapely.LineString([(-10651.0, 15470.5), (-10678.0, 15480.5)]).buffer(3.5)
        breakwater = shapely.LineString([(-10526.0, 15772.0), (-10505.0, 15787.0)]).buffer(2.5)
        rep["walls_out"] = sv.gg.clear_walls(root, shapely.unary_union([new.buffer(1.6), wet, stage]))
        water = shapely.unary_union([stage, breakwater, wet])
        rep["piers_out"] = sv.take_out(root, "props/lake", water, near(water))
        rims = shapely.unary_union([new.buffer(1.6), wet, stage])
        rep["rims_out"] = sv.take_out(root, "roads", rims, lambda C, mat: shapely.contains_xy(rims, C[:, 0], C[:, 1]) & (mat is None or mat.startswith(("mp_road_wall", "mp_bridge_parapet"))))
        rep["wells_out"] = sv.take_out(root, "props/osm", new.buffer(1.0), near(new.buffer(1.0)))
        # what is left of the old paths: over the water and round the bastion nothing, between the lawns gravel
        old = shapely.unary_union([stage, wet, laid(parco.Bastione, shapely.Polygon(parco.BAST)).buffer(1.8)])
        take_ground(root, old, (*parco.Ghiaia.TAKES, "mp_path_gravel", "mp_path_sett", "mp_path_cobble"))
        parco.Ghiaia.parts = take_ground(root, ISLAND.difference(new.buffer(0.3)), parco.Ghiaia.TAKES)
        rep["ground"] = ss.clear(root, f"levels/{LEVEL_NAME}", F, decks(), "brissago")
    rep = rep if len(todo) == len(GROUPS) else {}
    for name, (parts, fill, z, reach) in todo.items():
        rep[name] = ck.run_step(name, parts, bk.textures(*fill), root, None, origin_z=z, near=reach, mats=bk.materials)
    if len(todo) == len(GROUPS):
        rep["palms"] = plant(root)
    print(f"brissago: {rep}", flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


if __name__ == "__main__":
    brissago_step(sys.argv[1])
