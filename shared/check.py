"""Do the exported package (godot/FORMAT.md) and the finished level say the same? Things by ID, places, heights, layers."""
import collections
import json
import os

import numpy as np

from . import ids

NEAR = 0.01                         # m


def _tile_things(t, x0, y0):
    """[(id, BeamNG x, y, z)] of a package tile (positions from its south-west corner, godot = (x, z, -y))."""
    out = []
    for o in t.get("objects", []) + t.get("lights", []):
        out.append((o["id"], x0 + o["p"][0], y0 - o["p"][2], o["p"][1]))
    for i in t.get("instances", []):
        for id_, m in zip(i.get("ids") or [], i["xf"]):
            out.append((id_, x0 + m[0], y0 - m[2], m[1]))
    return out


def package(level, folder, skip_tiles=()):
    """(errors, notes, numbers) of a package folder against the level (a tile of a zone the level has not is left out)."""
    g, errors, notes = level.grid, [], []
    with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)
    n, seen, missing = collections.Counter(), {}, collections.Counter()
    for k, v in (("origin", [g.x0, g.y0]), ("square", g.sq), ("tile_samples", g.C), ("z0", g.z0), ("max_height", g.maxh)):
        if man.get(k) != v:
            errors.append(f"manifest {k}: {man.get(k)}, the level has {v}")
    if [v["name"] for v in man.get("layers", [])] != g.layers:
        errors.append("manifest layers: not the plan's list")
    if errors:
        return errors, notes, n                             # nothing below would be comparable
    for key in sorted(man["tiles"]):
        cx, cy = (int(v) for v in key.split("_"))
        with open(os.path.join(folder, "tiles", key + ".json"), encoding="utf-8") as f:
            t = json.load(f)
        x0, y0 = g.x0 + cx * g.tile_m, g.y0 + cy * g.tile_m
        there = _tile_things(t, x0, y0)
        for id_, *_ in there:
            if id_ in seen:
                errors.append(f"{id_} twice: in tiles {seen[id_]} and {key}")
            seen[id_] = key
        if g.zone_of_tile(cx, cy) not in level.zones or key in skip_tiles:
            n["tiles_left_out"] += 1
            continue
        n["tiles"] += 1
        here = {}
        for th in level.things((cx, cy)):
            here[th.id] = th
        for id_, *p in there:
            th = here.pop(id_, None)
            if th is None:
                errors.append(f"{id_} is in the package's tile {key}, not in the level's")
                continue
            n["things"] += 1
            if ids.editable(id_):
                q = th.ref[1:4] if th.kind == "tree" else th.ref["p"]
                d = float(np.abs(np.subtract(p, q)).max())
                if d > NEAR:
                    errors.append(f"{id_}: {d:.3f} m apart")
        for th in here.values():
            missing[level.asset(th).rsplit("/", 1)[-1] if ids.editable(th.id) else th.id.split("/")[1]] += 1
        _terrain(level, folder, key, cx, cy, errors, n)
    if missing:
        notes.append(f"{sum(missing.values())} things of the level are not in the package (no free shape or nothing to draw): "
                     + ", ".join(f"{k} {v}" for k, v in missing.most_common(8)))
        n["not_exported"] = sum(missing.values())
    if n["tiles_left_out"]:
        notes.append(f"{n['tiles_left_out']} tiles of the package are of zones this level folder does not have")
    return errors, notes, n


def _terrain(level, folder, key, cx, cy, errors, n):
    C = level.grid.C
    raw = np.fromfile(os.path.join(folder, "terrain", key + ".bin"), "u1")
    m = C + 1
    if len(raw) != 2 * m * m + C * C:
        errors.append(f"terrain {key}: {len(raw)} bytes")
        return
    h, lay = raw[:2 * m * m].view("<u2").reshape(m, m).astype(int), raw[2 * m * m:].reshape(C, C)
    x, y = np.meshgrid(np.arange(m) + cx * C, np.arange(m) + cy * C)
    want = level.samples(0, x.ravel(), y.ravel()).reshape(m, m)
    d = np.where(want >= 0, np.abs(h - want), 0)            # the neighbour's row may lie in a zone that is not here
    if d.max() > 1:
        errors.append(f"terrain {key}: {int((d > 1).sum())} heights differ, by up to {d.max() * level.grid.step:.2f} m")
    bad = lay != level.samples(1, x[:-1, :-1].ravel(), y[:-1, :-1].ravel()).reshape(C, C)
    if bad.any():
        errors.append(f"terrain {key}: {int(bad.sum())} layers differ")
    n["heights"] += int((want >= 0).sum())
