"""The guard rails of a built level laid again along the edge of the road as it is now.

The rails (guardrail_mesh.py) are 3 m models of the game's Italy level, one forest item each, pitched along the chord
of a line whose height was read from the road before the later steps changed the road's edge (seams, sags, lips,
pavements). Where that line had a dip or the next piece read another surface, the pieces part: 302 of 4,003 joints had
a step of more than 5 cm, some more than 30 cm, up and down in turn. A player's picture of the climb above Magliaso
(654,-1006 .. 646,-1029) shows it: the steps measured in the picture (5, 24, 14, 7, 1, 1, -15, 15, 0 px) are those of
the file seen from that camera within 1 px, joint by joint (pieces laid level or tilted the other way would give 19,
31, 23, 17, 11, 10, -3, 22, 7 or worse). So the game reads the rotation as we write it and the layout was at fault.

Every run of pieces is taken as a line and laid again:
- in plan the line is smoothed and stands EDGE_OUT outside the last flat face of the road (or of the pavement) beside
  it, ON_EDGE where there is nothing under its posts (a deck, a wall face: the posts stand against the slab's side); a
  rail that stands back from the road more than SET_BACK keeps its distance;
- its height is the edge of the surface it belongs to (the face nearest to the rail's own height, never the road under
  a bridge nor the one over it), smoothed along the rail; a low wall under it lifts it a little;
- the pieces lie between shared joint points, so that two neighbours meet at every joint; the end pieces take the
  pitch of their neighbour;
- a lay-by (paving beside the road that ends above a drop) has its rail on the outer edge; a rail across a yard is taken
  away, one along a yard with nothing to fall into too;
- it is open where a carriageway, a path or a yard goes through at the same level, where an AI road crosses, and where a
  wall or a building stands up in its place; a rail along another rail is laid once;
- and where the ground rises beside the road so that the rail would lie in the bank (BURIED);
- a lamp, hydrant or bin that stands in the new rail goes behind it, the lamp with its light;
- two runs in line with a hole of up to FILL m between them, and nothing passing there, become one; what is left with
  less than MIN_PIECES pieces goes.

Works on a build and on a released level (level_shapes finds the roads' fine shapes in the tiles of perf_stream too),
after the steps that move the asphalt and the ground (road_humps, pavements, wall_tops, one_ground). A second run does
nothing (the marker): the line would be smoothed again.
    python -c "import rails_fix, sys; rails_fix.rails_fix_step(sys.argv[1], report=sys.argv[2])" LEVELROOT report.json
"""
import collections, json, os, re, time
import numpy as np
from scipy.ndimage import binary_closing, median_filter
from scipy.sparse import diags, identity
from scipy.sparse.linalg import spsolve
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
import bng
import guardrail_mesh as gm
import road_lips
import road_mesh
from level_shapes import LevelShapes
from config import LEVEL_NAME

STEP = 0.5            # m between the stations of a line
PITCH = 2.8           # m from joint to joint, as Italy lays them (0.2 m of overlap)
EDGE_OUT = 0.30       # m from the edge of the asphalt to the back of the beam
ON_EDGE = 0.20        # m, the same where nothing carries the posts beside the slab
EDGE_MIN = 0.15       # m, never nearer than this to the asphalt
SET_BACK = 1.2        # m, a rail further than this from the edge has left it: it is brought back
REACH_IN, REACH_OUT = 3.0, 3.0      # m, the edge is looked for this far on the road's side and behind the rail
REACH_FAR = 8.0       # m, and this far where the line has left the road (it cut a bay or a bend, down in the ditch)
FLAT = 0.93           # |normal z| of a face that is driven on (the lips are 24 degrees: 0.91)
LEVEL = 1.0           # m, a surface further from the rail's own height is another road
LEVEL_FAR = 2.0       # m, but for a rail that has no road at all (it slid down the bank)
SMOOTH_XY, SMOOTH_E, SMOOTH_Z = 9.0, 10.0, 60.0     # m, m, weight of the smoothing of the height
CAP_LOW = 0.25        # m, a wall this much over the road under the rail only hides its posts
CAP_HIGH = 0.50       # m, a wall higher than this over the road stands in the beam
BURIED = 0.4          # m, ground this much over the edge of the road where the rail would stand: no rail, there is nothing to fall into
HOLLOW = 0.6          # m, ground deeper than this under the foot does not carry a post
THROUGH = 1.6         # m behind the rail that must be paved, at its level, for a passage
STEP_THROUGH = 0.35   # m, and at most this much higher or lower
YARD_MAX = 16.0       # m, a yard open along a longer stretch lies beside the rail, it is no driveway
YARD_MIN, YARD_FAR = 1.6, 10.0      # m, a paved strip beside the road counts from this width; it is followed this far
YARD_STEP = 0.3       # m, two neighbouring samples of one paving differ at most this much
BAY_MAX = 4.5         # m, a rail at the road is moved out to the edge of a lay-by at most this deep
BAY_MIN = 5.0         # m, and at least this long
BAY_FALL = 0.6        # m, it ends where its paving is this much lower or higher than the road
BAY_DEEP = 2.5        # m, a rail that stands beyond it goes to its edge only when it is this deep, else to the road
PATH_MIN = 1.2        # m, a road or path going off through the rail opens it from this width
DROP = 1.0            # m, the ground falling more than this within DROP_R m behind the rail: a rail is needed
DROP_R = 3.0
NET = 3.0             # m, a shorter stretch over the asphalt's edge or a corner of a yard does not open the rail
CROSS = 0.8           # m beyond the half width of an AI road that crosses
DOUBLE = 1.2          # m, a rail this near and parallel is the same one
FILL, FILL_DROP = 9.0, 14.0         # m, a hole up to this long between two runs in line is closed (above a drop)
HOLE = 10.0           # m, holes up to this are listed in the report
SHORT = 6.0           # m, a hole shorter than this looks like a missing piece
MIN_PIECES = 3
STRAY = 5             # pieces, a shorter rail that no road runs along goes
BODY = (-0.10, 0.18)  # m, the beam and the posts across the line (towards the road, away from it)
MARKER = "art/shapes/guardrails/rails_fix.txt"
ROAD = re.compile(r"mp_road_(?!wall)")
WALK = re.compile(r"mp_(sidewalk|path_paved|island_top)$")
YARD = re.compile(r"mp_(hard_(?!bank)|path_dirt)")
PROP_NEAR, PROP_BACK, LIGHT_R = 0.30, 0.40, 1.5     # m, an object this near the beam goes this far behind it; its light
SKIP = re.compile(r"markings|paint|wear|roundabout_fill")


def in_group(s, group):
    return s.group == group or s.group.startswith(group + "/")


# --- what stands round the rails --------------------------------------------------------------------------------------
def near(S, x, y, z, tol):
    """Height of the face of S nearest to z at the points, nan where none is within tol."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    z = np.broadcast_to(np.asarray(z, float), x.shape)
    out = np.full(x.size, np.nan)
    if S is None:
        return out.reshape(x.shape)
    a, b = (S.height(x.ravel(), y.ravel(), m) for m in ("high", "low"))
    zz = z.ravel()
    a = np.where(np.abs(a - zz) <= np.abs(b - zz), a, b)
    ok = np.isfinite(a) & (np.abs(a - zz) < tol)
    out[ok] = a[ok]
    return out.reshape(x.shape)


class World:
    """The surfaces round the rails: carriageways, pavements, yards, wall tops, terrain, AI roads."""

    def __init__(self, zi, lv, pts):
        tree = cKDTree(pts)
        got = collections.defaultdict(list)
        shapes = LevelShapes(zi, lv)
        for group in ("roads", "walls"):
            for s in shapes.select(lambda s: in_group(s, group) and not SKIP.search(s.file.rsplit("/", 1)[1])):
                parts = shapes.tris(s)
                if not parts:
                    continue
                t = np.concatenate([q for _, q in parts])
                mat = np.repeat(np.array([m for m, _ in parts], object), [len(q) for _, q in parts])
                c = t[:, :, :2].mean(1)
                r = np.linalg.norm(t[:, :, :2] - c[:, None], axis=2).max(1)
                k = tree.query(c)[0] < 12.0 + r
                for m in set(mat[k]):
                    q = t[k & (mat == m)]
                    nz = np.abs(road_lips._nz(q)[:, 2])
                    if group == "walls":
                        got["cap"].append(q[nz > 0.5])
                    elif m == "mp_bridge_parapet":
                        got["cap"].append(q[nz > 0.5])
                    else:
                        got["any"].append(q[nz > 0.5])        # with the sloped sides: what an object can stand on
                        for name, rx in (("road", ROAD), ("walk", WALK), ("yard", YARD)):
                            if rx.match(m):
                                got[name].append(q[nz > FLAT])
        for name in ("road", "walk", "yard", "cap", "any"):
            t = np.concatenate(got[name]) if got[name] else np.zeros((0, 3, 3))
            setattr(self, name, road_mesh.TriSurface(t) if len(t) else None)
        self.house = House(shapes, tree)
        self.made = House(shapes, tree, made=True)
        self.ground = road_lips.Ground(zi, lv).terrain
        self.ai = ai_segments(zi, lv, tree)

    def cap_over(self, x, y, z):
        """How far the highest wall top at the points stands over z (up to 4 m), -9 where none is near."""
        h = near(self.cap, x, y, np.asarray(z) + 1.0, 3.0)
        return np.where(np.isfinite(h), h - z, -9.0)

    def paved(self, x, y, z, tol):
        """Height of the paving (road, pavement or yard) nearest to z."""
        h = np.stack([near(getattr(self, k), x, y, z, tol) for k in ("road", "walk", "yard")])
        i = np.argmin(np.where(np.isfinite(h), np.abs(h - z), 99.0), axis=0)
        return np.take_along_axis(h, i[None], 0)[0]

    def stand(self, q, z):
        """Height of what an object at the point q stands on: the mesh face nearest to z, else the terrain."""
        x, y = np.array([q[0]]), np.array([q[1]])
        h = np.array([near(S, x, y, z, 0.8)[0] for S in (self.any, self.cap)])
        return h[np.nanargmin(np.abs(h - z))] if np.isfinite(h).any() else float(self.ground(x, y)[0])

    def drop(self, xy, out, z, clear=1.7):
        """How far the ground falls below z within DROP_R m behind the points (0 where a wall or a house stands less
        than `clear` m behind them)."""
        o = np.arange(0.4, DROP_R + 0.01, 0.4)
        x, y = (xy[:, None, k] + o[None] * out[:, None, k] for k in (0, 1))
        zz = np.repeat(np.asarray(z, float)[:, None], len(o), 1)
        h = np.fmax(self.ground(x.ravel(), y.ravel()).reshape(x.shape), self.paved(x, y, zz, 1.5))
        h = np.fmax(h, near(self.cap, x, y, zz, 1.5))
        shut = (self.cap_over(x, y, zz) > CAP_HIGH) | self.house(x, y, zz, 0.25)
        free = (np.cumsum(shut, axis=1) == 0) & ~shut[:, o < clear].any(1)[:, None]     # nothing to fall into there
        return np.maximum(np.where(free, zz - h, 0.0).max(1), 0.0)


class House:
    """The walls of the buildings (made: the fences and walls of the places modelled by hand, props/...) as points: is one
    near a point, at the height of the beam?"""

    def __init__(self, shapes=None, tree=None, tri=None, made=False):
        got = [np.zeros((0, 3, 3))] if tri is None else [np.asarray(tri, float)]
        def keep(s):
            if made:                                          # props_*: signs and posts, they do not open a rail
                return in_group(s, "props") and not s.file.rsplit("/", 1)[1].startswith("props_")
            return in_group(s, "buildings")
        for s in shapes.select(keep) if shapes else ():
            parts = shapes.tris(s)
            if parts:
                t = np.concatenate([q for _, q in parts])
                c = t[:, :, :2].mean(1)
                r = np.linalg.norm(t[:, :, :2] - c[:, None], axis=2).max(1)
                t = t[tree.query(c)[0] < 6.0 + r]
                got.append(t[np.abs(road_lips._nz(t)[:, 2]) < 0.3])
        q = self.points(np.concatenate(got))
        self.z = q[:, 2:]
        self.tree = cKDTree(q[:, :2]) if len(q) else None

    @staticmethod
    def points(t, step=0.2):
        """(n, 4) x, y, lowest and highest z of upright triangles, every `step` m along their foot line."""
        if not len(t):
            return np.zeros((0, 4))
        e = np.roll(t, -1, 1)[:, :, :2] - t[:, :, :2]
        u = e[np.arange(len(t)), np.argmax(np.hypot(e[..., 0], e[..., 1]), axis=1)]
        u = u / np.maximum(np.hypot(*u.T), 1e-9)[:, None]
        s = np.einsum("ijk,ik->ij", t[:, :, :2], u)
        lo, hi = s.min(1), s.max(1)
        n = np.ceil((hi - lo) / step).astype(int) + 1
        i = np.repeat(np.arange(len(t)), n)
        k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        v = lo[i] + (hi - lo)[i] * k / np.maximum(n[i] - 1, 1)
        zlo, zhi = np.full(len(i), np.inf), np.full(len(i), -np.inf)
        for a in range(3):
            b = (a + 1) % 3
            sa, sb = s[i, a], s[i, b]
            f = (v - sa) / np.where(np.abs(sb - sa) < 1e-9, 1e-9, sb - sa)
            z = t[i, a, 2] + np.clip(f, 0, 1) * (t[i, b, 2] - t[i, a, 2])
            ok = (v >= np.minimum(sa, sb) - 1e-6) & (v <= np.maximum(sa, sb) + 1e-6)
            zlo, zhi = np.where(ok, np.minimum(zlo, z), zlo), np.where(ok, np.maximum(zhi, z), zhi)
        p = t[i, 0, :2] + (v - s[i, 0])[:, None] * u[i]
        return np.column_stack([p, zlo, zhi])

    def __call__(self, x, y, z, r, lo=0.35, hi=0.8):
        """Is there a building's wall within r m in plan, between lo and hi m over z?"""
        x, y, z = (np.asarray(a, float) for a in (x, y, z))
        out = np.zeros(x.size, bool)
        if self.tree is None:
            return out.reshape(x.shape)
        zz = z.ravel()
        near_ = np.flatnonzero(self.tree.query(np.c_[x.ravel(), y.ravel()], distance_upper_bound=r)[0] < r)
        for i, js in zip(near_, self.tree.query_ball_point(np.c_[x.ravel(), y.ravel()][near_], r)):
            q = self.z[js]
            out[i] = ((q[:, 0] < zz[i] + hi) & (q[:, 1] > zz[i] + lo)).any()
        return out.reshape(x.shape)


def ai_segments(zi, lv, tree):
    """(k, 8) x0 y0 z0 x1 y1 z1, half width, road number of the AI roads' segments near the rails."""
    out = []
    items = road_lips._items(zi, f"{lv}/main/MissionGroup/AIRoads/items.level.json")
    for i, o in enumerate(o for o in items if o.get("class") == "DecalRoad" and len(o.get("nodes", ())) > 1):
        N = np.asarray(o["nodes"], float)
        s = np.c_[N[:-1, :3], N[1:, :3], np.minimum(N[:-1, 3], N[1:, 3]) / 2, np.full(len(N) - 1, i)]
        ln = np.linalg.norm(s[:, 3:5] - s[:, :2], axis=1)
        out.append(s[tree.query((s[:, :2] + s[:, 3:5]) / 2)[0] < ln / 2 + 12.0])
    return np.concatenate(out) if out else np.zeros((0, 8))


# --- the rails as lines -----------------------------------------------------------------------------------------------
def chains(P, R):
    """The runs of pieces, as index lists: each piece followed by the one whose near end is at its far end."""
    A, B, X = P - 1.5 * R[:, 0], P + 1.5 * R[:, 0], R[:, 0, :2]
    tree, cand = cKDTree(A[:, :2]), []
    for i, near_ in enumerate(tree.query_ball_point(B[:, :2], 1.4)):
        for j in near_:
            dz = abs(A[j, 2] - B[i, 2])
            if j != i and X[i] @ X[j] > 0.5 and dz < 1.5:
                cand.append((float(np.hypot(*(A[j, :2] - B[i, :2])) + 0.5 * dz), i, j))
    nxt, prv = np.full(len(P), -1), np.full(len(P), -1)
    for _, i, j in sorted(cand):
        if nxt[i] < 0 and prv[j] < 0:
            k = j
            while nxt[k] >= 0:
                k = nxt[k]
            if k != i:                                        # not a ring
                nxt[i], prv[j] = j, i
    runs = []
    for i in np.flatnonzero(prv < 0):
        r = [int(i)]
        while nxt[r[-1]] >= 0:
            r.append(int(nxt[r[-1]]))
        runs.append(r)
    return runs


def line_of(P, R, run):
    """(n, 3) the joints of a run: its two ends and the middles between neighbours."""
    P, X, Y = P[run], 1.5 * R[run, 0], R[run, 1]
    P = P + gm.FACE_OUT * Y
    return np.vstack([P[:1] - X[:1], (P[:-1] + X[:-1] + P[1:] - X[1:]) / 2, P[-1:] + X[-1:]])


def resample(L, step=STEP):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, :2], axis=0).T))]
    s = np.linspace(0, d[-1], max(int(round(d[-1] / step)), 1) + 1)
    return np.column_stack([np.interp(s, d, L[:, k]) for k in range(L.shape[1])])


def length(L):
    return float(np.hypot(*np.diff(L[:, :2], axis=0).T).sum())


def outward(L):
    """Unit vectors to the left of the line: away from the road."""
    T = np.gradient(L[:, :2], axis=0)
    T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
    return np.column_stack([-T[:, 1], T[:, 0]])


def savgol(a, length):
    n = len(a)
    w = min(int(length / STEP) | 1, n if n % 2 else n - 1)
    return savgol_filter(a, w, 2, axis=0, mode="interp") if w >= 5 else a


def whittaker(z, w, lam):
    """The smoothest curve through the heights z of weight w (second differences weighed lam)."""
    n = len(z)
    if n < 3:
        return z
    D = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    return spsolve((diags(w) + lam * D.T @ D + 1e-9 * identity(n)).tocsc(), w * z)


def fill(a):
    """nan replaced from the neighbours along the line; None when all are nan."""
    ok = np.isfinite(a)
    return np.interp(np.arange(len(a)), np.flatnonzero(ok), a[ok]) if ok.any() else None


def closed(mask, k=8):
    """The mask with its holes of up to 2 k stations filled."""
    return binary_closing(np.pad(mask, k + 1, mode="edge"), iterations=k, border_value=0)[k + 1:-k - 1]


def edge(W, L, out, reach=REACH_IN, yard=False, level=LEVEL):
    """Per station: distance of the edge of the paved surface the rail runs along (+ = behind the line), its height,
    and what goes on behind the rail at its level (0 nothing, 1 yard, 2 road). yard: whether the rail runs along a
    yard, or for each station whether the edge of its yard is meant."""
    off = np.arange(-reach, REACH_OUT + 1e-6, 0.1)
    x, y = (L[:, None, k] + off[None] * out[:, None, k] for k in (0, 1))
    z = np.repeat(L[:, 2:3], len(off), 1)
    H = {k: near(getattr(W, k), x, y, z, level) for k in ("road", "walk", "yard")}
    main = np.where(np.isfinite(H["road"]), H["road"], H["walk"])
    n = len(L)
    yard = np.broadcast_to(np.asarray(yard, bool), n)
    main = np.where(np.isfinite(main) | ~yard[:, None], main, H["yard"])
    e, ze, thru = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n, int)
    zero = int(np.argmin(np.abs(off)))
    for i in range(n):
        on = np.flatnonzero(np.isfinite(main[i]))
        if not len(on):
            continue
        # from the last paved sample in front of the rail outwards, over slits of up to 0.3 m
        k = on[on <= zero][-1] if (on <= zero).any() else on[0]
        while True:
            nx = on[(on > k) & (on <= k + 3)]
            if not len(nx) or abs(main[i, nx[0]] - main[i, k]) > STEP_THROUGH:
                break
            k = nx[0]
        e[i], ze[i] = off[k] + 0.05, main[i, max(k - 1, 0)] if np.isfinite(main[i, max(k - 1, 0)]) else main[i, k]
        for kind, code in (("yard", 1), ("road", 2)):
            h = H[kind][i, (off > 0.3) & (off < 0.3 + THROUGH)]
            both = np.where(np.isfinite(h), h, H["road"][i, (off > 0.3) & (off < 0.3 + THROUGH)])
            if np.isfinite(h).mean() > 0.3 and np.isfinite(both).mean() > 0.85 \
                    and np.nanmax(np.abs(both - ze[i])) < STEP_THROUGH:
                thru[i] = code
    return e, ze, thru


def stretches(mask):
    i = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(i[::2], i[1::2]))


def yards(W, L, out, e, ze):
    """What paving goes on beyond the edge e (height ze) of the road at each station: 0 none, 1 a lay-by (it ends
    within YARD_FAR m and the ground falls behind it), 2 a yard or a drive; and the distance of its outer edge."""
    n = len(L)
    kind, eo = np.zeros(n, int), np.array(e, float)
    ok = np.isfinite(e) & np.isfinite(ze)
    if not ok.any():
        return kind, eo
    off = np.arange(-0.1, YARD_FAR + 0.01, 0.2)
    x, y = (L[ok, None, k] + (e[ok, None] + off[None]) * out[ok, None, k] for k in (0, 1))
    z = np.repeat(ze[ok, None], len(off), 1)
    h = W.paved(x, y, z, 2.0)
    wall = W.cap_over(x, y, np.where(np.isfinite(h), h, z)) > CAP_HIGH
    last, height, goes_on = np.zeros(ok.sum(), int), ze[ok].copy(), np.zeros(ok.sum(), bool)
    for i in range(len(h)):
        k = 0
        for j in range(1, len(off)):
            if wall[i, j] or j - k > 3:
                goes_on[i] = wall[i, j]
                break
            if np.isfinite(h[i, j]):
                if abs(h[i, j] - height[i]) > YARD_STEP or abs(h[i, j] - ze[ok][i]) > BAY_FALL:
                    break
                k, height[i] = j, h[i, j]
        last[i] = k
        goes_on[i] |= k >= len(off) - 4
    w = off[last]
    far = L[ok, :2] + (e[ok] + w + 0.1)[:, None] * out[ok]
    fall = W.drop(far, out[ok], height, DROP_R + 0.1)
    none = w < YARD_MIN
    kind[ok] = np.where(none, 0, np.where(~goes_on & (fall > DROP), 1, 2))
    eo[ok] = e[ok] + np.where(none, 0.0, w + 0.1)
    return kind, eo


def back_to_road(W, L):
    """The line smoothed in plan, its stretches that have left the road's edge brought back to it (or to the outer edge
    of the lay-by they stand on); why each station is open; whether the rail runs along a yard, by station."""
    L = L.copy()
    n = len(L)
    L[:, :2] = savgol(L[:, :2], SMOOTH_XY)
    out = outward(L)
    level = LEVEL
    yard = not np.isfinite(edge(W, L, out, REACH_FAR)[0]).mean() > 0.2
    if yard and np.isfinite(edge(W, L, out, REACH_FAR, level=LEVEL_FAR)[0]).mean() > 0.6:
        yard, level = False, LEVEL_FAR
    e, ze, _ = edge(W, L, out, yard=yard)
    good = np.isfinite(e) & (e > -SET_BACK) & (e < 1.0) & (np.abs(ze - L[:, 2]) < 0.7)
    z2 = np.where(good, ze, np.nan)
    if not good.all():
        far, e2 = L.copy(), np.full(n, np.nan)
        e_own, z_own, _ = edge(W, L, out, REACH_FAR, yard, level)
        for _ in range(6):                                    # the road's height goes on from the good stretches
            if np.isfinite(z2).any():
                far[:, 2] = fill(z2)
            e2, z, _ = edge(W, far, out, REACH_FAR, yard, level)
            up = np.isfinite(z_own) & ~(z > z_own - 0.3)      # a rail slides down from its road, never up to it
            e2, z = np.where(up, e_own, e2), np.where(up, z_own, z)
            new = np.isfinite(z) & ~np.isfinite(z2)
            z2[new] = z[new]
            if not new.any():
                break
        e = np.where(good, e, np.where(e2 < REACH_OUT - 0.5, e2, np.nan))
    has = np.isfinite(e)
    if not has.any():
        return L, np.full(n, "no road", object), np.full(n, yard)
    bay, open_ = np.zeros(n, bool), np.zeros(n, bool)
    if not yard:
        kind, eo = yards(W, L, out, e, np.where(np.isfinite(e), z2, np.nan))
        left = has & (e < -SET_BACK)                          # the rail stands behind the road's edge
        for a, b in stretches(closed(kind == 1, 4)):
            k = np.flatnonzero(kind[a:b] == 1) + a
            deep, away = np.median(eo[k] - e[k]), np.median(eo[k])      # its depth, its edge from the rail
            if len(k) * STEP < BAY_MIN + 2 and (kind[max(a - 6, 0):b + 6] == 2).any():
                kind[a:b], go = 2, False                      # a corner of a yard that goes on
            elif left[k].mean() < 0.5:
                go = deep <= BAY_MAX and len(k) * STEP >= BAY_MIN
            elif abs(away) < SET_BACK:
                go = len(k) * STEP >= NET
            else:
                go = deep >= BAY_DEEP and len(k) * STEP >= BAY_MIN
            if go:
                bay[a:b] = True
                e[a:b] = np.interp(np.arange(a, b), k, eo[k])
        open_ = left & (kind == 2) & ~bay
        has |= bay
    if not good.all() or bay.any():
        has = closed(has)
        m = median_filter(fill(e), size=min(9, n if n % 2 else n - 1), mode="nearest")
        L[:, :2] += out * (savgol(m, 5.0) + EDGE_OUT)[:, None]
        L[:, 2] = fill(np.where(good & ~bay, ze, z2))
        L = resample(np.c_[L, has, bay, open_])
        L[:, :2] = savgol(L[:, :2], SMOOTH_XY)
        has, bay, open_ = (L[:, k] > 0.5 for k in (3, 4, 5))
    why = np.full(len(L), "", object)
    why[~has] = "no road"
    for a, b in stretches(closed(open_, 3)):
        if (b - a) * STEP > NET:
            why[a:b] = "yard"
    return L[:, :3], why, bay | yard


def guide(W, L):
    """A line (n, 3) laid on the edge of its road, and why each station must stay open ('' = rail)."""
    L, why, yard = back_to_road(W, resample(L))
    out = outward(L)
    e, ze, thru = edge(W, L, out, yard=yard)
    n = len(L)
    alone = (why == "no road").all()
    if alone:                                                 # it stands on a wall or on the ground
        why[:] = ""
    if yard.all() or alone:
        fall = W.drop(L[:, :2], out, np.where(np.isfinite(ze), ze, L[:, 2]))
        if np.median(fall) < DROP / 2 or (length(L) < STRAY * PITCH and np.median(fall) < DROP):
            why[:] = "no road"                                # nothing to fall into, or a stray stub
    lay_by = yards(W, L, out, e, ze)[0] == 1                  # nothing drives off there
    for a, b in stretches(closed((thru > 0) & ~lay_by, 2)):
        path = (thru[a:b] == 2).mean() > 0.5
        if (b - a) * STEP > (PATH_MIN if path else NET) and (path or (b - a) * STEP <= YARD_MAX):
            why[a:b] = np.where(why[a:b] == "", "passage", why[a:b])
    # in plan: an outlier of the edge (a side road, a lay-by) does not pull the rail
    beside = np.isfinite(e) & (e > -SET_BACK) & (e < 1.0)
    e1 = fill(np.where(beside, e, np.nan))
    if e1 is not None and beside.mean() > 0.3:
        size = min(int(SMOOTH_E / STEP) | 1, n if n % 2 else n - 1)
        m = median_filter(e1, size=size, mode="nearest")
        foot = L[:, :2] + out * (m + EDGE_OUT)[:, None]
        zf = np.where(np.isfinite(ze), ze, L[:, 2])
        hollow = (zf - W.ground(*foot.T) > HOLLOW) & (W.cap_over(*foot.T, zf) < -0.5)
        for k in ("walk", "yard"):
            hollow &= ~np.isfinite(near(getattr(W, k), *foot.T, zf, 0.4))
        gap = np.where(hollow, ON_EDGE, EDGE_OUT)
        t = savgol(m + gap, SMOOTH_E)
        low = np.where(beside & (np.abs(e1 - m) < 0.8), e1 + EDGE_MIN, -9.0)      # never on the asphalt
        for _ in range(6):
            t = savgol(np.maximum(t, low), SMOOTH_E / 2)
        t = np.maximum(t, low - 0.03)
        L[:, :2] += out * t[:, None]
    e1b, _, _ = edge(W, L, outward(L), yard=yard)
    # in height: the surface beside it, else what it stands on
    z = np.where(np.isfinite(ze), ze, np.nan)
    under = near(W.cap, *L[:, :2].T, L[:, 2], 0.6)
    g = W.ground(*L[:, :2].T)
    z = np.where(np.isfinite(z), z, np.where(np.isfinite(under), under, np.where(np.abs(g - L[:, 2]) < 0.6, g, np.nan)))
    why[~np.isfinite(z) & ~closed(np.isfinite(z))] = "nothing under it"
    z = fill(z)
    if z is None:
        return L, np.full(n, "nothing under it", object)
    if n >= 5:
        z = median_filter(z, size=5, mode="nearest")
    ax = [L[:, :2] + outward(L) * o for o in (BODY[0], 0.0, BODY[1])]
    cap = np.max([W.cap_over(*q.T, z) for q in ax], axis=0)
    lift = np.where((cap > CAP_LOW) & (cap <= CAP_HIGH), cap - CAP_LOW, 0.0)
    why[(cap > CAP_HIGH) & (why == "")] = "wall"
    why[W.house(*(L[:, :2] + outward(L) * np.mean(BODY)).T, z, 0.14) & (why == "")] = "building"
    for a, b in stretches(closed(W.made(*(L[:, :2] + outward(L) * np.mean(BODY)).T, z, 0.2), 4)):
        if (b - a) * STEP > NET:                              # less is a post
            why[a:b] = np.where(why[a:b] == "", "fence", why[a:b])
    # a wall between the road and the rail
    for o in (-0.4, -0.8, -1.2):
        between = np.isfinite(e1b) & (e1b < o) & (W.cap_over(*(L[:, :2] + outward(L) * o).T, z) > CAP_HIGH)
        why[between & (why == "")] = "wall"
    # a bank that rises from the edge of the road: the rail lay in it with the back of its beam out (the motorway at Maroggia)
    for a, b in stretches(closed(W.ground(*L[:, :2].T) - z > BURIED, 4)):
        if (b - a) * STEP > NET:
            why[a:b] = np.where(why[a:b] == "", "bank", why[a:b])
    # a side surface may jump (another piece of road, a pavement): heights far from the curve count little
    w = np.ones(n)
    for _ in range(4):
        s = whittaker(z + lift, w, SMOOTH_Z)
        w = 1.0 / (1.0 + ((z + lift - s) / 0.08) ** 2)
    L[:, 2] = s - 0.02
    on = np.isfinite([near(W.road, *(L[:, :2] + outward(L) * o).T, L[:, 2], 0.6) for o in (0.0, BODY[1])]).all(0)
    flat = on | np.isfinite([near(W.yard, *(L[:, :2] + outward(L) * o).T, L[:, 2], 0.4) for o in (0.0, BODY[1])]).all(0)
    cross, lane = crossing(W, L)
    for a, b in stretches(on | (lane & flat)):
        if (b - a) * STEP > NET:                              # less is a bulge of the asphalt or of the AI road's width
            why[a:b] = np.where(why[a:b] == "", np.where(on[a:b], "asphalt", "road"), why[a:b])
    why[cross] = "road"
    return L, why


def crossing(W, L):
    """The stations inside an AI road that goes across the rail, and those in the lanes of any other one (the road the
    rail runs along: its width often reaches a little past the asphalt)."""
    cross, lane = np.zeros(len(L), bool), np.zeros(len(L), bool)
    if not len(W.ai):
        return cross, lane
    T = np.gradient(L[:, :2], axis=0)
    T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
    lo, hi = L[:, :2].min(0) - 8, L[:, :2].max(0) + 8
    S = W.ai[(np.maximum(W.ai[:, 0], W.ai[:, 3]) > lo[0]) & (np.minimum(W.ai[:, 0], W.ai[:, 3]) < hi[0])
             & (np.maximum(W.ai[:, 1], W.ai[:, 4]) > lo[1]) & (np.minimum(W.ai[:, 1], W.ai[:, 4]) < hi[1])]
    # the line, 2 m longer at both ends
    Q = np.vstack([L[0, :2] - 2 * T[0], L[:, :2], L[-1, :2] + 2 * T[-1]])
    zq = np.r_[L[0, 2], L[:, 2], L[-1, 2]]
    over = {s[7] for s in S if meets(Q, zq, s)}
    for s in S:
        d = s[3:5] - s[:2]
        ln = max(float(np.hypot(*d)), 1e-9)
        t = np.clip(((L[:, :2] - s[:2]) @ d) / ln ** 2, 0, 1)
        dist = np.hypot(*(L[:, :2] - s[:2] - t[:, None] * d).T)
        level = np.abs(L[:, 2] - (s[2] + t * (s[5] - s[2]))) < 1.5
        if s[7] in over:
            slant = np.abs(T @ d) / ln < 0.8
            cross |= level & slant & (dist < s[6] + CROSS)
        lane |= level & (dist < s[6] - 0.35)
    return cross, lane


def meets(Q, zq, s):
    """Does the segment s of an AI road cut the line Q (heights zq) in plan, at its level?"""
    a, b, d = Q[:-1], np.diff(Q, axis=0), s[3:5] - s[:2]
    den = b[:, 0] * d[1] - b[:, 1] * d[0]
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    r = s[:2] - a
    u = (r[:, 0] * d[1] - r[:, 1] * d[0]) / den
    v = (r[:, 0] * b[:, 1] - r[:, 1] * b[:, 0]) / den
    return bool(((u >= 0) & (u <= 1) & (v >= 0) & (v <= 1) & (np.abs(zq[:-1] - s[2] - v * (s[5] - s[2])) < 1.5)).any())


def trim(L, turn=0.71, back=3.0):
    """The line without its ends that turn off by more than 45 degrees within `back` m (a rail ends along its road)."""
    k = int(back / STEP)
    for _ in range(2):
        L = L[::-1]
        while len(L) > 2 * k:
            T = np.diff(L[:, :2], axis=0)
            T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
            if T[-1] @ T[-1 - k] >= turn:
                break
            L = L[:-1]
    return L


# --- laying ----------------------------------------------------------------------------------------------------------
def join(lines, ok, deep=None):
    """Lines in line with each other over a hole of up to FILL m (FILL_DROP where deep(hole) finds a drop) become one
    when ok(points) gives the points of a rail there."""
    lines, joined = [np.asarray(l) for l in lines], 0
    again = len(lines) > 1
    while again:
        again = False
        A = np.array([l[0, :2] for l in lines])
        tree = cKDTree(A)
        for i, a in enumerate(lines):
            k = min(4, len(a) - 1)
            for j in sorted(tree.query_ball_point(a[-1, :2], FILL_DROP), key=lambda j: np.hypot(*(A[j] - a[-1, :2]))):
                if j == i:
                    continue
                b = lines[j]
                m = min(4, len(b) - 1)
                u, v, d = a[-1] - a[-1 - k], b[m] - b[0], b[0] - a[-1]
                ln, lu, lv = (np.hypot(*q[:2]) for q in (d, u, v))
                if u[:2] @ v[:2] < 0.75 * lu * lv or abs(d[2]) > 0.15 * ln + 0.3:
                    continue
                if ln > 0.6 and (d[:2] @ u[:2] < 0.9 * ln * lu or d[:2] @ v[:2] < 0.9 * ln * lv):
                    continue
                # the hole follows the two directions (a curve of third degree)
                s = np.linspace(0, 1, max(int(ln / STEP), 1) + 1)[1:-1, None]
                U, V = u / lu * ln, v / lv * ln
                g = ((2 * s ** 3 - 3 * s ** 2 + 1) * a[-1] + (s ** 3 - 2 * s ** 2 + s) * U
                     + (3 * s ** 2 - 2 * s ** 3) * b[0] + (s ** 3 - s ** 2) * V)
                hole = np.vstack([a[-1:], g, b[:1]])
                if ln > FILL and not (deep and deep(hole)):
                    continue
                g = ok(hole)
                if g is None:
                    continue
                lines[i] = np.vstack([a, g[1:-1], b])
                del lines[j]
                joined, again = joined + 1, True
                break
            if again:
                break
    return lines, joined


def doubles(lines):
    """The lines without the stretches along a longer one."""
    order = sorted(range(len(lines)), key=lambda i: -length(lines[i]))
    laid, out, gone = [], [], 0.0
    for i in order:
        L = lines[i]
        T = -outward(L)[:, ::-1] * [1, -1]
        keep = np.ones(len(L), bool)
        if laid:
            Q = np.concatenate(laid)
            tree = cKDTree(Q[:, :3])
            for k, near_ in enumerate(tree.query_ball_point(L[:, :3], DOUBLE)):
                keep[k] = not any(abs(Q[j, 3:] @ T[k]) > 0.8 for j in near_)
        for a, b in stretches(keep):
            if b - a > 1:
                out.append(L[a:b])
                laid.append(np.c_[L[a:b], T[a:b]])
        gone += float((~keep).sum()) * STEP
    return out, gone


def pieces(L):
    """The items of one line: [(type, position, rotation (9,))], pieces between shared joints, then the two ends."""
    total = length(L)
    n = max(int(round((total - 0.1) / PITCH)), 1)
    total = min(total, n * (PITCH + 0.05))                    # never longer than a piece reaches
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, :2], axis=0).T))]
    s = np.linspace(0, total, n + 1)
    J = np.column_stack([np.interp(s, d, L[:, k]) for k in range(3)])
    out = []
    for p, q in zip(J[:-1], J[1:]):
        X = (q - p) / np.linalg.norm(q - p)
        Y = np.array([-X[1], X[0], 0.0]) / np.hypot(*X[:2])
        out.append((gm.MODULE, (p + q) / 2 - gm.FACE_OUT * Y, np.r_[X, Y, np.cross(X, Y)]))
    for name, (_, c, M), e in ((gm.END_START, out[0], -1), (gm.END_END, out[-1], 1)):
        out.append((name, c + e * gm.MODULE_LEN / 2 * M[:3], M))
    return out


def joint_steps(P, R, runs):
    """(height step, step across) in m of every joint of the runs, measured at the joint's middle."""
    out = []
    for r in runs:
        for i, j in zip(r, r[1:]):
            m, v = (P[i, :2] + P[j, :2]) / 2, []
            for k in (i, j):
                X = R[k, 0]
                t = (m - P[k, :2]) @ X[:2] / (X[:2] @ X[:2])
                v.append(P[k] + t * X)
            d = v[1] - v[0]
            out.append((d[2], np.hypot(*d[:2])))
    return np.array(out).reshape(-1, 2)


def lay(W, P, R):
    """The new lines of the rails P, R, and what was changed."""
    log = collections.Counter()
    opened = []
    runs = chains(P, R)
    parts = []

    def split(L, why):
        for a, b in stretches(why == ""):
            if b - a > 1:
                parts.append(L[a:b])
        for a, b in stretches(why != ""):
            log[why[a]] += (b - a) * STEP
            opened.append([why[a]] + [round(float(v), 1) for v in L[(a + b) // 2]] + [round((b - a) * STEP, 1)])

    for r in runs:
        split(*guide(W, line_of(P, R, r)))
    parts, log["double"] = doubles(parts)

    def free(G):
        """The points of a rail along the hole G, None where none can stand."""
        if len(G) < 3:
            return G
        L, why = guide(W, G)
        t, u = np.linspace(0, 1, len(G)), np.linspace(0, 1, len(L))
        M = np.column_stack([np.interp(t, u, L[:, k]) for k in range(3)])
        if (why != "").any() or np.abs(M[:, 2] - G[:, 2]).max() > 0.25 or np.hypot(*(M - G)[:, :2].T).max() > 2.5:
            return None
        side = ((M - G)[:, :2] * outward(G)).sum(1) * np.minimum(1.0, 4 * np.minimum(t, 1 - t))
        if length(G) < SHORT:
            side = np.maximum(side, -0.2)                     # the end of a lay-by: straight on, not back to the road
        G = G.copy()
        G[:, :2] += outward(G) * side[:, None]
        on = [np.isfinite(W.paved(*(G[:, :2] + o * outward(G)).T, G[:, 2], 0.6)) for o in (0.0, 0.5)]
        return None if np.all(on, axis=0).sum() * STEP > PATH_MIN else G      # a path or a yard goes out there

    def deep(G):
        return np.median(W.drop(G[:, :2], outward(G), G[:, 2])) > DROP or yards_edge(G)

    def yards_edge(G):
        """Is it along a lay-by above a drop?"""
        out = outward(G)
        e, ze, _ = edge(W, G, out, REACH_FAR)
        return (yards(W, G, out, e, ze)[0] == 1).mean() > 0.4
    parts, log["joined"] = join([trim(L) for L in parts], free, deep)
    lines = []
    for L in parts:
        if length(L) < (MIN_PIECES - 0.5) * PITCH:
            log["short"] += length(L)
            opened.append(["short"] + [round(float(v), 1) for v in L[len(L) // 2]] + [round(length(L), 1)])
        else:
            lines.append(L)
    lines.sort(key=lambda L: tuple(L[0]))
    return runs, lines, log, opened


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False)


def clear_props(zi, lv, W, Q, S):
    """The street objects of the forest (lamps, hydrants, bins) that stand in a new rail go PROP_BACK m behind it, a
    lamp with its light. Returns the changed files {name: text} and the list of what moved."""
    files, moved, lights = {}, [], []
    tree, back = cKDTree(Q[:, :2]), S[:, 1, :2]
    for name in sorted(zi.NameToInfo):
        if not (name.startswith(f"{lv}/forest/prop_") and name.endswith(".forest4.json")):
            continue
        lines, new = zi.read(name).decode("utf-8").split("\n"), False
        for i, ln in enumerate(lines):
            if not ln.strip():
                continue
            o = json.loads(ln)
            p = np.asarray(o["pos"], float)
            c, j = np.inf, -1                                 # how far it stands behind the nearest beam
            for k in tree.query_ball_point(p[:2], 2.0):
                d = p - Q[k]
                b = d[:2] @ back[k] - gm.FACE_OUT
                if abs(d @ S[k, 0]) < gm.MODULE_LEN / 2 + 0.1 and abs(d[2]) < 2.5 and abs(b) < abs(c):
                    c, j = b, k
            if j < 0 or abs(c) >= PROP_NEAR:
                continue
            q = p[:2] + (PROP_BACK - c) * back[j]
            h = W.stand(q, p[2])
            dz = float(np.clip(h - p[2], -0.6, 0.6))
            step = np.array([q[0] - p[0], q[1] - p[1], dz])
            o["pos"] = [round(float(v), 3) for v in p + step]
            lines[i], new = dump(o), True
            moved.append([o["type"]] + o["pos"] + [round(float(np.hypot(*step[:2])), 2)])
            if "light" in o["type"] or "lamp" in o["type"]:
                lights.append((p, step))
        if new:
            files[name] = "\n".join(lines)
    n = 0
    for name in sorted(zi.NameToInfo) if lights else ():
        if not (name.startswith(f"{lv}/main/") and name.endswith("items.level.json")):
            continue
        text = zi.read(name).decode("utf-8")
        if '"SpotLight"' not in text and '"PointLight"' not in text:
            continue
        lines, new = text.split("\n"), False
        for i, ln in enumerate(lines):
            if 'Light"' not in ln:
                continue
            o = json.loads(ln)
            if o.get("class") not in ("SpotLight", "PointLight") or "position" not in o:
                continue
            v = np.asarray(o["position"], float)
            for p, step in lights:
                if np.hypot(*(v - p)[:2]) < LIGHT_R and -1 < v[2] - p[2] < 14:
                    o["position"] = [round(float(a), 3) for a in v + step]
                    lines[i], new, n = dump(o), True, n + 1
                    break
        if new:
            files[name] = "\n".join(lines)
    return files, moved, n


def holes(W, lines, opened):
    """[[length, x, y, z, drop behind it, reason]] of the holes shorter than HOLE m between two runs in line."""
    out, A = [], np.array([l[0] for l in lines])
    tree = cKDTree(A[:, :2])
    R = np.array([o[1:3] for o in opened] or np.zeros((0, 2)), float)
    for a in lines:
        u = a[-1, :2] - a[-min(5, len(a)), :2]
        for j in tree.query_ball_point(a[-1, :2], HOLE):
            d = A[j] - a[-1]
            ln = float(np.hypot(*d[:2]))
            if ln < 0.3 or d[:2] @ u < 0.5 * ln * np.hypot(*u) or abs(d[2]) > 0.2 * ln + 0.5:
                continue
            G = a[-1] + d * np.linspace(0, 1, max(int(ln / STEP), 2) + 1)[:, None]
            m = (a[-1] + A[j]) / 2
            k = np.argmin(np.hypot(*(R - m[:2]).T)) if len(R) else -1
            why = opened[k][0] if k >= 0 and np.hypot(*(R[k] - m[:2])) < HOLE else "old"
            out.append([round(ln, 1)] + [round(float(v), 1) for v in m]
                       + [round(float(W.drop(G[:, :2], outward(G), G[:, 2]).max()), 1), why])
    return sorted(out, key=lambda h: h[0])


def rails_fix_step(root, report=None):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    zi = bng.LevelFiles(root)
    if f"{lv}/{MARKER}" in zi.NameToInfo:
        print("rails_fix: already run on this level")
        return 0
    P, R, types = gm.read_modules(zi)
    m = np.array([t == gm.MODULE for t in types], bool)
    if not m.any():
        print("rails_fix: no guard rails")
        return 0
    P, R = P[m], R[m]
    W = World(zi, lv, np.concatenate([P[:, :2] + u * R[:, 0, :2] for u in (-1.2, 0, 1.2)]))
    runs, lines, log, opened = lay(W, P, R)
    if not lines or log["nothing under it"] > 0.1 * PITCH * len(P):
        raise RuntimeError("rails_fix: the roads of this level are not where they are read: "
                           "nothing changed")
    old = joint_steps(P, R, runs)
    files, Q, S, chain = collections.defaultdict(list), [], [], []
    for L in lines:
        it = pieces(L)
        chain.append(list(range(len(Q), len(Q) + len(it) - 2)))
        for t, p, M in it:
            files[t].append(dump({"ctxid": 1, "pos": [round(float(v), 3) for v in p],
                                  "rotationMatrix": [round(float(v), 6) for v in M], "scale": 1, "type": t}))
            if t == gm.MODULE:
                Q.append(p)
                S.append(M.reshape(3, 3))
    Q, S = np.array(Q), np.array(S)
    new = joint_steps(Q, S, chain)
    rep = {"pieces": [len(P), len(Q)], "runs": [len(runs), len(lines)], "joints": [len(old), len(new)],
           "steps_over_5cm": [int((np.abs(o[:, 0]) > 0.05).sum()) for o in (old, new)],
           "step_max_cm": [round(float(np.abs(o[:, 0]).max()) * 100, 1) for o in (old, new)],
           "metres": {k: round(float(v), 1) for k, v in sorted(log.items())}, "opened": opened,
           "holes": holes(W, lines, opened)}
    others, rep["moved"], rep["lights_moved"] = clear_props(zi, lv, W, Q, S)
    for t in (gm.MODULE, gm.END_START, gm.END_END):
        write(root, f"{lv}/forest/{t}.forest4.json", "\n".join(files[t]) + "\n")
    for name, text in others.items():
        write(root, name, text)
    write(root, f"{lv}/{MARKER}", "rails laid again by rails_fix.py\n")
    rep["seconds"] = round(time.time() - t0)
    print(f"rails_fix: {len(P)} -> {len(Q)} pieces in {len(lines)} runs; joints with a step over 5 cm "
          f"{rep['steps_over_5cm'][0]} -> {rep['steps_over_5cm'][1]}, largest {rep['step_max_cm'][0]:.0f} -> "
          f"{rep['step_max_cm'][1]:.0f} cm; {rep['metres']}; {len(rep['moved'])} "
          f"objects moved out of a rail; {rep['seconds']} s", flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return 0


def write(root, name, text):
    """A new file in its place (the old one may be a hard link shared with another copy of the level)."""
    path = os.path.join(root, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
