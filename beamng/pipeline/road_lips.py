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

Here the upper band of the skirt becomes a slope: every column of skirt corners under an outer edge corner (no paved
face just beyond it) where the ground beyond is LIP_MIN..LIP_MAX lower than the edge moves out, its upper bottom
corners to where a slope of TAN from the edge meets the ground (terrain, or a wall cap lower than the edge), BURY
under it, at most RUN_MAX out (then down to the ground there). The deeper corners of the column (the wall band) move
out with it and keep their height. Only vertex positions and the normals of the moved faces change; the top faces of
the road, its paint and everything on it stay as they are. Seams between two paved pieces are road_seams' business,
the pavement kerbs (roads/sidewalks) and the traffic islands are real kerbs and stay.

Works on .dae and, for a released level, on compiled .cdae shapes: there the finest detail changes (the one a wheel
touches: collisionType "Visible Mesh Final"); the far detail, drawn from about 3 km, keeps its vertical skirt.

NOT idempotent: on its own output a second run slopes ~5 % more columns (the twisted kerb quads beside a moved column
change the mean normal of the next one) and raises some bottoms again. The step writes MARKER (json, not .json so the
game never reads it) and does nothing on a level that has it."""
import json, os, re, time
import numpy as np
import bng
import cdae
import optimize_level
from config import LEVEL_NAME
from road_seams import Faces

LIP_MIN = 0.02        # m: a smaller drop is no lip
LIP_MAX = 0.80        # m: a larger one is a bridge, a road on a wall, a step between two levels: left
TAN = 0.45            # slope of the new side (24 degrees, about a mountable kerb ramp)
RUN_MAX = 1.5         # m: the side reaches at most this far out
BURY = 0.03           # m: the foot of the slope goes this far under the ground
PROBE = 0.12          # m beyond the edge where the ground (and a paved face beyond: a seam) is looked for
STEP = 0.05           # m between the tries along the run
WELD = 0.002          # m: corners this near in plan are one column
NOT_DRIVEN = ("mp_sidewalk", "mp_road_wall", "mp_hard_bank")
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
    out = [np.zeros((0, 3, 3))]
    for sn, pos in shapes:
        d = _load(zi, sn)
        if d is not None:
            T = _tris(d, pos)[0]
            if len(T):
                out.append(T[_nz(T)[:, 2] > 0.5])
    return np.concatenate(out)


def _parse(d):
    """V, N and [(material, corner indices (k, 3))] of the first geometry of a DAE text or of the finest detail of a
    decoded .cdae (its objects joined; the engine stores the triangles with the opposite winding)."""
    if isinstance(d, str):
        V, N, UV, C, parts, node = optimize_level.parse(d)
        return V, N, [(mat, idx[:, 0].reshape(-1, 3)) for mat, idx in parts]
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


def _tris(text, pos):
    """World triangles (k, 3, 3), their corner indices (k, 3), their materials (k,), V and N of the first geometry."""
    V, N, parts = _parse(text)
    T, I, M = [], [], []
    for mat, vi in parts:
        T.append(V[vi] + pos)
        I.append(vi)
        M.append(np.full(len(vi), mat, object))
    if not T:
        return np.zeros((0, 3, 3)), np.zeros((0, 3), np.int64), np.zeros(0, object), V, N
    return np.concatenate(T), np.concatenate(I), np.concatenate(M), V, N


def _nz(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    return n / ln[:, None]


class Ground:
    """Terrain height (bilinear on the squares) and the wall caps."""

    def __init__(self, zi, lv, walls):
        blk = next(o for o in _items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
                   if o.get("class") == "TerrainBlock")
        self.x0, self.y0, self.z0 = map(float, blk["position"])
        self.maxh, self.sq = float(blk["maxHeight"]), float(blk.get("squareSize", 1))
        data = zi.read(f"{lv}/theTerrain.ter")
        self.n = n = int(np.frombuffer(data[1:5], "<u4")[0])
        self.q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
        self.walls = Faces(walls) if len(walls) else None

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


def _columns(V, I, M, T, nz):
    """The skirt columns of a shape: for every corner of a vertical face of a driven material (or the wall band),
    its column id; per column the top corner height, the mean horizontal normal of its faces, and its corners."""
    vert = np.abs(nz[:, 2]) < 0.2
    keep = vert & ~np.isin(M, ("mp_sidewalk",))
    if not keep.any():
        return None
    vi = np.unique(I[keep].ravel())
    key = np.round(V[vi, :2] / WELD).astype(np.int64)
    _, col = np.unique(key, axis=0, return_inverse=True)
    col = col.ravel()
    ncol = col.max() + 1
    ztop = np.full(ncol, -np.inf)
    np.maximum.at(ztop, col, V[vi, 2])
    # normal per column: the faces of the kerb band (driven materials) touching it
    kerb = vert & ~np.isin(M, NOT_DRIVEN)
    pos_of = np.full(len(V), -1, np.int64)
    pos_of[vi] = col
    nsum = np.zeros((ncol, 2))
    hn = nz[kerb, :2]
    for c in range(3):
        cc = pos_of[I[kerb, c]]
        ok = cc >= 0
        np.add.at(nsum, cc[ok], hn[ok])
    has_kerb = np.zeros(ncol, bool)
    for c in range(3):
        cc = pos_of[I[kerb, c]]
        has_kerb[cc[cc >= 0]] = True
    return vi, col, ztop, nsum, has_kerb


def _normals(V, T_idx, old):
    """Per-vertex normals of the triangles T_idx (k, 3) over V, oriented like the old ones."""
    t = V[T_idx]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    acc = np.zeros((len(V), 3))
    for c in range(3):
        np.add.at(acc, T_idx[:, c], n)
    ln = np.linalg.norm(acc, axis=1)
    ok = ln > 1e-12
    out = old.copy()
    out[ok] = acc[ok] / ln[ok, None]
    flip = ok & ((out * old).sum(1) < 0)
    out[flip] *= -1
    return out


def _fmt(A):
    return bng._TRIM_DOT.sub("", bng._TRIM_ZEROS.sub(r"\1", " ".join(f"{v:.4f}" for v in A.ravel())))


def _replace_array(text, aid, A):
    m = re.search(r'(<float_array id="%s" count=")\d+(">)([^<]*)(</float_array>)' % re.escape(aid), text)
    return text[:m.start()] + f'<float_array id="{aid}" count="{A.size}">{_fmt(A)}</float_array>' + text[m.end():]


def plan(shapes, paved, ground, stats):
    """(shape name, new bytes) of every shape that has a lip, turned into a slope; shapes: (name, contents, position)."""
    for sn, text, pos in shapes:
        T, I, M, V, N = _tris(text, pos)
        if not len(T):
            continue
        nz = _nz(T)
        cols = _columns(V, I, M, T, nz)
        if cols is None:
            continue
        vi, col, ztop, nsum, has_kerb = cols
        ncol = len(ztop)
        W = V + pos
        # the column's top corner in plan: any of its corners (same x, y)
        cxy = np.zeros((ncol, 2))
        cxy[col] = W[vi, :2]
        ln = np.linalg.norm(nsum, axis=1)
        d = nsum / np.maximum(ln, 1e-12)[:, None]
        cand = has_kerb & (ln > 1e-6)
        # outward: no paved face beyond, the own surface behind
        zt = ztop + pos[2]
        px, py = cxy[:, 0] + d[:, 0] * PROBE, cxy[:, 1] + d[:, 1] * PROBE
        bx, by = cxy[:, 0] - d[:, 0] * PROBE, cxy[:, 1] - d[:, 1] * PROBE
        ahead = paved.face(px, py, zt, -0.3, 0.3)[0] >= 0
        behind = paved.face(bx, by, zt, -0.05, 0.05)[0] >= 0
        flip = ahead & ~behind
        d[flip] *= -1
        ahead, behind = np.where(flip, behind, ahead), np.where(flip, ahead, behind)
        outer = cand & ~ahead & behind
        stats["columns"] += int(cand.sum())
        stats["outer_columns"] += int(outer.sum())
        if not outer.any():
            continue
        oc = np.flatnonzero(outer)
        g0 = ground.at(cxy[oc, 0] + d[oc, 0] * PROBE, cxy[oc, 1] + d[oc, 1] * PROBE, zt[oc])
        lip = zt[oc] - g0
        stats["lip_cm_hist"] += np.histogram(lip * 100, bins=LIP_BINS)[0]
        sel = (lip > LIP_MIN) & (lip <= LIP_MAX)
        oc, lip = oc[sel], lip[sel]
        if not len(oc):
            continue
        # where the slope meets the ground
        rs = np.arange(STEP, RUN_MAX + 1e-9, STEP)
        run = np.full(len(oc), np.nan)
        toe = np.full(len(oc), np.nan)
        for r in rs:
            todo = np.isnan(run)
            if not todo.any():
                break
            k = np.flatnonzero(todo)
            x = cxy[oc[k], 0] + d[oc[k], 0] * r
            y = cxy[oc[k], 1] + d[oc[k], 1] * r
            g = ground.at(x, y, zt[oc[k]])
            line = zt[oc[k]] - r * TAN
            hit = g >= line
            run[k[hit]] = r
            toe[k[hit]] = line[hit]
        miss = np.isnan(run)
        if miss.any():
            k = np.flatnonzero(miss)
            run[k] = RUN_MAX
            toe[k] = ground.at(cxy[oc[k], 0] + d[oc[k], 0] * RUN_MAX, cxy[oc[k], 1] + d[oc[k], 1] * RUN_MAX,
                               zt[oc[k]])
            stats["columns_to_run_max"] += int(miss.sum())
        run = run + BURY / TAN
        toe = toe - BURY
        stats["sloped_columns"] += len(oc)
        stats["lip_cm_max"] = max(stats["lip_cm_max"], round(float(lip.max()) * 100, 1))
        stats["run_m_max"] = max(stats["run_m_max"], round(float(run.max()), 2))
        # move the corners of these columns
        crun = np.full(ncol, np.nan)
        ctoe = np.full(ncol, np.nan)
        crun[oc], ctoe[oc] = run, toe - pos[2]
        V2 = V.copy()
        vr = crun[col]
        mv = np.isfinite(vr) & (V[vi, 2] < ztop[col] - 0.001)
        if not mv.any():
            continue
        vm, cm = vi[mv], col[mv]
        V2[vm, 0] += d[cm, 0] * crun[cm]
        V2[vm, 1] += d[cm, 1] * crun[cm]
        # the upper bottom corners (the kerb band's) to the foot of the slope; deeper ones keep their height
        zlow = V[vm, 2]
        second = np.full(ncol, -np.inf)
        np.maximum.at(second, cm, zlow)
        upper = zlow >= second[cm] - 0.001
        deepest = np.full(ncol, np.inf)
        np.minimum.at(deepest, cm, zlow)
        newz = np.where(upper, np.maximum(ctoe[cm], np.where(np.isfinite(deepest[cm]) & (deepest[cm] < second[cm] - 0.01),
                                                                deepest[cm] + 0.02, -np.inf)), zlow)
        V2[vm, 2] = newz
        stats["corners_moved"] += int(mv.sum())
        # normals of the faces touching a moved corner (one normal per corner in these shapes)
        moved = np.zeros(len(V), bool)
        moved[vm] = True
        touch = moved[I].any(1)
        N2 = N.copy()
        vt = np.flatnonzero(moved)
        if len(N) == len(V):
            nn = _normals(V2, I[touch], N)
            vt = np.unique(I[touch].ravel())
            N2[vt] = nn[vt]
        redo = np.zeros(len(V), bool)
        redo[vt] = True
        stats["shapes"] += 1
        yield sn, _rewrite(text, V2, N2, redo)


LIP_BINS = [-1e9, 2, 5, 10, 20, 40, 80, 1e9]


def road_lips_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    if f"{lv}/{MARKER}" in zi.NameToInfo:
        print("road lips: already run on this level (%s): nothing done" % MARKER, flush=True)
        return {"skipped": "already run"}
    roads = _shapes(zi, lv, "roads/surfaces")
    stats = {"shapes_read": len(roads), "columns": 0, "outer_columns": 0, "sloped_columns": 0,
             "columns_to_run_max": 0, "corners_moved": 0, "shapes": 0, "lip_cm_max": 0.0, "run_m_max": 0.0,
             "lip_cm_hist": np.zeros(len(LIP_BINS) - 1, np.int64)}
    # every paved top face (a seam is not an outer edge)
    paved = Faces(_top_faces(zi, roads + [x for g in OTHER_PAVED for x in _shapes(zi, lv, g)]))
    ground = Ground(zi, lv, _top_faces(zi, [x for g in WALLS for x in _shapes(zi, lv, g)]))
    print("road lips: %d road shapes, %d paved faces, %d wall caps (%.0f s)"
          % (len(roads), len(paved.t), len(ground.walls.t) if ground.walls else 0, time.time() - t0), flush=True)
    with zi.writer() as zo:
        done = set()
        todo = ((sn, d, pos) for sn, pos in roads for d in [_load(zi, sn)] if d is not None)
        for sn, data in plan(todo, paved, ground, stats):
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
