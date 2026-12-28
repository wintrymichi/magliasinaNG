"""No house stands out of the road deck above it (Ticino, 2026-12-28). Ticino zones only.

Two flat roofs under the viaduct of the A2 at Balerna (ti_1_m2 10980, -16290) stood 0.1 to 1.1 m out of the asphalt, with their
parapets and vents: the heights of the houses and of the deck come from two surveys. This step looks at the finished level: where
a face of a house lies over a deck that is AIR m above the ground, the whole house (walls, windows, relief, details, collision,
its far versions) is squeezed in height from its foot, so that its highest point under the deck stays ROOM m below the slab.
A house that stands beside the deck and only reaches over its edge with a corner (less than UNDER of its roof) steps aside
instead: its points over the deck go to ROOM m beside the edge. What neither can put right (a corner more than DEEP m over the
deck, a house that would lose more than 1 - LEAST of its height) stays, and the report names it. Only bridges count (their
parapets are near), and only roofs up to LOW m over the asphalt: a higher house stands beside the bridge or across it, that is
lane_clear's work. A second run finds nothing to do.
    python under_decks.py LEVELROOT [--level ti_1_m2] [--report x.json]"""
import argparse, json, os
import numpy as np
import shapely
from scipy.spatial import cKDTree
import level_shapes as ls
import tilepool
from lane_clear import pieces

SLAB = 0.6             # m of the deck (bridges.SLAB)
ROOM = 0.3             # m between the slab and the highest point of the house
SHOWS = 0.3            # m under the asphalt from which a house counts as standing in the deck
AIR = 2.5              # m from the ground to the deck, at least
GRID = 0.5             # m between the points of the deck that are looked at
AREA = 1.0             # m2 of a deck a house stands out of, at least (an eave over the edge of a road is none)
LEAST = 0.6            # a house keeps at least this part of its height
UNDER = 0.3            # part of the roofs of a house that is under the deck, at least, for a house that stands under it
DEEP = 3.0             # m a corner of a house beside the deck may reach over it
LOW = 3.0              # m a roof stands out of the deck, at most
BRIDGE = 25.0          # m from the parapet of a bridge to a point of its deck, at most
PARAPET = "bridge_parapet"
BLOCK = 3000.0         # m2 of touching roofs from which a block of houses is not followed any further
JOIN = 0.3             # m between two roofs of one house
REACH = 1.8            # m that balconies, gutters and sills stand out of the roof
MARGIN = 60.0          # m round a deck in which the houses are looked at
HOUSES = "/shapes/buildings/"
ROADS = "/shapes/roads/"
PAVED = ("asphalt", "gravel", "sidewalk", "cobble", "sett")
NOT_PAVED = ("wear", "mark", "paint")


def deck_points(T, ground):
    """(n, 3) the points of a GRID m grid on the flat faces T (k, 3, 3) of the roads that are AIR m over the ground."""
    c = T.mean(1)
    T = T[c[:, 2] - ground(c[:, 0], c[:, 1]) > AIR - 0.5]
    if not len(T):
        return np.zeros((0, 3))
    lo, hi = np.floor(T[:, :, :2].min(1) / GRID).astype(np.int64), np.floor(T[:, :, :2].max(1) / GRID).astype(np.int64)
    n = hi - lo + 1
    cnt = n[:, 0] * n[:, 1]
    f = np.repeat(np.arange(len(T)), cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    P = np.unique(np.c_[lo[f, 0] + k % n[f, 0], lo[f, 1] + k // n[f, 0]], axis=0) * GRID
    p, _, z = heights_on(P, T)
    ok = z - ground(P[p, 0], P[p, 1]) > AIR
    return np.unique(np.round(np.c_[P[p[ok]], z[ok]], 2), axis=0)


def heights_on(P, T):
    """(point, face, height of the face there) for every face of T under or over a point of P (n, 2)."""
    p, t = ls.pairs(np.c_[P, np.zeros(len(P))], T, 0.0)
    q = T[t]
    e, f, r = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], P[p] - q[:, 0, :2]
    d = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    u, v = (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]) / d, (e[:, 0] * r[:, 1] - e[:, 1] * r[:, 0]) / d
    return p, t, q[:, 0, 2] + u * e[:, 2] + v * f[:, 2]


def flat_union(T):
    """The faces T (k, 3, 3) seen from above."""
    T = T[np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]) > 1e-4]
    return shapely.union_all(shapely.polygons(T[:, :, :2]).tolist(), grid_size=0.001) if len(T) else shapely.Polygon()


def changes(decks, D, T, part, ground):
    """What to do with the houses. decks (n, 3): points of the decks; D (m, 3, 3): their faces; T (k, 3, 3): the faces of the
    houses, part (k,): the piece of each. ([dict(roof=polygon, others=polygon, foot=z, part=factor or None, band=polygon or
    None, at, over)], [the houses that stay])."""
    p, t, z = heights_on(decks[:, :2], T)
    hit = z > decks[p, 2] - SHOWS
    if not hit.any():
        return [], []
    order = np.argsort(part, kind="stable")
    first = np.r_[np.searchsorted(part[order], np.arange(part.max() + 2))]
    lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1)
    tree = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))
    roofs = {}                                               # piece -> its place from above

    def roof(k):
        if k not in roofs:
            roofs[k] = flat_union(T[order[first[k]:first[k + 1]]])
        return roofs[k]

    def near(shape, r):
        return [int(j) for j in np.unique(part[tree.query(shape, predicate="dwithin", distance=r)]) if not roof(j).is_empty]
    out, stay, seen = [], [], set()
    for k in np.unique(part[t[hit]]).tolist():
        if k in seen or roof(k).is_empty:
            continue
        house, new, m2 = {k}, [k], roof(k).area              # the roofs that touch: one house
        while new and m2 < BLOCK:
            nb = {j for q in new for j in near(roof(q), JOIN)} - house
            house |= nb
            new = list(nb)
            m2 += sum(roof(j).area for j in nb)
        q = hit & np.isin(part[t], list(house))
        under = len(np.unique(p[q])) * GRID ** 2
        shape = shapely.union_all([roof(j) for j in house])
        below = under >= UNDER * shape.area
        if not below:                                        # only the walls and roofs that reach over the edge step aside
            house = set(np.unique(part[t[q]]).tolist())
            shape = shapely.union_all([roof(j) for j in house])
        seen |= house
        if under < AREA or shape.is_empty:
            continue
        c = np.concatenate([T[order[first[j]:first[j + 1]]] for j in house]).reshape(-1, 3)
        foot = float(np.min(ground(c[:, 0], c[:, 1])))
        zd = decks[p[q], 2]
        s = float(((zd - SLAB - ROOM - foot) / (z[q] - foot)).min())
        j = int(np.argmax(z[q] - zd))
        if z[q][j] - zd[j] > LOW:
            continue
        e = dict(at=[round(float(v), 1) for v in decks[p[q]][j]], over=round(float((z[q] - zd).max()), 2), foot=round(foot, 2),
                 m2=round(shape.area), under_m2=round(under), part=None, band=None)
        if below:
            e["part"] = round(s, 3) if s >= LEAST else None
        else:                                                # the deck beside the house, and how far it reaches over it
            d = D[(np.abs(D[:, :, 2].mean(1) - zd[j]) < 2.0) & (D[:, :, :2].max(1) >= np.array(shape.bounds[:2]) - 5).all(1)
                  & (D[:, :, :2].min(1) <= np.array(shape.bounds[2:]) + 5).all(1)]
            band = flat_union(d).buffer(ROOM)
            deep = float(shapely.distance(band.boundary, shapely.points(decks[p[q], :2])).max())
            e["deep"] = round(deep, 1)
            e["band"] = band if deep <= DEEP + ROOM else None
        if e["part"] is None and e["band"] is None:
            stay.append(dict(e, part=round(s, 3)))
            continue
        rest = [roof(j) for j in near(shape, 2 * REACH) if j not in house]
        out.append(dict(e, roof=shape, others=shapely.union_all(rest) if rest else shapely.Polygon()))
    return out, stay


def put_right(houses):
    """The change of level_shapes.moved: the points of a house go down towards its foot, or off the deck."""
    def change(W, finest, N, U):
        D = np.zeros((len(W), 3))
        for h in houses:
            x0, y0, x1, y1 = h["roof"].bounds
            k = np.flatnonzero((W[:, 0] > x0 - REACH) & (W[:, 0] < x1 + REACH) & (W[:, 1] > y0 - REACH) & (W[:, 1] < y1 + REACH))
            q = shapely.points(W[k, :2])
            d = shapely.distance(h["roof"], q)
            far = shapely.distance(h["others"], q) if not h["others"].is_empty else np.full(len(k), np.inf)
            mine = (d < 0.02) | ((d < REACH) & (d < far))
            if h["part"] is not None:
                k = k[mine & (W[k, 2] > h["foot"])]
                D[k, 2] = (W[k, 2] - h["foot"]) * (h["part"] - 1.0)
            else:
                mine &= shapely.contains(h["band"], q)
                if mine.any():
                    to = shapely.get_point(shapely.shortest_line(q[mine], h["band"].boundary), 1)
                    D[k[mine], :2] = shapely.get_coordinates(to) - W[k[mine], :2]
        return D
    return change


def under_level(zi, lv):
    """({file: new bytes}, report) of the houses of the level that stand out of a deck."""
    rows = []
    for n in zi.NameToInfo:
        if n.startswith(f"{lv}/main/") and n.endswith("items.level.json"):
            for o in ls.read_rows(zi, n):
                f = o.get("shapeName", "").lstrip("/")
                if o.get("class") == "TSStatic" and (HOUSES in f or ROADS in f) and f in zi.NameToInfo:
                    rows.append(ls.Shape(f, o.get("position"), o.get("rotationMatrix"), o.get("scale"), "", None, None))
    ter = ls.Terrain(zi, lv)

    def paved(s):
        if ls.COLLISION.search(s.file):
            return None
        out, par = [], [np.zeros((0, 2))]
        for mat, V, T in ls.parts_of(zi.read(s.file), s.file):
            if len(T) and PARAPET in mat:
                par.append(np.unique(np.round(s.world(V)[np.unique(T)][:, :2]), axis=0))
            if len(T) and any(w in mat for w in PAVED) and not any(w in mat for w in NOT_PAVED):
                t = s.world(V)[T]
                out.append(t[np.abs(ls.normals_of(t)[:, 2]) > 0.5])
        out = np.concatenate(out) if out else np.zeros((0, 3, 3))
        c = out.mean(1)
        return deck_points(out, ter.at), out[c[:, 2] - ter.at(c[:, 0], c[:, 1]) > 0.5], np.concatenate(par)
    n = tilepool.level_workers(zi)
    decks = [d for d in tilepool.pmap(paved, [s for s in rows if ROADS in s.file], n, chunksize=8, label="under_decks") if d is not None]
    decks, D, par = (np.concatenate([d[i] for d in decks]) for i in range(3)) if decks else (np.zeros((0, 3)),) * 3
    if len(decks) and len(par):                              # the length of a bridge has a parapet every few metres
        decks = decks[cKDTree(par).query(decks[:, :2], distance_upper_bound=BRIDGE)[0] < BRIDGE]
    if not len(decks) or not len(par):
        return {}, {"houses": [], "stay": []}
    cells = shapely.union_all([shapely.box(*(c * 32.0), *(c * 32.0 + 32.0)) for c in np.unique(np.floor(decks[:, :2] / 32.0), axis=0)]).buffer(MARGIN)
    shapely.prepare(cells)

    def faces(s):
        if ls.COLLISION.search(s.file) or s.rot is not None and not np.allclose(s.rot, np.eye(3)):
            return None
        out = []
        for _, V, T in ls.parts_of(zi.read(s.file), s.file):
            if len(T):
                t = s.world(V)[T]
                out.append(t[shapely.intersects_xy(cells, *t.mean(1)[:, :2].T)])
        t = np.concatenate(out) if out else np.zeros((0, 3, 3))
        return t if len(t) else None
    houses = [s for s in rows if HOUSES in s.file]
    T = [t for t in tilepool.pmap(faces, houses, n, chunksize=8, label="under_decks") if t is not None]
    if not T:
        return {}, {"houses": [], "stay": []}
    T = np.concatenate(T)
    todo, stay = changes(decks, D, T, pieces(T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3)), ter.at)
    rep = {"houses": [{k: v for k, v in h.items() if k not in ("roof", "others", "band")} for h in todo], "stay": stay}
    if not todo:
        return {}, rep
    change = put_right(todo)

    def work(s):
        return s.file, ls.moved(zi, s, change) if s.rot is None or np.allclose(s.rot, np.eye(3)) else None
    out = {f: b for f, b in tilepool.pmap(work, houses, n, chunksize=8, label="under_decks") if b}
    rep["shapes"] = sorted(f.rsplit("/", 1)[-1] for f in out)
    return out, rep


def under_decks_step(root, report=None, level=None):
    """Finish step: the houses under the road decks of the level in `root` kept below them."""
    import bng
    from config import LEVEL_NAME
    zi = bng.LevelFiles(root)
    out, res = under_level(zi, f"levels/{level or LEVEL_NAME}")
    ls.write_files(zi, out)
    if report:
        with open(report, "w") as f:
            json.dump(res, f, indent=1)
    print("under_decks:", json.dumps(res), flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    a = ap.parse_args()
    under_decks_step(os.path.abspath(a.root), a.report, a.level)
