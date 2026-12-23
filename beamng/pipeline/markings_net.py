"""Road paint of the network (network_markings.py) as painted meshes on the road surfaces (v2.1),
redrawn as Swiss road markings by markings_clean.py (v2.7) and laid from the standard pieces along the
road axis by markings_std.py (v2.8).

Lines: quad strips of their painted width along every painted run; the other paint (crossings,
stop and give-way lines, arrows, hatched areas, text): its polygons triangulated. Heights: the top
face of the road meshes of the level under every vertex (the face nearest to the line's profile
where a bridge passes over a road), LIFT m above it; paint that does not lie on a road face (a
swissTLM3D line away from the carriageway the survey has) is left out. One mesh per TILE m tile,
without collision, in MissionGroup/roads/markings, with the paint materials of markings_decals.py.
"""
import json, os
import numpy as np
import shapely
import bng
import osm_surface
from config import WORK, LEVEL_NAME
from road_mesh import TriSurface
import json, os, re, shutil, sys, tempfile, zipfile
import optimize_level
import tilepool
from config import LEVEL_NAME

TILE = 512.0
LIFT = 0.02
STEP = 0.5                    # m between the vertices of a strip
MATS = {"white": "mp_road_paint", "yellow": "mp_road_paint_yellow"}
SRC = os.path.join(WORK, "network_markings.json")      # or .json.gz (the copy kept in dati/)
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati", "network_markings.json.gz")


def load():
    """The result of network_markings.py: work/network_markings.json, or the compressed copy of the
    repository (dati/network_markings.json.gz, seeded into work by prepare_work.py, or read from
    dati/ directly); None if neither."""
    import gzip
    if os.path.exists(SRC):
        return json.load(open(SRC))
    for f in (SRC + ".gz", DATI):
        if os.path.exists(f):
            return json.load(gzip.open(f, "rt"))
    return None


def paint_materials(level_dir):
    """The paint materials (the same as markings_decals.py writes) where the level has none yet."""
    f = os.path.join(level_dir, "art", "road", "paint.materials.json")
    have = json.load(open(f)) if os.path.exists(f) else {}
    need = [m for m in (bng.material("mp_road_paint", base_color=[0.86, 0.86, 0.84, 1], roughness=0.65),
                        bng.material("mp_road_paint_yellow", base_color=[0.88, 0.72, 0.12, 1], roughness=0.65))
            if m["name"] not in have]
    if need:
        bng.write_materials(f, need)


def densify(P, step=STEP):
    P = np.asarray(P, np.float64)
    out = [P[:1]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(int(np.ceil(np.hypot(*(b - a)) / step)), 1)
        out.append(a + (b - a) * (np.arange(1, n + 1)[:, None] / n))
    return np.concatenate(out)


def strip_tris(P, z, width):
    """Triangles (k, 3, 3) of a flat strip of `width` along P (n, 2) at heights z, facing up."""
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.column_stack([-T[:, 1], T[:, 0]]) * width / 2
    L = np.column_stack([P + N, z])
    R = np.column_stack([P - N, z])
    t = np.stack([R[:-1], R[1:], L[1:], R[:-1], L[1:], L[:-1]], 1).reshape(-1, 3, 3)
    down = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2] < 0
    t[down] = t[down][:, ::-1]
    return t


# v2.7: not the gravel and dirt surfaces, which have no paint: what the orthophoto traced there (light
# stones, puddles, tyre tracks) is left out like paint off the road
UNPAVED_MATS = tuple(m for g in osm_surface.MATS.values() for c, m in g.items() if c in ("gravel", "dirt"))
ROAD_MATS = tuple(m for m in osm_surface.ROAD_MATS + osm_surface.HARD_MATS + ("mp_road_asphalt_fresh", "mp_sidewalk", "mp_island")
                  if m not in UNPAVED_MATS)
CHUNK = 128.0


def road_tops(level_dir, mats=ROAD_MATS):
    """Top faces (k, 3, 3) of the road meshes of the level (art/shapes/roads/road_<tx>_<ty>.dae, the
    origin of each is the middle of its 128 m chunk) with the materials `mats`: read from the files,
    so it works while the level is being built (the scene files are written at the end)."""
    import glob, re
    import patch_release as pr

    def tops(f):
        m = re.search(r"road_([+-]\d+)_([+-]\d+)\.dae$", f)
        if not m:
            return []
        origin = np.array([(int(m.group(1)) + 0.5) * CHUNK, (int(m.group(2)) + 0.5) * CHUNK, 0.0])
        V, N, T, C, parts = pr.read_dae(f)
        Vw = V + origin
        out = []
        for mat, idx in parts:
            if mat not in mats:
                continue
            t = Vw[idx[:, 0].reshape(-1, 3)]
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            up = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12) > 0.5
            out.append(t[up])
        return out
    out = []
    for t in tilepool.pmap(tops, glob.glob(os.path.join(level_dir, "art", "shapes", "roads", "road_*.dae")),
                           tilepool.workers(), chunksize=8, label="road tops"):
        out += t
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


CARRIAGE_MATS = tuple(m for m in osm_surface.ROAD_MATS + ("mp_road_asphalt_fresh",) if m not in UNPAVED_MATS)


def cleaned(d, carriage_tops, painted=None):
    """The paint of network_markings.py redrawn as Swiss markings (markings_clean.py) on the
    carriageways carriage_tops (k, 3, 3), with the junctions and crossings of OSM where available.
    painted: points (n, 2) of the paint built from the panoramas (no OSM crossing is added there)."""
    import markings_clean
    import osm
    ways = nodes = None
    if osm.available():
        ways, nodes = osm.load()
    out = markings_clean.clean(d, markings_clean.Carriage(carriage_tops) if len(carriage_tops) else None,
                               ways, nodes, osm.DRIVE, painted)
    print("network paint cleaned:", out["clean"])
    return out


def standard(d, roads, carriage_tops):
    """The cleaned paint laid from the standard pieces along the AI roads `roads` (markings_std.py, v2.8)."""
    import markings_clean
    import markings_std
    import osm
    ways = osm.load()[0] if osm.available() else None
    out = markings_std.standard(d, markings_std.Roads(roads),
                                markings_clean.Carriage(carriage_tops) if len(carriage_tops) else None, ways, osm.DRIVE)
    print("network paint laid from the standard pieces:", out["standard"])
    return out


def sv_paint_points(level_dir):
    """Points (n, 2) of the paint of the panorama route (art/shapes/roads/markings.dae), if built."""
    f = os.path.join(level_dir, "art", "shapes", "roads", "markings.dae")
    if not os.path.exists(f):
        return None
    import patch_release as pr
    return pr.read_dae(f)[0][:, :2]


def build(level_dir, scene, net=None, tops=None, hint=None, carriage_tops=None, painted=None, clean=True, roads=None):
    """Paint meshes of work/network_markings.json on the road meshes of the level. tops: the top
    faces (k, 3, 3) of the road meshes (default: read from the level's road meshes); hint: heights
    (n,) at points (n, 2) near the road the paint lies on, where faces overlap (default: the profile
    of the network `net`); carriage_tops: the carriageways (default: the road meshes of the level
    with the materials CARRIAGE_MATS); painted: see cleaned(); clean: redraw the paint (v2.7); roads: the AI
    roads of the level (DecalRoad objects): the paint laid from the standard pieces along them (v2.8,
    markings_std.py)."""
    d = load()
    if d is None:
        print("no network markings (network_markings.py): the network stays without paint")
        return
    road_tops_ = road_tops(level_dir) if tops is None else tops
    S = TriSurface(road_tops_)
    if clean:
        if carriage_tops is None:
            carriage_tops = road_tops(level_dir, CARRIAGE_MATS)
        if painted is None:
            painted = sv_paint_points(level_dir)
        d = cleaned(d, carriage_tops, painted)
        if roads:
            d = standard(d, roads, carriage_tops)
    # the profile of the network as the height hint where a road passes under a bridge
    if hint is None and net is not None:
        from scipy.spatial import cKDTree
        kd = cKDTree(np.column_stack([net.x, net.y]))
        hint = lambda P: net.z[kd.query(P)[1]]
    paint_materials(level_dir)
    builders = {}
    stats = {"strips": 0, "strip_m": 0.0, "polygons": 0, "off_road": 0}

    def add(tris, mat):
        c = tris.mean(1)
        keys = np.floor(c[:, :2] / TILE).astype(int)
        for key in {tuple(k) for k in keys.tolist()}:
            m = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
            V = tris[m].reshape(-1, 3)
            builders.setdefault(key, bng.MeshBuilder()).add(mat, V, uvs=V[:, :2],
                                                            normals=np.repeat([[0, 0, 1.0]], len(V), 0))
    for ln in d["lines"]:
        mat = MATS.get(ln["color"], "mp_road_paint")
        for run in ln["runs"]:
            if len(run) < 2:
                continue
            P = densify(run)
            z = S.height(P[:, 0], P[:, 1], "near" if hint else "high", hint(P) if hint else None)
            ok = np.isfinite(z)
            stats["off_road"] += int((~ok).sum())
            e = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
            for a, b in zip(e[::2], e[1::2]):
                if b - a < 2:
                    continue
                add(strip_tris(P[a:b], z[a:b] + LIFT, ln["width"]), mat)
                stats["strips"] += 1
                stats["strip_m"] += float(np.sum(np.hypot(*np.diff(P[a:b], axis=0).T)))
    for pg in d["polygons"]:
        poly = shapely.Polygon(pg["ring"])
        if not poly.is_valid:
            poly = shapely.make_valid(poly)
        for part in getattr(poly, "geoms", [poly]):
            if not isinstance(part, shapely.Polygon) or part.area < 0.05:
                continue
            tri = shapely.constrained_delaunay_triangles(part)
            V = []
            for t in tri.geoms:
                c = np.asarray(t.exterior.coords)[:3]
                if (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0]) < 0:
                    c = c[::-1]
                V.append(c)
            if not V:
                continue
            V = np.concatenate(V)
            z = S.height(V[:, 0], V[:, 1], "near" if hint else "high", hint(V) if hint else None)
            t3 = np.column_stack([V, z + LIFT]).reshape(-1, 3, 3)
            ok = np.isfinite(t3[:, :, 2]).all(1)
            stats["off_road"] += int((~ok).sum())
            if ok.any():
                add(t3[ok], MATS.get(pg["color"], "mp_road_paint"))
                stats["polygons"] += 1
    g = "MissionGroup/roads/markings"
    for (tx, ty), mb in sorted(builders.items()):
        rel = f"art/shapes/roads/markings_net_{tx:+03d}_{ty:+03d}.dae"
        origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
        mb.write_dae(os.path.join(level_dir, rel), name=f"markings_net_{tx}_{ty}", origin=origin)
        scene.add(g, bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", origin, collision=False, decal=False))
    print("network paint: %d strips (%.1f km), %d polygons, %d vertices off the road left out, %d meshes" %
          (stats["strips"], stats["strip_m"] / 1000, stats["polygons"], stats["off_road"], len(builders)))
    return stats


# --------------------------------------------------------------------------------------------------
# Put the redrawn road paint of the network (markings_clean.py) into the built level (v2.7),
# without rebuilding the level.
#
# The paint meshes of the network (art/shapes/roads/markings_net_*.dae and their objects in
# MissionGroup/roads/markings) are built again by markings_net.build from the paint kept in the
# repository (dati/network_markings.json.gz), cleaned by markings_clean.py, on the road meshes of the
# zip: the carriageways for the width of the pedestrian crossings, every top face for the heights,
# and the old paint as the height hint where a road passes under a bridge. The new shapes get the
# detail size of optimize_level.py (v2.5). The paint of the panorama route (markings.dae) and
# everything else is copied as it is (same entries, same dates: the game keeps its converted shapes).
#
# A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish markings
# --------------------------------------------------------------------------------------------------

NET_SHAPE = re.compile(r"art/shapes/roads/markings_net_[-+]\d+_[-+]\d+\.dae$")


def read_items(zi, name):
    return [json.loads(l) for l in zi.read(name).decode("utf-8").splitlines() if l.strip()]


def shape_tris(zi, lv, objs, keep=None):
    """{material: (k, 3, 3) world triangles} of the TSStatic shapes `objs` of the zip."""
    items = []
    for o in objs:
        sn = o.get("shapeName", "")
        if o.get("class") != "TSStatic" or not sn.startswith("/levels/") or keep is not None and not keep(sn):
            continue
        name = sn.lstrip("/")
        if name not in zi.NameToInfo:
            continue
        items.append((name, o.get("position", [0, 0, 0])))

    def read(item):
        V, N, T, C, parts, _ = optimize_level.parse(zi.read(item[0]).decode("utf-8"))
        Vw = V + np.asarray(item[1], np.float64)
        return [(mat, Vw[idx[:, 0]].reshape(-1, 3, 3)) for mat, idx in parts]
    out = {}
    nw = tilepool.workers() if isinstance(zi, bng.LevelFiles) else 1        # an open zip cannot be shared by forks
    for res in tilepool.pmap(read, items, nw, chunksize=2, label="shapes"):
        for mat, t in res:
            out.setdefault(mat, []).append(t)
    return {m: np.concatenate(v) for m, v in out.items()}


def tops_of(surf, keep):
    """The up faces of the materials keep(m) says yes to, (0, 3, 3) when there are none (a zone with paths only)."""
    t = [up_faces(t) for m, t in surf.items() if keep(m)]
    return np.concatenate(t) if t else np.zeros((0, 3, 3))


def up_faces(t):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return t[n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12) > 0.5]


class Collector:
    def __init__(self):
        self.objs = []

    def add(self, path, obj):
        self.objs.append((path, obj))


def markings_step(root):
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    surf = shape_tris(zi, lv, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"))
    tops = np.concatenate([up_faces(t) for m, t in surf.items() if m in ROAD_MATS])
    carriage = np.concatenate([up_faces(t) for m, t in surf.items() if m in CARRIAGE_MATS])
    mk_items = f"{lv}/main/MissionGroup/roads/markings/items.level.json"
    mk = read_items(zi, mk_items)
    old_net = shape_tris(zi, lv, mk, keep=lambda sn: NET_SHAPE.search(sn) is not None)
    old_sv = shape_tris(zi, lv, mk, keep=lambda sn: NET_SHAPE.search(sn) is None)
    sv_pts = np.concatenate([t.reshape(-1, 3) for t in old_sv.values()]) if old_sv else np.zeros((0, 3))
    old_pts = np.concatenate([t.reshape(-1, 3) for t in list(old_net.values()) + list(old_sv.values())])
    # where faces overlap (a road under a bridge) the paint stays at the height it had
    from scipy.spatial import cKDTree
    kd = cKDTree(old_pts[::3, :2])
    hint = lambda P: old_pts[::3, 2][kd.query(np.asarray(P)[:, :2])[1]]
    print("road faces %d (carriageways %d), old paint vertices %d" % (len(tops), len(carriage), len(old_pts)))
    tmp = tempfile.mkdtemp(prefix="magliaso_mk_")
    try:
        col = Collector()
        ai = f"{lv}/main/MissionGroup/AIRoads/items.level.json"
        roads = read_items(zi, ai) if ai in zi.NameToInfo else None
        build(tmp, col, tops=tops, hint=hint, carriage_tops=carriage, painted=sv_pts[:, :2], roads=roads)
        new_files = {}
        for path, o in col.objs:
            rel = o["shapeName"].split(f"/levels/{LEVEL_NAME}/", 1)[1]
            text = open(os.path.join(tmp, *rel.split("/")), encoding="utf-8").read()
            out, _ = optimize_level.optimize_dae([(text, np.zeros(3))], rel.split("art/shapes/", 1)[1])
            new_files[f"{lv}/{rel}"] = (out or text).encode("utf-8")
        parent = next((o["__parent"] for o in mk if "__parent" in o), "markings")
        keep = [o for o in mk if NET_SHAPE.search(o.get("shapeName", "")) is None]
        for _, o in col.objs:
            o = dict(o)
            o["__parent"] = parent
            keep.append(o)
        items = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")
        n_old = sum(1 for n in zi.namelist() if NET_SHAPE.search(n))
        with zi.writer() as zo:
            for i in zi.infolist():
                n = i.filename
                if NET_SHAPE.search(n):
                    continue
                if n == mk_items:
                    zo.writestr(i, items, compress_type=i.compress_type)
                else:
                    zo.keep(i)
            for n, data in sorted(new_files.items()):
                zo.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)
        print("%d network paint shapes (were %d)" % (len(new_files), n_old))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
