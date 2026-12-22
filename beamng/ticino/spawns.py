"""The spawn points of all Ticino put on a free driving lane (region_base.py).

Every zone builds its spawn points as the Malcantone does (build_level.stage_spawns): three route points on its main
roads and one point per village on the nearest swissTLM3D line of a 4-10 m road, on the line's middle, z = road + 0.8.
In the joined level that put "Lugano" (ti_1_0_spawn_ligiaun) on the AI road of a 4 m Strasse that swissTLM3D runs across
a cobbled square of the old town, 1 m from a house wall: the car stood in the wall (PC, 2026-12-21). The line of a road
is no lane, and a 4 m Strasse in an old town is often a pedestrian square.

Here each spawn point is checked against what the car will stand on, and moved when it fails:
- the AI road under it must be a street (drivability >= OWN_DRIVE: 6-10 m Strasse, motorways and ramps 0.9-1, a 4 m
  Strasse 0.8; squares and 3 m Strasse 0.5),
- the car stands on the right-hand lane of a two-way road (a quarter of the width right of the middle), facing the
  way of travel (one-way roads: the way of their nodes, in the middle), not within JUNCTION_M of another AI road,
- the collision cells of the slices (the meshes the car hits: houses, walls, poles, kerbs) hold nothing between
  CLEAR_LO and CLEAR_HI over the road in the car's box grown by MARGIN, and under its four wheels there is a road
  surface (asphalt or concrete; on the tracks under OWN_DRIVE also gravel, dirt, setts) within SURF_DZ of the AI
  road's height.
A point that passes stays where it is (turned onto its lane if needed); else the nearest passing point within
SEARCH_M takes its place: on the main AI roads (>= MAIN_DRIVE) if any passes, else on the 0.8 roads, 0.5, 0.1.
A point with nothing passing within SEARCH_M (alpine zones with no road) stays as it is.

    relocate(spawns, roads, cells) -> report
spawns: the SpawnSphere objects (changed in place); roads: the AI DecalRoads; cells(i, j) -> [(ground type name, P, T)]
of the collision cell (i, j) (collision.read_cell with the type names), or []; trees(cx, cy) -> (k, 3) forest items
of a streamed tile (no car among trees, bushes or Italy's guard rails, which are forest items, not in the cells).
"""
import math

import numpy as np

MAIN_DRIVE = 0.9
OWN_DRIVE = 0.8                   # a spawn's own point may stay on a 4 m Strasse (villages) when it passes
FALLBACK_DRIVE = (0.9, 0.8, 0.5, 0.1)   # the best class found within SEARCH_M
SEARCH_M = 400.0
STEP_M = 3.0
CAR_L, CAR_W = 4.8, 2.0          # the box of a car (the ETK 800 is 4.7 x 1.85 m)
MARGIN = 0.5
CLEAR_LO, CLEAR_HI = 0.3, 2.6     # m over the road: a kerb under 30 cm does not block a spawn, a balcony over 2.6 m does
SURF_DZ = 0.5
SURFACES = {"ASPHALT", "ASPHALT_OLD", "CONCRETE"}
TRACK_SURFACES = SURFACES | {"GRAVEL", "DIRT", "COBBLESTONE", "ROCK"}   # on the roads under OWN_DRIVE (alp tracks)
JUNCTION_M = 12.0
TREE_R = 0.3                      # m round a forest item's position (a trunk, a rail post)
LIFT = 0.8                        # spawn height over the road, as build_level.stage_spawns
BUCKET_M = 64.0
MAX_TRIES = 150                   # candidate points checked per class of road (nearest first)
END_M = 8.0                       # keep off the first and last metres of an AI road (junctions, cut ends)


def _rot(theta):
    c, s = math.cos(theta + math.pi / 2), math.sin(theta + math.pi / 2)
    return [c, s, 0, -s, c, 0, 0, 0, 1]


def heading(rot):
    """Travel direction (math angle) of a SpawnSphere's rotationMatrix (bng.rot_local_x_to(theta + pi/2))."""
    return math.atan2(rot[1], rot[0]) - math.pi / 2


class Roads:
    """The AI roads as segments, for nearest-road queries and samples along them."""

    def __init__(self, roads):
        seg, self.roads = [], []
        for o in roads:
            n = o.get("nodes") or []
            if len(n) < 2:
                continue
            ri = len(self.roads)
            self.roads.append(o)
            for a, b in zip(n[:-1], n[1:]):
                seg.append((a[0], a[1], b[0], b[1], a[2], b[2], a[3], b[3], ri))
        self.S = np.array(seg, np.float64).reshape(-1, 9)
        self.mid = (self.S[:, 0:2] + self.S[:, 2:4]) / 2
        self.drive = np.array([float(self.roads[int(r)].get("drivability", 1)) for r in self.S[:, 8]])
        # a bucket grid: every segment in each BUCKET_M cell its box touches
        lo = np.floor(np.minimum(self.S[:, 0:2], self.S[:, 2:4]) / BUCKET_M).astype(np.int64)
        hi = np.floor(np.maximum(self.S[:, 0:2], self.S[:, 2:4]) / BUCKET_M).astype(np.int64)
        self.buckets = {}
        for k in range(len(self.S)):
            for i in range(lo[k, 0], hi[k, 0] + 1):
                for j in range(lo[k, 1], hi[k, 1] + 1):
                    self.buckets.setdefault((i, j), []).append(k)

    def near(self, x, y, r):
        """The segments that may come within r of (x, y)."""
        out = set()
        for i in range(int(math.floor((x - r) / BUCKET_M)), int(math.floor((x + r) / BUCKET_M)) + 1):
            for j in range(int(math.floor((y - r) / BUCKET_M)), int(math.floor((y + r) / BUCKET_M)) + 1):
                out.update(self.buckets.get((i, j), ()))
        return np.array(sorted(out), np.int64)

    def closest(self, x, y, idx):
        """Distances of (x, y) to the segments idx and the parameter t of the nearest point on each."""
        S = self.S[idx]
        dx, dy = S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]
        L2 = np.maximum(dx * dx + dy * dy, 1e-9)
        t = np.clip(((x - S[:, 0]) * dx + (y - S[:, 1]) * dy) / L2, 0, 1)
        d = np.hypot(x - S[:, 0] - t * dx, y - S[:, 1] - t * dy)
        return d, t

    def samples(self, x, y, r, drive):
        """Points every STEP_M along the AI roads of drivability >= drive within r: (x, y, z, width, theta, road)."""
        out = []
        for i in self.near(x, y, r):
            if self.drive[i] < drive:
                continue
            x0, y0, x1, y1, z0, z1, w0, w1, ri = self.S[i]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1e-6:
                continue
            th = math.atan2(y1 - y0, x1 - x0)
            for t in np.arange(0.5 * STEP_M, L, STEP_M) / L:
                px, py = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
                if math.hypot(px - x, py - y) <= r:
                    out.append((px, py, z0 + t * (z1 - z0), w0 + t * (w1 - w0), th, int(ri)))
        return out


def lane(road, x, y, z, w, theta):
    """(x, y, theta) of the car on the right-hand lane at a point of the road's line (theta along its nodes)."""
    if road.get("oneWay") in (True, 1, "1", "true"):
        return x, y, theta
    off = w / 4 if w >= 4.5 else 0.0
    return x + off * math.sin(theta), y - off * math.cos(theta), theta


class Ground:
    """What the car would stand in and on, from the collision cells."""

    def __init__(self, cells, origin, cell_m=64.0, trees=None, tile_m=384.0):
        """trees(cx, cy) -> (k, 3) positions of the forest items (trees, bushes, the guard rails of Italy's forest
        type) of the streamed tile (cx, cy) of tile_m, or None: the cells hold only the level's own meshes."""
        self.cells, self.ox, self.oy, self.cm = cells, origin[0], origin[1], cell_m
        self.cache = {}
        self.trees_fn, self.tile_m, self.tcache = trees, tile_m, {}

    def items(self, x, y, r):
        """(k, 3) forest items within r of (x, y) (an empty array without a trees function)."""
        if self.trees_fn is None:
            return np.zeros((0, 3))
        out = []
        for cx in range(int(math.floor((x - r - self.ox) / self.tile_m)), int(math.floor((x + r - self.ox) / self.tile_m)) + 1):
            for cy in range(int(math.floor((y - r - self.oy) / self.tile_m)),
                            int(math.floor((y + r - self.oy) / self.tile_m)) + 1):
                if (cx, cy) not in self.tcache:
                    t = self.trees_fn(cx, cy)
                    self.tcache[(cx, cy)] = np.zeros((0, 3)) if t is None or not len(t) else np.asarray(t, float)
                t = self.tcache[(cx, cy)]
                if len(t):
                    out.append(t[(np.abs(t[:, 0] - x) <= r) & (np.abs(t[:, 1] - y) <= r)])
        return np.concatenate(out) if out else np.zeros((0, 3))

    def _cell(self, i, j):
        if (i, j) not in self.cache:
            tris = []
            for g, P, T in self.cells(i, j) or []:
                if len(T):
                    tris.append((g, P[T]))
            self.cache[(i, j)] = tris
        return self.cache[(i, j)]

    def tris(self, x, y, r):
        """[(ground type, (m, 3, 3) triangles)] of the cells round (x, y) whose triangles' boxes come within r."""
        i0, j0 = int(math.floor((x - self.ox) / self.cm)), int(math.floor((y - self.oy) / self.cm))
        out = []
        for i in range(i0 - 1, i0 + 2):
            for j in range(j0 - 1, j0 + 2):
                for g, Q in self._cell(i, j):
                    lo, hi = Q[:, :, :2].min(1), Q[:, :, :2].max(1)
                    k = (lo[:, 0] <= x + r) & (hi[:, 0] >= x - r) & (lo[:, 1] <= y + r) & (hi[:, 1] >= y - r)
                    if k.any():
                        out.append((g, Q[k]))
        return out


def _box(x, y, theta, L, W):
    """Points of a grid over the car's box (0.25 m), its local frame: along theta, across."""
    a = np.arange(-L / 2, L / 2 + 1e-6, 0.25)
    b = np.arange(-W / 2, W / 2 + 1e-6, 0.25)
    A, B = np.meshgrid(a, b)
    c, s = math.cos(theta), math.sin(theta)
    return np.column_stack([x + A.ravel() * c + B.ravel() * s, y + A.ravel() * s - B.ravel() * c])


def _heights(Q, P):
    """For points P (k, 2): z of every triangle of Q (m, 3, 3) over them (nan where the point is outside)."""
    a, b, c = Q[:, 0], Q[:, 1], Q[:, 2]
    v0, v1 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2]
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    ok = np.abs(den) > 1e-9
    den = np.where(ok, den, 1.0)
    px = P[:, None, 0] - a[None, :, 0]
    py = P[:, None, 1] - a[None, :, 1]
    u = (px * v1[None, :, 1] - v1[None, :, 0] * py) / den
    v = (v0[None, :, 0] * py - px * v0[None, :, 1]) / den
    inside = ok[None] & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    z = a[None, :, 2] + u * (b[None, :, 2] - a[None, :, 2]) + v * (c[None, :, 2] - a[None, :, 2])
    return np.where(inside, z, np.nan)


def _walls(Q, P, zr, half=0.2, grade=0.0):
    """Points P (k, 2) within `half` m (in plan) of the edge of a steep triangle of Q that reaches from under
    zr + CLEAR_HI to over zr + CLEAR_LO: the walls, posts and kerbs a plan test of the faces does not see (a vertical
    face has no area in plan). grade: how much the road rises over the box from zr (a road's own skirt or kerb on a
    climb is no wall)."""
    hit = np.zeros(len(P), bool)
    zlo, zhi = Q[:, :, 2].min(1), Q[:, :, 2].max(1)
    k = (zhi > zr + CLEAR_LO + grade) & (zlo < zr + CLEAR_HI) & (zhi - zlo > 0.25)
    if not k.any():
        return hit
    Qk = Q[k]
    for e0, e1 in ((0, 1), (1, 2), (2, 0)):
        A, B = Qk[:, e0, :2], Qk[:, e1, :2]
        d = B - A
        L2 = np.maximum((d * d).sum(1), 1e-12)
        t = np.clip(((P[:, None, :] - A[None]) * d[None]).sum(2) / L2[None], 0, 1)
        dist = np.hypot(P[:, None, 0] - A[None, :, 0] - t * d[None, :, 0], P[:, None, 1] - A[None, :, 1] - t * d[None, :, 1])
        hit |= (dist < half).any(1)
    return hit


def check(ground, x, y, z_road, theta, surfaces=SURFACES):
    """(ok, reason, surface z) of a car at (x, y) facing theta with the AI road at z_road: reason '' when ok."""
    tris = ground.tris(x, y, CAR_L)
    if not tris:
        return False, "no collision cell", None
    G = np.concatenate([Q for _, Q in tris])
    names = np.concatenate([[g] * len(Q) for g, Q in tris])
    # the road surface under the wheels: the highest face top within SURF_DZ of the AI road
    c, s = math.cos(theta), math.sin(theta)
    a, b = (CAR_L - 1.4) / 2, (CAR_W - 0.3) / 2
    uv = np.array([[u * a, v * b] for u in (-1, 1) for v in (-1, 1)])
    wheels = np.column_stack([x + uv[:, 0] * c + uv[:, 1] * s, y + uv[:, 0] * s - uv[:, 1] * c])
    zs = _heights(G, wheels)
    near = np.abs(zs - z_road) < SURF_DZ
    if not near.any(1).all():
        return False, "no road surface under the car", None
    zw = np.nanmax(np.where(near, zs, np.nan), axis=1)
    road_type = names[np.nanargmax(np.where(near, zs, -np.inf), axis=1)]
    if not all(t in surfaces for t in road_type):
        return False, "not on asphalt (%s)" % ",".join(sorted(set(road_type))), float(zw.mean())
    # the road's plane under the car (its grade and crossfall): heights are measured from it
    A = np.column_stack([np.ones(4), uv])
    coef = np.linalg.lstsq(A, zw, rcond=None)[0]
    z_surf = float(coef[0])
    box = _box(x, y, theta, CAR_L + 2 * MARGIN, CAR_W + 2 * MARGIN)
    bu = (box[:, 0] - x) * c + (box[:, 1] - y) * s
    bv = (box[:, 0] - x) * s - (box[:, 1] - y) * c
    plane = (coef[0] + coef[1] * bu + coef[2] * bv)[:, None]
    zt = _heights(G, box)
    over = (zt > plane + CLEAR_LO) & (zt < plane + CLEAR_HI)
    if over.any():
        return False, "something in the car's box (%s)" % ",".join(sorted(set(names[over.any(0)]))), z_surf
    if _walls(G, box, z_surf, grade=float(np.hypot(coef[1], coef[2])) * (CAR_L / 2 + MARGIN)).any():
        return False, "a wall or post in the car's box", z_surf
    it = ground.items(x, y, CAR_L)
    if len(it):
        iu = (it[:, 0] - x) * c + (it[:, 1] - y) * s
        iv = (it[:, 0] - x) * s - (it[:, 1] - y) * c
        ip = coef[0] + coef[1] * iu + coef[2] * iv
        inside = ((np.abs(iu) <= CAR_L / 2 + MARGIN + TREE_R) & (np.abs(iv) <= CAR_W / 2 + MARGIN + TREE_R)
                  & (np.abs(it[:, 2] - ip) < 2.0))
        if inside.any():
            return False, "a tree, bush or rail in the car's box", z_surf
    return True, "", z_surf


def _junction(R, x, y, ri):
    """True when another AI road than ri (or a road's end) is within JUNCTION_M."""
    idx = R.near(x, y, JUNCTION_M)
    if not len(idx):
        return False
    d, _ = R.closest(x, y, idx)
    other = R.S[idx, 8] != ri
    return bool((other & (d < JUNCTION_M)).any())


def _from_end(R, ri, x, y):
    n = R.roads[ri]["nodes"]
    return min(math.hypot(x - n[0][0], y - n[0][1]), math.hypot(x - n[-1][0], y - n[-1][1]))


def _here(R, ground, sp, drive):
    """The spawn's own point onto its lane if it passes at this drivability: (x, y, z, theta) or (None, reason)."""
    x, y, z = sp["position"]
    idx = R.near(x, y, 30.0)
    if not len(idx):
        return None, "no AI road within 30 m"
    d, t = R.closest(x, y, idx)
    k = int(np.argmin(d + np.abs(R.S[idx, 4] + t * (R.S[idx, 5] - R.S[idx, 4]) - (z - LIFT))))
    i = idx[k]
    x0, y0, x1, y1, z0, z1, w0, w1, ri = R.S[i]
    w = w0 + t[k] * (w1 - w0)
    if R.drive[i] < drive:
        return None, "on a minor AI road (drivability %.1f)" % R.drive[i]
    if d[k] > w / 2:
        return None, "off the AI road's width (%.1f m from its line)" % d[k]
    px, py, zr = x0 + t[k] * (x1 - x0), y0 + t[k] * (y1 - y0), z0 + t[k] * (z1 - z0)
    if _junction(R, px, py, int(ri)):
        return None, "in a junction"
    lx, ly, lth = lane(R.roads[int(ri)], px, py, zr, w, math.atan2(y1 - y0, x1 - x0))
    ok, reason, zs = check(ground, lx, ly, zr, lth, SURFACES if drive >= OWN_DRIVE else TRACK_SURFACES)
    return ((lx, ly, zs, lth), "") if ok else (None, reason)


def place(R, ground, sp):
    """Moves one SpawnSphere (dict) onto a free lane: on the best class of road within SEARCH_M (its own point first,
    then the nearest passing point). Returns (status, metres moved, why the old point failed)."""
    x, y, z = sp["position"]
    got, first = _here(R, ground, sp, OWN_DRIVE)
    if got is None:
        for drive in FALLBACK_DRIVE:
            if drive < OWN_DRIVE:
                got, _ = _here(R, ground, sp, drive)
                if got is not None:
                    break
            cand = [c for c in R.samples(x, y, SEARCH_M, drive) if _from_end(R, c[5], c[0], c[1]) >= END_M]
            cand.sort(key=lambda c: math.hypot(c[0] - x, c[1] - y))
            tries = 0
            for px, py, zr, w, th, ri in cand:
                if _junction(R, px, py, ri):
                    continue
                tries += 1
                if tries > MAX_TRIES:
                    break
                lx, ly, lth = lane(R.roads[ri], px, py, zr, w, th)
                ok, _, zs = check(ground, lx, ly, zr, lth, SURFACES if drive >= OWN_DRIVE else TRACK_SURFACES)
                if ok:
                    got = (lx, ly, zs, lth)
                    break
            if got is not None:
                break
    if got is not None:
        lx, ly, zs, lth = got
        moved = math.hypot(lx - x, ly - y)
        sp["position"] = [float(lx), float(ly), float(zs + LIFT)]
        sp["rotationMatrix"] = _rot(lth)
        if not first:
            return ("kept" if moved < 0.5 else "onto its lane"), moved, ""
        return ("moved" if drive >= MAIN_DRIVE else "moved, minor road"), moved, first
    return "not placed", 0.0, first


def relocate(spawns, roads, cells, origin, cell_m=64.0, log=print, trees=None, tile_m=384.0):
    """Every spawn point onto a free lane (place). Returns the report {status: n, 'changed': [...]}."""
    R = Roads(roads)
    ground = Ground(cells, origin, cell_m, trees, tile_m)
    rep = {"spawns": len(spawns), "status": {}, "changed": []}
    for sp in spawns:
        old = list(sp["position"])
        st, m, why = place(R, ground, sp)
        rep["status"][st] = rep["status"].get(st, 0) + 1
        if st != "kept":
            rep["changed"].append({"name": sp.get("name"), "status": st, "moved_m": round(m, 1), "why": why,
                                   "from": [round(v, 2) for v in old],
                                   "to": [round(v, 2) for v in sp["position"]]})
    log("spawn points on a free lane:", rep["status"])
    return rep
