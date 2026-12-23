"""v3.2: the rock of the steep banks in the colour of the ground round it, and broken up. A finishing step of
build_level.py (FINISH, after lod), on the built level; it patches a nightly zip as it is (nightly_patch.yml).

michi's screenshot of the v3.1.2 nightly (2026-12-13): smooth light-grey patches with round outlines on a wooded bank.
Measured on that zip: the rock's vertex colours (steep_skin.rock: ROCK_TONE x OLD_ROCK_TEX_MEAN / ROCK_TEX_MEAN, about
0.65) were 1.6 times the earth's round it (about 0.40, the terrain's colour) on textures of the same mean: every rock
face a pale grey sheet in a dark green-brown wood. And between the ribs of steep_skin.relief (2.6 x 7 m) a face is
smooth over metres.
The step, per skin tile, on the near detail level:
- the rock's colour from the earth within EARTH_R m (its luminance, part of its hue) times ROCK_LIFT, with the old
  rock colour's own variation (moss, big patches) kept at VAR_KEEP;
- the rock points pushed OUT of the face (never in: the terrain is lowered under the skin only by a few cm) by a
  ridged noise of BREAK_M and BREAK2_M m, up to BREAK_OUT m, faded to nothing within FADE_M m of the rock's border
  (the fringe of earth lies over it there) and within ROAD_CLEAR m of a road; their normals again from the faces;
- the far detail levels take the same colour change from the nearest near point. The collision mesh is left alone.
"""
import json, os, re, time
from itertools import chain
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage as ndi
import bng
import tilepool
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SQUARE
from steep_skin import vnoise3, MAT, MAT_ROCK, read_items, put, note

EARTH_R = 8.0          # m: the earth whose colour the rock takes
ROCK_LIFT = 1.06       # the rock a little lighter than the earth (bare stone), not 1.6 times
HUE_KEEP = 0.6         # share of the earth's own hue (the rest grey at its luminance x ROCK_GREY)
ROCK_GREY = (1.0, 0.99, 0.95)
VAR_KEEP = 0.7         # exponent of the old colour's variation over its tile mean kept
BREAK_M = 3.2          # m, the blocks of the ridged noise ...
BREAK2_M = 1.3         # ... and its smaller breaks
BREAK_OUT = 0.42       # m, the most a point goes out of the face
FADE_M = 1.8           # m from the rock's border over which the breaks grow
ROAD_CLEAR = 3.0       # m (horizontal) from a road surface: no breaks nearer, full ones ROAD_CLEAR + 1.5 m out
_ARR = r'<float_array id="%s" count="(\d+)">([^<]*)</float_array>'
_TRI = re.compile(r'<triangles material="([^"]+)-mat" count="(\d+)">((?:<input[^>]*/>)+)<p>([^<]*)</p></triangles>')


def _geom(txt, gid):
    g0 = txt.find(f'<geometry id="{gid}"')
    if g0 < 0:
        return None, None
    return g0, txt.find("</geometry>", g0)


def _arr(geom, gid, k, w):
    m = re.search(_ARR % f"{gid}-{k}a", geom)
    return None if m is None else np.fromstring(m.group(2), np.float64, sep=" ").reshape(-1, w)


def _set(geom, gid, k, a, d):
    pat = re.compile(_ARR % f"{gid}-{k}a")
    m = pat.search(geom)
    return geom[:m.start(2)] + bng.fmt(a, d) + geom[m.end(2):]


def _tris(geom):
    """{material: (k, 3) indices of the corners (offset 0; the skin writes one index for all inputs)}"""
    out = {}
    for m in _TRI.finditer(geom):
        nin = m.group(3).count("<input")
        I = np.fromstring(m.group(4), np.int64, sep=" ").reshape(-1, nin)
        out[m.group(1)] = I[:, 0].reshape(-1, 3)
    return out


def ridged(P, s, seed):
    return 1.0 - np.abs(2.0 * vnoise3(P, (s, s, s), seed) - 1.0)


def road_vertices(zi, lv, n):
    """(n, n) bool: the terrain vertices nearest to a corner or the middle of a road top face."""
    import network_mesh
    _, top = network_mesh.top_faces(zi, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"))
    m = np.zeros((n, n), bool)
    for t in (top.reshape(-1, 3), top.mean(1)):
        c = np.round((t[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64)
        r = np.round((t[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64)
        ok = (r >= 0) & (r < n) & (c >= 0) & (c < n)
        m[r[ok], c[ok]] = True
    return m


def road_distance(road, r, c):
    """float32: m from the terrain vertices r, c to the nearest road vertex, horizontally; right up to the distance the
    breaks ask for (ROAD_CLEAR + 1.5), any larger number beyond it: measured in the window of the vertices only."""
    k = int(np.ceil((ROAD_CLEAR + 1.5) / TER_SQUARE)) + 2
    r0, c0 = max(int(r.min()) - k, 0), max(int(c.min()) - k, 0)
    w = road[r0:int(r.max()) + k + 1, c0:int(c.max()) + k + 1]
    if not w.any():
        return np.full(len(r), 1e3, np.float32)
    return (ndi.distance_transform_edt(~w) * TER_SQUARE).astype(np.float32)[r - r0, c - c0]


def earth_mean(kd, C, P):
    """Mean of the colours C (one per point of the tree kd) within EARTH_R m of every point P; nan where none is."""
    out = np.empty((len(P), 3))
    for a in range(0, len(P), 4096):
        nb = kd.query_ball_point(P[a:a + 4096], EARTH_R)
        cnt = np.array([len(b) for b in nb])
        i = np.fromiter(chain.from_iterable(nb), np.int64, cnt.sum())
        g = np.repeat(np.arange(len(nb)), cnt)
        with np.errstate(invalid="ignore"):
            for k in range(3):                    # added up in the order of the points, as mean() of each group does
                out[a:a + 4096, k] = np.bincount(g, C[i, k], len(nb)) / cnt
    return out


def tile(txt, origin, road, n, stats):
    g0, g1 = _geom(txt, "g")
    geom = txt[g0:g1]
    V, Nn, C = _arr(geom, "g", "p", 3), _arr(geom, "g", "n", 3), _arr(geom, "g", "c", 4)
    if C is None:
        return None
    T = _tris(geom)
    if MAT_ROCK not in T:
        return None
    R = T[MAT_ROCK]
    other = np.concatenate([t for m, t in T.items() if m != MAT_ROCK] or [np.zeros((0, 3), np.int64)])
    ri = np.unique(R)
    oi = np.unique(other)
    ei = np.unique(T[MAT].ravel()) if MAT in T else oi        # the earth of the bank (not its fringe over the rock)
    W = V + origin
    # ---- colour
    C0 = C.copy()
    if len(ei):
        kd = cKDTree(W[ei])
        earth = earth_mean(kd, C0[ei, :3], W[ri])
        miss = np.isnan(earth[:, 0])
        if miss.any():
            earth[miss] = C0[ei[kd.query(W[ri[miss]])[1]], :3]
    else:
        earth = np.tile(np.array([0.40, 0.42, 0.30]), (len(ri), 1))
    lum = earth @ np.array([0.299, 0.587, 0.114])
    base = (HUE_KEEP * earth + (1 - HUE_KEEP) * lum[:, None] * np.array(ROCK_GREY)) * ROCK_LIFT
    old = C0[ri, :3]
    rel = old / np.maximum(old.mean(0), 1e-6)
    new = np.clip(base * rel ** VAR_KEEP, 0, 1)
    C[ri, :3] = new
    stats["rock_points"] += len(ri)
    stats["lum_before"].append(float((old @ [0.299, 0.587, 0.114]).mean()))
    stats["lum_after"].append(float((new @ [0.299, 0.587, 0.114]).mean()))
    stats["lum_earth"].append(float(lum.mean()))
    # ---- breaks: out along the normal, away from the border and the roads
    key = np.round(W[ri] * 1000).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    loc = np.full(len(V), -1, np.int64)
    loc[ri] = np.arange(len(ri))
    # border: points shared with other materials (welded by position) and corners of the rock's open edges
    border = np.zeros(wid.max() + 1, bool)
    if len(oi):
        okey = np.round(W[oi] * 1000).astype(np.int64)
        border |= np.isin(np.arange(wid.max() + 1), np.unique(wid[_rows_in(key, okey)]))
    tw = wid[loc[R]]
    E = np.sort(np.concatenate([tw[:, [0, 1]], tw[:, [1, 2]], tw[:, [2, 0]]]), 1)
    ek = E[:, 0] * (wid.max() + 1) + E[:, 1]
    u, cnt = np.unique(ek, return_counts=True)
    single = u[cnt == 1]
    border[single // (wid.max() + 1)] = True
    border[single % (wid.max() + 1)] = True
    Pw = np.zeros((wid.max() + 1, 3))
    Pw[wid] = W[ri]
    Nw = np.zeros((wid.max() + 1, 3))
    np.add.at(Nw, wid, Nn[ri])
    Nw /= np.maximum(np.linalg.norm(Nw, axis=1), 1e-9)[:, None]
    fr = np.unique(np.concatenate([t.ravel() for m, t in T.items() if m.startswith("mp_steep_fringe")] or
                                  [np.zeros(0, np.int64)]))
    stop = np.concatenate([Pw[border], W[fr]])     # the border and the fringe of earth laid over the rock
    dist = cKDTree(stop).query(Pw)[0] if len(stop) else np.full(len(Pw), 99.0)
    c = np.clip(np.round((Pw[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64), 0, n - 1)
    r = np.clip(np.round((Pw[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64), 0, n - 1)
    dr = road_distance(road, r, c)
    f = np.clip((dist - 0.3) / FADE_M, 0, 1) * np.clip((dr - ROAD_CLEAR) / 1.5, 0, 1)
    b = 0.65 * ridged(Pw, BREAK_M, 11) + 0.35 * ridged(Pw, BREAK2_M, 12)
    out = BREAK_OUT * np.clip((b - 0.35) / 0.65, 0, 1) ** 1.5 * f
    Pw2 = Pw + Nw * out[:, None]
    stats["moved_points"] += int((out > 0.01).sum())
    stats["out_max_m"] = max(stats["out_max_m"], float(out.max()) if len(out) else 0.0)
    # normals of the rock from its faces (area weighted, over the welded points); the border keeps its own
    t = Pw2[tw]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    Nf = np.zeros_like(Pw2)
    for k in range(3):
        np.add.at(Nf, tw[:, k], fn)
    Nf /= np.maximum(np.linalg.norm(Nf, axis=1), 1e-12)[:, None]
    keepn = border | (out < 0.005)
    Nf[keepn] = Nw[keepn]
    V[ri] = Pw2[wid] - origin
    Nn[ri] = Nf[wid]
    geom = _set(geom, "g", "p", V, 3)
    geom = _set(geom, "g", "n", Nn, 3)
    geom = _set(geom, "g", "c", C, 3)
    txt = txt[:g0] + geom + txt[g1:]
    # ---- far levels: the colour change of the nearest near point
    ratio = np.ones((len(V), 3))
    ratio[ri] = C[ri, :3] / np.maximum(C0[ri, :3], 1e-3)
    kd_all = cKDTree(W)
    for gid in ("g1", "g2"):
        a, b2 = _geom(txt, gid)
        if a is None:
            continue
        gg = txt[a:b2]
        Vf, Cf = _arr(gg, gid, "p", 3), _arr(gg, gid, "c", 4)
        if Vf is None or Cf is None:
            continue
        j = kd_all.query(Vf + origin)[1]
        Cf[:, :3] = np.clip(Cf[:, :3] * ratio[j], 0, 1)
        gg = _set(gg, gid, "c", Cf, 3)
        txt = txt[:a] + gg + txt[b2:]
    return txt


def _rows_in(a, b):
    """bool per row of a: the row is in b (int64 (k, 3) arrays)."""
    if not len(b):
        return np.zeros(len(a), bool)
    both = np.concatenate([a, b])
    _, inv = np.unique(both, axis=0, return_inverse=True)
    inv = inv.ravel()
    inb = np.zeros(inv.max() + 1, bool)
    inb[inv[len(a):]] = True
    return inb[inv[:len(a)]]


def skin_rock_step(root, report=None, only=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    n = 8192
    blk = next(o for o in read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    n = int(np.frombuffer(zi.read(f"{lv}/theTerrain.ter")[1:5], "<u4")[0])
    road = road_vertices(zi, lv, n)
    print("skin rock: roads read (%.0f s)" % (time.time() - t0), flush=True)
    stats = {"files": 0, "rock_points": 0, "moved_points": 0, "out_max_m": 0.0, "lum_before": [], "lum_after": [],
             "lum_earth": []}
    todo = []
    for o in read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain_skin/items.level.json"):
        f = o.get("shapeName", "").lstrip("/")
        if not f or f not in zi.NameToInfo or (only and not any(s in f for s in only)):
            continue
        todo.append((f, np.asarray(o["position"], np.float64)))
    with zi.writer() as zo:
        def one(item):
            """(the file as written, its counts) of one skin tile, None when it has no rock."""
            f, origin = item
            part = {"files": 1, "rock_points": 0, "moved_points": 0, "out_max_m": 0.0, "lum_before": [], "lum_after": [],
                    "lum_earth": []}
            new = tile(zi.read(f).decode("utf-8"), origin, road, n, part)
            return None if new is None else (put(zo, f, new.encode("utf-8")), part)
        for got in tilepool.pmap(one, todo, tilepool.level_workers(zi), chunksize=2, label="skin rock"):
            if got is not None:
                note(zo, got[0])
                tilepool.merge_report(stats, got[1])
        for i in zi.infolist():
            if i.filename not in zo.new:
                zo.keep(i)
    for k in ("lum_before", "lum_after", "lum_earth"):
        stats[k] = round(float(np.mean(stats[k])), 3) if stats[k] else None
    print("skin rock: %s (%.0f s)" % (stats, time.time() - t0), flush=True)
    stats["seconds"] = round(time.time() - t0)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return stats


if __name__ == "__main__":
    import sys
    skin_rock_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
                   only=sys.argv[3].split(",") if len(sys.argv) > 3 else None)
