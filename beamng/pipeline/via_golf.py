"""The Via Golf underpass under the FLP between Caslano and Magliaso, rebuilt by hand (thread "Sistemare il ponte con i
muri rotti", michi 2026-12-19, in-game screenshot of v3.3: "puoi mettere a posto anche il ponte?").

What the built level had there (network.underpasses, v3.1): Via Golf runs in a cutting under two decks along the
railway, the FLP's (railway.build, mp_rail_deck) and the footpath beside it (a road bridge of its own, bridges.py). The
cutting is the cadastral survey's walls (walls_m3): an outer retaining wall on each side and an inner wall between the
carriageway and each footway. walls.wall_geometry takes a wall's top from the LiDAR crest, which over the decks is the
deck: within 3-5 m of the decks every one of the four walls climbed 1.5-2.5 m to the deck top, so the two inner walls
stood as slanted slabs across the view and the outer walls had peaks where they met the walls along the railway. The
footpath deck had the skirt of a road bridge (mp_road_wall, a stone face hanging under it with a slot over the rail
deck's soffit) and a 1 m untextured parapet 5 m long over half of its edge.

The orthophoto shows one deck carrying the rails and the footpath, between concrete abutments, the road in a cutting
with a footway on each side. This step takes out, within the zone of the underpass (u in zone_u along the road, between
the backs of the two abutments), the survey walls, the path deck's skirt and parapet, and adds one shape:
- the two abutments with their wing walls (concrete, 0.8 m thick): the top level with the deck's coping over the decks,
  a straight ramp down to the old walls' tops where the zone ends (to the ground beside, where no wall goes on);
- the two inner walls again, as high over their footway as where they leave the zone (no climb to the deck);
- the deck under both decks (a concrete slab between the abutments, its soffit under the rail deck's) with an edge beam
  along the footpath and a galvanised railing on it.
The rail deck, the rails, the footpath's top, the footways and the road stay as they are. Lines and heights are in
dati/via_golf.json, measured on the v3.1.2 zip; the wall tops where the zone ends are read from the level.

A finishing step (after croce_bedigliora); alone: python build_level.py --finish via_golf.
Not idempotent: it refuses a level that has the shape already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image
import bng
from ponte_magliaso import Mesh, Tops, top_triangles, rewrite_dae, _parts
from config import LEVEL_NAME, PROJECT

DATA = os.path.join(PROJECT, "dati", "via_golf.json")
GROUP = "via_golf"
WALL_T = 0.8             # m, abutment and wing wall thickness
PROUD = 0.03             # m the new wall faces stand in front of the old faces they overlap (no flicker)
OVERLAP = 0.6            # m the new walls reach past the zone ends, over the old walls' cut ends
COPING_UP = 0.27         # m, the coping (edge beam top) over the footpath top
BEAM_W = 0.35            # m, the edge beam along the footpath
RAIL_H = 1.05            # m, the railing over the beam
POST_STEP = 1.6
BAR_STEP = 0.12
STEP = 0.5               # m between wall profile stations
SKIRT_MIN_Z = 293.3      # mp_road_wall faces reaching higher than this in the zone are the footpath deck's skirt
WALK_UP_MIN = 0.5        # the inner walls stand at least this high over their footway
END_WINDOW = (0.4, 2.6)  # m out of the zone where the old wall tops are read
TILE = {"mp_wall_concrete": 4.0, "mp_wall_concrete_top": 4.0, "mp_wall_stone": 3.0, "mp_wall_stone_top": 4.0,
        "mp_viagolf_galv": 1.0}
GALV = (176, 180, 178)
WHITE = (255, 255, 255)


def load():
    return json.load(open(DATA, encoding="utf-8"))


class Frame:
    """Road frame of the underpass: u along Via Golf (north), v across it (east)."""

    def __init__(self, spec):
        self.c = np.asarray(spec["centre"], float)
        d = np.asarray(spec["road_dir"], float)
        self.d = d / np.linalg.norm(d)
        self.n = np.array([self.d[1], -self.d[0]])
        r = np.asarray(spec["rail_dir"], float)
        self.r = r / np.linalg.norm(r)

    def xy(self, u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        return self.c + u[..., None] * self.d + v[..., None] * self.n

    def uv(self, P):
        P = np.asarray(P, float)[..., :2] - self.c
        return P @ self.d, P @ self.n

    def u_on(self, p0, v):
        """u where the line along the railway through p0 crosses the line v = const."""
        p0 = np.asarray(p0, float)
        u0, v0 = self.uv(p0)
        rv = self.r @ self.n
        ru = self.r @ self.d
        return float(u0 + (v - v0) / rv * ru)


class VMesh(Mesh):
    """Mesh with box uvs at each material's metres per repeat."""

    def tri(self, mat, P, col, uv=None):
        if uv is None:
            P = np.asarray(P, float)
            n = np.cross(P[1] - P[0], P[2] - P[0])
            ax = int(np.argmax(np.abs(n)))
            ij = [(1, 2), (0, 2), (0, 1)][ax]
            uv = P[:, ij] / TILE.get(mat, 2.0)
        super().tri(mat, P, col, uv)


def face(m, mat, a, b, c, d, out):
    """Quad a-b-c-d (a loop) turned to face `out` (3-vector)."""
    a, b, c, d = (np.asarray(p, float) for p in (a, b, c, d))
    n = np.cross(b - a, c - a)
    if np.dot(n, out) < 0:
        a, b, c, d = a, d, c, b
    m.quad(mat, a, b, c, d, WHITE)


def wall(m, F, v0, v1, us, zb, zt, mat, cap):
    """A solid wall between the lines v0 < v1 over the stations us, from zb up to zt (arrays per station): both long
    faces, the top (cap material) and the two end faces."""
    nn = np.r_[F.n, 0.0]
    dd = np.r_[F.d, 0.0]
    A = np.c_[F.xy(us, v0)]
    B = np.c_[F.xy(us, v1)]
    for k in range(len(us) - 1):
        a0, a1 = np.r_[A[k], zb[k]], np.r_[A[k + 1], zb[k + 1]]
        b0, b1 = np.r_[B[k], zb[k]], np.r_[B[k + 1], zb[k + 1]]
        at0, at1 = np.r_[A[k], zt[k]], np.r_[A[k + 1], zt[k + 1]]
        bt0, bt1 = np.r_[B[k], zt[k]], np.r_[B[k + 1], zt[k + 1]]
        face(m, mat, a0, a1, at1, at0, -nn)
        face(m, mat, b0, b1, bt1, bt0, nn)
        face(m, cap, at0, at1, bt1, bt0, np.array([0, 0, 1.0]))
    for k, out in ((0, -dd), (len(us) - 1, dd)):
        face(m, mat, np.r_[A[k], zb[k]], np.r_[B[k], zb[k]], np.r_[B[k], zt[k]], np.r_[A[k], zt[k]], out)


def railing(m, P, z):
    """Galvanised railing of vertical bars along the 2D points P (2, 2) on the beam top z."""
    a, b = np.asarray(P[0], float), np.asarray(P[1], float)
    L = float(np.linalg.norm(b - a))
    t = (b - a) / L
    up = np.r_[t, 0.0]
    for zz, w, hh in ((RAIL_H, 0.06, 0.05), (0.10, 0.05, 0.04), (RAIL_H - 0.10, 0.04, 0.04)):
        m.bar("mp_viagolf_galv", np.r_[a, z + zz], np.r_[b, z + zz], w, hh, GALV)
    posts = list(np.arange(0.1, L - 0.05, POST_STEP)) + [L - 0.1]
    for s in posts:
        p = a + t * s
        m.bar("mp_viagolf_galv", np.r_[p, z], np.r_[p, z + RAIL_H + 0.03], 0.06, 0.06, GALV, up=up)
    for s in np.arange(0.1 + BAR_STEP / 2, L - 0.1, BAR_STEP):
        if min(abs(s - q) for q in posts) < 0.06:
            continue
        p = a + t * s
        m.bar("mp_viagolf_galv", np.r_[p, z + 0.10], np.r_[p, z + RAIL_H - 0.10], 0.018, 0.018, GALV, up=up)
    return len(posts)


def prism(m, F, quad_uv, z0, z1, mat, cap):
    """A vertical prism over a quadrilateral given in (u, v), with bottom and top."""
    Q = np.array([F.xy(u, v) for u, v in quad_uv])
    if (Q[1, 0] - Q[0, 0]) * (Q[2, 1] - Q[0, 1]) - (Q[1, 1] - Q[0, 1]) * (Q[2, 0] - Q[0, 0]) < 0:
        Q = Q[::-1]
    cen = Q.mean(0)
    for i in range(4):
        j = (i + 1) % 4
        out = np.r_[(Q[i] + Q[j]) / 2 - cen, 0.0]
        face(m, mat, np.r_[Q[i], z0], np.r_[Q[j], z0], np.r_[Q[j], z1], np.r_[Q[i], z1], out)
    face(m, cap, *[np.r_[q, z1] for q in Q], np.array([0, 0, 1.0]))
    face(m, mat, *[np.r_[q, z0] for q in Q], np.array([0, 0, -1.0]))


def textures():
    rng = np.random.default_rng(19)
    a = 226 + rng.normal(0, 4, (256, 256))
    a += np.repeat(rng.normal(0, 5, (1, 256)), 256, 0)
    return {"t_viagolf_galv.png": Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB")}


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    return [bng.material("mp_viagolf_galv", color_map=f"{L}/t_viagolf_galv.png", roughness=0.45, metallic=0.7,
                         vert_color=True, ground_type="METAL")]


def wall_triangles(zi, F, box):
    """[(material, triangles (k, 3, 3))] of the survey wall shapes near the zone, level coordinates."""
    out = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/walls/" not in f:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae") \
                    or "/walls/walls_" not in sn:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            for mat, T in _parts(zi.read(sn).decode("utf-8")):
                T = T + pos
                C = T.mean(1)
                k = (C[:, 0] > box[0]) & (C[:, 0] < box[2]) & (C[:, 1] > box[1]) & (C[:, 1] < box[3])
                if k.any():
                    out.append((mat, T[k]))
    return out


def end_top(walls, F, v0, v1, u_from, u_to):
    """The old wall top over the band v0..v1 between u_from and u_to (the highest cap there), or None."""
    zs = []
    for mat, T in walls:
        if not mat.endswith("_top"):
            continue
        u, v = F.uv(T.mean(1))
        k = (v > v0) & (v < v1) & (u > min(u_from, u_to)) & (u < max(u_from, u_to))
        if k.any():
            zs.append(T[k][:, :, 2].max())
    return float(max(zs)) if zs else None


def terrain(zi):
    lv = f"levels/{LEVEL_NAME}"
    blk = None
    for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json").decode("utf-8").splitlines():
        if l.strip():
            o = json.loads(l)
            if o.get("class") == "TerrainBlock":
                blk = o
    data = zi.read(f"{lv}/theTerrain.ter")
    n = int(np.frombuffer(data[1:5], "<u4")[0])
    q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
    x0, y0, z0 = blk["position"]
    sq, mh = float(blk.get("squareSize", 1.5)), float(blk["maxHeight"])

    def h(x, y):
        i = np.clip(np.round((np.asarray(y) - y0) / sq).astype(int), 0, n - 1)
        j = np.clip(np.round((np.asarray(x) - x0) / sq).astype(int), 0, n - 1)
        return z0 + q[i, j].astype(float) / 65535.0 * mh
    return h


def via_golf_step(root, report=None):
    t0 = time.time()
    spec = load()
    F = Frame(spec)
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel_dir = f"art/shapes/{GROUP}"
    shape = f"{lv}/{rel_dir}/{GROUP}.dae"
    if shape in zi.NameToInfo:
        print("via_golf: the level has the underpass already, nothing done", flush=True)
        return 0
    U0, U1 = spec["zone_u"]
    ow, oe = spec["outer_west"], spec["outer_east"]
    vw_in, ve_in = ow["v_in"], oe["v_in"]
    vw_back, ve_back = vw_in - WALL_T, ve_in + WALL_T
    corners = F.xy([U0 - 4, U1 + 4, U1 + 4, U0 - 4], [vw_back - 4, vw_back - 4, ve_back + 4, ve_back + 4])
    box = (corners[:, 0].min(), corners[:, 1].min(), corners[:, 0].max(), corners[:, 1].max())
    stats = {"removed": {}}

    # what the level has round the underpass (before anything is cut)
    walls = wall_triangles(zi, F, box)
    wt = top_triangles(zi, box, ("mp_sidewalk", "mp_path_paved"))
    walk = Tops(wt[wt[:, :, 2].max(1) < SKIRT_MIN_Z], box)   # the footways, not the footpath deck over them
    road = Tops(top_triangles(zi, box, ("mp_road_asphalt",)), box)
    ground = terrain(zi)
    path_top = float(spec["path_top"])
    coping = path_top + COPING_UP
    soffit = float(spec["soffit"])

    def in_zone(C, v_lo, v_hi):
        u, v = F.uv(C)
        return (u >= U0) & (u <= U1) & (v >= v_lo) & (v <= v_hi)

    def cut_walls(mat, T):                    # every survey wall face in the cutting of the underpass
        return in_zone(T.mean(1), vw_back - 0.02, ve_back + 0.02)

    def cut_roads(mat, T):
        if mat == "mp_bridge_parapet":         # the 5 m parapet of the footpath deck
            return in_zone(T.mean(1), vw_back - 1.0, ve_back + 1.0)
        if mat == "mp_road_wall":              # the footpath deck's skirt (not the footways' kerb faces)
            return in_zone(T.mean(1), vw_back - 0.02, ve_back + 0.02) & (T[:, :, 2].max(1) > SKIRT_MIN_Z)
        return np.zeros(len(T), bool)

    new_files = {}
    seen = set()
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        group = f.split("/MissionGroup/", 1)[1]
        if not group.startswith(("roads/", "walls/")):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae") or sn in seen:
                continue
            rel = sn.split(f"levels/{LEVEL_NAME}/", 1)[-1]
            if rel.startswith("art/shapes/roads/road_"):
                cut = cut_roads
            elif rel.startswith("art/shapes/walls/walls_"):
                cut = cut_walls
            else:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if np.hypot(pos[0] - F.c[0], pos[1] - F.c[1]) > 800:
                continue
            seen.add(sn)
            s2, nrem = rewrite_dae(zi.read(sn).decode("utf-8"), pos, cut)
            if nrem:
                new_files[sn] = s2.encode("utf-8")
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
    print("via_golf: triangles removed %s" % stats["removed"], flush=True)

    m = VMesh()
    us = np.arange(U0 - OVERLAP, U1 + OVERLAP + 1e-6, STEP)
    lo_ends = (U0 - END_WINDOW[1], U0 - END_WINDOW[0])
    hi_ends = (U1 + END_WINDOW[0], U1 + END_WINDOW[1])

    def floor_at(us_, v):
        """Under a wall: the road or footway there, 0.4 m down (the wall's foot is under the ground)."""
        P = F.xy(us_, np.full(len(us_), v))
        z = walk.at(P[:, 0], P[:, 1], r=1.5)
        zr = road.at(*F.xy(us_, np.zeros(len(us_))).T, r=2.0)
        z = np.where(np.isfinite(z), z, zr)
        z = np.where(np.isfinite(z), z, np.nanmin(zr))
        return np.fmin(z, np.where(np.isfinite(zr), zr, z)) - 0.4

    # the abutments and wing walls
    stats["outer"] = {}
    for name, o, va, vb in (("west", ow, vw_back, vw_in + PROUD), ("east", oe, ve_in - PROUD, ve_back)):
        v_line = o["v_in"]
        us_s = F.u_on(spec["deck_south"], v_line)
        us_n = F.u_on(spec["deck_north"], v_line)
        band = (min(va, vb) - 0.3, max(va, vb) + 0.3)
        z_s = end_top(walls, F, *band, *lo_ends)
        z_n = end_top(walls, F, *band, *hi_ends)
        v_out = v_line + o["side"] * (WALL_T + 2.0)
        for which in ("s", "n"):
            if (z_s if which == "s" else z_n) is None:     # no wall goes on: down to the ground beside
                u_end = U0 if which == "s" else U1
                p = F.xy(u_end, v_out)
                g = float(ground(p[0], p[1])) + 0.2
                w = float(walk.at(*F.xy(u_end, v_line))[0]) if np.isfinite(walk.at(*F.xy(u_end, v_line))[0]) else g
                if which == "s":
                    z_s = max(g, w + 0.6)
                else:
                    z_n = max(g, w + 0.6)
        knots_u = [us[0], us_s - 0.3, us_n + 0.3, us[-1]]
        knots_z = [z_s, coping, coping, z_n]
        zt = np.interp(us, knots_u, knots_z)
        zb = floor_at(us, v_line)
        wall(m, F, va, vb, us, zb, zt, "mp_wall_concrete", "mp_wall_concrete_top")
        stats["outer"][name] = {"top_south_end": round(z_s, 2), "top_north_end": round(z_n, 2),
                                "deck_u": [round(us_s, 2), round(us_n, 2)]}

    # the inner walls between the carriageway and the footways
    stats["inner"] = {}
    for name in ("inner_west", "inner_east"):
        o = spec[name]
        va, vb = o["v"]
        Pw = F.xy(us, np.full(len(us), o["walk_v"]))
        sw = walk.at(Pw[:, 0], Pw[:, 1], r=1.0)
        if not np.isfinite(sw).any():
            continue
        sw = np.interp(us, us[np.isfinite(sw)], sw[np.isfinite(sw)])
        z_s = end_top(walls, F, va - 0.15, vb + 0.15, *lo_ends)
        z_n = end_top(walls, F, va - 0.15, vb + 0.15, *hi_ends)
        h_s = max((z_s - sw[0]) if z_s else 1.0, WALK_UP_MIN)
        h_n = max((z_n - sw[-1]) if z_n else 1.0, WALK_UP_MIN)
        zt = sw + np.interp(us, [us[0], us[-1]], [h_s, h_n])
        zb = floor_at(us, (va + vb) / 2)
        wall(m, F, va - PROUD, vb + PROUD, us, zb, zt, "mp_wall_stone", "mp_wall_stone_top")
        stats["inner"][name] = {"over_walk_south": round(float(h_s), 2), "over_walk_north": round(float(h_n), 2)}

    # the deck: slab under the footpath (to its top) and under the rail deck (hidden in it), edge beam, railing
    vw, ve = vw_back + 0.05, ve_back - 0.05
    us_w, us_e = F.u_on(spec["deck_south"], vw), F.u_on(spec["deck_south"], ve)
    ur_w, ur_e = F.u_on(spec["rail_south"], vw) + 0.15, F.u_on(spec["rail_south"], ve) + 0.15
    un_w, un_e = F.u_on(spec["deck_north"], vw) - 0.05, F.u_on(spec["deck_north"], ve) - 0.05
    prism(m, F, [(us_w + BEAM_W - 0.05, vw), (ur_w, vw), (ur_e, ve), (us_e + BEAM_W - 0.05, ve)],
          soffit, path_top - 0.05, "mp_wall_concrete", "mp_wall_concrete_top")
    prism(m, F, [(ur_w - 0.2, vw), (un_w, vw), (un_e, ve), (ur_e - 0.2, ve)],
          soffit, soffit + 0.6, "mp_wall_concrete", "mp_wall_concrete")
    prism(m, F, [(us_w - 0.05, vw), (us_w + BEAM_W, vw), (us_e + BEAM_W, ve), (us_e - 0.05, ve)],
          soffit - 0.15, coping, "mp_wall_concrete", "mp_wall_concrete_top")
    a = F.xy(us_w + BEAM_W / 2 - 0.05, vw - 0.3)
    b = F.xy(us_e + BEAM_W / 2 - 0.05, ve + 0.3)
    stats["railing_posts"] = railing(m, [a, b], coping)

    origin = np.array([F.c[0], F.c[1], 290.0])
    mb = m.builder()
    stats["triangles"] = mb.triangle_count()
    import tempfile, shutil
    tmpd = tempfile.mkdtemp(prefix="viagolf_")
    for fn, im in textures().items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel_dir}/{fn}"] = open(p, "rb").read()
    p = os.path.join(tmpd, f"{GROUP}.dae")
    mb.write_dae(p, name=GROUP, origin=origin, detail=2, orient=False)
    new_files[shape] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel_dir))
    new_files[f"{lv}/{rel_dir}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel_dir}/{GROUP}.dae", origin, collision=True)
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        (json.dumps(o, separators=(",", ":")) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("via_golf: %d triangles, %s, written in %.0f s" % (stats["triangles"], stats, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(via_golf_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
