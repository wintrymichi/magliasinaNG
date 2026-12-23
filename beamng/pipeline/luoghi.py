"""Places of Ticino built from data (v3.5 for the Ticino zones): dati/luoghi_ticino.json, one kind so far.

castle: the castles of Bellinzona. The survey's 3D buildings (swissBUILDINGS3D) hold their real walls, towers and wall
walks, but the house stages plaster them, give them a plinth, gutters and rows of house windows. Inside the polygon of
the place this step takes the building pieces out of the level's shapes and writes them again in one shape:
- every wall in the rubble stone of the level (a two-sided copy of mp_wall_stone: the game's medieval wall; no new texture), the flat tops as stone walks;
- no plinth, no gutters, no windows, except in the `windows` wings (the houses inside the walls), which keep theirs;
- battlements round the flat tops: swallow-tailed merlons (the Ghibelline ones all three castles have), MERLON sizes.
The polygon is drawn by hand and no edge of it says where a wall ends: what goes on outside it (the town walls, the half
of a tower) was left as house plaster, bare tan blocks beside the stone (seen in the game on ti_1_3, 2026-12-23). follow()
adds every wall that touches the castle and is not a house, `more` in the file the parts a gap cuts off.
Tower and wing roofs with a slope stay as the survey has them. Nothing else is guessed: no gates, no slits.

A no-op where no place of the file lies in the build's area (the Malcantone, most zones) and on a level that has the
shape already. Runs before case_auto, which leaves the places alone (areas()).
A finishing step of build_level.py (FINISH "luoghi").
"""
import json, os, time, zipfile
import numpy as np
import shapely
import bng
import case_kit as ck
import da_renato as dr
import facade_relief as fr
from config import LEVEL_NAME, ZONE

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
PLACES = os.path.join(DATI, "luoghi_ticino.json")
SOURCE = "mp_wall_stone"               # the level's masonry (the game's own medieval stone wall)
STONE = "mp_luoghi_stone"              # the same, drawn from both sides: the survey's walls face either way
WALLS = ("bld_plaster", "bld_stone", "bld_ashlar")
DROP = ("bld_plinth", "bld_openings", "bld_openings_lit", "bld_roof_metal", "bld_landmark", "bld_landmark_lit")
STONE_TILE = 3.0                       # m, walls.WALL_TILE
MERLON = {"w": 1.15, "gap": 0.85, "h": 1.45, "d": 0.5, "notch": 0.42, "foot": 0.05}      # m
MIN_EDGE = 1.6                         # m: a shorter edge carries no merlon
HIGHER = 0.8                           # m: no merlon where another piece stands this much higher against the edge
FALSE_OVER = 2.5                       # m over the walk under it: a slab of the model that does not exist (false_above)
GUTTER = 0.7                           # m: metal narrower than this is a gutter or a roof rim, not a top
MIN_TOP = 1.0                          # m2: a smaller flat top is a chimney cap
REACH = 300.0                          # m: how far from the polygon the castle's walls are followed
TOUCH = 0.3                            # m on plan: two pieces of wall this close are one wall
HOUSE = 0.5                            # m on plan: a piece with a window or a plinth this close is a house
FASCIA = 0.4                           # m: a lower triangle is the rim of a roof (roof_details), not a wall
MAX_HOLE = 150.0                       # m2: the inside of a tower belongs to its walls, a courtyard does not
HOUSE_MATS = ("bld_plinth", "bld_openings", "bld_openings_lit", "bld_landmark", "bld_landmark_lit")
SHAPE_DIR = "art/shapes/luoghi"


def places(kind=None):
    """The places of the file that lie in this build's area."""
    if not ZONE or not os.path.exists(PLACES):
        return []
    from area import zone_box
    box, out = zone_box().buffer(100.0), []
    for p in json.load(open(PLACES))["places"]:
        if (kind is None or p["kind"] == kind) and box.intersects(outline(p)):
            out.append(p)
    return out


def outline(place):
    """The place as drawn: poly and the parts apart from it (more)."""
    return shapely.unary_union([shapely.Polygon(q) for q in (place["poly"], *place.get("more", []))])


def areas():
    """Plan polygons case_auto and the like leave alone."""
    return [outline(p).buffer(0.5) for p in places()]


def _union(polys):
    return shapely.unary_union([shapely.Polygon(q) for q in polys]) if polys else shapely.Polygon()


def _uvs(tri):
    from buildings_mesh import wall_uvs
    return wall_uvs(tri) / STONE_TILE


def follow(poly, walls, house):
    """poly and the walls that go on from it: every connected piece of wall outside that touches the castle on plan and at
    its height, one after the other, up to REACH. walls: (k, 3, 3) of the shell; house: (n, 2) corners of the windows and
    plinths: a piece with one of them within HOUSE is a house and stays as it is."""
    from case_auto import components
    C = walls.mean(1)
    walls = walls[shapely.dwithin(poly, shapely.points(C[:, :2]), REACH)] if len(walls) else walls
    if not len(walls):
        return poly
    ins = shapely.contains_xy(poly, *walls.mean(1)[:, :2].T)
    out = walls[~ins & (np.ptp(walls[:, :, 2], axis=1) > FASCIA)]
    if not ins.any() or not len(out):
        return poly
    lab = components(out)
    plan = shapely.linestrings(out[:, [0, 1, 2, 0], :2])
    n = lab.max() + 1
    piece = np.array([shapely.multilinestrings(list(plan[lab == i])) for i in range(n)])
    lo, hi = np.full(n, np.inf), np.full(n, -np.inf)
    np.minimum.at(lo, lab, out[:, :, 2].min(1))
    np.maximum.at(hi, lab, out[:, :, 2].max(1))
    free = np.ones(n, bool)
    house = house[~shapely.contains_xy(poly, house[:, 0], house[:, 1])] if len(house) else house   # the castle's own go
    if len(house):
        free[shapely.STRtree(shapely.points(house)).query(piece, predicate="dwithin", distance=HOUSE)[0]] = False
    a, b = shapely.STRtree(piece).query(piece, predicate="dwithin", distance=TOUCH)
    k = free[a] & free[b] & (lo[a] < hi[b]) & (lo[b] < hi[a])
    nb = [[] for _ in range(n)]
    for i, j in zip(a[k], b[k]):
        nb[i].append(j)
    seed = walls[ins]
    i, j = shapely.STRtree(piece).query(shapely.linestrings(seed[:, [0, 1, 2, 0], :2]), predicate="dwithin", distance=TOUCH)
    k = free[j] & (seed[i][:, :, 2].min(1) < hi[j]) & (seed[i][:, :, 2].max(1) > lo[j])
    todo, got = list(np.unique(j[k])), set(j[k].tolist())
    while todo:
        for q in nb[todo.pop()]:
            if q not in got:
                got.add(q)
                todo.append(q)
    if not got:
        return poly
    # TOUCH round the walls: the triangles of their tops and roofs have their middle there or in the hole between the faces
    u = shapely.unary_union([poly, *shapely.buffer(piece[sorted(got)], TOUCH)])
    hp = shapely.multipoints(house) if len(house) else shapely.MultiPoint()

    def open_(h):
        h = shapely.Polygon(h)
        return h.area > MAX_HOLE or h.intersects(hp)
    return shapely.unary_union([shapely.Polygon(g.exterior, [h for h in g.interiors if open_(h)]) for g in getattr(u, "geoms", [u])])


# ------------------------------------------------------------------ battlements
def merlon(c, t, n, w, d, h, notch, foot):
    """One swallow-tailed merlon: c the middle of its foot, t along the wall, n across. (k, 3, 3) triangles."""
    up = np.array([0, 0, 1.0])
    prof = [(-w / 2, -foot), (w / 2, -foot), (w / 2, h), (0.0, h - notch), (-w / 2, h)]
    F = [c + t * a + up * z + n * d / 2 for a, z in prof]
    B = [c + t * a + up * z - n * d / 2 for a, z in prof]
    out = []
    for i, j, k in ((0, 1, 3), (1, 2, 3), (0, 3, 4)):
        out += [(F[i], F[j], F[k]), (B[i], B[k], B[j])]
    for i, j in ((1, 2), (2, 3), (3, 4), (4, 0)):
        out += [(F[i], B[i], B[j]), (F[i], B[j], F[j])]
    out = np.array(out)
    cen = c + up * h * 0.4                                    # turned out
    nn = np.cross(out[:, 1] - out[:, 0], out[:, 2] - out[:, 0])
    top = np.isin(np.arange(len(out)), (8, 9, 10, 11))        # the notch: up
    flip = np.where(top, nn[:, 2] < 0, np.einsum("ij,ij->i", nn, out.mean(1) - cen) < 0)
    out[flip] = out[flip][:, [0, 2, 1]]
    return out


def flat_tops(tris):
    """[(polygon, triangles)] of the flat tops: the level pieces that touch each other in plan and height."""
    if not len(tris):
        return []
    P = shapely.polygons(np.concatenate([tris[:, :, :2], tris[:, :1, :2]], 1)).copy()
    ok = shapely.area(P) > 1e-3
    tris, P = tris[ok], shapely.buffer(P[ok], 0.03, join_style="mitre")
    lo, hi = tris[:, :, 2].min(1), tris[:, :, 2].max(1)
    a, b = shapely.STRtree(P).query(P, predicate="intersects")
    k = (lo[a] < hi[b] + 0.3) & (lo[b] < hi[a] + 0.3)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n, lab = connected_components(coo_matrix((np.ones(k.sum()), (a[k], b[k])), shape=(len(P),) * 2), directed=False)
    out = []
    for i in range(n):
        u = shapely.unary_union(P[lab == i])
        if u.area >= MIN_TOP:
            out.append((u, tris[lab == i]))
    return out


def _height(tris, x, y):
    """Height of the flat top at (x, y): the plane of the nearest triangle, kept in its range."""
    d = np.hypot(tris[:, :, 0].mean(1) - x, tris[:, :, 1].mean(1) - y)
    P = shapely.polygons(tris[:, :, :2][:, [0, 1, 2, 0]])
    i = int(np.argmin(shapely.distance(P, shapely.Point(x, y)) + d * 1e-4))
    a, b, c = tris[i]
    nn = np.cross(b - a, c - a)
    z = a[2] - (nn[0] * (x - a[0]) + nn[1] * (y - a[1])) / nn[2] if abs(nn[2]) > 1e-6 else a[2]
    return float(np.clip(z, tris[i][:, 2].min(), tris[i][:, 2].max()))


def battlements(flat, others, plain, m=MERLON):
    """Merlons round the flat tops. others: (k, 3, 3) of every top and roof (for what stands higher)."""
    OP = shapely.polygons(others[:, :, :2][:, [0, 1, 2, 0]]) if len(others) else np.zeros(0, object)
    oz = others[:, :, 2].max(1) if len(others) else np.zeros(0)
    tree = shapely.STRtree(OP) if len(others) else None
    out, seen = [], []
    for poly, tris in flat_tops(flat):
        for g in getattr(poly, "geoms", [poly]):
            for ring in (g.exterior, *g.interiors):
                R = np.array(ring.simplify(0.15).coords)
                for a, b in zip(R[:-1], R[1:]):
                    L = float(np.hypot(*(b - a)))
                    if L < MIN_EDGE:
                        continue
                    t = (b - a) / L
                    n = np.array([-t[1], t[0]])
                    mid = (a + b) / 2
                    if not g.contains(shapely.Point(*(mid + n * 0.08))):
                        n = -n                                # n points to the inside of the top
                    k = max(1, int((L + m["gap"]) // (m["w"] + m["gap"])))
                    for i in range(k):
                        c = a + t * L * (i + 0.5) / k
                        q = c + n * m["d"] / 2
                        if plain.contains(shapely.Point(*q)):
                            continue
                        if seen and np.min(np.hypot(*(np.array(seen) - q).T)) < 0.8 * m["w"]:
                            continue                          # a wall thinner than two merlons: one row
                        z = _height(tris, *q)
                        if tree is not None:
                            near = tree.query(shapely.Point(*(c - n * 0.25)), predicate="dwithin", distance=0.3)
                            if len(near) and oz[near].max() > z + HIGHER:
                                continue
                        seen.append(q)
                        out.append(merlon(np.array([*q, z]), np.array([*t, 0.0]), np.array([*n, 0.0]), m["w"], m["d"], m["h"],
                                          m["notch"], m["foot"]))
    return out


# ------------------------------------------------------------------ one castle
def castle(place, soup):
    """soup: {material: [(tris (k,3,3), uvs (k,3,2), colours (k,3,4))]} of the shell inside the polygon -> (Mesh, counts)."""
    keep = _union(place.get("windows"))
    plain = _union(place.get("plain")).union(keep)
    M = dr.Mesh()
    count = {"merlons": 0, "openings_dropped": 0}

    def add(mat, tri, uv, col):
        if not len(tri):
            return
        V = tri.reshape(-1, 3)
        D = M.parts.setdefault(mat, ([], [], [], []))
        N = bng.flat_normals_soup(V).reshape(-1, 3, 3)
        D[0].extend(tri)
        D[1].extend(N)
        D[2].extend(np.asarray(uv, float).reshape(-1, 3, 2))
        D[3].extend(np.asarray(col, float).reshape(-1, 3, 4))

    if "bld_roof_metal" in soup:                              # metal roofs are tops like the gravel ones, gutters are not
        tri = np.concatenate([t for t, _, _ in soup["bld_roof_metal"]])
        nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        tri = tri[nn[:, 2] > 0.5 * np.linalg.norm(nn, axis=1)]
        wide = [t for poly, t in flat_tops(tri) if not poly.buffer(-GUTTER / 2).is_empty]
        C = np.concatenate(wide).mean(1) if wide else np.zeros((0, 3))
        k = ~shapely.contains_xy(keep, C[:, 0], C[:, 1]) if len(C) else np.zeros(0, bool)
        if k.any():
            t = np.concatenate(wide)[k]
            soup = {**soup, "bld_roof_flat": [*soup.get("bld_roof_flat", []), (t, np.zeros((len(t), 3, 2)), np.ones((len(t), 3, 4)))]}
    false = _union(place.get("false_above"))
    # a walk that climbs is a pitched roof of the survey (coppi, tegole...): flat tops alone left the slab's west end
    # standing, a 30 m stump over the road (ti_1_3, 2026-12-23)
    walks = np.concatenate([t for m, L in soup.items() if m.startswith("bld_roof_") for t, _, _ in L] or [np.zeros((0, 3, 3))])
    walks = walks[np.abs(np.cross(walks[:, 1] - walks[:, 0], walks[:, 2] - walks[:, 0])[:, 2]) > 1e-3]      # no upright rims
    walks = walks[shapely.contains_xy(false, *walks.mean(1)[:, :2].T)] if len(walks) and not false.is_empty else walks[:0]
    WP = shapely.polygons(walks[:, :, :2][:, [0, 1, 2, 0]]) if len(walks) else None

    def real(tri):
        """Which wall triangles are not part of a slab standing over the walk (false_above)."""
        ok = np.ones(len(tri), bool)
        if WP is None:
            return ok
        C = tri.mean(1)
        for i in np.nonzero(shapely.contains_xy(false, C[:, 0], C[:, 1]))[0]:
            for x, y, z in tri[i]:                            # each corner against the walk beside it
                d = shapely.distance(WP, shapely.Point(x, y))
                if d.min() < 3.0 and z > max(_height(walks[[j]], x, y) for j in np.nonzero(d < d.min() + 0.05)[0]) + FALSE_OVER:
                    ok[i] = False
        return ok

    def stone(tri):
        add(STONE, tri, _uvs(tri), np.ones((len(tri) * 3, 4)))

    flat, tops = [], []
    for mat, L in soup.items():
        for tri, uv, col in L:
            C = tri.mean(1)
            inside = shapely.contains_xy(keep, C[:, 0], C[:, 1]) if not keep.is_empty else np.zeros(len(C), bool)
            if mat in WALLS:
                ok = real(tri)
                count["false_dropped"] = count.get("false_dropped", 0) + int((~ok).sum())
                stone(tri[ok])
            elif mat in DROP:
                count["openings_dropped"] += int((~inside).sum()) if "openings" in mat else 0
                add(mat, tri[inside], uv[inside], col[inside])
            elif mat == "bld_roof_flat":
                nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                up = nn[:, 2] > 0.5 * np.linalg.norm(nn, axis=1)
                V = tri.reshape(-1, 3)
                add(STONE, tri, V[:, :2] / STONE_TILE, np.ones((len(V), 4)))
                flat.append(tri[up & ~inside])
                tops.append(tri[up])
            else:
                add(mat, tri, uv, col)
                tops.append(tri)
    flat = np.concatenate(flat) if flat else np.zeros((0, 3, 3))
    tops = np.concatenate(tops) if tops else np.zeros((0, 3, 3))
    for tri in battlements(flat, tops, plain):
        count["merlons"] += 1
        stone(tri)
    return M, count


def stone_material(zi, lv):
    """The materials file of the places: the level's SOURCE with two sides."""
    from buildings_mesh import WALL_TWO_SIDED
    for f in zi.namelist():
        if f.startswith(f"{lv}/art/") and f.endswith("materials.json"):
            d = json.loads(zi.read(f))
            if SOURCE in d:
                return {STONE: {**d[SOURCE], "name": STONE, "mapTo": STONE, "persistentId": bng.pid(), **WALL_TWO_SIDED}}
    raise RuntimeError(f"luoghi: the level has no material {SOURCE}")


# ------------------------------------------------------------------ the step
def luoghi_step(root, report=None):
    t0 = time.time()
    todo = places("castle")
    if not todo:
        print("luoghi: no place of dati/luoghi_ticino.json here, nothing done", flush=True)
        return 0
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/buildings/luoghi/items.level.json"
    if gi in zi.NameToInfo:
        print("luoghi: the level has the places already, nothing done", flush=True)
        return 0
    main_items = f"{lv}/main/MissionGroup/buildings/items.level.json"
    P = [outline(p) for p in todo]
    walls, house = [], []
    K = [_union(p.get("windows")) for p in todo]
    soups = [{} for _ in todo]
    for l in zi.read(main_items).decode("utf-8").splitlines():     # the walls that go on outside the polygons
        o = json.loads(l) if l.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        pos = np.asarray(o.get("position", [0, 0, 0]), float)
        if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo \
                or any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0])[1:4]) \
                or not any(p.distance(shapely.Point(pos[:2])) < 800.0 for p in P):
            continue
        V, _, _, _, parts, _ = fr.parse_near(zi.read(sn).decode("utf-8"))
        for m, ix in parts:
            if m in WALLS:
                walls.append((V + pos)[ix[:, 0]].reshape(-1, 3, 3))
            elif m in HOUSE_MATS:
                house.append((V + pos)[ix[:, 0], :2])
    walls = np.concatenate(walls) if walls else np.zeros((0, 3, 3))
    house = np.concatenate(house) if house else np.zeros((0, 2))
    drawn = P
    P = [follow(p, walls, house) for p in P]
    for place, p, q in zip(todo, drawn, P):
        print("luoghi: %s: %.0f m2 drawn, %.0f m2 with the walls that go on" % (place["name"], p.area, q.area), flush=True)
    new_files, removed = {}, 0
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/buildings/" not in f:
            continue
        rows, dirty = [], False
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo \
                    or any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0])[1:4]):
                rows.append(l)
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if not any(p.distance(shapely.Point(pos[:2])) < 800.0 for p in P):
                rows.append(l)
                continue
            s = zi.read(sn).decode("utf-8")
            V, N, T, C, parts, _ = fr.parse_near(s)
            W = V + pos
            if not any(shapely.contains_xy(p, W[:, 0], W[:, 1]).any() for p in P):
                rows.append(l)
                continue
            shell = f == main_items
            if shell:
                for m, ix in parts:
                    tri = W[ix[:, 0]].reshape(-1, 3, 3)
                    c = tri.mean(1)
                    # parse's order of a corner: position, normal, uv, (colour)
                    uv = T[ix[:, 2]].reshape(-1, 3, 2)
                    col = (C[ix[:, 3]] if C is not None and ix.shape[1] > 3 else np.ones((len(ix), 4))).reshape(-1, 3, 4)
                    for p, soup in zip(P, soups):
                        k = shapely.contains_xy(p, c[:, 0], c[:, 1])
                        if k.any():
                            soup.setdefault(m, []).append((tri[k], uv[k], col[k]))

            def cut(c, shell=shell):
                r = np.zeros(len(c), bool)
                for p, w in zip(P, K):
                    r |= shapely.contains_xy(p, c[:, 0], c[:, 1]) & (shell | ~shapely.contains_xy(w, c[:, 0], c[:, 1]))
                return r

            s2, nrem, _ = dr.rewrite_dae(s, pos, cut)
            if nrem:
                removed += nrem
                if "<triangles" not in s2:
                    dirty = True                             # nothing left: the object goes
                    continue
                new_files[sn] = s2.encode("utf-8")
            rows.append(l)
        if dirty:
            new_files[f] = ("\n".join(rows) + "\n").encode("utf-8")
    stats, items = {"removed": removed}, []
    for place, soup in zip(todo, soups):
        if not soup:
            print(f"luoghi: {place['name']}: no building of the survey in its polygon", flush=True)
            continue
        M, count = castle(place, soup)
        V = np.concatenate([np.concatenate(D[0]) for D in M.parts.values()])
        origin = np.array([*np.round(V[:, :2].mean(0), 1), round(float(V[:, 2].min()), 1)])
        mb = ck._rename(M, "luoghi").builder(origin)
        sp = f"{lv}/{SHAPE_DIR}/{place['name']}.dae"
        tmp = os.path.join(os.environ.get("TEMP", "/tmp"), f"luoghi_{os.getpid()}.dae")
        mb.write_dae(tmp, name=place["name"], origin=origin, detail=2, orient=False)
        new_files[sp] = open(tmp, "rb").read()
        os.remove(tmp)
        o = bng.tsstatic("/" + sp, origin, collision=True)
        o["__parent"] = "luoghi"
        items.append(o)
        count["triangles"] = mb.triangle_count()
        count["triangles_before"] = sum(len(t) for L in soup.values() for t, _, _ in L)
        stats[place["name"]] = count
        print(f"luoghi: {place['name']}: {count}", flush=True)
    if items:
        new_files[f"{lv}/{SHAPE_DIR}/main.materials.json"] = json.dumps(stone_material(zi, lv), indent=1).encode("utf-8")
        rows = [l for l in new_files.get(main_items, zi.read(main_items)).decode("utf-8").splitlines() if l.strip()]
        rows.append(json.dumps({"name": "luoghi", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"},
                               separators=(",", ":")))
        new_files[main_items] = ("\n".join(rows) + "\n").encode("utf-8")
        new_files[gi] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new_files:
                    zo.writestr(inf, new_files.pop(inf.filename))
                else:
                    zo.keep(inf)
            now = time.localtime()[:6]
            for name, data in sorted(new_files.items()):
                zo.writestr(zipfile.ZipInfo(name, now), data)
    print("luoghi: %d places, %.0f s" % (len(items), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(luoghi_step(sys.argv[1]))
