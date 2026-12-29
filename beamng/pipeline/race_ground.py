"""The time trials on the finished level (v3.6): the ones it does not have yet, and all of them on its roads.

races.py writes the missions while a level is built. A nightly starts from a released zip instead, so a route added after
that build (005, the special stage of the rally, 2026-12-21) was in the code and on the leaderboard server, but in no zip. And
the steps that mend the asphalt (road_humps, pavements, one_ground) move it by up to 1 m, while the start positions, the
checkpoints and the places a reset puts the car keep the height of the road as it was: the car drops, or starts in the
asphalt. This step, on the finished level:

1. adds every mission of dati/missions the level does not have. They are the very files of the route in the leaderboards
   and in the level of its own (cronoscalata.py), not a route worked out again on today's AI roads: other checkpoints would
   make the server (classifiche/worker/src/routes.json) refuse the runs. A mission the level has stays as it is, unless its
   route is another one (races.py worked it out again on new AI roads): then the files of dati/missions take its place. The
   Ticino takes the same files (ticino/races.py SHARED), so a time trial is the same in both maps;
2. puts the checkpoints AI_LIFT m over the drawn surface under them, and the start and recovery positions LIFT m over
   that, as races.py does. x and y never change, nor a height that is right within SAME m. The surface is the road face nearest in height (a bridge, or the road under it), at most
   REACH m away; where there is no road face, the terrain; where there is neither, the position keeps its height.

It reads the heights from the level it runs on, so it can run again after any step that moves the roads. perf_race comes
after it: it writes the way of every mission for the loader.
Alone: python race_ground.py ROOT [REPORT]"""
import glob, json, os, shutil, sys, time
import numpy as np
import bng
from config import LEVEL_NAME
from level_shapes import LevelShapes, Terrain, on_faces

MISSIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "missions")
AI_LIFT = 0.1                # m of the AI roads, and so of the checkpoints races.py lays on them, over the surface
LIFT = 0.3                   # m of a start or recovery position over that (races.recovery)
SAME = 0.06                  # m: a position this near its place stays as it is
REACH = 2.5                  # m between the old height and the surface
UP = 0.5                     # z of the normal of a face one drives on, at least
NOT_ROAD = ("mp_wear", "mp_road_wall", "mp_bridge_parapet", "mp_hard_bank", "mp_road_paint")


def route(path):
    """x and y of every checkpoint and start position: what makes a route (the heights follow the level's roads)."""
    with open(path, encoding="utf-8") as f:
        r = json.load(f)
    return [[round(v, 2) for v in o["pos"][:2]] for k in ("pathnodes", "startPositions") for o in r[k]]


def add_missing(base, src):
    """The ids of the missions of src copied into base (<root>/gameplay/missions/<level>/timeTrial): the ones it lacks and
    the ones that run another way there."""
    new = []
    for d in sorted(glob.glob(os.path.join(src, "*", ""))):
        rid = os.path.basename(os.path.dirname(d))
        have = os.path.join(base, rid, "race.race.json")
        if not os.path.exists(have) or route(have) != route(os.path.join(d, "race.race.json")):
            shutil.rmtree(os.path.join(base, rid), ignore_errors=True)       # never write into a hard-linked file
            shutil.copytree(d, os.path.join(base, rid), dirs_exist_ok=True, copy_function=shutil.copyfile)
            new.append(rid)
    return new


def road_faces(L, P):
    """The faces one drives on of the road shapes near the points P (k, 3, 3)."""
    out = [np.zeros((0, 3, 3))]
    for s in L.select(lambda s: s.group.split("/")[0] == "roads"):
        b = L.bounds(s)
        if b is None or not ((P[:, :2] >= b[0][:2]) & (P[:, :2] <= b[1][:2])).all(1).any():
            continue
        for _, t in L.tris(s, lambda m: not m.startswith(NOT_ROAD)):
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            out.append(t[n[:, 2] > UP * np.maximum(np.linalg.norm(n, axis=1), 1e-12)])
    return np.concatenate(out)


def ground(ter, P):
    """The terrain's height under every point (nan outside it)."""
    c, r = (P[:, 0] - ter.x0) / ter.sq, (P[:, 1] - ter.y0) / ter.sq
    ok = (c >= 0) & (r >= 0) & (c < ter.n - 1) & (r < ter.n - 1)
    z = np.full(len(P), np.nan)
    c, r = c[ok], r[ok]
    i, j = r.astype(int), c.astype(int)
    u, v = c - j, r - i
    z[ok] = ter.z0 + ter.maxh / 65535.0 * (ter.q[i, j] * (1 - u) * (1 - v) + ter.q[i, j + 1] * u * (1 - v)
                                           + ter.q[i + 1, j] * (1 - u) * v + ter.q[i + 1, j + 1] * u * v)
    return z


def surface(L, ter, P):
    """(height of the surface under every point, is it a road face); nan where nothing is within REACH."""
    face, _, over = on_faces(P, road_faces(L, P), -REACH, REACH)
    z = P[:, 2] - over
    miss = face < 0
    if miss.any():
        g = ground(ter, P[miss])
        z[miss] = np.where(np.abs(g - P[miss, 2]) <= REACH, g, np.nan)
    return z, ~miss


def _write(path, obj):
    """A new file, not the old one written over (the level may be a copy made of hard links)."""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
    os.replace(path + ".tmp", path)


def race_ground_step(root, report=None):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    base = os.path.join(root, "gameplay", "missions", LEVEL_NAME, "timeTrial")
    added = add_missing(base, MISSIONS)
    races = {}
    for d in sorted(glob.glob(os.path.join(base, "*", ""))):
        with open(os.path.join(d, "race.race.json"), encoding="utf-8") as f:
            races[d] = json.load(f)
    # (the mission, the object that holds "pos", how far it stands over the road)
    spots = [(d, o, up) for d, r in races.items()
             for key, up in (("pathnodes", AI_LIFT), ("startPositions", AI_LIFT + LIFT)) for o in r[key]]
    P = np.array([o["pos"] for _, o, _ in spots], np.float64).reshape(-1, 3)
    lift = np.array([up for *_, up in spots])
    P[:, 2] -= lift
    zi = bng.LevelFiles(root)
    z, on_road = surface(LevelShapes(zi, lv), Terrain(zi, lv), P)
    found = np.isfinite(z)
    dz = np.where(found, z - P[:, 2], 0.0)
    dz[np.abs(dz) <= SAME] = 0.0
    rep = {"added": added, "races": {}}
    for d, r in races.items():
        k = np.array([i for i, s in enumerate(spots) if s[0] == d])
        for i in k[dz[k] != 0]:
            spots[i][1]["pos"][2] = round(float(z[i] + lift[i]), 3)
        with open(os.path.join(d, "info.json"), encoding="utf-8") as f:
            info = json.load(f)
        first = next(s for s in r["startPositions"] if s["oldId"] == r["defaultStartPosition"])
        info["startTrigger"]["pos"] = list(first["pos"])
        _write(os.path.join(d, "race.race.json"), r)
        _write(os.path.join(d, "info.json"), info)
        rep["races"][os.path.basename(os.path.dirname(d))] = {
            "positions": len(k), "on_road": int(on_road[k].sum()), "on_terrain": int((found & ~on_road)[k].sum()),
            "left": int((~found[k]).sum()), "moved": int((dz[k] != 0).sum()),
            "most_m": round(float(np.abs(dz[k]).max()), 3)}
    rep["seconds"] = round(time.time() - t0)
    print("race_ground:", json.dumps(rep), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        _write(report, rep)
    return rep


if __name__ == "__main__":
    race_ground_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
