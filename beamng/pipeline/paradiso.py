"""The centre of Paradiso by hand (2026-12-27, michi: "falli tutti", number 5 of the second list), FINISH step "paradiso":
the buildings of the lake front (paradiso_palazzi.py), the lake side and the railway station (paradiso_riva.py), pictures in
paradiso_figure.py. Zone ti_1_0; nothing on a level that has it. The crossing of the step "rampe_lugano" stays as it is.

On a finished zone: python swap_buildings.py ROOT --steps paradiso        (before "citta", which dresses the other houses)
"""
import json
import os
import shutil
import sys

import bng
import case_kit as ck
import lugano_lago as lago
import luoghi
import palms
import paradiso_figure as figure
import paradiso_palazzi as palazzi
import paradiso_riva as riva
import salvatore_kit as sv
import shapely
from config import LEVEL_NAME
from san_salvatore import area_of, textures

# group: (its classes, its pictures, the larger textures it needs, the height of its origin, how far it looks for old pieces)
GROUPS = {
    "paradiso_vetro": (palazzi.VETRO, (figure.vetro,), ("cemento", "sasso"), 273.0, 70.0),
    "paradiso_fila": (palazzi.FILA, (figure.fila,), ("cemento", "sasso"), 273.0, 70.0),
    "paradiso_eden": (palazzi.EDEN, (figure.eden,), ("cemento", "sasso"), 273.0, 80.0),
    "paradiso_nuovo": (palazzi.NUOVO, (figure.nuovo,), ("cemento", "sasso"), 273.0, 70.0),
    "paradiso_riva": (riva.RIVA, (figure.riva,), ("doghe", "cemento", "sasso"), 271.0, 45.0),
    "paradiso_stazione": (riva.STAZIONE, (figure.stazione,), ("doghe", "cemento", "sasso"), 303.0, 0.0),
}


def materials_of(keep):
    base = sv.materials_of(keep)

    def materials(group, rel):
        white = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_white.png"
        return base(group, rel) + [bng.material(f"mp_{group}_calce", color_map=white, roughness=0.6, vert_color=True, double_sided=True, ground_type="WOOD")]
    return materials


# the fan palms of the photos: on the strip between the lanes, in the park by the water (level x, y, height)
PALMS = [(6018.0, 197.0, 6.5), (6021.0, 193.2, 8.5), (6024.0, 190.0, 7.5), (6026.2, 188.2, 9.0), (6029.0, 184.2, 7.0), (6032.0, 181.6, 8.5), (6035.8, 176.6, 6.0), (6038.6, 174.8, 7.5),
         (6052.0, 162.6, 8.0), (6056.0, 158.2, 7.0), (6060.2, 154.2, 8.5), (6065.6, 149.2, 7.0), (6083.4, 133.4, 6.5), (6087.0, 130.6, 7.5),
         (6033.0, 216.5, 6.0), (6036.0, 218.6, 5.0), (6039.2, 202.4, 6.5), (6037.8, 199.4, 7.5), (6057.8, 191.0, 6.0), (6060.8, 191.6, 7.0), (6081.0, 173.4, 6.0), (6083.4, 171.8, 6.5), (6086.4, 165.6, 7.5)]


def plant(root):
    """The palms that stand on no lane of the level; how many."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    for p in palms.MODELS:                                        # palms adds to the file: give it one of its own
        f = os.path.join(lvl, "forest", os.path.basename(p).replace(".dae", ".forest4.json"))
        if os.path.exists(f):
            shutil.copyfile(f, f + ".tmp")
            os.replace(f + ".tmp", f)
    zone = shapely.MultiPoint([p[:2] for p in PALMS]).buffer(60)
    lanes = [r for r in lago.carriageways(root) if r.intersects(zone)]
    g = ck.Ground(root, f"levels/{LEVEL_NAME}")
    spots = []
    for x, y, h in PALMS:
        near = [(x + i * 0.4, y + j * 0.4) for i in range(-4, 5) for j in range(-4, 5)]     # the strip of the level is not where the photo has it
        free = [p for p in near if not any(r.contains(shapely.Point(p)) for r in lanes)]
        if free:
            p = min(free, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
            spots.append((*p, g(*p), h))
    return palms._place(lvl, spots, 1974)


def paradiso_step(root, report=None):
    if not luoghi.places("paradiso"):
        print("paradiso: not in this level, nothing done", flush=True)
        return None
    shapes = os.path.join(root, "levels", LEVEL_NAME, "art", "shapes")
    todo = {k: v for k, v in GROUPS.items() if not os.path.isdir(os.path.join(shapes, k))}
    if not todo:
        print("paradiso: the level has the place already, nothing done", flush=True)
        return None
    rep = {}
    clear = [area_of(c(), 0.5) for spec in todo.values() for c in spec[0]]
    if "paradiso_stazione" in todo:
        clear.append(platforms().buffer(0.4))
        rep["walls_out"] = sv.gg.clear_walls(root, platforms())
    rep["plants_out"] = sv.gg.clear_plants(root, shapely.unary_union(clear))
    for name, (parts, fill, keep, z, near) in todo.items():
        rep[name] = ck.run_step(name, parts, textures(keep, 1974, *fill), root, None, origin_z=z, near=near, mats=materials_of(keep))
    rep["palms"] = plant(root)
    print(f"paradiso: {rep}", flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1, default=str)
    return rep


def platforms():
    """The area of the two platforms in level coordinates."""
    out = []
    for c in (riva.Nord, riva.Sud):
        P, n, _ = riva.edge(c.NORTH, *c.X)
        o = (c.F.O[0], c.F.O[1])
        ring = [*(P + n * c.NEAR), *(P + n * (c.NEAR + c.WIDE))[::-1]]
        out.append(shapely.Polygon([(p[0] + o[0], p[1] + o[1]) for p in ring]))
    return shapely.unary_union(out)


if __name__ == "__main__":
    paradiso_step(sys.argv[1])
