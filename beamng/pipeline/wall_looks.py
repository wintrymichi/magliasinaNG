"""Every wall along the roads in a masonry or a concrete of its own (finish step wall_looks, 2027-01-02, Ticino zones; on a finished level).

michi (2027-01-01, pictures of the queue and of the climb Magliaso-Pura): "il muro e' tutto troppo uguale, fai una texture procedurale come
hai fatto con le case". The map had one stone wall and one concrete wall, each with one picture that came back every 3 or 4 m.

Now there are four masonries (squared blocks in courses, field stones in mortar, flat slabs laid dry, granite blocks of a cubic metre) and four
concretes (cast against boards, in big forms, ribbed, worn). The pictures are drawn by rules (godot/texgen, src/walls.rs: nothing is read) and
both games share them: BeamNG gets them baked here, the Godot game knows the names of the materials (godot/game/world/surfaces.gd, AGES) and lays
the same pictures with weather of its own (shaders/roadwall.gdshaderinc).

Which wall gets what is the same in every run: a wall keeps one look from end to end, the walls of a neighbourhood (TOWN) mostly share theirs, as
the same mason or the same road works made them. High walls are no dry ones; the blocks pile up away from houses; beside the motorway stands ribbed
and smooth concrete; and a stone wall beside a house built since 1960 (the Federal Register) is concrete in one case out of two, for the survey
knows walls but not of what. What photos showed (dati/street_walls.json) stays what it is.
"""
import argparse, gzip, json, os, re, time, uuid
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import level_shapes as ls
import tilepool

STONE, CAST = "mp_wall_stone", "mp_wall_concrete"
STONES = ("blocks", "rubble", "dry", "boulders")
CASTS = ("boards", "panels", "ribs", "worn")
NAMES = [f"{STONE}_{k}" for k in STONES] + [f"{CAST}_{k}" for k in CASTS]
SIDES = (STONE, CAST, *NAMES)
TILE_WAS = {STONE: 3.0, CAST: 4.0}       # walls.WALL_TILE
TILE = 4.0                               # m a repeat of every look
TOWN = 150.0                             # m: the squares whose walls are of one kind ...
ALIKE = 0.6                              # ... that many of them
NEW = 1960                               # built since: concrete ...
NEAR_HOUSE = 25.0                        # m from the nearest house
RECAST = 0.5
MOTORWAY = 30.0                          # m
RECAST_MOTORWAY = 0.7
HIGH = 3.2                               # m
ALONE = 30.0                             # m from any house: there the digger piled blocks
WELD = 0.02
PICTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "godot", "game", "textures", "walls.png")
ORDER = ("blocks", None, "rubble", None, "dry", None, "boulders", None, "boards", "panels", "ribs", "worn")      # texgen: walls::ALL


def dice(x, y, k, cell=1.0):
    """0 to 1 from a place, the same every time."""
    i, j = int(np.floor(x / cell)), int(np.floor(y / cell))
    h = (i * 374761393 + j * 668265263 + k * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0x1000000


def look_of(cast, x, y, high, year, house_m, motorway_m, seen=False):
    """The material of the wall whose middle is at x, y. year: of the nearest house (0: none near), seen: a photo said what it is made of."""
    if not cast and not seen:
        p = RECAST_MOTORWAY if motorway_m < MOTORWAY else RECAST if year >= NEW else 0.0
        cast = dice(x, y, 1) < p
    own = dice(x, y, 2)
    d = dice(x, y, 3, TOWN) if own < ALIKE else dice(x, y, 4)
    if cast:
        if motorway_m < MOTORWAY:
            k = "ribs" if d < 0.5 else "panels" if d < 0.85 else "worn"
        elif year >= 1985:
            k = "panels" if d < 0.6 else "boards"
        else:
            k = "boards" if d < 0.38 else "worn" if d < 0.72 else "panels" if d < 0.92 else "ribs"
        return f"{CAST}_{k}"
    k = "blocks" if d < 0.42 else "rubble" if d < 0.72 else "dry"
    if high > HIGH:
        k = "boulders" if house_m > ALONE and dice(x, y, 5) < 0.3 else "blocks" if k == "dry" else k
    return f"{STONE}_{k}"


class Around:
    """Houses with their year, motorways, and the walls known from photos."""

    def __init__(self):
        import building_register as br
        import walls
        r = np.load(br.FILE)
        self.year = r["year"].astype(int)
        self.houses = cKDTree(np.c_[r["x"], r["y"]] / 2.0)
        self.motorways = cKDTree(motorway_points())
        rows = []
        if os.path.exists(walls.WALL_MATERIALS):
            with open(walls.WALL_MATERIALS, encoding="utf-8") as f:
                rows = json.load(f).get("walls", [])
        self.seen = cKDTree(np.array([[a[0], a[1]] for a in rows])) if rows else None

    def at(self, P):
        """(year, m to a house, m to a motorway, seen in a photo) for the points P of one wall, its middle first."""
        d, i = self.houses.query(P[0])
        seen = self.seen is not None and self.seen.query(P, distance_upper_bound=1.5)[0].min() < 1.5
        return (int(self.year[i]) if d < NEAR_HOUSE else 0), float(d), float(self.motorways.query(P[0])[0]), seen


def motorway_points():
    """Points every 10 m along the motorways and their ramps (OpenStreetMap)."""
    import entrance_signs as es
    from config import wgs_to_local
    with gzip.open(es.DATA) as f:
        el = json.load(f)["elements"]
    at = {e["id"]: (e["lat"], e["lon"]) for e in el if e["type"] == "node"}
    out = [np.full((1, 2), 1e9)]
    for e in el:
        if e["type"] != "way" or e.get("tags", {}).get("highway") not in es.MAINS + es.LINKS:
            continue
        g = [(p["lat"], p["lon"]) for p in e["geometry"]] if "geometry" in e else [at[n] for n in e.get("nodes", []) if n in at]
        if len(g) < 2:
            continue
        P = np.array([wgs_to_local(*p) for p in g], float)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        t = np.arange(0, s[-1] + 10, 10)
        out.append(np.c_[np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])])
    return np.concatenate(out)


def parts(P, T):
    """The number of the connected wall of each triangle (corners at one place belong together)."""
    _, k = np.unique(np.round(P / WELD).astype(np.int64), axis=0, return_inverse=True)
    F = k.ravel()[T]
    n = int(F.max()) + 1
    A = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    return np.unique(connected_components(A, directed=False)[1][F[:, 0]], return_inverse=True)[1].ravel()


def shape_job(S, s):
    """(file, new data or None, [(look, x, y, m2)])"""
    import cdae
    import house_looks as hl
    around = S["around"]
    d = cdae.decode(S["zi"].read(s.file))
    mats = [ls.plain(m["name"]) for m in d["materials"]]
    if not s.file.endswith(".cdae") or not any(m in SIDES for m in mats):
        return s.file, None, []
    fine = cdae.finest_meshes(d)
    walls_, look, rows, tops = [], [], [], [np.full((1, 3), 1e9)]
    for m in fine:
        V, _, _, _, T, M = hl.corners(m)
        on = np.array([k >= 0 and mats[k] in SIDES for k in M], bool)
        if not on.any():
            continue
        W = s.world(V.astype(float))
        both = on | np.array([k >= 0 and mats[k].endswith("_top") for k in M], bool)
        lab = np.full(len(T), -1)
        lab[both] = parts(W, T[both])
        for w in np.unique(lab[on]):
            k = np.flatnonzero((lab == w) & on)
            q = W[T[k]]
            a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) / 2
            c = q.mean(1)
            mid = c[np.argmin(np.linalg.norm(c[:, :2] - np.average(c[:, :2], axis=0, weights=a + 1e-9), axis=1)), :2]
            high = float(np.average(np.ptp(q[:, :, 2], axis=1), weights=a + 1e-9))
            pts = np.r_[mid[None], c[:, :2]]
            year, house, motorway, seen = around.at(pts)
            cast = np.bincount([mats[x].startswith(CAST) for x in M[k]], a + 1e-9, 2).argmax() == 1
            i = NAMES.index(look_of(cast, *mid, high, year, house, motorway, seen))
            if NAMES[i].startswith(CAST):                       # a beam of concrete on it, no slabs
                j = np.flatnonzero((lab == w) & ~on & (M >= 0))
                tops.append(W[T[j]].mean(1))
            walls_.append(c), look.append(np.full(len(k), i)), rows.append((i, *mid, float(a.sum())))
    if not walls_:
        return s.file, None, []
    tree, look = cKDTree(np.concatenate(walls_)), np.concatenate(look)
    tops = cKDTree(np.concatenate(tops))
    names = hl.Names(d)
    hit = False
    for m in d["meshes"]:
        if m["type"] != 0 or not m["verts"][0]:
            continue
        V, _, U, C, T, M = hl.corners(m)
        was = np.array([mats[k] if 0 <= k < len(mats) else "" for k in M])
        k = np.flatnonzero((was == STONE) | (was == CAST))
        if not len(k):
            continue
        hit = True
        i = look[tree.query(s.world(V.astype(float))[T[k]].mean(1))[1]]
        M = M.copy()
        for j in np.unique(i):
            M[k[i == j]] = names.number(NAMES[j])
        t = np.flatnonzero(was == STONE + "_top")
        t = t[tops.query(s.world(V.astype(float))[T[t]].mean(1))[0] < 1.0] if len(t) else t
        if len(t):
            M[t] = names.number(S["cap"])
        v = T[k][was[k] == STONE].ravel()                       # the metres a repeat of their uv were 3, now 4 as for the concrete
        v = np.unique(v)
        U[v] *= TILE_WAS[STONE] / TILE
        hl.put_back(m, T, M, C, U)
    return s.file, cdae.encode_raw(cdae.split_oversize(d)) if hit else None, rows


# ---------------------------------------------------------------- the pictures of BeamNG
TONES = {"blocks": ((0.44, 0.45, 0.455), (0.54, 0.50, 0.44), (0.56, 0.55, 0.51)), "rubble": ((0.44, 0.44, 0.43), (0.57, 0.48, 0.38), (0.55, 0.53, 0.49)),
         "dry": ((0.42, 0.43, 0.43), (0.52, 0.47, 0.40), (0.30, 0.29, 0.27)), "boulders": ((0.53, 0.53, 0.52), (0.49, 0.47, 0.43), (0.30, 0.29, 0.27)),
         "boards": ((0.56, 0.55, 0.53),) * 3, "panels": ((0.59, 0.59, 0.58),) * 3, "ribs": ((0.55, 0.55, 0.54),) * 3, "worn": ((0.55, 0.53, 0.49),) * 3}


def pictures():
    """{file name: PNG}: colour, normal and roughness of every look, out of the layers the Godot game has."""
    import io
    from PIL import Image
    A = np.asarray(Image.open(PICTURES))
    n = A.shape[1]
    out = {}
    for i, name in enumerate(ORDER):
        if name is None:
            continue
        L = A[i * n:(i + 1) * n].astype(np.float32) / 255
        a, b, joint = (np.array(c, np.float32) ** 2.2 for c in TONES[name])
        a, b = (0.55 * c + 0.45 * c.mean() for c in (a, b))      # gneiss is grey before it is anything else
        t = np.clip((L[..., 3] - 0.35) / 0.65, 0, 1)[..., None]
        t = np.clip((t - 0.25) / 0.7, 0, 1)
        c = a + (b - a) * t * t * (3 - 2 * t)
        if name in STONES:
            j = 1 - np.clip((L[..., 3] - 0.10) / 0.20, 0, 1)[..., None]
            c = c + (joint - c) * j
        c = np.clip(c * 2 * L[..., 2:3], 0, 1) ** (1 / 2.2)
        x, y = L[..., 0] * 2 - 1, L[..., 1] * 2 - 1
        N = np.dstack([L[..., 0], L[..., 1], 0.5 + 0.5 * np.sqrt(np.clip(1 - x * x - y * y, 0, 1))])
        for end, v in (("_b.color", c), ("_nm.normal", N), ("_r.data", np.full((8, 8), 0.9 if name in STONES else 0.86, np.float32))):
            f = io.BytesIO()
            Image.fromarray((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f, "PNG")
            out[f"t_wall_{name}{end}.png"] = f.getvalue()
    return out


def materials(level):
    import bng
    import wall_textures as wt
    d = f"/levels/{level}/art/shapes/walls/t_wall_"
    s = round(TILE / wt.MACRO_M, 5)
    return [bng.material(n, d + k + "_b.color.png", d + k + "_nm.normal.png", d + k + "_r.data.png", ground_type="ROCK" if k in STONES else "CONCRETE",
                         detail={"detailMap": wt.VANILLA_DETAIL, "detailScale": [s, s]}) for n, k in zip(NAMES, STONES + CASTS)]


def cap(defs):
    """(name, definition or None) of the material for the tops of concrete walls. A finished zone has it with the hash of zone_names, and a zone
    without a wall of concrete does not have it at all: there it is made of the one for stone, which has the same pictures (wall_textures.py)."""
    top = CAST + "_top"
    names = sorted(k for k in defs if ls.plain(k) == top)
    if names:
        return names[0], None
    stone = next((k for k in sorted(defs) if ls.plain(k) == STONE + "_top"), None)
    if stone is None:
        return top, None                                    # no wall has a top
    name = top + stone[len(STONE + "_top"):]
    d = {**defs[stone], "name": name, "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, name))}
    if "mapTo" in d:
        d["mapTo"] = name
    return name, d


def wall_looks_step(root, report=None, level=None, pics=True):
    import bng
    from config import LEVEL_NAME
    t0 = time.time()
    level = level or LEVEL_NAME
    zi, lv = bng.LevelFiles(root), f"levels/{level}"
    L = ls.LevelShapes(zi, lv)
    S = [s for s in L.shapes + L.others if s.group == "walls" and (s.rot is None or np.allclose(s.rot, np.eye(3)))]
    d = f"{lv}/art/shapes/walls/"
    # a zone without walls has no such file (ti_1_9, in the mountains, 2027-01-02)
    defs = json.loads(zi.read(d + "main.materials.json")) if d + "main.materials.json" in zi.NameToInfo else {}
    top, new_top = cap(defs)
    out, rows = {}, []
    for name, data, r in tilepool.imap(shape_job, S, {"zi": zi, "around": Around(), "cap": top}):
        rows += [] if re.search(r"_col\.c?dae$", name) else r
        if data is not None:
            out[name] = data
    if out:
        if pics:
            out.update({d + n: p for n, p in pictures().items()})
        if new_top:
            defs[top] = new_top
        for m in materials(level):
            m["persistentId"] = defs.get(m["name"], m)["persistentId"]
            defs[m["name"]] = m
        out[d + "main.materials.json"] = json.dumps(defs, indent=1).encode("utf-8")
        ls.write_files(zi, out)
    m2 = np.bincount([r[0] for r in rows] or [0], [r[3] for r in rows] or [0.0], len(NAMES))
    rep = {"walls": len(rows), "files": len(out), "m2": {n: round(float(v)) for n, v in zip(NAMES, m2)}, "seconds": round(time.time() - t0)}
    print("wall_looks:", json.dumps(rep), flush=True)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--level")
    ap.add_argument("--report")
    a = ap.parse_args()
    wall_looks_step(os.path.abspath(a.root), a.report, a.level)
