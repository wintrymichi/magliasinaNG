"""Street lamps and other game models standing on the carriageway (michi, 2026-12-19: "poco prima di Pura c'è un palo
in mezzo": the lamp at 287, -892 stood inside the right edge line of the Cantonale, and the AI traffic hit it and the one
at 459, -964 in the 2026-12-18 tests).

The lamps measured in the street panoramas (dati/lamps.json) are placed at the foot the photos gave, never tested
against the carriageway mesh; on the narrow Cantonale the mesh is wider than the old survey line, so 17 of them (and a
hydrant, two benches, a wooden pole) stood with their foot on mp_road_* faces in v3.1.2. Other steps that add game models
can do the same.

For every game model of the props groups (TSStatic whose shape is not a level mesh, and the forest prop_ items of a level
after forest_props) whose foot comes within CLEAR of a carriageway top face at its own height, the step moves it out
across the nearest AI road, to the first spot CLEAR + EXTRA beyond the asphalt, if the ground there is level with the road
(STEP), clear of walls, roofs, rails and other objects (lamps.CLEAR), and at most MAX_MOVE away; otherwise it drops it.
A lamp's SpotLight (the nearest light within LIGHT_R) moves or goes with it.

A finishing step (after radars, before ai_graph and forest_props); alone: python build_level.py --finish props_off_road.
Idempotent: a second run finds nothing on the road. Needs the road shapes as Collada (before compile_shapes).
"""
import json, math, os, re, time
import numpy as np
from scipy.spatial import cKDTree
import bng, road_mesh, lamps
import network_mesh as pu
import walls as pw
from config import LEVEL_NAME

CLEAR = 0.35        # m, a foot this close to a carriageway face (in plan) stands on the road
DZ = 0.8            # m, a face this far over or under the foot is another level (a bridge, a road under it)
EXTRA = 0.25        # m beyond CLEAR when moved out
MAX_MOVE = 3.0      # m
STEP = 0.6          # m, the new ground at most this far over the road edge (0.4 under)
LIGHT_R = 1.5       # m, a lamp's light (under its head, 1.2 m along the arm) in plan
POLE = re.compile(r"light|lamp|pole|sign|post", re.I)   # tall things the cars hit: CLEAR; the rest (hydrants, bins,
                                                         # benches stand 0.35-0.4 m beyond the edge on purpose): the foot
RING = np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [0.7, 0.7], [-0.7, 0.7], [0.7, -0.7], [-0.7, -0.7]])


def _on_road(CARR, x, y, z, r=CLEAR):
    P = np.array([x, y]) + r * RING
    h = CARR.height(P[:, 0], P[:, 1], "high")
    return bool(np.any(np.isfinite(h) & (np.abs(h - z) < DZ)))


def props_off_road_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    blk = next(o for o in lamps.read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    pu.Z0, pu.MAXH = float(blk["position"][2]), float(blk["maxHeight"])
    _, q, _, _ = pw.read_ter(zi.read(f"{lv}/theTerrain.ter"))
    terrain = lambda x, y: float(pu.terrain_top(q, np.atleast_1d(x), np.atleast_1d(y))[0])

    road = lamps.faces(zi, lv, ["roads/surfaces"])
    if not road:
        raise SystemExit("props_off_road: no Collada road surfaces (a level after compile_shapes?)")
    CARR = road_mesh.TriSurface(np.concatenate([t for m, t in road.items() if lamps.CARRIAGEWAY.match(m)]))
    GROUND = road_mesh.TriSurface(np.concatenate([t for m, t in road.items() if not lamps.CARRIAGEWAY.match(m)]))
    solid = lambda groups, **k: road_mesh.TriSurface(np.concatenate(list(lamps.faces(zi, lv, groups, **k).values())
                                                                     or [np.zeros((0, 3, 3))]))
    ROOF = solid(["buildings"])
    WALL = solid(["walls"], keep=lambda sn: "backfill" not in sn)
    RAIL = solid(["railway"])
    obst = lamps.obstacle_points(zi, lv)

    # the AI roads' axes every metre (to tell which way is "out")
    roads = [o for o in lamps.read_items(zi, f"{lv}/main/MissionGroup/AIRoads/items.level.json") if o.get("class") == "DecalRoad"]
    S = [s for s in (lamps.sample(o["nodes"]) for o in roads) if s is not None]
    axis = np.concatenate([s[0] for s in S])
    atree = cKDTree(axis[:, :2])

    # the candidates: (file, line index, kind, x, y, z)
    files, cands = {}, []
    for f in zi.namelist():
        if f.endswith("items.level.json") and "/MissionGroup/props/" in f:
            items = lamps.read_items(zi, f)
            files[f] = items
            for k, o in enumerate(items):
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") == "TSStatic" and sn and sn not in zi.NameToInfo:
                    cands.append((f, k, "ts", *map(float, o["position"])))
        elif f.startswith(f"{lv}/forest/prop_") and f.endswith(".forest4.json"):
            items = lamps.read_items(zi, f)
            files[f] = items
            for k, o in enumerate(items):
                cands.append((f, k, "forest", *map(float, o["pos"])))
    def model_of(c):
        o = files[c[0]][c[1]]
        return (o.get("shapeName") or o.get("type") or "").rsplit("/", 1)[-1]
    on = [c for c in cands if _on_road(CARR, c[3], c[4], c[5], CLEAR if POLE.search(model_of(c)) else 0.02)]
    print(f"props_off_road: {len(cands)} game models, {len(on)} on the carriageway", flush=True)

    # the lights, to move with their lamps
    lights = [(f, k) for f, items in files.items() for k, o in enumerate(items) if o.get("class") in ("SpotLight", "PointLight")]
    lpos = np.array([files[f][k]["position"][:2] for f, k in lights], float).reshape(-1, 2)
    ltree = cKDTree(lpos) if len(lpos) else None

    moved, dropped, drop = [], [], {}
    otree = cKDTree(obst)
    width = np.concatenate([s[2] for s in S])

    def find(start, n, smax, z, orig):
        """The first free spot along n from start: off the carriageway by CLEAR + EXTRA, level, clear of walls,
        roofs, rails and objects. (x, y, z) or None."""
        for s in np.arange(0.25, smax + 0.01, 0.25):
            p = start + s * n
            if _on_road(CARR, p[0], p[1], z):
                continue
            p = p + EXTRA * n
            if _on_road(CARR, p[0], p[1], z, CLEAR + EXTRA * 0.5):
                continue
            zg = GROUND.height([p[0]], [p[1]], "high")[0]
            zt = terrain(p[0], p[1])
            zn = zg if np.isfinite(zg) and abs(zg - z) < 1.5 and zg > zt - 0.3 else zt
            if not (-0.4 <= zn - z <= STEP):
                return None
            ring = p + 0.35 * RING
            if (np.isfinite(ROOF.height((p + 0.5 * RING)[:, 0], (p + 0.5 * RING)[:, 1], "high")).any()
                    or np.isfinite(WALL.height(ring[:, 0], ring[:, 1], "high")).any()
                    or np.isfinite(RAIL.height(ring[:, 0], ring[:, 1], "high")).any()):
                return None
            if [i for i in otree.query_ball_point(p, lamps.CLEAR) if np.hypot(*(obst[i] - orig)) > 0.3]:
                return None
            return float(p[0]), float(p[1]), float(zn)
        return None
    for f, k, kind, x, y, z in on:
        o = files[f][k]
        model = (o.get("shapeName") or o.get("type") or "").rsplit("/", 1)[-1]
        d, j = atree.query([x, y])
        c = axis[j]
        n = np.array([x - c[0], y - c[1]])
        n = n / np.linalg.norm(n) if np.linalg.norm(n) > 1e-6 else np.array([1.0, 0.0])
        new = find(np.array([x, y]), n, MAX_MOVE, z, (x, y))
        flip = False
        if new is None and POLE.search(model):          # no room behind the edge: the other side of the road
            new = find(c[:2], -n, width[j] / 2 + MAX_MOVE, z, (x, y))
            flip = new is not None
        li = None
        if ltree is not None and kind == "ts":
            dl, jl = ltree.query([x, y])
            li = lights[jl] if dl < LIGHT_R else None
        rec = {"model": model, "from": [round(x, 2), round(y, 2), round(z, 2)]}
        if new:
            dx, dy, dz = new[0] - x, new[1] - y, new[2] - z
            if kind == "ts":
                o["position"] = list(new)
            else:
                o["pos"] = list(new)
            if flip:                                    # turned half round: the arm over the road again
                R = list(o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])
                o["rotationMatrix"] = [-R[0], -R[1], R[2], -R[3], -R[4], R[5], R[6], R[7], R[8]]
                rec["other_side"] = True
            if li:
                lp = files[li[0]][li[1]]["position"]
                sg = -1.0 if flip else 1.0
                files[li[0]][li[1]]["position"] = [new[0] + sg * (lp[0] - x), new[1] + sg * (lp[1] - y), lp[2] + dz]
            rec["to"] = [round(v, 2) for v in new]
            moved.append(rec)
        else:
            drop.setdefault(f, set()).add(k)
            if li:
                drop.setdefault(li[0], set()).add(li[1])
            dropped.append(rec)
    print(f"props_off_road: moved {len(moved)}, dropped {len(dropped)}", flush=True)
    for r in moved + dropped:
        print("  ", r, flush=True)

    out = {}
    touched = {c[0] for c in on} | ({li[0] for li in lights} if on else set())
    for f in touched:
        items = [o for k, o in enumerate(files[f]) if k not in drop.get(f, ())]
        out[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    if out:
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in out:
                    zo.writestr(inf, out[inf.filename])
                else:
                    zo.keep(inf)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump({"candidates": len(cands), "on_road": len(on), "moved": moved, "dropped": dropped,
                   "seconds": round(time.time() - t0)}, open(report, "w"), indent=1)
    return 0
