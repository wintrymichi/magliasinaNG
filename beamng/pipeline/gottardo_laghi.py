"""The mountain lakes of the Gotthard Pass with water in them (2026-12-26). water.build covers only the largest lake of a zone (here the
Lago di Lucendro): the small lakes of the pass were flat ground of the layer Mud, dark lawns you could drive across.

A lake here is a patch of that layer whose ground is flat (swissALTI3D measures the water's surface). Each gets
- WaterBlocks at its level, with the settings of the zone's own lake, on ONE lattice of CELL m for all of them (region.unify_water lays
  blocks again whose edges do not fit one 25 m lattice). Where ground lower than the water lies inside a cell and outside the lake (its
  outlet), the ground comes up to a sill just over the water within SILL m of the shore, else the cell is cut into quarters;
- a bed: the ground goes down from the shore, 1:4 at first, at most DEEP m;
- no grass and no bushes in the water.
"""
import glob
import json
import os
import numpy as np
from scipy import ndimage as ndi
import bng
import stazione_ponte_tresa as spt
from config import LEVEL_NAME
from lugano_lago import _replace
from stazioni_sotto import _replace as put_bytes

LAYER = "Mud"
MIN_AREA = 250.0         # m2
FLAT = 0.25              # m: the ground of a lake within this of its level
CELL = 25.0              # m: water.GRID, region.WATER_GRID
FINE = 4                 # quarters of a quarter: the smallest block is CELL / FINE
DEEP, SILL = 3.5, 6.0    # m
OVER = 0.06              # m of the sill over the water
ISLET = 20.0             # m2: smaller ones are noise of the measure
WET = 0.02               # m: ground this far under the level gets wet
NAME = "LagoGottardo"


def bodies(ter, box):
    """[(mask, level)] of the flat patches of LAYER in the box, on the window of ter; the window too."""
    r, c, X, Y, H = ter.window(box)
    m = ter.lay[r, c] == ter.names.index(LAYER)
    lab, n = ndi.label(m)
    out = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        k = lab[sl] == i
        if k.sum() * ter.sq ** 2 < MIN_AREA or sl[0].start == 0 or sl[1].start == 0 or sl[0].stop == m.shape[0] or sl[1].stop == m.shape[1]:
            continue
        h = H[sl][k]
        z = float(np.median(h))
        if (np.abs(h - z) < FLAT).mean() < 0.7:
            continue                                         # a slope or a stream, not a lake
        w = np.zeros(m.shape, bool)
        w[sl] = k & (H[sl] < z + FLAT)
        w = ndi.binary_fill_holes(ndi.binary_opening(w, iterations=1))
        dry, k = ndi.label(w & (H >= z + FLAT))              # an islet stays; a lone high vertex goes under water with the rest
        size = ndi.sum_labels(dry > 0, dry, np.arange(k + 1)) * ter.sq ** 2
        w &= (dry == 0) | ((size[dry] < ISLET) & (H < z + 1.0))
        out.append((w, round(z, 3)))
    return out, (r, c, X, Y, H)


def cut(x0, y0, size, X, Y, low, wet, least):
    """The squares that hold the wet vertices of the square (x0, y0, size) and no low one: itself, or its quarters."""
    k = (X > x0 - 1.5) & (X < x0 + size + 1.5) & (Y > y0 - 1.5) & (Y < y0 + size + 1.5)
    if not (k & wet).any():
        return []
    if not (k & low).any():
        return [(x0, y0, size)]
    if size / 2 < least:
        return []
    h = size / 2
    return [q for a in (0, h) for b in (0, h) for q in cut(x0 + a, y0 + b, h, X, Y, low, wet, least)]


def blocks(w, z, X, Y, H):
    """Rectangles (x0, y0, x1, y1) of water over the lake w at the level z, on the lattice of multiples of CELL. H: the ground
    after the sill."""
    from water import _greedy
    ys, xs = np.nonzero(w)
    i0, i1 = int(np.floor(X[0, xs.min()] / CELL)), int(np.floor(X[0, xs.max()] / CELL)) + 1
    j0, j1 = int(np.floor(Y[ys.min(), 0] / CELL)), int(np.floor(Y[ys.max(), 0] / CELL)) + 1
    low = ~w & (H < z - WET)
    whole, small = np.zeros((j1 - j0, i1 - i0), bool), []
    free = whole.copy()                                      # squares where the water may lie, seen or under higher ground
    for j in range(j0, j1):
        for i in range(i0, i1):
            k = (X > i * CELL - 1.5) & (X < (i + 1) * CELL + 1.5) & (Y > j * CELL - 1.5) & (Y < (j + 1) * CELL + 1.5)
            free[j - j0, i - i0] = not (k & low).any()
            q = cut(i * CELL, j * CELL, CELL, X, Y, low, w, CELL / FINE)
            if q and q[0][2] == CELL:
                whole[j - j0, i - i0] = True
            else:
                small += [(x, y, x + s, y + s) for x, y, s in q]
    big = [((i0 + c0) * CELL, (j0 + r0) * CELL, (i0 + c1) * CELL, (j0 + r1) * CELL) for r0, r1, c0, c1 in _greedy(whole, free)]
    return big + small


def lakes(root, box):
    """Water in the lakes of the box (level coordinates x0, y0, x1, y1). Returns a report."""
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    items = f"{lv}/main/MissionGroup/level_objects/Water/items.level.json"
    rows = [json.loads(ln) for ln in zi.read(items).decode("utf-8").splitlines() if ln.strip()] if items in zi.NameToInfo else []
    proto = next((o for o in rows if o.get("class") == "WaterBlock"), None)
    if proto is None or any(str(o.get("name", "")).startswith(NAME) for o in rows):
        return {"lakes": 0}
    ter = spt.Terrain(zi, lv)
    found, (r, c, X, Y, H) = bodies(ter, box)
    new, added, area = H.copy(), [], 0.0
    for w, z in found:
        d_out = ndi.distance_transform_edt(~w) * ter.sq
        sill = ~w & (d_out <= SILL) & (H < z + OVER) & (H > z - 1.0)
        new[sill] = z + OVER
        d = ndi.distance_transform_edt(w) * ter.sq
        new = np.where(w, np.minimum(H, z - np.minimum(0.1 + 0.25 * d, np.minimum(1.0 + 0.08 * d, DEEP))), new)
        area += w.sum() * ter.sq ** 2
    for k, (w, z) in enumerate(found):
        for i, (x0, y0, x1, y1) in enumerate(blocks(w, z, X, Y, new)):
            added.append(dict(proto, name=f"{NAME}{k:02d}_{i:02d}", persistentId=bng.pid(), position=[(x0 + x1) / 2, (y0 + y1) / 2, z],
                              scale=[x1 - x0, y1 - y0, proto["scale"][2]]))
    ter.q[r, c] = np.round((new - ter.z0) / ter.maxh * 65535).astype("<u2")
    put_bytes(zi.path(ter.name), bytes(ter.data))
    _replace(zi.path(items), "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in rows + added))
    wet = np.any([w for w, _ in found], axis=0) if found else np.zeros(X.shape, bool)
    n = drown(root, ndi.binary_dilation(wet), X, Y, ter.sq)
    rep = {"lakes": len(found), "levels": [z for _, z in found], "m2": round(area), "blocks": len(added), "plants_out": n}
    print("gottardo: water in %(lakes)d lakes, %(m2)d m2, %(blocks)d blocks, %(plants_out)d plants out of them" % rep, flush=True)
    return rep


def drown(root, wet, X, Y, sq):
    """The plants of the forest files that stand in the water go."""
    n = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in L]).reshape(-1, 2)
        i, j = np.round((P[:, 1] - Y[0, 0]) / sq).astype(int), np.round((P[:, 0] - X[0, 0]) / sq).astype(int)
        k = (i >= 0) & (j >= 0) & (i < wet.shape[0]) & (j < wet.shape[1])
        k[k] = wet[i[k], j[k]]
        if k.any():
            _replace(f, "".join(ln + "\n" for ln, q in zip(L, k) if not q))
            n += int(k.sum())
    return n
