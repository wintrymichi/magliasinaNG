"""The pedestrian crossings laid again where the aerial photo shows them (2026-12-27; a finishing step of build_level.py, FINISH;
alone: python zebra_photo.py ROOT [REPORT]). It works on a build (.dae) and on a finished level (.cdae).

markings_rules paints a crossing at every crossing node of OpenStreetMap, square to the road and across all of it. dati/strisce_foto.json.gz
holds what crossings_photo.py measured in the 10 cm photo at the same nodes: place, angle, number of bars, spacing, length. Here
1. the yellow bars of the level are put into rows, and each row is given to the measured crossing it stands for (REACH m);
2. the measured bars take their place, as far as they lie on the asphalt of the level: a bar off the carriageway is left out, and
   a crossing that would lose too many of them (KEEP) stays as it was: there the road of the level is not where the real one is;
3. the lines along the road stop before the new crossing, and go on to it where the old one had cut them.
A crossing the photo does not show clearly stays as it is, none is taken away. One that the photo shows on a road of the level
where markings_rules painted none (it leaves them out inside the area of a junction) is added."""
import gzip, json, math, os, re, sys, time
import numpy as np
import shapely
import shapely.affinity
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import bng
import crossings_photo as cp
import straight_lines as sl
from config import LEVEL_NAME, lv95_to_local
from level_shapes import LevelShapes, parts_of, plain, write_files
from markings_net import CARRIAGE_MATS, ROAD_MATS
from road_mesh import TriSurface

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "strisce_foto.json.gz")
BAR_W, BAR_L = (0.42, 0.58), (1.9, 5.5)      # m: a yellow strip of this size is a bar of a crossing
NEXT = 1.6             # m from the middle of one bar to the next of a row
REACH = 6.0            # m: an old row this close to a measured crossing is the same one
TURN = 0.8             # cosine between the bars of the old row and the way of the road
KEEP = 0.7             # of the measured bars must lie on the asphalt
ON = 0.75              # of a bar must lie on the asphalt, and it is cut there
SAME = 0.25            # m: a row that would move less, with as many bars, stays
CLEAR = 0.5            # m the lines stop before the bars
EXTEND = 7.0           # m a continuous line goes on to the crossing where the old one had cut it
GROUP = 0.7            # m between the letters of a word, the triangles of a row
STOP_BEFORE = 1.0      # m from a stop line to the crossing
SOLID = 6.5            # m: a longer strip is a continuous line


def measured(path=DATA):
    """[(x, y, way (2,), rows)] of the measured crossings, in level coordinates."""
    if not os.path.exists(path):
        return []
    out = []
    for c in json.load(gzip.open(path, "rt"))["crossings"]:
        x, y = lv95_to_local(c["e"], c["n"])
        out.append((float(x), float(y), np.array([math.cos(c["a"]), math.sin(c["a"])]), c["rows"]))
    return out


def old_rows(Y):
    """(lab, bar rows): the connected piece of every yellow triangle, and per row of bars {pieces, c (k, 2), way, length, z}."""
    if not len(Y):
        return np.zeros(0, int), []
    lab, area, width, length, _ = sl.strips(Y)
    n = np.bincount(lab)
    C = np.stack([np.bincount(lab, Y[:, :, i].mean(1)) / n for i in range(3)], 1)
    bar = np.flatnonzero((width > BAR_W[0]) & (width < BAR_W[1]) & (length > BAR_L[0]) & (length < BAR_L[1]))
    if not len(bar):
        return lab, []
    P = Y.reshape(-1, 3)[:, :2] - C[lab.repeat(3), :2]
    L3 = lab.repeat(3)
    xx, yy, xy = (np.bincount(L3, P[:, a] * P[:, b]) for a, b in ((0, 0), (1, 1), (0, 1)))
    way = np.arctan2(2 * xy, xx - yy) / 2
    kd = cKDTree(C[bar, :2])
    _, g = connected_components(kd.sparse_distance_matrix(kd, NEXT), directed=False)
    out = []
    for k in range(g.max() + 1):
        i = bar[g == k]
        a = way[i]
        w = np.array([np.cos(2 * a).mean(), np.sin(2 * a).mean()])
        w = math.atan2(w[1], w[0]) / 2
        out.append({"pieces": i, "c": C[i, :2], "way": np.array([math.cos(w), math.sin(w)]), "length": float(np.median(length[i])),
                    "z": float(np.median(C[i, 2]))})
    return lab, out


def outline(bars, clear=0.0):
    """Polygon round the bars [(from, to)], `clear` m longer at both ends."""
    P = []
    for a, b in bars:
        u = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        n = np.array([-u[1], u[0]]) * 0.5
        P += [a - u * clear + n, a - u * clear - n, b + u * clear + n, b + u * clear - n]
    return shapely.MultiPoint(np.array(P)).convex_hull


def fit(bars, z, on):
    """The bars as far as they lie on the asphalt: [(from, to)] with None for one that does not."""
    out = []
    for a, b in bars:
        f = np.linspace(0, 1, 21)
        P = a + f[:, None] * (b - a)
        n = np.array([-(b - a)[1], (b - a)[0]]) / max(np.hypot(*(b - a)), 1e-9) * 0.24
        ok = np.ones(len(f), bool)
        for s in (-1, 1):
            h = on.height(P[:, 0] + s * n[0], P[:, 1] + s * n[1], "near", np.full(len(f), z))
            ok &= np.abs(h - z) < 0.6                      # (nan: no asphalt)
        k = np.flatnonzero(ok)
        out.append((a + f[k[0]] * (b - a), a + f[k[-1]] * (b - a)) if len(k) >= ON * len(f) and ok[k[0]:k[-1] + 1].mean() > 0.9 else None)
    return out


def lone(bars, on):
    """(bars, height) of a crossing the level has none for, where there is one road and one only; else None."""
    c = np.array([(a + b) / 2 for a, b in bars])
    lo, hi = (on.height(c[:, 0], c[:, 1], m) for m in ("low", "high"))
    k = np.isfinite(lo) & np.isfinite(hi)
    if k.sum() < max(3, KEEP * len(bars)) or np.abs(hi[k] - lo[k]).max() > 0.5:
        return None
    z = float(np.median(lo[k]))
    good = [b for b in fit(bars, z, on) if b is not None]
    return (good, z) if len(good) >= max(3, KEEP * len(bars)) else None


def longer_rows(R, d, at, bars, old, z, on):
    """The measured bars, and the ones a tree or the dark hides beside them: where the level had some, and asphalt."""
    n = np.array([-d[1], d[0]])
    lo, hi = (old @ n).min() - 0.6, (old @ n).max() + 0.6
    have = [(a + b) / 2 @ n for a, b in bars]
    out = list(bars)
    for r in R:
        full = cp.bars({**r, "gap": []}, d, at, r.get("more", (0, 0)))
        m0, m1 = r.get("more", (0, 0))
        for side in (full[:m0][::-1], full[len(full) - m1:] if m1 else []):
            for b in side:
                q = (b[0] + b[1]) / 2 @ n
                if not lo < q < hi or min(abs(q - h) for h in have) < 0.8 or fit([b], z, on)[0] is None:
                    break
                have.append(q)
                out.append(b)
    return out


def plan(rows, crossings, on):
    """[{old: rows, bars, z, moved}] of the crossings to lay again, and the figures."""
    rep = {"rows": len(rows), "measured": len(crossings), "laid": 0, "as_they_were": 0, "off_the_asphalt": 0, "added": 0, "no_road": 0}
    if not rows:
        return [], rep
    mid = np.array([r["c"].mean(0) for r in rows])
    taken, out, laid, moves, turns, counts = set(), [], [], [], [], []
    todo = []
    for x, y, d, R in crossings:
        bars = [b for r in R for b in cp.bars(r, d, (x, y))]
        c = np.mean([(a + b) / 2 for a, b in bars], 0)
        n = np.array([-d[1], d[0]])
        near = [i for i in range(len(rows)) if abs((mid[i] - c) @ d) < REACH and abs((mid[i] - c) @ n) < REACH + 3
                and abs(rows[i]["way"] @ d) > TURN]
        todo.append((min((abs((mid[i] - c) @ d) for i in near), default=99.0), bars, c, d, near, R, (x, y)))
    for _, bars, c, d, near, R, at in sorted(todo, key=lambda t: t[0]):
        near = [i for i in near if i not in taken]
        if not near:
            got = lone(bars, on)
            here = shapely.union_all([shapely.Point(p) for b in bars for p in b])
            if got is None or any(here.distance(o) < 1.0 for o in laid) or any(here.distance(shapely.MultiPoint(r["c"])) < 2.5 for r in rows):
                rep["no_road"] += 1
                continue
            out.append({"old": [], "bars": got[0], "z": got[1], "moved": 0.0, "tilt": 0.0, "was": 0, "way": d})
            laid.append(outline(got[0]))
            rep["added"] += 1
            continue
        first = min(near, key=lambda i: abs((mid[i] - c) @ d))           # the halves beside an island lie at one station
        near = [i for i in near if abs((mid[i] - mid[first]) @ d) < 2.0]
        z = float(np.median([rows[i]["z"] for i in near]))
        bars = longer_rows(R, d, at, bars, np.concatenate([rows[i]["c"] for i in near]), z, on)
        got = fit(bars, z, on)
        good = [b for b in got if b is not None]
        if len(good) < max(3, KEEP * len(bars)):
            rep["off_the_asphalt"] += 1
            continue
        taken.update(near)
        O = np.concatenate([rows[i]["c"] for i in near])
        N = np.array([(a + b) / 2 for a, b in good])
        v = N.mean(0) - O.mean(0)
        way = (good[0][1] - good[0][0]) / np.hypot(*(good[0][1] - good[0][0]))
        skew = math.degrees(math.acos(min(1.0, abs(way @ rows[first]["way"]))))
        row_dir = lambda P: (P[-1] - P[0]) / max(np.hypot(*(P[-1] - P[0])), 1e-9)
        P0 = O[np.argsort(O @ np.array([-d[1], d[0]]))]
        P1 = N[np.argsort(N @ np.array([-d[1], d[0]]))]
        tilt = math.degrees(math.acos(min(1.0, abs(float(row_dir(P0) @ row_dir(P1))))))
        if abs(v @ d) < SAME and len(N) == len(O) and tilt < 3 and skew < 3:
            rep["as_they_were"] += 1
            continue
        out.append({"old": near, "bars": good, "z": z, "moved": float(v @ d), "tilt": tilt, "was": len(O), "way": d})
        laid.append(outline(good))
        moves.append(abs(float(v @ d)))
        turns.append(tilt)
        counts.append(len(N) - len(O))
    rep["laid"] = len(out) - rep["added"]
    if moves:
        rep.update(moved_median_m=round(float(np.median(moves)), 2), moved_most_m=round(max(moves), 2),
                   turned_over_5_deg=int((np.array(turns) > 5).sum()), other_number_of_bars=int((np.array(counts) != 0).sum()))
    return out, rep


def others(W, lab, line, todo, start, order, mid):
    """What is no line and lies under a new crossing: ({piece: way to move it or None}): a stop line or a row of give-way
    triangles moves back from the crossing, letters and arrows go as a whole."""
    out = {}
    for t in todo:
        new = outline(t["bars"])
        c, d = np.asarray(new.centroid.coords[0]), t["way"]
        near = [k for k in np.unique(lab[mid.query_ball_point(c, 14.0)]) if not line[k]]
        G = {k: shapely.union_all(shapely.polygons(W[order[start[k]:start[k + 1]]][:, :, :2])) for k in near
             if abs(W[order[start[k]], 0, 2] - t["z"]) < 1.5}
        near = list(G)
        if not near:
            continue
        near_by = [[G[a].distance(G[b]) < GROUP for b in near] for a in near]
        _, g = connected_components(np.array(near_by), directed=False)
        for j in range(g.max() + 1):
            ks = [k for k, q in zip(near, g) if q == j]
            u = shapely.union_all([G[k] for k in ks])
            if u.intersection(new).area < 0.02:
                continue
            P = (shapely.get_coordinates(u) - c) @ np.column_stack([d, [-d[1], d[0]]])
            v = None
            if np.ptp(P[:, 0]) < 1.6 and np.ptp(P[:, 1]) > 1.3 * np.ptp(P[:, 0]):
                Q = (shapely.get_coordinates(new) - c) @ d
                s = 1.0 if P[:, 0].mean() > 0 else -1.0
                go = (Q.max() + STOP_BEFORE - P[:, 0].min()) if s > 0 else (Q.min() - STOP_BEFORE - P[:, 0].max())
                v = go * d if abs(go) < 4.0 else None
            for k in ks:
                out[k] = v
    return out


def lines(W, todo, rows, S):
    """The white paint round the new crossings: (triangles, figures)."""
    rep = {"white_cut": 0, "white_longer": 0, "stop_lines_moved": 0, "signs_gone": 0}
    if not len(W) or not todo:
        return W, rep
    lab, _, width, length, _ = sl.strips(W)
    C = np.column_stack([np.bincount(lab, W[:, :, i].mean(1)) / np.bincount(lab) for i in (0, 1)])
    mid = cKDTree(W[:, :, :2].mean(1))
    shape, height = {}, {}                              # of the strips that change (a line may run from one crossing to the next)
    order = np.argsort(lab, kind="stable")
    start = np.searchsorted(lab[order], np.arange(lab.max() + 2))
    line = (width > sl.LINE_W[0]) & (width < sl.LINE_W[1])
    for k, v in others(W, lab, line, todo, start, order, mid).items():
        tri = order[start[k]:start[k + 1]]
        rep["stop_lines_moved" if v is not None else "signs_gone"] += 1
        shape[k] = shapely.Polygon() if v is None else shapely.affinity.translate(shapely.union_all(shapely.polygons(W[tri][:, :, :2])), *v)
        height[k] = float(W[tri, :, 2].mean())
    for t in todo:
        new = outline(t["bars"], CLEAR)
        old = shapely.union_all([outline([(c - rows[i]["way"] * rows[i]["length"] / 2, c + rows[i]["way"] * rows[i]["length"] / 2)
                                          for c in rows[i]["c"]], CLEAR) for i in t["old"]])
        c = np.asarray(new.centroid.coords[0])
        d = t["way"]
        near = np.unique(lab[mid.query_ball_point(c, 25.0)])
        for k in near:
            tri = order[start[k]:start[k + 1]]
            if not line[k]:
                continue
            z = float(W[tri, :, 2].mean())
            if abs(z - t["z"]) > 1.5:
                continue
            g = shape[k] if k in shape else shapely.union_all(shapely.polygons(W[tri][:, :, :2]))
            cut = g.intersects(new)
            if cut:
                g = g.difference(new)
                rep["white_cut"] += 1
            # a continuous line that ended at the old crossing goes on to the new one
            longer = []
            if length[k] > SOLID and not cut and t["old"] and g.distance(old) < 0.6:
                P = W[tri][:, :, :2].reshape(-1, 2)
                s = (P - c) @ d
                side = 1.0 if s.mean() > 0 else -1.0
                e = P[np.abs(s - (s.min() if side > 0 else s.max())) < 0.6]
                p = e.mean(0)
                ray = shapely.LineString([p, p - side * d * EXTEND])
                hit = ray.intersection(new)
                if not hit.is_empty:
                    q = p - side * d * shapely.Point(p).distance(hit)
                    if np.hypot(*(q - p)) > 0.3:
                        longer.append(shapely.LineString([p + side * d * 0.3, q]).buffer(width[k] / 2, cap_style="flat"))
                        rep["white_longer"] += 1
            if cut or longer:
                shape[k], height[k] = shapely.union_all([g, *longer]), z
    more = [sl.polygon_tris(g, height[k], S) for k, g in shape.items()]
    return np.concatenate([W[~np.isin(lab, list(shape))]] + more), rep


def lay(Y, W, crossings, S, on):
    """The paint again: (yellow triangles, white triangles, figures, the plan)."""
    lab, rows = old_rows(Y)
    todo, rep = plan(rows, crossings, on)
    if not todo:
        return Y, W, rep, todo
    gone = np.isin(lab, [p for t in todo for i in t["old"] for p in rows[i]["pieces"]])
    new = []
    for t in todo:
        for a, b in t["bars"]:
            new.append(sl.polygon_tris(shapely.LineString([a, b]).buffer(0.25, cap_style="flat"), t["z"], S))
    W, more = lines(W, todo, rows, S)
    return np.concatenate([Y[~gone]] + new), W, {**rep, **more}, todo


def zebra_photo_step(root, report=None, data=DATA):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    L = LevelShapes(zi, f"levels/{LEVEL_NAME}")
    mine, net, names = [], {}, {}
    for s in L.shapes:
        if s.group == sl.GROUP and sl.NET_SHAPE.search(s.file):
            mine.append(s.file)
            names.update({plain(m): m for m, _, _ in parts_of(zi.read(s.file), s.file)})
            for m, T in L.tris(s):
                net.setdefault(m, []).append(T)
    net = {m: np.concatenate(T) for m, T in net.items()}
    crossings = measured(data)
    rep = {"marking_shapes": len(mine)}
    if sl.YELLOW not in net or not crossings:
        print("zebra_photo: no crossings here", flush=True)
        return _done(rep, report, t0)
    lo, hi = net[sl.YELLOW].reshape(-1, 3)[:, :2].min(0) - 20, net[sl.YELLOW].reshape(-1, 3)[:, :2].max(0) + 20
    crossings = [c for c in crossings if lo[0] < c[0] < hi[0] and lo[1] < c[1] < hi[1]]
    faces = {}
    for s in L.shapes:
        if s.group == "roads/surfaces":
            for m, T in L.tris(s, keep=lambda m: m in ROAD_MATS or m in CARRIAGE_MATS):
                faces.setdefault(m, []).append(sl.flat_faces(T))
    paved, on = ([t for m in M for t in faces.get(m, []) if len(t)] for M in (faces, CARRIAGE_MATS))
    if not on:
        print("zebra_photo: no roads here", flush=True)
        return _done(rep, report, t0)
    S, on = TriSurface(np.concatenate(paved)), TriSurface(np.concatenate(on))
    none = np.zeros((0, 3, 3))
    Y, W, more, todo = lay(net[sl.YELLOW], net.get(sl.WHITE, none), crossings, S, on)
    rep.update(more)
    if not todo:
        return _done(rep, report, t0)
    net[sl.YELLOW] = Y
    if len(W):
        net[sl.WHITE] = W
    rows_name = f"{L.lv}/main/MissionGroup/{sl.GROUP}/items.level.json"
    rows = [json.loads(ln) for ln in zi.read(rows_name).decode("utf-8").splitlines() if ln.strip()]
    old, keep = {}, []
    for o in rows:
        m = re.search(r"/roads/markings_net_([-+]\d+)_([-+]\d+)\.c?dae$", o.get("shapeName", ""))
        if m:
            old[int(m.group(1)), int(m.group(2))] = o
        elif o.get("shapeName", "").lstrip("/") not in mine:
            keep.append(o)
    files, new = sl.shapes_of(L, zi, {names[m]: T for m, T in net.items()}, all(f.endswith(".cdae") for f in mine), old)
    parent = next((o["__parent"] for o in rows if "__parent" in o), "markings")
    for o in new:
        o["__parent"] = parent
    out = {f: None for f in mine if f not in files}
    out.update(files)
    out[rows_name] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep + new) + "\n").encode("utf-8")
    write_files(zi, out)
    return _done(rep, report, t0)


def _done(rep, report, t0):
    rep["seconds"] = round(time.time() - t0)
    print("zebra_photo:", json.dumps(rep), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    zebra_photo_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
