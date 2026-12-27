"""Finish step "shore" (2026-12-27): the jetties, mooring posts and boats of a lake front where the laser and the aerial photo have them
(dati/riva_foto.json.gz, measured by shore_scan.py; the idea and the way to find them come from fsdviz by Denys Vitali,
https://github.com/denysvitali/fsdviz, used with the author's permission). Data (c) swisstopo.

What the level has already wins: a jetty or a boat that would stand in one made by hand, or in a pier of the step "lake" (OpenStreetMap),
is left out. A boat needs DEPTH m of water in the LEVEL, whose shore is not exactly the real one (nor has it slips): up to PUSH m it moves out
along its own axis, a ship sideways, else it is left out. The passenger ships at their landing stages are listed in the data by hand ("ships").

Drawn like the piers and boats of water.py, in tiles; nothing here is read by a later step. A second run finds the group and does nothing.
    python shore.py ROOT [REPORT]
"""
import json, math, os, sys, tempfile, time
import numpy as np
import shapely
import bng
import optimize_level
import shore_scan
import water
from config import LEVEL_NAME, local_to_lv95, lv95_to_local
from level_shapes import LevelShapes, Terrain, read_rows, write_files

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "riva_foto.json.gz")
GROUP = "shore"
TILE = 256.0
DRAW = 450.0                     # m, up to which a tile is drawn
DEPTH, PUSH = 0.35, 9.0          # m
TOUCH, BUMP = 0.12, 0.02         # of a boat's surface: more than this in a jetty, or in another boat, and it is not free
DECK_T, POST_W, POST_STEP = 0.2, 0.18, 3.0
HARBOUR = 12.0                   # m round a boat of the level: that harbour is full already, nothing measured is added
TAKEN = 0.3                      # of a jetty's surface: more than this and the level has it already
RED = "mp_shore_red"
PAINT = {water.WHITE: ([0.90, 0.90, 0.88, 1], 0.35), water.BLUE: ([0.08, 0.16, 0.42, 1], 0.6), water.GREY: ([0.62, 0.63, 0.63, 1], 0.7),
         water.BEIGE: ([0.72, 0.66, 0.54, 1], 0.7), water.DARK: ([0.08, 0.08, 0.09, 1], 0.4), water.METAL: ([0.75, 0.76, 0.77, 1], 0.4),
         water.INSIDE: ([0.78, 0.78, 0.76, 1], 0.6), RED: ([0.70, 0.07, 0.06, 1], 0.5), "mp_shore_orange": ([0.72, 0.22, 0.10, 1], 0.7),
         "mp_shore_glass": ([0.05, 0.07, 0.09, 1], 0.15), "mp_shore_wood": ([0.30, 0.25, 0.19, 1], 0.85)}
X = np.array([1.0, 0.0])


def measured(path=DATA):
    """{"piers", "boats", "posts", "ships"} of all the shores, in level coordinates."""
    at = lambda e, n: tuple(float(v) for v in lv95_to_local(e, n))
    e, n = local_to_lv95(0, 0)
    turn = math.atan2(*(np.subtract(at(e + 1000, n), at(e, n))[::-1]))
    out = {"piers": [], "boats": [], "ships": [], "posts": []}
    for d in shore_scan.load(path).values():
        out["piers"] += [{**p, "ring": [at(*q) for q in p["ring"]]} for p in d["piers"]]
        for k in ("boats", "ships"):
            out[k] += [[*at(*b[:2]), b[2] + turn, *b[3:]] for b in d[k]]
        out["posts"] += [[*at(*b[:2]), b[2]] for b in d["posts"]]
    return out


# ---------------------------------------------------------------- what is there
def standing(L, wl, area):
    """The triangles of the level's props near the water, on plan: trees of polygons, (everything, the boats)."""
    out, hulls = [], []
    for s in L.select(lambda s: s.group.startswith("props") or s.group == "buildings"):
        b = L.bounds(s)
        if b is None or b[0][2] > wl + 1.5 or (b[0][:2] > area[2:]).any() or (b[1][:2] < area[:2]).any():
            continue
        for m, T in L.tris(s):
            z, xy = T[:, :, 2], T[:, :, :2]
            k = (z.min(1) < wl + 1.5) & (z.max(1) > wl - 0.1) & (xy.max(1) > area[:2]).all(1) & (xy.min(1) < area[2:]).all(1)
            out.append(T[k][:, :, :2])
            if m.startswith("mp_boat_"):
                hulls.append(out[-1])
    return tree_of(out), tree_of(hulls)


def tree_of(tris):
    T = np.concatenate(tris) if tris else np.zeros((0, 3, 2))
    a, b = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    T = T[np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) > 0.01]
    return shapely.STRtree(shapely.polygons(T))


def taken(tree, poly):
    k = tree.query(poly, predicate="intersects")
    return shapely.union_all(tree.geometries[k]).intersection(poly).area / poly.area if len(k) else 0.0


# ---------------------------------------------------------------- the pieces: [(material, triangles[, uv])]
def jetty(p, wl, ground):
    poly = shapely.Polygon(p["ring"]).buffer(0)
    if poly.geom_type != "Polygon":
        return []
    top = wl + p["z"]
    T = water.prism(poly, top - DECK_T, top)
    up = (np.abs(T[:, :, 2] - top) < 1e-9).all(1)
    c = shapely.get_coordinates(poly.minimum_rotated_rectangle)
    e = max(c[1] - c[0], c[2] - c[1], key=lambda v: np.hypot(*v))
    e = e / np.hypot(*e)
    V = T[up].reshape(-1, 3)[:, :2]
    parts = [("mp_shore_deck", T[up], np.column_stack([V @ e, V @ [-e[1], e[0]]])), ("mp_shore_wood", T[~up])]
    inner = max(shapely.get_parts(poly.buffer(-POST_W)), key=lambda g: g.area, default=None)
    if inner is None or inner.is_empty:
        return parts
    ring = inner.exterior
    s = np.arange(0.0, ring.length - 1.0, POST_STEP)
    Q = shapely.get_coordinates(shapely.line_interpolate_point(ring, s))
    for q, g in zip(Q, ground(Q[:, 0], Q[:, 1])):
        if g < top - DECK_T - 0.1:
            parts.append(("mp_shore_wood", water.box(q, e, (POST_W / 2, POST_W / 2), max(g, wl - 1.5) - 0.2, top - DECK_T)))
    return parts


def kind_of(rgb):
    r, g, b = rgb
    if r > 1.35 * max(g, b):
        return "red"
    return "blue" if b > 1.2 * r else "white" if min(rgb) > 185 else "grey"


def pedalo(L, W):
    """Two white floats, the red body, two seats."""
    b = lambda x, y, hx, hy, z0, z1: water.box(np.array([x, y]), X, (hx, hy), z0, z1)
    return [(water.WHITE, np.concatenate([b(0, s * 0.32 * W, L / 2, 0.16 * W, -0.1, 0.25) for s in (1, -1)])),
            (RED, np.concatenate([b(0.28 * L, 0, 0.18 * L, 0.36 * W, 0.25, 0.7), b(-0.4 * L, 0, 0.08 * L, 0.36 * W, 0.25, 0.65),
                                  *(b(-0.08 * L, s * 0.45 * W, 0.22 * L, 0.04 * W, 0.25, 0.6) for s in (1, -1))])),
            (water.INSIDE, np.concatenate([b(-0.08 * L, 0, 0.24 * L, 0.42 * W, 0.2, 0.3)]
                                          + [b(-0.2 * L, s * 0.2 * W, 0.04 * L, 0.15 * W, 0.3, 0.85) for s in (1, -1)]))]


def ship(L, W):
    """A passenger ship of the lake: white hull with a blue band, saloon with a row of windows, blue roof, wheelhouse, open decks."""
    t = np.array([0, 0.05, 0.16, 0.7, 0.86, 0.95, 1.0])
    y = np.array([0.55, 0.8, 1.0, 1.0, 0.72, 0.34, 0.03]) * W / 2
    x = -L / 2 + t * L
    outline = lambda k, a=0, b=7: shapely.Polygon(np.vstack([np.column_stack([x, k * y])[a:b], np.column_stack([x, -k * y])[a:b][::-1]]))
    b = lambda x0, x1, w, z0, z1: water.box(np.array([(x0 + x1) / 2 * L, 0]), X, ((x1 - x0) / 2 * L, w * W / 2), z0, z1)
    rail = outline(1.0).exterior.buffer(0.04, join_style="mitre")
    posts = shapely.get_coordinates(shapely.line_interpolate_point(outline(0.98).exterior, np.arange(0, outline(0.98).exterior.length, 3.0)))
    seats = [water.box(np.array([u * L, v * W]), X, (0.25, 0.9), 1.75, 2.2) for u in (-0.38, -0.33, -0.28, 0.31, 0.35) for v in (-0.2, 0.2)]
    return [(water.WHITE, np.concatenate([water.prism(outline(0.96), -0.3, 0.75), water.prism(outline(1.0), 1.25, 1.65),
                                          b(-0.2, 0.26, 0.86, 1.7, 2.3), b(-0.2, 0.26, 0.86, 3.3, 3.75),
                                          b(0.13, 0.22, 0.4, 4.0, 4.5), b(0.12, 0.23, 0.44, 5.5, 5.62)])),
            (water.BLUE, np.concatenate([water.prism(outline(0.99), 0.75, 1.25), b(-0.21, 0.27, 0.92, 3.75, 3.9)])),
            ("mp_shore_glass", np.concatenate([b(-0.195, 0.255, 0.84, 2.3, 3.3), b(0.135, 0.215, 0.38, 4.5, 5.5)])),
            ("mp_shore_orange", water.prism(outline(0.95), 1.65, 1.7)),
            (water.METAL, np.concatenate([water.prism(rail, 2.6, 2.66)] + [water.tube(q, 0.03, 1.65, 2.6, 4) for q in posts]
                                         + [water.tube(np.array([0.1 * L, 0.0]), 0.07, 3.9, 7.5, 6)])),
            (water.GREY, np.concatenate(seats))]


def boat(b, i):
    L, W = b[3], b[4]
    k = kind_of(b[5:8])
    if k == "red" and L < 5.5:
        return pedalo(L, W)
    cover = {"red": RED, "blue": water.BLUE, "white": water.WHITE, "grey": water.GREY}[k]
    open_ = k in ("white", "grey") and i % 2
    return water.boat(L, min(W, 0.42 * L), "open" if open_ else "covered", water.GREY if cover == water.WHITE else cover)


def afloat(c, u, L, W, wl, ground, blocked, hulls, trees, out=None):
    """Where a boat floats free, moved out along out (or its axis u) at most PUSH m: (centre, footprint) or None."""
    for d in np.arange(0.0, PUSH + 0.01, 0.5):
        q = c + d * (u if out is None else out)
        fp = water.rect(q, u, (L / 2, W / 2))
        P = np.vstack([shapely.get_coordinates(fp.segmentize(1.0)), q])
        if (ground(P[:, 0], P[:, 1]) < wl - DEPTH).all() and blocked.intersection(fp).area + taken(trees[0], fp) * fp.area < TOUCH * fp.area \
                and hulls.intersection(fp).area + taken(trees[1], fp) * fp.area < BUMP * fp.area:
            return q, fp
    return None


def plan(D, wl, ground, trees):
    """[parts of an object], and the counts."""
    out, rep = [], dict.fromkeys(("jetties", "jetties_there", "posts", "boats", "boats_moved", "boats_there", "boats_left_out", "ships"), 0)
    full = lambda x, y: len(trees[1].query(shapely.Point(x, y), predicate="dwithin", distance=HARBOUR)) > 0
    tree, decks, hulls = trees[0], [], shapely.Polygon()
    for p in D["piers"]:
        poly = shapely.Polygon(p["ring"]).buffer(0)
        c = shapely.get_coordinates(poly.segmentize(1.0))
        if poly.is_empty or taken(tree, poly) > TAKEN or (ground(c[:, 0], c[:, 1]) > wl + p["z"] - 0.05).mean() > 0.8:
            rep["jetties_there"] += 1
            continue
        decks.append(poly)
        out.append(jetty(p, wl, ground))
        rep["jetties"] += 1
    blocked = shapely.union_all(decks) if decks else shapely.Polygon()
    for x, y, a, L, W in D["ships"]:
        u = np.array([math.cos(a), math.sin(a)])
        c, n = np.array([x, y]), np.array([-u[1], u[0]])
        far = ground(*np.array([c + n * W, c - n * W]).T)
        got = afloat(c, u, 0.94 * L, 0.92 * W, wl, ground, shapely.Polygon(), hulls, trees, n if far[0] < far[1] else -n)
        if got:
            out.append(water.place(ship(L, W), got[0], u, wl))
            hulls = hulls.union(got[1])
            rep["ships"] += 1
    for i, b in enumerate(D["boats"]):
        if full(*b[:2]):
            rep["boats_there"] += 1
            continue
        c, u, L = np.array(b[:2]), np.array([math.cos(b[2]), math.sin(b[2])]), b[3]
        ends = np.array([c + u * (L / 2 + 2), c - u * (L / 2 + 2)])
        g = ground(ends[:, 0], ends[:, 1])
        u = u if g[0] < g[1] else -u                          # towards the deeper water
        got = afloat(c, u, L * 0.96, b[4] * 0.92, wl, ground, blocked, hulls, trees)
        if not got:
            rep["boats_left_out"] += 1
            continue
        out.append(water.place(boat(b, i), got[0], -u, wl))       # bow to the land
        hulls = hulls.union(got[1])
        rep["boats"] += 1
        rep["boats_moved"] += bool(np.hypot(*(got[0] - c)) > 0.1)
    for x, y, h in D["posts"]:
        g = float(ground(np.array([x]), np.array([y]))[0])
        q = shapely.Point(x, y).buffer(0.15)
        if g < wl - 0.1 and not full(x, y) and not blocked.intersects(q) and not hulls.intersects(q) and taken(tree, q) < 0.05:
            out.append([("mp_shore_wood", water.tube(np.array([x, y]), 0.11, max(g, wl - 1.5) - 0.2, wl + h, 6))])
            rep["posts"] += 1
    return out, rep


# ---------------------------------------------------------------- the files
def shapes(objects, lv):
    """({file: bytes}, rows): a shape a tile."""
    tiles = {}
    for parts in objects:
        c = np.concatenate([q[1].reshape(-1, 3) for q in parts])[:, :2].mean(0)
        tiles.setdefault(tuple(np.floor(c / TILE).astype(int).tolist()), []).extend(parts)
    files, rows, n = {}, [], 0
    with tempfile.TemporaryDirectory(prefix="shore_") as tmp:
        for (tx, ty), ps in sorted(tiles.items()):
            mb = bng.MeshBuilder()
            for q in ps:
                V = q[1].reshape(-1, 3)
                mb.add(q[0].replace("mp_boat_", "mp_shore_"), V, uvs=q[2] if len(q) > 2 else V[:, :2], normals=bng.flat_normals_soup(V))
            n += mb.triangle_count()
            size = np.linalg.norm(np.ptp(np.concatenate([q[1].reshape(-1, 3) for q in ps]), axis=0))
            origin, name = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0]), f"shore_{tx:+03d}_{ty:+03d}"
            f = os.path.join(tmp, "s.dae")
            mb.write_dae(f, name=name, origin=origin, detail=max(2, int(round(0.5 * size * optimize_level.PIX_K / DRAW))), orient=True)
            files[f"{lv}/art/shapes/{GROUP}/{name}.dae"] = open(f, "rb").read()
            rows.append({**bng.tsstatic(f"/{lv}/art/shapes/{GROUP}/{name}.dae", origin, collision=True), "__parent": GROUP})
        mats = [bng.material("mp_shore_deck", f"/{lv}/art/shapes/{GROUP}/t_shore_planks_b.color.png", roughness=0.85, ground_type="WOOD")]
        mats += [bng.material(m.replace("mp_boat_", "mp_shore_"), base_color=c, roughness=r, double_sided=m == water.INSIDE)
                 for m, (c, r) in PAINT.items()]
        f = os.path.join(tmp, "m.json")
        bng.write_materials(f, mats)
        files[f"{lv}/art/shapes/{GROUP}/{GROUP}.materials.json"] = open(f, "rb").read()
    files[f"{lv}/art/shapes/{GROUP}/t_shore_planks_b.color.png"] = water.plank_texture()
    return files, rows, n


def shore_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    props = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = read_rows(zi, props)
    wl = water.water_level(zi, lv)
    if wl is None or any(o.get("name") == GROUP for o in groups):
        print("shore: no lake here, or the level has it already", flush=True)
        return 0
    from area import here
    ter = Terrain(zi, lv)
    lo, side = np.array([ter.x0, ter.y0]), (ter.n - 1) * ter.sq
    place = lambda q: q["ring"][0] if isinstance(q, dict) else q[:2]
    D = {k: [q for q in v if here(*place(q), r=0.0) and (0 < place(q) - lo).all() and (place(q) - lo < side).all()] for k, v in measured().items()}
    P = np.array([place(q) for v in D.values() for q in v])
    if not len(P):
        print("shore: nothing measured here", flush=True)
        return 0
    L = LevelShapes(zi, lv)
    objects, rep = plan(D, wl, ter.at, standing(L, wl, np.r_[P.min(0) - 60, P.max(0) + 60]))
    files, rows, rep["triangles"] = shapes(objects, lv)
    text = lambda R: ("\n".join(json.dumps(o, separators=(",", ":")) for o in R) + "\n").encode()
    files[props] = text(groups + [{"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"}])
    files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = text(rows)
    write_files(zi, files)
    rep["seconds"] = round(time.time() - t0)
    print("shore:", json.dumps(rep), flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    shore_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
