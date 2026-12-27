"""What still closes a road goes out of its lane: walls, fences, houses, tubs and stands (Ticino v3.9). Ticino zones only.

drive_check.py on the 87 zones of v3.8 (2026-12-26) found some 80 places where a garden wall of the survey, a house over a lane
of the village or the tubs of a shop stand across an AI road. Each has a reason of its own (a wall drawn over the entrance it
belongs to, a house dressed after buildings_mesh.passages opened it); this step looks at the result, on the finished level: where
the check finds a wall across a lane, or something low over it, a gate LANE m wide and CLEAR m high is cut out of what stands
there. Tubs, tables and stands go as a whole. The road itself, tunnels, bridges, stations and hand-made places stay as they are
(their folders are not in CUT or LOOSE), and so do paths. A second run finds nothing to cut.
    python lane_clear.py LEVELROOT [--level ti_1_0] [--report x.json]"""
import argparse, json, os, sys
import numpy as np
import shapely
import drive_check
import level_shapes as ls
import tilepool
import tunnel_passages as tp

LANE = (1.5, 2.2)           # m to each side of the line that are kept free: half the road, within these
KNEE = 0.30                 # m over the road from which the gate starts (kerbs and the paving stay)
SILL = 0.03                 # m ... in a house: its plinth stood 0.3 m high across the passage (Chiasso, ti_2_m3 12002, -16917)
CLEAR = 3.4                 # m over the road up to which it goes
MORE = 1.5                  # m along the road before and after the place
PLAIN = 2.7                 # m, least width of a road (paths stay as they are)
WHOLE = 6.0                 # m, a loose piece up to this size goes as a whole
RAIL = "/shapes/railway/"   # the side of an embankment beside its bridge lay over half the road (ti_m1_7 -4895, 52954): cut as wide as the
RAIL_LANE = (1.5, 6.0)      # road, half of it within these, and RAIL_MORE m before and after the place
RAIL_MORE = 8.0
CUT = ("/shapes/buildings/", "/shapes/walls/", "/shapes/fences/", RAIL)
LOOSE = ("/props/shopfronts/", "/props/street_life/")


def gates(events, objs, lane=LANE, more=MORE):
    """[(polygon, bottom, top)] of the lanes to clear, from the events of drive_check and the AI roads."""
    out = []
    for e in events:
        if e["kind"] not in ("wall", "low") or e["width"] < PLAIN:
            continue
        for o in objs:
            if o.get("name") != e["road"]:
                continue
            S = drive_check.stations([o])
            d = np.linalg.norm(S[:, :2] - e["at"][:2], axis=1) if len(S) else np.zeros(0)
            if not len(d) or d.min() > 1.0:
                continue
            i = int(d.argmin())
            n = int(np.ceil((e["length"] + more) / drive_check.STEP))
            P = S[max(0, i - n):i + n + 1]
            if len(P) < 2:
                continue
            band = shapely.LineString(P[:, :2]).buffer(float(np.clip(e["width"] / 2, *lane)), cap_style="flat", join_style="mitre")
            out.append((band, float(P[:, 2].min()) + KNEE, float(P[:, 2].max()) + CLEAR))
            break
    return out


def pieces(W, T):
    """The number of the connected piece of every face (corners at one place are one)."""
    import scipy.sparse as sp
    _, w = np.unique(np.round(W, 3), axis=0, return_inverse=True)
    F = w.ravel()[T]
    n = int(F.max()) + 1
    g = sp.coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    return sp.csgraph.connected_components(g, directed=False)[1][F[:, 0]]


def without(boxes, tree):
    """The change of level_shapes.mended: the loose pieces that reach into a gate go; larger ones are cut."""
    cut = tp.opened(boxes, tree)

    def change(W, T, M, finest, N, U):
        X = W[T]
        lo, hi = X.min(1), X.max(1)
        f, b = tree.query(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0] + 1e-6, hi[:, 1] + 1e-6), predicate="intersects")
        if not len(f):
            return None
        zb, zt = np.array([q[1] for q in boxes]), np.array([q[2] for q in boxes])
        f = np.unique(f[(hi[f, 2] > zb[b]) & (lo[f, 2] < zt[b])])
        if not len(f):
            return None
        c = pieces(W, T)
        for k in np.unique(c[f]):
            m = c == k
            if np.linalg.norm(hi[m].max(0) - lo[m].min(0)) > WHOLE:
                return cut(W, T, M, finest, N, U)
        return np.zeros(len(W)), None, ~np.isin(c, c[f]), None
    return change


def clear_level(zi, lv):
    """({file: new bytes}, report) of the shapes that stand in a lane of the level."""
    names = [n for n in zi.NameToInfo if n.startswith(f"{lv}/main/") and n.endswith("items.level.json")]
    rows = {n: ls.read_rows(zi, n) for n in names}
    roads = [o for n in names if "/MissionGroup/AIRoads/" in n for o in rows[n]
             if o.get("class") == "DecalRoad" and len(o.get("nodes", [])) > 1]
    events = drive_check.check(zi, lv)["events"]
    boxes = gates(events, roads)
    if not boxes:
        return {}, {"gates": 0, "shapes": []}
    wide = gates(events, roads, RAIL_LANE, RAIL_MORE)
    tree, wide_tree = (shapely.STRtree([b[0] for b in q]) for q in (boxes, wide))
    place = {}
    for n in names:
        for o in rows[n]:
            f = o.get("shapeName", "").lstrip("/")
            if o.get("class") == "TSStatic" and any(g in f for g in CUT + LOOSE) and f in zi.NameToInfo:
                place.setdefault(f, []).append(o)

    low = [(p, b - KNEE + SILL, t) for p, b, t in boxes]

    def work(a):
        f, o = a
        gate = low if "/shapes/buildings/" in f else boxes
        s = ls.Shape(f, o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", None, None)
        if s.rot is not None and not np.allclose(s.rot, np.eye(3)):
            return f, None
        if RAIL in f:
            return f, ls.mended(zi, s, tp.opened(wide, wide_tree))
        return f, ls.mended(zi, s, without(gate, tree) if any(g in f for g in LOOSE) else tp.opened(gate, tree))
    todo = [(f, r[0]) for f, r in sorted(place.items()) if len(r) == 1]
    out = {f: b for f, b in tilepool.pmap(work, todo, tilepool.level_workers(zi), chunksize=4, label="lane_clear") if b}
    return out, {"gates": len(boxes), "at": [[round(v) for v in b[0].centroid.coords[0]] for b in boxes],
                 "shapes": sorted(f.rsplit("/", 1)[-1] for f in out)}


def lane_clear_step(root, report=None, level=None):
    """Finish step: the lanes of the level in `root` cleared of what stands across them."""
    import bng
    from config import LEVEL_NAME
    zi = bng.LevelFiles(root)
    out, res = clear_level(zi, f"levels/{level or LEVEL_NAME}")
    ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(res, f, indent=1)
    print("lane_clear:", json.dumps(res), flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    a = ap.parse_args()
    lane_clear_step(os.path.abspath(a.root), a.report, a.level)
    sys.exit(0)
