"""The roads the time trials are driven on, for the loader (v3.5): stream/races.json.

michi, 2026-12-21: "when you have a race, the whole map apart from the race is like lower resolution and doesn't get
loaded". In a race the car keeps to one road, so the loader (lua/ge/extensions/magliaso/stream.lua) needs the detailed
shapes along that road only; everything else stays on its always loaded far copy.

A mission holds only its checkpoints, up to 340 m apart: a straight line between two cuts the hairpins by 100 m. Here
the line between them follows the level's AI roads (the shortest way), and is checked: a way more than DETOUR times
the straight line, or a checkpoint farther than SNAP from any road, falls back on the straight line and is counted.

    {"version": 1, "races": {"<mission id>": {"line": [[x, y, z], ...], "near": [name of a far object, ...]}}}

line: a point every POINT_M m. near: the split shapes whose bounds come within BESIDE m of it: they keep their detail
(when the car is near them, as always). Shapes without a far copy are not listed: they come as in free driving.
Runs after perf_stream. Written again on every run (it only reads the missions and the AI roads).
Alone: python perf_race.py LEVELROOT [REPORT.json]
"""
import glob, heapq, json, os, re, sys, time
import numpy as np
from scipy.spatial import cKDTree
import cdae
from config import LEVEL_NAME
from perf_far import _write
from perf_stream import FAR

BESIDE = 150.0               # m
POINT_M = 20.0               # m between the points written
STEP = 10.0                  # m between the nodes of the road graph
WELD = 6.0                   # m: road ends and crossings nearer than this are joined
SNAP = 25.0                  # m from a checkpoint to the road
DETOUR = 6.0                 # hairpins: 336 m of road for 60 m of air


def resample(L, step):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L[:, :2], axis=0), axis=1))]
    s = np.linspace(0, d[-1], max(int(np.ceil(d[-1] / step)), 1) + 1)
    return np.stack([np.interp(s, d, L[:, k]) for k in range(3)], 1)


def road_graph(lv):
    """Nodes (n, 3) every STEP m along the level's DecalRoads and {node: [(node, m)]}; roads that meet are joined."""
    P, own, E = [], [], []
    n = r = 0
    for f in sorted(glob.glob(f"{lv}/main/**/items.level.json", recursive=True)):
        with open(f, encoding="utf-8") as h:
            for l in h:
                if '"DecalRoad"' not in l:
                    continue
                L = np.array([q[:3] for q in json.loads(l).get("nodes", [])], np.float64)
                if len(L) < 2 or np.ptp(L[:, :2], axis=0).max() < 0.5:
                    continue
                L = resample(L, STEP)
                P.append(L), own.append(np.full(len(L), r))
                E += [(n + i, n + i + 1) for i in range(len(L) - 1)]
                n += len(L)
                r += 1
    P, own = np.concatenate(P), np.concatenate(own)
    near = cKDTree(P[:, :2]).query_pairs(WELD, output_type="ndarray")
    ok = (own[near[:, 0]] != own[near[:, 1]]) & (np.abs(P[near[:, 0], 2] - P[near[:, 1], 2]) < 2.5)   # not a bridge
    G = {}
    for a, b in E + near[ok].tolist():
        w = float(np.linalg.norm(P[a] - P[b])) + 0.01
        G.setdefault(a, []).append((b, w))
        G.setdefault(b, []).append((a, w))
    return P, G


def way(P, G, a, b, limit):
    """Nodes of the shortest way a -> b, None over limit m."""
    best, prev, heap = {a: 0.0}, {}, [(0.0, a)]
    while heap:
        d, i = heapq.heappop(heap)
        if i == b:
            out = [b]
            while out[-1] != a:
                out.append(prev[out[-1]])
            return out[::-1]
        if d > best[i]:
            continue
        for j, w in G.get(i, ()):
            if d + w < min(best.get(j, np.inf), limit):
                best[j], prev[j] = d + w, i
                heapq.heappush(heap, (d + w, j))
    return None


def checkpoints(race):
    """(n, 3) the checkpoints in driving order."""
    with open(race, encoding="utf-8") as f:
        d = json.load(f)
    pos = {n["oldId"]: n["pos"] for n in d["pathnodes"]}
    nxt = {s["from"]: s["to"] for s in d.get("segments", [])}
    i, seen = d.get("startNode", d["pathnodes"][0]["oldId"]), []
    while i in pos and i not in seen:
        seen.append(i)
        i = nxt.get(i)
    if len(seen) < len(pos):
        seen = [n["oldId"] for n in d["pathnodes"]]
    return np.array([pos[i] for i in seen], np.float64)


def split_shapes(lv):
    """Names, centres (n, 3) and radii of the shapes with a far copy (its bounds are the whole shape's)."""
    N, C, R, rad = [], [], [], {}
    for f in sorted(glob.glob(f"{lv}/stream/t_*.json")):
        with open(f, encoding="utf-8") as h:
            for e in json.load(h):
                if e["n"]:
                    ref = e["s"][0] if isinstance(e["s"], list) else e["s"]      # a cut shape: <name>_<k>_near.cdae
                    p = os.path.join(lv, re.sub(r"(_\d+_near)?\.cdae$", FAR, ref.split(f"/{LEVEL_NAME}/", 1)[1]))
                    if p not in rad:
                        rad[p] = float(cdae.read(p)["radius"])
                    N.append(e["n"]), C.append(e["c"]), R.append(rad[p] * max(map(abs, e.get("k", [1]))))
    return N, np.array(C, np.float64).reshape(-1, 3), np.array(R, np.float64)


def race_step(root, report=None, workers=1):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    files = sorted(glob.glob(f"{root}/gameplay/missions/{LEVEL_NAME}/*/*/race.race.json"))
    if not files or not os.path.exists(f"{lv}/stream/index.json"):
        print("perf_race: no missions, or no stream/ folder (perf_stream): nothing done", flush=True)
        return {"skipped": "nothing to do"}
    P, G = road_graph(lv)
    tree = cKDTree(P)
    N, B, R = split_shapes(lv)
    races, st = {}, {}
    for f in files:
        mid = "/".join(f.replace(os.sep, "/").split("/")[-4:-1])
        C = checkpoints(f)
        dist, at = tree.query(C)
        line, straight = [C[:1]], 0
        for k in range(len(C) - 1):
            air = float(np.linalg.norm(C[k + 1] - C[k]))
            w = way(P, G, int(at[k]), int(at[k + 1]), DETOUR * air + 50) if max(dist[k], dist[k + 1]) <= SNAP else None
            straight += w is None
            line += [P[w]] if w else []
            line.append(C[k + 1:k + 2])
        L = resample(np.concatenate(line), POINT_M)
        near = cKDTree(L).query(B)[0] - R < BESIDE if N else np.zeros(0, bool)
        races[mid] = dict(line=np.round(L, 1).tolist(), near=[n for n, k in zip(N, near) if k])
        st[mid] = dict(checkpoints=len(C), straight_gaps=straight, points=len(L),
                       shapes_near=int(near.sum()), shapes=len(N),
                       metres=round(float(np.linalg.norm(np.diff(L, axis=0), axis=1).sum())))
    _write(f"{lv}/stream/races.json", json.dumps(dict(version=1, races=races), separators=(",", ":")).encode())
    st = dict(races=st, seconds=round(time.time() - t0, 1))
    print("perf_race:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


if __name__ == "__main__":
    race_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
