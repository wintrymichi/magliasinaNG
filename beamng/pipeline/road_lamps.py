"""Street lamps along the main roads that have none (2027-01-01). Ticino zones only, after every step that moves a road, a pavement or the ground.

The lamps of a zone are those of OpenStreetMap (props_osm) and of the rule for villages (lamps, photo_details): a main road with
houses on one side only, beside the railway or between two villages stayed dark, where the real one has a row of tall lamps
(michi, 2027-01-01, three photos: Cappella Agnuzzo, Magliaso - Ponte Tresa).

Which roads: the AI roads of drivability MAIN and more, slower than FAST, outside tunnels. A point of one is lit
- where OpenStreetMap says so (dati/osm_lit.json.gz, lit=yes), and not where it says lit=no;
- elsewhere where BUILT[1] buildings of the register stand within BUILT[0] m;
- and between two lit points of the same way that are at most BRIDGE m apart;
- and in the places of dati/lamp_places.json, read off photos.
A lit point without a lamp within GAP m gets one, the next after SPACING m, on the side of the last one: LATERAL m beyond the edge of
the carriageway, or further out behind a guard rail, free of houses, walls, tracks, trees and furniture.
The lamp is the one of the other steps, TALL times as high, among the forest items where forest_props has put them, with a light of
props.lamp_light. The street lamps were all sodium orange; in reality a village has changed to white LEDs or has not. So every village
(a place where the houses stand closest, VILLAGE m apart at least) has one colour for all its lamps, white in WHITE_PART of them, the
same in every zone, and the places of lamp_places.json have the one of their photo.

Petrol stations were dark at night. Under every canopy hang lights, one each HANG m, and every price board has one of its own (a range
under SIGN_RANGE + 1 m tells the game that it is a sign: it shines to all sides there). A second run of the step finds nothing to do.
    python road_lamps.py LEVELROOT [--level ti_1_0] [--report x.json] [--dry]"""
import argparse, gzip, json, math, os, re, time, zlib
import numpy as np
from scipy.spatial import cKDTree
import bng
import lamps as pl
import level_shapes as ls
import props
import road_mesh

MAIN, FAST = 0.9, 23.0          # drivability; m/s: nothing faster (motorways are dark)
MIN_W = 5.5                     # m, a road of two lanes
BUILT = (100.0, 4)              # m, buildings of at least MIN_AREA
MIN_AREA = 40
BRIDGE = 400.0                  # m
GAP, SPACING = 42.0, 34.0       # m
JUNCTION = 8.0                  # m from the axis of another road
LATERAL = (0.6, 1.1, 1.7, 2.4)  # m beyond the edge, tried in this order
TALL = 1.2                      # 10.5 m to the head
COLOURS = {"sodium": ([1.0, 0.615, 0.344, 1.0], "3845"), "white": ([1.0, 0.87, 0.70, 1.0], "4000"), "cold": ([0.90, 0.95, 1.0, 1.0], "5500")}
VILLAGE, WHITE_PART = 900.0, 0.6
HANG, CANOPY_RANGE, SIGN_RANGE = 9.0, 17.0, 12.0
STATION = re.compile(r"^props/(benzinai|fuel|distributori)")
PLACES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "lamp_places.json")
LIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "osm_lit.json.gz")
ITEM = "prop_italy_light_single"
CARRIAGEWAY = re.compile(r"^mp_road_(?!wall)")
SOLID = re.compile(r"^(buildings|walls|railway|landmarks)")
FURNITURE = re.compile(r"^(props|roads/(guardrails|fences))")
RING = 0.35 * np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]])


def lit_by_rule(P, T, buildings, said=None):
    """Which points (n, 2) of one or more roads, with their directions T, are lit. said: 1 lit=yes, 0 lit=no, -1 unknown, for each."""
    said = np.full(len(P), -1) if said is None else said
    core = buildings.query_ball_point(P, BUILT[0], return_length=True) >= BUILT[1] if buildings is not None else np.zeros(len(P), bool)
    core = (core | (said == 1)) & (said != 0)
    out = core.copy()
    if core.any():
        C = P[core]
        tree = cKDTree(C)
        rest = np.flatnonzero(~core & (said != 0))
        for i, near in zip(rest, tree.query_ball_point(P[rest], BRIDGE)):
            if near:
                d = C[near] - P[i]
                r = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
                c = (d @ T[i]) / r
                out[i] = r[c > 0.85].min(initial=np.inf) + r[c < -0.85].min(initial=np.inf) <= BRIDGE
    return out


class Colours:
    """The colour of the street lamps at a place."""

    def __init__(self, houses, places=()):
        self.places = places
        c = np.floor(houses / 200.0).astype(int)
        cells, n = np.unique(c, axis=0, return_counts=True)
        at = {tuple(k): v for k, v in zip(cells.tolist(), n)}
        near = [sum(at.get((x + i, y + j), 0) for i in (-1, 0, 1) for j in (-1, 0, 1)) for x, y in cells.tolist()]
        seeds = []
        for k in sorted(range(len(cells)), key=lambda k: (-near[k], cells[k][0], cells[k][1])):
            p = (cells[k] + 0.5) * 200.0
            if near[k] < 12:
                break
            if all(abs(p[0] - q[0]) > VILLAGE or abs(p[1] - q[1]) > VILLAGE or math.dist(p, q) > VILLAGE for q in seeds):
                seeds.append((float(p[0]), float(p[1])))
        self.seeds = seeds
        self.tree = cKDTree(seeds) if seeds else None

    def at(self, x, y):
        for p in self.places:
            a, b, c, d = p["box"]
            if a <= x <= c and b <= y <= d:
                return p["colour"]
        if self.tree is None:
            return "sodium"
        s = self.seeds[self.tree.query((x, y))[1]]
        return "white" if zlib.crc32(b"%d,%d" % s) / 2 ** 32 < WHITE_PART else "sodium"


def said_by_osm(P, T, box, path=LIT):
    """1, 0 or -1 for each point: lit=yes, lit=no or nothing on the road of OpenStreetMap that runs there."""
    out = np.full(len(P), -1)
    if not os.path.exists(path):
        return out
    Q, D, L = [], [], []
    for w in json.load(gzip.open(path))["roads"]:
        xy = np.asarray(w["xy"], float)
        if xy[:, 0].max() < box[0] or xy[:, 1].max() < box[1] or xy[:, 0].min() > box[2] or xy[:, 1].min() > box[3]:
            continue
        s = pl.sample(np.c_[xy, np.zeros((len(xy), 2))], 4.0)
        if s is not None:
            Q.append(s[0][:, :2]), D.append(s[1]), L.append(np.full(len(s[0]), int(w["lit"])))
    if not Q:
        return out
    Q, D, L = np.concatenate(Q), np.concatenate(D), np.concatenate(L)
    d, j = cKDTree(Q).query(P, k=4, distance_upper_bound=12.0)
    for k in range(4):
        ok = np.isfinite(d[:, k]) & (out < 0)
        i = np.flatnonzero(ok)
        same = np.abs((D[j[i, k]] * T[i]).sum(1)) > 0.8
        out[i[same]] = L[j[i[same], k]]
    return out


class Places:
    """What stands within REACH of the points P: carriageways, other ground, solid things and furniture."""
    REACH = 12.0

    def __init__(self, zi, lv, P):
        shapes = ls.LevelShapes(zi, lv)
        self.ter = ls.Terrain(zi, lv)
        tree = cKDTree(P)
        kinds, pts = {"road": [], "ground": [], "solid": []}, []
        for s in shapes.shapes:
            g = s.group
            solid, furniture = SOLID.match(g), FURNITURE.match(g)
            if not (solid or furniture or g.startswith("roads/")) or g.startswith("roads/markings") or "backfill" in s.file:
                continue
            b = shapes.bounds(s)
            if b is None:
                continue
            mid, half = (b[0] + b[1]) / 2, (b[1] - b[0]) / 2
            if tree.query(mid[:2], distance_upper_bound=self.REACH + math.hypot(half[0], half[1]))[0] == np.inf:
                continue
            for mat, t in shapes.tris(s):
                c = t[:, :, :2].mean(1)
                r = np.linalg.norm(t[:, :, :2] - c[:, None], axis=2).max(1)
                t = t[tree.query(c)[0] < self.REACH + r]
                if not len(t):
                    continue
                if furniture:
                    pts.append(self.along(t))
                    continue
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                up = n[:, 2] > 0.3 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
                if solid:
                    kinds["solid"].append(t[up])
                    pts.append(self.along(t[~up]))              # fronts and faces of walls
                else:
                    kinds["road" if CARRIAGEWAY.match(mat) else "ground"].append(t[up])
        empty = np.zeros((0, 3, 3))
        self.road, self.ground, self.solid = (road_mesh.TriSurface(np.concatenate(kinds[k] or [empty])) for k in ("road", "ground", "solid"))
        pre = f"{lv}/main/MissionGroup/"
        for f in zi.namelist():
            if f.startswith(pre + "props/") and f.endswith("items.level.json"):
                pts.append(np.array([o["position"][:2] for o in ls.read_rows(zi, f) if o.get("class") == "TSStatic" and "position" in o]
                                    or np.zeros((0, 2)), float))
            elif f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json"):
                pts.append(np.array([o["pos"][:2] for o in ls.read_rows(zi, f)] or np.zeros((0, 2)), float))
        pts = np.unique(np.round(np.concatenate(pts or [np.zeros((0, 2))]), 1), axis=0)
        self.things = cKDTree(pts)

    @staticmethod
    def along(t):
        """Points on the edges of triangles, 0.5 m apart at most for what matters here."""
        a = t[:, :, :2]
        out = [a.reshape(-1, 2)]
        for k in range(3):
            p, q = a[:, k], a[:, (k + 1) % 3]
            n = np.minimum(np.ceil(np.hypot(*(q - p).T) / 0.5), 60).astype(int)
            for m in np.unique(n[n > 1]):
                w = (np.arange(1, m) / m)[None, :, None]
                i = n == m
                out.append((p[i, None] * (1 - w) + q[i, None] * w).reshape(-1, 2))
        return np.unique(np.round(np.concatenate(out), 1), axis=0)

    def spot(self, c, t, w, side, why):
        """(x, y, z, heading of the arm) of a lamp beside the point c of a road w wide, on its right (side 1) or left (-1), or None."""
        n = side * np.array([t[1], -t[0]])
        d = np.arange(0.5, w / 2 + 6.0, 0.25)
        Q = c[:2] + d[:, None] * n
        h = self.road.height(Q[:, 0], Q[:, 1], "near", np.full(len(d), c[2]))
        on = np.abs(h - c[2]) < 1.5
        off = np.flatnonzero(~on)
        edge = d[off[0] - 1] if len(off) and off[0] else w / 2       # the first place off the carriageway
        for out in LATERAL:
            p = c[:2] + (edge + out) * n
            ring = p + RING
            hr = self.road.height(ring[:, 0], ring[:, 1], "near", np.full(5, c[2]))
            if (np.abs(hr - c[2]) < 4.0).any():
                why["road"] += 1
                continue
            z = float(self.ter.at(p[:1], p[1:])[0])
            zg = self.ground.height(p[:1], p[1:], "near", np.array([c[2]]))[0]
            if abs(zg - c[2]) < 1.0:
                z = float(zg)
            if not -0.8 - 0.3 * out <= z - c[2] <= 0.5 + 0.3 * out:
                why["height"] += 1
                continue
            e = p + pl.ROOF_CLEAR * pl.EAVES
            if np.isfinite(self.solid.height(e[:, 0], e[:, 1], "high")).any():
                why["solid"] += 1
                continue
            if self.things.query(p)[0] < 0.7:
                why["things"] += 1
                continue
            return float(p[0]), float(p[1]), z, math.atan2(-n[1], -n[0])
        return None


def station_lights(shapes, ter):
    """[(x, y, z, range)]: the lights under the canopies and at the price boards of the petrol stations."""
    out = []
    for s in shapes.select(lambda s: STATION.match(s.group)):
        names = [m for m in shapes.materials(s) if re.search(r"_(ceiling|atlas|totem)$", m)]
        if not names:
            continue
        for mat, t in shapes.tris(s, lambda m: m in names):
            if mat.endswith("_ceiling"):
                a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
                P = t[a > 0.5]
                if not len(P):
                    continue
                lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
                top = road_mesh.TriSurface(P)
                n = np.maximum(np.round((hi - lo)[:2] / HANG), 1).astype(int)
                for i in range(n[0]):
                    for j in range(n[1]):
                        x, y = lo[:2] + (np.array([i, j]) + 0.5) / n * (hi - lo)[:2]
                        z = top.height([x], [y], "low")[0]
                        if np.isfinite(z):
                            out.append((float(x), float(y), float(z) - 0.25, CANOPY_RANGE))
            else:
                # the boards: pieces of the picture that stand upright, high and narrow
                c = t.mean(1)[:, :2]
                left = np.ones(len(t), bool)
                while left.any():
                    one = np.zeros(len(t), bool)
                    one[np.flatnonzero(left)[0]] = True
                    while True:
                        more = left & (cKDTree(c[one]).query(c)[0] < 1.2)
                        if (more == one).all():
                            break
                        one = more
                    left &= ~one
                    P = t[one].reshape(-1, 3)
                    lo, hi = P.min(0), P.max(0)
                    if hi[2] - lo[2] >= 2.0 and math.hypot(*(hi - lo)[:2]) < 3.5 and hi[2] - ter.at(P[:1, 0], P[:1, 1])[0] > 3.5:
                        out.append((float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float(hi[2]) + 0.2, SIGN_RANGE))
    return out


def light_of(x, y, z, th, colour):
    a, h = pl.HEAD[0] * TALL, pl.HEAD[1] * TALL
    o = props.lamp_light(round(x + a * math.cos(th), 3), round(y + a * math.sin(th), 3), round(z + h - 0.35, 3))
    o.update(color=COLOURS[colour][0], colorTemperatureKelvin=COLOURS[colour][1], __parent="street_lights")
    return o


def road_lamps_step(root, report=None, level=None, dry=False):
    from config import LEVEL_NAME, ZONE
    import building_register
    from building_register import Register
    t0 = time.time()
    level = level or LEVEL_NAME
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    core = ZONE["core_local"] if ZONE else None
    pre = f"{lv}/main/MissionGroup/"
    lights_f, forest_f = f"{pre}props/street_lights/items.level.json", f"{lv}/forest/{ITEM}.forest4.json"
    rep = {"main_m": 0, "lit_m": 0, "dark_before_m": 0, "dark_after_m": 0, "new": 0, "no_place": 0,
           "why": {"road": 0, "height": 0, "solid": 0, "things": 0}, "coloured": 0, "lamps": []}
    with open(PLACES, encoding="utf-8") as f:
        places = json.load(f)["places"]
    R = Register()
    houses = R.P[np.load(building_register.FILE)["area"] >= MIN_AREA]
    colours = Colours(houses, places)
    have = [o["position"][:2] for f in zi.namelist() if f.startswith(pre) and f.endswith("items.level.json")
            for o in ls.read_rows(zi, f) if o.get("class") in ("SpotLight", "PointLight") and "nightLight" in o and "position" in o]
    have += [o["pos"][:2] for o in ls.read_rows(zi, forest_f)] if forest_f in zi.NameToInfo else []
    have = np.array(have, float).reshape(-1, 2)

    roads, S = [], []
    for f in zi.namelist():
        if f.startswith(pre + "AIRoads") and f.endswith("items.level.json"):
            for o in ls.read_rows(zi, f):
                if o.get("class") == "DecalRoad" and len(o.get("nodes") or ()) > 1:
                    s = pl.sample(o["nodes"], 2.0)
                    if s is not None:
                        roads.append(o), S.append(s)
    if not S:
        return rep
    ids = np.concatenate([np.full(len(s[0]), i) for i, s in enumerate(S)])
    P, T, W = (np.concatenate([s[k] for s in S]) for k in range(3))
    D = np.concatenate([s[3] for s in S])
    num = lambda o, k, d: float(o.get(k) or d)
    main = np.array([num(o, "drivability", 1) >= MAIN and num(o, "speedLimit", 13.9) < FAST and "tunnel" not in str(o.get("__parent"))
                     and "tunnel" not in str(o.get("name")) for o in roads])[ids]
    one = np.array([bool(o.get("oneWay")) for o in roads])[ids]
    main &= (W >= MIN_W) | one
    main &= ~((P[:, 2] < 0) | ~np.isfinite(P[:, 2]))
    if core:
        main &= (P[:, 0] >= core[0]) & (P[:, 1] >= core[1]) & (P[:, 0] <= core[2]) & (P[:, 1] <= core[3])
    I = np.flatnonzero(main)
    said = said_by_osm(P[I, :2], T[I], (*P[I, :2].min(0), *P[I, :2].max(0))) if len(I) else np.zeros(0, int)
    for p in places:
        a, b, c, d = p["box"]
        if p["lit"]:
            said[(P[I, 0] >= a) & (P[I, 0] <= c) & (P[I, 1] >= b) & (P[I, 1] <= d)] = 1
    lit = np.zeros(len(P), bool)
    if len(I):
        lit[I] = lit_by_rule(P[I, :2], T[I], cKDTree(houses), said)
    far = lambda lamps, q: (cKDTree(lamps).query(q)[0] if len(lamps) and len(q) else np.full(len(q), np.inf)) > GAP
    L = np.flatnonzero(lit)
    rep.update(main_m=2 * len(I), lit_m=2 * len(L), dark_before_m=2 * int(far(have, P[L, :2]).sum()))

    dark = L[far(have, P[L, :2])]
    if len(dark):
        place = Places(zi, lv, P[dark, :2])
        axes = cKDTree(P[:, :2])
        lamps = [tuple(h) for h in have]
        last = {}                                           # the side of the last lamp of a road
        grid = {}
        cell = lambda q: (int(q[0] // GAP), int(q[1] // GAP))
        for h in lamps:
            grid.setdefault(cell(h), []).append(h)

        def nearest(q):
            a, b = cell(q)
            return min((math.dist(q, h) for i in (-1, 0, 1) for j in (-1, 0, 1) for h in grid.get((a + i, b + j), ())), default=np.inf)
        side, prev, next_s = 1, None, 0.0
        for i in dark:
            if prev != ids[i]:
                prev, next_s = ids[i], -1.0
                near = last and min(last, key=lambda k: math.dist(k, P[i, :2]))
                # the same side as the row that ends here, seen in this road's direction
                side = 1
                if near and math.dist(near, P[i, :2]) < 90:
                    v = np.subtract(near, P[i, :2])
                    side = 1 if v @ np.array([T[i][1], -T[i][0]]) >= 0 else -1
            if D[i] < next_s or nearest(P[i, :2]) < SPACING:
                continue
            near = axes.query_ball_point(P[i, :2], JUNCTION)
            if any(ids[k] != ids[i] and abs(T[k] @ T[i]) < 0.9 for k in near):
                continue
            r = place.spot(P[i], T[i], W[i], side, rep["why"]) or place.spot(P[i], T[i], W[i], -side, rep["why"])
            if r is None:
                rep["no_place"] += 1
                next_s = D[i] + 3.0
                continue
            if nearest(r[:2]) < 0.6 * SPACING:
                continue
            side = 1 if np.subtract(r[:2], P[i, :2]) @ np.array([T[i][1], -T[i][0]]) > 0 else -1
            last[r[:2]] = side
            grid.setdefault(cell(r), []).append(r[:2])
            rep["lamps"].append([round(r[0], 2), round(r[1], 2), round(r[2], 2), round(math.degrees(r[3]), 1)])
            next_s = D[i] + SPACING
    new = rep["lamps"]
    rep["new"] = len(new)
    rep["dark_after_m"] = 2 * int(far(np.concatenate([have, np.array([n[:2] for n in new]).reshape(-1, 2)]), P[L, :2]).sum())
    out = {}
    dump = lambda o: json.dumps(o, separators=(",", ":")) + "\n"
    text = lambda f: zi.read(f).decode("utf-8").rstrip("\n") + "\n" if f in zi.NameToInfo and zi.read(f).strip() else ""
    old = []
    for o in ls.read_rows(zi, lights_f) if lights_f in zi.NameToInfo else []:
        if o.get("class") == "SpotLight" and "color" in o and float(o.get("range", 0)) > 2 * CANOPY_RANGE:
            c, k = COLOURS[colours.at(*o["position"][:2])]
            if max(abs(a - b) for a, b in zip(o["color"], c)) > 0.01:
                o.update(color=c, colorTemperatureKelvin=k)
                rep["coloured"] += 1
        old.append(dump(o))
    at = cKDTree(have) if len(have) else None
    stations = [p for p in station_lights(ls.LevelShapes(zi, lv), ls.Terrain(zi, lv))
                if (not core or core[0] <= p[0] <= core[2] and core[1] <= p[1] <= core[3]) and (at is None or at.query(p[:2])[0] > 1.0)]
    rep["station_lights"] = len(stations)
    if new or stations or rep["coloured"]:
        rows = [n[:3] + [math.radians(n[3])] for n in new]
        things = [dump(light_of(*r, colours.at(*r[:2]))) for r in rows]
        for x, y, z, far_ in stations:
            o = props.lamp_light(round(x, 3), round(y, 3), round(z, 3))
            o.update(range=far_, color=[0.93, 0.96, 1.0, 1.0], colorTemperatureKelvin="6000", __parent="street_lights")
            things.append(dump(o))
        managed = f"{lv}/art/forest/managedItemData.json"
        if managed in zi.NameToInfo and ITEM in json.loads(zi.read(managed)):
            if rows:
                out[forest_f] = (text(forest_f) + "".join(dump(
                    {"ctxid": 1, "pos": [round(v, 3) for v in r[:3]], "rotationMatrix": [round(float(v), 6) for v in bng.rot_local_x_to(r[3])],
                     "scale": TALL, "type": ITEM}) for r in rows)).encode("utf-8")
        else:
            for r in rows:
                o = bng.tsstatic(props.LIGHT, r[:3], rot=bng.rot_local_x_to(r[3]), scale=(TALL,) * 3, collision=True)
                o["__parent"] = "street_lights"
                things.append(dump(o))
        if lights_f not in zi.NameToInfo:
            g = f"{pre}props/items.level.json"
            out[g] = (text(g) + dump({"name": "street_lights", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})).encode("utf-8")
        out[lights_f] = "".join(old + things).encode("utf-8")
        if not dry:
            ls.write_files(zi, out)
    rep["seconds"] = round(time.time() - t0, 1)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    print("road_lamps:", json.dumps({k: v for k, v in rep.items() if k != "lamps"}), flush=True)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level", help="the level's folder name; or else that of the configuration")
    ap.add_argument("--report")
    ap.add_argument("--dry", action="store_true", help="count only")
    a = ap.parse_args()
    road_lamps_step(os.path.abspath(a.root), a.report, a.level, a.dry)
