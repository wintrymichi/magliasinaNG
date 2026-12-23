"""No buildings, balconies, awnings, signs or shop furniture standing in the road (v3.5).

The swissBUILDINGS3D houses, the dressing laid on them (balconies, awnings, railings, plants) and the street objects
each came from their own source, and none was cut to the lanes the cars drive: balcony slabs hung 2.5-3.5 m over a metre
of the lane, house fronts stood up to 1.8 m inside it, eaves and passages were under a van's roof, and signs and tables
stood in the middle of side roads. The lane is the AI road with its width, its height that of the paved face under it.

A piece counts from UNDER m over the road (paint, kerbs) up to CLEAR m. In this order:
1. Fronts (fronts): a house wall inside the lane goes back to the lane's edge. The band behind the front, DEPTH m of the
   house, is squeezed, together with everything on it (windows, relief, shop fronts, the coarse levels too), so
   no hole opens. A quiet lane (closed to traffic or drivability under MAIN) needs QUIET m only.
2. Small pieces (small_pieces): a balcony, awning, sign board, flower box or table in the lane goes with what hangs on
   it; what runs across the lane (a church's base course, a railing) is cut open there. A traffic sign, a billboard or a
   wayside cross moves to the nearest free ground instead (MOVE_MAX m), and goes only if there is none.
3. Eaves (eaves): a roof's edge goes back in one straight line, with rim, fascia and gutter, to the lane's edge or to
   just over the wall under it.
4. Passages (ceilings): the ceiling of a passage or an overhanging floor goes up to CLEAR + 10 cm.
5. Bushes in the lane go, lamps move to its edge (plants).
6. AI roads (recentre): the Cantonale's line at the places in SHIFT, half over a wall, goes over to the free asphalt.
7. What is left (the corner of a big house, a bridge's rail): the AI road runs narrower beside it (narrow).
A house along a lane as wide as the AI road stays (SLACK). Not touched: roadside walls, guard rails and the railway
(steps of their own), the Via Golf underpass (the railway lies on it), the sites in STAY.

Runs on compiled shapes (.cdae), after compile_shapes and roofs_two_sided and before spawn_previews and every perf_ step
(they copy the shapes, the AI roads and the forest). Not idempotent: art/road_buildings.json marks a level that had it.
Alone: python road_buildings.py LEVELROOT [REPORT.json]
"""
import collections, glob, json, os, sys, time
import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree
import cdae
from config import LEVEL_NAME
from perf_far import _write
from perf_hidden import rebound
from perf_joints import drop
from road_mesh import TriSurface

MARK = "art/road_buildings.json"
UNDER, CLEAR = 0.10, 4.2     # m over the road: what is lower is a kerb, what is higher is out of a truck's way
WALL_Z = 2.2                 # m: a wall reaches under this, an eave does not
STEP = 1.0                   # m between the stations along a road
MAIN, QUIET = 0.75, 3.2      # drivability of a road for traffic; the lane a quiet one needs (m)
SLACK = 0.25                 # m a front may stand in the lane: a house along the lane
GAP = 0.08                   # m between a pushed front and the lane (sills, frames)
MAX_PUSH, DEPTH = 1.6, 3.5   # m: farthest a front goes back; how much of the house behind it is squeezed
OVER, RIM = 0.05, 0.35       # m a roof stays over its wall; the rim of a roof that is moved whole
BAND = 1.5                   # m: the tallest fascia or cladding hung under a roof's edge
SLOPE = 0.35                 # m a push may change per m along the road
SPLIT = 0.02                 # m: an edge is split where the push would leave it farther from its place than this
SMALL = 0.3                  # m: a small piece farther than this in the lane, and before the house's front, goes
LIFT_MAX = 2.3               # m a ceiling goes up at most
REACH = 1.6                  # m from a flat piece back to the wall it belongs on
MOVE_MAX = 7.0               # m a sign, a billboard or a cross may move
AI_CLEAR = 3.0               # m: traffic is lower than this
AI_LANE = 1.9                # m: the least lane it can drive through
NARROW = 0.5                 # m of a lane taken for good: from here on the AI road runs beside it
PAINT = 0.25                 # m over the road: what is lower is painted on it
FORCE_CENTRE = 0.5           # m: a piece this near the middle of the lane blocks it
CHUNK = 60000
PAVED = 13.0                 # m from a road up to which its asphalt is read
BUILT = ("bld_", "plaster", "render", "brick")          # in the name of a hand-made house's wall
HARD = ("plaster", "stone", "granite", "conc", "brick", "ashlar", "plinth", "wall", "clad", "metal")
ROOF = ("bld_roof_", "mp_house_", "mp_auto_roof", "mp_coping")
WALL = ("bld_plaster", "bld_stone", "bld_ashlar", "bld_plinth")
SKIN = ("bld_plinth", "bld_ashlar", "bld_landmark")        # laid on a wall: cut open where they cross a passage
SIGNS = ("props_signs", "props_osm", "props_poles", "direction_signs", "cart_", "croce")
FURNITURE = ("shop_prop", "shop_soft")
SKIP = ("walls", "railway", "roads", "props/via_golf", "props/delineators", "props/photo_details", "props/lake",
        "props/ponte_magliaso", "props/radars", "props/stazione_ponte_tresa", "props/stazioni_flp", "props/da_renato",
        "props/dogana_ponte_tresa")
SKIP_AI = ("walls", "railway", "roads", "props/via_golf", "props/delineators")
# hand-made squares and fronts beside a service lane that has free ground on its other side
STAY = (("municipio_caslano/", 1181, -2374, 14), ("magliasina_caslano", 800, -1082, 22), ("colomba/", 690, -1030, 15),
        ("curio_bedigliora/scuola", -1680, 1560, 60))
# hand-made pieces in a lane, by name ($: its end), place and radius; True: only those in the lane. The bed of rocks in
# the middle of the Cantonale at Pura; the scaffold in the alley beside the Osteria at Magliaso (poles, then planks);
# the shop front built across the passage at Ponte Tresa
AWAY = (("pura_arrivo/", 26.5, -678, 6.5, True), ("colomba/colomba$", 686.2, -1033.5, 4.5, False),
        ("colomba/colomba_decor$", 685.9, -1033.8, .6, False),
        ("colomba/colomba_decor$", 686.6, -1039, .4, False), ("ristoranti/r_n5972065544", -715, -2685, 7, False),
        # carports whose roof hung 2.6-3.2 m over the whole lane and whose posts stood beside the wheels: all of them
        ("buildings/", 394.3, -2528.9, 7, False), ("buildings/", 1420.1, 2954.2, 6, False),
        # the canopy along the Kurhaus at Cademario, 2.9 m over the lane with two posts in it: with all its posts
        *(("cademario/cademario$", x, y, .3, False) for x, y in
          ((1647, 3301.2), (1636.9, 3299), (1640.7, 3300.7), (1644.4, 3302.3), (1648.2, 3303.9),
           (1652, 3305.6), (1655.7, 3307.2))))
# price pylon and station name board of hand-made places: they move as signs do
STANDS = (("caslano_giro2/", 86.4, -1993.3, 1.0), ("caslano_flp/", 557.2, -1580.4, 1.2))
# the station's board stood in the middle of the level crossing, all paved around: its place is on the platform
PLACES = ((557.2, -1580.4, 566.3, -1574.0),)
PAINTED = (("magliasina_caslano_decor", 725.3, -1080.2, 7),)
OPEN = ("ristoranti/", "pura_arrivo/")     # their long pieces laid across a lane are cut open there
# where the line of a road ai_graph never moves lies half over a wall: (road, x, y, within m)
SHIFT = (("strada_cantonale_i3_0", 26.5, -678, 16),)


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def put_rows(path, items):
    _write(path, "".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in items).encode())


def frame(o):
    """(M, position): world = local @ M + position."""
    s = o.get("scale", 1.0)
    M = np.diag(np.broadcast_to(np.asarray(s, float), 3).copy())
    if "rotationMatrix" in o:
        M = M @ np.array(o["rotationMatrix"], float).reshape(3, 3)
    return M, np.array(o.get("position", (0, 0, 0)), float)


def triangles(m, d):
    """(corners (k, 3), material names (k,)) of a decoded mesh."""
    a = cdae.mesh_arrays(m)
    names = np.array([x["name"] for x in d["materials"]] + ["?"])
    tm = np.full(m["indices"][0] // 3, -1, np.int64)
    for s, c, f in a["primitives"]:
        tm[s // 3:(s + c) // 3] = f & cdae.PRIM_MATERIAL_MASK
    return a["indices"].reshape(-1, 3).astype(np.int64), names[tm]


def finest(d, o):
    """World triangles (k, 3, 3) of the finest level and their materials."""
    M, p = frame(o)
    T, N = [np.zeros((0, 3, 3))], [np.zeros(0, "U1")]
    for m in cdae.finest_meshes(d):
        I, n = triangles(m, d)
        T.append((cdae.mesh_arrays(m)["verts"].astype(float) @ M + p)[I]), N.append(n)
    return np.concatenate(T), np.concatenate(N)


def pieces_of(T):
    """The connected piece every triangle belongs to (corners within 2 mm are one)."""
    _, i = np.unique(np.round(T.reshape(-1, 3) / .002).astype(np.int64), axis=0, return_inverse=True)
    i = i.reshape(-1, 3)
    n = int(i.max()) + 1
    e = np.concatenate([i[:, :2], i[:, 1:]])
    _, l = connected_components(coo_matrix((np.ones(len(e), "i1"), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    return np.unique(l[i[:, 0]], return_inverse=True)[1]


def nz(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12)


def starts(name, prefixes):
    return np.array([str(n).startswith(prefixes) for n in name], bool) if len(name) else np.zeros(0, bool)


def clip(P, n, d):
    """Convex polygons P (k, m, 3) of n corners each, cut to where the distances d (k, m) are >= 0."""
    k, m = d.shape
    at = np.arange(m)[None]
    val = at < n[:, None]
    nx = np.where(at + 1 < n[:, None], at + 1, 0)
    r = np.arange(k)[:, None]
    db = d[r, nx]
    cross = ((d >= 0) != (db >= 0)) & val
    with np.errstate(all="ignore"):
        s = np.where(cross, d / (d - db), 0)
    X = P + (P[r, nx] - P) * s[..., None]
    Q = np.stack([P, X], 2).reshape(k, 2 * m, 3)
    keep = np.stack([(d >= 0) & val, cross], 2).reshape(k, 2 * m)
    c = keep.sum(1)
    o = np.argsort(~keep, axis=1, kind="stable")[:, :max(int(c.max()) if k else 0, 3)]
    return Q[r, o], c


class Roads:
    """The AI roads cut in stations STEP m apart, and the paved faces under them."""

    def __init__(self, lv):
        self.path = lv + "/main/MissionGroup/AIRoads/items.level.json"
        self.items = rows(self.path)
        out = []
        for i, o in enumerate(self.items):
            if o.get("class") != "DecalRoad" or len(o.get("nodes", ())) < 2:
                continue
            A = np.array(o["nodes"], float)
            for p, q in zip(A[:-1], A[1:]):
                n = max(int(np.hypot(*(q - p)[:2]) / STEP), 1)
                out.append(np.c_[p + (q - p) * (np.arange(n) / n)[:, None], np.full(n, i)])
            out.append(np.r_[A[-1], i][None])
        self.P = np.concatenate(out) if out else np.zeros((0, 5))
        self.road = self.P[:, 4].astype(int)
        self.main = np.array([not o.get("gatedRoad") and o.get("drivability", 1) >= MAIN for o in self.items], bool)
        paved, near = [np.zeros((0, 3, 3))], cKDTree(self.P[:, :2])
        f = lv + "/main/MissionGroup/roads/surfaces/items.level.json"
        for o in rows(f) if os.path.exists(f) else ():
            sn = o.get("shapeName", "")
            if not sn.endswith(".cdae") or sn.endswith(("_col.cdae", "_far.cdae")):
                continue
            T, M = finest(cdae.read(lv + sn.split(LEVEL_NAME, 1)[1]), o)
            T = T[starts(M, "mp_road_") & (M != "mp_road_wall") & (nz(T) > .5)]
            c = T.mean(1)[:, :2]                       # only near the roads: the whole map's asphalt is 2 GB
            r = np.linalg.norm(T[:, :, :2] - c[:, None], axis=2).max(1) if len(T) else np.zeros(0)
            paved.append(T[near.query(c)[0] < r + PAVED].astype(np.float32))
        self.paved = TriSurface(np.concatenate(paved))
        self.fit()

    def fit(self):
        P = self.P
        h = self.paved.height(P[:, 0], P[:, 1], "near", P[:, 2])
        self.z = np.where(np.abs(h - P[:, 2]) < 1.5, h, P[:, 2])
        L = np.hypot(*(P[1:, :2] - P[:-1, :2]).T)
        self.a = np.flatnonzero((P[1:, 4] == P[:-1, 4]) & (L > .02))
        self.L = L[self.a]
        self.u = (P[self.a + 1, :2] - P[self.a, :2]) / self.L[:, None]
        self.n = np.c_[-self.u[:, 1], self.u[:, 0]]
        self.w = np.minimum(P[self.a, 3], P[self.a + 1, 3])
        self.mid = (P[self.a, :2] + P[self.a + 1, :2]) / 2
        self.zm = (self.z[self.a] + self.z[self.a + 1]) / 2
        self.tree = cKDTree(self.mid)

    def need(self):
        return np.where(self.main[self.road[self.a]], self.w, np.minimum(self.w, QUIET))


class Scene:
    """The triangles of the solids near the roads: T corners, mat, shape, piece, tri (number in the finest level)."""

    def __init__(self, lv, roads, wide=3.0, skip=SKIP):
        self.lv, self.shapes, self.base = lv, [], []
        cols = collections.defaultdict(list)
        npiece, code = 0, {}
        base = lv + "/main/MissionGroup/"
        for f in sorted(glob.glob(base + "**/items.level.json", recursive=True)):
            g = os.path.dirname(f)[len(base):]
            if not g.startswith(("buildings", "landmarks", "props")) or g.startswith(skip):
                continue
            for o in rows(f):
                sn = o.get("shapeName", "")
                if not sn.startswith(f"/levels/{LEVEL_NAME}/") or not sn.endswith(".cdae") \
                        or sn.endswith(("_col.cdae", "_far.cdae")):
                    continue
                p = lv + sn.split(LEVEL_NAME, 1)[1]
                T, M = finest(cdae.read(p), o)
                if not len(T):
                    continue
                c = T.mean(1)
                r = np.linalg.norm(T - c[:, None], axis=2).max(1)
                d, j = roads.tree.query(c[:, :2])
                k = d < roads.w[j] / 2 + r + wide
                if not k.any():
                    continue
                names, at = np.unique(M, return_inverse=True)
                q = pieces_of(T)
                n = int(q.max()) + 1
                lo, hi = np.full((n, 3), 1e9), np.full((n, 3), -1e9)
                np.minimum.at(lo, q, T.min(1)), np.maximum.at(hi, q, T.max(1))
                area = np.bincount(q, np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2)
                cols["box"].append(np.c_[lo, hi, area])
                cols["T"].append(T[k].astype(np.float32))
                cols["mat"].append(np.array([code.setdefault(str(x), len(code)) for x in names], np.int32)[at[k]])
                cols["shape"].append(np.full(k.sum(), len(self.shapes), np.int32))
                cols["piece"].append((q[k] + npiece).astype(np.int32))
                cols["tri"].append(np.flatnonzero(k).astype(np.int32))
                self.base.append(npiece)
                npiece += n
                self.shapes.append((g, p, o))
        for k in ("T", "mat", "shape", "piece", "tri", "box"):
            setattr(self, k, np.concatenate(cols.pop(k)) if k in cols else np.zeros((0, 3, 3) if k == "T" else 0))
        self.mats = np.array(list(code) or [""])
        if not self.shapes:
            return
        b = self.box
        self.size = b[:, 3:6] - b[:, :3]
        self.pshape = np.searchsorted(self.base, np.arange(npiece), "right") - 1
        name = [g + "/" + os.path.basename(p)[:-5] for g, p, _ in self.shapes]
        self.name = np.array(name)
        self.house = np.array([os.path.basename(p).startswith("bld_") for _, p, _ in self.shapes])
        sign = np.array([os.path.basename(p).startswith(SIGNS) for _, p, _ in self.shapes])
        self.furn = np.array([os.path.basename(p).startswith(FURNITURE) for _, p, _ in self.shapes])
        self.auto = np.array([g.startswith("buildings") for g, _, _ in self.shapes])
        self.stay = self.at([(n, x, y, r) for n, x, y, r in STAY])
        self.sign = sign[self.pshape] | self.at(STANDS)              # per piece
        self.hand = ~(self.auto | sign | self.furn)[self.pshape] & ~self.sign
        flat = np.maximum(self.size[:, 0], self.size[:, 1])
        n = np.maximum(np.bincount(self.piece, minlength=npiece), 1)
        dress = np.bincount(self.piece, self.made(("bld_openings",)), minlength=npiece) > .5 * n
        self.flats()
        # a shop window, a door or a sign board is no wall, however wide
        walls = np.bincount(self.piece, self.word(HARD), minlength=npiece) > .5 * n
        dress |= self.hand & ~walls & (self.thin < .3) & (flat < 6) & (self.size[:, 2] < 3.2)
        self.big = (flat > 2.5) & (self.size[:, 2] > 1.0) & ~self.sign & ~self.furn[self.pshape] \
            & ~dress & (self.house | ~self.auto)[self.pshape]
        # the roofs, with the boards that close them from below
        self.top = TriSurface(self.T[self.made("bld_roof_") & (nz(self.T) > .3)])
        self.roofy = self.made(ROOF) | (self.auto[self.shape] & self.boards(self.T))
        self.wall = self.made(WALL)
        pipe = self.made("mp_house_") & (self.size[self.piece, 2] > 1.5)
        self.proof = np.bincount(self.piece, self.roofy & ~pipe, minlength=npiece) > .5 * n

    def flats(self):
        """The direction of every piece in plan (along) and how thick it is across it (thin)."""
        n = len(self.box)
        P, q = self.T[:, :, :2].astype(float), self.piece
        c = np.bincount(q, minlength=n)
        m = np.stack([np.bincount(q, P[..., a].sum(1), n) for a in (0, 1)], 1) / np.maximum(3 * c, 1)[:, None]
        X = P - m[q][:, None]
        xx, yy, xy = (np.bincount(q, (X[..., a] * X[..., b]).sum(1), n) for a, b in ((0, 0), (1, 1), (0, 1)))
        w = np.arctan2(2 * xy, xx - yy) / 2
        self.along = np.c_[np.cos(w), np.sin(w)]
        y = X[..., 1] * self.along[q, :1] - X[..., 0] * self.along[q, 1:]
        lo, hi = np.full(n, 1e9), np.full(n, -1e9)
        np.minimum.at(lo, q, y.min(1)), np.maximum.at(hi, q, y.max(1))
        self.thin = np.where(c > 0, hi - lo, 9)

    def at(self, places):
        """The pieces (bool) of the named shapes within the places (name, x, y, r)."""
        out = np.zeros(len(self.box), bool)
        c = (self.box[:, :2] + self.box[:, 3:5]) / 2
        names = np.char.add(self.name.astype(str), "$")
        for name, x, y, r in places:
            out |= (np.char.find(names, name) >= 0)[self.pshape] & (np.hypot(c[:, 0] - x, c[:, 1] - y) < r)
        return out

    def made(self, prefixes):
        """The triangles of the materials that start so."""
        return starts(self.mats, prefixes)[self.mat]

    def word(self, words):
        """The triangles of the materials with one of the words in their name."""
        return np.array([any(w in m for w in words) for m in self.mats])[self.mat]

    def boards(self, T):
        """Faces that lie wholly at a roof's edge, a little under it or over it (soffits, fascias, parapets), or hang
        up to BAND m down from it."""
        P = T.reshape(-1, 3).astype(float)
        h = np.full(len(P), np.nan)
        for x, y in ((0, 0), (.05, 0), (-.05, 0), (0, .05), (0, -.05),       # a corner on the roof's edge is off it
                     (.05, .05), (.05, -.05), (-.05, .05), (-.05, -.05)):
            k = np.flatnonzero(~(np.abs(h - P[:, 2]) < 1.2))                  # or it lies over the roof next door
            for q in np.array_split(k, len(k) // 200000 + 1):
                v = self.top.height(P[q, 0] + x, P[q, 1] + y, "near", P[q, 2])
                h[q] = np.where(np.isfinite(v) & ~(np.abs(h[q] - P[q, 2]) < np.abs(v - P[q, 2])), v, h[q])
        h = h.reshape(-1, 3)
        d = h - T[:, :, 2]
        ok = np.isfinite(d)
        low = np.where(np.where(ok, d, 9).min(1) < .1, BAND, .8)[:, None]
        return ok.any(1) & (~ok | ((d > -1.2) & (d < low))).all(1)

    def scan(self, roads, wide=0.0, which=None):
        """What reaches into the box of every road segment: rows of triangle, segment, across (lowest, highest; left is
        plus) and over the road (lowest, highest)."""
        T, P, R = self.T, roads.P, roads
        A, B = P[R.a], P[R.a + 1]
        zA, zB = R.z[R.a], R.z[R.a + 1]
        lo, hi = T.min(1), T.max(1)
        c, r = (lo[:, :2] + hi[:, :2]) / 2, np.hypot(*(hi[:, :2] - lo[:, :2]).T) / 2
        hw = np.maximum(A[:, 3], B[:, 3]) / 2 + wide
        far = float(np.max(np.hypot(R.L / 2, hw))) if len(hw) else 0
        out = [np.zeros((0, 6))]
        idx = np.arange(len(T)) if which is None else np.flatnonzero(which)
        for q in np.array_split(idx, max(len(idx) // 5000, 1)):
            nb = R.tree.query_ball_point(c[q], r[q] + far)
            cnt = np.array([len(x) for x in nb])
            if not cnt.sum():
                continue
            t = np.repeat(q, cnt)
            s = np.concatenate([np.array(x, int) for x in nb if x])
            k = (hi[t, 2] > np.minimum(zA, zB)[s] - .4) & (lo[t, 2] < np.maximum(zA, zB)[s] + CLEAR + .5)
            k &= (np.abs(R.mid[s] - c[t]) <= (hi[t, :2] - lo[t, :2]) / 2 + (hw[s] + R.L[s])[:, None]).all(1)
            for i in range(0, int(k.sum()), CHUNK):
                out.append(self._cut(R, T, t[k][i:i + CHUNK], s[k][i:i + CHUNK], A, B, zA, zB, wide))
        return np.concatenate(out)

    def _cut(self, R, T, t, s, A, B, zA, zB, wide):
        V = T[t] - np.c_[A[s, :2], zA[s]][:, None]
        x = np.einsum("kij,kj->ki", V[..., :2], R.u[s])
        y = np.einsum("kij,kj->ki", V[..., :2], R.n[s])
        g = (zB[s] - zA[s]) / R.L[s]
        Q = np.stack([x, y, V[..., 2] - g[:, None] * x], 2)
        n = np.full(len(Q), 3)
        w0, dw = A[s, 3] / 2 + wide, (B[s, 3] - A[s, 3]) / 2 / R.L[s]
        for f in (lambda: Q[..., 0], lambda: R.L[s][:, None] - Q[..., 0],
                  lambda: w0[:, None] + dw[:, None] * Q[..., 0] - Q[..., 1],
                  lambda: w0[:, None] + dw[:, None] * Q[..., 0] + Q[..., 1],
                  lambda: Q[..., 2] + .4, lambda: CLEAR + .5 - Q[..., 2]):
            Q, n = clip(Q, n, f())
            k = n > 2
            Q, n, t, s, w0, dw, g = Q[k], n[k], t[k], s[k], w0[k], dw[k], g[k]
            if not len(Q):
                return np.zeros((0, 6))
        v = np.arange(Q.shape[1])[None] < n[:, None]
        p = A[s, :2][:, None] + R.u[s][:, None] * Q[..., :1] + R.n[s][:, None] * Q[..., 1:2]
        zr = zA[s][:, None] + g[:, None] * Q[..., 0]
        h = np.full(v.shape, np.nan)
        h[v] = R.paved.height(p[v][:, 0], p[v][:, 1], "near", zr[v])
        dz = np.where(np.abs(h - zr) < 1, Q[..., 2] + zr - h, Q[..., 2])
        dz, y = np.where(v, dz, np.nan), np.where(v, Q[..., 1], np.nan)
        a, b = np.nanmin(dz, 1), np.nanmax(dz, 1)
        k = (b > UNDER) & (a < CLEAR)
        return np.c_[t, s, np.nanmin(y, 1), np.nanmax(y, 1), a, b][k]


# --- pushing fronts and eaves back -------------------------------------------------------------------

def field(roads, O, edge, most, slack):
    """How far every segment's sides (left, right) must give way: (segments, 2) metres, and where the push begins.
    O: pieces of a scan that must leave; edge: half the lane needed at every segment."""
    ns = len(roads.a)
    begin = np.stack([edge, edge], 1)
    s = O[:, 1].astype(int)
    np.minimum.at(begin[:, 0], s[O[:, 3] > 0], np.maximum(O[O[:, 3] > 0, 2], .3))
    np.minimum.at(begin[:, 1], s[O[:, 2] < 0], np.maximum(-O[O[:, 2] < 0, 3], .3))
    # a piece over the middle belongs to the side it reaches farther in
    d = edge[:, None] - begin
    d = np.where(d > slack, np.minimum(d + GAP, most), 0.0)
    # along the road it eases off at SLOPE
    rd = roads.road[roads.a]
    for _ in range(int(most / SLOPE / STEP) + 2):
        near = np.zeros_like(d)
        for a, b in ((slice(1, ns), slice(0, ns - 1)), (slice(0, ns - 1), slice(1, ns))):
            same = (rd[a] == rd[b])[:, None]
            near[a] = np.maximum(near[a], np.where(same, d[b] - SLOPE * STEP, 0))
        d = np.maximum(d, near)
    return d


class Push:
    """The sideways way of any point: the most any segment asks for, in the direction they ask it."""

    def __init__(self, roads, d, edge, depth, zlo, zhi):
        i, side = np.nonzero(d > .01)
        self.n = roads.n[i] * np.where(side == 0, 1, -1)[:, None]
        self.u, self.p, self.d = roads.u[i], roads.mid[i], d[i, side]
        self.e, self.half, self.z = edge[i], roads.L[i] / 2, roads.zm[i]
        self.depth, self.zlo, self.zhi = depth, zlo, zhi
        self.tree = cKDTree(self.p) if len(i) else None
        self.far = float(np.max(np.hypot(self.e + depth + 2 * MAX_PUSH, self.d / SLOPE + 1))) if len(i) else 0

    def at(self, P):
        out = np.zeros((len(P), 2))
        if self.tree is None or not len(P):
            return out
        d0, _ = self.tree.query(P[:, :2])
        q = np.flatnonzero(d0 < self.far)
        for part in np.array_split(q, max(len(q) // 20000, 1)):
            nb = self.tree.query_ball_point(P[part, :2], self.far)
            cnt = np.array([len(x) for x in nb])
            if not cnt.sum():
                continue
            v = np.repeat(part, cnt)
            s = np.concatenate([np.array(x, int) for x in nb if x])
            r = P[v, :2] - self.p[s]
            x, y = np.abs((r * self.u[s]).sum(1)), (r * self.n[s]).sum(1)
            z = P[v, 2] - self.z[s]
            d = np.maximum(self.d[s] - SLOPE * np.maximum(x - self.half[s] - .1, 0), 0)
            y0 = np.maximum(self.e[s] - self.d[s], .2)
            push = np.where(y < y0, d * y / y0, d * (1 - (y - y0) / (self.depth + self.d[s])))
            push = np.where((y > 0) & (z > self.zlo) & (z < self.zhi), np.maximum(push, 0), 0)
            most = np.zeros(len(P))
            np.maximum.at(most, v, push)
            wt = np.where(push > 0, push, 0) ** 4
            for a in (0, 1):
                out[:, a] += np.bincount(v, wt * self.n[s, a], len(P))
            m = np.hypot(out[part, 0], out[part, 1])
            out[part] *= np.where(m > 0, most[part] / np.maximum(m, 1e-30), 0)[:, None]
        return out


def split(m, W, way, I, least=.3):
    """More corners on the mesh's edges where a straight one could not follow way(P). W: world corners. The split of an
    edge depends on its two ends only, so neighbours stay closed. Returns W; m is changed in place."""
    names = ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents")
    A = {}
    for k in names:
        n, size, data = m[k]
        if n:
            A[k] = np.frombuffer(data, "u1" if k in ("colors", "encodedNorms") else "<f4").reshape(n, -1).astype(float)
    a = cdae.mesh_arrays(m)
    prim = np.repeat(np.arange(len(a["primitives"])), a["primitives"][:, 1] // 3)
    order = np.concatenate([np.arange(s // 3, (s + c) // 3) for s, c, _ in a["primitives"]]) if len(prim) else prim
    I = I[order]
    D = way(W)
    grown = False
    for _ in range(8 if least > .1 else 11):
        E = np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]])
        near = (np.abs(D[E]).sum((1, 2)) > 0) | (np.linalg.norm(W[E[:, 0]] - W[E[:, 1]], axis=1) > 1)
        ue, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        need = np.zeros(len(ue), bool)
        cand = np.zeros(len(ue), bool)
        cand[inv[near]] = True
        c = np.flatnonzero(cand)
        c = c[np.linalg.norm(W[ue[c, 0]] - W[ue[c, 1]], axis=1) > least]
        for t in (.25, .5, .75):
            p = W[ue[c, 0]] * (1 - t) + W[ue[c, 1]] * t
            need[c] |= np.linalg.norm(way(p) - D[ue[c, 0]] * (1 - t) - D[ue[c, 1]] * t, axis=1) > SPLIT
        if not need.any():
            break
        grown = True
        new = np.full(len(ue), -1)
        new[need] = len(W) + np.arange(need.sum())
        i, j = ue[need].T
        for k in A:
            A[k] = np.concatenate([A[k], (A[k][i] + A[k][j]) / 2])
        W = np.concatenate([W, (W[i] + W[j]) / 2])
        D = np.concatenate([D, way(W[len(D):])])
        mid = new[inv].reshape(3, -1).T                        # of the edges 01, 12, 20
        T, Q = [], []
        n = (mid >= 0).sum(1)
        T.append(I[n == 0]), Q.append(prim[n == 0])
        for e in range(3):
            k = (n == 1) & (mid[:, e] >= 0)
            x, y, z, v = I[k, e], I[k, (e + 1) % 3], I[k, (e + 2) % 3], mid[k, e]
            T += [np.c_[x, v, z], np.c_[v, y, z]]
            Q += [prim[k]] * 2
            k = (n == 2) & (mid[:, e] < 0)                     # edge e whole, the two others cut
            x, y, z = I[k, e], I[k, (e + 1) % 3], I[k, (e + 2) % 3]
            v, w = mid[k, (e + 1) % 3], mid[k, (e + 2) % 3]
            T += [np.c_[x, y, v], np.c_[x, v, w], np.c_[w, v, z]]
            Q += [prim[k]] * 3
        k = n == 3
        x, y, z = I[k].T
        a01, a12, a20 = mid[k].T
        T += [np.c_[x, a01, a20], np.c_[a01, y, a12], np.c_[a20, a12, z], np.c_[a01, a12, a20]]
        Q += [prim[k]] * 4
        I, prim = np.concatenate(T), np.concatenate(Q)
    if grown:
        o = np.argsort(prim, kind="stable")
        I, prim = I[o], prim[o]
        c = np.bincount(prim, minlength=len(a["primitives"]))
        flags = a["primitives"][:, 2]
        pr = np.stack([(np.cumsum(c) - c) * 3, c * 3, flags], 1)[c > 0]
        for k, v in A.items():
            if k in ("norms", "tangents"):
                v[:, :3] /= np.maximum(np.linalg.norm(v[:, :3], axis=1), 1e-9)[:, None]
                if k == "tangents":
                    v[:, 3] = np.where(v[:, 3] < 0, -1, 1)
            v = np.round(v).astype("u1") if k in ("colors", "encodedNorms") else v.astype("<f4")
            m[k] = (len(v), m[k][1], v.tobytes())
        m["indices"] = (I.size, 4, I.astype("<u4").tobytes())
        m["primitives"] = (len(pr), 12, pr.astype("<i4").tobytes())
        m["vertsPerFrame"] = len(W)
    return W


def touches(d, o, push):
    """Does the shape come near anything pushed?"""
    M, p = frame(o)
    b = np.array(d["bounds"], float).reshape(2, 3)
    c = np.array([[b[i, 0], b[j, 1], b[k, 2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ M + p
    return push.tree is not None and bool(len(push.tree.query_ball_point(
        c[:, :2].mean(0), np.hypot(*(c[:, :2].max(0) - c[:, :2].min(0))) / 2 + push.far)))


def push_shape(d, o, way, only=None):
    """Move the corners of every mesh of the shape by way(world corners) -> (k, 3); only(materials): of these faces."""
    M, p = frame(o)
    Mi = np.linalg.inv(M)
    moved = 0
    for m in d["meshes"]:
        if m["type"] or not m["verts"][0]:
            continue
        W = cdae.mesh_arrays(m)["verts"].astype(float) @ M + p
        D = way(W)
        if not (np.abs(D) > 1e-3).any():
            continue
        if only is None:
            I, _ = triangles(m, d)
            W = split(m, W, way, I)
            free = np.ones(len(W), bool)
        else:
            I, names = triangles(m, d)
            k = only(names, W[I])
            free = np.zeros(len(W), bool)
            free[I[k]] = True
            free[I[~k]] = False
            if not (free & (np.abs(D).max(1) > 1e-3)).any():
                continue

            def way_free(P, free=free, n=len(W)):
                D = way(P)
                if len(P) == n:
                    D[~free] = 0
                return D
            W = split(m, W, way, I)
            I, names = triangles(m, d)
            k = only(names, W[I])
            free = np.zeros(len(W), bool)
            free[I[k]] = True
            free[I[~k]] = False
        D = way(W)
        k = free & (np.abs(D).max(1) > 1e-3)
        V = cdae.mesh_arrays(m)["verts"].copy()
        V[k] = ((W + D)[k] - p) @ Mi
        m["verts"] = (len(V), 12, V.astype("<f4").tobytes())
        moved += int(k.sum())
    return moved


def apart(d):
    """A mesh over MAX_MESH_VERTS vertices (the game draws with 16-bit numbers) goes on in new objects of the shape."""
    objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6).tolist()
    states = d["objectStates"][2]
    for name, nmesh, start, node, _, _ in list(objs):
        parts = {}
        for lev in range(nmesh):
            m = d["meshes"][start + lev]
            if m["type"] or m["verts"][0] <= cdae.MAX_MESH_VERTS:
                continue
            a = cdae.mesh_arrays(m)
            order = np.concatenate([np.arange(s // 3, (s + c) // 3) for s, c, _ in a["primitives"]])
            T = a["indices"].reshape(-1, 3)
            n = 0
            for run, _ in cdae.split_tris(T[order], order, len(a["verts"])):
                gone = np.ones(len(T), bool)
                gone[order[n:n + len(run)]] = False
                n += len(run)
                part = dict(m)
                drop(part, gone)
                parts.setdefault(lev, []).append(part)
            d["meshes"][start + lev] = parts[lev].pop(0)
        for i in range(max(map(len, parts.values()), default=0)):
            objs[-1][4] = len(objs)
            d["names"].append(f"{d['names'][name]}_x{len(objs)}")
            objs.append([len(d["names"]) - 1, nmesh, len(d["meshes"]), node, -1, -1])
            d["header"]["objectNames"] = list(d["header"].get("objectNames", ())) + [d["names"][-1]]
            d["meshes"] += [parts[k][i] if i < len(parts.get(k, ())) else {"type": 4} for k in range(nmesh)]
            states += states[-12:]
    n = len(objs)
    if n > d["objects"][0]:
        assert d["subShapeNumObjects"][0] == 1
        d["objects"] = (n, 24, np.array(objs, "<i4").tobytes())
        d["subShapeNumObjects"] = (1, 4, np.int32(n).tobytes())
        d["objectStates"] = (n, 12, states)


def save(path, d):
    apart(d)
    rebound(d)
    _write(path, cdae.encode_raw(d))


def push_all(lv, scene, push, way, only=None, groups=None):
    """Push every shape of the scene that reaches a pushed place. Returns the number of shapes changed."""
    n = 0
    for i, (g, p, o) in enumerate(scene.shapes):
        if groups is not None and not groups[i]:
            continue
        d = cdae.read(p)
        if touches(d, o, push) and push_shape(d, o, way, only):
            save(p, d)
            n += 1
    return n


def fronts(lv, roads, scene, O, log):
    """Step 1: the house walls that stand in a lane go back."""
    t = O[:, 0].astype(int)
    edge = roads.need() / 2
    hand = scene.hand & ~scene.stay & ~scene.at([a[:4] for a in AWAY]) & (scene.size[:, 2] > 1.5)
    k = scene.big[scene.piece[t]] & (scene.house[scene.shape[t]] | (hand[scene.piece[t]] & scene.word(BUILT)[t])) \
        & (O[:, 4] < np.where(scene.roofy[t], WALL_Z - .4, WALL_Z))
    k &= ~((O[:, 2] < -FORCE_CENTRE) & (O[:, 3] > FORCE_CENTRE))
    d = field(roads, O[k], edge, MAX_PUSH, SLACK)
    push = Push(roads, d, edge, DEPTH, -4, 40)
    for i in _runs(roads, d.max(1)):
        log("front pushed back", *roads.mid[i], roads.zm[i], [round(float(d[i].max()), 2)],
            roads.items[roads.road[roads.a[i]]].get("name", ""))
    way = lambda P: np.c_[push.at(P), np.zeros(len(P))]
    still = np.array([os.path.basename(p).startswith(SIGNS) for _, p, _ in scene.shapes])
    return push, push_all(lv, scene, push, way, None, ~scene.furn & ~still)


def _runs(roads, v):
    """The worst segment of every stretch where v > 0."""
    k = np.flatnonzero(v > .01)
    if not len(k):
        return []
    rd = roads.road[roads.a]
    cut = np.flatnonzero((np.diff(k) > 2) | (np.diff(rd[k]) != 0)) + 1
    return [q[np.argmax(v[q])] for q in np.split(k, cut)]


def lane_strip(roads, segs, grow=0.0):
    """The lane of the segments in plan."""
    u, n = roads.u[segs], roads.n[segs]
    x, y = u * (roads.L[segs] / 2 + .02)[:, None], n * (roads.w[segs] / 2 + grow)[:, None]
    m = roads.mid[segs]
    return shapely.union_all(shapely.polygons(np.stack([m - x - y, m + x - y, m + x + y, m - x + y], 1)))


class Eave:
    """One straight edge of a roof that goes back by D: a strip D wide is taken out of the overhang behind its rim, so
    the rim, the fascia and the gutter stay as they are and nothing goes back farther than OVER over its wall."""

    def __init__(self, a, b, n, wall, z, slope, ends):
        self.a, self.n, self.wall, self.slope, self.ends = a, n, wall, slope, ends
        self.L = float(np.hypot(*(b - a)))
        self.u = (b - a) / self.L
        self.zs, self.D = z, 0.0
        self.room = min(-wall - OVER, MAX_PUSH)

    def z(self, s):
        return np.interp(s, np.linspace(0, self.L, len(self.zs)), self.zs)

    def way(self, P):
        r = P[:, :2] - self.a
        s, y = r @ self.u, r @ self.n
        zr = P[:, 2] - self.z(s) - self.slope * y
        c = max(self.wall + OVER, -self.D - RIM)
        d = np.where((y < .75) & (zr > -BAND - .05) & (zr < .7), np.clip(y - c, 0, self.D), 0)
        for q, end in ((s, self.ends[0]), (self.L - s, self.ends[1])):
            d = d * np.clip(q / .3, 0, 1) if end == "in" else np.where(q > (-.45 if end == "out" else -.06), d, 0)
        return np.c_[-d[:, None] * self.n, -self.slope * d]


def roof_edges(scene, roads, O, k):
    """The straight roof edges (Eave) that hang into a lane, each with the way it goes back. O[k]: the pieces of the
    scan that hang there."""
    t, s = O[k, 0].astype(int), O[k, 1].astype(int)
    R = np.flatnonzero(scene.made("bld_roof_") & (nz(scene.T) > .3) & scene.auto[scene.shape])
    if not len(t) or not len(R):
        return []
    # the roofs near what hangs there, each one connected
    tree = cKDTree(scene.T[t].mean(1)[:, :2])
    c = scene.T[R].mean(1)[:, :2]
    R = R[tree.query(c)[0] < 25]
    comp = pieces_of(scene.T[R])
    order = np.argsort(comp, kind="stable")
    first = np.r_[np.searchsorted(comp[order], np.arange(comp.max() + 1)), len(R)] if len(R) else [0]
    outl, hint = [], []
    for i in range(len(first) - 1):
        T = scene.T[R[order[first[i]:first[i + 1]]]].astype(float)
        p = shapely.polygons(T[:, :, :2])
        p = shapely.union_all(p[shapely.area(p) > 1e-4]).buffer(.02, join_style="mitre")
        outl.append(p.buffer(-.02, join_style="mitre").simplify(.08))
        hint.append(T.reshape(-1, 3))
    outl = np.array(outl, object)
    wide = shapely.buffer(outl, .2, join_style="mitre")
    index = shapely.STRtree(wide)
    # what hangs into the lane, per roof
    rows_ = collections.defaultdict(list)
    C = shapely.polygons(scene.T[t][:, :, :2].astype(float))
    for i, j in np.stack(index.query(C, "intersects"), 1) if len(C) else ():
        rows_[int(j)].append(int(i))
    tall = scene.size[scene.piece, 2] > BAND + .5                       # not the cladding under a flat roof's edge
    W = np.flatnonzero((scene.wall | scene.made("mp_auto_plaster")) & (nz(scene.T) < .1) & tall)
    Wc, Wr = scene.T[W].mean(1)[:, :2], np.ptp(scene.T[W][:, :, :2], axis=1).max(1) if len(W) else np.zeros(0)
    wt = cKDTree(Wc) if len(W) else None
    out = []
    for j, q in rows_.items():
        q = np.array(q)
        V = hint[j]
        vt = cKDTree(V[:, :2])
        near = np.abs(scene.T[t[q]].mean(1)[:, 2] - V[vt.query(scene.T[t[q]].mean(1)[:, :2])[1], 2]) < 1.6
        q = q[near]
        if not len(q):
            continue
        hang = wide[j].intersection(lane_strip(roads, np.unique(s[q]), GAP))
        parts = [g for g in shapely.get_parts(hang) if g.area > .003]
        for poly in shapely.get_parts(outl[j]) if parts else ():
            X = np.array(poly.exterior.coords)[:-1]
            if shapely.LinearRing(X).is_ccw:
                X = X[::-1]
            es = _edges(scene, X, V, vt, W, Wc, Wr, wt, outl, j)
            if any(e.wall > -9 for e in es):                   # a house: an edge with no wall near keeps to a short cut
                for e in es:
                    e.room = min(e.room, .6) if e.wall == -9 else e.room
            for g in parts:
                m = shapely.get_coordinates(g.centroid)[0]
                to = roads.mid[roads.tree.query(m)[1]] - m
                to = to / max(np.hypot(*to), 1e-6)
                G = np.array(g.exterior.coords)
                low = min((O[k, 4][q][i] for i in range(len(q))
                           if C[q[i]].distance(g) < .05), default=None)
                if low is None:
                    continue
                on = []
                for e in es:
                    y, x = (G - e.a) @ e.n, (G - e.a) @ e.u
                    if g.distance(shapely.LineString([e.a, e.a + e.u * e.L])) > .22 or e.room < .04 or e.n @ to < .25:
                        continue
                    need = -y.min() + .02
                    if e.slope < -.05:                         # going back up the roof it soon is high enough
                        need = min(need, max(CLEAR - low, 0) / -e.slope + .05)
                    on.append((need / max(min(x.max(), e.L) - max(x.min(), 0), .3) ** .25, need, e))
                on.sort(key=lambda v: v[0])
                for _, need, e in on[:2]:                      # the second only where the first has not the room
                    e.D = max(e.D, min(need, e.room))
                    if need <= e.room + .03:
                        break
            for line in _lines(es):                            # one straight line goes back as one
                D, room = max(e.D for e in line), min(e.room for e in line)
                if room > D - .05 or D < .4 or room > .6 * D:
                    for e in line:
                        e.D = max(min(D, room), 0)
            out += [e for e in es if e.D > .03]
    return out


def _lines(es):
    """The edges of an outline that follow each other in one direction."""
    out = [[es[0]]] if es else []
    for a, b in zip(es, es[1:]):
        if a.u @ b.u > .97:
            out[-1].append(b)
        else:
            out.append([b])
    if len(out) > 1 and out[-1][-1].u @ out[0][0].u > .97:
        out[0] = out.pop() + out[0]
    return out


def _edges(scene, X, V, vt, W, Wc, Wr, wt, outl, me):
    """The edges of a roof's outline X (clockwise: outside is to the left), with their wall, height and slope."""
    es = []
    n = len(X)
    for i in range(n):
        a, b, before, after = X[i], X[(i + 1) % n], X[i - 1], X[(i + 2) % n]
        L = np.hypot(*(b - a))
        if L < .15:
            continue
        u = (b - a) / L
        out = np.array([-u[1], u[0]])
        x = np.linspace(.02 * L, .98 * L, max(int(L / .5), 2))
        line = a + u * x[:, None]
        z0 = V[vt.query(line)[1], 2]
        h = [scene.top.height(*(line - out * y).T, "near", z0) for y in (.03, .33)]
        ok = np.isfinite(h[0])
        if not ok.any():
            continue
        zs = np.interp(x, x[ok], h[0][ok])
        d = (h[0] - h[1]) / .3
        slope = float(np.median(d[np.isfinite(d)])) if np.isfinite(d).any() else 0.0
        slope = slope if abs(slope) < 1.5 else 0.0
        # the wall under it: how far out it stands
        wall = -9.0
        for w in wt.query_ball_point((a + b) / 2, L / 2 + 9) if wt else ():
            if np.hypot(*(Wc[w] - (a + b) / 2)) > L / 2 + 3 + Wr[w]:
                continue
            T = scene.T[W[w]].astype(float)
            r = T[:, :2] - a
            p, y = r @ u, r @ out
            i0, i1 = np.argmin(p), np.argmax(p)
            if p[i1] < .05 or p[i0] > L - .05:
                continue
            f = np.clip((np.array([.05, L - .05]) - p[i0]) / max(p[i1] - p[i0], 1e-6), 0, 1)
            yy = y[i0] + (y[i1] - y[i0]) * f if p[i1] - p[i0] > .02 else np.array([y.max()])
            yy = yy[(yy < .06) & (yy > -3)]
            if not len(yy):
                continue
            dz = T[:, 2] - np.interp(np.clip(p, 0, L), x, zs) - slope * np.maximum(y, -3)
            if dz.max() > -1.2 and dz.min() < -.45:                   # reaches the roof, no fascia
                wall = max(wall, float(yy.max()))
        ends = []
        for corner, q, sgn in ((a, before, -1), (b, after, 1)):
            v = (q - corner) @ out
            other = shapely.Point(*(corner + u * sgn * .3 - out * .3))
            if v > .05:
                ends.append("in")
            elif any(outl[j].contains(other) for j in _around(outl, me, corner)):
                ends.append("next")
            else:
                ends.append("out")
        es.append(Eave(a, b, out, wall, zs, slope, ends))
    return es


def _around(outl, me, p):
    q = shapely.Point(*p)
    return [j for j in np.flatnonzero(shapely.dwithin(outl, q, .6)) if j != me]


def eaves(lv, roads, scene, O, gone, log):
    """Step 2: roof edges under CLEAR go straight back to the lane's edge, at most to the wall under them."""
    t = O[:, 0].astype(int)
    k = scene.roofy[t] & scene.auto[scene.shape[t]] & ~gone[scene.piece[t]]
    k &= ~((O[:, 2] < -FORCE_CENTRE) & (O[:, 3] > FORCE_CENTRE))
    edges = roof_edges(scene, roads, O, np.flatnonzero(k))
    for e in edges:
        log("eave cut short", *(e.a + e.u * e.L / 2), float(np.mean(e.zs)), [e.L, e.D])
    if not edges:
        return 0
    mid = np.array([e.a + e.u * e.L / 2 for e in edges])
    far = max(e.L for e in edges) / 2 + 3

    def way(P):
        D = np.zeros((len(P), 3))
        if not len(P):
            return D
        near = cKDTree(P[:, :2]).query_ball_point(mid, [e.L / 2 + 3 for e in edges])
        for e, q in zip(edges, near):
            if not q:
                continue
            q = np.array(q)
            w = e.way(P[q])
            # two roofs on one line: once; a corner of two edges: both ways
            v = w / np.maximum(np.linalg.norm(w, axis=1), 1e-9)[:, None]
            D[q] += np.maximum((w * v).sum(1) - np.maximum((D[q] * v).sum(1), 0), 0)[:, None] * v
        return D
    push = Push.__new__(Push)
    push.tree, push.far = cKDTree(mid), far
    return push_all(lv, scene, push, way, lambda n, T: starts(n, ROOF) | scene.boards(T), scene.auto)


def ceilings(lv, roads, scene, O, gone, log):
    """Step 3: flat undersides of houses over the lane go up to CLEAR."""
    t = O[:, 0].astype(int)
    level = nz(scene.T) > .7
    k = level[t] & scene.big[scene.piece[t]] & scene.auto[scene.shape[t]] & ~scene.roofy[t] & ~gone[scene.piece[t]]
    s = O[:, 1].astype(int)
    k &= (O[:, 4] > 1.6) & (O[:, 4] < CLEAR) & (O[:, 2] < roads.w[s] / 2 - SMALL) & (O[:, 3] > SMALL - roads.w[s] / 2)
    low = {}
    for i, z in zip(t[k], O[k, 4]):
        low[i] = min(low.get(i, 9), z)
    ups = collections.defaultdict(list)
    for piece in np.unique(scene.piece[list(low)]) if low else ():
        q = np.flatnonzero((scene.piece == piece) & level)
        sub = pieces_of(scene.T[q])
        for s in np.unique(sub):
            f = q[sub == s]
            z = [low[i] for i in f if i in low]
            if not z:
                continue
            up = CLEAR + .1 - min(z)
            V = scene.T[f].reshape(-1, 3)
            if np.ptp(V[:, 2]) > .3 or up > LIFT_MAX:
                continue
            ups[scene.shape[f[0]]].append((V, up))
            log("ceiling lifted", *V.mean(0), np.ptp(V, axis=0), "%.2f m up" % up)
    for i, L in ups.items():
        g, p, o = scene.shapes[i]
        d = cdae.read(p)
        V = np.concatenate([v for v, _ in L])
        U = np.concatenate([np.full(len(v), u) for v, u in L])
        tree = cKDTree(V)
        M, pos = frame(o)
        for m in d["meshes"]:
            if m["type"] or not m["verts"][0]:
                continue
            X = cdae.mesh_arrays(m)["verts"].copy()
            W = X.astype(float) @ M + pos
            dist, j = tree.query(W, distance_upper_bound=.02)
            k = np.isfinite(dist)
            W[k, 2] += U[j[k]]
            X[k] = (W[k] - pos) @ np.linalg.inv(M)
            m["verts"] = (len(X), 12, X.astype("<f4").tobytes())
        save(p, d)
    return len(ups)


# --- small pieces ------------------------------------------------------------------------------------

def hull(P):
    """Half planes (a, b, c) of the plan of P, inside where a x + b y + c <= 0; a box where the plan is a line."""
    try:
        return ConvexHull(P[:, :2]).equations
    except (QhullError, ValueError):
        lo, hi = P[:, :2].min(0), P[:, :2].max(0)
        return np.array([[1, 0, -hi[0]], [-1, 0, lo[0]], [0, 1, -hi[1]], [0, -1, lo[1]]], float)


def inside(H, P, grow):
    return (P[:, :2] @ H[:, :2].T + H[:, 2] <= grow).all(1)


def choose(roads, scene, O):
    """Pieces to take away (bool per piece), signs to move (bool), and how deep each stands in the lane."""
    n = len(scene.box)
    t, s = O[:, 0].astype(int), O[:, 1].astype(int)
    pc = scene.piece[t]
    near = np.where((O[:, 2] < 0) & (O[:, 3] > 0), 0, np.minimum(np.abs(O[:, 2]), np.abs(O[:, 3])))
    depth = np.zeros(n)
    np.maximum.at(depth, pc, roads.w[s] / 2 - near)
    # the house front at every segment and side
    front = np.stack([roads.w / 2] * 2, 1)
    k = scene.big[pc] & ~scene.roofy[t] & (O[:, 4] < WALL_Z)
    np.minimum.at(front[:, 0], s[k & (O[:, 3] > 0)], np.maximum(O[k & (O[:, 3] > 0), 2], 0))
    np.minimum.at(front[:, 1], s[k & (O[:, 2] < 0)], np.maximum(-O[k & (O[:, 2] < 0), 3], 0))
    side = np.where(O[:, 2] + O[:, 3] > 0, 0, 1)
    ahead = np.zeros(n)
    np.maximum.at(ahead, pc, front[s, side] - near)
    sh = scene.pshape
    high = np.full(n, -9.0)
    np.maximum.at(high, pc, O[:, 5])
    small = ~scene.big & ~scene.stay & (high > PAINT)
    gone = small & ~scene.sign & ~scene.furn[sh] & ~scene.proof & (depth > SMALL) & (ahead > SMALL)
    gone |= scene.furn[sh] & (depth > .05)
    for *place, inlane in AWAY:
        gone |= scene.at([place]) & ((depth > .05) | (not inlane))
    move = scene.sign & (depth > .05)
    return gone, move, depth


def attached(roads, scene, gone, depth):
    """The pieces that hang on those that go: most of their corners in its plan, not on the wall behind it. A name
    board, a window or a door that lies on a wall outside the lane stays."""
    more = gone.copy()
    box = scene.box
    order = np.argsort(scene.piece, kind="stable")
    first = np.searchsorted(scene.piece[order], np.arange(len(box) + 1))
    corners = lambda i: scene.T[order[first[i]:first[i + 1]]].reshape(-1, 3)
    c = (box[:, :3] + box[:, 3:6]) / 2
    tree = cKDTree(c[:, :2])
    sh = scene.pshape
    free = ~scene.big & ~scene.sign & (np.diff(first) > 0)
    free &= ~(scene.proof & scene.house[sh] & (scene.size[:, 0] * scene.size[:, 1] > 6))        # a house keeps its roof
    walls = Walls(scene, c[gone])
    for i in np.flatnonzero(gone):
        P = corners(i)
        if not len(P):
            continue
        H = hull(P)
        _, j = roads.tree.query(c[i, :2])
        lat = lambda q: np.abs((q - roads.mid[j]) @ roads.n[j])
        back = lat(P[:, :2]).max()
        r = np.hypot(*scene.size[i, :2]) / 2 + 1.5
        for k in tree.query_ball_point(c[i, :2], r):
            if more[k] or not free[k]:
                continue
            if box[k, 2] < box[i, 2] - .5 or box[k, 5] > box[i, 5] + 1.5 or scene.box[k, 6] > 3 * box[i, 6] + 3:
                continue
            Q = corners(k)
            if inside(H, Q, .15).mean() > .7 and lat(Q[:, :2]).mean() < back - .15:
                more[k] = depth[k] > .05 or not walls.carry(Q)
    return more


class Walls:
    """The upright faces of the houses and of the hand-made fronts near the points c, as samples .15 m apart."""

    def __init__(self, scene, c):
        T = np.zeros((0, 3, 3))
        if len(c):
            k = scene.big[scene.piece] & ~scene.roofy & (nz(scene.T) < .1)
            m = scene.T.mean(1)[:, :2]
            r = np.ptp(scene.T[:, :, :2], axis=1).max(1)
            near = cKDTree(c[:, :2])
            k[k] = near.query(m[k])[0] < r[k] + 6
            T = scene.T[k].astype(float)
        out, part = [np.zeros((0, 3))], []
        for A, B, C in T:
            n = int(max(np.linalg.norm(B - A), np.linalg.norm(C - A)) / .15) + 1
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
            q = (i + j) <= n
            P = A + (B - A) * (i[q] / n)[:, None] + (C - A) * (j[q] / n)[:, None]
            part.append(P)
            if len(part) == 500:                               # only what is near the pieces: all is 2 GB
                P = np.concatenate(part)
                out.append(P[near.query(P[:, :2], distance_upper_bound=6)[0] < 6])
                part = []
        self.P = np.concatenate(out + part)
        self.tree = cKDTree(self.P) if len(self.P) else None

    def carry(self, Q):
        """Does the piece with the corners Q lie on a wall?"""
        return self.tree is not None and (self.tree.query(Q, distance_upper_bound=.3)[0] < .3).mean() > .7

    def behind(self, Q, u, n):
        """How far a flat piece (along u, outside towards n) stands from the wall behind it; None: there is none."""
        if self.tree is None:
            return None
        c = Q.mean(0)
        P = self.P[self.tree.query_ball_point(c, np.linalg.norm(Q - c, axis=1).max() + REACH)]
        s, y = (Q[:, :2] - c[:2]) @ u, (Q[:, :2] - c[:2]) @ n
        ps, py = (P[:, :2] - c[:2]) @ u, (P[:, :2] - c[:2]) @ n
        k = (ps > s.min() + .02) & (ps < s.max() - .02) & (P[:, 2] > Q[:, 2].min()) & (P[:, 2] < Q[:, 2].max()) \
            & (py < y.min() + .04) & (py > y.min() - REACH)
        return float(y.min() - py[k].max()) if k.any() else None


def onto_wall(roads, scene, gone, depth):
    """Doors, windows and signs of the hand-made shops that would go for standing in front of their wall in the lane are
    set flat on it instead: {piece: way}, and gone without them."""
    order = np.argsort(scene.piece, kind="stable")
    first = np.searchsorted(scene.piece[order], np.arange(len(scene.box) + 1))
    c = (scene.box[:, :3] + scene.box[:, 3:6]) / 2
    cloth = np.array(["cloth" in m or "awning" in m for m in scene.mats])
    skin = np.array([any(w in m for w in HARD if w != "metal") for m in scene.mats])
    away = scene.at([a[:4] for a in AWAY])
    flat = {}
    near = np.zeros(len(c), bool)
    if gone.any():
        near = cKDTree(c[gone][:, :2]).query(c[:, :2])[0] < 4
    for i in np.flatnonzero(near & scene.hand & ~scene.big & ~away & (scene.thin < .3) & (scene.size[:, 2] > .04)
                            & (np.diff(first) > 0)):
        q = order[first[i]:first[i + 1]]
        if cloth[scene.mat[q]].any() or (scene.size[i].max() > 3 and skin[scene.mat[q]].mean() > .5):
            continue                                                   # an awning; the skin of the wall itself
        P, u = scene.T[q].reshape(-1, 3).astype(float), scene.along[i]
        n = np.array([-u[1], u[0]])
        _, j = roads.tree.query(c[i, :2])
        n = n if (roads.mid[j] - c[i, :2]) @ n > 0 else -n
        if abs(n @ roads.n[j]) > .6 or scene.size[i, :2].max() < .15:          # not what stands out from the wall
            flat[i] = (P, u, n)
    ids = [i for i in flat if gone[i] or depth[i] > -.2]
    if not ids:
        return {}, gone
    walls = Walls(scene, c[ids])
    dist = {i: walls.behind(*flat[i]) for i in ids}
    on = [i for i in ids if dist[i] is not None and dist[i] < .05]      # they are on it already
    out, left = {}, gone.copy()
    left[on] = False
    ids = np.array([i for i in ids if i not in set(on)], int)
    if not len(ids):
        return out, left
    b = scene.box
    pairs = [(i, j) for i, j in cKDTree(c[ids]).query_pairs(3) if flat[ids[i]][2] @ flat[ids[j]][2] > .97
             and (b[ids[i], :3] - .06 < b[ids[j], 3:6]).all() and (b[ids[j], :3] - .06 < b[ids[i], 3:6]).all()]
    e = np.array(pairs).reshape(-1, 2)
    link = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(ids),) * 2)
    _, l = connected_components(link, directed=False)
    for g in np.unique(l[gone[ids]]):
        q = ids[l == g]
        d = [dist[i] for i in q if dist[i] is not None]
        if not d:
            continue
        D = max(min(d) - .012, 0.0)
        for i in q:
            out[i] = np.r_[-flat[i][2] * D, 0.0]
            left[i] = False
    return out, left


def bare(scene, push):
    """Windows and shutters a pushed front has left without a wall behind them, where they ran on past its corner: the
    pieces that go, and the triangles that go of the others."""
    n = len(scene.box)
    out, bits = np.zeros(n, bool), np.zeros(len(scene.T), bool)
    c = (scene.box[:, :3] + scene.box[:, 3:6]) / 2
    ours = scene.made(("bld_openings",)) & scene.auto[scene.shape]
    cand = np.zeros(n, bool)
    cand[scene.piece[ours]] = True
    cand = np.flatnonzero(cand & ~scene.big)
    b = scene.box[cand]
    most = [np.hypot(*push.at(np.c_[b[:, x], b[:, y], c[cand, 2]]).T) for x in (0, 3) for y in (1, 4)]
    cand = cand[np.max(most, 0) > .1]
    if not len(cand):
        return out, bits
    k = np.isin(scene.piece, cand)
    T, q = scene.T[k].astype(float), scene.piece[k]
    A = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    walls = Walls(scene, c[cand])
    if walls.tree is None:
        return out, bits
    far, all_ = np.zeros(n), np.zeros(n)
    for w in ((.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.34, .33, .33)):
        P = np.einsum("kij,i->kj", T, w)
        np.add.at(far, q, A * (walls.tree.query(P)[0] > .25)), np.add.at(all_, q, A)
    out[cand] = far[cand] > .4 * all_[cand]
    bits[np.flatnonzero(k)[(walls.tree.query(T.mean(1))[0] > .24) & ~out[q]]] = True
    return out, bits


def cut_open(roads, scene, O, gone):
    """Base courses, a church's stone skin and long hand-made pieces across a lane: {shape: {segment: materials}}"""
    t, s = O[:, 0].astype(int), O[:, 1].astype(int)
    mid = (O[:, 2] < .3) & (O[:, 3] > -.3) & (O[:, 5] > PAINT) & (O[:, 4] < WALL_Z)
    hand = np.array([any(o in n for o in OPEN) for n in scene.name])[scene.shape[t]] & ~gone[scene.piece[t]]
    k = (scene.made(SKIN)[t] | (hand & scene.big[scene.piece[t]])) & mid
    out = collections.defaultdict(dict)
    for i, j in zip(t[k], s[k]):
        out[scene.shape[i]].setdefault(int(j), set()).add(str(scene.mats[scene.mat[i]]))
    return out


def take(d, o, tri, plans, lanes, mats, roads):
    """Take the triangles tri (numbers in the finest level) out of the shape; from every level what lies in the plans of
    the pieces taken; and the stone skins inside the lanes (segments)."""
    M, p = frame(o)
    fine = {id(m) for m in cdae.finest_meshes(d)}
    at = 0
    n = 0
    for m in d["meshes"]:
        if m["type"] or not m["indices"][0]:
            continue
        if lanes is not None:
            n += _open(m, d, cdae.mesh_arrays(m)["verts"].astype(float) @ M + p, lanes, mats, roads)
            continue
        k = m["indices"][0] // 3
        gone = np.zeros(k, bool)
        if id(m) in fine:
            q = tri[(tri >= at) & (tri < at + k)] - at
            gone[q] = True
            at += k
        else:
            I, _ = triangles(m, d)
            W = (cdae.mesh_arrays(m)["verts"].astype(float) @ M + p)
            lo, hi = W[I].min(1), W[I].max(1)
            for H, a, b in plans:
                q = np.flatnonzero((lo[:, 2] > a[2] - .15) & (hi[:, 2] < b[2] + .15) & (lo[:, 0] > a[0] - .2)
                                   & (hi[:, 0] < b[0] + .2) & (lo[:, 1] > a[1] - .2) & (hi[:, 1] < b[1] + .2))
                if len(q):
                    gone[q[inside(H, W[I[q]].reshape(-1, 3), .12).reshape(-1, 3).all(1)]] = True
        if gone.any():
            n += int(gone.sum())
            drop(m, gone)
    return n


def lay_paint(lv, roads, log):
    """Step 5: the bus bay's lines at Magliaso, up to 18 cm over the bend of the road, come down on the asphalt."""
    n = 0
    for name, x, y, r in PAINTED:
        for f in glob.glob(lv + "/main/MissionGroup/props/**/items.level.json", recursive=True):
            for o in rows(f):
                sn = o.get("shapeName", "")
                if not sn.endswith(name + ".cdae"):
                    continue

                def way(P):
                    D = np.zeros((len(P), 3))
                    k = np.flatnonzero(np.hypot(P[:, 0] - x, P[:, 1] - y) < r)
                    h = roads.paved.height(P[k, 0], P[k, 1], "near", P[k, 2]) + .03 - P[k, 2]
                    D[k, 2] = np.where((h > -PAINT) & (h < .1), h, 0)
                    return D
                p = lv + sn.split(LEVEL_NAME, 1)[1]
                d = cdae.read(p)
                k = push_shape(d, o, way, lambda m, T: np.char.endswith(m.astype(str), "_stone"))
                if k:
                    save(p, d)
                    log("paint laid on the road", x, y, float(roads.paved.height([x], [y], "high")[0]), [], name)
                    n += 1
    return n


def m_null(m, d):
    """An empty level becomes a null mesh, as cdae writes a level that has none."""
    m.clear()
    m["type"] = 4


def unplace(lv, paths):
    """Take the shapes of which nothing is left out of the level."""
    if not paths:
        return
    names = {f"/levels/{LEVEL_NAME}" + p[len(lv):] for p in paths}
    for f in glob.glob(lv + "/main/MissionGroup/**/items.level.json", recursive=True):
        its = rows(f)
        left = [o for o in its if o.get("shapeName") not in names]
        if len(left) < len(its):
            put_rows(f, left)
    for p in paths:
        os.remove(p)


def _open(m, d, W, lanes, mats, roads):
    """Cut the stone skins of mesh m out of the lanes: split fine near them, then drop what lies inside."""
    p, u, v = roads.mid[lanes], roads.u[lanes], roads.n[lanes]
    e, z, L = roads.w[lanes] / 2, roads.zm[lanes], roads.L[lanes] / 2
    tree = cKDTree(p)

    def inlane(P):
        _, j = tree.query(P[:, :2])
        r = P[:, :2] - p[j]
        return (np.abs((r * v[j]).sum(1)) < e[j]) & (np.abs((r * u[j]).sum(1)) < L[j] + .6) & (P[:, 2] > z[j] - 1) \
            & (P[:, 2] < z[j] + CLEAR)

    def bend(P):                                       # makes split() cut the edges that cross the lane's border
        return np.where(inlane(P), 1.0, 0.0)[:, None]
    I, names = triangles(m, d)
    if not np.isin(names, mats).any():
        return 0
    W = split(m, W, bend, I, .04)
    I, names = triangles(m, d)
    gone = np.isin(names, mats) & inlane(W[I].mean(1))
    if gone.any() and not gone.all():
        drop(m, gone)
    return int(gone.sum())


class Ground:
    """Where a sign may stand: the ground's height, and whether a place is free of roads, paving and buildings."""

    def __init__(self, lv, roads, scene):
        self.lv, self.roads, self.scene = lv, roads, scene
        f = lv + "/main/MissionGroup/roads/surfaces/items.level.json"
        self.surfaces = [o for o in (rows(f) if os.path.exists(f) else ()) if o.get("shapeName", "").endswith(".cdae")
                         and not o["shapeName"].endswith(("_col.cdae", "_far.cdae"))]
        self.box = scene.box[scene.big]
        self.ter = None
        for f in glob.glob(lv + "/main/MissionGroup/**/items.level.json", recursive=True):
            for o in rows(f):
                if o.get("class") == "TerrainBlock":
                    t = glob.glob(lv + "/*.ter")
                    if t:
                        b = np.memmap(t[0], "u1", "r")
                        n = int(np.frombuffer(b[1:5].tobytes(), "<u4")[0])
                        self.ter = np.memmap(t[0], "<u2", "r", 5, (n, n))
                        self.o, self.sq = np.array(o.get("position", (0, 0, 0)), float), float(o.get("squareSize", 1))
                        self.hz = float(o.get("maxHeight", 2048)) / 65535

    def height(self, x, y):
        if self.ter is None:
            return None
        i = np.clip((np.array([x, y]) - self.o[:2]) / self.sq, 0, len(self.ter) - 2)
        a, b = i.astype(int)
        f, g = i - (a, b)
        q = self.ter[b:b + 2, a:a + 2].astype(float) * self.hz + self.o[2]
        return float((q[0, 0] * (1 - f) + q[0, 1] * f) * (1 - g) + (q[1, 0] * (1 - f) + q[1, 1] * f) * g)

    def paving(self, x, y, z):
        """The height of the yard or the platform at a place within 2 m of the height z, or of the ground."""
        for o in self.surfaces:
            T, _ = finest(cdae.read(self.lv + o["shapeName"].split(LEVEL_NAME, 1)[1]), o)
            T = T[(np.abs(T[:, :, :2] - (x, y)).min(1) < 40).all(1) & (nz(T) > .5)]
            h = TriSurface(T).height([x], [y], "near", [z])[0] if len(T) else np.nan
            if abs(h - z) < 2:
                return float(h)
        h = self.height(x, y)
        return z if h is None else h

    def free(self, x, y, z, r):
        """No lane and no paved carriageway within r m at this height, and no building."""
        R = self.roads
        a = np.linspace(0, 2 * np.pi, 9)[:-1]
        px, py = np.r_[x, x + r * np.cos(a)], np.r_[y, y + r * np.sin(a)]
        h = R.paved.height(px, py, "near", np.full(9, z))
        if (np.abs(h - z) < 2.5).any():
            return False
        for j in R.tree.query_ball_point((x, y), 10):
            q = np.array([x, y]) - R.mid[j]
            if abs(q @ R.n[j]) < R.w[j] / 2 + r and abs(q @ R.u[j]) < R.L[j] / 2 + .5 and abs(R.zm[j] - z) < 3:
                return False
        b = self.box
        return not ((b[:, 0] - r < x) & (b[:, 3] + r > x) & (b[:, 1] - r < y) & (b[:, 4] + r > y)
                    & (b[:, 2] < z + 2) & (b[:, 5] > z)).any()

    def place(self, x, y, z, r):
        """The nearest free place: (dx, dy, dz) or None."""
        for d in np.arange(.25, MOVE_MAX + .1, .25):
            n = max(int(2 * np.pi * d / .4), 8)
            for a in np.arange(n) * 2 * np.pi / n:
                X, Y = x + d * np.cos(a), y + d * np.sin(a)
                if self.free(X, Y, z, r):
                    h = self.height(X, Y)
                    if h is None:
                        return X - x, Y - y, 0.0
                    if abs(h - z) < 1.2:
                        return X - x, Y - y, h - z
        return None


def signs(roads, scene, move, ground, log):
    """The way of every sign that stands in a lane, with its plates: {piece: (3,)} (None: it goes)."""
    b, sh = scene.box, scene.pshape
    cand = np.flatnonzero(scene.sign & (np.bincount(scene.piece, minlength=len(b)) > 0))
    out = {}
    if not move.any():
        return out
    c = (b[cand, :2] + b[cand, 3:5]) / 2
    pairs = []
    for i, j in cKDTree(c).query_pairs(3.5):
        p, q = cand[i], cand[j]
        if (b[p, :3] - .06 < b[q, 3:6]).all() and (b[q, :3] - .06 < b[p, 3:6]).all():
            pairs.append((i, j))
    e = np.array(pairs).reshape(-1, 2)
    link = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(cand),) * 2)
    _, l = connected_components(link, directed=False)
    for g in np.unique(l[move[cand]]):
        q = cand[l == g]
        low = q[np.argmin(b[q, 2])]
        x, y = (b[low, :2] + b[low, 3:5]) / 2
        _, j = roads.tree.query((x, y))
        z = roads.zm[j]
        h = roads.paved.height([x], [y], "near", [z])[0]
        z = h if abs(h - z) < 1 else z
        r = max(np.abs(b[q][:, [0, 1, 3, 4]].reshape(-1, 2) - (x, y)).max() + .1, .35)      # the plate clear too
        way = next(((X - a, Y - b_, ground.paving(X, Y, z) - z) for a, b_, X, Y in PLACES
                    if np.hypot(x - a, y - b_) < 1.5), None) or ground.place(x, y, z, r) or ground.place(x, y, z, .35)
        size = b[q, 3:6].max(0) - b[q, :3].min(0)
        log("sign moved" if way else "sign taken away", x, y, z, size, scene.name[sh[low]],
            "" if not way else "to %.1f, %.1f" % (x + way[0], y + way[1]))
        for k in q:
            out[k] = way
    return out


def shift_pieces(d, o, tri, way):
    """Move the triangles tri of the finest level by way (one vector per triangle), and the same corners elsewhere."""
    M, p = frame(o)
    at = 0
    P, U = [], []
    for m in cdae.finest_meshes(d):
        k = m["indices"][0] // 3
        q = (tri >= at) & (tri < at + k)
        I, _ = triangles(m, d)
        W = cdae.mesh_arrays(m)["verts"].astype(float) @ M + p
        P.append(W[I[tri[q] - at]].reshape(-1, 3)), U.append(np.repeat(way[q], 3, axis=0))
        at += k
    P, U = np.concatenate(P), np.concatenate(U)
    tree = cKDTree(P)
    for m in d["meshes"]:
        if m["type"] or not m["verts"][0]:
            continue
        X = cdae.mesh_arrays(m)["verts"].copy()
        W = X.astype(float) @ M + p
        dist, j = tree.query(W, distance_upper_bound=.004)
        k = np.isfinite(dist)
        X[k] = (W[k] + U[j[k]] - p) @ np.linalg.inv(M)
        m["verts"] = (len(X), 12, X.astype("<f4").tobytes())


def small_pieces(lv, roads, scene, gone, moves, lanes, bits, log):
    """Write the shapes without the pieces and the single triangles (bits) that go, and with the signs at their new
    place."""
    b, sh = scene.box, scene.pshape
    away = gone.copy()
    for k, w in moves.items():
        if w is None:
            away[k] = True
    order = np.argsort(scene.piece, kind="stable")
    first = np.searchsorted(scene.piece[order], np.arange(len(b) + 1))
    n, empty = 0, set()
    shapes = set(sh[away]) | set(sh[list(moves)] if moves else ()) | set(lanes) | set(scene.shape[bits])
    for i in sorted(shapes):
        g, p, o = scene.shapes[i]
        d = cdae.read(p)
        here = np.flatnonzero(away & (sh == i))
        there = [k for k, w in moves.items() if w is not None and sh[k] == i]
        T, _ = finest(d, o)                                  # whole pieces, also what lies far from the road
        piece = pieces_of(T) + scene.base[i]
        if there:
            t = [np.flatnonzero(piece == k) for k in there]
            ways = [np.tile(moves[k], (len(q), 1)) for k, q in zip(there, t)]
            shift_pieces(d, o, np.concatenate(t), np.concatenate(ways))
        single = scene.tri[bits & (scene.shape == i)]
        if len(here) or i in lanes or len(single):
            if len(here) or len(single):
                plans = [(hull(T[piece == k].reshape(-1, 3)), b[k, :3], b[k, 3:6]) for k in here]
                n += take(d, o, np.union1d(np.flatnonzero(np.isin(piece, here)), single), plans, None, None, roads)
            if i in lanes:
                k = take(d, o, np.zeros(0, int), [], np.array(sorted(lanes[i])),
                         sorted(set().union(*lanes[i].values())), roads)
                j = sorted(lanes[i])[0]
                if k:
                    log("cut open", *roads.mid[j], roads.zm[j], [], scene.name[i], f"{k} triangles")
        if all(m["type"] or not m["indices"][0] for m in d["meshes"]):
            empty.add(p)
            continue
        for m in d["meshes"]:
            if not m["type"] and not m["indices"][0]:
                m_null(m, d)
        save(p, d)
    unplace(lv, empty)
    for k in np.flatnonzero(gone):
        c = (b[k, :3] + b[k, 3:6]) / 2
        q = order[first[k]:first[k + 1]]
        name = str(scene.mats[scene.mat[q[0]]]) if len(q) else ""
        log("piece taken away", *c, scene.size[k], scene.name[sh[k]], name)
    return n, len(shapes)


PLANTS = ("bush", "hedge", "ferns", "oak", "cypress", "palm")


def plants(lv, roads, log):
    """Bushes and hedges whose foot is in a lane go; lamps there move to its edge, with their light, and so do bins,
    hydrants and the like."""
    lamps = []
    n = 0
    for f in sorted(glob.glob(lv + "/forest/*.forest4.json")):
        base = os.path.basename(f)
        if base.startswith("edge_") or not any(w in base for w in PLANTS + ("light_single", "prop_")):
            continue
        its, hit = rows(f), False
        P = np.array([o["pos"] for o in its], float).reshape(-1, 3)
        kind = np.array([o["type"] for o in its])
        lamp = np.char.find(kind.astype(str), "light_single") >= 0
        bush = np.array([any(w in k for w in PLANTS) for k in kind], bool)
        bin_ = np.char.startswith(kind.astype(str), "prop_") & ~lamp
        q = np.flatnonzero(lamp | bush | bin_)
        if not len(q):
            continue
        out = np.zeros(len(P), bool)
        for i in q:
            for j in roads.tree.query_ball_point(P[i, :2], 7):
                r = P[i, :2] - roads.mid[j]
                y = r @ roads.n[j]
                deep = roads.w[j] / 2 - abs(y)
                if deep < (-.2 if bin_[i] else .1) or abs(r @ roads.u[j]) > roads.L[j] / 2 + .05 \
                        or not -1 < P[i, 2] - roads.zm[j] < 2.5:
                    continue
                if lamp[i]:
                    way = roads.n[j] * np.sign(y) * (deep + .35)
                    log("lamp moved", *P[i], [round(float(deep), 2)], str(kind[i]))
                    lamps.append((P[i].copy(), way))
                    its[i]["pos"] = [round(float(P[i, 0] + way[0]), 4), round(float(P[i, 1] + way[1]), 4), P[i, 2]]
                elif bin_[i]:
                    way = roads.n[j] * np.sign(y) * (deep + .3)
                    log("street object moved", *P[i], [round(float(deep), 2)], str(kind[i]))
                    its[i]["pos"] = [round(float(P[i, 0] + way[0]), 4), round(float(P[i, 1] + way[1]), 4), P[i, 2]]
                else:
                    log("plant taken away", *P[i], [round(float(deep), 2)], str(kind[i]))
                    out[i] = True
                n, hit = n + 1, True
                break
        if hit:
            put_rows(f, [o for o, k in zip(its, out) if not k])
    if not lamps:
        return n
    L = np.array([p for p, _ in lamps])
    for f in glob.glob(lv + "/main/MissionGroup/**/items.level.json", recursive=True):
        its, hit = rows(f), False
        for o in its:
            if o.get("class") in ("SpotLight", "PointLight"):
                p = np.array(o["position"], float)
                d = np.hypot(*(L[:, :2] - p[:2]).T) + np.where(np.abs(L[:, 2] - p[2]) < 12, 0, 99)
                j = int(np.argmin(d))
                if d[j] < 3.5:
                    o["position"] = [round(float(v), 4) for v in p + np.r_[lamps[j][1], 0]]
                    hit = True
        if hit:
            put_rows(f, its)
    return n


# --- the AI line -------------------------------------------------------------------------------------

def recentre(lv, roads, log):
    """Step 5: kept roads whose lane lies over something solid move over to the free asphalt beside it."""
    at = {n: (x, y, r) for n, x, y, r in SHIFT}
    keep = np.array([o.get("name", "") in at for o in roads.items], bool)
    on = keep[roads.road[roads.a]]
    if not on.any():
        return 0
    part = object.__new__(Roads)
    part.items, part.main, part.paved = roads.items, roads.main, roads.paved
    part.P = roads.P[keep[roads.road]]
    part.road = part.P[:, 4].astype(int)
    part.fit()
    walls = Scene(lv, part, 5.0, SKIP[1:])
    if not walls.shapes:
        return 0
    wide = 4.0
    O = walls.scan(part, wide)
    O = O[(O[:, 5] > .3) & (O[:, 4] < 2.5)]
    y = np.arange(-9, 9.01, .1)
    taken = np.zeros((len(part.a), len(y)), bool)
    for s, a, b in zip(O[:, 1].astype(int), O[:, 2], O[:, 3]):
        taken[s] |= (y > a - .15) & (y < b + .15)
    want, room = np.zeros(len(part.a)), part.w.copy()
    spot = np.array([np.hypot(*(part.mid[s] - at[roads.items[part.road[part.a[s]]]["name"]][:2]))
                     < at[roads.items[part.road[part.a[s]]]["name"]][2] for s in range(len(part.a))], bool)
    for s in np.flatnonzero(spot & (taken & (np.abs(y)[None] < part.w[:, None] / 2 - .4)).any(1)):
        q = part.mid[s] + part.n[s] * y[:, None]
        h = part.paved.height(q[:, 0], q[:, 1], "near", np.full(len(y), part.zm[s]))
        ok = ~taken[s] & (np.abs(h - part.zm[s]) < .6)
        for wd in (1, .9, .8, .7):
            wd = max(wd * part.w[s], min(5.0, part.w[s]))
            c = next((c for c in sorted(np.arange(-3.6, 3.61, .1), key=abs)
                      if ok[np.abs(y - c) < wd / 2 - .1].all()), None)
            if c is not None:
                want[s], room[s] = c, wd
                break
    n = 0
    for i in np.unique(part.road[part.a][want != 0]):
        s = np.flatnonzero(part.road[part.a] == i)
        o = roads.items[i]
        A = np.array(o["nodes"], float)
        at_ = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]
        x = np.r_[0, np.cumsum(part.L[s])][:-1] + part.L[s] / 2
        run = want[s]
        if (np.abs(run) > .3).sum() < 3:
            continue
        new = A.copy()
        most = 0
        for k in range(1, len(A) - 1):
            near = np.abs(x - at_[k]) < 6
            v = run[near]
            v = v[np.argmax(np.abs(v))] if len(v) else 0
            if v == 0:
                d = np.abs(x - at_[k])
                m = np.flatnonzero(run != 0)
                m = m[np.argmin(d[m])]
                v = run[m] * max(1 - (d[m] - 6) / 14, 0)
            v *= min(at_[k], at_[-1] - at_[k], 10) / 10
            if near.any() and abs(v) > .1:
                new[k, 3] = min(new[k, 3], room[s][near].min())
            j = s[np.argmin(np.abs(x - at_[k]))]
            new[k, :2] += part.n[j] * v
            h = part.paved.height([new[k, 0]], [new[k, 1]], "near", [A[k, 2]])[0]
            if abs(h - A[k, 2]) < 1.2:
                new[k, 2] = h + .1
            if abs(v) > abs(most):
                most, spot = v, A[k]
        o["nodes"] = np.round(new, 3).tolist()
        log("AI road moved over", *spot[:3], [round(float(most), 2)], o.get("name", ""))
        n += 1
    if n:
        put_rows(roads.path, roads.items)
    return n


def free_run(roads, O):
    """The widest part of the lane with nothing in it, at every segment: from, to (left is plus)."""
    a, b, s = O[:, 2], O[:, 3], O[:, 1].astype(int)
    y = (np.arange(240) + .5) * .05 - 6
    D = np.zeros((len(roads.a), 241), np.int16)
    i, j = np.clip(((a + 6) / .05).astype(int), 0, 239), np.clip(np.ceil((b + 6) / .05).astype(int), 1, 240)
    np.add.at(D, (s, i), 1), np.add.at(D, (s, np.maximum(j, i + 1)), -1)
    full = np.cumsum(D, 1, dtype=np.int16)[:, :240] > 0
    lane = np.abs(y)[None] < roads.w[:, None] / 2
    best, run, to = np.zeros(len(roads.a)), np.zeros(len(roads.a)), np.zeros(len(roads.a))
    for k in range(240):
        run = np.where(lane[:, k] & ~full[:, k], run + .05, 0)
        to = np.where(run > best, y[k] + .025, to)
        best = np.maximum(best, run)
    return to - best, to


def narrow(lv, roads, O, log):
    """Step 7: where something still takes over NARROW m of a lane (a big house, a bridge's rail) the AI road runs
    through what is free: narrower and moved to its middle. A quiet road that ends in a building ends before it. The
    nodes where roads join stay where they are."""
    a, b = free_run(roads, O)
    lost = roads.w - (b - a)
    ends = np.concatenate([np.array(o["nodes"], float)[:, :2] for o in roads.items
                           if o.get("class") == "DecalRoad" and len(o.get("nodes", ())) > 1])
    own = np.concatenate([np.full(len(o["nodes"]), i) for i, o in enumerate(roads.items)
                          if o.get("class") == "DecalRoad" and len(o.get("nodes", ())) > 1])
    tree = cKDTree(ends)
    joint = lambda p, i: any(own[j] != i for j in tree.query_ball_point(p[:2], .8))
    rd = roads.road[roads.a]
    n = 0
    for i in np.unique(rd[lost > NARROW]):
        o, s = roads.items[i], np.flatnonzero(rd == i)
        A = np.array(o["nodes"], float)
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]
        x1 = np.cumsum(roads.L[s])
        x0 = x1 - roads.L[s]
        bad = np.flatnonzero(lost[s] > NARROW)
        for q in np.split(bad, np.flatnonzero(np.diff(bad) > 6) + 1)[::-1]:      # from the end: the nodes before stay
            xa, xb = x0[q[0]] - 1.5, x1[q[-1]] + 1.5
            near = s[(x1 > xa) & (x0 < xb)]
            lo, hi = a[near].max(), b[near].min()
            where = (*roads.mid[s[q[np.argmax(lost[s[q]])]]], roads.zm[s[q[0]]])
            name = o.get("name", "")
            w = hi - lo - .1
            if w < min(AI_LANE, roads.w[near].min() - .1):
                first, last = xa < 3, xb > at[-1] - 3
                if not roads.main[i] and last and not first and not joint(A[-1], i) and xa > 8:
                    k = int(np.searchsorted(at, xa))
                    P = [np.interp(xa, at, A[:, c]) for c in range(4)]
                    A = np.r_[A[:k], [P]] if xa - at[k - 1] > 1 else A[:k]
                    log("AI road ends before it", *where, [round(float(at[-1] - xa), 1)], name)
                elif not roads.main[i] and first and not last and not joint(A[0], i) and xb < at[-1] - 8 \
                        and q[0] == bad[0]:
                    k = int(np.searchsorted(at, xb))
                    P = [np.interp(xb, at, A[:, c]) for c in range(4)]
                    A = np.r_[[P], A[k:]] if at[k] - xb > 1 else A[k:]
                    log("AI road ends before it", *where, [round(float(xb), 1)], name)
                else:
                    log("no room for a lane", *where, [round(float(b[near].min() - a[near].max()), 2)], name)
                    continue
                at = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]
                n += 1
                continue
            c = (lo + hi) / 2
            R = max(5.0, abs(c) / .12)
            x = np.array([xa - R, xa, xb, xb + R])
            inner = (at > x[0] - .3) & (at < x[3] + .3)
            if x[0] < .5 or x[3] > at[-1] - .5 or any(joint(p, i) for p in A[inner]):
                log("lane left as it is at a junction", *where, [round(float(lost[s[q]].max()), 2)], name)
                continue
            keep = ~((np.abs(at[:, None] - x[None]) < 1.5).any(1)) | (np.arange(len(at)) % (len(at) - 1) == 0)
            t = np.sort(np.r_[at[keep], x])
            P = np.stack([np.interp(t, at, A[:, k]) for k in range(4)], 1)
            f = np.interp(t, x, [0, 1, 1, 0], left=0, right=0)
            j = np.clip(np.searchsorted(x1, t), 0, len(s) - 1)
            P[:, :2] += roads.n[s[j]] * (c * f)[:, None]
            P[:, 3] = np.minimum(P[:, 3], P[:, 3] * (1 - f) + w * f)
            A = P
            at = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, :2], axis=0).T))]
            log("AI lane narrowed", *where, [round(float(w), 2), round(float(c), 2)], name)
            n += 1
        o["nodes"] = np.round(A, 3).tolist()
    if n:
        put_rows(roads.path, roads.items)
    return n


def measure(roads, scene, O):
    """The lane that is left: stretches (m of road) by what stands in them, without fronts within SLACK."""
    if not len(O):
        return dict(any=0, half_metre=0, metre=0, under_2_4=0)
    a, b = free_run(roads, O)
    best = b - a
    lost = roads.w - best
    return dict(any=int((lost > .15).sum()), half_metre=int((lost > .5).sum()), metre=int((lost > 1).sum()),
                under_2_4=int((best < np.minimum(2.4, roads.w - .2)).sum()))


def road_buildings_step(root, report=None):
    lv = os.path.join(str(root), "levels", LEVEL_NAME)
    mark = os.path.join(lv, MARK)
    if os.path.exists(mark):
        print("road_buildings: this level had it already, nothing changed")
        return None
    t0 = time.time()
    items = []

    def log(what, x, y, z, size, *about):
        items.append(dict(what=what, at=[round(float(v), 1) for v in (x, y, z)],
                          size=[round(float(v), 2) for v in size], about=" ".join(str(a) for a in about if a)))
    roads = Roads(lv)
    rep = {}
    if len(roads.a):
        scene = Scene(lv, roads)
        if scene.shapes:
            O = scene.scan(roads)
            rep["before"] = measure(roads, scene, O)
            push, rep["shapes_pushed"] = fronts(lv, roads, scene, O, log)
            scene = None                                   # one at a time: a scene is over a gigabyte
            scene = Scene(lv, roads)
            O = scene.scan(roads)
            gone, move, depth = choose(roads, scene, O)
            lost, bits = bare(scene, push)
            gone |= lost
            gone = attached(roads, scene, gone, depth)
            flat, gone = onto_wall(roads, scene, gone, depth)
            for k, w in flat.items():
                if np.abs(w).max() > 0:
                    c = (scene.box[k, :3] + scene.box[k, 3:6]) / 2
                    log("set back on its wall", *c, scene.size[k], scene.name[scene.pshape[k]],
                        "%.2f m" % np.hypot(*w[:2]))
            moves = signs(roads, scene, move, Ground(lv, roads, scene), log)
            moves.update(flat)
            lanes = cut_open(roads, scene, O, gone)
            rep["triangles_gone"], rep["shapes_cut"] = small_pieces(lv, roads, scene, gone, moves, lanes, bits,
                                                                           log)
            scene = None                                   # one at a time: a scene is over a gigabyte
            scene = Scene(lv, roads)
            O = scene.scan(roads)
            none = np.zeros(len(scene.box), bool)
            rep["shapes_eaves"] = eaves(lv, roads, scene, O, none, log)
            rep["shapes_ceilings"] = ceilings(lv, roads, scene, O, none, log)
        rep["paint"] = lay_paint(lv, roads, log)
        rep["plants_lamps"] = plants(lv, roads, log)
        rep["ai_roads"] = recentre(lv, roads, log)
        if scene.shapes:
            scene = roads = O = push = None
            roads = Roads(lv)
            scene = Scene(lv, roads, .5, SKIP_AI)
            O = scene.scan(roads)
            same = np.array([not g.startswith(SKIP) for g, _, _ in scene.shapes])[scene.shape[O[:, 0].astype(int)]]
            rep["after"] = measure(roads, scene, O[same])                # what was measured before, in the old lanes
            scene = None
            rep["ai_lanes"] = narrow(lv, roads, O[O[:, 4] < AI_CLEAR], log)
    rep["count"] = dict(collections.Counter(i["what"] for i in items))
    rep["seconds"] = round(time.time() - t0)
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    _write(mark, json.dumps(rep["count"]).encode())
    if isinstance(report, (str, os.PathLike)):
        with open(report, "w", encoding="utf-8") as f:
            json.dump(dict(rep, items=items), f, indent=1)
    b, a = rep.get("before", {}), rep.get("after", {})
    print("road_buildings:", ", ".join(f"{v} {k}" for k, v in rep["count"].items()) or "nothing in the roads",
          f"| metres of road with over 0.5 m of the lane taken: {b.get('half_metre', 0)} -> {a.get('half_metre', 0)}",
          f"| {rep['seconds']} s")
    return rep


if __name__ == "__main__":
    road_buildings_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
