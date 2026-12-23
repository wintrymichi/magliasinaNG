"""v3.5: no vertical lip at the outer edge of the asphalt (a finishing step of build_level.py, FINISH, on the built
level; alone: python build_level.py --finish road_lips). Issue #15, michi 2026-12-21: "sulle curve della Magliasina,
soprattutto il primo tornante, buca sempre quando vado un attimo in drift".

Every road surface hangs a vertical skirt under its outline (road_mesh.skirt_bands: 0.5 m of "kerb" in the road's
own material, deeper "mp_road_wall" under a bridge or a step), and the terrain carve leaves the ground beside the road
lower than its edge. Where the ground is lower, the edge of the asphalt is a sharp vertical lip with collision. On the
Cantonale Magliaso - Pura it is 4-13 cm at the inside of the first hairpin (where a car cuts the apex), 6-18 cm at the
outside of its exit (where the rear swings out in a drift) and 20-44 cm along the cut before it (a slot between the
asphalt and the retaining wall), measured on the nightly of 2026-12-21. A wheel that slides off the asphalt sideways
and back hits that lip edge-on: in BeamNG a sharp impact breaks a tyre beam and the tyre deflates
(vehicle/beamstate.lua, beamBroken -> deflateTire). Vanilla roads have no such lip (decals on the terrain, MeshRoads
with sloped sides). paved_edges raises the ground beside most edges, but not within 2 m of walls, guard rails, fences
and buildings: the hairpins are all guard rails and walls.

Here the upper band of the skirt becomes a slope: every column of skirt corners under an outer edge corner of a
carriageway (no paved face just beyond it) where the ground beyond is LIP_MIN..LIP_MAX lower than the edge moves out,
its upper bottom corners to where a slope of TAN from the edge meets the ground, a wall or a neighbouring surface at
most RUN_MAX away, BURY under it. The deeper corners of the column (the wall band) move out with it and keep their
height. Only positions, normals and tangents of skirt corners change, no triangle is added; the top faces of the road,
its paint and everything on it stay as they are. Seams between two paved pieces are road_seams' business, the pavement
kerbs (roads/sidewalks) and the traffic islands are real kerbs and stay.

A column keeps its vertical skirt, exactly as before, where a slope would show or stand in something:
- yards (mp_hard_*) and footpaths (mp_path_*), and the corners a carriageway shares with them: their long straight
  edges over uneven ground became asphalt ramps of up to 1.6 m (first version, seen from the hairpin of Pura);
- the ground is not reached within RUN_MAX (an embankment, a ditch, a cliff: the foot would hang in the air), or the
  slope would stand over a lower carriageway, yard or pavement;
- the slope of a corner folds over itself (inside of a tight corner), a sample of a face lies over another paved
  surface, or the foot (or the line between two feet) hangs over the ground and LOWER m deeper is not enough. These
  are found on the finished triangles and taken back until none is left.
A column at the cut between two road tiles is in both: it gets one slope for both (class Shared), or a crack opens.
The walls between two pieces of road (back to back, or at a cut) are hidden under the surface: they may fold and hang.

Works on .dae and, for a released level, on compiled .cdae shapes: there the finest detail changes (the one a wheel
touches: collisionType "Visible Mesh Final"); the far detail, drawn from about 700 m (size 1000 * radius / distance
under its 'detail367'), keeps its vertical skirt: a slope is 0.1-1 m wide, 1.3 px per metre there at 1080 lines.

Order: after everything that moves road edges, terrain or walls (road_seams, paved_edges, wall_feet), before the steps
that make collision or far meshes from the drawn roads (perf_collision, perf_models).

NOT idempotent: on its own output a second run would slope more columns (the twisted kerb quads beside a moved column
change the mean normal of the next one). The step writes MARKER (json, not .json so the game never reads it) and does
nothing on a level that has it; a level where nothing was sloped gets no marker. The road and wall faces are held in
float32 and searched tile by tile, to keep the memory small."""
import itertools, json, os, re, time
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import bng
import cdae
import optimize_level
import tilepool
from config import LEVEL_NAME
from road_seams import Faces

LIP_MIN = 0.02        # m: a smaller drop is no lip
LIP_MAX = 0.45        # m: a larger one is a bridge, a road on a wall, a step between two levels: left
TAN = 0.45            # slope of the new side (24 degrees, about a mountable kerb ramp)
RUN_MAX = 1.0         # m: the side reaches at most this far out, or stays vertical
BURY = 0.03           # m: the foot of the slope goes this far under the ground
PROBE = 0.12          # m beyond the edge where the ground (and a paved face beyond: a seam) is looked for
STEP = 0.05           # m between the tries along the run
WALL_UP = 3.0         # m: a wall whose cap is up to this over the slope ends it (the slope runs into the wall)
OVER = 1.0            # m under the slope: a paved face there is one the slope would stand over
GAP = 0.01            # m: a foot this far over the ground is a gap: it goes down
LOWER = 0.15          # m: by at most this, else the column stays vertical
TOP = 0.02            # m: corners of a column nearer in height are one place (the build leaves them 1-2 mm apart)
WELD = 0.002          # m: corners this near in plan are one column
CLOSE = 0.06          # m: corners this near slope the same way
JOINT = 0.15          # of the skirt's weight: less than this left of the opposite normals of a column is a joint
ROAD = re.compile(r"mp_road_(?!wall)")          # the carriageways
BAND = "mp_road_wall"                          # the deeper band under the skirt
OTHER_PAVED = ("roads/sidewalks", "roads/islands", "roads/roundabouts")
WALLS = ("walls",)
MARKER = "art/shapes/roads/road_lips.txt"


def _items(zi, name):
    return [json.loads(l) for l in zi.read(name).decode("utf-8").splitlines() if l.strip()] \
        if name in zi.NameToInfo else []


def _shapes(zi, lv, group):
    """[(shape name, position)] of the pipeline shapes of a group and its subgroups (no rotation)."""
    out = []
    pref = f"{lv}/main/MissionGroup/{group}/"
    for name in zi.namelist():
        if not (name.startswith(pref) and name.endswith("items.level.json")):
            continue
        for o in _items(zi, name):
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith((".dae", ".cdae")):
                continue
            if o.get("rotationMatrix", [1, 0, 0, 0, 1, 0, 0, 0, 1]) != [1, 0, 0, 0, 1, 0, 0, 0, 1]:
                continue
            if o.get("scale", [1, 1, 1]) not in ([1, 1, 1], 1, [1.0, 1.0, 1.0]):
                continue
            out.append((sn, np.asarray(o.get("position", [0, 0, 0]), np.float64)))
    return out


def _load(zi, sn):
    """The text of a DAE or a decoded .cdae; None when it has no triangles. One at a time: all the road shapes of the
    level decoded together ran out of memory on a 15 GB machine."""
    if sn.endswith(".cdae"):
        d = cdae.decode(zi.read(sn))
        return d if cdae.finest_meshes(d) else None
    text = zi.read(sn).decode("utf-8")
    return text if "<triangles" in text else None


def _top_faces(zi, shapes):
    def read(shape):
        d = _load(zi, shape[0])
        T = _tris(d, shape[1])[0] if d is not None else ()
        return T[_nz(T)[:, 2] > 0.5].astype(np.float32) if len(T) else None
    out = tilepool.pmap(read, shapes, tilepool.level_workers(zi), chunksize=4, label="road lips, faces")
    return np.concatenate([np.zeros((0, 3, 3), np.float32)] + [T for T in out if T is not None])


class Near:
    """The faces of a big soup (float32) round one tile, as a Faces of their own."""

    def __init__(self, T):
        T = np.asarray(T, np.float32)
        x = T[:, :, 0].min(1)
        o = np.argsort(x)
        self.T, self.x = T[o], x[o]
        self.x1, self.y0, self.y1 = self.T[:, :, 0].max(1), self.T[:, :, 1].min(1), self.T[:, :, 1].max(1)
        self.w = float((T[:, :, 0].max(1) - x).max()) if len(T) else 0.0

    def at(self, lo, hi):
        s = slice(*np.searchsorted(self.x, [lo[0] - self.w, hi[0]]))
        t = self.T[s][(self.x1[s] >= lo[0]) & (self.y1[s] >= lo[1]) & (self.y0[s] <= hi[1])]
        return Faces(t) if len(t) else None


def _found(faces, x, y, z, lo, hi):
    """(n,) is there a face lo..hi m from the height z."""
    return faces.face(x, y, z, lo, hi)[0] >= 0 if faces is not None else np.zeros(len(x), bool)


def _parse(d):
    """V, N and [(material, corner indices (k, 3))] of the first geometry of a DAE text or of the finest detail of a
    decoded .cdae (its objects joined; the engine stores the triangles with the opposite winding)."""
    if isinstance(d, str):
        # optimize_level.parse without the uvs and the colours, half of its time
        V, N = (optimize_level._arr(d, a).reshape(-1, 3) for a in ("g-pa", "g-na"))
        parts = []
        for m in re.finditer(r'<triangles material="([^"]*)-mat" count="\d+">(.*?)<p>([^<]*)</p></triangles>',
                             d[:d.find("</geometry>")], re.S):
            idx = np.fromstring(m.group(3), np.int64, sep=" ")
            parts.append((m.group(1), idx[::m.group(2).count("<input")].reshape(-1, 3)))
        return V, N, parts
    V, N, parts, n = [], [], [], 0
    for m in cdae.finest_meshes(d):
        a = cdae.mesh_arrays(m)
        for s, c, f in a["primitives"]:
            if not f & cdae.PRIM_NO_MATERIAL:
                parts.append((d["materials"][f & cdae.PRIM_MATERIAL_MASK]["name"],
                              a["indices"][s:s + c].astype(np.int64).reshape(-1, 3)[:, ::-1] + n))
        V.append(a["verts"])
        N.append(a["norms"])
        n += len(a["verts"])
    return np.concatenate(V).astype(np.float64), np.concatenate(N).astype(np.float64), parts


def _rewrite(d, V, N, moved):
    """The shape's bytes with new corner positions and normals (the bounds and the tangents of the moved corners
    follow in a .cdae)."""
    if isinstance(d, str):
        new = _replace_array(d, "g-pa", V)
        return (_replace_array(new, "g-na", N) if len(N) == len(V) else new).encode("utf-8")
    n = 0
    for m in cdae.finest_meshes(d):
        k = m["verts"][0]
        v, nn, mv = V[n:n + k].astype("<f4"), N[n:n + k].astype("<f4"), moved[n:n + k]
        n += k
        if not mv.any():
            continue
        a = cdae.mesh_arrays(m)
        if len(a["tangents"]) == k:
            tg = a["tangents"].copy()
            tg[mv] = cdae.tangents(v, a["tverts"], nn, a["indices"])[mv]
            m["tangents"] = (k, 16, tg.astype("<f4").tobytes())
        m["verts"], m["norms"] = (k, 12, v.tobytes()), (k, 12, nn.tobytes())
        lo, hi = v.min(0), v.max(0)
        c = (lo + hi) * np.float32(0.5)
        m["bounds"], m["center"] = [float(x) for x in lo] + [float(x) for x in hi], [float(x) for x in c]
        m["radius"] = float(np.sqrt(((v - c) ** 2).sum(1).max()))
    b = np.array([m["bounds"] for m in d["meshes"] if m["type"] == 0], np.float32)
    lo, hi = b[:, :3].min(0), b[:, 3:].max(0)
    d["bounds"], d["center"] = [float(x) for x in lo] + [float(x) for x in hi], [float(x) for x in (lo + hi) / 2]
    d["radius"] = d["tubeRadius"] = float(np.linalg.norm((hi - lo) / 2))
    return cdae.encode_raw(d)


def _tris(text, pos, code=None):
    """World triangles (k, 3, 3), their corner indices (k, 3), their materials (k,) (or code(material)), V and N of the
    first geometry."""
    V, N, parts = _parse(text)
    I = np.concatenate([vi for _, vi in parts] + [np.zeros((0, 3), np.int64)])
    M = np.repeat(np.array([m if code is None else code(m) for m, _ in parts], object if code is None else int),
                  np.array([len(vi) for _, vi in parts], int))
    return (V + pos)[I], I, M, V, N


def _kind(mat):
    """0 for a carriageway, 1 for the wall band, 2 for the rest."""
    return 0 if ROAD.match(mat) else 1 if mat == BAND else 2


def _nz(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    return n / ln[:, None]


class Ground:
    """Terrain height (bilinear on the squares) and the wall caps."""

    def __init__(self, zi, lv):
        blk = next(o for o in _items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
                   if o.get("class") == "TerrainBlock")
        self.x0, self.y0, self.z0 = map(float, blk["position"])
        self.maxh, self.sq = float(blk["maxHeight"]), float(blk.get("squareSize", 1))
        data = zi.read(f"{lv}/theTerrain.ter")
        self.n = n = int(np.frombuffer(data[1:5], "<u4")[0])
        self.q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
        self.walls = None          # Faces of the wall caps round the tile (plan)

    def terrain(self, x, y):
        c = (np.asarray(x) - self.x0) / self.sq
        r = (np.asarray(y) - self.y0) / self.sq
        c0 = np.clip(np.floor(c).astype(np.int64), 0, self.n - 2)
        r0 = np.clip(np.floor(r).astype(np.int64), 0, self.n - 2)
        fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
        q = self.q
        h = (q[r0, c0] * (1 - fc) * (1 - fr) + q[r0, c0 + 1] * fc * (1 - fr) + q[r0 + 1, c0] * (1 - fc) * fr
             + q[r0 + 1, c0 + 1] * fc * fr)
        return self.z0 + h / 65535.0 * self.maxh

    def at(self, x, y, ztop):
        """The ground under each point: the terrain, or a wall cap higher than it and not over ztop + 2 cm."""
        g = self.terrain(x, y)
        if self.walls is not None:
            j, _ = self.walls.face(x, y, ztop, -LIP_MAX - 1.0, 0.02)
            k = j >= 0
            if k.any():
                F = self.walls
                zc = F.a[j[k]] + F.b[j[k]] * np.asarray(x)[k] + F.c[j[k]] * np.asarray(y)[k]
                g[k] = np.maximum(g[k], zc)
        return g


def _columns(V, I, kind, nz, T):
    """The skirt columns of a shape (kind: _kind of every face). For every corner of a vertical face of a carriageway or of the wall band: its
    column id; per column the top corner's height, the sum of the horizontal normals of its kerb faces and of their
    weights (the angle at the corner, so neither the diagonal nor the width of a quad counts), whether it may move
    (it has a kerb face and no vertical face of another surface). None without any."""
    vert = np.abs(nz[:, 2]) < 0.2
    if not (vert & (kind == 0)).any():
        return None
    on = np.zeros(len(V), bool)
    on[I[vert]] = True
    vi = np.flatnonzero(on)
    x, y = np.round(V[vi, :2] / WELD).astype(np.int64).T
    _, col = np.unique((x - x.min()) * (np.ptp(y) + 1) + y - y.min(), return_inverse=True)      # by x, then y
    ncol = col.max() + 1
    ztop = np.full(ncol, -np.inf)
    np.maximum.at(ztop, col, V[vi, 2])
    pos_of = np.full(len(V), -1, np.int64)
    pos_of[vi] = col
    kerb = vert & (kind == 0)
    nsum, t, w = np.zeros((ncol, 3)), T[kerb], np.c_[nz[kerb, :2], np.ones(kerb.sum())]
    for c in range(3):
        a, b = t[:, (c + 1) % 3] - t[:, c], t[:, (c + 2) % 3] - t[:, c]
        angle = np.arctan2(np.linalg.norm(np.cross(a, b), axis=1), (a * b).sum(1))
        np.add.at(nsum, pos_of[I[kerb, c]], w * angle[:, None])
    ok = np.zeros(ncol, bool)
    ok[pos_of[I[kerb]].ravel()] = True
    ok[pos_of[I[vert & (kind == 2)]].ravel()] = False
    # a corner of a face that is not vertical (a top face lower down) never moves
    other = pos_of[I[~vert].ravel()]
    other, w = other[other >= 0], I[~vert].ravel()[other >= 0]
    ok[other[V[w, 2] < ztop[other] - TOP]] = False
    return vi, col, ztop, nsum, ok


def _normals(V, V2, F, old):
    """Per-corner normals of the triangles F (k, 3) over the new corners V2, on the side of the face the old ones were
    on over V."""
    was, t = V[F], V2[F]
    n0 = np.cross(was[:, 1] - was[:, 0], was[:, 2] - was[:, 0])
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    acc = np.zeros((len(V), 3))
    for c in range(3):
        np.add.at(acc, F[:, c], n * np.where((n0 * old[F[:, c]]).sum(1) < 0, -1.0, 1.0)[:, None])
    ln = np.linalg.norm(acc, axis=1)
    ok = ln > 1e-12
    out = old.copy()
    out[ok] = acc[ok] / ln[ok, None]
    return out


def _fmt(A):
    return bng.fmt(A, 4)


def _replace_array(text, aid, A):
    m = re.search(r'(<float_array id="%s" count=")\d+(">)([^<]*)(</float_array>)' % re.escape(aid), text)
    return text[:m.start()] + f'<float_array id="{aid}" count="{A.size}">{_fmt(A)}</float_array>' + text[m.end():]


_W = np.array([[4, 1, 1], [1, 4, 1], [1, 1, 4], [1, 1, 1], [0, 1, 1], [1, 0, 1], [1, 1, 0]], np.float64)
_W /= _W.sum(1, keepdims=True)


def _runs(p, d, zt, ground, paved):
    """How far out (m) the slope of every edge corner p (n, 2) along d meets the ground, a wall or a neighbouring
    surface; nan where it does not within RUN_MAX or would stand over a lower surface."""
    run, open_ = np.full(len(p), np.nan), np.ones(len(p), bool)
    for r in np.arange(STEP, RUN_MAX + 1e-9, STEP):
        k = np.flatnonzero(open_)
        if not len(k):
            break
        x, y = (p[k] + d[k] * r).T
        line = zt[k] - r * TAN
        hit = (ground.at(x, y, zt[k]) >= line) | _found(ground.walls, x, y, line, 0.0, WALL_UP)
        over = np.zeros(len(k), bool)
        if r > PROBE:
            hit |= _found(paved, x, y, line, 0.0, LIP_MAX)
            over = ~hit & _found(paved, x, y, line, -OVER, 0.0)
        run[k[hit]] = r
        open_[k[hit | over]] = False
    return run


def _bad(V, V2, I, kerb, hidden, root, moved, pos, ground, paved):
    """What came out wrong of the kerb faces with a moved corner (see the module doc): (the moved corners of folded
    faces and of those over a lower surface, m every corner has to go down for its foot to be in the ground).
    kerb: the faces to look at; hidden: those that may fold and hang between their feet; root: the corners at
    the top of their column."""
    kerb = kerb & moved[I].any(1)
    F, seen = I[kerb], ~hidden[kerb]
    down = np.zeros(len(V))
    if not len(F):
        return np.zeros(len(V), bool), down
    n0, W = _nz(V[F]), V2[F] + pos
    n = _nz(W)
    bad = (n[:, 2] < -0.02) | ((n[:, 2] < 0.3) & ((n * n0).sum(1) < -0.02))        # folded, or turned round
    bad &= seen
    for w in _W:                                                                    # samples of every face
        q = np.einsum("k,mkj->mj", w, W)
        bad |= _found(paved, *q.T, -OVER, -0.01)
    for c in ([0], [1], [2], [0, 1], [1, 2], [2, 0]):                               # the feet and between two of them
        i = np.flatnonzero((seen | (len(c) == 1)) & ~root[F[:, c]].any(1) & moved[F[:, c]].any(1))
        x, y, z = W[i][:, c].mean(1).T
        up = z - ground.terrain(x, y)
        hang = (up > GAP) & ~_found(ground.walls, x, y, z, -GAP, WALL_UP) \
            & ~_found(paved, x, y, z, 0.0, LIP_MAX + BURY)
        for k in c:
            np.maximum.at(down, F[i[hang], k], up[hang] + GAP / 2)
    out = np.zeros(len(V), bool)
    out[F[bad].ravel()] = True
    return out & moved, np.where(moved, down, 0.0)


def _surface(text, pos):
    """The triangles, columns and corner tables of one shape, None without a skirt."""
    T, I, kind, V, N = _tris(text, pos, _kind)
    if not len(T):
        return None
    nz = _nz(T)
    cols = _columns(V, I, kind, nz, T)
    return None if cols is None else (T, I, kind, V, N, nz) + cols


class Shared:
    """The skirt columns of all shapes by place. The level's roads are cut into tiles: at a cut both tiles have the
    edge's column, each with the end face of its own piece in it, which turns its mean normal along the road, one tile
    forwards and the other backwards. Decided tile by tile, the two slopes of an edge parted there (a crack of up to
    1.2 m at 2,500 columns). So the columns at one place get one direction, one height, one run and one fate."""

    def __init__(self, tiles):
        """tiles: per shape (xy, ztop, nsum, may) of its columns, in the world."""
        self.start = np.cumsum([0] + [len(t[0]) for t in tiles])
        self.xy, self.ztop, self.nsum, self.may = (np.concatenate([t[k] for t in tiles]) for k in range(4))
        n = len(self.xy)
        pairs = cKDTree(self.xy).query_pairs(WELD * 1.5, output_type="ndarray") if n else np.zeros((0, 2), int)
        _, g = connected_components(coo_matrix((np.ones(len(pairs), bool), (pairs[:, 0], pairs[:, 1])), (n, n)), False)
        _, first, self.g = np.unique(g, return_index=True, return_inverse=True)
        self.g = self.g.ravel()
        m = len(first)
        top, low, may = np.full(m, -np.inf), np.full(m, np.inf), np.ones(m, bool)
        np.maximum.at(top, self.g, self.ztop)
        np.minimum.at(low, self.g, self.ztop)
        np.logical_and.at(may, self.g, self.may)
        total = np.zeros((m, 3))
        np.add.at(total, self.g, self.nsum)
        self.xy = self.at = self.xy[first]
        # a joint between two pieces has a skirt on both sides: they cancel out, what is left points anywhere
        ln = np.linalg.norm(total[:, :2], axis=1)
        may &= (top - low < TOP) & (ln > JOINT * total[:, 2]) & (ln > 1e-9)
        self.d = self._directions(total[:, :2] / np.maximum(ln, 1e-12)[:, None], total[:, :2], may)[self.g]
        self.xy, self.ztop, self.may = self.xy[self.g], top[self.g], may[self.g]
        self.shut, self.lower = np.zeros(m, bool), np.zeros(m)          # taken back; put down by (m)
        # the shapes that share a place with another one
        of = np.repeat(np.arange(len(tiles)), np.diff(self.start))
        o = np.argsort(self.g, kind="stable")
        self.members, self.first = of[o], np.searchsorted(self.g[o], np.arange(m + 1))
        a, b = np.full(m, len(tiles)), np.full(m, -1)
        np.minimum.at(a, self.g, of)
        np.maximum.at(b, self.g, of)
        self.cut = a != b
        g, t = np.divmod(np.unique(self.g * len(tiles) + of), max(len(tiles), 1))
        self.touching, k = set(), 1             # the pairs of these shapes
        while k < len(g) and (g[k:] == g[:-k]).any():
            on = g[k:] == g[:-k]
            self.touching.update(zip(t[:-k][on].tolist(), t[k:][on].tolist()))
            k += 1

    def _directions(self, d, nsum, may):
        """Corners a few centimetres apart that look about the same way get one direction: their slopes would cross."""
        k = np.flatnonzero(may)
        if len(k) < 2:
            return d
        p = cKDTree(self.xy[k]).query_pairs(CLOSE, output_type="ndarray")
        p = p[(d[k[p[:, 0]]] * d[k[p[:, 1]]]).sum(1) > 0.5]
        _, c = connected_components(coo_matrix((np.ones(len(p), bool), (p[:, 0], p[:, 1])), (len(k), len(k))), False)
        t = np.zeros((c.max() + 1, 2))
        np.add.at(t, c, nsum[k])
        d = d.copy()
        d[k] = (t / np.maximum(np.linalg.norm(t, axis=1), 1e-12)[:, None])[c]
        return d

    def cols(self, i):
        return slice(self.start[i], self.start[i + 1])

    def rounds(self, shapes):
        """The shapes (in their order) in rounds of ones that share no place: each comes after all those before it
        in the order that it shares a place with, so a round can be settled in parallel as one after the other."""
        here, by = set(shapes), {}
        for a, b in self.touching:
            if a in here and b in here:
                by.setdefault(b, []).append(a)
        at, out = {}, []
        for i in shapes:
            at[i] = 1 + max((at[k] for k in by.get(i, ())), default=-1)
            if at[i] == len(out):
                out.append([])
            out[at[i]].append(i)
        return out

    def shapes_at(self, groups):
        return {int(t) for g in groups for t in self.members[self.first[g]:self.first[g + 1]]}


def _candidates(i, sh, near, ground, stats):
    """(direction, run) of the columns of shape i: nan where the column has no lip to slope."""
    c = sh.cols(i)
    cxy, zt, d, cand = sh.xy[c], sh.ztop[c], sh.d[c].copy(), sh.may[c]
    crun = np.full(len(zt), np.nan)
    # outward: no paved face beyond, the own surface behind
    ahead = _found(near, *(cxy + d * PROBE).T, zt, -0.3, 0.3)
    behind = _found(near, *(cxy - d * PROBE).T, zt, -0.05, 0.05)
    flip = ahead & ~behind
    d[flip] *= -1
    ahead, behind = np.where(flip, behind, ahead), np.where(flip, ahead, behind)
    outer = cand & ~ahead & behind
    stats["columns"] += int(cand.sum())
    stats["outer_columns"] += int(outer.sum())
    oc = np.flatnonzero(outer)
    if len(oc):
        lip = zt[oc] - ground.at(*(cxy[oc] + d[oc] * PROBE).T, zt[oc])
        stats["lip_cm_hist"] += np.histogram(lip * 100, bins=LIP_BINS)[0]
        oc = oc[(lip > LIP_MIN) & (lip <= LIP_MAX)]
        run = _runs(cxy[oc], d[oc], zt[oc], ground, near)
        ok = np.isfinite(run)
        stats["left_no_ground_or_over_road"] += int((~ok).sum())
        crun[oc[ok]] = run[ok] + BURY / TAN
    return d, crun


def _moved(surf, pos, d, ztop, crun, lower):
    """(new corners, the moved ones, the corners at the top of their column, column of every corner)."""
    V, vi, col, own = surf[3], surf[6], surf[7], surf[8]
    # the corners under the top of their column: the upper ones (the kerb band's) go to the foot of the slope, the
    # deeper ones only outwards
    low = V[vi, 2] < own[col] - TOP
    second = np.full(len(own), -np.inf)
    np.maximum.at(second, col[low], V[vi[low], 2])
    deepest = np.full(len(own), np.inf)
    np.minimum.at(deepest, col, V[vi, 2])
    root = np.zeros(len(V), bool)
    root[vi[~low]] = True
    colof = np.zeros(len(V), np.int64)
    colof[vi] = col
    mv = low & np.isfinite(crun[col])
    vm, cm = vi[mv], col[mv]
    V2 = V.copy()
    V2[vm, :2] += d[cm] * crun[cm, None]
    foot = ztop[cm] - pos[2] - crun[cm] * TAN - lower[cm]
    foot = np.where((deepest < second - TOP)[cm], np.maximum(foot, deepest[cm] + 0.02), foot)
    V2[vm, 2] = np.where(V[vm, 2] >= second[cm] - TOP, foot, V[vm, 2])
    moved = np.zeros(len(V), bool)
    moved[vm] = True
    return V2.astype(np.float32).astype(np.float64), moved, root, colof


def _joints(I, colof, g, sh, nz):
    """The faces nobody sees: an end face at a tile cut (all its columns are the next tile's too), and a face with
    another one back to back (same two columns, the other way round), the joint of two pieces of road."""
    c = colof[I]
    out = (c >= 0).all(1) & (np.abs(nz[:, 2]) < 0.2)
    k = np.flatnonzero(out)
    q = g[c[k]]
    out[k] = sh.cut[q].all(1)
    a, b = q.min(1), q.max(1)
    two = a != b
    k, q, a, b = k[two], q[two], a[two], b[two]
    if len(k):
        way = sh.at[b] - sh.at[a]
        side = way[:, 0] * nz[k, 1] - way[:, 1] * nz[k, 0] > 0
        _, e = np.unique(a * len(sh.at) + b, return_inverse=True)
        n = np.zeros((e.max() + 1, 2), bool)
        n[e.ravel(), side.astype(int)] = True
        out[k] |= n[e.ravel()].all(1)
    return out


def _settle(i, surf, pos, sh, d, crun, near, ground):
    """Takes back or puts down the columns of shape i that came out wrong, until none is left; the shapes that have
    to be looked at again because they share one of them."""
    I, kind, V, nz = surf[1], surf[2], surf[3], surf[5]
    kerb = (np.abs(nz[:, 2]) < 0.2) & (kind == 0)
    colof = np.full(len(V), -1)
    colof[surf[6]] = surf[7]
    hidden = _joints(I, colof, sh.g[sh.cols(i)], sh, nz)
    at, g = np.unique(sh.g[sh.cols(i)], return_inverse=True)            # the places of this shape: nothing else changes
    shut, lower = sh.shut[at], sh.lower[at]
    look, again = np.ones(len(I), bool), set()
    while True:                 # ends: every round takes columns back or puts them down, at most LOWER
        crun[shut[g]] = np.nan
        V2, moved, root, colof = _moved(surf, pos, d, sh.ztop[sh.cols(i)], crun, lower[g])
        if not moved.any():
            break
        bad, down = _bad(V, V2, I, kerb & look, hidden, root, moved, pos, ground, near)
        if not bad.any() and not down.any():
            break
        put = np.zeros(len(at))
        np.maximum.at(put, g[colof[moved]], down[moved])
        lower += put
        back = lower > LOWER
        back[g[colof[bad]]] = True
        back &= ~shut
        shut |= back
        hit = back | (put > 0)
        look = hit[g][colof][I].any(1)
        again |= sh.shapes_at(at[hit & sh.cut[at]]) - {i}
    sh.shut[at], sh.lower[at] = shut, lower
    return again


def plan(shapes, load, paved, walls, ground, stats, n=1):
    """(shape name, new bytes) of every shape that has a lip, turned into a slope; shapes: [(name, position)], load:
    name -> contents (read again in every pass: decoded together they do not fit in the memory); paved, walls: Near;
    n: worker processes. The functions below may run in one: what they change comes back as their result."""
    def read(shape):
        """(the shape's columns for Shared, its box in plan), None without a skirt."""
        d = load(shape[0])
        surf = _surface(d, shape[1]) if d is not None else None
        if surf is None:
            return None
        pos, T, V, (vi, col, ztop, nsum, may) = shape[1], surf[0], surf[3], surf[6:]
        xy = np.zeros((len(ztop), 2))
        xy[col] = V[vi, :2] + pos[:2]
        return (xy, ztop + pos[2], nsum, may), (T[:, :, :2].min((0, 1)) - 2, T[:, :, :2].max((0, 1)) + 2)
    done = [(s, r) for s, r in zip(shapes, tilepool.pmap(read, shapes, n, chunksize=2, label="road lips, columns")) if r]
    if not done:
        return
    todo, box = [s for s, _ in done], [r[1] for _, r in done]
    sh = Shared([r[0] for _, r in done])
    del done
    state = {}

    def settle(i):
        """(state[i], its counts, the shapes to look at again, the fate of the shape's places)."""
        near, ground.walls = paved.at(*box[i]), walls.at(*box[i])
        part = {k: 0 for k in ("columns", "outer_columns", "lip_cm_hist", "left_no_ground_or_over_road")}
        d, crun = state[i] if i in state else _candidates(i, sh, near, ground, part)
        again = set()
        if np.isfinite(crun).any():
            again = _settle(i, _surface(load(todo[i][0]), todo[i][1]), todo[i][1], sh, d, crun, near, ground)
        g = np.unique(sh.g[sh.cols(i)])
        return (d, crun), part, again, sh.shut[g], sh.lower[g]
    queue, first = list(range(len(todo))), True
    while queue:                # ends: every shape comes back only for a column taken back or put down
        back = {}
        for these in sh.rounds(queue):
            for i, (st, part, back[i], shut, lower) in zip(these, tilepool.pmap(settle, these, n, label="road lips")):
                g = np.unique(sh.g[sh.cols(i)])
                state[i], sh.shut[g], sh.lower[g] = st, shut, lower
                for k, v in part.items():
                    stats[k] += v
        again = set()
        for i in queue:
            again.discard(i)
            again |= {k for k in back[i] if not first or k < i}
        queue, first = sorted(again), False

    def slope(i):
        """The counts and the new bytes of a shape (None: nothing moves)."""
        (sn, pos), (d, crun) = todo[i], state[i]
        g = sh.g[sh.cols(i)]
        part = {"taken_back": int(sh.shut[g].sum())}
        crun[sh.shut[g]] = np.nan
        done = np.isfinite(crun)
        if not done.any():
            return part, None
        text = load(sn)
        surf = _surface(text, pos)
        I, V, N, nz = surf[1], surf[3], surf[4], surf[5]
        V2, moved, _, _ = _moved(surf, pos, d, sh.ztop[sh.cols(i)], crun, sh.lower[g])
        part.update(sloped_columns=int(done.sum()), run_m_max=round(float(crun[done].max()), 2),
                    corners_moved=int(moved.sum()), shapes=1)
        # normals of the faces touching a moved corner (one normal per corner; a corner of any other face keeps its own)
        N2, redo = N.copy(), moved.copy()
        if len(N) == len(V):
            touch = moved[I].any(1)
            keep = np.zeros(len(V), bool)
            keep[I[~touch & (np.abs(nz[:, 2]) >= 0.2)].ravel()] = True
            redo[I[touch].ravel()] = True
            redo &= ~keep
            N2[redo] = _normals(V, V2, I[touch], N)[redo]
        return part, _rewrite(text, V2, N2, redo)
    for (sn, _), (part, data) in zip(todo, tilepool.pmap(slope, range(len(todo)), n, chunksize=2,
                                                         label="road lips, slopes")):
        tilepool.merge_report(stats, part)
        if data is not None:
            yield sn, data


LIP_BINS = [-1e9, 2, 5, 10, 20, 45, 80, 1e9]


def road_lips_step(root, report=None, workers=1):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    if f"{lv}/{MARKER}" in zi.NameToInfo:
        print("road lips: already run on this level (%s): nothing done" % MARKER, flush=True)
        return {"skipped": "already run"}
    roads = _shapes(zi, lv, "roads/surfaces")
    stats = {"shapes_read": len(roads), "columns": 0, "outer_columns": 0, "left_no_ground_or_over_road": 0,
             "taken_back": 0, "sloped_columns": 0, "corners_moved": 0, "shapes": 0,
             "run_m_max": 0.0, "lip_cm_hist": np.zeros(len(LIP_BINS) - 1, np.int64)}
    if not roads:
        print("road lips: no road shapes: nothing done", flush=True)
        return stats
    # every paved top face (a seam is not an outer edge)
    paved = Near(_top_faces(zi, roads + [x for g in OTHER_PAVED for x in _shapes(zi, lv, g)]))
    walls = Near(_top_faces(zi, [x for g in WALLS for x in _shapes(zi, lv, g)]))
    ground = Ground(zi, lv)
    print("road lips: %d road shapes, %d paved faces, %d wall caps (%.0f s)"
          % (len(roads), len(paved.T), len(walls.T), time.time() - t0), flush=True)
    out = plan(roads, lambda sn: _load(zi, sn), paved, walls, ground, stats, tilepool.level_workers(zi))
    first = next(out, None)
    if first is None:
        stats.pop("lip_cm_hist")
        print("road lips: no lip to slope: nothing written", stats, flush=True)
        return stats
    with zi.writer() as zo:
        done = set()
        for sn, data in itertools.chain([first], out):
            zo.writestr(sn, data)
            done.add(sn)
        h = stats.pop("lip_cm_hist")
        stats["outer_lips_cm"] = {f"{LIP_BINS[i]:g}..{LIP_BINS[i + 1]:g}": int(h[i]) for i in range(len(h))}
        zo.writestr(f"{lv}/{MARKER}", json.dumps(stats, indent=1))
        zo.kept.update(n for n in zi.NameToInfo if n not in done)
    stats["seconds"] = round(time.time() - t0)
    print("road lips:", stats, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return stats
