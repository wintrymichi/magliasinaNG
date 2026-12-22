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
import lod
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


def paved_samples(zi, lv, n):
    """(m, m) bool, m = (n - 1) * SUB: the raster samples under a paved top face."""
    m = (n - 1) * SUB
    R = np.zeros((m, m), bool)
    files = [f for f in zi.namelist()
             if f.startswith(f"{lv}/main/MissionGroup/roads/") and f.endswith("items.level.json")]
    objs = [json.loads(l) for f in files for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
    for o in objs:
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or not PAVED.search(sn) or sn not in zi.NameToInfo:
            continue
        # the full detail only: optimize_level.parse takes the parts of every geometry but the vertices of the
        # first, and lod's far levels made triangles of hundreds of metres out of them
        parts = lod.parse_geom(zi.read(sn).decode("utf-8"), "g")
        if not parts:
            continue
        t = np.concatenate([p[1] for p in parts]) + np.asarray(o.get("position", [0, 0, 0]), np.float64)
        nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        up = nz[:, 2] > 0.3 * np.linalg.norm(nz, axis=1)        # top faces, not the skirts
        t = t[up][:, :, :2]
        e = np.stack([np.linalg.norm(t[:, a] - t[:, b], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
        k = np.maximum(np.ceil(e.max(1) / STEP).astype(np.int64), 1)
        k = 2 ** np.ceil(np.log2(k)).astype(np.int64)            # few batch sizes (one per unique k was slow)
        for kk in np.unique(k):
            i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
            msk = i + j <= kk
            a, b = i[msk] / kk, j[msk] / kk
            sel = t[k == kk]
            per = max(1, 4_000_000 // len(a))
            for s0 in range(0, len(sel), per):
                tt = sel[s0:s0 + per]
                P = (tt[:, None, 0] * (1 - a - b)[None, :, None] + tt[:, None, 1] * a[None, :, None]
                     + tt[:, None, 2] * b[None, :, None]).reshape(-1, 2)
                c = np.floor((P[:, 0] - TER_X0) / RES).astype(np.int64)
                r = np.floor((P[:, 1] - TER_Y0) / RES).astype(np.int64)
                ok = (r >= 0) & (r < m) & (c >= 0) & (c < m)
                R[r[ok], c[ok]] = True
    return R


def paved_tops(zi, lv):
    """(k, 3, 3) world top faces of every paved shape under roads/ (full detail only)."""
    out = []
    files = [f for f in zi.namelist()
             if f.startswith(f"{lv}/main/MissionGroup/roads/") and f.endswith("items.level.json")]
    for f in files:
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or not PAVED.search(sn) or sn not in zi.NameToInfo:
                continue
            for _, P, *_ in lod.parse_geom(zi.read(sn).decode("utf-8"), "g"):
                t = P + np.asarray(o.get("position", [0, 0, 0]), np.float64)
                nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                out.append(t[nz[:, 2] > 0.3 * np.linalg.norm(nz, axis=1)])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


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
    ka = [tuple(k) for k in np.round(a * 200).astype(np.int64)]
    kb = [tuple(k) for k in np.round(b * 200).astype(np.int64)]
    starts = {}
    for i, k in enumerate(ka):
        starts.setdefault(k, []).append(i)
    nxt = np.full(len(ka), -1, np.int64)
    for i, k in enumerate(kb):
        c = starts.get(k)
        if c is not None and len(c) == 1 and c[0] != i:
            nxt[i] = c[0]
    has_prev = np.zeros(len(ka), bool)
    has_prev[nxt[nxt >= 0]] = True
    seen = np.zeros(len(ka), bool)
    chains = []
    for first in list(np.flatnonzero(~has_prev)) + list(range(len(ka))):   # open chains first, then the rings
        if seen[first]:
            continue
        c, i = [], first
        while i >= 0 and not seen[i]:
            seen[i] = True
            c.append(i)
            i = nxt[i]
        chains.append(np.array(c, np.int64))
    return chains


def edge_network(zi, lv):
    """The outer edges of the paved tops (asphalt on the left), chained: a dict of the paved surface S, the segments
    (a, d, L, u, nout), the chains, and per segment its chain (seg_chain) and the arc length at its start (seg_s0)."""
    import road_wear
    from road_mesh import TriSurface
    A = paved_tops(zi, lv)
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


def wall_points(zi, lv):
    """(k, 2) points every walls.SAMPLE m along the edges of the wall meshes' triangles, and their centres (as
    walls.wall_cells samples them): what a tuft's footprint must keep WALL_CLEAR m from."""
    import optimize_level
    wf = f"{lv}/main/MissionGroup/walls/items.level.json"
    if wf not in zi.NameToInfo:
        return np.zeros((0, 2))
    out = []
    for o in pw.read_items(zi, wf):
        sn = o.get("shapeName", "")
        if o.get("class") != "TSStatic" or "/art/shapes/walls/" not in sn or "backfill" in sn:
            continue
        V, _, _, _, parts, _ = optimize_level.parse(zi.read(sn.lstrip("/")).decode("utf-8"))
        W = V[:, :2] + np.asarray(o.get("position", [0, 0, 0]), np.float64)[:2]
        for _, idx in parts:
            t = W[idx[:, 0]].reshape(-1, 3, 2)
            out.append(t.mean(1))
            for a, b in ((0, 1), (1, 2), (2, 0)):
                L = np.linalg.norm(t[:, b] - t[:, a], axis=1)
                k = np.maximum(np.ceil(L / pw.SAMPLE).astype(np.int64), 1)
                rep = np.repeat(np.arange(len(t)), k + 1)
                start = np.repeat(np.cumsum(k + 1) - (k + 1), k + 1)
                f = (np.arange(len(rep)) - start) / k[rep]
                out.append(t[rep, a] + f[:, None] * (t[rep, b] - t[rep, a]))
    P = np.concatenate(out) if out else np.zeros((0, 2))
    return np.unique(np.round(P / 0.05).astype(np.int64), axis=0) * 0.05


def tufts(zi, lv, n, q, Z0, MAXH, lay, names, wall_xy, stats, net=None):
    """Forest items [(type, x, y, z, yaw or clump direction, scale)] along the outer edges of the paved tops on meadow
    ground."""
    net = net or edge_network(zi, lv)
    S, a, d, L, u, nout, chains, Lc = (net[k] for k in ("S", "a", "d", "L", "u", "nout", "chains", "Lc"))
    stats["edge_km"] = round(float(L.sum()) / 1000, 1)
    rng = np.random.default_rng(13)
    meadow = np.isin(lay, [names.index(m) for m in MEADOW if m in names])
    # the square at the edge has the road's own vertices (Asphalt) in it: only meadow and those (first try: all
    # four corners meadow took 4 % of the first row)
    grassy = meadow | (lay == names.index("Asphalt"))
    garden = np.isin(lay, [names.index(m) for m in GARDEN if m in names])
    Ht = Z0 + q.astype(np.float64) / 65535.0 * MAXH
    gy, gx = np.gradient(Ht, TER_SQUARE)
    steep = np.degrees(np.arctan(np.hypot(gx, gy))) > TUFT_SLOPE
    out, meta = [], []
    from scipy.spatial import cKDTree
    wtree = cKDTree(wall_xy) if len(wall_xy) else None
    # points every TUFT_STEP (jittered) along the CHAINS of edges (optimisation 3: so that consecutive tufts of a row can
    # become one clump; v3.1.2 sampled every edge on its own), one set per row
    seg = np.concatenate(chains) if chains else np.zeros(0, np.int64)
    ci = net["seg_chain"][seg]
    s0 = net["seg_s0"][seg]
    # as many points on a chain as v3.1.2 laid on its edges one by one (max(round(L / TUFT_STEP), 1) each: most edges
    # are under a metre, so the spacing was wider than TUFT_STEP; an even TUFT_STEP along the chains laid 38 % more)
    per_edge = np.maximum(np.round(L / TUFT_STEP).astype(np.int64), 1)
    cnt = np.array([int(per_edge[c].sum()) for c in chains], np.int64)
    pc = np.repeat(np.arange(len(chains)), cnt)                      # chain of each point
    off = np.concatenate([np.arange(c) for c in cnt]).astype(np.float64) if len(cnt) else np.zeros(0)
    for row, dist in enumerate(TUFT_ROWS):
        sarc = (off + rng.uniform(0.0, 1.0, len(pc))) / cnt[pc] * Lc[pc]
        # the segment of each point: the last segment of its chain starting at or before sarc
        order = np.lexsort((s0, ci))                                # segments sorted by chain, then arc
        key_seg = ci[order] * 1e7 + s0[order]
        j = order[np.clip(np.searchsorted(key_seg, pc * 1e7 + sarc, side="right") - 1, 0, len(order) - 1)]
        ei = seg[j]
        t = np.clip((sarc - s0[j]) / L[ei], 0.0, 1.0)
        sc = rng.uniform(0.8, 1.2, len(pc))
        r = TUFT_R * sc
        dd = dist + r + rng.uniform(0.0, 0.08, len(pc)) + (0.0 if row else 0.01)
        P = a[ei] + d[ei] * t[:, None] + nout[ei] * dd[:, None]
        ok = np.ones(len(P), bool)
        for ang in (None, 0, 1, 2, 3, 4, 5):                       # the middle and six points of the footprint
            Q = P if ang is None else P + r[:, None] * np.column_stack([np.cos(ang * np.pi / 3), np.sin(ang * np.pi / 3)])
            ok &= ~np.isfinite(S.height(Q[:, 0], Q[:, 1], "high"))
        fc = (P[:, 0] - TER_X0) / TER_SQUARE
        fr = (P[:, 1] - TER_Y0) / TER_SQUARE
        c0 = np.clip(np.floor(fc).astype(np.int64), 0, n - 2)
        r0 = np.clip(np.floor(fr).astype(np.int64), 0, n - 2)
        anym = np.zeros(len(P), bool)
        for dr, dc in ((0, 0), (0, 1), (1, 0), (1, 1)):             # meadow, or the road's Asphalt under the edge
            ok &= grassy[r0 + dr, c0 + dc] & ~steep[r0 + dr, c0 + dc]
            anym |= meadow[r0 + dr, c0 + dc]
        ok &= anym
        if len(wall_xy):                                            # footprint WALL_CLEAR m off the wall meshes
            ok &= wtree.query(P, distance_upper_bound=float(r.max()) + WALL_CLEAR)[0] > r + WALL_CLEAR
        fx, fy = fc - c0, fr - r0
        z = (Ht[r0, c0] * (1 - fx) * (1 - fy) + Ht[r0, c0 + 1] * fx * (1 - fy) + Ht[r0 + 1, c0] * (1 - fx) * fy
             + Ht[r0 + 1, c0 + 1] * fx * fy)
        # the farther rows thin out into the GroundCover; by runs of CLUMP points, so that the runs left can be clumps
        start_of = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        win = pc * (1 << 32) + (np.arange(len(pc)) - start_of[pc]) // CLUMP
        _, wid = np.unique(win, return_inverse=True)
        ok &= rng.random(int(wid.max()) + 1 if len(wid) else 0)[wid] < (1.0, 0.9, 0.75)[row]
        kinds = ROW_KINDS[row]
        typ = rng.integers(0, 1 << 30, len(P))
        lawn = garden[np.clip(np.rint(fr).astype(np.int64), 0, n - 1), np.clip(np.rint(fc).astype(np.int64), 0, n - 1)]
        lawn &= groundcover.SEASON == "autumn"      # summer: a garden beside the road is the meadow's grass too
        yaw = rng.uniform(0, 2 * np.pi, len(P))
        k = np.flatnonzero(ok)
        for i in k:
            t_ = LAWN_KINDS[typ[i] % len(LAWN_KINDS)] if lawn[i] else kinds[typ[i] % len(kinds)]
            out.append((t_, float(P[i, 0]), float(P[i, 1]), float(z[i]), float(yaw[i]), float(sc[i])))
        meta.append(np.column_stack([np.full(len(k), row), pc[k], sarc[k], u[ei[k]], lawn[k]]))
        stats.setdefault("tufts_rows", []).append(int(ok.sum()))
    stats["tufts"] = len(out)
    out = make_clumps(out, np.concatenate(meta) if meta else np.zeros((0, 6)), stats, S)
    stats["forest_items"] = len(out)
    return out


def make_clumps(items, meta, stats, S=None):
    """items [(type, x, y, z, yaw, scale)] of single tufts, meta (k, 6): row, chain, arc length along the chain, edge
    direction (ux, uy), lawn. Runs of CLUMP tufts of one row of one chain, all lawn or none, at most CLUMP_SPAN m long,
    nearly straight (CLUMP_BEND) and on even ground (CLUMP_DZ) become one clump item (a shape of CLUMP tufts lying
    along the edge, tilted with the ground). Returns the new item list."""
    if CLUMP < 2 or len(items) < CLUMP:
        return items
    XYZ = np.array([it[1:4] for it in items], np.float64)
    order = np.lexsort((meta[:, 2], meta[:, 0], meta[:, 1]))
    M, X = meta[order], XYZ[order]
    n = len(order)
    st = np.arange(n - CLUMP + 1)
    W = st[:, None] + np.arange(CLUMP)[None, :]
    same = (M[W, 0] == M[W[:, :1], 0]).all(1) & (M[W, 1] == M[W[:, :1], 1]).all(1) & (M[W, 5] == M[W[:, :1], 5]).all(1)
    span = M[W[:, -1], 2] - M[W[:, 0], 2]
    Pw, Zw = X[W][:, :, :2], X[W][:, :, 2]
    ch = Pw[:, -1] - Pw[:, 0]
    cl = np.maximum(np.linalg.norm(ch, axis=1), 1e-6)
    u2 = ch / cl[:, None]
    rel = Pw - Pw[:, :1]
    bend = np.abs(rel[:, :, 0] * u2[:, None, 1] - rel[:, :, 1] * u2[:, None, 0]).max(1)
    along = rel[:, :, 0] * u2[:, None, 0] + rel[:, :, 1] * u2[:, None, 1]
    slope = (Zw[:, -1] - Zw[:, 0]) / cl
    res = np.abs(Zw - (Zw[:, :1] + slope[:, None] * along)).max(1)
    good = same & (span < CLUMP_SPAN) & (cl > 0.3 * TUFT_STEP) & (bend < CLUMP_BEND) & (res < CLUMP_DZ)
    rng = np.random.default_rng(29)
    flip = rng.random(len(W)) < 0.5
    var = rng.integers(0, CLUMP_VARIANTS, len(W))
    cen = X[W].mean(1)
    ux = np.where(flip, -u2[:, 0], u2[:, 0])
    uy = np.where(flip, -u2[:, 1], u2[:, 1])
    if S is not None:
        # every tuft of the clump where the clump would put it, its footprint clear of the paved faces (as tufts())
        g = np.flatnonzero(good)
        for v in range(CLUMP_VARIANTS):
            sel = g[var[g] == v]
            lay = clump_layout(f"edge_clump_r0_{v}")
            for _, x, y, _, sc in lay:
                P = cen[sel, :2] + x * np.column_stack([ux[sel], uy[sel]]) + y * np.column_stack([-uy[sel], ux[sel]])
                r = TUFT_R * sc
                clear = np.ones(len(sel), bool)
                for ang in (None, 0, 1, 2, 3, 4, 5):
                    Q = P if ang is None else P + r * np.array([np.cos(ang * np.pi / 3), np.sin(ang * np.pi / 3)])
                    clear &= ~np.isfinite(S.height(Q[:, 0], Q[:, 1], "high"))
                good[sel[~clear]] = False
    used = np.zeros(n, bool)
    out = []
    nxt = 0
    for w in np.flatnonzero(good):                     # greedy, left to right: runs that do not overlap
        if w < nxt:
            continue
        nxt = w + CLUMP
        idx = W[w]
        used[idx] = True
        row, lawn = int(M[idx[0], 0]), bool(M[idx[0], 5])
        grp = "lawn" if lawn else f"r{min(row, 2)}"
        sl = slope[w] * (-1 if flip[w] else 1)
        out.append((f"edge_clump_{grp}_{int(var[w])}", float(cen[w, 0]), float(cen[w, 1]), float(cen[w, 2]),
                    (float(ux[w]), float(uy[w]), float(sl)), 1.0))
    single = order[~used]
    out += [items[i] for i in np.sort(single)]
    stats["clumps"] = int(len(out) - len(single))
    stats["tufts_in_clumps"] = int(used.sum())
    return out


def item_rot(r):
    """rotationMatrix of a forest item: a yaw (single tufts) or (ux, uy, slope): local x along the edge and up its
    slope, z square to it (a clump lies on the ground along the row)."""
    if not isinstance(r, tuple):
        return bng.rot_local_x_to(r)
    x = np.array([r[0], r[1], r[2]])
    x /= np.linalg.norm(x)
    z = np.cross(x, [-r[1], r[0], 0.0])
    z /= np.linalg.norm(z)
    y = np.cross(z, x)
    return [round(float(v), 6) for v in np.concatenate([x, y, z])]


def write_tufts(zi, lv, items, new):
    """The tuft and clump shapes, their forest files and item data into `new` (name -> bytes)."""
    import tempfile
    types = TUFT_TYPES + clump_types()
    with tempfile.TemporaryDirectory() as td:
        for t in types:
            f = os.path.join(td, t + ".dae")
            (tuft_dae if t in TUFTS else clump_dae)(f, t)
            new[f"{lv}/art/shapes/groundcover/{t}.dae"] = open(f, "rb").read()
    by = {t: [] for t in types}
    for (tt, x, y, z, rot, sc) in items:
        by[tt].append(json.dumps({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(z, 3)], "rotationMatrix": item_rot(rot),
                                  "scale": round(sc, 3), "type": tt}, separators=(",", ":")) + "\n")
    for t in types:
        new[f"{lv}/forest/{t}.forest4.json"] = "".join(by[t]).encode("utf-8")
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
    D = ndi.binary_dilation(R, iterations=it) if it else R
    sq = D.reshape(n - 1, SUB, n - 1, SUB).any(axis=(1, 3))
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
    R = paved_samples(zi, lv, n)
    print("verge_grass: paved raster %.2f %% (%.0f s)" % (100 * R.mean(), time.time() - t0), flush=True)
    ok = clear_vertices(R, n)
    # the vertices under the edge of a paved mesh: hidden, but the terrain blends their layer over the square beside
    # them, and Asphalt/Gravel/Concrete there showed as a pale gravel strip 0.3-1 m wide along the meadows (in-game
    # test v2). They take the verge twin of the meadow beside them: the same texture, no GroundCover.
    m = R.shape[0]
    Rd = ndi.binary_dilation(R, iterations=1)
    idx = np.minimum(np.arange(n) * SUB, m - 1)
    under = Rd[np.ix_(idx, idx)]
    del R, Rd
    wf = f"{lv}/main/MissionGroup/walls/items.level.json"     # walls.wall_fill made verges where grass tops a wall
    wsq = np.zeros((n - 1, n - 1), bool)
    if wf in zi.NameToInfo:
        wsq = ndi.binary_dilation(np.isfinite(pw.wall_cells(zi, pw.read_items(zi, wf), n)), iterations=1)
        ok &= ~pw.corners_of(wsq)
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
    ng = ndi.convolve(np.isin(lay, grass_i).astype(np.uint8), np.ones((3, 3), np.uint8), mode="constant")
    nd = ndi.convolve(np.isin(lay, garden_i).astype(np.uint8), np.ones((3, 3), np.uint8), mode="constant")
    for pv in ("Asphalt", "Gravel", "Concrete"):
        if pv not in names:
            continue
        sel = (lay == names.index(pv)) & under & ((ng + nd) > 0)
        to_garden = sel & (nd > ng)
        new_lay[sel & ~to_garden] = names.index("GrassVerge")
        new_lay[to_garden] = names.index("GardenGrassVerge")
        stats["paved_to_verge"][pv] = int(sel.sum())
    del ng, nd, under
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
    items = tufts(zi, lv, n, q, float(blk["position"][2]), float(blk["maxHeight"]), new_lay, names2, wall_points(zi, lv), stats)
    print("verge_grass: tufts %d (%.0f s)" % (len(items), time.time() - t0), flush=True)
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
    items = tufts(zi, lv, n, q, float(blk["position"][2]), float(blk["maxHeight"]), lay, names, wall_points(zi, lv),
                  stats)
    stats["forest_items"] = len(items)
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
