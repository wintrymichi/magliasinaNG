"""Render distances of the hand-made shapes and of the shapes merged over the whole map (optimisation round 2026-12-21).

The game draws a shape until it covers fewer pixels than the size of its last detail level: about
radius * PIX_K / size metres from its centre. The steps that came after lod.py wrote about 170 shapes with size 2: a
restaurant's chairs (radius 20 m) were drawn to 10 km, and the shapes merged over the whole map (signs, poles, osm
props, roundabouts, radius 5-7 km) were always drawn, every one of their materials a draw call wherever the car was. The
opposite fault was there too: a distance to the CENTRE of a 380 m tile lets the things in its corner vanish next to the
car (house_extras: drawn to 350 m, tiles of up to 375 m radius), and stop_paint, one shape over the whole map
culled at 400 m from its centre, showed only near the middle of the map.

This step, on a level of compiled shapes (.cdae):
- SPLIT: a shape wider than SPAN is cut into pieces on a TILE m grid of the world (128, 192 and 256 m gave the same
  955 +- 5 primitives in view; 256 m makes the fewest shapes). What stands together (mesh parts
  joined by shared corners, then parts less than GAP m apart: a sign and its pole) is never cut. Each piece has its own
  shape with its origin at its centre (so a distance to the origin or to the centre is the same number); material,
  uv, normal, colour, winding, and the TSStatic's fields (collision type, decals, night light) stay.
- CULL: the distance of a piece comes from the size of its biggest thing (sqrt of the product of its two largest
  sides): it goes when that covers PX pixels, inside the limits of its kind (RULES). The piece's radius is added, so no
  part of it goes nearer than that.
- LEVELS: shapes without collision drop their smaller things earlier (LEVEL_AT). Shapes a car can hit keep one level:
  which level "Visible Mesh Final" collides with is not documented.
- RETUNE: the tiles whose corner vanishes nearer than NEAR_MIN are drawn a little farther (only the detail size
  changes).
- PAINT: the road paint (flat, on the asphalt) casts no shadow, as the wear overlays do already.
Not touched: buildings/bld, case_auto, roof relief, vineyards, backdrop; the pipeline's other tiles.
Idempotent: it writes art/perf_distance.json and does nothing on a level that has it.

estimate(census, lv): shapes, primitives and triangles inside a 70 degree view at VIEWS road viewpoints.
"""
import glob, json, math, os, re, struct, sys, time, uuid
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import cdae
from config import LEVEL_NAME
from lite import items_files, levels, rel_shape, write

PIX_K = 1000.0          # = optimize_level.PIX_K
PX = 3.0                # pixels the biggest thing of a piece covers when it goes
TILE = 256.0            # m
SPAN = 200.0            # m: a shape no wider stays whole
GAP = 4.0               # m: parts nearer than this stay in one piece
THING = 0.75            # m: parts nearer than this are one thing (the leaves of a bush, a table and its chairs)
LEVEL_AT = (350.0, 700.0, 1400.0)     # m: from here only the things that still cover PX pixels
LEVEL_SAVE = 0.2        # a level must save this part of the triangles of the one before
MIN_SIZE = 1            # px, the smallest detail size: only a piece of a few metres that has to be seen far gets it (a
                        # small roundabout, a delineator). Every other shape of the level ends at 2 or more; if the game
                        # took 1 for 2, such a piece would go at half the distance, nothing worse
MARK = "art/perf_distance.json"
# the tiles of the pipeline (they have distances of their own) and the shapes of the models step
SKIP = re.compile(r"(buildings/(bld|case_auto|relief|details|extras)|roads/(road_|sidewalks|islands|markings|parking|"
                  r"yard)|terrain_skin|vineyards|backdrop|water|walls|railway|fences|lake/|guardrails|trees|"
                  r"groundcover|photo_details|props/(roadside|shopfronts|street_life|radars))")
# path -> (nearest, farthest) distance (m) at which a thing of it may go
RULES = [(r"roads/roundabout", 3400.0, 3400.0),     # driven on: a road tile goes 3031 m from its centre, radius 306
         (r"roads/stop_paint", 400.0, 400.0),       # the distance lod.py wanted
         (r"signs/|props/props_signs", 400.0, 500.0),
         (r"props/cartelloni", 800.0, 1500.0),
         (r"landmarks/cableway_ropes", 1500.0, 1500.0),       # a few cm thick
         (r"landmarks/", 1000.0, 6000.0),           # pylons and the summit station stand on the skyline
         (r"props/props_", 350.0, 2000.0)]
DECOR = (350.0, 3000.0)                             # TSStatics without collision
BODY = (800.0, 3000.0)                              # with collision; 3000 m = the buildings of the pipeline (bld)
NEAR_MIN = [(r"photo_details/guideposts", 150.0), (r"roads/parking_paint", 200.0), (r"roads/yard_wear", 150.0),
            (r"roads/markings_net", 250.0), (r"buildings/extras/", 150.0), (r"buildings/details/house_details", 200.0),
            (r"props/shopfronts/", 200.0), (r"props/roadside_", 200.0), (r"railway/catenary_wires", 200.0),
            # the small tiles of the terrain skin had the big ones' detail sizes (radius 0.75 m: drawn to 2 m only)
            (r"terrain_skin/skin_", 300.0),
            # a few cm of window frames, 1.6 M triangles in the tiles under 150 m: only the distance at which it shows
            (r"buildings/relief/relief_f_", 60.0)]
NO_SHADOW = ("mp_road_paint", "mp_road_paint_yellow")


# --- geometry --------------------------------------------------------------------------------------------------------
def parts_of(P, T, gap):
    """Label of every triangle: triangles that share a corner position (1 mm), and corners less than `gap` m apart, are
    one part."""
    used = np.unique(T)
    _, inv = np.unique(np.round(P[used] * 1000).astype(np.int64), axis=0, return_inverse=True)
    w = np.zeros(len(P), np.int64)
    w[used] = inv.ravel()
    n = int(w.max()) + 1
    G = w[T]
    a, b = [G[:, 0], G[:, 1]], [G[:, 1], G[:, 2]]
    # one corner per cell of gap/4: the pairs stay few; a pair is within `gap` give or take a cell
    _, first, cell = np.unique(np.floor(P[used] / (gap / 4)).astype(np.int64), axis=0, return_index=True,
                               return_inverse=True)
    a.append(w[used])
    b.append(w[used[first]][cell.ravel()])
    Q = used[first]
    pairs = cKDTree(P[Q]).query_pairs(gap, output_type="ndarray")
    if len(pairs):
        a.append(w[Q[pairs[:, 0]]])
        b.append(w[Q[pairs[:, 1]]])
    a, b = np.concatenate(a), np.concatenate(b)
    _, lab = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(n, n)), directed=False)
    return np.unique(lab[G[:, 0]], return_inverse=True)[1].ravel()


def part_boxes(P, T, lab):
    n = int(lab.max()) + 1
    lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    for k in range(3):
        np.minimum.at(lo, lab, P[T[:, k]])
        np.maximum.at(hi, lab, P[T[:, k]])
    return lo, hi


def rule(rel, solid):
    for p, a, b in RULES:
        if re.match(p, rel):
            return a, b
    return BODY if solid else DECOR


def size_at(radius, dist):
    """Detail size that draws a shape of this radius to `dist` m from its centre, rounded to the farther side."""
    return max(MIN_SIZE, int(math.floor(radius * PIX_K / dist)))


def build(P, T, TM, N, U, C, mats, name, solid, lim):
    """One piece: (bytes, its centre, facts)."""
    used = np.unique(T)
    lo, hi = P[used].min(0), P[used].max(0)
    c = np.round((lo + hi) * 2.0) / 4.0             # on a 25 cm grid: exact in float32
    lab = parts_of(P, T, THING)
    a, b = part_boxes(P, T, lab)
    s = np.sort(b - a, axis=1)
    dist = np.clip(np.sqrt(s[:, 1] * s[:, 2]) * PIX_K / PX, *lim)[lab]
    # radius as cdae writes it: half the diagonal of the box
    keep, det, r0 = np.ones(len(T), bool), [], 0.5 * float(np.linalg.norm(hi - lo))
    cuts = [] if solid else [d for d in LEVEL_AT if lim[0] <= d < dist.max()]
    starts = []
    for d in cuts:
        k = dist > d
        if k.sum() <= (1 - LEVEL_SAVE) * keep.sum():
            starts.append((d, k))
            keep = k
    runs, prev = [], np.ones(len(T), bool)
    for d, k in starts:
        runs.append((d, prev))
        prev = k
    runs.append((float(dist[prev].max()), prev))
    last = None
    for d, k in reversed(runs):                     # coarsest first: sizes must rise strictly
        sz = size_at(r0, d + r0)
        if last is not None:
            sz = max(sz, last + 1)
        last = sz
        u, inv = np.unique(T[k], return_inverse=True)
        det.append((float(sz), dict(positions=P[u] - c, tris=inv.reshape(-1, 3), tri_materials=TM[k], normals=N[u],
                                    uvs=np.stack([U[u, 0].astype(np.float64), 1.0 - U[u, 1].astype(np.float64)], 1),
                                    colors=None if C is None else C[u])))
    det.reverse()
    smallest = min(z for z, _ in det)
    data = cdae.encode_details(det, mats, object_name=name, smallest=smallest)
    return data, c, dict(tris=[int(len(x["tris"])) for _, x in det], sizes=[z for z, _ in det], radius=round(r0, 2),
                         drawn_to=round(r0 * PIX_K / smallest),
                         pixels=round(float(np.sqrt(s[:, 1] * s[:, 2]).max()) * smallest / r0, 1))


def split(path, rel, pos, solid):
    """[(suffix, bytes, centre, facts)] of the pieces of one shape."""
    d = cdae.read(path)
    lv = levels(d)
    if len(lv) != 1:
        raise ValueError(f"{rel}: {len(lv)} drawn levels, expected one")
    _, P, T, TM, N, U, C = lv[0]
    T = T[:, ::-1]                      # stored clockwise; the writer takes counter-clockwise and turns it round
    lim, name = rule(rel, solid), d["names"][0]
    mats = [m["name"] for m in d["materials"]]
    u = np.unique(T)
    ext = np.ptp(P[u], axis=0)
    if max(ext[0], ext[1]) <= SPAN:
        groups = [("", np.ones(len(T), bool))]
    else:
        lab = parts_of(P, T, GAP)
        lo, hi = part_boxes(P, T, lab)
        if re.match(r"landmarks/cableway_ropes", rel):      # one rope over 2.6 km: cut between its triangles
            mid = P[T].mean(1)
        else:
            mid = ((lo + hi) / 2)[lab]
        cell = np.floor((mid[:, :2] + pos[:2]) / TILE).astype(np.int64)
        cells, k = np.unique(cell, axis=0, return_inverse=True)
        groups = [(f"_t{x:+04d}_{y:+04d}", k.ravel() == i) for i, (x, y) in enumerate(cells)]
    out = []
    for suf, m in groups:
        # only the materials a piece uses: the engine makes an instance of every one it lists
        um, tm = np.unique(TM[m], return_inverse=True)
        out.append((suf,) + build(P, T[m], tm.ravel(), N, U, C, [mats[i] for i in um], name, solid, lim))
    return out, len(T)


def set_last_size(path, new):
    """The same file with another size of its last drawn detail (and smallestVisibleSize): every other byte stays."""
    with open(path, "rb") as f:
        b = f.read()
    d = cdae.decode(b)
    hs = struct.unpack_from("<I", b, 4)[0]
    start = 8 + hs
    _, i = cdae.unpack_one(b, start)
    n, sz, blob = d["details"]
    sizes = np.frombuffer(blob, "<f4").reshape(n, -1)[:, 3]
    drawn = np.flatnonzero(sizes >= 0)
    k = int(drawn[np.argmin(sizes[drawn])])
    nb = bytearray(blob)
    struct.pack_into("<f", nb, k * sz + 12, float(new))
    body = b[i:]
    if body.count(blob) != 1:
        raise ValueError(f"{path}: details not found once")
    body = cdae.packb(float(new)) + body.replace(blob, bytes(nb))
    head = cdae.packb(dict(d["header"], bodysize=len(body)))
    write(path, struct.pack("<II", d["version"], len(head)) + head + body)


# --- the step --------------------------------------------------------------------------------------------------------
def distance_step(root, report=None, workers=1):
    """workers: kept for the build's common signature; the step is short and runs in one process."""
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(f"{lv}/{MARK}"):
        print("distance: this level has it already", flush=True)
        return {}
    st = dict(split={}, retuned={}, kept=0, triangles_in=0, triangles_out=0, statics_in=0, statics_out=0)
    done, gone, tuned = {}, set(), {}
    outputs = []
    for f in items_files(lv):
        with open(f) as fi:
            lines = [l for l in fi if l.strip()]
        out, changed = [], False
        for l in lines:
            o = json.loads(l) if '"TSStatic"' in l else {}
            rel = rel_shape(o) if o.get("class") == "TSStatic" else None
            if rel is None or f"/{LEVEL_NAME}/art/shapes/" not in o["shapeName"] or not rel.endswith(".cdae") \
                    or rel.endswith("_col.cdae"):
                out.append(l)
                continue
            path = f"{lv}/art/shapes/{rel}"
            near = next((x for p, x in NEAR_MIN if re.match(p, rel)), None)
            if near is not None:
                if rel not in tuned:
                    tuned[rel] = 1
                    d = cdae.read(path)
                    r, s = d["radius"], d["smallestVisibleSize"]
                    if r * PIX_K / s - r < near:
                        new = size_at(r, near + r)
                        if new < s:
                            set_last_size(path, new)
                            st["retuned"][rel] = [s, new, round(r, 1)]
                out.append(l)
                continue
            if SKIP.match(rel):
                out.append(l)
                continue
            if "rotationMatrix" in o or "scale" in o:
                raise ValueError(f"{rel}: turned or scaled, not expected")
            solid = o.get("collisionType", "None") != "None"
            pos = np.asarray(o["position"], np.float64)
            if rel not in done:
                pieces, ntri = split(path, rel, pos, solid)
                facts = []
                for suf, data, c, fact in pieces:
                    write(path[:-5] + suf + ".cdae", data)
                    facts.append((suf, c, fact))
                if pieces[0][0]:
                    gone.add(path)
                done[rel] = facts
                st["triangles_in"] += ntri
                st["triangles_out"] += sum(x[2]["tris"][0] for x in facts)
                st["split"][rel] = [dict(x[2], piece=x[0]) for x in facts]
            st["statics_in"] += 1
            for suf, c, fact in done[rel]:
                n = dict(o, shapeName=o["shapeName"][:-5] + suf + ".cdae",
                         position=[round(float(v), 6) for v in pos + c])
                if suf:
                    n.pop("name", None)
                    n["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, n["shapeName"] + str(n["position"])))
                out.append(json.dumps(n, separators=(",", ":")) + "\n")
                st["statics_out"] += 1
            changed = True
        if changed:
            outputs.append((f, "".join(x if x.endswith("\n") else x + "\n" for x in out)))
    for f, text in outputs:                         # the json last: a stop half way leaves a level that still loads
        write(f, text.encode())
    for p in sorted(gone):
        os.remove(p)

    for f in sorted(glob.glob(f"{lv}/art/**/*.materials.json", recursive=True)):
        with open(f) as fi:
            m = json.load(fi)
        hit = [k for k in NO_SHADOW if k in m and m[k].get("castShadows") is not False]
        if hit:
            for k in hit:
                m[k]["castShadows"] = False
            write(f, json.dumps(m, indent=1).encode())
            st.setdefault("no_shadow", []).extend(hit)
    write(f"{lv}/{MARK}", json.dumps(st).encode())          # without the time: two runs give the same files
    st["seconds"] = round(time.time() - t0)
    if report:
        with open(report, "w") as fo:
            json.dump(st, fo, indent=1)
    print(f"distance: {len(done)} shapes / {st['statics_in']} statics -> {st['statics_out']}, triangles "
          f"{st['triangles_in']:,} -> {st['triangles_out']:,}, {len(st['retuned'])} tiles retuned, "
          f"no shadow {st.get('no_shadow')} ({st['seconds']} s)", flush=True)
    return st


# --- estimate --------------------------------------------------------------------------------------------------------
VIEWS = ("spawn_magliaso", "spawn_caslano", "spawn_ponte_tresa", "spawn_agno", "spawn_bioggio", "spawn_pura",
         "spawn_novaggio", "spawn_cademario", "spawn_sessa")
FOV = 70.0


def shape_facts(path):
    d = cdae.read(path)
    n = d["details"][0]
    det = np.frombuffer(d["details"][2], "<i4").reshape(n, 13)
    sizes = np.frombuffer(d["details"][2], "<f4").reshape(n, 13)[:, 3]
    obj = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
    L = []
    for k in range(n):
        ms = [d["meshes"][o[2] + det[k, 2]] for o in obj if det[k, 2] < o[1]]
        ms = [m for m in ms if m["type"] == 0]
        L.append([float(sizes[k]), sum(m["indices"][0] // 3 for m in ms), sum(m["verts"][0] for m in ms),
                  sum(m["primitives"][0] for m in ms)])
    return dict(levels=L, radius=d["radius"], center=d["center"])


def estimate(lv, census, changed=None):
    """{view: shapes, primitives, triangles} of the .cdae TSStatics inside the view: camera 2 m over the spawn point,
    looking both ways along the nearest AI road (the mean of the two). No occlusion, forest, terrain or shadow pass."""
    changed, S, views, obs, roads = changed or set(), dict(census), {}, [], []
    for f in items_files(lv):
        with open(f) as fi:
            for l in fi:
                if not l.strip():
                    continue
                o = json.loads(l)
                if o.get("class") == "SpawnSphere" and o.get("name") in VIEWS:
                    views[o["name"]] = np.asarray(o["position"], float) + [0, 0, 2]
                elif o.get("class") == "DecalRoad":
                    q = np.asarray([n[:3] for n in o["nodes"]], float)
                    if len(q) > 1:
                        roads.append(np.column_stack([q[:-1], q[1:] - q[:-1]]))
                elif o.get("class") == "TSStatic" and str(o["shapeName"]).endswith(".cdae"):
                    r = "art/shapes/" + rel_shape(o)
                    if r not in S or r in changed:
                        S[r] = shape_facts(f"{lv}/{r}")
                        changed.discard(r)
                    s = S[r]
                    dl = sorted([x for x in s["levels"] if x[0] >= 0 and x[1]], key=lambda x: -x[0])
                    if dl:
                        c = np.asarray(s["center"], float)
                        if "rotationMatrix" in o:
                            c = c @ np.asarray(o["rotationMatrix"], float).reshape(3, 3)
                        obs.append((np.asarray(o["position"], float) + c * np.asarray(o.get("scale", [1, 1, 1]), float),
                                    s["radius"], dl, r))
    roads = np.concatenate(roads)
    C, R = np.array([o[0] for o in obs]), np.array([o[1] for o in obs])
    out, half = {}, math.radians(FOV / 2)
    for v in VIEWS:
        p = views[v]
        q = roads[np.argmin(((roads[:, :2] - p[:2]) ** 2).sum(1))]
        a0 = math.atan2(q[4], q[3])
        dist = np.linalg.norm(C - p, axis=1)
        tot, grp = np.zeros(4), {}
        for a in (a0, a0 + math.pi):
            D = C[:, :2] - p[:2]
            x, y = D @ [math.cos(a), math.sin(a)], D @ [-math.sin(a), math.cos(a)]
            m = (x > -R) & (x * math.sin(half) - np.abs(y) * math.cos(half) > -R) & (dist - R < 12000)
            for i in np.flatnonzero(m):
                px = R[i] * PIX_K / max(dist[i], 0.01)
                t = next((z for z in obs[i][2] if z[0] <= px), None)
                if t is None:
                    continue
                w = np.array([1, t[3], t[1], t[1] if dist[i] > 500 and t is obs[i][2][-1] else 0]) / 2.0
                tot += w
                g = re.sub(r"_t?[-+]\d+.*|_m\d.*|_?\d+.*|\.cdae", "", obs[i][3][11:])
                grp[g] = grp.get(g, 0) + w
        out[v] = dict(shapes=float(tot[0]), prims=float(tot[1]), tris=float(tot[2]),
                      groups={k: x.tolist() for k, x in grp.items()})
    return out


if __name__ == "__main__":
    distance_step(sys.argv[1], report=sys.argv[2] if len(sys.argv) > 2 else None)
