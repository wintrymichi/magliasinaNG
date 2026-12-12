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
EDGE = {"GrassVerge": ("GrassEdge", "Grass"), "GardenGrassVerge": ("GardenGrassEdge", "GardenGrass")}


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
    if not all(v in names for v in EDGE):
        raise SystemExit("verge_grass: no verge layers in the level")
    R = paved_samples(zi, lv, n)
    print("verge_grass: paved raster %.2f %% (%.0f s)" % (100 * R.mean(), time.time() - t0), flush=True)
    ok = clear_vertices(R, n)
    del R
    wf = f"{lv}/main/MissionGroup/walls/items.level.json"     # walls.wall_fill made verges where grass tops a wall
    if wf in zi.NameToInfo:
        wsq = ndi.binary_dilation(np.isfinite(pw.wall_cells(zi, pw.read_items(zi, wf), n)), iterations=1)
        ok &= ~pw.corners_of(wsq)
    names2 = list(names) + [e for e, _ in EDGE.values() if e not in names]
    new_lay = lay.copy()
    stats = {"moved": {}, "kept_verge": {}}
    for v, (e, _) in EDGE.items():
        sel = (lay == names.index(v))
        mv = sel & ok
        new_lay[mv] = names2.index(e)
        stats["moved"][e] = int(mv.sum())
        stats["kept_verge"][v] = int((sel & ~ok).sum())
    new = {}
    if names2 != names or (new_lay != lay).any():
        import struct
        tail = struct.pack("<I", len(names2)) + b"".join(struct.pack("<B", len(s.encode())) + s.encode() for s in names2)
        new_ter = data[:5 + 2 * n * n] + np.ascontiguousarray(new_lay).tobytes() + tail
        new[ter] = new_ter
        tj_name = f"{lv}/theTerrain.terrain.json"
        tj = json.loads(zi.read(tj_name))
        tj["materials"] = names2
        new[tj_name] = json.dumps(tj, indent=2).encode("utf-8")
    mats_name = f"{lv}/art/terrains/main.materials.json"
    mats = json.loads(zi.read(mats_name))
    have = {v.get("internalName") for v in mats.values() if isinstance(v, dict) and v.get("class") == "TerrainMaterial"}
    for e, of in EDGE.values():
        if e in have:
            continue
        m = next(v for v in mats.values() if isinstance(v, dict) and v.get("internalName") == of)
        tw = dict(m, internalName=e, persistentId=bng.pid())
        mats[f"{e}-{tw['persistentId']}"] = tw
    new[mats_name] = json.dumps(mats, indent=1).encode("utf-8")
    veg_name = f"{lv}/main/MissionGroup/level_objects/vegetation/items.level.json"
    objs = [json.loads(l) for l in zi.read(veg_name).decode("utf-8").splitlines() if l.strip()]
    parent = next((o["__parent"] for o in objs if o.get("class") == "GroundCover"), "vegetation")
    objs = [o for o in objs if o.get("name") != groundcover.EDGE_COVER_NAME]
    o = groundcover.edge_cover()
    o["__parent"] = parent
    objs.append(o)
    new[veg_name] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs) + "\n").encode("utf-8")
    changed = []
    for name, d in new.items():                     # os.replace keeps hard-linked copies intact
        if name in zi.NameToInfo and zi.read(name) == d:
            continue
        p = zi.path(name)
        with open(p + ".tmp", "wb") as f:
            f.write(d)
        os.replace(p + ".tmp", p)
        changed.append(name)
    stats.update(changed=changed, seconds=round(time.time() - t0))
    print("verge_grass:", json.dumps(stats), flush=True)
    if report:
        json.dump(stats, open(report, "w"), indent=1)
    return stats
