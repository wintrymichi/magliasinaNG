"""The airport of Lugano at Agno by hand (2026-12-27, michi's list, number 1): the runway 01/19 with its paint, the taxiways, the
apron with its stands and the helicopter pads (aeroporto_pista.py), the terminal with the control tower, the hangars, the masts, the
lights, the signs and the fence (aeroporto_case.py), the planes and the cars that stand there (aeroporto_aerei.py). The survey is in
dati/aeroporto.json and .npz (aeroporto_dati.py). Credits: docs/aeroporto_foto.md. The names on the signs are parodies.

Where: Ticino zone ti_0_0 and the level of the Malcantone, whose terrain holds the airfield too (nothing stood on it there).
A finishing step of build_level.py (FINISH "aeroporto", after "melide", before case_auto). It moves the terrain under the asphalt, so a
level that has it is known by its record aeroporto.json and left alone. No roads and no AI are touched.
"""
import glob
import json
import os
import sys

import numpy as np
import shapely
from shapely.geometry import Polygon

import bng
import case_kit as ck
import zone_steps
from config import LEVEL_NAME

GROUP = "aeroporto"
DONE = "aeroporto.json"
DEEP, EDGE = 0.14, 0.04          # the terrain under the slab: well inside it, and round its edge
RING, FADE = 1.5, 5.0            # m: the edge band on both sides of the outline, and where the ground is itself again
MAX = 0.8                        # m: ground further than this from the slab is not a lawn beside it (reported)
SURFACES, MARKINGS = "roads/surfaces", "roads/markings"
WIDE = ("roads/fences", "roads/guardrails", "walls", "props/shopfronts", "props/photo_details", "props/street_life", "props/osm",
        "props/delineators", "props/country_poles", "props/cartelloni")


def footprints():
    """What the hand-made pieces cover, level coordinates: dati/luoghi_ticino.json holds the same."""
    import aeroporto_case as ac
    return ac.footprints()


def ground(root, lv, slab):
    """The terrain to the slab: under it, flush along its edge (no step for a wheel), asphalt under it for who looks from far,
    mown grass beside it. Returns the counts."""
    from stazione_ponte_tresa import Terrain
    from stazioni_sotto import _replace
    zi = bng.LevelFiles(root)
    ter = Terrain(zi, lv)
    x0, y0, x1, y1 = slab.full.buffer(FADE + 2).bounds
    r, c, X, Y, H = ter.window((x0, y0, x1, y1))
    near = shapely.intersects_xy(slab.full.buffer(FADE + 1), X, Y)
    x, y, h = X[near], Y[near], H[near]
    p = shapely.points(x, y)
    inside = shapely.contains_xy(slab.full, x, y)
    s = shapely.distance(slab.full.boundary, p) * np.where(inside, 1, -1)          # over 0: under the slab
    z = slab.z(x, y)
    want = np.where(s > RING, z - DEEP, z - EDGE)
    k = np.clip((-s - RING) / (FADE - RING), 0, 1)
    want = want * (1 - k) + h * k
    odd = np.abs(want - h) > MAX
    new = np.where(odd & ~inside, h, want)
    q = np.clip(np.round((new - ter.z0) / ter.maxh * 65535), 0, 65535).astype("<u2")
    Q, L = ter.q[r, c], ter.lay[r, c]
    Q[near] = q
    lay = L[near]
    if "Asphalt" in ter.names:
        lay = np.where(s > 0.2, ter.names.index("Asphalt"), lay)
    if "GrassVerge" in ter.names:
        lay = np.where((s <= 0.2) & (s > -1.6), ter.names.index("GrassVerge"), lay)
    L[near] = lay
    ter.q[r, c], ter.lay[r, c] = Q, L
    _replace(zi.path(ter.name), bytes(ter.data))
    d = np.abs(new - h)[s > -FADE]
    return {"terrain_vertices": int((d > 0.005).sum()), "terrain_most": round(float(d.max()), 2), "terrain_left": int((odd & ~inside).sum())}


def pista(root, lv, slab):
    """The slab and its paint as shapes of the roads, their materials and pictures."""
    import io

    import aeroporto_pista as ap
    from cadenazzo_strada import write
    zi = bng.LevelFiles(root)
    rel = f"art/shapes/{GROUP}_pista"
    new, rows, n = {}, {SURFACES: [], MARKINGS: []}, {}
    parts = {}
    for kind, k, mat, V, N, U, C in ap.pezzi(slab):
        parts.setdefault((kind, int(k)), []).append((mat, V, N, U, C))
    tmp = os.path.join(root, f".{GROUP}_{os.getpid()}")
    for (kind, k), L in sorted(parts.items()):
        mb = bng.MeshBuilder()
        for mat, V, N, U, C in L:
            mb.add(mat, V.reshape(-1, 3), uvs=U.reshape(-1, 2), normals=N.reshape(-1, 3), colors=C.reshape(-1, 4))
        o = np.floor(ap.W((k + 0.5) * ap.CHUNK, 0.0))
        o = np.array([o[0], o[1], 275.0])
        name = f"{GROUP}_{'pista' if kind == 'slab' else 'segni'}_{k:02d}"
        mb.write_dae(tmp, name=name, origin=o, detail=2, orient=False)
        new[f"{lv}/{rel}/{name}.dae"] = open(tmp, "rb").read()
        n[kind] = n.get(kind, 0) + mb.triangle_count()
        g = SURFACES if kind == "slab" else MARKINGS
        t = bng.tsstatic(f"/{lv}/{rel}/{name}.dae", o, collision=kind == "slab", decal=kind == "slab")
        t["__parent"] = g.split("/")[1]
        rows[g].append(t)
    os.remove(tmp)
    url = f"/levels/{LEVEL_NAME}/{rel}/t_{GROUP}_"
    bng.write_materials(tmp, ap.materiali(url))
    new[f"{lv}/{rel}/{GROUP}_pista.materials.json"] = open(tmp, "rb").read()
    os.remove(tmp)
    for k, im in ap.immagini(np.random.default_rng(119)).items():
        b = io.BytesIO()
        im.save(b, "PNG")
        kind = "data" if k.endswith("_o") else "color"
        new[f"{lv}/{rel}/t_{GROUP}_{k}.{kind}.png"] = b.getvalue()
    for g, L in rows.items():
        f = f"{lv}/main/MissionGroup/{g}/items.level.json"
        old = zi.read(f).decode("utf-8").splitlines() if f in zi.NameToInfo else []
        new[f] = ("\n".join([l for l in old if l.strip()] + [json.dumps(o, separators=(",", ":")) for o in L]) + "\n").encode("utf-8")
    write(zi, new)
    return n


def forest(root, slab):
    """The plants of the level off the asphalt and out of the houses."""
    from stazioni_sotto import _replace
    area = shapely.union_all([slab.full.buffer(1.0)] + [f.buffer(1.2) for f in footprints()])
    x0, y0, x1, y1 = area.bounds
    shapely.prepare(area)
    gone = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        L = [l for l in open(f, encoding="utf-8").read().splitlines() if l.strip()]
        if not L:
            continue
        P = np.array([json.loads(l)["pos"][:2] for l in L])
        k = (P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1)
        k[k] = shapely.contains_xy(area, P[k, 0], P[k, 1])
        if k.any():
            _replace(f, "".join(l + "\n" for l, q in zip(L, k) if not q).encode("utf-8"))
            gone += int(k.sum())
    return gone


def height(root, lv, slab):
    """height(x, y): the slab's top where it is, the terrain elsewhere."""
    from breno import Ground
    g = Ground(root, lv)

    def h(x, y):
        return float(slab.z(x, y)) if shapely.contains_xy(slab.poly, x, y) else g(float(x), float(y))
    return h


def aeroporto_step(root, report=None):
    if not any(zone_steps.here(*b, r=zone_steps.NEAR) for b in zone_steps.PLACES[GROUP]):
        print("aeroporto: not in this build, nothing done", flush=True)
        return 0
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    if f"{lv}/{DONE}" in zi.NameToInfo:
        print("aeroporto: the level has it already, nothing done", flush=True)
        return 0
    import aeroporto_aerei as aa
    import aeroporto_case as ac
    import aeroporto_pista as ap
    import stazioni_sotto as ss
    from cadenazzo_strada import write
    from lugano_sud_kit import FRAME
    from lugano_sud_kit import materials as mats
    slab = ap.Slab()
    out = lambda n: report and str(report).replace(".json", f"_{n}.json")
    st = ground(root, lv, slab)
    print(f"aeroporto: terrain {st}", flush=True)
    st["old"] = ss.clear(root, lv, FRAME, [ss.Deck(slab.full, slab.z)] + [ss.Deck(p, lambda u, v: np.full(np.shape(u), 275.6)) for p in houses(slab)], "aeroporto", terrain=False).get("cut")
    st["triangles"] = pista(root, lv, slab)
    print(f"aeroporto: asphalt and paint {st['triangles']}", flush=True)
    ac.GROUND[0] = height(root, lv, slab)
    ck.run_step(GROUP, ac.pezzi(slab.poly), ac.textures, root, out("case"), 275, near=800.0, mats=mats, wide=WIDE)
    ck.run_step(GROUP + "_aerei", [ac.pezzo("Aerei", shapely.Point(2990, 1310).buffer(0.05), aa.tutto)], aa.textures, root, out("aerei"), 275, near=0, mats=mats)
    st["plants_gone"] = forest(root, slab)
    print(f"aeroporto: {st['plants_gone']} plants out of the way", flush=True)
    write(bng.LevelFiles(root), {f"{lv}/{DONE}": json.dumps(st).encode("utf-8")})
    if report:
        json.dump(st, open(report, "w"), indent=1)
    return 0


def houses(slab):
    """The houses' own ground, beside the slab: no old yard paint or wall comes through their floors."""
    return [q for f in footprints() for q in shapely.get_parts(Polygon(f.exterior).difference(slab.full.buffer(0.02))) if q.geom_type == "Polygon" and q.area > 5]


if __name__ == "__main__":
    sys.exit(aeroporto_step(sys.argv[1]))
