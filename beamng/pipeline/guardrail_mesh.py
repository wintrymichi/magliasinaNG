"""Guard rails on the edge of the roads as built: along the motorways and their ramps, and in the Malcantone along the
main roads where the ground falls away beside them (road_rails).

v2.8: the rails are the guard rail modules of the game's own Italy level (italy_guardrails_basic: a 3 m W-beam
on its posts, with its collision mesh), as Italy places them: forest items every MODULE_STEP m along the line,
the beam towards the carriageway, pitched with the road, an end piece flared away from the road at both ends of
a run (italy_guardrails_basic_end_cw before the first module, _end_ccw after the last). The models are referred
to in /levels/italy/, not copied; the definitions of their materials that only Italy has are copied into the
level (dati/italy_guardrail_materials.json). Up to v2.7 the rails were drawn here (the A-profile swept along the
line, C-posts every 2 m) with the visible mesh as collision: a car caught on the thin beam and its posts.
rail() still draws the rails of the fences (fences.py).
A rail stands on the edge of the asphalt as built, at its height, and moves onto the asphalt along a drop.
"""
import json, os
import numpy as np
from config import WORK
import bng

# (depth towards the road, height below the top) of the rail face, top -> bottom
PROFILE = np.array([[0.00, 0.00], [0.05, 0.035], [0.08, 0.07], [0.04, 0.155], [0.08, 0.24], [0.05, 0.275],
                    [0.00, 0.31]])
POST_W, POST_D, POST_STEP = 0.10, 0.06, 2.0


def resample(P, step=0.5):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
    s = np.arange(0, d[-1] + 1e-6, step)
    return np.column_stack([np.interp(s, d, P[:, k]) for k in range(P.shape[1])]), s


def rail(mb, P, side):
    """P: (n, 4) x, y, z_ground, top height; side +1 = left of travel (road to the right)."""
    P, s = resample(P)
    if len(P) < 2:
        return
    T = np.gradient(P[:, :2], axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    Nl = np.column_stack([-T[:, 1], T[:, 0]])
    to_road = -side * Nl                                    # horizontal unit vector towards the road
    top = P[:, 2] + P[:, 3]
    rings = []
    for d, dz in PROFILE:
        rings.append(np.column_stack([P[:, :2] + to_road * d, top - dz]))
    rings = np.array(rings)                                 # (k, n, 3)
    k, n = rings.shape[:2]
    tris = []
    for a in range(k - 1):
        A0, A1 = rings[a, :-1], rings[a, 1:]
        B0, B1 = rings[a + 1, :-1], rings[a + 1, 1:]
        tris.append(np.stack([A0, B0, B1, A0, B1, A1], 1).reshape(-1, 3))
    # back plate (flat) so the rail is closed from behind
    back_top, back_bot = rings[0], rings[-1]
    tris.append(np.stack([back_top[1:], back_bot[1:], back_bot[:-1], back_top[1:], back_bot[:-1], back_top[:-1]],
                         1).reshape(-1, 3))
    V = np.concatenate(tris)
    mb.add("mp_guardrail", V, uvs=np.column_stack([V[:, 0] + V[:, 1], V[:, 2]]) / 2.0,
           normals=bng.flat_normals_soup(V))
    # posts (down into the ground behind the rail, where a fifth column gives its height)
    for sp in np.arange(0.5, s[-1] - 0.2, POST_STEP):
        q = int(np.clip(np.searchsorted(s, sp), 0, n - 1))
        c = P[q, :2] - to_road[q] * 0.12                     # behind the rail (spacer)
        t = T[q]; nn = to_road[q]
        z0, z1 = min(P[q, 2], P[q, 4] if P.shape[1] > 4 else P[q, 2]) - 0.3, top[q] - 0.02
        corners = [c + t * POST_W / 2 + nn * POST_D / 2, c - t * POST_W / 2 + nn * POST_D / 2,
                   c - t * POST_W / 2 - nn * POST_D / 2, c + t * POST_W / 2 - nn * POST_D / 2]
        box = []
        for a in range(4):
            p0, p1 = corners[a], corners[(a + 1) % 4]
            q0b, q1b = np.r_[p0, z0], np.r_[p1, z0]
            q0t, q1t = np.r_[p0, z1], np.r_[p1, z1]
            box += [q0t, q0b, q1b, q0t, q1b, q1t]
        box += [np.r_[corners[0], z1], np.r_[corners[1], z1], np.r_[corners[2], z1],
                np.r_[corners[0], z1], np.r_[corners[2], z1], np.r_[corners[3], z1]]
        box = np.array(box)
        mb.add("mp_guardrail_post", box, uvs=np.column_stack([box[:, 0] + box[:, 1], box[:, 2]]),
               normals=bng.flat_normals_soup(box))


EDGE_OUT = 0.3           # m: a rail beyond the edge of the asphalt
GAP_CROSS = 1.0          # m beyond the half width of a line that crosses a rail: the rail is open there
MIN_PIECE = 4.0          # m, shorter pieces of a rail cut at a crossing are dropped
def pieces(keep):
    """The runs of consecutive True of a mask, as index arrays."""
    idx = np.flatnonzero(keep)
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []


DOUBLE = 1.0             # m: a rail this close to one already laid, and running along it, is the same rail
STEP_DOUBLE = 0.5        # m between the points tested


def length(P):
    return float(np.linalg.norm(np.diff(np.asarray(P)[:, :2], axis=0), axis=1).sum()) if len(P) > 1 else 0.0


def drop_doubles(runs, laid=()):
    """The runs (in the order of trust: the first kept whole) without the stretches that lie along a rail
    already laid (laid: (k, 2, 2) segments, e.g. the modules in the level) or along a run kept before them:
    every point within DOUBLE m of such a rail, its direction within 35 degrees, goes and the run is cut there;
    pieces shorter than MIN_PIECE m are dropped. Returns (runs, metres dropped)."""
    import shapely
    lines = [shapely.LineString(np.asarray(s, np.float64)) for s in laid]
    tree = shapely.STRtree(lines) if lines else None
    out, dropped = [], 0.0
    for r in runs:
        P = np.asarray(r["pts"], np.float64)
        if len(P) < 2:
            continue
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
        st = np.unique(np.r_[np.arange(0, d[-1], STEP_DOUBLE), d[-1]])
        P = np.column_stack([np.interp(st, d, P[:, k]) for k in range(P.shape[1])])
        if len(P) < 2:
            continue
        keep = np.ones(len(P), bool)
        if tree is not None:
            T = np.gradient(P[:, :2], axis=0)
            T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
            pts = shapely.points(P[:, :2])
            ii, jj = tree.query(pts, predicate="dwithin", distance=DOUBLE)
            for i, j in zip(ii, jj):
                if not keep[i]:
                    continue
                g = lines[j]
                s = g.project(pts[i])
                a, b = g.interpolate(max(s - 0.5, 0.0)), g.interpolate(min(s + 0.5, g.length))
                dv = np.array([b.x - a.x, b.y - a.y])
                if abs(float(dv @ T[i])) > 0.82 * max(np.linalg.norm(dv), 1e-9):
                    keep[i] = False
        dropped += length(P) - sum(length(P[q]) for q in pieces(keep))
        new = []
        for q in pieces(keep):
            Q = P[q]
            if len(Q) >= 2 and length(Q) >= MIN_PIECE:
                new.append({**r, "pts": Q})
            else:
                dropped += length(Q)
        out += new
        if new:
            # the runs kept so far are rails laid for the ones after them
            lines += [shapely.LineString(n_["pts"][:, :2]) for n_ in new]
            tree = shapely.STRtree(lines)
    return out, dropped


def module_segments(src):
    """(k, 2, 2) the beam of every module of a level (folder or zip), end to end."""
    P, R, T = read_modules(src)
    keep = [t == MODULE for t in T]
    if not any(keep):
        return np.zeros((0, 2, 2))
    P, R = P[keep], R[keep]
    return np.stack([P[:, :2] - 1.5 * R[:, 0, :2], P[:, :2] + 1.5 * R[:, 0, :2]], 1)


def open_crossings(runs, gap=GAP_CROSS):
    """The rails cut where another line of the network (a path or a driveway leaving the road, a road
    meeting it) crosses or touches them: no rail point within its half width + gap m of a station of
    another line that is not parallel to the rail (the next piece of the same road, a road alongside), nor
    on a path running alongside. Pieces shorter than MIN_PIECE m are dropped."""
    import network
    from scipy.spatial import cKDTree
    segs, st, _ = network.load()
    xy = np.column_stack([st["x"], st["y"]])
    tree = cKDTree(xy)
    # the direction of every line at every station
    nxt = np.minimum(np.arange(len(xy)) + 1, len(xy) - 1)
    prv = np.maximum(np.arange(len(xy)) - 1, 0)
    nxt = np.where(st["seg"][nxt] == st["seg"], nxt, np.arange(len(xy)))
    prv = np.where(st["seg"][prv] == st["seg"], prv, np.arange(len(xy)))
    D = xy[nxt] - xy[prv]
    D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
    out = []
    for r in runs:
        P = r["pts"]
        T = np.gradient(P[:, :2], axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        near = tree.query_ball_point(P[:, :2], 6.0)
        keep = np.ones(len(P), bool)
        for k, lst in enumerate(near):
            for j in lst:
                if st["seg"][j] == r["seg"]:
                    continue
                parallel = abs(float(D[j] @ T[k])) > 0.87
                if parallel and segs[st["seg"][j]]["kind"] != "path":
                    continue                     # the next piece of the same road, a road alongside
                # a path alongside the road: the rail may not stand on it
                reach = 0.5 * st["width"][j] + (0.3 if parallel else gap)
                if np.hypot(*(P[k, :2] - xy[j])) < reach:
                    keep[k] = False
                    break
        # continuous pieces
        idx = np.flatnonzero(keep)
        if not len(idx):
            continue
        cuts = np.flatnonzero(np.diff(idx) > 1) + 1
        for piece in np.split(idx, cuts):
            Q = P[piece]
            if len(Q) >= 2 and np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1).sum() >= MIN_PIECE:
                out.append({**r, "pts": Q})
    return out


ITALY = "/levels/italy/art/shapes/buildings/"
MODULE = "italy_guardrails_basic"           # 3 m along local x (-1.5..1.5), the beam on local -y, origin on the ground
END_START, END_END = "italy_guardrails_basic_end_cw", "italy_guardrails_basic_end_ccw"
MODULE_LEN, MODULE_STEP = 3.0, 2.8          # m: Italy lays them 2.8 m apart (0.2 m overlap)
FACE_OUT = 0.02                              # m, the origin this far towards the road from the back of the old rail
MIN_RUN = 1.0                                # m, shorter pieces get no rail
MIN_STEP = 2.0                               # m, the least step of two modules (1 m over each other)
BOX = (-1.5, 1.5, -0.07, 0.15, 0.0, 0.9)     # m, the beam and its posts over the ground, local x, y, z (module_faces)
ITALY_MATERIALS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati",
                               "italy_guardrail_materials.json")


def modules(P, side):
    """The Italy modules along a rail: P (n, >= 3) x, y and foot z of the back of the rail, side as rail().
    Returns [(type, position (3,), rotationMatrix (9,))]: the modules every MODULE_STEP m (the last one ending
    at the end of the line), pitched along the chord they span, then the two end pieces, level."""
    P = np.asarray(P, np.float64)[:, :3]
    if side < 0:
        # road to the left of travel: the same rail walked the other way (road to the right). With the line as
        # given, X along it and Y away from the road would make Z = X x Y point down: the module upside down,
        # its beam under the ground and only the buried part of the posts standing out of it
        P, side = P[::-1], 1
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
    L = d[-1]
    if L < MIN_RUN:
        return []
    at = lambda t: np.array([np.interp(t, d, P[:, k]) for k in range(3)])
    if L <= MODULE_LEN:
        spans = [(0.5 * L - 0.5 * MODULE_LEN, 0.5 * L + 0.5 * MODULE_LEN)]
    else:
        # the modules evenly along the line, at most MODULE_STEP apart; where that would lay two of them more
        # than 1 m over each other (up to v2.8 the last one went back to end at the end of the line, over the
        # one before it: a double beam), one fewer at MODULE_STEP, centred (the line a little longer than them)
        n = int(np.ceil((L - MODULE_LEN) / MODULE_STEP - 1e-9)) + 1
        step = (L - MODULE_LEN) / (n - 1)
        if step < MIN_STEP:
            n -= 1
            step = MODULE_STEP
        a0 = 0.5 * (L - (MODULE_LEN + step * (n - 1)))
        spans = [(a0 + k * step, a0 + k * step + MODULE_LEN) for k in range(n)]

    def frame(p0, p1, level=False):
        X = p1 - p0
        if level:
            X[2] = 0.0
        X /= max(np.linalg.norm(X), 1e-9)
        Y = side * np.array([-X[1], X[0], 0.0])               # away from the road, horizontal
        Y /= max(np.linalg.norm(Y), 1e-9)
        Z = np.cross(X, Y)
        return X, Y, Z
    out = []
    for t0, t1 in spans:
        p0, p1 = at(np.clip(t0, 0, L)), at(np.clip(t1, 0, L))
        if t1 - t0 > (np.clip(t1, 0, L) - np.clip(t0, 0, L)) + 1e-6:     # a short run: the chord of the line
            m, X = 0.5 * (p0 + p1), None
            X, Y, Z = frame(at(0.0), at(L))
            c = m
        else:
            X, Y, Z = frame(p0, p1)
            c = 0.5 * (p0 + p1)
        c = c - FACE_OUT * Y
        out.append((MODULE, c, np.r_[X, Y, Z]))
    for name, t, t_in in ((END_START, spans[0][0], spans[0][0] + MODULE_LEN),
                          (END_END, spans[-1][1], spans[-1][1] - MODULE_LEN)):
        tc = float(np.clip(t, 0, L))
        X, Y, Z = frame(at(float(np.clip(min(t, t_in), 0, L))), at(float(np.clip(max(t, t_in), 0, L))), level=True)
        p = at(tc)
        if t < 0 or t > L:                                   # the module overhangs the line (a short run)
            p = p + X * (t - tc)
        out.append((name, p - FACE_OUT * Y, np.r_[X, Y, Z]))
    return out


def write_forest(level_dir, items, append=False):
    """The guard rail modules as forest items (forest/<type>.forest4.json, art/forest/managedItemData.json: the
    other types of the level are kept); append: after the modules already written (the rails of fences.py)."""
    fdir = os.path.join(level_dir, "forest")
    os.makedirs(fdir, exist_ok=True)
    md = os.path.join(level_dir, "art", "forest", "managedItemData.json")
    managed = json.load(open(md)) if os.path.exists(md) else {}
    by_type = {}
    for t, p, R in items:
        if R[8] <= 0:
            raise ValueError(f"guard rail module {t} at {np.round(p, 1)} upside down (local z {np.round(R[6:], 3)})")
        by_type.setdefault(t, []).append((p, R))
    for t, lst in by_type.items():
        managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(),
                      "annotation": "GUARD_RAIL", "radius": 0.9, "shapeFile": f"{ITALY}{t}.dae"}
        with open(os.path.join(fdir, f"{t}.forest4.json"), "a" if append else "w") as f:
            for p, R in lst:
                f.write(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in p],
                                    "rotationMatrix": [round(float(v), 6) for v in R], "scale": 1, "type": t},
                                   separators=(",", ":")) + "\n")
    os.makedirs(os.path.dirname(md), exist_ok=True)
    json.dump(managed, open(md, "w"), indent=1)
    # the materials of the models that only Italy defines (their textures are in the game's Italy level)
    mats = json.load(open(ITALY_MATERIALS))
    bng.write_materials(os.path.join(level_dir, "art", "shapes", "guardrails", "italy.materials.json"),
                        list(mats.values()))
    return {t: len(v) for t, v in by_type.items()}


def is_module(name):
    """A forest type (or file name) of the guard rail modules."""
    return os.path.basename(name).startswith("italy_guardrails")


def read_modules(src):
    """The guard rail modules of a level: (positions (k, 3), rotation matrices (k, 3, 3), types). src: a
    bng.LevelFiles, a zipfile.ZipFile of the mod or a level folder (levels/<name>)."""
    rows = []
    if isinstance(src, str):
        files = [(f, open(os.path.join(src, "forest", f)).read()) for f in sorted(os.listdir(os.path.join(src, "forest")))
                 if is_module(f) and f.endswith(".forest4.json")] if os.path.isdir(os.path.join(src, "forest")) else []
    else:
        files = [(n, src.read(n).decode("utf-8")) for n in src.namelist()
                 if "/forest/" in n and is_module(n) and n.endswith(".forest4.json")]
    for _, text in files:
        for l in text.splitlines():
            if l.strip():
                o = json.loads(l)
                rows.append((o["pos"], o["rotationMatrix"], o["type"]))
    if not rows:
        return np.zeros((0, 3)), np.zeros((0, 3, 3)), []
    return (np.array([r[0] for r in rows], np.float64), np.array([r[1] for r in rows], np.float64).reshape(-1, 3, 3),
            [r[2] for r in rows])


def module_faces(src):
    """Triangles (k, 3, 3) of a box around the beam and posts of every module (BOX; the end pieces: their 0.5 m),
    for what keeps clear of a guard rail (trunks, lamps, posts, the raised ground beside the roads)."""
    P, R, T = read_modules(src)
    if not len(P):
        return np.zeros((0, 3, 3))
    x0, x1, y0, y1, z0, z1 = BOX
    C = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])     # 8 corners, index 4x+2y+z
    Q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tri = np.array([[q[0], q[1], q[2]] for q in Q] + [[q[0], q[2], q[3]] for q in Q])
    out = []
    for p, r, t in zip(P, R, T):
        c = C.copy()
        if t != MODULE:                                    # the end pieces: half a metre
            c[:, 0] *= 0.5 / 3.0
            c[:, 0] += -0.18 if t == END_START else 0.18
        W = p + c @ r                                     # rows of r: the local axes in the world
        out.append(W[tri])
    return np.concatenate(out)


def module_points(src, step=0.25):
    """xy every `step` m along the beam of every module (what a lamp or a post keeps clear of)."""
    P, R, T = read_modules(src)
    if not len(P):
        return np.zeros((0, 2))
    u = np.arange(-1.5, 1.5 + 1e-6, step)
    return np.concatenate([p[None, :2] + u[:, None] * r[0, :2] for p, r in zip(P, R)])


MOTORWAY_CLASSES = ("Autobahn", "Autostrasse")
RAMP_CLASSES = ("Ausfahrt", "Einfahrt", "Zufahrt", "Verbindung")
MOTORWAY_TOP = 0.75      # m, top of the rail over its foot (as the measured ones)
MOTORWAY_CLEAR = 0.8     # m beyond the half width of another road: no rail (ramps, slip roads, junctions)
MOTORWAY_STEP = 2.0      # m between the points of a motorway rail
MW_IN, MW_OUT = 2.0, 5.0        # m inside and outside the line's half width where the edge of the asphalt is looked for
MW_LEVEL = 0.8           # m: a face further than this from the line's height is another road
MW_STEP = 0.12           # m of height between two probes 0.25 m apart: a kerb or another road
MW_ON, MW_DROP = -0.25, 0.4     # m: where the ground lies MW_DROP under the foot (a wall, an underpass) the rail stands this
#                                 far from the edge, on the asphalt: beyond it the posts hung in the air
MW_SLIT = 1.0            # m: a gap of the asphalt this narrow across a ramp is the joint of two pieces (a bridge, a tile), not its edge
MW_APART = 3.0           # m of height: a rail this far over or under a motorway belongs to another road
RAMP_FALL = 1.2          # m the ground falls within 6 m beside a ramp: a rail there
# the main roads of the Malcantone: a rail where a car that leaves the road falls ROAD_FALL m or more within 6 m (an
# embankment or a valley wall higher than about 3 m, steeper than 1:2)
ROAD_CLASSES = ("10m Strasse", "8m Strasse", "6m Strasse")
ROAD_FALL = 3.0
ROAD_JOIN = 20.0         # m: two falls this close are one rail
ROAD_RUN = 20.0          # m: a shorter fall gets no rail (a stair, a culvert, a cellar door)
HOUSE_CLEAR = 1.5        # m from a house: no rail (the house stands in the way of the fall)
PHOTO_NEAR = 3.0         # m: what the open street photos show of a road's edge holds this far
STREET_RAILS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "street_rails.json")


HAND_RAILS = os.path.join(os.path.dirname(STREET_RAILS), "rails_a_mano.json")       # and what michi's own photos show


def on_cantonale(P, reach=6.0):
    """Whether the points P (n, 2) of a road run along the main road from Magliaso up to Pura (swissTLM3D has it as a
    4 m road, like the lanes beside it)."""
    import cantonale_axis
    import shapely
    d = shapely.distance(shapely.LineString(cantonale_axis.axis()), shapely.points(np.asarray(P, float)))
    return bool(np.mean(d < reach) > 0.8)


def _bridged(on, H, n):
    """The mask on (rows, probes) with the gaps of at most n probes closed where the asphalt goes on beyond at the same height."""
    on = on.copy()
    for i in np.flatnonzero((np.diff(on.astype(int), axis=1) == 1).any(1)):
        k = np.flatnonzero(on[i])
        for a, b in zip(k[:-1], k[1:]):
            if 1 < b - a <= n + 1 and abs(H[i, b] - H[i, a]) < 0.3:
                on[i, a:b] = True
    return on


def _probe(P, out, z, half, surface, slit=0.0):
    """(edge m outside the line, height of the road there) of the points P (n, 2): the asphalt followed outwards from
    MW_IN m inside its half width while it goes on without a step; NaN where there is none at the line's height or
    where it goes on past MW_OUT (another road joins, a square). slit: m of a gap to go over (not on the main carriageways:
    there it is the median, and the rail stands in it)."""
    offs = np.arange(-MW_IN, MW_OUT + 1e-6, 0.25)
    d = half[:, None] + offs[None]
    H = surface.height((P[:, None, 0] + out[:, None, 0] * d).ravel(), (P[:, None, 1] + out[:, None, 1] * d).ravel(),
                       "near", zhint=np.repeat(z, len(offs))).reshape(d.shape)
    on = np.isfinite(H) & (np.abs(H - z[:, None]) < MW_LEVEL)
    on[:, 1:] &= ~(np.abs(np.diff(H, axis=1)) > MW_STEP)
    if slit:
        on = _bridged(on, H, int(round(slit / 0.25)))
    run = np.cumprod(on, axis=1).sum(1)
    ok = (run > 0) & (run < len(offs))
    k = np.clip(run - 1, 0, None)
    i = np.arange(len(P))
    ok &= np.isfinite(H[i, k])
    return np.where(ok, d[i, k], np.nan), np.where(ok, H[i, k], np.nan)


def edge_offset(drop):
    """Offset from the edge of the asphalt of the points of a rail, `drop` m of its foot over the ground at each: EDGE_OUT, MW_ON
    along a drop and two points before and after it, the change eased over the points beside."""
    hung = np.asarray(drop) > MW_DROP
    if not hung.any():
        return np.full(len(hung), EDGE_OUT)
    p = np.pad(hung, 2)
    wide = (p[:-4] | p[1:-3] | p[2:-2] | p[3:-1] | p[4:])
    off = np.where(wide, MW_ON, EDGE_OUT)
    q = np.pad(off, 1, mode="edge")
    return np.where(hung, MW_ON, (q[:-2] + q[1:-1] + q[2:]) / 3)


def fall_mask(fall, step, join=ROAD_JOIN, run=ROAD_RUN):
    """The stations (step m apart) of a road side that get a rail: the falls, those within `join` m of each other one,
    the ones shorter than `run` m left out."""
    m = np.asarray(fall, bool).copy()
    ps = pieces(m)
    for a, b in zip(ps[:-1], ps[1:]):
        if (b[0] - a[-1]) * step <= join:
            m[a[-1]:b[0]] = True
    for p in pieces(m):
        if (p[-1] - p[0]) * step < run:
            m[p] = False
    return m


def photo_verdicts():
    """(tree, rail there or not) of the points of road edges the open street photos show (street_survey.py), or None."""
    from scipy.spatial import cKDTree
    rows = []
    for name in (HAND_RAILS, STREET_RAILS):
        if os.path.exists(name):
            with open(name, encoding="utf-8") as f:
                new = np.array(json.load(f)["edges"], np.float64).reshape(-1, 3)
            if rows and len(new):                    # what was seen by hand goes before the reading of the photos
                new = new[cKDTree(rows[0][:, :2]).query(new[:, :2])[0] > PHOTO_NEAR]
            if len(new):
                rows.append(new)
    rows = np.concatenate(rows) if rows else rows
    return (cKDTree(rows[:, :2]), rows[:, 2] > 0.5) if len(rows) else None


def motorway_rails(level_dir, ground, built=None):
    """Rails along both edges of every motorway carriageway of a zone (swissTLM3D Autobahn / Autostrasse), and along its
    ramps where the ground falls away beside them (RAMP_FALL): the Ticino zones' motorways had none, nothing measured
    them (2026-10-28). [{pts (n, 5) x, y, z, top, ground, side, seg}].
    v3.8: up to v3.7 they stood half the width off the line of swissTLM3D at its height, and to_edge brought them to the
    road only where edge_fn had read road faces, near the rails seen in photos: the motorways have none, so the rails
    floated beside and over the asphalt. Now the edge is the end of the asphalt of the line's own road as built, at its
    own height; where there is none, no rail. None on a bridge (its deck has parapets), nor where another road comes
    within its half width + MOTORWAY_CLEAR (the ramps leave and join there) or the asphalt goes on.
    The main roads of the Malcantone (ROAD_CLASSES, and the one up to Pura: on_cantonale) get theirs in the same way where the ground falls ROAD_FALL m
    (fall_mask) and where the open street photos show one, none where they show none (photo_verdicts), beside a house,
    along a pavement or across a drive or a path (open_crossings).
    built: (x, y) -> height of the terrain as built (`ground` is the survey's: it does not know the cut of an underpass)."""
    built = built or ground
    import network
    import network_surface
    import markings_net
    import osm_surface
    from road_mesh import TriSurface
    from scipy.ndimage import median_filter
    from scipy.signal import savgol_filter
    from scipy.spatial import cKDTree
    segs, st, _ = network.load()
    zl = network_surface.load()["z"]
    xy = np.column_stack([st["x"], st["y"]])
    cls = np.array([segs[k]["class"] for k in st["seg"]])
    kind = np.array([segs[k]["kind"] for k in st["seg"]])
    mine = [s for s in segs if s["kind"] == "road" and s["n"] >= 3 and not s["bridge"]
            and (s["class"] in MOTORWAY_CLASSES or s["class"] in RAMP_CLASSES)]
    import area
    import pickle
    import shapely
    malcantone = area.malcantone()
    shapely.prepare(malcantone)
    streets = {s["id"] for s in segs if s["kind"] == "road" and s["n"] >= 3 and not s["bridge"] and s["class"] in ROAD_CLASSES
               and shapely.contains_xy(malcantone, xy[s["first"]:s["first"] + s["n"], 0], xy[s["first"]:s["first"] + s["n"], 1]).any()}
    streets |= {s["id"] for s in segs if s["kind"] == "road" and s["n"] >= 3 and not s["bridge"]
                and s["class"] == "4m Strasse" and on_cantonale(xy[s["first"]:s["first"] + s["n"]])}
    mine += [s for s in segs if s["id"] in streets]
    if not mine:
        return []
    blocked = None
    if streets:
        with open(os.path.join(WORK, "av_local.pkl"), "rb") as f:
            lc = pickle.load(f)["LCSF"]
        blocked = shapely.union_all([p.buffer(HOUSE_CLEAR) for p, _ in lc.get("edificio", [])]
                                    + [p.buffer(0.5) for p, _ in lc.get("marciapiede", [])])
        shapely.prepare(blocked)
    photos = photo_verdicts()
    idx = np.concatenate([np.arange(s["first"], s["first"] + s["n"]) for s in mine])
    mats = osm_surface.ROAD_MATS + osm_surface.HARD_MATS + ("mp_road_asphalt_fresh",)
    tops = markings_net.road_tops(level_dir, mats)
    d, _ = cKDTree(xy[idx]).query(tops.mean(1)[:, :2], distance_upper_bound=20.0)
    surface = TriSurface(tops[np.isfinite(d)])
    tree = cKDTree(xy)
    out = []
    for sg in mine:
        a, n = sg["first"], sg["n"]
        street = sg["id"] in streets
        ramp = sg["class"] in RAMP_CLASSES or street
        Q, _s = resample(np.column_stack([xy[a:a + n], zl[a:a + n], st["width"][a:a + n]]), MOTORWAY_STEP)
        if len(Q) < 4:
            continue
        T = np.gradient(Q[:, :2], axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        Nl = np.column_stack([-T[:, 1], T[:, 0]])
        for side in (1, -1):
            e, ze = _probe(Q[:, :2], side * Nl, Q[:, 2], 0.5 * Q[:, 3], surface, MW_SLIT if ramp else 0.0)
            for piece in pieces(np.isfinite(e)):
                if len(piece) < 4:
                    continue
                f = median_filter(e[piece], min(5, len(piece)), mode="nearest")
                h = ze[piece]
                w = min(9, len(piece) if len(piece) % 2 else len(piece) - 1)
                if w >= 5:
                    f, h = savgol_filter(f, w, 2, mode="interp"), savgol_filter(h, w, 2, mode="interp")
                P = Q[piece, :2] + side * Nl[piece] * (f + EDGE_OUT)[:, None]
                P = Q[piece, :2] + side * Nl[piece] * (f + edge_offset(h - built(P[:, 0], P[:, 1])))[:, None]
                keep = np.abs(h - ze[piece]) < 0.15
                hung = h - built(P[:, 0], P[:, 1]) > MW_DROP
                if hung.any():                       # still over a drop: only where the asphalt carries it
                    on = surface.height(P[hung, 0], P[hung, 1], "near", zhint=h[hung])
                    keep[np.flatnonzero(hung)[~(np.abs(on - h[hung]) < 0.3)]] = False
                for k, lst in enumerate(tree.query_ball_point(P, 12.0)):
                    for j in lst:
                        if st["seg"][j] == sg["id"] or kind[j] == "path" or abs(zl[j] - h[k]) > 3.0:
                            continue             # a road under a viaduct or over a cutting does not open the rail
                        reach = 0.5 * st["width"][j] + (-0.3 if cls[j] in MOTORWAY_CLASSES and not ramp else MOTORWAY_CLEAR)
                        if np.hypot(*(P[k] - xy[j])) < reach:
                            keep[k] = False
                            break
                if ramp:
                    g = np.min([ground(*(P + side * Nl[piece] * m).T) for m in (2.0, 4.0, 6.0)], axis=0)
                    fall = h - g > (ROAD_FALL if street else RAMP_FALL)
                    if street:
                        fall &= shapely.contains_xy(malcantone, P[:, 0], P[:, 1])
                        fall = fall_mask(fall, MOTORWAY_STEP)
                        if photos is not None:
                            d, j = photos[0].query(P)
                            fall = np.where(d <= PHOTO_NEAR, photos[1][np.minimum(j, len(photos[1]) - 1)], fall)
                        keep &= ~shapely.contains_xy(blocked, P[:, 0], P[:, 1])
                    near = np.flatnonzero(fall)      # 6 m on past the fall
                    keep &= np.abs(np.arange(len(P))[:, None] - near[None]).min(1) <= 3 if len(near) else False
                for q in pieces(keep):
                    if len(q) >= 4:
                        R = np.column_stack([P[q], h[q] - 0.03, np.full(len(q), MOTORWAY_TOP)])
                        R, _s = resample(R, 0.5)
                        out.append({"pts": np.column_stack([R, ground(R[:, 0], R[:, 1])]), "side": side, "seg": sg["id"]})
    return [r for r in out if r["seg"] not in streets] + open_crossings([r for r in out if r["seg"] in streets])


def build(level_dir, level_name, scene, built=None):
    from geo import Grid
    dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
    runs, gone = drop_doubles(motorway_rails(level_dir, dtm.sample, built))
    print("guard rails: %d runs, %.1f km (laid twice, left out: %.0f m)"
          % (len(runs), sum(length(r["pts"]) for r in runs) / 1000, gone))
    counts = write_forest(level_dir, [m for r in runs for m in modules(r["pts"], r["side"])])
    print("guardrails", len(runs), "runs:", counts)
    return counts
