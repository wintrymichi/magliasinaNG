"""Details the street photos show and the level missed (v3.2, "dettagli dalle foto").

346 open street photos (Mapillary, one every 80 m along the roads: street_sample.py, foto_strada.yml) were compared
with renders of the level from the same place and heading. What they showed, done here on the built level:

- the yellow signposts of the Swiss hiking paths (Wanderwegweiser): OpenStreetMap records 277 of them in the area
  (information=guidepost) and the level had none. A grey round pole with yellow arrow plates pointing along the
  paths that meet there, each with a destination and the walking time, and the white plate of the place (its name
  and height) on top. The destinations are the guidepost's own (OSM `destination`) or the villages in the plate's
  direction (centres of their buildings, the Federal Register); the time is the Swiss rule (4.2 km/h, 300 m of climb
  an hour), in steps of 5 minutes. The plates' text is printed into one texture atlas.
- street lamps along the main roads through the villages: the cantonal road from Ponte Tresa to Agno has a lamp every
  30-35 m in the photos and long stretches with none in the level (lamps.py left the road of the panoramas to the
  lamps found in the panoramas, which are few). Where a main road (drivability 1, 6 m and wider) runs through a
  built-up stretch (BUILT) and has no lamp within GAP m, a lamp every SPACING m, beside the carriageway as lamps.py places them, with
  its light (props.lamp_light).
- the Italian yard clutter: street_life.py put 3,070 pallets, 1,283 drums and 391 piles of rubbish bags beside sheds
  and workshops; none of the photos shows one by a road of the Malcantone (rubbish here goes into the containers).
  Pallets and drums within CLUTTER_ROAD m of a road's edge and every pile of bags that is not by a recycling point
  are taken out.

The posts are merged into one mesh per TILE m (instanced like the delineators, poles.py), with collision, drawn up to
DRAW m; the lamps are TSStatics of the game's model in props/street_lights (forest_props makes them forest items).
It runs before `radars` (its objects in MissionGroup/props/photo_details, which the radars keep clear of), before
forest_props, lod and compile_shapes.
Not idempotent (a second run would add the posts again): it refuses a level that has props/photo_details.

A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish photo_details
"""
import gzip, json, math, os, re, time, zipfile
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw, ImageFont
import bng
import network_mesh as pu
import walls as pw
import road_mesh
import optimize_level
import props
import lamps as pl
from config import LEVEL_NAME, wgs_to_local

TILE = 384.0                    # m, the tiles of the merged post meshes
DRAW = 160.0                    # m, the posts drawn up to this distance
POLE_R, POLE_H = 0.038, 2.75    # m, the pole (aluminium tube) and its height over the ground
PLATE_L, PLATE_TIP, PLATE_H, PLATE_T = 0.60, 0.09, 0.125, 0.018   # m: length to the tip's base, tip, height, thickness
PLATE_GAP = 0.02                # m between two plates of one direction
TOP_L, TOP_H = 0.40, 0.11       # m, the white plate of the place on top
DIR_R = 25.0                    # m along a path to take its direction from the post
DIR_MERGE = 35.0                # degrees: two paths closer than this get one stack of plates
NEAR_PATH = 8.0                 # m, a path through the post's place
WALK = 4.2                      # km/h on the flat, and
CLIMB = 300.0                   # m of climb an hour (the Swiss hiking time)
DEST_SPREAD = 40.0              # degrees round a direction where a village counts as "that way"
DEST_RANGE = (0.6, 9.0)         # km
ATLAS = 2048                    # px, the texture of the plates' text
CELL = (256, 48)                # px, one plate in the atlas
YELLOW = (245, 196, 0)
GAP, SPACING = 45.0, 32.0       # m: a road stretch with no lamp within GAP gets one every SPACING
MAIN_W = 6.0                    # m, the width of a main road (and drivability 1)
BUILT = (80.0, 8)               # a main road is lit where this many buildings stand within this many m (built-up)
PATH_REACH = 1000.0             # m: signposts up to this far from an AI road (beyond it the level has no detail)
CLUTTER_ROAD = 20.0             # m from a road's edge: no pallets or drums there
RADAR_CLEAR = 1.5               # m round the speed cameras of radars.py
RADARS = [(1594.9, -800.3), (1311.5, -2272.5), (2300.7, 468.7), (-623.2, -2551.1), (3047.9, 2620.8),
          (-3806.8, -292.3), (-948.6, -2519.1), (2062.0, -43.6)]
GROUP = "photo_details"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size):
    for f in (FONT, "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------------------------- the signposts
def hiking_time(dist_km, climb_m):
    h = dist_km / WALK + max(climb_m, 0.0) / CLIMB
    m = max(5, int(round(h * 60 / 5.0)) * 5)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def osm_destinations(tag):
    """'A 0:20;B 1:40|C 0:15' -> [[(name, time)...], ...] per direction (CAI/Swiss OSM habit)."""
    out = []
    for grp in tag.split("|"):
        items = []
        for d in grp.split(";"):
            d = d.strip()
            m = re.match(r"^(.*?)[\s,]*(?:h\s*)?(\d+):(\d\d)\s*(?:h)?$", d)
            if m and m.group(1).strip():
                mins = int(m.group(2)) * 60 + int(m.group(3))
                items.append((m.group(1).strip(), f"{mins // 60} h {mins % 60:02d} min" if mins >= 60 else f"{mins} min"))
            elif d:
                items.append((d, ""))
        if items:
            out.append(items)
    return out


class Atlas:
    """The plates' text, one cell each (deduplicated); cell (0, 0) is plain yellow (the edges)."""

    def __init__(self):
        self.cells = {("", "", "y"): 0}
        self.cols, self.rows = ATLAS // CELL[0], ATLAS // CELL[1]

    def cell(self, a, b, kind):
        k = (a, b, kind)
        if k not in self.cells:
            if len(self.cells) >= self.cols * self.rows:
                return 0
            self.cells[k] = len(self.cells)
        return self.cells[k]

    def uv(self, c):
        """(u0, v0, u1, v1) of a cell; v counted from the bottom (Collada)."""
        cx, cy = c % self.cols, c // self.cols
        u0, u1 = cx * CELL[0] / ATLAS, (cx + 1) * CELL[0] / ATLAS
        v1, v0 = 1 - cy * CELL[1] / ATLAS, 1 - (cy + 1) * CELL[1] / ATLAS
        e = 0.5 / ATLAS
        return u0 + e, v0 + e, u1 - e, v1 - e

    def image(self):
        im = Image.new("RGB", (ATLAS, ATLAS), YELLOW)
        d = ImageDraw.Draw(im)
        big, small = font(22), font(17)
        for (a, b, kind), c in self.cells.items():
            if c == 0:
                continue
            x0, y0 = (c % self.cols) * CELL[0], (c // self.cols) * CELL[1]
            if kind == "top":                                   # white plate, black text: the place and its height
                d.rectangle((x0, y0, x0 + CELL[0] - 1, y0 + CELL[1] - 1), fill=(246, 246, 242))
                d.rectangle((x0 + 3, y0 + 3, x0 + CELL[0] - 4, y0 + CELL[1] - 4), outline=(30, 30, 30), width=2)
                t = f"{a}  {b}" if b else a
                f = big if d.textlength(t, font=big) < CELL[0] - 14 else small
                d.text((x0 + CELL[0] / 2, y0 + CELL[1] / 2), t, font=f, fill=(20, 20, 20), anchor="mm")
            else:                                               # yellow arrow plate: destination left, time right
                f = big if d.textlength(a, font=big) < CELL[0] - 86 else small
                d.text((x0 + 10, y0 + CELL[1] / 2), a, font=f, fill=(15, 15, 15), anchor="lm")
                d.text((x0 + CELL[0] - 34, y0 + CELL[1] / 2), b, font=small, fill=(15, 15, 15), anchor="rm")
        return im


def plate_tris(p0, d, z, L, tip, H, T, uv, uv_edge, flip_text):
    """Triangles (k, 3, 3) and uvs (k, 3, 2) of a plate along d (unit xy) from p0 (xy) at height z..z+H, with an arrow
    tip of length `tip` (0: a rectangle). Both faces carry the text reading left to right."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    nrm = np.array([-d[1], d[0]])
    u0, v0, u1, v1 = uv
    tris, uvs = [], []

    def P(s, h, side):
        xy = np.asarray(p0) + d * s + nrm * side * T / 2
        return np.array([xy[0], xy[1], z + h])
    outline = [(0, 0), (L, 0), (L + tip, H / 2), (L, H), (0, H)] if tip > 0 else [(0, 0), (L, 0), (L, H), (0, H)]
    span = L + tip

    def U(s, front):
        f = s / span
        return u0 + (u1 - u0) * (f if front else 1 - f)
    for side, front in ((1, True), (-1, False)):
        fan = [(outline[0], outline[k], outline[k + 1]) for k in range(1, len(outline) - 1)]
        for a, b, c in fan:
            if front != (side > 0):
                b, c = c, b
            tri = [P(a[0], a[1], side), P(b[0], b[1], side), P(c[0], c[1], side)]
            # the face seen from +nrm (side 1) reads from the pole to the tip; the back reads the other way. The texture's u
            # runs against s on the front: the first version (u along s) read mirrored in the game and in render3d
            ft = (not front) if not flip_text else front    # (v3.2 game test: the first rule read mirrored)
            uvs.append([[U(q[0], ft), v0 + (v1 - v0) * q[1] / H] for q in (a, b, c)])
            tris.append(tri)
    ring = outline + [outline[0]]
    for a, b in zip(ring[:-1], ring[1:]):                      # the plate's edges, plain yellow
        A1, B1, A2, B2 = P(a[0], a[1], 1), P(b[0], b[1], 1), P(a[0], a[1], -1), P(b[0], b[1], -1)
        for t in ([A1, B2, B1], [A1, A2, B2]):
            tris.append(t)
            uvs.append([[uv_edge[0], uv_edge[1]]] * 3)
    T3 = np.array(tris)
    # every face turned out from the plate's middle
    mid = np.array([*(np.asarray(p0) + d * span / 2), z + H / 2])
    n = np.cross(T3[:, 1] - T3[:, 0], T3[:, 2] - T3[:, 0])
    c = T3.mean(axis=1)
    bad = np.einsum("ij,ij->i", n, c - mid) < 0
    UV = np.array(uvs)
    T3[bad] = T3[bad][:, [0, 2, 1]]
    UV[bad] = UV[bad][:, [0, 2, 1]]
    return T3, UV


def pole_tris(x, y, z, r=POLE_R, h=POLE_H, k=8):
    a = np.linspace(0, 2 * np.pi, k + 1)
    ring = np.column_stack([x + r * np.cos(a), y + r * np.sin(a)])
    tris = []
    for i in range(k):
        p, q = ring[i], ring[i + 1]
        A, B, C, D = [p[0], p[1], z - 0.3], [q[0], q[1], z - 0.3], [q[0], q[1], z + h], [p[0], p[1], z + h]
        tris += [[A, B, C], [A, C, D]]
        tris.append([[x, y, z + h + 0.03], D, C])                # a flat cap, a little domed
    return np.array(tris, float)


# ---------------------------------------------------------------------------------------------- the step
def photo_details_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    if f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json" in zi.NameToInfo:
        print("photo_details: the level has its details already, nothing done", flush=True)
        return 0
    blk = next(o for o in pl.read_items(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    pu.Z0, pu.MAXH = float(blk["position"][2]), float(blk["maxHeight"])
    _, q, _, _ = pw.read_ter(zi.read(f"{lv}/theTerrain.ter"))
    terrain = lambda x, y: float(pu.terrain_top(q, np.atleast_1d(x), np.atleast_1d(y))[0])
    sq, n = float(blk.get("squareSize", 1)), q.shape[0]
    tx0, ty0 = float(blk["position"][0]), float(blk["position"][1])
    road = pl.faces(zi, lv, ["roads/surfaces", "roads/sidewalks"])
    CARR = road_mesh.TriSurface(np.concatenate([t for m, t in road.items() if pl.CARRIAGEWAY.match(m)]))
    GROUND = road_mesh.TriSurface(np.concatenate([t for m, t in road.items() if not pl.CARRIAGEWAY.match(m)]))
    ROOF = road_mesh.TriSurface(np.concatenate(list(pl.faces(zi, lv, ["buildings"]).values())))
    WALL = road_mesh.TriSurface(np.concatenate(list(pl.faces(zi, lv, ["walls"], keep=lambda sn: "backfill" not in sn).values())))
    RAIL = road_mesh.TriSurface(np.concatenate(list(pl.faces(zi, lv, ["railway"]).values()) or [np.zeros((0, 3, 3))]))
    obst = cKDTree(pl.obstacle_points(zi, lv))
    radar = cKDTree(np.array(RADARS))
    roads = [o for o in pl.read_items(zi, f"{lv}/main/MissionGroup/AIRoads/items.level.json") if o.get("class") == "DecalRoad"]
    S = [pl.sample(o["nodes"]) for o in roads]
    ids = np.concatenate([np.full(len(s[0]), i) for i, s in enumerate(S) if s is not None])
    allp = np.concatenate([s[0][:, :2] for s in S if s is not None])
    allw = np.concatenate([s[2] for s in S if s is not None])
    atree = cKDTree(allp)
    gwr = json.load(gzip.open(os.path.join(pl.DATI, "gwr_area.json.gz")))["buildings"]
    big = [b for b in gwr if b.get("gstat") == 1004 and (b.get("garea") or pl.MIN_AREA) >= pl.MIN_AREA]
    G = np.array([[b["x"], b["y"]] for b in big], float).reshape(-1, 2)      # a zone may have no building of the register
    gtree = cKDTree(G)
    stats = {}

    def ground_z(x, y):
        z = GROUND.height([x], [y], "high")[0]
        zt = terrain(x, y)
        return float(z) if np.isfinite(z) and z > zt - 0.3 else zt

    def free(p, clear=0.5):
        """p (xy) is free ground for a post: not on a carriageway, in a building, on a wall or the railway."""
        ring = p + clear * np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]])
        for surf in (CARR, ROOF, WALL, RAIL):
            if np.isfinite(surf.height(ring[:, 0], ring[:, 1], "high")).any():
                return False
        k = atree.query_ball_point(p, 10.0)
        if k and np.any(np.hypot(*(allp[k] - p).T) < allw[k] / 2 + 0.4):
            return False
        if obst.query_ball_point(p, clear, return_length=True) > 0:
            return False
        return radar.query(p)[0] > RADAR_CLEAR

    # ---- (1) the signposts of the hiking paths
    osm = json.load(gzip.open(os.path.join(pl.DATI, "osm_area.json.gz")))["elements"]
    posts = [e for e in osm if e["type"] == "node" and e.get("tags", {}).get("information") == "guidepost"]
    ways = []
    for e in osm:
        if e["type"] == "way" and "highway" in e.get("tags", {}) and e.get("geometry"):
            ways.append(np.array([wgs_to_local(g["lat"], g["lon"]) for g in e["geometry"]], float))
    seg_a = np.concatenate([w[:-1] for w in ways if len(w) > 1])
    seg_w = np.concatenate([np.full(len(w) - 1, i) for i, w in enumerate(ways) if len(w) > 1])
    stree = cKDTree(seg_a)
    # the villages: the middle of each commune's buildings, its height
    com = {}
    for b in big:
        com.setdefault(b.get("ggdename") or "", []).append((b["x"], b["y"]))
    villages = []
    for name, pts in com.items():
        P = np.array(pts)
        if not name or len(P) < 15:
            continue
        c = np.median(P, axis=0)
        inside = (tx0 <= c[0] < tx0 + n * sq) and (ty0 <= c[1] < ty0 + n * sq)
        villages.append((name, c, terrain(*c) if inside else None))
    atlas = Atlas()
    post_meshes = []                                           # (xy, pole tris, [(tris, uvs)])
    why = {"osm": len(posts), "outside": 0, "no_path": 0, "no_place": 0, "placed": 0, "plates": 0}
    for e in posts:
        x, y = wgs_to_local(e["lat"], e["lon"])
        if not (tx0 + 5 <= x < tx0 + n * sq - 5 and ty0 + 5 <= y < ty0 + n * sq - 5):
            why["outside"] += 1
            continue
        if atree.query([x, y])[0] > PATH_REACH:
            why["outside"] += 1                                # far from the level's roads (beyond its area)
            continue
        c = np.array([x, y])
        # the paths through the place: the direction DIR_R m along each, both ways
        dirs = []
        for k in stree.query_ball_point(c, NEAR_PATH + 60):
            w = ways[seg_w[k]]
            dd = np.hypot(*(w - c).T)
            j = int(np.argmin(dd))
            if dd[j] > NEAR_PATH and not _seg_near(w, c, NEAR_PATH):
                continue
            cum = np.r_[0, np.cumsum(np.hypot(*np.diff(w, axis=0).T))]
            s0 = _project(w, cum, c)
            for s1 in (s0 + DIR_R, s0 - DIR_R):
                if 0 <= s1 <= cum[-1] or abs(s1 - s0) > 3:
                    s1 = min(max(s1, 0), cum[-1])
                    if abs(s1 - s0) < 4:
                        continue
                    p = np.array([np.interp(s1, cum, w[:, 0]), np.interp(s1, cum, w[:, 1])])
                    v = p - c
                    if np.linalg.norm(v) > 2:
                        dirs.append(math.degrees(math.atan2(v[1], v[0])))
        uniq = []
        for a in dirs:
            if all(abs((a - b + 180) % 360 - 180) > DIR_MERGE for b in uniq):
                uniq.append(a)
        if not uniq:
            why["no_path"] += 1
            continue
        uniq = uniq[:4]
        # the place: off the path, on free ground
        base = math.radians(uniq[0])
        spot = None
        for off in (0.9, 1.3, 1.8, 2.5, 3.2):
            for side in (1, -1):
                p = c + off * side * np.array([-math.sin(base), math.cos(base)])
                if free(p):
                    spot = p
                    break
            if spot is not None:
                break
        if spot is None:
            why["no_place"] += 1
            continue
        z = ground_z(*spot)
        tags = e.get("tags", {})
        given = osm_destinations(tags["destination"]) if tags.get("destination") else []
        pole = pole_tris(spot[0], spot[1], z)
        plates = []
        top_name = tags.get("name") or _nearest_village(villages, spot)
        ele = tags.get("ele") or f"{int(round(z))}"
        tc = atlas.cell(top_name, f"{ele.split('.')[0]} m", "top")
        ang = math.radians(uniq[0])
        d = np.array([math.cos(ang), math.sin(ang)])
        tp, tuv = plate_tris(spot - d * TOP_L / 2 + 0, d, z + POLE_H - TOP_H - 0.02, TOP_L, 0, TOP_H, 0.012,
                             atlas.uv(tc), atlas.uv(0)[:2], False)
        # the top plate stands across the pole: move it out of the tube by the tube's radius
        tp = tp + np.array([*(np.array([-d[1], d[0]]) * (POLE_R + 0.008)), 0.0])
        plates.append((tp, tuv))
        zt = z + POLE_H - TOP_H - 0.06 - PLATE_H
        for k, a in enumerate(uniq):
            ang = math.radians(a)
            d = np.array([math.cos(ang), math.sin(ang)])
            if k < len(given):
                dest = given[k][:3]
            else:
                dest = _villages_that_way(villages, spot, z, a)
            if not dest:
                dest = [("Wanderweg", "")]
            zk = zt
            for name, tm in dest[:2 if len(uniq) > 2 else 3]:
                cc = atlas.cell(name[:24], tm, "arrow")
                t3, uv = plate_tris(spot + d * POLE_R, d, zk, PLATE_L, PLATE_TIP, PLATE_H, PLATE_T,
                                    atlas.uv(cc), atlas.uv(0)[:2], False)
                plates.append((t3, uv))
                zk -= PLATE_H + PLATE_GAP
                why["plates"] += 1
            zt = min(zt, zk) if k % 2 == 1 else zt          # opposite sides share heights, the next pair goes lower
        post_meshes.append((spot, z, pole, plates))
        why["placed"] += 1
    stats["guideposts"] = why
    print("guideposts: %s, atlas cells %d" % (why, len(atlas.cells)), flush=True)

    new_files, items = {}, []
    tex_rel = f"art/shapes/{GROUP}/t_guidepost_plates.png"
    tmp = os.path.join(os.environ.get("TEMP", "/tmp"), f"pd_{os.getpid()}.png")
    atlas.image().save(tmp)
    new_files[f"{lv}/{tex_rel}"] = open(tmp, "rb").read()
    os.remove(tmp)
    key = lambda x, y: (int(math.floor(x / TILE)), int(math.floor(y / TILE)))
    tiles = {}
    for spot, z, pole, plates in post_meshes:
        tiles.setdefault(key(*spot), []).append((pole, plates))
    for (kx, ky), parts in sorted(tiles.items()):
        mb = bng.MeshBuilder()
        origin = np.array([(kx + 0.5) * TILE, (ky + 0.5) * TILE, 0.0])
        for pole, plates in parts:
            V = pole.reshape(-1, 3)
            mb.add("mp_guidepost_pole", V, uvs=V[:, :2] * 0.0 + 0.5)
            for t3, uv in plates:
                V = t3.reshape(-1, 3)
                mb.add("mp_guidepost_plate", V, uvs=uv.reshape(-1, 2), normals=bng.flat_normals_soup(V))
        allv = np.concatenate([p.reshape(-1, 3) for p, _ in parts])
        radius = max(3.0, 0.5 * float(np.linalg.norm(np.ptp(allv, axis=0))))
        detail = max(2, int(round(radius * optimize_level.PIX_K / DRAW)))
        rel = f"art/shapes/{GROUP}/guideposts_{kx:+03d}_{ky:+03d}.dae"
        tmp = os.path.join(os.environ.get("TEMP", "/tmp"), f"pd_{os.getpid()}.dae")
        mb.write_dae(tmp, name="guideposts", origin=origin, detail=detail, orient=True)
        new_files[f"{lv}/{rel}"] = open(tmp, "rb").read()
        os.remove(tmp)
        o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", origin, collision=True)
        o["__parent"] = GROUP
        items.append(o)
    mats = [bng.material("mp_guidepost_plate", color_map=f"/levels/{LEVEL_NAME}/{tex_rel}", roughness=0.45,
                         ground_type="METAL"),
            bng.material("mp_guidepost_pole", base_color=[0.62, 0.63, 0.64, 1], roughness=0.35, metallic=0.8,
                         ground_type="METAL")]
    tmp = os.path.join(os.environ.get("TEMP", "/tmp"), f"pd_{os.getpid()}.json")
    bng.write_materials(tmp, mats)
    new_files[f"{lv}/art/shapes/{GROUP}/{GROUP}.materials.json"] = open(tmp, "rb").read()
    os.remove(tmp)

    # ---- (2) lamps along the main roads through the villages
    lights_f = f"{lv}/main/MissionGroup/props/street_lights/items.level.json"
    old = pl.read_items(zi, lights_f)
    have = [o["position"][:2] for o in old if o.get("class") == "TSStatic"]
    for f in zi.namelist():                                     # lamps already made forest items
        if f.startswith(f"{lv}/forest/") and "light_single" in f:
            have += [json.loads(l)["pos"][:2] for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
    lamps = np.array(have, np.float64).reshape(-1, 2)
    lwhy = {"stretches": 0, "tried": 0, "placed": 0, "no_place": 0}
    new_lamps = []
    post_xy = np.array([m[0] for m in post_meshes]).reshape(-1, 2)

    def lamp_spot(c, t, w, side, road):
        nrm = side * np.array([t[1], -t[0]])
        dd = np.arange(0.5, w / 2 + 6.0, 0.25)
        Q = c[:2] + dd[:, None] * nrm
        on = np.isfinite(CARR.height(Q[:, 0], Q[:, 1], "high")) & (dd < w / 2 + 3.0)
        edge = dd[np.flatnonzero(on).max()] if on.any() else w / 2
        p = c[:2] + (edge + pl.LATERAL) * nrm
        if not free(p, 0.35):
            return None
        ze = CARR.height([c[0] + (edge - 0.3) * nrm[0]], [c[1] + (edge - 0.3) * nrm[1]], "high")[0]
        ze = c[2] if not np.isfinite(ze) else ze
        z = ground_z(*p)
        if not (-0.4 <= z - ze <= pl.STEP):
            return None
        eaves = p + pl.ROOF_CLEAR * pl.EAVES
        if np.isfinite(ROOF.height(eaves[:, 0], eaves[:, 1], "high")).any():
            return None
        if obst.query_ball_point(p, pl.CLEAR, return_length=True) > 0:
            return None
        if len(post_xy) and np.min(np.hypot(*(post_xy - p).T)) < 1.5:
            return None
        return float(p[0]), float(p[1]), float(z), math.atan2(-nrm[1], -nrm[0])

    for i, s in enumerate(S):
        o = roads[i]
        if s is None or float(o.get("drivability", 1)) < 0.99:
            continue
        P, T, W, dist = s
        main = W >= MAIN_W
        village = gtree.query_ball_point(P[:, :2], BUILT[0], return_length=True) >= BUILT[1]
        near = atree.query_ball_point(P[:, :2], pl.JUNCTION)
        clear = np.array([not np.any(ids[k] != i) for k in near])
        ok = main & village & clear
        if not ok.any():
            continue
        lwhy["stretches"] += 1
        next_s, side = None, 1
        for j in np.flatnonzero(ok):
            if next_s is not None and dist[j] < next_s:
                continue
            if len(lamps) and np.min(np.hypot(*(lamps - P[j, :2]).T)) < GAP:
                continue
            lwhy["tried"] += 1
            # the side the lamps of this road stand on nearby, else the right
            r = lamp_spot(P[j], T[j], W[j], side, i) or lamp_spot(P[j], T[j], W[j], -side, i)
            if r is None:
                lwhy["no_place"] += 1
                next_s = dist[j] + 2.0
                continue
            new_lamps.append(r)
            lamps = np.vstack([lamps, r[:2]])
            next_s = dist[j] + SPACING
            lwhy["placed"] += 1
    stats["lamps"] = lwhy
    print("main road lamps: %s" % lwhy, flush=True)
    out_lights = list(old)
    for x, y, z, th in new_lamps:
        o = bng.tsstatic(pl.LIGHT, (x, y, z), rot=bng.rot_local_x_to(th), collision=True)
        o["__parent"] = "street_lights"
        out_lights.append(o)
        a, h = pl.HEAD
        li = props.lamp_light(x + a * math.cos(th), y + a * math.sin(th), z + h - 0.35)
        li["__parent"] = "street_lights"
        out_lights.append(li)
    new_files[lights_f] = _write(out_lights)

    # ---- (3) the yard clutter by the roads (TSStatics before forest_props, prop_ forest items after it)
    life_f = f"{lv}/main/MissionGroup/props/street_life/items.level.json"
    cwhy = {"pallets": 0, "drums": 0, "bags": 0, "kept": 0}
    forest = {f: zi.read(f).decode("utf-8").splitlines() for f in zi.namelist()
              if f.startswith(f"{lv}/forest/prop_") and re.search(r"pallet|metal_drum|sorting_bin", f)}
    life = pl.read_items(zi, life_f) if life_f in zi.NameToInfo else []
    sort_xy = [o["position"][:2] for o in life if "sorting_bin" in o.get("shapeName", "").lower()]
    sort_xy += [json.loads(l)["pos"][:2] for f, ls in forest.items() if "sorting_bin" in f for l in ls if l.strip()]
    sort_xy = np.array(sort_xy, float).reshape(-1, 2)
    stree2 = cKDTree(sort_xy) if len(sort_xy) else None

    def by_road(p):
        k = atree.query_ball_point(p, CLUTTER_ROAD + 8)
        return bool(k) and bool(np.any(np.hypot(*(allp[k] - p).T) < allw[k] / 2 + CLUTTER_ROAD))
    if life:
        keep = []
        for o in life:
            sn = o.get("shapeName", "").lower()
            if o.get("class") == "TSStatic" and ("pallet" in sn or "metal_drum" in sn):
                if by_road(np.asarray(o["position"][:2], float)):
                    cwhy["pallets" if "pallet" in sn else "drums"] += 1
                    continue
                cwhy["kept"] += 1
            if o.get("class") == "TSStatic" and "trashbag" in sn:
                if stree2 is None or stree2.query(o["position"][:2])[0] > 4.0:
                    cwhy["bags"] += 1
                    continue
            keep.append(o)
        new_files[life_f] = _write(keep)
    for f, ls in forest.items():
        if "sorting_bin" in f:
            continue
        keep = []
        for l in ls:
            if not l.strip():
                continue
            if by_road(np.asarray(json.loads(l)["pos"][:2], float)):
                cwhy["pallets" if "pallet" in f else "drums"] += 1
                continue
            cwhy["kept"] += 1
            keep.append(l)
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8") if keep else b""
    stats["clutter_removed"] = cwhy
    print("clutter by the roads taken out: %s" % cwhy, flush=True)

    groups = pl.read_items(zi, props_items)
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = _write(groups)
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = _write(items)

    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename), compress_type=inf.compress_type)
            else:
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            ni = zipfile.ZipInfo(name, now)
            ni.compress_type, ni.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            zo.writestr(ni, data)
    print("photo_details written in %.0f s" % (time.time() - t0), flush=True)
    if report:
        stats["guidepost_positions"] = [[round(m[0][0], 2), round(m[0][1], 2), round(m[1], 2)] for m in post_meshes]
        stats["lamp_positions"] = [[round(v, 2) for v in l[:3]] for l in new_lamps]
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


def _write(objs):
    return ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")


def _seg_near(w, c, r):
    a, b = w[:-1], w[1:]
    ab = b - a
    t = np.clip(np.einsum("ij,ij->i", c - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-9), 0, 1)
    return bool(np.min(np.hypot(*(a + ab * t[:, None] - c).T)) < r)


def _project(w, cum, c):
    a, b = w[:-1], w[1:]
    ab = b - a
    t = np.clip(np.einsum("ij,ij->i", c - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-9), 0, 1)
    d = np.hypot(*(a + ab * t[:, None] - c).T)
    k = int(np.argmin(d))
    return cum[k] + t[k] * (cum[k + 1] - cum[k])


def _nearest_village(villages, p):
    if not villages:
        return "Malcantone"
    k = int(np.argmin([np.hypot(*(v[1] - p)) for v in villages]))
    return villages[k][0]


def _villages_that_way(villages, p, z, ang):
    out = []
    for name, c, zc in villages:
        v = c - p
        dist = float(np.hypot(*v)) / 1000.0
        if not (DEST_RANGE[0] <= dist <= DEST_RANGE[1]):
            continue
        a = math.degrees(math.atan2(v[1], v[0]))
        if abs((a - ang + 180) % 360 - 180) > DEST_SPREAD:
            continue
        climb = (zc - z) if zc is not None else 0.0
        out.append((dist, name, hiking_time(dist * 1.25, climb)))
    out.sort()
    return [(nme, tm) for _, nme, tm in out[:3]]
