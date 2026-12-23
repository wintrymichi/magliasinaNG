"""v3.2 finish step verge_grass (michi 2026-12-12: "non mi piacciono le texture dell'erba vicino alla strada"): real
short grass on the road verges.

Since v2.4 the terrain vertices under and one ring round every paved mesh (the road carve, dilated by one square) are
the verge twins GrassVerge / GardenGrassVerge, which have no GroundCover, so no grass stands through the asphalt. The
car sees them as 1.5-4.5 m of bare terrain texture along every road. A GroundCover on the verge layers themselves put
tufts 0.5-1 m into the lane in the game (live test mngerba C, 2026-12-12): the verge vertices run under the road.

This step moves the verge vertices whose four squares are all clear of the paved meshes (their top faces rasterised
every RES m and grown by CLEAR m) to new twins GrassEdge / GardenGrassEdge (the terrain material of Grass/GardenGrass)
(never at a wall: walls.wall_fill keeps the grass off the wall tops) and gives those a GroundCover of short grass with a few small flowers (groundcover.EDGE_COVER). Whichever vertex the
game takes for a point (nearest or lower-left), a tuft can only stand where no paved face is within CLEAR m.
Idempotent: a second run finds no clear verge vertex left. Heights stay as they are.

v3 (2026-12-13, after the in-game test of v2, michi: "il materiale dell'erba è diverso", "un manto d'erba continuo"):
the clear verge vertices go back to Grass/GardenGrass themselves (the meadow's own GroundCover; the GrassEdge twins
with a short-grass cover of their own read as another material), the paved layers under the mesh edge next to a meadow
become verge twins (their blend showed as a pale gravel strip), and the tufts are made of the meadow cover's own
billboards (short grass, tall seeded grass, spring flowers; short lawn on GardenGrass) in three rows to 2.1 m.

michi 2026-12-13 after the in-game test: "voglio ancora più erba, deve fermarsi proprio da parte all'asfalto". A
GroundCover goes by terrain vertex (1.5 m), so it can never stop at the asphalt edge. tufts() lays grass tufts as forest
items (a small crossed-blade shape in the short grass texture, art/shapes/groundcover/edge_tuft_*.dae) in rows along
every outer edge of the paved top faces, the first row touching the edge, on meadow ground only, none whose footprint
reaches a paved face. Forest items are instanced and the shape drops out under TUFT_PX pixels (about 70 m).
"""
import json, os, re, time
import numpy as np
from scipy import ndimage as ndi
import bng
import groundcover
import tilepool
import walls as pw
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_SQUARE

SUB = 4                                   # raster samples per terrain square (0.375 m)
RES = TER_SQUARE / SUB
CLEAR = 0.4                               # m kept free of tufts round a paved face
STEP = 0.3                                # m between the points sampled on a paved face (CLEAR grows the gaps shut)
PAVED = re.compile(r"art/shapes/roads/(road_m3_|road_[-+]|sidewalks|roundabouts|islands)")
MEADOW = ("Grass", "GrassVerge", "GrassEdge", "GardenGrass", "GardenGrassVerge", "GardenGrassEdge")
# the tufts are made of the meadow GroundCover's own billboards (groundcover.SUMMER_COVERS) at its sizes, so the band
# at the edge reads as the same meadow (michi 2026-12-13: "il materiale dell'erba è diverso", "un manto continuo")
# name -> (seed, [(material, uv, n blades, height min, max, blade half width min, max)])
TUFTS = {
    "edge_tuft_a": (31, [("mp_gc_grass_short", "SHORT_TOP", 6, 0.22, 0.40, 0.09, 0.14),
                         ("mp_gc_grass_short", "SHORT_HALF_L", 2, 0.30, 0.50, 0.06, 0.09)]),
    "edge_tuft_b": (32, [("mp_gc_grass_short", "SHORT_BOTTOM", 5, 0.22, 0.40, 0.09, 0.14),
                         ("mp_gc_grass_short", "SHORT_HALF_R", 3, 0.30, 0.50, 0.06, 0.09)]),
    "edge_tuft_c": (33, [("mp_gc_grass_short", "SHORT_TOP", 6, 0.22, 0.40, 0.09, 0.14),
                         ("mp_gc_spring", "DAISY_A", 1, 0.40, 0.60, 0.10, 0.12)]),
    # one row further out: the tall seeded grass and the flowers of the meadow too
    "edge_tall_a": (41, [("mp_gc_grass_short", "SHORT_TOP", 5, 0.22, 0.40, 0.09, 0.14),
                         ("mp_gc_seeded_03", "FULL", 2, 0.60, 0.95, 0.14, 0.20)]),
    "edge_tall_b": (42, [("mp_gc_grass_short", "SHORT_BOTTOM", 5, 0.22, 0.40, 0.09, 0.14),
                         ("mp_gc_seeded_03", "FULL", 1, 0.60, 0.95, 0.14, 0.20),
                         ("mp_gc_spring", "BUTTER_A", 1, 0.35, 0.50, 0.08, 0.11)]),
    "edge_tall_c": (43, [("mp_gc_grass_short", "SHORT_HALF_R", 4, 0.30, 0.50, 0.06, 0.09),
                         ("mp_gc_seeded_03", "FULL", 2, 0.60, 0.95, 0.14, 0.20),
                         ("mp_gc_spring", "PURPLE_A", 1, 0.30, 0.50, 0.07, 0.10)]),
    # lawns (GardenGrass): the short lawn of grass_close
    "edge_lawn_a": (51, [("mp_gc_grass_short", "SHORT_TOP", 7, 0.10, 0.18, 0.08, 0.12)]),
    "edge_lawn_b": (52, [("mp_gc_grass_short", "SHORT_BOTTOM", 7, 0.10, 0.18, 0.08, 0.12)]),
}
ROW_KINDS = (("edge_tuft_a", "edge_tuft_b", "edge_tuft_c"), ("edge_tall_a", "edge_tall_b", "edge_tall_c", "edge_tuft_a"),
             ("edge_tall_a", "edge_tall_b", "edge_tall_c", "edge_tuft_b"))
LAWN_KINDS = ("edge_lawn_a", "edge_lawn_b")
TUFT_TYPES = tuple(TUFTS)
TUFT_R = 0.40                             # m, footprint radius of a tuft (a patch of blades) at scale 1
TUFT_STEP = 0.55                          # m between tufts along a row
TUFT_ROWS = (0.0, 0.7, 1.4)               # m from the edge to a tuft's footprint (row 0 touches it); the GroundCover
                                          # starts 1.5-3 m out (all four squares of a vertex clear). 7 rows of 0.22 m
                                          # tufts were 4.85 M items
TUFT_PX = 12                              # pixel size under which the shape is not drawn
# optimisation 3 (2026-12-14): the 1.91 M tufts of v3.1.2 cost 1.5-3 GB of working set in the game (forest items are
# counted one by one). CLUMP tufts one after the other in a row become ONE forest item: a shape of CLUMP tufts along the
# edge, tilted with the ground along it. Same blades, same places within a few cm, about a quarter of the items.
CLUMP = 4                                 # tufts in one item
CLUMP_VARIANTS = 8                        # shapes per kind group (each its own mix of kinds, sizes and turns)
CLUMP_SPAN = 2.6                          # m along the chain from a run's first tuft to its last (3 gaps of ~0.55 m)
CLUMP_BEND = 0.25                         # m: a run of tufts farther than this from its chord stays single tufts (the
                                          # rows' own jitter across the edge is up to ~0.24 m; the clump's tufts are then
                                          # tested against the paved faces as single tufts are)
CLUMP_DZ = 0.06                           # m: ground farther than this from the clump's tilted line: single tufts
CLUMP_SINK = 0.06                         # m: a clump's tufts stand this much deeper than a single tuft (uneven ground)
TUFT_SLOPE = 40.0                         # deg: steeper ground has no tufts (banks, the skin)
WALL_CLEAR = 0.15                         # m from a tuft's footprint to the nearest wall mesh. v3.1.2 left out every tuft in
                                          # a terrain square touched by a wall or next to one (3 m): in the villages the
                                          # survey's low garden walls and kerbs run along most road edges, and the
                                          # Cantonale through Magliaso had no grass at its edge (michi 2026-12-17)
MEADOW = ("Grass", "GrassVerge", "GrassEdge", "GardenGrass", "GardenGrassVerge", "GardenGrassEdge")
GARDEN = ("GardenGrass", "GardenGrassVerge", "GardenGrassEdge")
# v2 (2026-12-13): the clear verge vertices go back to the meadow layer itself (its own GroundCover, its own look); the
# twins GrassEdge/GardenGrassEdge of the first test (short grass of their own) read as another material
EDGE = {"GrassVerge": ("Grass", "Grass"), "GardenGrassVerge": ("GardenGrass", "GardenGrass"),
        "GrassEdge": ("Grass", "Grass"), "GardenGrassEdge": ("GardenGrass", "GardenGrass")}


def _tops_of(state, item):
    """One paved shape: its (k, 3, 3) world top faces (not the skirts) and, with m, the raster samples under them (flat
    indices)."""
    zi, m = state
    sn, pos = item
    # the full detail only: optimize_level.parse takes the parts of every geometry but the vertices of the
    # first, and lod's far levels made triangles of hundreds of metres out of them
    T = _triangles(zi.read(sn).decode("utf-8")) + pos
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[nz[:, 2] > 0.3 * np.linalg.norm(nz, axis=1)]
    if m is None or not len(T):
        return T, np.zeros(0, np.int64)
    t = T[:, :, :2]
    o = np.array([TER_X0, TER_Y0])
    (c0, r0), (c1, r1) = (np.clip(np.floor((v - o) / RES).astype(np.int64) + d, 0, m)
                          for v, d in ((t.min((0, 1)), -1), (t.max((0, 1)), 2)))
    R = np.zeros((r1 - r0, c1 - c0), bool)                       # the window of the raster under the shape
    e = np.stack([np.linalg.norm(t[:, a] - t[:, b], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
    k = np.maximum(np.ceil(e.max(1) / STEP).astype(np.int64), 1)
    k = 2 ** np.ceil(np.log2(k)).astype(np.int64)            # few batch sizes (one per unique k was slow)
    for kk in np.unique(k):
        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
        msk = i + j <= kk
        a, b = i[msk] / kk, j[msk] / kk
        sel = t[k == kk]
        per = max(1, 1_000_000 // len(a))
        for s0 in range(0, len(sel), per):
            tt = sel[s0:s0 + per]
            P = (tt[:, None, 0] * (1 - a - b)[None, :, None] + tt[:, None, 1] * a[None, :, None]
                 + tt[:, None, 2] * b[None, :, None]).reshape(-1, 2)
            c = np.floor((P[:, 0] - TER_X0) / RES).astype(np.int64)
            r = np.floor((P[:, 1] - TER_Y0) / RES).astype(np.int64)
            ok = (r >= 0) & (r < m) & (c >= 0) & (c < m)
            R[r[ok] - r0, c[ok] - c0] = True
    r, c = np.nonzero(R)
    return T, (r + r0) * m + c + c0


def _triangles(s):
    """(k, 3, 3) corners of the triangles of the geometry "g" of a pipeline DAE, all its materials."""
    b = s[s.index('<geometry id="g" '):]
    b = b[:b.index("</geometry>")]
    v = b.index(">", b.index('<float_array id="g-pa"')) + 1
    V = np.fromstring(b[v:b.index("<", v)], np.float64, sep=" ").reshape(-1, 3)
    out = [np.zeros((0, 3, 3))]
    for m in re.finditer(r"<triangles [^>]*>(.*?)<p>([^<]*)</p></triangles>", b, re.S):
        idx = np.fromstring(m.group(2), np.int64, sep=" ").reshape(-1, m.group(1).count("<input"))
        out.append(V[idx[:, 0]].reshape(-1, 3, 3))
    return np.concatenate(out)


def paved_tops(zi, lv, n=None):
    """(k, 3, 3) world top faces of every paved shape under roads/ (full detail only) and, for a terrain of n vertices,
    the (m, m) bool raster of the samples under them, m = (n - 1) * SUB."""
    m = None if n is None else (n - 1) * SUB
    R = None if n is None else np.zeros((m, m), bool)
    todo = []
    for f in zi.namelist():
        if f.startswith(f"{lv}/main/MissionGroup/roads/") and f.endswith("items.level.json"):
            for o in pw.read_items(zi, f):
                sn = o.get("shapeName", "").lstrip("/")
                if o.get("class") == "TSStatic" and PAVED.search(sn) and sn in zi.NameToInfo:
                    todo.append((sn, np.asarray(o.get("position", [0, 0, 0]), np.float64)))
    out = [np.zeros((0, 3, 3))]
    for T, i in tilepool.imap(_tops_of, todo, (zi, m), tilepool.level_workers(zi)):
        out.append(T)
        if m is not None:
            R.reshape(-1)[i] = True
    return np.concatenate(out), R


def tuft_blades(mb, name, o=(0.0, 0.0), yaw=0.0, scale=1.0, dz=0.0):
    """Add the blades of the tuft TUFTS[name] to the MeshBuilder mb: a patch of grass of radius TUFT_R, each blade a
    quad cut from its billboard, scattered with random turns over the disc; turned by yaw, scaled, at o (local x, y)."""
    seed, parts = TUFTS[name]
    rng = np.random.default_rng(seed)
    c, sn = np.cos(yaw), np.sin(yaw)
    Rz = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]])
    O = np.array([o[0], o[1], dz])
    for mat, uvname, k, hmin, hmax, wmin, wmax in parts:
        u0, v0, w, h = getattr(groundcover, uvname)
        for i in range(k):
            a = rng.uniform(0, np.pi)
            hw = rng.uniform(wmin, wmax)
            d = np.array([np.cos(a), np.sin(a), 0.0]) * hw
            rr = (TUFT_R - hw) * np.sqrt(rng.uniform(0, 1))
            b = rng.uniform(0, 2 * np.pi)
            p0 = np.array([rr * np.cos(b), rr * np.sin(b), -0.03])
            hh = rng.uniform(hmin, hmax)
            lean = np.array([-d[1], d[0], 0.0]) / hw * rng.uniform(-0.05, 0.05)
            V = np.array([p0 - d, p0 + d, p0 + d + lean + [0, 0, hh], p0 - d + lean + [0, 0, hh]])
            V = (V * scale) @ Rz.T + O
            # COLLADA v runs up: the billboard's top (v0) is the blade tips (checked in game, 2026-12-13). Short grass:
            # a slice of the billboard as wide as the blade; the tall grass and the flowers: the whole region
            if mat == "mp_gc_grass_short" and w > 0.6:
                s0 = rng.uniform(0, 1 - 1.6 * hw)
                s1 = s0 + 1.6 * hw
            else:
                s0, s1 = 0.0, 1.0
            UV = np.array([[u0 + w * s0, 1 - (v0 + h)], [u0 + w * s1, 1 - (v0 + h)], [u0 + w * s1, 1 - v0],
                           [u0 + w * s0, 1 - v0]])
            N = np.tile([0.0, 0.0, 1.0], (4, 1))                 # lit like the ground, as the GroundCover blades
            mb.add(mat, V, UV, N, tris=[[0, 1, 2], [0, 2, 3]])


def tuft_dae(path, name):
    mb = bng.MeshBuilder()
    tuft_blades(mb, name)
    mb.write_dae(path, name=name.replace("_", ""), detail=TUFT_PX, weld=False)


def clump_groups():
    """{group: kinds}: the kinds a clump of a row is made of (the rows' own mixes; lawn kinds in autumn gardens)."""
    return {"r0": ROW_KINDS[0], "r1": ROW_KINDS[1], "r2": ROW_KINDS[2], "lawn": LAWN_KINDS}


def clump_types():
    return tuple(f"edge_clump_{g}_{v}" for g in clump_groups() for v in range(CLUMP_VARIANTS))


def clump_layout(name):
    """[(kind, x, y, yaw, scale)] of the CLUMP tufts of clump `name` (local x along the edge, y across it). The places
    depend on the variant only (make_clumps tests them against the paved faces), the kinds on the group too."""
    g, v = name.split("_")[-2], int(name.split("_")[-1])
    kinds = clump_groups()[g]
    rp = np.random.default_rng(1000 + 17 * v)
    rk = np.random.default_rng(5000 + 17 * v + sum(map(ord, g)))
    out = []
    for i in range(CLUMP):
        x = (i - (CLUMP - 1) / 2) * TUFT_STEP + rp.uniform(-0.08, 0.08)
        out.append((kinds[int(rk.integers(0, len(kinds)))], x, rp.uniform(-0.04, 0.04), rp.uniform(0, 2 * np.pi),
                    rp.uniform(0.8, 1.2)))
    return out


def clump_radius():
    return (CLUMP - 1) / 2 * TUFT_STEP + 0.1 + TUFT_R * 1.2


def clump_dae(path, name):
    """One clump: its tufts' blades in one shape, drawn as far as a single tuft (the pixel size scaled by the radius)."""
    mb = bng.MeshBuilder()
    for kind, x, y, yaw, sc in clump_layout(name):
        tuft_blades(mb, kind, (x, y), yaw, sc, -CLUMP_SINK)
    mb.write_dae(path, name=name.replace("_", ""), detail=int(round(TUFT_PX * clump_radius() / TUFT_R)), weld=False)


def edge_chains(a, b):
    """The outer edges (a -> b, asphalt on the left) joined end to start into chains: [array of segment indices]."""
    ka, kb = ((k[:, 0] << 32) + k[:, 1] for k in (np.round(v * 200).astype(np.int64) for v in (a, b)))
    n = len(ka)
    if not n:
        return []
    u, first, cnt = np.unique(ka, return_index=True, return_counts=True)
    j = np.minimum(np.searchsorted(u, kb), len(u) - 1)
    nxt = np.where((u[j] == kb) & (cnt[j] == 1) & (first[j] != np.arange(n)), first[j], -1)
    has_prev = np.zeros(n, bool)
    has_prev[nxt[nxt >= 0]] = True
    nxt = nxt.tolist()
    seen = [False] * n
    chains = []
    for first in np.flatnonzero(~has_prev).tolist() + list(range(n)):   # open chains first, then the rings
        if seen[first]:
            continue
        c, i = [], first
        while i >= 0 and not seen[i]:
            seen[i] = True
            c.append(i)
            i = nxt[i]
        chains.append(np.array(c, np.int64))
    return chains


def edge_network(A):
    """The outer edges of the paved tops A (asphalt on the left), chained: a dict of the paved surface S, the segments
    (a, d, L, u, nout), the chains, and per segment its chain (seg_chain) and the arc length at its start (seg_s0)."""
    import road_wear
    from road_mesh import TriSurface
    S = TriSurface(A)
    E = road_wear.outer_edges(A, S, S, TriSurface(np.zeros((0, 3, 3))))
    a, b = E[:, 0, :2], E[:, 1, :2]
    d = b - a
    L = np.linalg.norm(d, axis=1)
    keep = L > 0.02
    a, d, L = a[keep], d[keep], L[keep]
    u = d / L[:, None]
    nout = np.column_stack([u[:, 1], -u[:, 0]])                     # asphalt on the left: right is outside
    chains = edge_chains(a, a + d)
    seg_chain = np.zeros(len(L), np.int64)
    seg_s0 = np.zeros(len(L))
    Lc = np.zeros(len(chains))
    for k, c in enumerate(chains):
        cl = np.cumsum(L[c])
        seg_chain[c] = k
        seg_s0[c] = cl - L[c]
        Lc[k] = cl[-1]
    return dict(S=S, a=a, d=d, L=L, u=u, nout=nout, chains=chains, seg_chain=seg_chain, seg_s0=seg_s0, Lc=Lc)


class Cover:
    """Whether a point lies under or over a face of a TriSurface (its height() is a number), without the height: the
    faces of a cell are looked up in a table, not searched for."""

    def __init__(self, S):
        self.S = S
        if len(S.t):
            self.start = np.zeros(S.W * S.H + 1, np.int32)
            np.cumsum(np.bincount(S.key, minlength=S.W * S.H), out=self.start[1:])

    def __call__(self, P):
        S = self.S
        out = np.zeros(len(P), bool)
        if not len(S.t):
            return out
        cx = np.floor((P[:, 0] - S.o[0]) / S.cell).astype(np.int64)
        cy = np.floor((P[:, 1] - S.o[1]) / S.cell).astype(np.int64)
        q = np.flatnonzero((cx >= 0) & (cx < S.W) & (cy >= 0) & (cy < S.H))
        key = cy[q] * S.W + cx[q]
        s = self.start[key].astype(np.int64)
        cnt = self.start[key + 1] - s
        j = S.tid[np.repeat(s - (np.cumsum(cnt) - cnt), cnt) + np.arange(cnt.sum())]
        i = np.repeat(q, cnt)
        px, py = P[i, 0] - S.A[j, 0], P[i, 1] - S.A[j, 1]            # as TriSurface.height
        den = np.where(np.abs(S.den[j]) < 1e-12, 1e-12, S.den[j])
        l1 = (px * S.v1[j, 1] - S.v1[j, 0] * py) / den
        l2 = (S.v0[j, 0] * py - px * S.v0[j, 1]) / den
        out[i[(l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)]] = True
        return out

    def clear(self, P, r):
        """No face at the middle P (k, 2) of a tuft's footprint nor at six points round it at r (k,)."""
        ok = ~self(P)
        for ang in range(6):
            k = np.flatnonzero(ok)
            ok[k] = ~self(P[k] + r[k, None] * np.array([np.cos(ang * np.pi / 3), np.sin(ang * np.pi / 3)]))
        return ok


def _edge_points(t):
    """Points every walls.SAMPLE m along the edges of the triangles t (k, 3, 2 or 3), and their centres."""
    out = [t.mean(1)]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        L = np.linalg.norm(t[:, b] - t[:, a], axis=1)
        k = np.maximum(np.ceil(L / pw.SAMPLE).astype(np.int64), 1)
        rep = np.repeat(np.arange(len(t)), k + 1)
        start = np.repeat(np.cumsum(k + 1) - (k + 1), k + 1)
        f = (np.arange(len(rep)) - start) / k[rep]
        out.append(t[rep, a] + f[:, None] * (t[rep, b] - t[rep, a]))
    return np.concatenate(out)


def _once(k):
    """np.unique of integers by sorting (its hash table took 30 s for the wall points of Lugano west)."""
    k = np.sort(k)
    return k[np.r_[True, k[1:] != k[:-1]][:len(k)]]


def _wall_of(state, o):
    """One wall shape for wall_scan: the keys of its points, the squares it touches, those with a height that is no
    number."""
    zi, n = state
    t = _triangles(zi.read(o["shapeName"].lstrip("/")).decode("utf-8"))
    t = t + np.asarray(o.get("position", [0, 0, 0]), np.float64)
    q = np.round(_edge_points(t[:, :, :2]) / 0.05).astype(np.int64)
    none = np.zeros(0, np.int64)
    keys = _once((q[:, 0] << 32) + q[:, 1])
    if n is None:
        return keys, none, none
    P = _edge_points(t)
    c = np.floor((P[:, 0] - TER_X0) / TER_SQUARE).astype(np.int64)
    r = np.floor((P[:, 1] - TER_Y0) / TER_SQUARE).astype(np.int64)
    ok = (r >= 0) & (r < n - 1) & (c >= 0) & (c < n - 1)
    nan = np.isnan(P[:, 2])
    return keys, _once((r * (n - 1) + c)[ok & ~nan]), _once((r * (n - 1) + c)[ok & nan])


def wall_scan(zi, lv, n=None):
    """(k, 2) points every walls.SAMPLE m along the edges of the wall meshes' triangles, and their centres (as
    walls.wall_cells samples them): what a tuft's footprint must keep WALL_CLEAR m from. With n also the (n - 1, n - 1)
    bool squares a wall passes through (where walls.wall_cells is finite)."""
    wf = f"{lv}/main/MissionGroup/walls/items.level.json"
    objs = [o for o in (pw.read_items(zi, wf) if wf in zi.NameToInfo else []) if o.get("class") == "TSStatic"
            and "/art/shapes/walls/" in o.get("shapeName", "") and "backfill" not in o["shapeName"]]
    sq = None if n is None else np.zeros((n - 1, n - 1), bool)
    keys, nans = [np.zeros(0, np.int64)], [np.zeros(0, np.int64)]
    for k, cells, nan in tilepool.imap(_wall_of, objs, (zi, n), tilepool.level_workers(zi), chunksize=4):
        keys.append(k)
        nans.append(nan)
        if n is not None:
            sq.reshape(-1)[cells] = True
    if n is not None:
        sq.reshape(-1)[np.concatenate(nans)] = False
    k = _once(np.concatenate(keys))
    y = ((k + (1 << 31)) & 0xFFFFFFFF) - (1 << 31)               # the signed low half
    return np.column_stack([(k - y) >> 32, y]) * 0.05, sq


CHUNK = 100_000                           # points (or runs, or items) a worker takes at a time


def _chunks(n):
    return [(a, min(a + CHUNK, n)) for a in range(0, n, CHUNK)]


def _tufts_ok(st, item):
    """The points a..b of a row that may hold a tuft (indices), their ground height and whether they are on a lawn."""
    row, a, b = item
    P, r, thin, reach = st["rows"][row]
    q, lay, n = st["q"], st["lay"], st["n"]

    def H(r_, c_):
        return st["Z0"] + q[r_, c_].astype(np.float64) / 65535.0 * st["MAXH"]

    def grad(r_, c_, dr, dc, i):                                # np.gradient at these vertices
        lo, hi = np.maximum(i - 1, 0) - i, np.minimum(i + 1, n - 1) - i
        return (H(r_ + dr * hi, c_ + dc * hi) - H(r_ + dr * lo, c_ + dc * lo)) / ((hi - lo) * float(TER_SQUARE))

    k = a + np.flatnonzero(thin[a:b])
    fc = (P[k, 0] - TER_X0) / TER_SQUARE
    fr = (P[k, 1] - TER_Y0) / TER_SQUARE
    c0 = np.clip(np.floor(fc).astype(np.int64), 0, n - 2)
    r0 = np.clip(np.floor(fr).astype(np.int64), 0, n - 2)
    ok, anym = np.ones(len(k), bool), np.zeros(len(k), bool)
    for dr, dc in ((0, 0), (0, 1), (1, 0), (1, 1)):             # meadow, or the road's Asphalt under the edge
        r_, c_ = r0 + dr, c0 + dc
        v = lay[r_, c_]
        ok &= st["grassy"][v]
        y, x = r_[ok], c_[ok]
        ok[ok] = ~(np.degrees(np.arctan(np.hypot(grad(y, x, 0, 1, x), grad(y, x, 1, 0, y)))) > TUFT_SLOPE)
        anym |= st["meadow"][v]
    ok &= anym
    if st["wtree"] is not None:                                 # footprint WALL_CLEAR m off the wall meshes
        i = k[ok]
        ok[ok] = st["wtree"].query(P[i], distance_upper_bound=reach)[0] > r[i] + WALL_CLEAR
    ok[ok] = st["cover"].clear(P[k[ok]], r[k[ok]])
    k, fc, fr, c0, r0 = k[ok], fc[ok], fr[ok], c0[ok], r0[ok]
    fx, fy = fc - c0, fr - r0
    z = (H(r0, c0) * (1 - fx) * (1 - fy) + H(r0, c0 + 1) * fx * (1 - fy) + H(r0 + 1, c0) * (1 - fx) * fy
         + H(r0 + 1, c0 + 1) * fx * fy)
    y, x = (np.clip(np.rint(v).astype(np.int64), 0, n - 1) for v in (fr, fc))
    # summer: a garden beside the road is the meadow's grass too
    return k, z, st["garden"][lay[y, x]] & (groundcover.SEASON == "autumn")


def tufts(A, n, q, Z0, MAXH, lay, names, wall_xy, stats):
    """Forest items along the outer edges of the paved tops A on meadow ground, as arrays: the type (index in
    item_types()), x y z (k, 3), the yaw of a tuft or the direction of a clump (k, 3; see item_rows), the scale."""
    net = edge_network(A)
    S, a, d, L, u, nout, chains, Lc = (net[k] for k in ("S", "a", "d", "L", "u", "nout", "chains", "Lc"))
    stats["edge_km"] = round(float(L.sum()) / 1000, 1)
    rng = np.random.default_rng(13)
    # the square at the edge has the road's own vertices (Asphalt) in it: only meadow and those (first try: all
    # four corners meadow took 4 % of the first row)
    of = {k: np.isin(np.arange(256), [names.index(m) for m in v if m in names])
          for k, v in (("meadow", MEADOW), ("grassy", MEADOW + ("Asphalt",)), ("garden", GARDEN))}
    from scipy.spatial import cKDTree
    # points every TUFT_STEP (jittered) along the CHAINS of edges (optimisation 3: so that consecutive tufts of a row
    # can become one clump; v3.1.2 sampled every edge on its own), one set per row
    seg = np.concatenate(chains) if chains else np.zeros(0, np.int64)
    ci = net["seg_chain"][seg]
    s0 = net["seg_s0"][seg]
    # as many points on a chain as v3.1.2 laid on its edges one by one (max(round(L / TUFT_STEP), 1) each: most edges
    # are under a metre, so the spacing was wider than TUFT_STEP; an even TUFT_STEP along the chains laid 38 % more)
    per_edge = np.maximum(np.round(L / TUFT_STEP).astype(np.int64), 1)
    cnt = np.bincount(ci, per_edge[seg], len(chains)).astype(np.int64)
    pc = np.repeat(np.arange(len(chains)), cnt)                      # chain of each point
    off = np.arange(len(pc)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    # the farther rows thin out into the GroundCover; by runs of CLUMP points, so that the runs left can be clumps
    wid = np.cumsum(np.r_[0, (np.diff(pc) != 0) | (np.diff(off // CLUMP) != 0)]) if len(pc) else off
    off = off.astype(np.float64)
    order = np.lexsort((s0, ci))                                    # segments sorted by chain, then arc
    key_seg = ci[order] * 1e7 + s0[order]
    rows, more = [], []
    for row, dist in enumerate(TUFT_ROWS):                          # every random draw here, in this order
        sarc = (off + rng.uniform(0.0, 1.0, len(pc))) / cnt[pc] * Lc[pc]
        # the segment of each point: the last segment of its chain starting at or before sarc
        j = order[np.clip(np.searchsorted(key_seg, pc * 1e7 + sarc, side="right") - 1, 0, len(order) - 1)]
        ei = seg[j]
        t = np.clip((sarc - s0[j]) / L[ei], 0.0, 1.0)
        sc = rng.uniform(0.8, 1.2, len(pc))
        r = TUFT_R * sc
        dd = dist + r + rng.uniform(0.0, 0.08, len(pc)) + (0.0 if row else 0.01)
        P = a[ei] + d[ei] * t[:, None] + nout[ei] * dd[:, None]
        thin = rng.random(int(wid.max()) + 1 if len(wid) else 0)[wid] < (1.0, 0.9, 0.75)[row]
        rows.append((P, r, thin, float(r.max()) + WALL_CLEAR if len(r) else 0.0))
        more.append((sarc, sc, rng.integers(0, 1 << 30, len(P)), rng.uniform(0, 2 * np.pi, len(P))))
    st = dict(of, rows=rows, q=q, lay=lay, n=n, Z0=Z0, MAXH=MAXH, cover=Cover(S),
              wtree=cKDTree(wall_xy) if len(wall_xy) else None)
    todo = [(row, *c) for row in range(len(rows)) for c in _chunks(len(pc))]
    got = [[] for _ in rows]
    for (row, _, _), g in zip(todo, tilepool.imap(_tufts_ok, todo, st)):
        got[row].append(g)
    code = {t: i for i, t in enumerate(item_types())}
    lawns = np.array([code[t] for t in LAWN_KINDS])
    out, meta = [], []
    for row, g in enumerate(got):
        if not g:
            continue
        k, z, lawn = (np.concatenate(v) for v in zip(*g))
        sarc, sc, typ, yaw = (v[k] for v in more[row])
        kinds = np.array([code[t] for t in ROW_KINDS[row]])
        out.append((np.where(lawn, lawns[typ % len(lawns)], kinds[typ % len(kinds)]),
                    np.column_stack([rows[row][0][k], z]), np.column_stack([yaw, np.zeros((len(k), 2))]), sc))
        meta.append((np.full(len(k), row), pc[k], sarc, lawn))
        stats.setdefault("tufts_rows", []).append(len(k))
    if not out:
        stats["tufts"] = stats["forest_items"] = 0
        return np.zeros(0, np.int64), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    items = [np.concatenate(v) for v in zip(*out)]
    stats["tufts"] = len(items[0])
    items = make_clumps(items, [np.concatenate(v) for v in zip(*meta)], stats, st["cover"])
    stats["forest_items"] = len(items[0])
    return items


def _clumps_ok(st, item):
    """Of the runs a..b: every tuft of the clump where the clump would put it, its footprint clear of the paved faces
    (as tufts())."""
    a, b = item
    cover, cen, ux, uy, var = (st[0], *(v[a:b] for v in st[1:]))
    lay = np.array([[t[1:] for t in clump_layout(f"edge_clump_r0_{v}")] for v in range(CLUMP_VARIANTS)])
    ok = np.ones(b - a, bool)
    for i in range(CLUMP):
        k = np.flatnonzero(ok)
        x, y, _, sc = lay[var[k], i].T
        P = (cen[k, :2] + x[:, None] * np.column_stack([ux[k], uy[k]]) + y[:, None] * np.column_stack([-uy[k], ux[k]]))
        ok[k] = cover.clear(P, TUFT_R * sc)
    return ok


def make_clumps(items, meta, stats, cover):
    """items (see tufts) of single tufts, meta (row, chain, arc length along the chain, lawn) of each. Runs of CLUMP
    tufts of one row of one chain, all lawn or none, at most CLUMP_SPAN m long, nearly straight (CLUMP_BEND) and on
    even ground (CLUMP_DZ) become one clump item (a shape of CLUMP tufts lying along the edge, tilted with the ground).
    Returns the new items: the clumps, then the single tufts left."""
    typ, XYZ, rot, sc = items
    n = len(typ)
    if CLUMP < 2 or n < CLUMP:
        return items
    row, chain, arc, lawn = meta
    order = np.lexsort((arc, row, chain))
    row, chain, arc, lawn, X = row[order], chain[order], arc[order], lawn[order], XYZ[order]
    m = n - CLUMP + 1                                  # runs, named by their first tuft
    good = arc[CLUMP - 1:] - arc[:m] < CLUMP_SPAN
    eq = (row[1:] == row[:-1]) & (chain[1:] == chain[:-1]) & (lawn[1:] == lawn[:-1])
    for j in range(CLUMP - 1):
        good &= eq[j:j + m]
    rng = np.random.default_rng(29)
    flip = rng.random(m) < 0.5
    var = rng.integers(0, CLUMP_VARIANTS, m)
    g = np.flatnonzero(good)
    Xw = X[g[:, None] + np.arange(CLUMP)]
    Pw, Zw = Xw[:, :, :2], Xw[:, :, 2]
    ch = Pw[:, -1] - Pw[:, 0]
    cl = np.maximum(np.linalg.norm(ch, axis=1), 1e-6)
    u2 = ch / cl[:, None]
    rel = Pw - Pw[:, :1]
    bend = np.abs(rel[:, :, 0] * u2[:, None, 1] - rel[:, :, 1] * u2[:, None, 0]).max(1)
    along = rel[:, :, 0] * u2[:, None, 0] + rel[:, :, 1] * u2[:, None, 1]
    slope = (Zw[:, -1] - Zw[:, 0]) / cl
    res = np.abs(Zw - (Zw[:, :1] + slope[:, None] * along)).max(1)
    k = (cl > 0.3 * TUFT_STEP) & (bend < CLUMP_BEND) & (res < CLUMP_DZ)
    g, u2, slope, cen = g[k], u2[k], slope[k], Xw[k].mean(1)
    flip, var = flip[g], var[g]
    ux = np.where(flip, -u2[:, 0], u2[:, 0])
    uy = np.where(flip, -u2[:, 1], u2[:, 1])
    ok = list(tilepool.imap(_clumps_ok, _chunks(len(g)), (cover, cen, ux, uy, var)))
    pick = []
    nxt = 0
    i = np.flatnonzero(np.concatenate(ok)) if ok else np.zeros(0, np.int64)
    for i, w in zip(i.tolist(), g[i].tolist()):        # greedy, left to right: runs that do not overlap
        if w >= nxt:
            nxt = w + CLUMP
            pick.append(i)
    pick = np.array(pick, np.int64)
    w = g[pick]
    used = np.zeros(n, bool)
    used[w[:, None] + np.arange(CLUMP)] = True
    code = {t: i for i, t in enumerate(item_types())}
    first = np.array([code[f"edge_clump_{grp}_0"] for grp in ("r0", "r1", "r2", "lawn")])
    new = (first[np.where(lawn[w], 3, np.minimum(row[w], 2))] + var[pick], cen[pick],
           np.column_stack([ux, uy, slope * np.where(flip, -1, 1)])[pick], np.ones(len(pick)))
    single = np.sort(order[~used])
    stats["clumps"] = len(pick)
    stats["tufts_in_clumps"] = int(used.sum())
    return [np.concatenate([a, b[single]]) for a, b in zip(new, items)]


def item_types():
    return TUFT_TYPES + clump_types()


def item_rows(items, item):
    """The forest lines of the items items[3][a:b] of one type. rotationMatrix: a yaw (single tufts) or (ux, uy, slope):
    local x along the edge and up its slope, z square to it (a clump lies on the ground along the row)."""
    X, rot, sc, of = items
    t, a, b = item
    name, i = item_types()[t], of[t][a:b]
    if t < len(TUFT_TYPES):
        M = [bng.rot_local_x_to(r) for r in rot[i, 0].tolist()]
    else:
        def unit(v):                # the dot row by row (BLAS): another order of the sums gives zeros another sign
            return v / np.sqrt(np.array([w.dot(w) for w in v]))[:, None]
        x = unit(rot[i])
        z = unit(np.cross(x, np.column_stack([-rot[i, 1], rot[i, 0], np.zeros(len(i))])))
        y = np.cross(z, x)
        M = [[round(v, 6) for v in m] for m in np.hstack([x, y, z]).tolist()]
    return "".join('{"ctxid":1,"pos":[%r,%r,%r],"rotationMatrix":[%s],"scale":%r,"type":"%s"}\n' % (
        round(x, 3), round(y, 3), round(z, 3), ",".join(map(repr, m)), round(s, 3), name)
        for (x, y, z), m, s in zip(X[i].tolist(), M, sc[i].tolist())).encode("utf-8")


def write_tufts(zi, lv, items, new):
    """The tuft and clump shapes, their forest files and item data into `new` (name -> bytes)."""
    import tempfile
    types = item_types()
    with tempfile.TemporaryDirectory() as td:
        for t in types:
            f = os.path.join(td, t + ".dae")
            (tuft_dae if t in TUFTS else clump_dae)(f, t)
            new[f"{lv}/art/shapes/groundcover/{t}.dae"] = open(f, "rb").read()
    typ, X, rot, sc = items
    of = [np.flatnonzero(typ == i) for i in range(len(types))]
    todo = [(i, *c) for i in range(len(types)) for c in _chunks(len(of[i]))]
    by = {t: [] for t in types}
    for (i, _, _), d in zip(todo, tilepool.imap(item_rows, todo, (X, rot, sc, of))):
        by[types[i]].append(d)
    for t in types:
        new[f"{lv}/forest/{t}.forest4.json"] = b"".join(by[t])
    mdn = f"{lv}/art/forest/managedItemData.json"
    managed = json.loads(zi.read(mdn)) if mdn in zi.NameToInfo else {}
    for t in types:
        old = managed.get(t, {})
        managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData",
                      "persistentId": old.get("persistentId") or bng.pid(), "radius": 0.3 if t in TUFTS else 1.0,
                      "shapeFile": f"/levels/{LEVEL_NAME}/art/shapes/groundcover/{t}.dae"}
    new[mdn] = json.dumps(managed, indent=1).encode("utf-8")


def clear_vertices(R, n):
    """(n, n) bool: vertices whose four squares hold no paved sample within CLEAR m."""
    it = int(np.ceil(CLEAR / RES))
    sq = np.zeros((n - 1, n - 1), bool)

    def rows(i, out):
        a, b = max(i[0] * SUB - it, 0), (i[-1] + 1) * SUB
        D = R[a:b + it]
        for _ in range(it):                                 # ndi.binary_dilation(R, iterations=it) of these rows
            E = D.copy()
            E[1:] |= D[:-1]
            E[:-1] |= D[1:]
            E[:, 1:] |= D[:, :-1]
            E[:, :-1] |= D[:, 1:]
            D = E
        D = D[i[0] * SUB - a:b - a]
        D = np.logical_or.reduce([D[k::SUB] for k in range(SUB)])
        np.logical_or.reduce([D[:, k::SUB] for k in range(SUB)], out=out)

    tilepool.by_rows(rows, 128, np.arange(n - 1), sq)
    return ~pw.corners_of(sq)


def verge_grass_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    ter = f"{lv}/theTerrain.ter"
    data = zi.read(ter)
    n, _, lay, names = pw.read_ter(data)
    if not all(v in names for v in ("GrassVerge", "GardenGrassVerge")):
        raise SystemExit("verge_grass: no verge layers in the level")
    A, R = paved_tops(zi, lv, n)
    print("verge_grass: paved raster %.2f %% (%.0f s)" % (100 * R.mean(), time.time() - t0), flush=True)
    ok = clear_vertices(R, n)
    # the vertices under the edge of a paved mesh: hidden, but the terrain blends their layer over the square beside
    # them, and Asphalt/Gravel/Concrete there showed as a pale gravel strip 0.3-1 m wide along the meadows (in-game
    # test v2). They take the verge twin of the meadow beside them: the same texture, no GroundCover.
    m = R.shape[0]
    idx = np.minimum(np.arange(n) * SUB, m - 1)              # a paved sample at the vertex or beside it
    up, dn = np.maximum(idx - 1, 0), np.minimum(idx + 1, m - 1)
    under = R[np.ix_(idx, idx)] | R[np.ix_(up, idx)] | R[np.ix_(dn, idx)] | R[np.ix_(idx, up)] | R[np.ix_(idx, dn)]
    del R
    # walls.wall_fill made verges where grass tops a wall
    wall_xy, wsq = wall_scan(zi, lv, n)
    if wsq.any():
        ok &= ~pw.corners_of(ndi.binary_dilation(wsq, iterations=1))
    names2 = list(names)
    new_lay = lay.copy()
    stats = {"moved": {}, "kept_verge": {}, "paved_to_verge": {}}
    for v, (e, _) in EDGE.items():
        if v not in names:
            continue
        sel = (lay == names.index(v))
        mv = sel & ok
        new_lay[mv] = names2.index(e)
        stats["moved"][f"{v}->{e}"] = int(mv.sum())
        stats["kept_verge"][v] = int((sel & ~ok).sum())
    grass_i = [names.index(x) for x in ("Grass", "GrassVerge", "GrassEdge") if x in names]
    garden_i = [names.index(x) for x in GARDEN if x in names]
    for pv in ("Asphalt", "Gravel", "Concrete"):
        if pv not in names:
            continue
        r, c = np.nonzero((lay == names.index(pv)) & under)
        ng, nd = np.zeros(len(r), np.int64), np.zeros(len(r), np.int64)       # meadow and garden vertices round each
        for dr, dc in np.ndindex(3, 3):
            r_, c_ = r + dr - 1, c + dc - 1
            v = lay[np.clip(r_, 0, n - 1), np.clip(c_, 0, n - 1)].astype(np.int64)
            v[(r_ < 0) | (r_ >= n) | (c_ < 0) | (c_ >= n)] = -1
            ng += np.isin(v, grass_i)
            nd += np.isin(v, garden_i)
        k = ng + nd > 0
        new_lay[r[k], c[k]] = np.where(nd[k] > ng[k], names.index("GardenGrassVerge"), names.index("GrassVerge"))
        stats["paved_to_verge"][pv] = int(k.sum())
    del under
    new = {}
    if (new_lay != lay).any():
        new[ter] = data[:5 + 2 * n * n] + np.ascontiguousarray(new_lay).tobytes() + data[5 + 3 * n * n:]
    veg_name = f"{lv}/main/MissionGroup/level_objects/vegetation/items.level.json"
    objs = [json.loads(l) for l in zi.read(veg_name).decode("utf-8").splitlines() if l.strip()]
    parent = next((o["__parent"] for o in objs if o.get("class") == "GroundCover"), "vegetation")
    objs = [o for o in objs if o.get("name") != groundcover.EDGE_COVER_NAME]   # the first test's own cover
    new[veg_name] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs) + "\n").encode("utf-8")
    # the tufts right at the edge (forest items)
    blk = next(o for o in pw.read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    _, q, _, _ = pw.read_ter(data)
    items = tufts(A, n, q, float(blk["position"][2]), float(blk["maxHeight"]), new_lay, names2, wall_xy, stats)
    print("verge_grass: tufts %d (%.0f s)" % (len(items[0]), time.time() - t0), flush=True)
    write_tufts(zi, lv, items, new)
    changed = []
    for name, d in new.items():                     # os.replace keeps hard-linked copies intact
        if name in zi.NameToInfo and zi.read(name) == d:
            continue
        p = zi.path(name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(d)
        os.replace(p + ".tmp", p)
        changed.append(name)
    stats.update(changed=changed, seconds=round(time.time() - t0))
    print("verge_grass:", json.dumps(stats), flush=True)
    if report:
        json.dump(stats, open(report, "w"), indent=1)
    return stats


def tufts_step(root, report=None):
    """The tufts laid again on a level verge_grass already ran on (the v3.1.2 zip): every edge_* forest item is
    replaced by what tufts() lays on the level's layers as they are now (verge_grass's own layer changes included), in
    clumps (optimisation 3). verge_grass itself cannot run twice (its first run makes verge twins that a second run
    takes for meadow: 2.89 M tufts instead of 1.91 M); this step only reads the layers, so it can (same output).
    First version (5b62280) clumped the v3.1.2 tufts where they stood, which kept v3.1.2's gaps (no tuft in any
    terrain square at a wall): the Cantonale through Magliaso had bare verges (michi 2026-12-17)."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    data = zi.read(f"{lv}/theTerrain.ter")
    n, q, lay, names = pw.read_ter(data)
    blk = next(o for o in pw.read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    old = 0
    for t in TUFT_TYPES + clump_types():
        f = f"{lv}/forest/{t}.forest4.json"
        if f in zi.NameToInfo:
            old += sum(1 for l in zi.read(f).decode("utf-8").splitlines() if l.strip())
    stats = {"old_forest_items": old}
    items = tufts(paved_tops(zi, lv)[0], n, q, float(blk["position"][2]), float(blk["maxHeight"]), lay, names,
                  wall_scan(zi, lv)[0], stats)
    new = {}
    write_tufts(zi, lv, items, new)
    changed = []
    for name, d in new.items():
        if name in zi.NameToInfo and zi.read(name) == d:
            continue
        p = zi.path(name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(d)
        os.replace(p + ".tmp", p)
        changed.append(name)
    stats.update(changed=len(changed), seconds=round(time.time() - t0))
    print("verge_grass.tufts:", json.dumps(stats), flush=True)
    if report:
        json.dump(stats, open(report, "w"), indent=1)
    return stats


def lawn_summer_step(root, report=None):
    """Patch for a level whose verge_grass already ran: give the garden tufts (edge_lawn_*) the meadow's kinds in
    summer, as verge_grass now does by itself. verge_grass cannot simply run again on its own output: its first run
    turns the paved vertices under the mesh edges into verge twins, and a second run takes them for meadow and lays
    about 50 % more tufts (2.89 M instead of 1.91 M on the v3.1.2 nightly). Rows are not stored with the items: a
    lawn tuft takes a kind of the first two rows (deterministic by its position)."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    stats = {"retyped": 0, "changed": []}
    if groundcover.SEASON == "autumn":
        print("verge_grass.lawn_summer: autumn, nothing to do", flush=True)
        return stats
    kinds = tuple(dict.fromkeys(ROW_KINDS[0] + ROW_KINDS[1]))
    files = {t: f"{lv}/forest/{t}.forest4.json" for t in TUFT_TYPES}
    lines = {t: (zi.read(f).decode("utf-8").splitlines() if f in zi.NameToInfo else []) for t, f in files.items()}
    add = {t: [] for t in kinds}
    for lt in LAWN_KINDS:
        for l in lines.get(lt, []):
            if not l.strip():
                continue
            o = json.loads(l)
            x, y = o["pos"][:2]
            h = (int(round(x * 100)) * 73856093 ^ int(round(y * 100)) * 19349663) & 0x7FFFFFFF
            o["type"] = kinds[h % len(kinds)]
            add[o["type"]].append(json.dumps(o, separators=(",", ":")))
            stats["retyped"] += 1
        lines[lt] = []
    for t in kinds:
        lines[t] = [l for l in lines[t] if l.strip()] + add[t]
    for t in LAWN_KINDS + kinds:
        name = files[t]
        d = "".join(l + "\n" for l in lines[t]).encode("utf-8")
        if name in zi.NameToInfo and zi.read(name) == d:
            continue
        p = zi.path(name)
        with open(p + ".tmp", "wb") as f:
            f.write(d)
        os.replace(p + ".tmp", p)
        stats["changed"].append(name)
    stats["seconds"] = round(time.time() - t0)
    print("verge_grass.lawn_summer:", json.dumps(stats), flush=True)
    if report:
        json.dump(stats, open(report, "w"), indent=1)
    return stats
