"""Detail levels and simple collision meshes for the level's shapes, as Beamtal does it (v3.2).

michi, 2026-12-12 (thread "Aumentare molto il dettaglio del Malcantone"): "fai il sistema di LOD come è successo nella
mappa che ti avevo passato". Beamtal (SkyFall, 0.40, 218 km2) runs well with far more on screen than this level:
every one of its shapes carries two drawn detail levels (e.g. alpine_stone_hut_01_a160: 462 triangles, _a28: 258), a
collision mesh of its own (Colmesh-1: 12 triangles, with an empty `collision-1` detail node, the Torque convention)
and a `nulldetailN` size under which it is not drawn at all; 1,991 small props have no collision.

What this level had (v3.1.2 nightly): one drawn level per shape and the visible mesh as the collision of everything
("Visible Mesh Final"). The finishing steps after optimize_level (house_extras, shopfronts, yard_wear, parking paint,
islands, pavements, street poles, the true buildings...) wrote their shapes with detail size 2: a flower box or a
parking line was drawn as far as it covered 2 pixels, to the horizon. And the terrain skin (26 M triangles over the
cut slopes, 57 % of all collision triangles) gave physics every one of its triangles, also on slopes no car reaches.

This step, on the built level (a zip can be patched; it changes nothing of a level it already ran on):
- CULL: the small things are not drawn beyond a distance of their kind (the nulldetail of Beamtal): the detail size
  of their one level becomes radius * PIX_K / distance (never lower than it was);
- FAR: the big tiles (carriageways and yards, walls, buildings) get a second, coarser level for the distance: the same
  mesh with its vertices clustered on a grid of `cell` m (vertex clustering: no holes, no cracks; the vertices on the
  border of the tile stay where they are, so two tiles still meet), drawn when the tile covers fewer pixels than at
  `switch` m;
- COLLISION: the terrain skin gets a collision mesh of its own (Colmesh-1 + collision-1, the TSStatic's collision type
  "Collision Mesh"): its triangles as they are within ROAD_KEEP m of anything paved (where a car can be), clustered on
  COL_CELL m elsewhere, every material kept (the ground type of rock and earth) but the fringe bands (an overlay a
  few cm over the rock). Optimisation 1 (2026-12-14): cells of 2 m instead of 1 m and no fringe; the 1 m cells cut only
  19 % (25.9 -> 21.0 M), the skin's lattice is about a terrain square. On a level with the old collision mesh the step
  writes the new one (a comment `<!-- col <cell> -->` after the geometry tells which cell made it).
The drawn mesh of every shape stays the same. Shapes with more than one geometry (they have their own levels: the
skin's three, the vineyards, the far trees, imposters) are only given the collision mesh (the skin) or left alone.

A finishing step of build_level.py (FINISH), last but the texture steps; alone: python build_level.py --finish lod
"""
import json, os, re, time
import numpy as np
import bng
import optimize_level
import tilepool
from config import LEVEL_NAME, TER_X0, TER_Y0, TER_X1, TER_Y1

PIX_K = optimize_level.PIX_K
# (path under art/shapes, regex) -> distance (m) beyond which the shape is not drawn
CULL = [(r"buildings/extras/", 350.0), (r"buildings/details/house_details", 500.0), (r"buildings/details/house_pv", 900.0),
        (r"props/shopfronts/", 300.0), (r"props/street_life", 400.0), (r"roads/yard_wear", 450.0),
        (r"roads/road_wear", 600.0), (r"roads/parking_paint", 300.0), (r"roads/islands", 700.0),
        (r"roads/sidewalks", 1200.0), (r"roads/stop_paint", 400.0), (r"props/radars/", 450.0),
        # optimisation 6 (2026-12-14): the roof relief (parapets, copings, skylights, HVAC: 0.84 M triangles in v3.1.2)
        # was drawn to about 900 m. The facade relief (2.74 M) is already culled at about 380 m by facade_relief, the road
        # and yard wear at 600 / 450 m (a rule never draws a shape farther than it was): the rule only makes it sure.
        (r"buildings/relief/relief_f_", 400.0), (r"buildings/relief/relief_r_", 600.0)]
# regex -> (distance (m) of the switch to the far level, cluster cell (m))
# (the switch is measured to the middle of a 384 m tile: its near edge is about 270 m closer). The carriageways keep the
# HIGHEST corner of a cluster (zmax): they lie 10 cm over the carved terrain, a mean would let the terrain through.
FAR = [(r"roads/road_m3_", 700.0, 1.5, True), (r"walls/walls_m3_", 450.0, 1.0, False),
       (r"walls/walls_[-+]", 450.0, 1.0, False), (r"buildings/bld_", 600.0, 1.5, False)]
SKIN = r"terrain_skin/skin_"
COL_CELL = 2.0               # m, collision cells of the skin away from paved ground (v3.1.2: 1.0; 2 m: p99 0.34 m off the drawn rock)
ROAD_KEEP = 6.0              # m from paved ground: the skin's collision exact
# the fringe bands lie a few cm over the rock they fringe (a cut-out overlay): no collision of their own (optimisation 1)
COL_SKIP = r"mp_steep_fringe_"
GRID = 2.0                   # m, cells of the paved raster
PAVED_SHAPES = (r"roads/road_m3_", r"roads/sidewalks", r"roads/roundabouts", r"roads/islands")
COL_NODE = "Colmesh-1"
# shapes no car can reach: drawn, but not given to physics (optimisation 2). The flat roofs' parapets, copings,
# skylights and HVAC boxes of facade_relief stand 2.4 m or more over the ground (0.84 M collision triangles in v3.1.2).
NO_COLLISION = (r"buildings/relief/relief_r_",)


def _geom_block(s, gid):
    a = s.find(f'<geometry id="{gid}" ')
    b = s.find("</geometry>", a)
    return s[a:b + 11] if a >= 0 and b >= 0 else None


def _arr(block, name):
    m = re.search(r'<float_array id="%s" count="\d+">([^<]*)</float_array>' % re.escape(name), block)
    return np.fromstring(m.group(1), np.float64, sep=" ") if m else None


def parse_geom(s, gid="g"):
    """Material parts of one geometry: [(material, corners P (k,3,3), UV (k,3,2), N (k,3,3), C (k,3,4) or None)]."""
    b = _geom_block(s, gid)
    V = _arr(b, f"{gid}-pa").reshape(-1, 3)
    N = _arr(b, f"{gid}-na").reshape(-1, 3)
    T = _arr(b, f"{gid}-ta").reshape(-1, 2)
    C = _arr(b, f"{gid}-ca")
    C = C.reshape(-1, 4) if C is not None else None
    out = []
    for m in re.finditer(r'<triangles material="([^"]*)-mat" count="\d+">(.*?)<p>([^<]*)</p></triangles>', b, re.S):
        nin = m.group(2).count("<input")
        idx = np.fromstring(m.group(3), np.int64, sep=" ").reshape(-1, nin)
        P = V[idx[:, 0]].reshape(-1, 3, 3)
        out.append((m.group(1), P, T[idx[:, 2]].reshape(-1, 3, 2), N[idx[:, 1]].reshape(-1, 3, 3),
                    C[idx[:, 3]].reshape(-1, 3, 4) if (C is not None and nin > 3) else None))
    return out


def unique_rows(K):
    """np.unique(K, axis=0): the first row and the number of every row of integers, the columns packed into as few
    64-bit numbers as they need (six times faster than comparing rows)."""
    keys, k, size = [], None, 1
    for c in K.T:
        lo = int(c.min())
        n = int(c.max()) - lo + 1
        if k is not None and size * n < 2 ** 63:
            k, size = k * n + (c - lo), size * n
            continue
        if k is not None:
            keys.append(k)
        k, size = c - lo, n
    keys.append(k)
    o = np.argsort(k, kind="stable") if len(keys) == 1 else np.lexsort(keys[::-1])
    new = np.zeros(len(o), bool)
    new[0] = True
    for k in keys:
        s = k[o]
        new[1:] |= s[1:] != s[:-1]
    inv = np.empty(len(o), np.int64)
    inv[o] = np.cumsum(new) - 1
    return o[new], inv


def border_corners(parts):
    """(n_corners,) bool: the corners on a border edge of the mesh (an edge of one triangle), all materials together."""
    P = np.concatenate([p[1] for p in parts]).reshape(-1, 3)
    vid = unique_rows(np.round(P * 1000).astype(np.int64))[1]
    tri = vid.reshape(-1, 3)
    E = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    E.sort(1)
    k = E[:, 0] * (int(vid.max()) + 1) + E[:, 1]
    _, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
    single = cnt[inv.ravel()] == 1
    bv = np.zeros(int(vid.max()) + 1, bool)
    bv[E[single].ravel()] = True
    return bv[vid]


def tile_lines(parts, pos, step=128.0, tol=0.02):
    """(n_corners,) bool: the corners on a line of the 128 m tile grid (world), where the pipeline cut its meshes into
    tiles: a far level keeps them, so it meets the next tile's."""
    W = np.concatenate([p[1] for p in parts]).reshape(-1, 3)[:, :2] + np.asarray(pos, np.float64)[:2]
    r = np.abs(W / step - np.round(W / step)) * step
    return (r < tol).any(1)


def cluster(parts, cell, keep, zmax=False):
    """The parts with their corners clustered on a grid of `cell` m (keep: corners that stay where they are). Each
    cluster's vertex is the mean of its corners; triangles that collapse, and doubles, go. Returns parts as above."""
    P = np.concatenate([p[1] for p in parts]).reshape(-1, 3)
    g = np.floor(P / cell).astype(np.int64)
    exact = np.round(P * 1000).astype(np.int64)
    key = np.where(keep[:, None], exact, g)
    key = np.column_stack([key, keep.astype(np.int64)])
    cid = unique_rows(key)[1]
    n = int(cid.max()) + 1
    cnt = np.bincount(cid, minlength=n)
    rep = np.column_stack([np.bincount(cid, P[:, j], n) for j in range(3)]) / np.maximum(cnt, 1)[:, None]
    if zmax:
        z = np.full(n, -np.inf)
        np.maximum.at(z, cid, P[:, 2])
        rep[:, 2] = z
    out, o = [], 0
    for mat, Pm, U, Nm, C in parts:
        k = len(Pm)
        G = cid[o * 3:(o + k) * 3].reshape(-1, 3)
        o += k
        ok = (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
        idx = np.flatnonzero(ok)
        if len(idx):
            idx = idx[np.sort(unique_rows(np.sort(G[idx], 1))[0])]
        if not len(idx):
            continue
        out.append((mat, rep[G[idx]], U[idx], Nm[idx], C[idx] if C is not None else None))
    return out


def ntri(parts):
    return int(sum(len(p[1]) for p in parts))


def builder(parts, normals=True):
    mb = bng.MeshBuilder()
    for mat, P, U, Nm, C in parts:
        V = P.reshape(-1, 3)
        mb.add(mat, V, uvs=U.reshape(-1, 2) if normals else np.zeros((len(V), 2)),
               normals=Nm.reshape(-1, 3) if normals else np.repeat([[0, 0, 1.0]], len(V), 0),
               colors=C.reshape(-1, 4) if (C is not None and normals) else None)
    mb._weld()
    return mb


def _rule(rel, rules):
    for r in rules:
        if re.match(r[0], rel):
            return r
    return None


def _radius(parts):
    P = np.concatenate([p[1] for p in parts]).reshape(-1, 3)
    return 0.5 * float(np.linalg.norm(np.ptp(P, axis=0)))


def _set_size(s, base, old, new):
    return s.replace(f'"{base}_a{old}"', f'"{base}_a{new}"')


def _insert(s, geom, node_xml, extra_scene=""):
    s = s.replace("</library_geometries>", geom + "</library_geometries>", 1)
    i = s.index('name="start01"')
    j = s.index("\n</node>", i)
    s = s[:j] + node_xml + s[j:]
    if extra_scene:
        s = s.replace("</visual_scene>", extra_scene + "</visual_scene>", 1)
    return s


def _node(name, gid, binds):
    return (f'<node id="{name}" name="{name}" type="NODE"><instance_geometry url="#{gid}" name="{name}">'
            f'<bind_material><technique_common>{binds}</technique_common></bind_material></instance_geometry></node>')


def _strip_collision(s):
    """The shape without its collision mesh (geometry gc, its node and the empty collision-1 node)."""
    s = re.sub(r'<geometry id="gc".*?</geometry>(<!-- col [0-9.]+ -->)?', "", s, count=1, flags=re.S)
    s = re.sub(r'<node id="%s" name="%s" type="NODE">.*?</node>' % (COL_NODE, COL_NODE), "", s, count=1, flags=re.S)
    return s.replace('<node id="collision-1" name="collision-1" type="NODE"></node>', "", 1)


def process(args):
    """One shape: (zip name, text, world offset (3,) of its origin, paved raster or None). Returns (name, new text or
    None, stats)."""
    name, s, pos = args
    rel = name.split("/art/shapes/", 1)[1]
    if "magliaso_pura pipeline" not in s[:400] or "<triangles" not in s or "bb_autobillboard" in s:
        return name, None, None
    ngeo = s.count("<geometry ")
    st = {}
    if re.match(SKIN, rel):
        if COL_NODE in s:
            if f'<!-- col {COL_CELL:g} -->' in s:
                return name, None, None
            s = _strip_collision(s)
        parts = parse_geom(s, "g")
        solid = [p for p in parts if not re.match(COL_SKIP, p[0])]
        if not solid:
            solid = parts
        P = np.concatenate([p[1] for p in solid]).reshape(-1, 3)
        W = P + pos
        ix = np.clip(((W[:, 0] - TER_X0) / GRID).astype(np.int64), 0, PAVED.shape[1] - 1)
        iy = np.clip(((W[:, 1] - TER_Y0) / GRID).astype(np.int64), 0, PAVED.shape[0] - 1)
        keep = PAVED[iy, ix] | border_corners(solid)
        col = cluster(solid, COL_CELL, keep)
        mb = builder(col, normals=False)
        geom, binds = mb._geometry("gc", COL_NODE, np.zeros(3))
        s = _insert(s, geom + f'<!-- col {COL_CELL:g} -->', _node(COL_NODE, "gc", binds),
                    '<node id="collision-1" name="collision-1" type="NODE"></node>')
        return name, s, {"kind": "skin", "tri": ntri(parts), "col": ntri(col), "kept": float(keep.mean())}
    if ngeo != 1:
        return name, None, None
    m = re.search(r'<node id="([^"]+)_a(\d+)" name="[^"]+" type="NODE"><instance_geometry', s)
    if not m:
        return name, None, None
    base, d0 = m.group(1), int(m.group(2))
    rc = _rule(rel, CULL)
    rf = _rule(rel, FAR)
    if rc is None and rf is None:
        return name, None, None
    parts = parse_geom(s, "g")
    if not sum(len(p[1]) for p in parts):       # nothing left in it (ti_1_2, 2026-12-25: the whole step was left out for one such shape)
        return name, None, None
    radius = _radius(parts)
    if rc is not None:
        d = max(d0, int(round(radius * PIX_K / rc[1])), 2)
        if d != d0:
            s = _set_size(s, base, d0, d)
            st = {"kind": "cull", "tri": ntri(parts), "old": d0, "new": d}
        return name, (s if st else None), st or None
    if s.count(f'<node id="{base}_a') > 1:
        return name, None, None
    switch, cell, zmax = rf[1], rf[2], rf[3]
    far = cluster(parts, cell, tile_lines(parts, pos), zmax)
    if ntri(far) > 0.8 * ntri(parts):
        return name, None, {"kind": "far_skipped", "tri": ntri(parts), "far": ntri(far)}
    dh = max(int(round(radius * PIX_K / switch)), d0 + 1)
    mb = builder(far)
    geom, binds = mb._geometry("gf", f"{base}_a{d0}", np.zeros(3))
    s = _set_size(s, base, d0, dh)
    s = _insert(s, geom, _node(f"{base}_a{d0}", "gf", binds))
    return name, s, {"kind": "far", "tri": ntri(parts), "far": ntri(far), "near_size": dh, "far_size": d0}


PAVED = None                 # shared with the workers by the fork


def items_index(zi, lv):
    """shapeName (zip name) -> (items file, position) of the TSStatics."""
    out = {}
    for n in zi.namelist():
        if not (n.startswith(f"{lv}/main/") and n.endswith("items.level.json")):
            continue
        for line in zi.read(n).decode("utf-8").splitlines():
            if '"TSStatic"' not in line or '"shapeName"' not in line:
                continue
            o = json.loads(line)
            out.setdefault(o["shapeName"].lstrip("/"), (n, o.get("position", [0, 0, 0])))
    return out


def paved_raster(zi, index):
    """Bool raster (GRID m) of the paved surfaces (their vertices), dilated by ROAD_KEEP."""
    from scipy.ndimage import binary_dilation
    nx = int((TER_X1 - TER_X0) / GRID) + 2
    ny = int((TER_Y1 - TER_Y0) / GRID) + 2
    R = np.zeros((ny, nx), bool)

    def cells(item):
        n, (_, pos) = item
        b = _geom_block(zi.read(n).decode("utf-8"), "g")
        if b is None:
            return np.zeros(0, np.int64)
        V = _arr(b, "g-pa").reshape(-1, 3) + np.asarray(pos, np.float64)
        ix = ((V[:, 0] - TER_X0) / GRID).astype(np.int64)
        iy = ((V[:, 1] - TER_Y0) / GRID).astype(np.int64)
        ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        return np.unique(iy[ok] * nx + ix[ok])
    shapes = [i for i in index.items() if i[0] in zi.NameToInfo
              and any(re.match(p, i[0].split("/art/shapes/", 1)[-1]) for p in PAVED_SHAPES)]
    for c in tilepool.pmap(cells, shapes, tilepool.level_workers(zi), chunksize=4, label="paved raster"):
        R.ravel()[c] = True
    r = int(np.ceil(ROAD_KEEP / GRID))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return binary_dilation(R, structure=(xx * xx + yy * yy) <= r * r + 0.5) | R


def lod_step(root, report=None, workers=None):
    global PAVED
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    index = items_index(zi, lv)
    PAVED = paved_raster(zi, index)
    print("lod: paved raster %.1f %% of the map (%.0f s)" % (100 * PAVED.mean(), time.time() - t0), flush=True)
    names = [n for n in zi.namelist() if n.startswith(f"{lv}/art/shapes/") and n.endswith(".dae")]
    workers = workers or max(int(os.environ.get("PATCH_WORKERS", "2")), tilepool.workers())
    new, stats = set(), {}
    nocol = {f for f, _ in index.values()}
    ncol_off = 0
    with zi.writer() as zo:
        def one(n):
            """The worker reads and writes its shape itself: 5 GB of text went through this process twice."""
            _, s, st = process((n, zi.read(n).decode("utf-8"), np.asarray(index.get(n, (None, [0, 0, 0]))[1], np.float64)))
            if s is not None:
                zo.writestr(n, s)
            return s is not None, n in zo.new, st
        for n, (changed, written, st) in zip(names, tilepool.pmap(one, names, workers, chunksize=4, label="lod")):
            if changed:
                new.add(n)
                (zo.new if written else zo.kept).add(n)
            if st:
                a = stats.setdefault(st["kind"], {"shapes": 0, "tri": 0, "far": 0, "col": 0})
                a["shapes"] += 1
                for k in ("tri", "far", "col"):
                    a[k] += st.get(k, 0)
        # the skin's TSStatics collide with their collision mesh; the unreachable shapes do not collide
        skin_items = {index[n][0] for n in new if re.search(SKIN, n) and n in index}
        for i in zi.infolist():
            n = i.filename
            if n in new:
                continue
            if n not in skin_items and n not in nocol:
                zo.keep(i)
                continue
            data = zi.read(i)
            if n in skin_items or (n in nocol and any(r.split("/")[-1] in data.decode("utf-8") for r in NO_COLLISION)):
                objs = [json.loads(l) for l in data.decode("utf-8").splitlines() if l.strip()]
                for o in objs:
                    if o.get("class") != "TSStatic":
                        continue
                    sh = o.get("shapeName", "")
                    if n in skin_items and re.search(SKIN, sh):
                        o["collisionType"] = "Collision Mesh"
                    elif any(re.search(r, sh) for r in NO_COLLISION) and o.get("collisionType") != "None":
                        o["collisionType"] = "None"
                        ncol_off += 1
                data = ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")
            zo.writestr(i, data, compress_type=i.compress_type)
    stats["collision_off"] = ncol_off
    stats["seconds"] = round(time.time() - t0)
    print("lod:", stats, flush=True)
    if report:
        json.dump(stats, open(report, "w"), indent=1)
    return stats
