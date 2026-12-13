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
TUFT_SLOPE = 40.0                         # deg: steeper ground has no tufts (banks, the skin)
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


def tuft_dae(path, name):
    """A patch of grass of radius TUFT_R: the blades of TUFTS[name], each a quad cut from its billboard, scattered with
    random turns over the disc."""
    seed, parts = TUFTS[name]
    rng = np.random.default_rng(seed)
    mb = bng.MeshBuilder()
    for mat, uvname, k, hmin, hmax, wmin, wmax in parts:
        u0, v0, w, h = getattr(groundcover, uvname)
        for i in range(k):
            a = rng.uniform(0, np.pi)
            hw = rng.uniform(wmin, wmax)
            d = np.array([np.cos(a), np.sin(a), 0.0]) * hw
            rr = (TUFT_R - hw) * np.sqrt(rng.uniform(0, 1))
            b = rng.uniform(0, 2 * np.pi)
            o = np.array([rr * np.cos(b), rr * np.sin(b), -0.03])
            hh = rng.uniform(hmin, hmax)
            lean = np.array([-d[1], d[0], 0.0]) / hw * rng.uniform(-0.05, 0.05)
            V = np.array([o - d, o + d, o + d + lean + [0, 0, hh], o - d + lean + [0, 0, hh]])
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
    mb.write_dae(path, name=name.replace("_", ""), detail=TUFT_PX, weld=False)


def tufts(zi, lv, n, q, Z0, MAXH, lay, names, bad_sq, stats):
    """Forest items [(type, x, y, z, yaw, scale)] along the outer edges of the paved tops on meadow ground."""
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
    out = []
    # points along each edge every TUFT_STEP, jittered; one set per row
    cnt = np.maximum(np.round(L / TUFT_STEP).astype(np.int64), 1)
    ei = np.repeat(np.arange(len(L)), cnt)
    off = np.concatenate([np.arange(c) for c in cnt]).astype(np.float64)
    for row, dist in enumerate(TUFT_ROWS):
        t = (off + rng.uniform(0.0, 1.0, len(ei))) / cnt[ei]
        sc = rng.uniform(0.8, 1.2, len(ei))
        r = TUFT_R * sc
        dd = dist + r + rng.uniform(0.0, 0.08, len(ei)) + (0.0 if row else 0.01)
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
        ok &= ~bad_sq[r0, c0]
        fx, fy = fc - c0, fr - r0
        z = (Ht[r0, c0] * (1 - fx) * (1 - fy) + Ht[r0, c0 + 1] * fx * (1 - fy) + Ht[r0 + 1, c0] * (1 - fx) * fy
             + Ht[r0 + 1, c0 + 1] * fx * fy)
        # the farther rows thin out into the GroundCover
        ok &= rng.random(len(P)) < (1.0, 0.9, 0.75)[row]
        kinds = ROW_KINDS[row]
        typ = rng.integers(0, 1 << 30, len(P))
        lawn = garden[np.clip(np.rint(fr).astype(np.int64), 0, n - 1), np.clip(np.rint(fc).astype(np.int64), 0, n - 1)]
        yaw = rng.uniform(0, 2 * np.pi, len(P))
        for i in np.flatnonzero(ok):
            # summer: a garden beside the road is the meadow's grass too (groundcover.SUMMER_COVERS, michi 2026-12-13)
            t = (LAWN_KINDS[typ[i] % len(LAWN_KINDS)] if lawn[i] and groundcover.SEASON == "autumn"
                 else kinds[typ[i] % len(kinds)])
            out.append((t, float(P[i, 0]), float(P[i, 1]), float(z[i]), float(yaw[i]), float(sc[i])))
        stats.setdefault("tufts_rows", []).append(int(ok.sum()))
    stats["tufts"] = len(out)
    return out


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
    items = tufts(zi, lv, n, q, float(blk["position"][2]), float(blk["maxHeight"]), new_lay, names2, wsq, stats)
    print("verge_grass: tufts %d (%.0f s)" % (len(items), time.time() - t0), flush=True)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        for t in TUFT_TYPES:
            f = os.path.join(td, t + ".dae")
            tuft_dae(f, t)
            new[f"{lv}/art/shapes/groundcover/{t}.dae"] = open(f, "rb").read()
    for t in TUFT_TYPES:
        new[f"{lv}/forest/{t}.forest4.json"] = "".join(
            json.dumps({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(z, 3)], "rotationMatrix": bng.rot_local_x_to(yaw),
                        "scale": round(sc, 3), "type": t}, separators=(",", ":")) + "\n"
            for (tt, x, y, z, yaw, sc) in items if tt == t).encode("utf-8")
    mdn = f"{lv}/art/forest/managedItemData.json"
    managed = json.loads(zi.read(mdn)) if mdn in zi.NameToInfo else {}
    for t in TUFT_TYPES:
        old = managed.get(t, {})
        managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData",
                      "persistentId": old.get("persistentId") or bng.pid(), "radius": 0.3,
                      "shapeFile": f"/levels/{LEVEL_NAME}/art/shapes/groundcover/{t}.dae"}
    new[mdn] = json.dumps(managed, indent=1).encode("utf-8")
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
