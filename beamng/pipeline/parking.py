"""Parking spots for the game's parked cars (v3.0 review), in the built level.

Up to v3.0 the car parks of the map were empty asphalt: the game fills a level with parked cars (the "parked
vehicles" of its traffic) only on the parking spots of the level's city.sites.json, and the level had none.
Here every car park OpenStreetMap records on the map (amenity=parking: surface, street side, lane, or no kind
given; not underground, multi-storey or on a roof, whose decks the map does not have) and every single
parking space (amenity=parking_space) gets spots:
- a space mapped on its own: one spot, along its long side;
- a car park narrower than PARALLEL_MAX m (a strip along a street): one row of spots end to end along it,
  PARALLEL_LEN m each;
- a wider one: rows of spots across its long axis, SPOT_W m wide and SPOT_LEN m deep, in pairs back to back
  with an aisle of AISLE m between the pairs (as a car park is painted).
The spots on a paved surface are painted as in Switzerland: white lines PAINT_W m wide, the two sides and the
back of the bays across a car park, the whole outline of the bays along a street (art/shapes/roads/
parking_paint_*.dae in MissionGroup/roads/markings, the road paint's material).
A spot is kept only inside its car park (EDGE m in from its outline), never on an AI road's lane (LANE_CLEAR m
beyond its half width), never on a building, a wall or a lamp post, and only on ground that is level enough
(MAX_TILT across the spot); its height that of the paved surface there, else the terrain. The spots go into
levels/<level>/city.sites.json as the vanilla levels have them (single spots, a probability each), where the
game's traffic finds them: with parked vehicles on in the traffic settings, it puts cars in the spots near the
player and moves them along as the player drives.

v3.2 (michi 2026-12-18, "i parcheggi tipo davanti alla coop di magliaso sono tutti sbagliati"): the bays drawn by the
rules above had nothing to do with the real ones. Across the Coop of Magliaso the car park is three blocks of
perpendicular bays; the rule laid one grid across the whole outline, and OSM's parking_space strips of 6, 7 and 14
places each became ONE long spot lying along the strip. Now:
- measure (cloud session, from the SWISSIMAGE crops parking_ref.py takes round every OSM car park): the white bay lines
  of each car park, found as a comb of thin bright lines (brighter than the asphalt on both sides) at a common angle
  and a spacing of PERP_P m, NL of them in a row (cars hide some, so a mean over the comb, not every line), with a
  threshold set per car park against the same search turned 45 degrees. Rows are regularised (one spacing, one
  phase, one depth). Output dati/parking_bays.json.gz {osm id: [[x, y, dx, dy, length, width, kind], ...]}.
- the step lays the spots and the paint of the measured bays; a car park the photo shows no lines in keeps spots
  along its long sides only (edge_rects, no paint); an OSM parking_space of several places is cut into its bays.
A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish parking.
Idempotent (it rewrites the spots and the paint shapes), so it patches a built zip (with .dae shapes).
    python parking.py measure CROPS_DIR      dati/parking_bays.json.gz from the crops of parking_ref.py
"""
import gzip, json, math, os, re, shutil, sys, tempfile, time, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import osm
from config import LEVEL_NAME
from markings_net import LIFT, read_items, shape_tris, up_faces
from road_mesh import TriSurface

KINDS = (None, "surface", "street_side", "lane", "layby", "sheds", "carports")   # amenity=parking kept
SPOT_W, SPOT_LEN, AISLE = 2.5, 5.0, 6.0     # m
PARALLEL_MAX = 4.2                          # m: narrower car parks are one row along their length
PARALLEL_LEN = 6.0                          # m of kerb per car parked along a street
EDGE = 0.2                                  # m in from the outline of the car park
LANE_CLEAR = 0.5                            # m beyond the half width of an AI road
OBST_GROUPS = ("buildings", "walls")        # MissionGroup groups whose meshes no spot may overlap
PROP_GROUPS = ("street_lights", "street_life", "osm/furniture", "country_poles", "fuel")
SHAPE_REACH = 300.0                         # m: the farthest a mesh reaches from its tile's origin
OBST_STEP = 0.4                             # m between the samples of their vertical faces
MAX_TILT = 0.12                             # rise over run across a spot at most
PROBABILITY = 0.6                           # of a spot being taken when the game fills the spots near the player
MIN_AREA = 25.0                             # m2: smaller car parks are left out
SITES = "city.sites.json"
PAINT_W = 0.12                              # m, the white lines of the bays
PAINT_MAT = "mp_road_paint"                 # markings_rules.PAINT["white"]
PAINT_TILE = 512.0                          # m, a mesh of paint per tile
PAINT_SHAPE = re.compile(r"art/shapes/roads/parking_paint_[-+]\d+_[-+]\d+\.c?dae$")
MEASURED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "parking_bays.json.gz")
BAY_IN = 0.6                                # share of a measured bay inside its car park (buffered by BAY_BUF m)
BAY_BUF = 1.0
BAY_CLEAR = 0.8                             # m: edge spots keep this far from the measured bays
SPACE_PERP = 4.0                            # m: a parking_space strip this deep holds cars across it


def spot_rects(poly):
    """[(centre (2,), unit direction of the car's length (2,), length, width)] of the spots of a car park."""
    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return []
    R = np.asarray(rect.exterior.coords)[:4]
    e0, e1 = R[1] - R[0], R[2] - R[1]
    if np.hypot(*e0) < np.hypot(*e1):
        R = np.roll(R, -1, axis=0)
        e0, e1 = R[1] - R[0], R[2] - R[1]
    L, W = float(np.hypot(*e0)), float(np.hypot(*e1))
    u, v = e0 / max(L, 1e-9), e1 / max(W, 1e-9)              # u: the long axis, v: across
    out = []
    if W < PARALLEL_MAX:                                     # a strip along a street: end to end
        n = int((L - 2 * EDGE) // PARALLEL_LEN)
        s0 = (L - n * PARALLEL_LEN) / 2
        for k in range(n):
            out.append((R[0] + u * (s0 + (k + 0.5) * PARALLEL_LEN) + v * W / 2, u, PARALLEL_LEN - 0.6, 2.2))
        return out
    # rows across the long axis: spot, spot, aisle, spot, spot, aisle, ... from one long side
    offs, o = [], EDGE
    while o + SPOT_LEN <= W - EDGE + 1e-6:
        offs.append(o + SPOT_LEN / 2)
        o += SPOT_LEN
        if len(offs) % 2 == 0:
            o += AISLE
    n = int((L - 2 * EDGE) // SPOT_W)
    s0 = (L - n * SPOT_W) / 2
    for i, off in enumerate(offs):
        d = v if i % 2 == 0 else -v                          # the cars of a pair face the aisle between them
        for k in range(n):
            out.append((R[0] + u * (s0 + (k + 0.5) * SPOT_W) + v * off, d, SPOT_LEN - 0.4, SPOT_W - 0.3))
    return out



def edge_rects(poly):
    """Spots of a car park whose lines the photo does not show: one row of perpendicular spots along each long side
    (one side only when the car park is too narrow for two rows and an aisle), or end to end along a narrow strip.
    The grid of spot_rects filled the middle of such car parks, where cars drive (and stand trees)."""
    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return []
    R = np.asarray(rect.exterior.coords)[:4]
    e0, e1 = R[1] - R[0], R[2] - R[1]
    if np.hypot(*e0) < np.hypot(*e1):
        R = np.roll(R, -1, axis=0)
        e0, e1 = R[1] - R[0], R[2] - R[1]
    L, W = float(np.hypot(*e0)), float(np.hypot(*e1))
    if W < PARALLEL_MAX or W >= 2 * SPOT_LEN + 2 * AISLE + 2 * SPOT_LEN:   # strips; big car parks: the old grid
        return spot_rects(poly)
    u, v = e0 / max(L, 1e-9), e1 / max(W, 1e-9)
    offs = [(EDGE + SPOT_LEN / 2, -v)]
    if W >= 2 * SPOT_LEN + AISLE:
        offs.append((W - EDGE - SPOT_LEN / 2, v))
    n = int((L - 2 * EDGE) // SPOT_W)
    s0 = (L - n * SPOT_W) / 2
    return [(R[0] + u * (s0 + (k + 0.5) * SPOT_W) + v * off, d, SPOT_LEN - 0.4, SPOT_W - 0.3)
            for off, d in offs for k in range(n)]


def space_rects(poly, capacity):
    """The places of an OSM parking_space (often a whole row of bays: capacity 6, 7, 14 across the Coop of Magliaso,
    which up to v3.2 became ONE spot lying along the row): its places side by side across a deep strip, end to end
    along a shallow one, as many as its capacity says (else as fit)."""
    r = poly.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return []
    R = np.asarray(r.exterior.coords)[:4]
    e0, e1 = R[1] - R[0], R[2] - R[1]
    if np.hypot(*e0) < np.hypot(*e1):
        R = np.roll(R, -1, axis=0)
        e0, e1 = R[1] - R[0], R[2] - R[1]
    L, W = float(np.hypot(*e0)), float(np.hypot(*e1))
    u, v = e0 / max(L, 1e-9), e1 / max(W, 1e-9)
    deep = W >= SPACE_PERP
    n = capacity or max(1, int(round(L / (SPOT_W if deep else PARALLEL_LEN))))
    if deep and L / n < 1.9:                     # more places than fit across: rows of two (back to back)
        n = max(1, int(round(L / SPOT_W)))
    step = L / n
    out = []
    for k in range(n):
        c = R[0] + u * (k + 0.5) * step + v * W / 2
        if deep:
            out.append((c, v, min(W, SPOT_LEN) - 0.4, step - 0.3, "perp"))
        else:
            out.append((c, u, step - 0.6, min(W, 2.5) - 0.3, "para"))
    return out

def spot_poly(c, d, length, width):
    n = np.array([-d[1], d[0]])
    return shapely.Polygon([c + d * a * length / 2 + n * b * width / 2 for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))])


def quat_z(d):
    """Quaternion [x, y, z, w] of the turn about z that takes the local y axis to the direction d."""
    th = math.atan2(-d[0], d[1])
    return [0.0, 0.0, math.sin(th / 2), math.cos(th / 2)]


class Ground:
    """Height of the paved surfaces of the level, else of the terrain, at points (x, y)."""

    def __init__(self, zi, lv):
        import walls as pw
        blk = next(o for o in read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
                   if o.get("class") == "TerrainBlock")
        self.z0, self.maxh = float(blk["position"][2]), float(blk["maxHeight"])
        self.x0, self.y0, self.sq = float(blk["position"][0]), float(blk["position"][1]), float(blk.get("squareSize", 1.0))
        self.n, self.q, _, _ = pw.read_ter(zi.read(f"{lv}/theTerrain.ter"))
        surf = shape_tris(zi, lv, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"))
        self.S = TriSurface(np.concatenate([up_faces(t) for t in surf.values()]))

    def terrain(self, x, y):
        c = np.clip((np.asarray(x) - self.x0) / self.sq, 0, self.n - 1.001)
        r = np.clip((np.asarray(y) - self.y0) / self.sq, 0, self.n - 1.001)
        c0, r0 = c.astype(int), r.astype(int)
        fc, fr = c - c0, r - r0
        q = self.q                     # (cast only the four corners: a float copy of the whole grid per call took 20 min)
        h = (q[r0, c0] * (1 - fc) * (1 - fr) + q[r0, c0 + 1] * fc * (1 - fr) + q[r0 + 1, c0].astype(np.float64)
             * (1 - fc) * fr + q[r0 + 1, c0 + 1] * fc * fr)
        return self.z0 + h / 65535.0 * self.maxh

    def height(self, x, y):
        zt = self.terrain(x, y)
        zs = self.S.height(x, y, "near", zhint=zt)
        return np.where(np.isfinite(zs) & (np.abs(zs - zt) < 1.5), zs, zt)

    def paved(self, x, y):
        """Height of the paved surface (NaN where there is none)."""
        zt = self.terrain(x, y)
        zs = self.S.height(x, y, "near", zhint=zt)
        return np.where(np.isfinite(zs) & (np.abs(zs - zt) < 1.5), zs, np.nan)


def pavements(zi, lv):
    """The raised pavements (roads/sidewalks, sidewalks.py) as a TriSurface, or None on a level without them."""
    f = f"{lv}/main/MissionGroup/roads/sidewalks/items.level.json"
    if f not in zi.NameToInfo:
        return None
    tris = shape_tris(zi, lv, read_items(zi, f))
    T = [up_faces(t) for t in tris.values()]
    T = [t for t in T if len(t)]
    return TriSurface(np.concatenate(T)) if T else None


def bay_lines(c, d, L, W, parallel, back=True):
    """Segments ((2,), (2,)) of the paint of a bay: its two long sides and its back (the end away from the
    aisle), or its whole outline along a street. A measured bay has no known aisle end: its two sides only."""
    n = np.array([-d[1], d[0]])
    a, b = c - d * L / 2, c + d * L / 2                       # a: the aisle end (the car's front faces d)
    p = [a + n * W / 2, b + n * W / 2, b - n * W / 2, a - n * W / 2]
    segs = [(p[0], p[1]), (p[3], p[2])] + ([(p[1], p[2])] if back or parallel else [])
    if parallel:
        segs.append((p[0], p[3]))
    return segs


def paint_mesh(segs, ground, builders):
    """White strips PAINT_W m wide along the segments, LIFT m over the paved surface, into builders per tile."""
    for A, B in segs:
        L = float(np.hypot(*(B - A)))
        if L < 0.3:
            continue
        k = max(1, int(np.ceil(L / 0.5)))
        P = A[None] + (B - A)[None] * np.linspace(0, 1, k + 1)[:, None]
        t = (B - A) / L
        nrm = np.array([-t[1], t[0]]) * PAINT_W / 2
        Lp, Rp = P + nrm, P - nrm
        zl, zr = ground.paved(Lp[:, 0], Lp[:, 1]), ground.paved(Rp[:, 0], Rp[:, 1])
        ok = np.isfinite(zl) & np.isfinite(zr)
        for i in range(k):
            if not (ok[i] and ok[i + 1]):
                continue
            a, b = np.r_[Rp[i], zr[i] + LIFT], np.r_[Rp[i + 1], zr[i + 1] + LIFT]
            c_, d_ = np.r_[Lp[i + 1], zl[i + 1] + LIFT], np.r_[Lp[i], zl[i] + LIFT]
            V = np.array([a, b, c_, a, c_, d_])
            key = tuple(np.floor(P[i] / PAINT_TILE).astype(int).tolist())
            builders.setdefault(key, bng.MeshBuilder()).add(PAINT_MAT, V, uvs=V[:, :2], normals=np.repeat([[0, 0, 1.0]], 6, 0))


def obstacles(zi, lv, near_pts, near_r):
    """(tree of points every OBST_STEP m along the vertical faces of the building and wall meshes, the lamp
    posts among them), only within near_r m of the points near_pts (the car parks)."""
    import optimize_level
    ptree = cKDTree(near_pts)
    out = []
    for g in OBST_GROUPS:
        f = f"{lv}/main/MissionGroup/{g}/items.level.json"
        if f not in zi.NameToInfo:
            continue
        for o in read_items(zi, f):
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo:
                continue
            if ptree.query(o.get("position", [0, 0, 0])[:2])[0] > near_r + SHAPE_REACH:
                continue                                 # a tile of meshes far from every car park
            try:
                V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
            except (AttributeError, ValueError):
                continue
            W = V + np.asarray(o.get("position", [0, 0, 0]), np.float64)
            for _, idx in parts:
                t = W[idx[:, 0]].reshape(-1, 3, 3)
                t = t[ptree.query(t.mean(1)[:, :2], distance_upper_bound=near_r)[0] < near_r]
                if not len(t):
                    continue
                cz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                vert = np.abs(cz[:, 2]) < 0.05 * np.linalg.norm(cz, axis=1) + 1e-9
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    A, B = t[vert, a, :2], t[vert, b, :2]
                    n = np.clip(np.ceil(np.hypot(*(B - A).T) / OBST_STEP), 1, 200).astype(int)
                    for k in np.unique(n):
                        m = n == k
                        f_ = np.linspace(0, 1, k + 1)
                        out.append((A[m, None] + (B[m] - A[m])[:, None] * f_[None, :, None]).reshape(-1, 2))
    for g in PROP_GROUPS:                        # lamp posts, bins, benches, planters: by their position
        f = f"{lv}/main/MissionGroup/props/{g}/items.level.json"
        if f in zi.NameToInfo:
            out.append(np.array([o["position"][:2] for o in read_items(zi, f) if o.get("class") == "TSStatic"
                                 and "/levels/" + LEVEL_NAME + "/" not in o.get("shapeName", "")]).reshape(-1, 2))
    Q = np.concatenate(out) if out else np.zeros((1, 2)) + 1e9
    return cKDTree(Q), Q


def parking_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    ways, _ = osm.load()
    parks = []
    for w in ways:
        t = w["tags"]
        a = t.get("amenity")
        if a not in ("parking", "parking_space") or len(w["xy"]) < 4 or not np.allclose(w["xy"][0], w["xy"][-1]):
            continue
        if a == "parking" and t.get("parking") not in KINDS:
            continue
        if t.get("access") in ("private", "no") and a == "parking":
            continue
        p = shapely.Polygon(w["xy"]).buffer(0)
        if p.is_empty or p.area < (8.0 if a == "parking_space" else MIN_AREA):
            continue
        parks.append((a, w["id"], p, t))
    # the AI lanes: their axis points and half widths
    pts, half = [], []
    for road in read_items(zi, f"{lv}/main/MissionGroup/AIRoads/items.level.json"):
        nd = np.asarray(road.get("nodes", []), np.float64)
        if len(nd) < 2:
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(nd[:, :2], axis=0).T))]
        sd = np.linspace(0, s[-1], max(int(s[-1]), 1) + 1)
        pts.append(np.column_stack([np.interp(sd, s, nd[:, 0]), np.interp(sd, s, nd[:, 1])]))
        half.append(np.interp(sd, s, nd[:, 3]) / 2)
    P, H = np.concatenate(pts), np.concatenate(half)
    lanes = cKDTree(P)
    hmax = float(H.max())
    ground = Ground(zi, lv)
    cent = np.array([p.centroid.coords[0] for _, _, p, _ in parks]).reshape(-1, 2)
    rmax = max((math.hypot(*np.ptp(np.asarray(p.exterior.coords), axis=0)) / 2 for _, _, p, _ in parks), default=0)
    otree, opts = obstacles(zi, lv, cent, rmax + 2.0)
    measured = json.load(gzip.open(MEASURED, "rt"))["bays"] if os.path.exists(MEASURED) else {}
    lots_measured = [p for a, wid, p, _ in parks if a == "parking" and measured.get(str(wid))]
    tree_measured = shapely.STRtree(lots_measured) if lots_measured else None
    space_polys = [p for a, _, p, _ in parks if a == "parking_space"]
    tree_spaces = shapely.STRtree(space_polys) if space_polys else None
    kerbs = pavements(zi, lv)
    rep = {"car_parks": len(parks), "measured_car_parks": len(lots_measured), "spots": 0, "painted_spots": 0,
           "kinds": {"measured": 0, "space": 0, "edge": 0},
           "left_out": {"lane": 0, "obstacle": 0, "outside": 0, "tilt": 0, "pavement": 0}}
    spots, segs, seg_seen = [], [], set()
    for a, wid, poly, tags in parks:
        inner = poly.buffer(-EDGE + 0.05)
        loose = poly.buffer(BAY_BUF)
        cands = []                     # (centre, direction of the car, length, width, paint: None / "perp" / "para", source)
        if a == "parking" and measured.get(str(wid)):
            for x, y, dx, dy, L, W, kind in measured[str(wid)]:
                cands.append((np.array([x, y]), np.array([dx, dy]), L - 0.4, W - 0.3, kind, "measured"))
            # the measure misses rows (angled bays, faded or hidden lines): edge spots clear of every measured bay
            seen = shapely.union_all([spot_poly(c, d, L, W) for c, d, L, W, _, _ in cands]).buffer(BAY_CLEAR)
            cands += [(c, d, L, W, None, "edge") for c, d, L, W in edge_rects(poly)
                      if not spot_poly(c, d, L, W).intersects(seen)]
        elif a == "parking":
            if tree_spaces is not None and any(space_polys[i].intersection(poly).area > 0.5 * space_polys[i].area
                                               for i in tree_spaces.query(poly)):
                continue                                     # its parking_space rows are its places
            cands = [(c, d, L, W, None, "edge") for c, d, L, W in edge_rects(poly)]
        else:
            c0 = poly.centroid
            if tree_measured is not None and any(lots_measured[i].buffer(BAY_BUF).contains(c0)
                                                 for i in tree_measured.query(c0)):
                continue                                     # inside a car park whose bays were measured
            cap = tags.get("capacity", "")
            cap = int(cap) if cap.isdigit() and 0 < int(cap) < 60 else 0
            cands = [(c, d, L, W, kind, "space") for c, d, L, W, kind in space_rects(poly, cap)]
        for c, d, L, W, paint, src in cands:
            sp = spot_poly(c, d, L, W)
            if src == "measured":
                if sp.intersection(loose).area < BAY_IN * sp.area:
                    rep["left_out"]["outside"] += 1
                    continue
            elif src == "edge" and not inner.contains(sp):
                rep["left_out"]["outside"] += 1
                continue
            near = lanes.query_ball_point(sp.centroid.coords[0], hmax + LANE_CLEAR + max(L, W))
            if near:
                near = np.asarray(near)
                dd = shapely.distance(sp, shapely.points(P[near]))
                if (dd < H[near] + LANE_CLEAR).any():
                    rep["left_out"]["lane"] += 1
                    continue
            oi = otree.query_ball_point(c, math.hypot(L, W) / 2 + 0.3)
            if oi and shapely.contains_xy(sp.buffer(0.2), opts[oi, 0], opts[oi, 1]).any():
                rep["left_out"]["obstacle"] += 1
                continue
            corners = np.asarray(sp.exterior.coords)[:4]
            if kerbs is not None and np.isfinite(kerbs.height(np.r_[corners[:, 0], c[0]], np.r_[corners[:, 1], c[1]],
                                                              "high")).any():
                rep["left_out"]["pavement"] += 1          # a car spawned on a raised kerb jumps (sidewalks.py)
                continue
            zc = ground.height(corners[:, 0], corners[:, 1])
            if (zc.max() - zc.min()) / max(L, W) > MAX_TILT:
                rep["left_out"]["tilt"] += 1
                continue
            z = float(ground.height([c[0]], [c[1]])[0])
            rep["kinds"][src] += 1
            # (oldId below: the game's sites index their spots by it and stop loading the level without it)
            if paint and np.isfinite(ground.paved([c[0]], [c[1]])[0]):
                rep["painted_spots"] += 1
                for A, B in bay_lines(c, d, L + 0.4, W + 0.3, paint == "para", back=src != "measured"):
                    key = (round(float(A[0] + B[0]), 1), round(float(A[1] + B[1]), 1))   # a side two bays share once
                    if key not in seg_seen:
                        seg_seen.add(key)
                        segs.append((A, B))
            spots.append({"name": f"parking_{wid}_{len(spots)}", "oldId": len(spots) + 1, "pos": [round(float(c[0]), 3), round(float(c[1]), 3), round(z, 3)],
                          "rot": [round(v, 6) for v in quat_z(d)], "scl": [round(W + 0.3, 2), round(L + 0.4, 2), 3],
                          "isMultiSpot": False, "color": [1, 1, 1],
                          "customFields": {"names": ["probability"], "tags": {}, "types": {"probability": "number"},
                                           "values": {"probability": PROBABILITY}}})
    rep["spots"] = len(spots)
    sites = {"description": "Parking spots of the map's car parks (parking.py)", "dir": f"/levels/{LEVEL_NAME}/",
             "filename": SITES, "name": SITES, "locations": {}, "zones": [], "parkingSpots": spots}
    name = f"{lv}/{SITES}"
    if name in zi.NameToInfo:                                 # keep the zones and locations of an earlier file
        old = json.loads(zi.read(name))
        sites["zones"], sites["locations"] = old.get("zones", []), old.get("locations", {})
    new_files = {name: json.dumps(sites, indent=1).encode("utf-8")}
    # the white bays
    builders = {}
    paint_mesh(segs, ground, builders)
    rep["paint_lines"] = len(segs)
    mk_items = f"{lv}/main/MissionGroup/roads/markings/items.level.json"
    mk = [o for o in read_items(zi, mk_items) if not PAINT_SHAPE.search(o.get("shapeName", ""))]
    parent = next((o["__parent"] for o in mk if "__parent" in o), "markings")
    tmp = tempfile.mkdtemp(prefix="magliaso_parking_")
    try:
        for (tx, ty), mb in sorted(builders.items()):
            rel = f"art/shapes/roads/parking_paint_{tx:+03d}_{ty:+03d}.dae"
            origin = np.array([(tx + 0.5) * PAINT_TILE, (ty + 0.5) * PAINT_TILE, 0.0])
            f = os.path.join(tmp, "p.dae")
            mb.write_dae(f, name=f"parking_paint_{tx}_{ty}", origin=origin)
            new_files[f"{lv}/{rel}"] = open(f, "rb").read()
            ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", origin, collision=False, decal=False)
            ob["__parent"] = parent
            mk.append(ob)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    new_files[mk_items] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in mk) + "\n").encode("utf-8")
    now = time.localtime()[:6]
    with zi.writer() as zo:
        for i in zi.infolist():
            if i.filename not in new_files and not PAINT_SHAPE.search(i.filename):
                zo.writestr(i, zi.read(i), compress_type=i.compress_type)
        for n, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(n, now), data, compress_type=zipfile.ZIP_DEFLATED)
    rep["seconds"] = round(time.time() - t0)
    print("parking:", rep, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep


# ---------------------------------------------------------------------- measure (cloud session)
# The white bay lines on the SWISSIMAGE crops of parking_ref.py (0.1 m cells, north up in level coordinates).
M_RES = 0.1
M_OFF = 3                    # cells: a line is brighter than the ground this far on both sides (2 cells too)
M_NL = 6                     # lines in a comb (5 bays); a row of 3 bays is tried with 4 lines and a higher bar
PERP_COMB = (4.0, 2.1, 3.3)  # m: length of the lines looked at, spacing range of bays side by side
PARA_COMB = (1.8, 4.8, 6.8)  # short cross lines of bays end to end along a kerb (narrow car parks only)
M_MIN_SCORE = 3.2            # mean line contrast over the comb's middles; at least this, and NULL_MARGIN over the
M_NULL_MARGIN = 0.4          # 99.9th percentile of the same search turned 45 degrees (the car park's own clutter)
M_SHORT_EXTRA = 0.5
M_ROW_MIN = 3                # bays in a row
M_BAY_LEN = 5.0              # m, depth of a measured perpendicular bay
M_PARA_W = 2.2


def _frame(shape, ang):
    import cv2
    h, w = shape
    D = int(math.hypot(w, h)) + 4
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    M[0, 2] += (D - w) / 2
    M[1, 2] += (D - h) / 2
    return M, D


class _Crop:
    """A car park's crop turned so that lines at a given angle stand upright, with its thin-line response."""

    def __init__(self, img, mask):
        self.L = img.astype(np.float32).mean(2)
        self.S = img.max(2).astype(np.float32) - img.min(2)
        self.mask = mask
        self._rot = {}

    def rot(self, ang):
        import cv2
        if ang not in self._rot:
            M, D = _frame(self.L.shape, ang)
            L = cv2.warpAffine(self.L, M, (D, D), flags=cv2.INTER_LINEAR)
            S = cv2.warpAffine(self.S, M, (D, D), flags=cv2.INTER_LINEAR)
            r = np.minimum(L - np.roll(L, M_OFF, 1), L - np.roll(L, -M_OFF, 1))
            r = np.maximum(r, np.minimum(L - np.roll(L, 2, 1), L - np.roll(L, -2, 1)))
            r[S > 55] = 0                                   # coloured things are no paint
            self._rot[ang] = (M, np.clip(r, 0, 40), cv2.warpAffine(self.mask, M, (D, D)) > 127)
        return self._rot[ang]


def _comb(crop, ang, Lb, p0, p1, NL=M_NL):
    """(score, spacing) per cell of the turned crop: a comb of NL upright lines Lb m long starting there."""
    import cv2
    M, r, inside = crop.rot(ang)
    n = int(round(Lb / M_RES))
    V = cv2.blur(r, (1, n))
    I = cv2.blur(inside.astype(np.float32), (1, n)) > 0.9
    V = np.maximum(V, np.maximum(np.roll(V, 1, 1), np.roll(V, -1, 1)))
    best = np.full(V.shape, -9.0, np.float32)
    bp = np.zeros(V.shape, np.float32)
    for p in np.arange(p0 / M_RES, p1 / M_RES + 0.01, 0.5):
        sh = [int(round(k * p)) for k in range(NL)]
        lines = [np.roll(V, -k, 1) for k in sh]
        Ls = sum(lines) / NL
        Mm = sum(np.roll(V, -int(round((k + 0.5) * p)), 1) for k in range(NL - 1)) / (NL - 1)
        ins = np.logical_and.reduce([np.roll(I, -k, 1) for k in sh])
        cnt = sum((v > Mm + 0.8).astype(np.int8) for v in lines)
        sc = Ls - Mm
        sc[~ins | (cnt < NL - 2)] = -9
        u = sc > best
        best[u] = sc[u]
        bp[u] = p
    return best, bp, M, n


def _angle_score(crop, ang):
    import cv2
    _, r, inside = crop.rot(ang)
    V = cv2.blur(r, (1, 25))
    side = np.maximum(np.roll(V, 3, 1), np.roll(V, -3, 1))
    return float(((V > 6) & (V > 1.6 * side + 2) & inside).sum())


def _rows(best, bp, n, thr, NL=M_NL, row_min=M_ROW_MIN):
    """Bays (turned cells: x, y, spacing) of the combs over thr, as rows of one spacing and phase."""
    ys, xs = np.nonzero(best > thr)
    if not len(ys):
        return []
    acc = []
    for i in np.argsort(-best[ys, xs]):
        y, x = int(ys[i]), int(xs[i])
        p = float(bp[y, x])
        for k in range(NL - 1):
            bx = x + (k + 0.5) * p
            if not any(abs(a[0] - bx) < 0.75 * a[2] and abs(a[1] - y) < 0.8 * n for a in acc):
                acc.append((bx, y, p))
        if len(acc) > 400:
            break
    acc.sort(key=lambda a: a[0])
    rows = []
    for a in acc:
        for r in rows:
            b = r[-1]
            if abs(b[1] - a[1]) < 0.5 * n and 0 < a[0] - b[0] < 1.6 * max(a[2], b[2]):
                r.append(a)
                break
        else:
            rows.append([a])
    out = []
    for r in rows:
        if len(r) < row_min:
            continue
        p = float(np.median([a[2] for a in r]))
        y = float(np.median([a[1] for a in r]))
        ph = float(np.median([a[0] % p for a in r]))
        for k in range(round((r[0][0] - ph) / p), round((r[-1][0] - ph) / p) + 1):
            out.append((ph + k * p, y, p))
    return out


def measure_lot(img, mask, strip=False):
    """Bays [(col, row, direction (2,) in image axes, length m, width m, kind)] on one crop (mask: the car park)."""
    import cv2
    crop = _Crop(img, mask)
    sc = sorted(((_angle_score(crop, float(a)), float(a)) for a in range(0, 180, 3)), reverse=True)
    cands, s0 = [], 0
    for s, a in sc:
        if s <= 0 or len(cands) >= 2:
            break
        da = [min(abs(a - c), 180 - abs(a - c)) for c in cands]
        if not cands:
            cands.append(a)
            s0 = s
        elif s >= 0.6 * s0 and all(d > 20 and abs(90 - d) > 15 for d in da):   # a second set, not the rows' ends
            cands.append(a)
    kinds = (("perp",) + PERP_COMB, ("para",) + PARA_COMB) if strip else (("perp",) + PERP_COMB,)
    found = []
    for a0 in cands:
        best = None
        for a in (a0 - 2, a0 - 1, a0, a0 + 1, a0 + 2):
            a %= 180
            for kind, Lb, p0, p1 in kinds:
                b = _comb(crop, a, Lb, p0, p1)[0]
                v = b[b > -9]
                q = float(np.percentile(v, 99.5)) if len(v) else 0.0
                if best is None or q > best[0]:
                    best = (q, a)
        a = best[1]
        nb = _comb(crop, (a + 45) % 180, *PERP_COMB)[0]
        v = nb[nb > -9]
        thr = max(M_MIN_SCORE, (float(np.percentile(v, 99.9)) if len(v) else 0.0) + M_NULL_MARGIN)
        for kind, Lb, p0, p1 in kinds:
            if kind == "para" and found:
                break
            b, bp, M, n = _comb(crop, a, Lb, p0, p1)
            got = _rows(b, bp, n, thr)
            if not got:
                b, bp, M, n = _comb(crop, a, Lb, p0, p1, NL=4)
                got = _rows(b, bp, n, thr + M_SHORT_EXTRA, NL=4, row_min=2)
            Mi = cv2.invertAffineTransform(M)
            for bx, y, p in got:
                c = Mi @ np.array([bx, y, 1.0])
                if kind == "perp":
                    d, L, W = Mi[:, :2] @ np.array([0.0, 1.0]), M_BAY_LEN, p * M_RES
                else:
                    d, L, W = Mi[:, :2] @ np.array([1.0, 0.0]), p * M_RES, M_PARA_W
                found.append((float(c[0]), float(c[1]), d / np.hypot(*d), L, W, kind))
    keep, polys = [], []                         # overlaps between the two angles: the first (stronger) stays
    for f in found:
        d = f[2]
        nn = np.array([-d[1], d[0]])
        c = np.array(f[:2])
        g = shapely.Polygon([c + d * s * f[3] / 2 / M_RES * 0.95 + nn * t * f[4] / 2 / M_RES * 0.9
                             for s, t in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
        if not any(g.intersects(h) for h in polys):
            polys.append(g)
            keep.append(f)
    return keep


M_GREEN = 0.2                # a bay more than this green (tree crowns, lawn) is no bay
M_DARK = (55, 0.5)           # nor one mostly in deep shade (the lines found in a wood's shadow are noise)
M_LOT_MIN = 3                # fewer measured bays than this: the car park keeps its edge spots


def clean_bays(img, bays):
    """Drop bays under tree crowns, on lawn or in deep shade, bays left alone by that, and car parks left with too few."""
    from PIL import Image, ImageDraw
    a = img.astype(np.int16)
    green = (a[..., 1] > a[..., 0] + 6) & (a[..., 1] > a[..., 2] + 6)
    dark = a.mean(2) < M_DARK[0]
    keep = []
    for f in bays:
        d = np.asarray(f[2])
        nn = np.array([-d[1], d[0]])
        c = np.array(f[:2])
        m = Image.new("1", (img.shape[1], img.shape[0]))
        ImageDraw.Draw(m).polygon([tuple(c + d * s * f[3] / 2 / M_RES + nn * t * f[4] / 2 / M_RES)
                                   for s, t in ((1, 1), (-1, 1), (-1, -1), (1, -1))], fill=1)
        m = np.asarray(m)
        if m.sum() and green[m].mean() <= M_GREEN and dark[m].mean() <= M_DARK[1]:
            keep.append(f)
    out = []
    for f in keep:                      # a neighbour of the same direction within 1.6 widths
        if any(g is not f and abs(np.dot(f[2], g[2])) > 0.98
               and math.hypot(f[0] - g[0], f[1] - g[1]) < 1.6 * max(f[4], g[4]) / M_RES for g in keep):
            out.append(f)
    return out if len(out) >= M_LOT_MIN else []


def measure(crops):
    """dati/parking_bays.json.gz from the crops of parking_ref.py (OUT_DIR/<osm id>.jpg + index.json)."""
    import cv2
    from PIL import Image
    ways, _ = osm.load()
    lots = {str(w["id"]): w for w in ways}
    out, stats = {}, {"car_parks": 0, "with_bays": 0, "bays": 0}
    for e in json.load(open(os.path.join(crops, "index.json"))):
        w = lots.get(e["id"])
        if w is None or w["tags"].get("amenity") != "parking":
            continue
        p = shapely.Polygon(w["xy"]).buffer(0)
        if p.is_empty:
            continue
        img = np.asarray(Image.open(os.path.join(crops, e["id"] + ".jpg")).convert("RGB"))
        res = float(e.get("res", M_RES))
        mask = np.zeros(img.shape[:2], np.uint8)
        g = p.buffer(0.8)
        for gg in getattr(g, "geoms", [g]):
            cv2.fillPoly(mask, [np.round([((q[0] - e["x0"]) / res, (e["y1"] - q[1]) / res)
                                          for q in gg.exterior.coords]).astype(np.int32)], 255)
        r = p.minimum_rotated_rectangle
        R = np.asarray(r.exterior.coords)[:4]
        narrow = min(np.hypot(*(R[1] - R[0])), np.hypot(*(R[2] - R[1]))) < 4.5
        strip = narrow or w["tags"].get("parking") in ("street_side", "lane", "layby")
        bays = clean_bays(img, measure_lot(img, mask, strip))
        stats["car_parks"] += 1
        if bays:
            stats["with_bays"] += 1
            stats["bays"] += len(bays)
            out[e["id"]] = [[round(e["x0"] + (cx + 0.5) * res, 2), round(e["y1"] - (cy + 0.5) * res, 2),
                             round(float(d[0]), 4), round(float(-d[1]), 4), round(L, 2), round(W, 2), kind]
                            for cx, cy, d, L, W, kind in bays]
        print(e["id"], len(bays), flush=True)
    with gzip.open(MEASURED, "wt") as fo:
        json.dump({"bays": out, "stats": stats}, fo, separators=(",", ":"))
    print("parking measured:", stats, flush=True)
    return stats


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "measure":
        measure(sys.argv[2])
