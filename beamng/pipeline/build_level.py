"""Assemble the BeamNG level 'magliaso_pura' from the processed data.

Stages (each reads work/ products and writes into the level folder):
  terrain, sky/sun/water/level info, buildings, roads (+ markings, AI roads),
  walls, props (poles/signs/guardrails), vegetation, spawn points.
Then the steps that finish the level as written (FINISH, in this order; they read the level folder and
rewrite it in place): lighter shapes (v2.5), the game's grass (v2.6), tracks flush with the ground, the
network's road paint, the far trees and the road signs (v2.7), paved edges flush with the ground, the ground
behind the walls, the undergrowth, street lamps, roadside posts and poles, the catenary, more signs, piers and
boats, house details (v2.8). Each writes its report to work/reports/<step>.json.
Run: python build_level.py [--reuse-roads] [stage ...]   (default: all stages, then the FINISH steps)
  --reuse-roads: the road meshes of the previous build stay and stage_roads only reloads what the
  later stages need (work/roads_state.npz), to build the other stages again quickly.
  --finish [step ...]: only the FINISH steps (all, or the ones named) on the level folder as it is.
  --finish --rest: the FINISH steps that the level's record does not have yet (after a stop or in the next job).
  --finish-after <step>: the FINISH steps after that one.
  --minutes=<n> (with the two above): start no finish step after n minutes; go on later with --finish --rest.
  --no-finish: the stages only, without the FINISH steps.
  --resume: go on after the last stage of a build that stopped (made with MAGLIASO_CHECKPOINT=1).
MAGLIASO_ZONE=<zone json> builds a Ticino zone instead of the Malcantone (config.ZONE, zone_steps.py).
  --force (with --finish): run a step that is not idempotent although the level has it already, or has no record.
The level keeps the record of the finish steps it had in levels/<name>/finish_steps.json (it goes into the zip):
a step that is not idempotent does not run a second time on one level without --force, and a FINISH order that
breaks a dependency stops the build before the first stage (finish_guard.py, docs/finish_steps.md).
"""
import glob, json, math, os, re, shutil, signal, sys, time
import numpy as np
from PIL import Image
from config import WORK, ZONE, LEVEL_DIR, LEVEL_NAME, TER_SIZE, TER_SQUARE, TER_X0, TER_Y0
import bng
import tilepool
import zone_steps

L = f"/levels/{LEVEL_NAME}"
Image.MAX_IMAGE_PIXELS = None


def level_path(*p):
    return os.path.join(LEVEL_DIR, *p)


# ------------------------------------------------------------------ helpers
def save_png(path, arr):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(arr).save(path, optimize=True)


def utility_textures():
    d = level_path("art", "terrains")
    # every base texture of the TerrainMaterialTextureSet must match its baseTexSize (terrain.BASE_TEX)
    import terrain
    n = terrain.BASE_TEX
    save_png(os.path.join(d, "t_flat_nm.png"), np.full((n, n, 3), (128, 128, 255), np.uint8))
    save_png(os.path.join(d, "t_rough_r.png"), np.full((n, n), 210, np.uint8))
    save_png(os.path.join(d, "t_white_ao.png"), np.full((n, n), 255, np.uint8))
    save_png(os.path.join(d, "t_grey_h.png"), np.full((n, n), 128, np.uint8))


# ------------------------------------------------------------------ stages
def stage_terrain(scene, ctx):
    import terrain
    utility_textures()
    # per-material base colour measured from orthophoto / photos (terrain_colors.py); the
    # orthophoto itself is not used as base: canopy and shadows would be baked onto the ground
    colors = json.load(open(os.path.join(WORK, "terrain_colors.json")))
    base_tex = {}
    rng = np.random.default_rng(3)
    noise_img = {}
    for m in terrain.TERRAIN_MATS:
        c = np.array(colors[m] if m in colors else colors[terrain.VERGE_OF[m]], np.float32)
        noise = rng.normal(0, 1, (64, 64)).astype(np.float32)
        from scipy.ndimage import gaussian_filter, zoom
        n = zoom(gaussian_filter(noise, 3, mode="wrap"), terrain.BASE_TEX // 64, order=1)
        n = n / (np.abs(n).max() + 1e-6)
        noise_img[m] = np.clip(c[None, None, :] * (1 + 0.08 * n[..., None]), 0, 255).astype(np.uint8)
    override = ctx.get("terrain_override")
    posts = []
    if "wall_feet" in ctx:
        import walls
        posts.append(lambda H, xs, ys: walls.adjust_terrain_roadside(
            ctx.get("rwall_samples", np.zeros((0, 10))), xs, ys, walls.carve_terrain(ctx["wall_feet"], xs, ys, H)))
    if "lake_grid" in ctx:
        import water
        posts.append(lambda H, xs, ys: water.lake_bed(H, xs, ys, ctx["lake_level"], ctx["wet_grid"], ctx.get("water_cover")))
    if ctx.get("river_polys"):                           # v2.4: the beds of the rivers under their water
        import rivers
        posts.append(lambda H, xs, ys: rivers.carve_terrain(H, xs, ys, ctx["river_polys"],
                                                            override[1] if override else None))
    if "railway" in ctx.get("stages", STAGES):
        import railway                                   # the ground under the tracks at their height
        keep = override[1] if override else None         # not the ground of the roads
        posts.append(lambda H, xs, ys: railway.carve_terrain(H, xs, ys, keep))

    def post(H, xs, ys):
        for i, fn in enumerate(posts):
            prev = H.copy()
            H = fn(H, xs, ys)
            bad = ~np.isfinite(H)
            if bad.any():                        # zone ti_0_m1: a NaN height made the whole terrain NaN (z0 nan)
                print("terrain post %d left %d NaN heights: kept the heights before it there" % (i, bad.sum()),
                      flush=True)
                H[bad] = prev[bad]
        return H
    # v2.4: no grass (groundcover.py) within a terrain square of the carved road and path surfaces
    no_cover = None
    if override:
        from scipy.ndimage import binary_dilation
        no_cover = binary_dilation(override[1], iterations=1)
    ov3 = list(override or (None, None, None))
    import rivers
    if rivers.CHANNELS:                                  # v3.1: the river beds beyond the survey are gravel too
        lo = rivers.channel_layers(rivers.CHANNELS, terrain.MAT_ID["Gravel"])
        ov3[2] = lo if ov3[2] is None else np.where(lo >= 0, lo, ov3[2])
    z0, maxh, H = terrain.build_terrain(LEVEL_DIR, *ov3, post_fn=post,
                                        cap=ctx.get("terrain_cap"), no_cover=no_cover)
    # v3.0: the open ground's base colour from the orthophoto over the whole block (terrain.base_color_maps)
    cols = {m: colors[m] if m in colors else colors[terrain.VERGE_OF[m]] for m in terrain.TERRAIN_MATS}
    maps = terrain.base_color_maps(cols, np.load(os.path.join(WORK, "terrain_layers.npy"), mmap_mode="r")) \
        if os.path.exists(os.path.join(WORK, "ortho.tif")) else {}
    for m in terrain.TERRAIN_MATS:
        src = terrain.VERGE_OF.get(m, m)
        rel = f"art/terrains/t_base_{src.lower()}_b.png"
        if src == m:
            save_png(level_path(*rel.split("/")), maps.get(m, noise_img[m]))
        base_tex[m] = {"b": f"{L}/{rel}", "size": terrain.BASE_SIZE if src in maps else 256}
    mats = terrain.terrain_materials(LEVEL_NAME, base_tex)
    os.makedirs(level_path("art", "terrains"), exist_ok=True)
    json.dump(mats, open(level_path("art", "terrains", "main.materials.json"), "w"), indent=1)
    if ctx.get("river_meshes"):                          # v2.8: the river water cut where the terrain is over it
        import rivers
        xs, ys = terrain.vertex_coords()
        rivers.write(LEVEL_DIR, LEVEL_NAME, scene, ctx["river_meshes"], H, xs, ys)
    scene.add("MissionGroup/level_objects/terrain", {
        "name": "theTerrain", "class": "TerrainBlock", "persistentId": bng.pid(),
        "position": [TER_X0, TER_Y0, z0], "maxHeight": maxh, "squareSize": TER_SQUARE,
        "baseTexSize": terrain.BASE_TEX, "materialTextureSet": f"{LEVEL_NAME}TerrainMaterialTextureSet",
        "terrainFile": f"{L}/theTerrain.ter"})
    ctx["z0"], ctx["H"] = z0, H
    print("terrain z0", z0, "maxHeight", maxh)


TL = "/assets/materials/tileable"
ASPHALT_TILE = 4.0      # v3.0: italy_mats.ASPHALT_TILE (Italy's asphalt tiled over 1.25 m up to v2.8, without its detail map)
ROAD_TINT = [0.85, 0.85, 0.85]   # Italy's asphalt at 1.0 reads as concrete on wide carriageways (about 150 sRGB)
ITALY_STONE = {"sett": "italy_cobblestone_patterned", "cobble": "italy_cobblestone"}
# v3.1.1: Italy's setts and cobbles at 1.0 are near white on the lanes and paths of the map (the visual review of v3.1:
# 0367, a cobbled path in a meadow brighter than anything round it); the grey granite of the nuclei is darker
STONE_TINT = [0.66, 0.65, 0.63]       # linear (about -18 % in sRGB)
ROAD_CLASSES = {  # cadastral class: (material, mesh cell m, uv tile m)
    "strada_sentiero": ("mp_road_asphalt", 1.0, ASPHALT_TILE),
    "altro_rivestimento_duro": ("mp_hard_asphalt", 2.0, ASPHALT_TILE),
    "marciapiede": ("mp_sidewalk", 1.0, ASPHALT_TILE),
    "spartitraffico": ("mp_island", 1.0, 2.5),
}
CHUNK = 128.0


def road_materials():
    """v3.0: the asphalt of the game's Italy level (italy_mats.py) on the carriageways, yards, pavements and
    paths, Italy's old concrete on the islands and parapets, Italy's medieval stone wall on the stone faces."""
    import italy_mats as it
    return [
        it.material("mp_road_asphalt", "italy_asphalt", "ASPHALT", tint=ROAD_TINT),
        it.material("mp_hard_asphalt", "italy_asphalt", "ASPHALT", tint=[0.9, 0.9, 0.89]),
        it.material("mp_sidewalk", "italy_asphalt", "ASPHALT", tint=[1.0, 0.99, 0.97]),
        it.material("mp_island", "m_concrete_old", "CONCRETE"),
        # 2022 resurfacing: darker in the photos, but darker in the game too (0.72, then 0.86 in the v3 test
        # builds) it reads as black patches with sharp edges on the grey road: the same asphalt as the rest
        it.material("mp_road_asphalt_fresh", "italy_asphalt", "ASPHALT", tint=ROAD_TINT),
        # stone face under a paved edge high above the ground (bridge sides, walls at steps)
        it.material("mp_road_wall", "italy_medieval_stone_wall", "ROCK"),
        # v2.0 network: paved paths, bridge parapets
        it.material("mp_path_paved", "italy_asphalt", "ASPHALT", tint=[0.95, 0.94, 0.93]),
        it.material("mp_bridge_parapet", "m_concrete_old", "CONCRETE", base_color=[0.9, 0.9, 0.88, 1]),
    ] + surface_materials()


def surface_materials():
    """v2.4: gravel, earth, granite setts and river cobbles (surface_textures.py) on carriageways,
    yards and paths (osm_surface.MATS); the ground type gives the grip and the sound in the game."""
    import osm_surface
    t = f"{L}/art/shapes/roads"
    import italy_mats as it
    ground = {"gravel": "GRAVEL", "dirt": "DIRT", "sett": "COBBLESTONE", "cobble": "COBBLESTONE"}
    out = []
    for group, mats in osm_surface.MATS.items():
        for surf, name in mats.items():
            if surf == "hard":
                continue
            if surf in ITALY_STONE:                       # v3.0: Italy's cobbles (italy_mats.py)
                out.append(it.material(name, ITALY_STONE[surf], ground[surf], tint=STONE_TINT))
                continue
            out.append(bng.material(name, f"{t}/t_road_{surf}_b.color.png", f"{t}/t_road_{surf}_nm.normal.png",
                                    f"{t}/t_road_{surf}_r.data.png", f"{t}/t_road_{surf}_ao.data.png",
                                    ground_type=ground[surf]))
    return out


def road_textures():
    """Textures of the unpaved and stone surfaces (surface_textures.py, drawn procedurally)."""
    import surface_textures
    surface_textures.build(level_path("art", "shapes", "roads"))


def road_height_fn():
    """Paved-surface height (roadheight.py): the idealised surfaces of the paved areas, the
    smoothed DTM away from them."""
    import roadheight
    return roadheight.height_fn()


def ground_fn():
    """Terrain before the road carve (DTM smoothed on the window of each query), for the depth of
    the skirts."""
    from geo import Grid, smoothed_sampler
    return smoothed_sampler(Grid.load(os.path.join(WORK, "dtm05.npz")), 0.6)


_NET_JOB = None


def _mesh_tile_job(k):
    """One network tile of stage_roads (in a forked worker or in the main process): (triangles, [(tx, ty,
    MeshBuilder parts)], [(cx, cy, top triangles)])."""
    import network_mesh
    net, dtm, xs, ys, surface_parts, tiles = _NET_JOB
    X0, Y0 = tiles[k]
    ops, tops = [], []

    def on_mesh(tx, ty, mat, uvt, V, T, S_, ground_):
        ops.append((tx, ty, surface_parts(mat, uvt, V, T, S_, ground_)))
    n = network_mesh.mesh_tile(net, dtm, X0, Y0, xs, ys, on_mesh, lambda cx, cy, tri: tops.append((cx, cy, tri)))
    return n, ops, tops


def carve_corridor(meshed, tops, xs, ys, sq, ov):
    """The terrain carve under the corridor meshes (stage_roads): ov gets the carve heights."""
    import shapely
    import road_mesh
    from rasterio import features
    from rasterio.transform import Affine
    union = shapely.union_all([m.buffer(sq) for m in meshed])
    bx0, by0, bx1, by1 = union.bounds
    c0, c1 = max(int(np.searchsorted(xs, bx0)) - 1, 0), min(int(np.searchsorted(xs, bx1)) + 1, len(xs))
    r0, r1 = max(int(np.searchsorted(ys, by0)) - 1, 0), min(int(np.searchsorted(ys, by1)) + 1, len(ys))
    tr = Affine(sq, 0, xs[c0] - 0.5 * sq, 0, sq, ys[r0] - 0.5 * sq)  # row 0 = south
    mask = features.rasterize([(union, 1)], out_shape=(r1 - r0, c1 - c0), transform=tr, fill=0,
                              dtype=np.uint8, all_touched=True).astype(bool)
    rr, cc = np.nonzero(mask)
    csurf = road_mesh.TriSurface(np.concatenate(tops))
    zc = road_mesh.carve_window(csurf, xs, ys, r0 + rr, c0 + cc)
    ok = np.isfinite(zc)
    ov[r0 + rr[ok], c0 + cc[ok]] = zc[ok] - 0.10


def stage_roads(scene, ctx):
    """Collision meshes of every road and path of the area:
    - the cadastral paved surfaces within roadheight.CORRIDOR m of the panorama route (the Strada
      Cantonale and what touches it) on the idealised surfaces of roadheight.py (v1.1);
    - the rest of the network (swissTLM3D lines, surveyed carriageways, squares, paths) on the
      heights of network_surface.py, meshed per tile by network_mesh.py;
    - the bridge decks (bridges.py, corrected by hand in dati/ponti.json).
    Terrain: carved 0.1 m under the lowest surface nearby; under bridge decks only lowered where it
    rises above the slab."""
    import shapely
    import road_mesh
    import roadheight
    import network_mesh
    import bridges
    import terrain
    from geo import Grid
    S = roadheight.load()
    hfn = road_height_fn()
    ground = ground_fn()
    road_textures()
    import bld_textures
    bld_textures.stone_wall(level_path("art", "shapes", "buildings"))     # the stone faces (mp_road_wall)
    bng.write_materials(level_path("art", "shapes", "roads", "main.materials.json"), road_materials())
    builders = {}
    meshed = []
    # state of October 2022 (markings_state.py): traffic islands removed when the start junction
    # was rebuilt are paved as road, fresh asphalt of the resurfacing works is darker
    sf = os.path.join(WORK, "markings_state.json")
    state = json.load(open(sf)) if os.path.exists(sf) else {}
    gone = [shapely.Point(i["x"], i["y"]) for i in state.get("removed_islands", [])]
    # v2.4: and the sidewalk pieces across them (the walkway of the old crossing)
    gone_sw = [shapely.Point(i["x"], i["y"]) for i in state.get("removed_sidewalks", [])]
    fresh = shapely.union_all([shapely.Polygon(r) for r in state.get("fresh_asphalt", [])]) \
        if state.get("fresh_asphalt") else None
    items = []
    for gi, cls, props in roadheight.paved_polygons():
        mat, cell, uvt = ROAD_CLASSES[cls]
        pid = roadheight.polygon_key(gi, S)
        if (cls == "spartitraffico" and any(gi.contains(q) for q in gone)) or \
                (cls == "marciapiede" and any(gi.contains(q) for q in gone_sw)):
            mat, cell, uvt = ROAD_CLASSES["strada_sentiero"]
        if cls == "strada_sentiero" and fresh is not None and gi.intersects(fresh):
            items.append((gi.intersection(fresh), "mp_road_asphalt_fresh", cell, uvt, pid))
            gi = gi.difference(fresh)
        items.append((gi, mat, cell, uvt, pid))

    # v3.1: the decks on the survey's outline (bridges.survey_decks) take the place of the surfaces under them
    sfoot = [f for f, _ in bridges.survey_decks()]
    if sfoot:
        su = shapely.union_all(sfoot)
        items = [(gi.difference(su) if gi.intersects(su) else gi, *rest) for gi, *rest in items]

    def key_fn(pid):
        return lambda x, y: S.surfaces_at_polygon(x, y, pid)

    # no corridor surface under the ground either (an edge extrapolated from far cells of the v1.1
    # surfaces, where a side street leaves the corridor): at most SUNK under the lowest bare ground
    # within 1 m, as on the rest of the network (network_mesh.py)
    from scipy import ndimage as ndi
    dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
    bb = np.array([it[0].bounds for it in items if not it[0].is_empty]).reshape(-1, 4)
    if len(bb):                                      # a Ticino zone away from the Street View route has no corridor
        win, _, _ = dtm.window(bb[:, 0].min() - 5, bb[:, 1].min() - 5, bb[:, 2].max() + 5, bb[:, 3].max() + 5, pad=4)
        lo = Grid(ndi.minimum_filter(np.asarray(win.a, np.float32), size=5) - network_mesh.SUNK, win.x_min,
                  win.y_max, win.res)
        del win

    def z_fn(pid):
        return lambda x, y, comp: np.maximum(S.height(x, y, pid=pid, comp=int(comp)), lo.sample(x, y))

    def h_fn(x, y):
        return np.maximum(hfn(x, y), lo.sample(x, y))

    stats = {"stone faces": 0}

    # v3.0: the skirts beside a railway reach down to its cutting (railway.carve_terrain lowers the ground there)
    import railway
    bed = railway.bed_fn() if "railway" in ctx.get("stages", STAGES) else None

    lanes = []                                       # the network, once built (Ticino zones: walls over a lane)

    def surface_parts(mat, uvt, V, T, S_, ground_):
        """The MeshBuilder.add calls of one surface with its skirts: [(material, verts, kwargs)]."""
        parts = [(mat, V, {"uvs": V[:, :2] / uvt, "tris": T})]
        gr = ground_ if bed is None else (lambda x, y: np.minimum(ground_(x, y), bed(x, y)))
        depth = road_mesh.skirt_depth(V, T, S_, gr)
        hang = np.flatnonzero(depth > network_mesh.HANG) if lanes else np.zeros(0, int)
        under = np.zeros((0, 3))
        if len(hang):
            hang = hang[lanes[0].over_a_lane(*V[hang].T)]
            depth[hang] = network_mesh.HANG
            under = road_mesh.underside(V, T, hang, network_mesh.HANG)
        kerb, wall = road_mesh.skirt_bands(V, T, depth)
        parts.append((mat, kerb, {"uvs": bng.box_uvs_soup(kerb, uvt), "normals": bng.flat_normals_soup(kerb)}))
        wall = np.concatenate([wall, under]) if len(under) else wall
        if len(wall):
            parts.append(("mp_road_wall", wall, {"uvs": bng.box_uvs_soup(wall, 1.6),
                                                 "normals": bng.flat_normals_soup(wall)}))
        return parts

    def add_parts(tx, ty, parts):
        mb = builders.setdefault((tx, ty), bng.MeshBuilder())
        for mat_, V_, kw in parts:
            mb.add(mat_, V_, **kw)
            if mat_ == "mp_road_wall":
                stats["stone faces"] += len(V_) // 6

    def add_surface(tx, ty, mat, uvt, V, T, S_, ground_, tops=None):
        if tops is not None:
            tops.append(V[T])
        add_parts(tx, ty, surface_parts(mat, uvt, V, T, S_, ground_))

    tops = []
    for gi, mat, cell, uvt, pid in items:
        if gi.is_empty or gi.area < 0.05:
            continue
        meshed.append(gi)
        x0, y0, x1, y1 = gi.bounds
        for tx in range(int(np.floor(x0 / CHUNK)), int(np.floor(x1 / CHUNK)) + 1):
            for ty in range(int(np.floor(y0 / CHUNK)), int(np.floor(y1 / CHUNK)) + 1):
                cbox = shapely.box(tx * CHUNK, ty * CHUNK, (tx + 1) * CHUNK, (ty + 1) * CHUNK)
                piece = gi.intersection(cbox)
                if piece.is_empty or piece.area < 0.05:
                    continue
                if pid is None:                  # a sliver without cells of its own: the height function
                    V, T = road_mesh.mesh_polygon(piece, h_fn, cell=cell)
                    parts = [(None, V, T)]
                else:                            # one mesh per surface of the polygon (walls inside it)
                    parts = []
                    for sub, comp in road_mesh.split_by_surface(piece, S, pid, cut=cbox.exterior):
                        kf = key_fn(pid) if comp is None else (lambda x, y, c=comp: np.full(np.shape(x), c))
                        parts += road_mesh.mesh_polygon_surfaces(sub, z_fn(pid), kf, cell=cell)
                for comp, V, T in parts:
                    if len(T):
                        add_surface(tx, ty, mat, uvt, V, T, S, ground, tops)
    print("corridor: %d chunks" % len(builders), flush=True)
    # terrain carve of the corridor: the vertices whose triangles reach a paved mesh drop 10 cm
    # below the lowest paved face within one terrain step (road_mesh.carve_window), so the terrain
    # never reaches over a face, between the vertices and at the lower side of a step
    xs, ys = terrain.vertex_coords()
    sq = xs[1] - xs[0]
    ov = np.full((len(ys), len(xs)), np.nan, np.float32)            # carve height, NaN = none
    cap = np.full((len(ys), len(xs)), np.inf, np.float32)           # highest ground (under decks)
    corridor = shapely.union_all(meshed) if meshed else shapely.Polygon()
    tops = tops or [np.zeros((0, 3, 3))]
    if meshed:
        carve_corridor(meshed, tops, xs, ys, sq, ov)
    ctx["road_mesh_fn"] = road_mesh.MeshSampler(np.concatenate(tops)) if len(tops[0]) else None
    # the rest of the network, tile by tile
    net = network_mesh.Network(exclude=corridor)
    ctx["surfaces"] = net.assign_surfaces()
    if ZONE:
        lanes.append(net)

    def on_carve(r, c, z):
        ov[r, c] = np.fmin(ov[r, c], z)
    t0 = time.time()
    tiles = network_mesh.tiles()
    ntri = 0
    chunk_tops = {}

    def on_tops(cx, cy, tri):
        chunk_tops.setdefault((cx, cy), []).append(tri)
    # NET_WORKERS > 1 (the Ticino zones): the tiles in forked processes, their meshes added here in tile order,
    # so the level is the same as with one process
    global _NET_JOB
    _NET_JOB = (net, dtm, xs, ys, surface_parts, tiles)
    import tilepool
    results = tilepool.pmap(_mesh_tile_job, range(len(tiles)), int(os.environ.get("NET_WORKERS", "1")),
                            label="network tiles")
    for k, (n, ops, tt) in enumerate(results):
        ntri += n
        for tx, ty, parts in ops:
            add_parts(tx, ty, parts)
        for cx, cy, tri in tt:
            on_tops(cx, cy, tri)
        if k % 25 == 0:
            print("  network tiles %d/%d, %d triangles, %.0f s" % (k + 1, len(tiles), ntri, time.time() - t0), flush=True)
    _NET_JOB = None
    # the carve once all the meshes exist (a vertex at a tile edge sees the meshes on both sides)
    per = int(round(network_mesh.TILE / CHUNK))
    for X0, Y0 in tiles:
        cx0, cy0 = int(round(X0 / CHUNK)), int(round(Y0 / CHUNK))
        near = [t for cx in range(cx0 - 1, cx0 + per + 1) for cy in range(cy0 - 1, cy0 + per + 1)
                for t in chunk_tops.get((cx, cy), [])]
        if near:
            network_mesh.carve_tile(net, X0, Y0, xs, ys, road_mesh.TriSurface(np.concatenate(near)), on_carve)
    print("  network carve done, %.0f s" % (time.time() - t0), flush=True)

    def on_deck(x, y, mat, uvt, soup, kind):
        tx, ty = int(np.floor(x / CHUNK)), int(np.floor(y / CHUNK))
        mb = builders.setdefault((tx, ty), bng.MeshBuilder())
        V = soup.reshape(-1, 3)
        # sides, underside, parapets and piers projected face by face (v2.8: the underside and the
        # parapet tops had one texture row stretched across them)
        uv = V[:, :2] / uvt if kind == "top" else bng.box_uvs_soup(V, uvt)
        mb.add(mat, V, uvs=uv, normals=bng.flat_normals_soup(V))

    def on_cap(r, c, z):
        cap[r, c] = np.minimum(cap[r, c], z)
    # v3.1: the road meshes around the survey decks, for the height of the roads that join them
    deck_surface = None
    sfeet = [f for f, _ in bridges.survey_decks()]
    if sfeet:
        near = shapely.union_all(sfeet).buffer(3.0)
        shapely.prepare(near)
        cand = [t[shapely.contains_xy(near, t[:, :, 0].mean(1), t[:, :, 1].mean(1))]
                for t in tops + [t for v in chunk_tops.values() for t in v] if len(t)]
        cand = [t for t in cand if len(t)]
        if cand:
            rs = road_mesh.TriSurface(np.concatenate(cand))
            deck_surface = lambda x, y, z: rs.height(x, y, mode="near", zhint=z)
    recs = bridges.build(net, lambda x, y: dtm.sample(x, y), on_deck, on_cap, xs, ys, exclude=corridor,
                         surface=deck_surface)
    bridges.save_records(recs)
    print("chunk seams stitched:", stitch_chunks(builders), flush=True)
    ntri = 0

    def write(key, mb):
        tx, ty = key
        rel = f"art/shapes/roads/road_{tx:+03d}_{ty:+03d}.dae"
        origin = np.array([(tx + 0.5) * CHUNK, (ty + 0.5) * CHUNK, 0.0])
        mb.write_dae(level_path(rel), name=f"road_{tx}_{ty}", origin=origin)
        return rel, origin, mb.triangle_count()
    for _, (rel, origin, n) in tilepool.write_chunks(builders, write):
        ntri += n
        scene.add("MissionGroup/roads/surfaces", bng.tsstatic(f"{L}/{rel}", origin, collision=True, decal=True))
    m = np.isfinite(ov)
    ctx["terrain_override"] = (np.nan_to_num(ov), m, None)
    ctx["terrain_cap"] = cap
    ctx["network"] = net
    ctx["corridor"] = corridor
    k = np.isfinite(cap)
    feet = shapely.to_wkb([f for _, f in net.deck_feet]) if net.deck_feet else np.zeros(0, object)
    np.savez(ROADS_STATE, shape=np.array(ov.shape), ov_i=np.flatnonzero(m), ov_v=ov[m], cap_i=np.flatnonzero(k),
             cap_v=cap[k], tops=np.concatenate(tops), chunks=np.array(sorted(builders), np.int32).reshape(-1, 2),
             corridor=np.frombuffer(shapely.to_wkb(corridor), np.uint8),
             deck_kind=np.array([kd for kd, _ in net.deck_feet], dtype="U4"),
             deck_foot=np.array([np.frombuffer(w, np.uint8) for w in feet] + [None], dtype=object)[:-1])
    print("road chunks", len(builders), "triangles", ntri, "stone faces", stats["stone faces"], "bridges", len(recs),
          "carved vertices", int(m.sum()), flush=True)


ROADS_STATE = os.path.join(WORK, "roads_state.npz")


def stitch_chunks(builders, tol=0.3, snap=0.005):
    """Road mesh vertices on the lines between chunks: where neighbouring chunks have a vertex at
    the same place with heights less than `tol` apart (surfaces are resolved per 512 m tile and
    per facet, so the two sides can differ by a few cm), all of them take the mean height.
    Returns the number of vertices moved."""
    refs, P = [], []
    for key, mb in builders.items():
        for mat, p in mb.parts.items():
            for ai, V in enumerate(p[0]):
                f = V[:, :2] / CHUNK
                on = (np.abs(f - np.round(f)) < 1e-5).any(1)
                idx = np.flatnonzero(on)
                if len(idx):
                    refs.append((V, idx))
                    P.append(np.column_stack([V[idx], np.full(len(idx), len(refs) - 1)]))
    if not P:
        return 0
    P = np.concatenate(P)
    k = np.round(P[:, :2] / snap).astype(np.int64)
    order = np.lexsort((P[:, 2], k[:, 1], k[:, 0]))
    k, Z = k[order], P[order, 2]
    link = (k[1:] == k[:-1]).all(1) & (Z[1:] - Z[:-1] < tol)
    grp = np.r_[0, np.cumsum(~link)]
    mean = np.bincount(grp, weights=Z) / np.bincount(grp)
    newz = mean[grp]
    moved = np.abs(newz - Z) > 1e-4
    zfull = np.empty(len(P))
    zfull[order] = newz
    off = 0
    for V, idx in refs:
        V[idx, 2] = zfull[off:off + len(idx)]
        off += len(idx)
    return int(moved.sum())


def stage_roads_reuse(scene, ctx):
    """stage_roads without meshing again: the road meshes of the previous build (still in the level
    folder) and what the later stages need from work/roads_state.npz."""
    import shapely
    import road_mesh
    import network_mesh
    st = np.load(ROADS_STATE, allow_pickle=True)
    shape = tuple(int(v) for v in st["shape"])
    ov = np.full(shape, np.nan, np.float32)
    ov.reshape(-1)[st["ov_i"]] = st["ov_v"]
    cap = np.full(shape, np.inf, np.float32)
    cap.reshape(-1)[st["cap_i"]] = st["cap_v"]
    for tx, ty in st["chunks"].tolist():
        rel = f"art/shapes/roads/road_{tx:+03d}_{ty:+03d}.dae"
        assert os.path.exists(level_path(rel)), rel
        origin = np.array([(tx + 0.5) * CHUNK, (ty + 0.5) * CHUNK, 0.0])
        scene.add("MissionGroup/roads/surfaces", bng.tsstatic(f"{L}/{rel}", origin, collision=True, decal=True))
    m = np.isfinite(ov)
    ctx["terrain_override"] = (np.nan_to_num(ov), m, None)
    ctx["terrain_cap"] = cap
    ctx["road_mesh_fn"] = road_mesh.MeshSampler(st["tops"]) if len(st["tops"]) else None
    ctx["corridor"] = shapely.from_wkb(st["corridor"].tobytes())
    ctx["network"] = network_mesh.Network(exclude=ctx["corridor"])
    if "deck_kind" in st.files:
        ctx["network"].deck_feet = [(str(kd), shapely.from_wkb(w.tobytes()))
                                    for kd, w in zip(st["deck_kind"], st["deck_foot"])]
    print("road meshes of the previous build:", len(st["chunks"]), "chunks, carved vertices", int(m.sum()), flush=True)


def stage_walls(scene, ctx):
    import walls
    import bld_textures
    # v2.2: original procedural textures (bld_textures.py): rubble stone (the rustici) and plaster
    bdir = level_path("art", "shapes", "buildings")
    os.makedirs(bdir, exist_ok=True)
    bld_textures.stone_wall(bdir)
    bld_textures.plaster(bdir)
    import italy_mats as it
    # v3.0: the walls of the game's Italy level (italy_mats.py): medieval stone, old concrete
    bng.write_materials(level_path("art", "shapes", "walls", "main.materials.json"), [
        it.material("mp_wall_stone", "italy_medieval_stone_wall", "ROCK"),
        it.material("mp_wall_stone_top", "m_concrete_old", "CONCRETE"),
        it.material("mp_wall_concrete", "m_concrete_old", "CONCRETE"),
        it.material("mp_wall_concrete_top", "m_concrete_old", "CONCRETE", base_color=[0.92, 0.92, 0.9, 1]),
        bng.material("mp_wall_plaster", f"{L}/art/shapes/buildings/t_bld_plaster_b.color.png",
                     f"{L}/art/shapes/buildings/t_bld_plaster_nm.normal.png",
                     f"{L}/art/shapes/buildings/t_bld_plaster_r.data.png", vert_color=True, ground_type="CONCRETE")])
    # no cadastral wall across a road or along the way of a line (v2.0 network)
    free = walls.drive_free(ctx["network"], ctx.get("corridor")) if ctx.get("network") is not None else None
    net = ctx.get("network")
    decks = [f for _, f in net.deck_feet] if net is not None and getattr(net, "deck_feet", None) else None
    ctx["wall_samples"], ctx["wall_feet"] = walls.build(LEVEL_DIR, LEVEL_NAME, scene, free=free, decks=decks)
    from config import NO_PHOTO
    ctx["rwall_samples"] = walls.build_roadside(LEVEL_DIR, LEVEL_NAME, scene, photo=not NO_PHOTO)


def stage_guardrails(scene, ctx):
    """v3.0: the rails go to the edge of the roads as built, every road (up to v2.8 the height function of the
    corridor only: the rails of the rest of the network stayed where the panoramas put them)."""
    import guardrail_mesh
    built = new_ground(ctx) if ZONE and "H" in ctx else None        # v3.8, zones: the posts on the terrain as built
    guardrail_mesh.build(LEVEL_DIR, LEVEL_NAME, scene, road_fn=guardrail_mesh.edge_fn(LEVEL_DIR), built=built)


def stage_fences(scene, ctx):
    import fences
    fences.build(LEVEL_DIR, LEVEL_NAME, scene, feet=ctx.get("wall_feet"), ground=new_ground(ctx) if "H" in ctx else None)


def stage_markings(scene, ctx):
    """Road paint on the road meshes themselves (their triangles, where they are built in the same
    run), elsewhere on the road height function. The Strada Cantonale keeps the paint measured for
    v1.x; the rest of the network gets the paint measured in the orthophoto (network_markings.py,
    markings_net.py)."""
    import markings_decals
    import markings_net
    hfn = road_height_fn()
    mesh = ctx.get("road_mesh_fn")

    def on_road(x, y):
        z = hfn(x, y)
        if mesh is not None:
            zm = mesh(x, y).reshape(np.shape(z))
            z = np.where(np.isfinite(zm), zm, z)
        return z
    if not os.path.exists(os.path.join(WORK, "road_strip.npz")):      # no photo data here: take them over
        import carryover
        carryover.markings(LEVEL_DIR, scene, mesh, new_ground(ctx))
    else:
        markings_decals.build(LEVEL_DIR, scene, on_road)
    ctx["network_paint"] = markings_net.build(LEVEL_DIR, scene, ctx.get("network"))


def new_ground(ctx):
    """Ground of this build: the higher of the corridor road meshes and the terrain (ctx['H'])."""
    import terrain
    from scipy.ndimage import map_coordinates
    H = ctx["H"]
    xs, ys = terrain.vertex_coords()
    sq = xs[1] - xs[0]
    mesh = ctx.get("road_mesh_fn")

    def fn(x, y):
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
        zt = map_coordinates(H, [(y - ys[0]) / sq, (x - xs[0]) / sq], order=1, mode="nearest")
        if mesh is None:
            return zt
        zr = mesh(x, y)
        return np.where(np.isfinite(zr), np.maximum(zr, zt), zt)
    return fn


def terrain_top_fn(ctx):
    """The terrain surface of this build at (x, y): the higher of the two ways a square can be split."""
    import terrain
    H = ctx["H"]
    xs, ys = terrain.vertex_coords()
    sq = xs[1] - xs[0]

    def fn(x, y):
        c = (np.asarray(x, float) - xs[0]) / sq
        r = (np.asarray(y, float) - ys[0]) / sq
        c0 = np.clip(np.floor(c).astype(np.int64), 0, len(xs) - 2)
        r0 = np.clip(np.floor(r).astype(np.int64), 0, len(ys) - 2)
        fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
        z00, z10, z01, z11 = H[r0, c0], H[r0, c0 + 1], H[r0 + 1, c0], H[r0 + 1, c0 + 1]
        a = np.where(fc >= fr, z00 + fc * (z10 - z00) + fr * (z11 - z10), z00 + fr * (z01 - z00) + fc * (z11 - z01))
        b = np.where(fc + fr <= 1, z00 + fc * (z10 - z00) + fr * (z01 - z00),
                     z11 + (1 - fc) * (z01 - z11) + (1 - fr) * (z10 - z11))
        return np.maximum(a, b)
    return fn


def stage_railway(scene, ctx):
    """Tracks of the railway lines (railway.py) on the terrain of this build, flush with the roads at
    the level crossings."""
    import railway
    import markings_net
    from road_mesh import TriSurface
    from geo import Grid
    dtm = Grid.load(os.path.join(WORK, "dtm05.npz"))
    ctx["railway"] = railway.build(LEVEL_DIR, scene, terrain_top_fn(ctx), TriSurface(markings_net.road_tops(LEVEL_DIR)),
                                   lambda x, y: dtm.sample(x, y))


def stage_ai(scene, ctx):
    import ai_roads
    ai_roads.build(scene, road_height_fn(), ctx.get("network"))


def stage_props(scene, ctx):
    """Objects of the panorama route (props.py, or taken over from the released level), then the
    signs and furniture OpenStreetMap records on the rest of the network (props_osm.py)."""
    if not os.path.isdir(os.path.join(WORK, "signs")):              # no photo data here: take them over
        import carryover
        carryover.props(LEVEL_DIR, scene, new_ground(ctx))
    else:
        import props
        props.build(LEVEL_DIR, LEVEL_NAME, scene, road_height_fn())
    import pickle
    import shapely
    import area
    import markings_net
    import props_osm
    from road_mesh import TriSurface
    tops = markings_net.road_tops(LEVEL_DIR)
    import osm_surface
    carr = TriSurface(markings_net.road_tops(LEVEL_DIR, osm_surface.ROAD_MATS + ("mp_road_asphalt_fresh",)))
    surf = TriSurface(tops)
    terrain_z = new_ground(ctx)

    def ground(x, y):
        zr = surf.height(x, y, "high")
        zt = terrain_z(x, y)
        return np.where(np.isfinite(zr), np.maximum(zr, zt), zt)
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    solid = [g.buffer(0.3) for g, _ in av["LCSF"].get("edificio", [])] + \
            [g.buffer(0.3) for layer in ("SOSF", "SOLI") for g, _ in av[layer].get("muro", [])]
    # nor in the middle of a road of the network (the half of its width a car drives through, as
    # check_level.py sweeps it, + 0.5 m), where a junction or a yard is not surveyed as carriageway
    net = ctx.get("network")
    for s in (net.segs if net is not None else []):
        a, n = s["first"], s["n"]
        if s["kind"] == "road" and n >= 2:
            solid.append(shapely.LineString(np.column_stack([net.x[a:a + n], net.y[a:a + n]])).buffer(
                0.25 * float(np.median(net.w[a:a + n])) + 0.5, cap_style="flat"))
    stree = shapely.STRtree(solid)

    def blocked(x, y):
        pts = shapely.points(np.asarray(x, float), np.asarray(y, float))
        out = np.zeros(len(pts), bool)
        i, _ = stree.query(pts, predicate="within")
        out[i] = True
        return out
    ctx["osm_props"] = props_osm.build(LEVEL_DIR, scene, ground, lambda x, y: np.isfinite(carr.height(x, y, "high")),
                                       blocked, area.route())


def stage_sky(scene, ctx):
    import season                       # v3.2: summer by default (season.SKY), October as a preset
    g = "MissionGroup/level_objects/sky_and_sun"
    scene.add(g, {"name": "sunsky", "class": "ScatterSky", "persistentId": bng.pid(),
                  "position": [0, 0, 400], "ambientScale": [1, 0.894, 0.78, 1],
                  "ambientScaleGradientFile": "art/sky_gradients/default/gradient_ambient.png",
                  "colorize": [0.2157, 0.349, 0.6039, 1],
                  "colorizeGradientFile": "art/sky_gradients/default/gradient_colorize.png",
                  "fogScale": [0.396, 0.667, 1, 1], "fogScaleGradientFile": "art/sky_gradients/default/gradient_fog.png",
                  "flareType": "BNG_Sunflare_3", "flareScale": 5, "mieScattering": 0.0005,
                  "moonMat": "Moon_Glow_Mat", "nightCubemap": "nightCubemap",
                  "nightGradientFile": "art/sky_gradients/default/gradient_ambient.png",
                  "nightFogGradientFile": "art/sky_gradients/default/gradient_fog.png",
                  "shadowDistance": 800, "skyBrightness": 40,
                  "sunScale": [0.996, 0.831, 0.729, 1],
                  "sunScaleGradientFile": "art/sky_gradients/default/gradient_sunscale.png",
                  **season.sky("sunsky")})
    # panorama capture: October 2022, late morning
    scene.add(g, {"name": "tod", "class": "TimeOfDay", "persistentId": bng.pid(), "position": [0, 0, 400],
                  "axisTilt": 23.44, "day": 280, "dstRule": "eu", "latitude": 45.9917, "longitude": 8.8690,
                  "utcOffset": "1", "play": False, "startTime": 0.07, "time": 0.07, "version": 2,
                  **season.sky("tod")})
    # v2.4: a little more haze, kept lower over the lake valley (density 1.1e-4 -> 1.3e-4, height
    # 1200 -> 1000 m, a touch bluer): the slopes across the lake fade with the distance as on hazy days
    scene.add(g, {"name": "theLevelInfo", "class": "LevelInfo", "persistentId": bng.pid(),
                  "canvasClearColor": [1, 1, 1, 255], "enabled": "1", "fogAtmosphereHeight": 1000,
                  "fogColor": [0.76, 0.80, 0.86, 1], "fogDensity": 1.3e-04,
                  "globalEnviromentMap": "BNG_Sky_02_cubemap", "gravity": -9.81, "visibleDistance": 12000,
                  "temperatureCurveC": [0, 12, 0.25, 11, 0.5, 18, 0.75, 14, 1, 12], **season.sky("theLevelInfo")})
    scene.add(g, {"name": "clouds", "class": "CloudLayer", "persistentId": bng.pid(), "position": [0, 0, 0],
                  "Textures": [{"texDirection": None, "texScale": None, "texSpeed": 0.002},
                               {"texDirection": [0.8, 0.2], "texScale": 2, "texSpeed": 0.025},
                               {"texDirection": [0.2, 0.5], "texScale": 0.5, "texSpeed": 0.035}],
                  # hazy, mostly overcast sky of the capture day (exposure 0 renders no clouds;
                  # vanilla Utah/Italy use 1.4-1.5 with coverage 1.23)
                  "baseColor": [0.93, 0.93, 0.94, 0.996], "coverage": 1.1, "exposure": 1.4, "height": 7,
                  "texture": "levels/Utah/art/skies/clouds_fluffy.dds", "windSpeed": 0.03,
                  **season.sky("clouds")})


def stage_water(scene, ctx):
    """Lago di Lugano: water blocks over the lake only (water.py; the Tresa valley west of Ponte
    Tresa lies below the lake), surface at the median DTM height over the surveyed lake."""
    import water
    params = water.PARAMS
    import backdrop
    from config import TER_X1, TER_Y1
    level, lake, wet, cover = water.build(scene, backdrop.CX, backdrop.CY, params, (TER_X0, TER_Y0, TER_X1, TER_Y1))
    ctx["lake_level"], ctx["lake_grid"], ctx["wet_grid"], ctx["water_cover"] = level, lake, wet, cover
    print("lake level", level)
    # v2.4: water in the rivers (rivers.py), not over the lake's blocks nor the fords, on under the bridges
    net = ctx.get("network")
    if net is not None:
        import pickle
        import shapely
        import rivers
        import roadheight
        av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
        boxes = [shapely.box(o["position"][0] - o["scale"][0] / 2, o["position"][1] - o["scale"][1] / 2,
                             o["position"][0] + o["scale"][0] / 2, o["position"][1] + o["scale"][1] / 2)
                 for o in scene.groups.get("MissionGroup/level_objects/Water", []) if o.get("class") == "WaterBlock"]
        at_grade = [p["geom"] for p in net.polys]
        crossings = [f for _, f in getattr(net, "deck_feet", [])] + [g for g, _, _ in roadheight.paved_polygons()]
        fn = ctx.get("road_mesh_fn")
        road_z = (lambda x, y: fn(x, y)) if fn is not None else (lambda x, y: np.full(len(x), np.nan))
        ctx["rivers"], ctx["river_polys"], ctx["river_meshes"] = rivers.build(LEVEL_DIR, LEVEL_NAME, scene, av, boxes, at_grade,
                                                         crossings, road_z)
        print("rivers:", ctx["rivers"], flush=True)


def stage_backdrop(scene, ctx):
    import backdrop
    backdrop.build(LEVEL_DIR, LEVEL_NAME, scene, ctx.get("lake_level", 270.5), ctx.get("lake_grid"), ctx.get("wet_grid"))


def stage_buildings(scene, ctx):
    import buildings_mesh
    net = ctx.get("network")
    ways = buildings_mesh.network_ways(net, ctx.get("corridor")) if net is not None else None
    tiles = buildings_mesh.build(LEVEL_DIR, LEVEL_NAME, ways=ways, net=net)
    for shape, origin, ntri in tiles:
        scene.add("MissionGroup/buildings", bng.tsstatic(shape, origin, collision=True, decal=False,
                                                          annotation="BUILDINGS", **buildings_mesh.NIGHT))
    print("building tiles", len(tiles), "triangles", sum(t[2] for t in tiles))
    # v3.0.40: the Miglieglia - Monte Lema cable car and the radar and mast on the summit (landmarks.py), on the
    # terrain as stage_terrain built it
    import landmarks
    import forest_fill
    from config import wgs_to_local
    ground = forest_fill.terrain_sampler()
    near = wgs_to_local(*landmarks.LEMA_BOTTOM)
    ext = TER_SIZE * TER_SQUARE
    if not (TER_X0 <= near[0] <= TER_X0 + ext and TER_Y0 <= near[1] <= TER_Y0 + ext):
        return                                       # a Ticino zone away from the Monte Lema
    for shape, origin, ntri, coll in landmarks.cableway(LEVEL_DIR, LEVEL_NAME, ground, near) + \
            landmarks.summit(LEVEL_DIR, LEVEL_NAME, ground):
        scene.add("MissionGroup/landmarks", bng.tsstatic(shape, origin, collision=coll, decal=False,
                                                        **({"annotation": "BUILDINGS"} if coll else {})))


def stage_vegetation(scene, ctx):
    """Trees and shrubs; nothing on or next to the roads and paths (clearance.py). v2.0: the
    drivable surfaces of the whole network (ctx['network'] from stage_roads) and the corridor."""
    import vegetation
    drv, net_xy = None, None
    net = ctx.get("network")
    if net is not None:
        import clearance
        import shapely
        import roadheight
        import bridges
        roads = [p["geom"] for p in net.polys if not p["cls"].startswith("strip_path")]
        paths = [p["geom"] for p in net.polys if p["cls"].startswith("strip_path")]
        roads += [g for g, _, _ in roadheight.paved_polygons()]
        if net.deck_feet:                          # the decks as built (carried on to the ground)
            for kind, deck in net.deck_feet:
                (roads if kind == "road" else paths).append(deck)
        else:
            for s in net.segs:
                if s["bridge"]:
                    a, n = s["first"], s["n"]
                    deck = shapely.LineString(np.column_stack([net.x[a:a + n], net.y[a:a + n]])).buffer(
                        bridges.half_width({"width": net.w}, s), cap_style="flat")
                    (roads if s["kind"] == "road" else paths).append(deck)
        drv = clearance.Drivable(roads, paths)
        net_xy = (np.column_stack([net.x, net.y]), 0.5 * net.w,
                  np.array([net.segs[k]["kind"] == "path" for k in net.seg], bool))
    counts = vegetation.build(LEVEL_DIR, LEVEL_NAME, scene, drivable=drv, net_xy=net_xy)
    ctx["n_forest"] = sum(counts.values())
    # v2.4: rows of vines in the vineyards near the roads (vineyards.py)
    if net is not None:
        import pickle
        import vineyards
        av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
        ground = vineyards.terrain_sampler(ctx["H"]) if "H" in ctx else None     # v3.0: on the terrain block
        ctx["vineyards"] = vineyards.build(LEVEL_DIR, LEVEL_NAME, scene, av, net_xy[0], roads + paths, ground=ground)
        print("vineyards:", ctx["vineyards"], flush=True)


def stage_groundcover(scene, ctx):
    """v2.4: grass and meadow flowers around the camera (groundcover.py)."""
    import groundcover
    ctx["groundcover"] = groundcover.build(LEVEL_DIR, LEVEL_NAME, scene)
    print("groundcover:", ctx["groundcover"], flush=True)


def zone_route(ctx):
    """A Ticino zone (config.ZONE) has no Street View route: the three first spawns go on the main roads nearest
    to the middle of its core and halfway to two of its corners, as [{'pos': (x, y)}] pairs along the road."""
    from config import ZONE
    net = ctx.get("network")
    x0, y0, x1, y1 = ZONE["core_local"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    big = {"10m Strasse", "8m Strasse", "6m Strasse"}
    open_ = np.array([not net.segs[k]["bridge"] and net.segs[k]["n"] >= 2 for k in net.seg], bool)
    idx = np.flatnonzero(open_ & np.array([net.segs[k]["class"] in big for k in net.seg], bool))
    if not len(idx):                                 # a mountain zone with no main road (ti_0_3): any road
        idx = np.flatnonzero(open_ & np.array(["Strasse" in net.segs[k]["class"] for k in net.seg], bool))
    if not len(idx):
        idx = np.flatnonzero(open_)
    out = []
    if not len(idx):                                 # no road at all (ti_m4_3): on the ground, facing east
        for tx, ty in ((cx, cy), ((cx + x0) / 2, (cy + y0) / 2), ((cx + x1) / 2, (cy + y1) / 2)):
            out += [{"pos": (float(tx), float(ty))}, {"pos": (float(tx) + 5.0, float(ty))}]
        return out
    for tx, ty in ((cx, cy), ((cx + x0) / 2, (cy + y0) / 2), ((cx + x1) / 2, (cy + y1) / 2)):
        i = idx[np.argmin(np.hypot(net.x[idx] - tx, net.y[idx] - ty))]
        a, n = net.segs[net.seg[i]]["first"], net.segs[net.seg[i]]["n"]
        i = min(max(i, a), a + n - 2)
        out += [{"pos": (float(net.x[i]), float(net.y[i]))}, {"pos": (float(net.x[i + 1]), float(net.y[i + 1]))}]
    return out


def stage_spawns(scene, ctx):
    from config import ZONE
    if ZONE:
        main = zone_route(ctx)                       # pairs: indices 0, 2, 4 with the next point
        picks = [0, 2, 4]
    else:
        poses = json.load(open(os.path.join(WORK, "poses.json")))
        main = [p for p in poses if p.get("main_run", True)]
        picks = [2, len(main) // 2, len(main) - 3]
    g = "MissionGroup/PlayerDropPoints"
    hfn = road_height_fn()
    for k, idx in enumerate(picks):
        p, q = main[idx], main[idx + 1]
        x, y = p["pos"][0], p["pos"][1]
        z = float(hfn([x], [y])[0]) + 0.8                          # 0.8 m above the road surface
        yaw = math.atan2(q["pos"][0] - x, q["pos"][1] - y)      # bearing of travel
        theta = math.atan2(q["pos"][1] - y, q["pos"][0] - x)    # travel direction, math angle
        name = ["spawn_magliaso", "spawn_mid", "spawn_pura"][k]
        # vehicles face their local -Y: local +x must point 90 deg counter-clockwise of the travel direction
        scene.add(g, {"name": name, "class": "SpawnSphere", "persistentId": bng.pid(),
                      "position": [x, y, z], "dataBlock": "SpawnSphereMarker", "enabled": "1",
                      "radius": 1, "rotationMatrix": bng.rot_local_x_to(theta + math.pi / 2),
                      "homingCount": "0", "indoorWeight": "1", "isAIControlled": "0", "lockCount": "0",
                      "outdoorWeight": "1", "sphereWeight": "1"})
        ctx.setdefault("spawns", []).append((name, x, y, z, yaw))
    # v2.0: one spawn point in every village of the area (swissNAMES3D), on its nearest main road
    net = ctx.get("network")
    if net is None:
        return
    import places
    import unicodedata
    main_cls = {"10m Strasse", "8m Strasse", "6m Strasse", "4m Strasse"}
    ok = np.array([net.segs[k]["class"] in main_cls and not net.segs[k]["bridge"] for k in net.seg])
    idx = np.flatnonzero(ok)
    if not len(idx):
        return
    from scipy.spatial import cKDTree
    tree = cKDTree(np.column_stack([net.x[idx], net.y[idx]]))
    taken = [(s[1], s[2]) for s in ctx["spawns"]]
    for vname, vx, vy, people in places.villages():
        d, j = tree.query([vx, vy])
        i = idx[j]
        if d > 250 or any(np.hypot(i_x - net.x[i], i_y - net.y[i]) < 400 for i_x, i_y in taken):
            continue
        a, n = net.segs[net.seg[i]]["first"], net.segs[net.seg[i]]["n"]
        k = min(max(i, a + 1), a + n - 1)
        theta = math.atan2(net.y[k] - net.y[k - 1], net.x[k] - net.x[k - 1])
        x, y, z = float(net.x[i]), float(net.y[i]), float(net.z[i]) + 0.8
        slug = unicodedata.normalize("NFKD", vname).encode("ascii", "ignore").decode().lower()
        name = "spawn_" + "".join(c if c.isalnum() else "_" for c in slug).strip("_")
        if any(s[0] == name for s in ctx["spawns"]):     # e.g. the village of Pura, the route ends there too
            name += "_paese"
        scene.add(g, {"name": name, "class": "SpawnSphere", "persistentId": bng.pid(),
                      "position": [x, y, z], "dataBlock": "SpawnSphereMarker", "enabled": "1",
                      "radius": 1, "rotationMatrix": bng.rot_local_x_to(theta + math.pi / 2),
                      "homingCount": "0", "indoorWeight": "1", "isAIControlled": "0", "lockCount": "0",
                      "outdoorWeight": "1", "sphereWeight": "1"})
        ctx["spawns"].append((name, x, y, z, math.atan2(math.cos(theta), math.sin(theta))))
        taken.append((x, y))
    print("spawn points", [s[0] for s in ctx["spawns"]])


# v2.2: the level's README describes the level as built by default (no imagery from the panoramas); the
# replacements of the public variant of v2.x are not needed any more
PUBLIC_README = []


def write_info(ctx):
    import area
    import bridges
    spawns = ctx.get("spawns", [])
    # the figures of the description, from what this build made
    km2 = area.polygon().area / 1e6
    n_bridges = sum(1 for b in json.load(open(bridges.PONTI, encoding="utf-8"))["ponti"] if not b.get("skip"))
    import buildings_mesh
    n_buildings = len(buildings_mesh.load_buildings())
    n_trees = int(round(ctx.get("n_forest", 0) / 1000.0))
    n_villages = sum(1 for s in spawns if s[0] not in ("spawn_magliaso", "spawn_mid", "spawn_pura"))
    info = {
        "title": "Malcantone - Magliaso, Pura and around",
        "description": ("The Malcantone (Ticino, Switzerland) at 1:1 scale: about %d km2 between Lake Lugano, "
                        "Ponte Tresa, Agno, Arosio and Novaggio. Every real road and trail is drivable, with %d "
                        "bridges, %d buildings, about %d 000 trees and AI traffic. Built from open data. "
                        "Sources: (c) swisstopo; Canton Ticino cadastral survey; Federal Register of Buildings; "
                        "(c) OpenStreetMap contributors (ODbL); Copernicus DEM GLO-30 (c) DLR e.V. / Airbus."
                        % (round(km2), n_bridges, n_buildings, n_trees)),
        "previews": [f"{LEVEL_NAME}_preview.jpg"],
        "size": [TER_SIZE, TER_SIZE],
        "authors": "michi (pipeline: Claude)",
        "biome": "Ticino pre-Alps, chestnut woods, Lake Lugano",
        "roads": "Cantonal and village roads, forest roads, trails",
        "suitablefor": "Mountain road driving, off-road on trails",
        "features": "Real 1:1 scale, LiDAR terrain, 12 x 12 km, %d villages" % n_villages,
        "isAuxiliary": False, "supportsTraffic": True, "supportsTimeOfDay": True,
        # v3.0.40: Swiss rules for the AI and the traffic (keep right, no turning on red)
        "roadRules": {"rightHandDrive": False, "turnOnRed": False},
        # the traffic's vehicles: "region" picks the European ones (trafficUtils.getBaseGroupParams, 0.40, with
        # smart selections on); a country the game does not list (it knows usa/germany/italy/france/japan) weighs
        # no country over the others
        "country": "Switzerland", "region": "europe",
        "defaultSpawnPointName": spawns[0][0] if spawns else None,
        "spawnPoints": [{"objectname": s[0], "translationId": s[0]} for s in spawns],
    }
    json.dump(info, open(level_path("info.json"), "w"), indent=2)
    # player-facing documentation (sources, attribution, what differs from the older survey)
    here = os.path.dirname(os.path.abspath(__file__))
    readme = open(os.path.join(here, "README_livello.md"), encoding="utf-8").read()
    from config import NO_PHOTO
    if NO_PHOTO:
        # public variant: no imagery from the street panoramas in the level
        for a, b in PUBLIC_README:
            assert a in readme, a
            readme = readme.replace(a, b)
    open(level_path("README.md"), "w", encoding="utf-8").write(readme)
    ver = os.path.join(WORK, "validation_full", "VERIFICA.md")
    if os.path.exists(ver):
        shutil.copy(ver, level_path("VERIFICA.md"))
    # preview: the in-game shot at the top of the repository README (v3.0.40); the orthophoto if it is missing
    shot = os.path.join(here, "..", "verifica", "screenshots", "v3.0", "overview-novaggio-miglieglia.jpg")
    if os.path.exists(shot):
        shutil.copy(shot, level_path(f"{LEVEL_NAME}_preview.jpg"))
    else:
        import rasterio
        op = os.path.join(WORK, "ortho.tif")
        with rasterio.open(op if os.path.exists(op) else os.path.join(WORK, "ortho05.tif")) as s:
            a = s.read(out_shape=(3, 1024, 1024)).transpose(1, 2, 0)
        Image.fromarray(a).save(level_path(f"{LEVEL_NAME}_preview.jpg"), quality=88)
    json.dump({"header": {"name": "DecalData File", "comments": "", "version": 2}, "instances": {}},
              open(level_path("main.decals.json"), "w"))


STAGES = ["roads", "walls", "water", "terrain", "railway", "sky", "backdrop", "buildings", "guardrails", "fences",
          "markings", "ai", "props", "vegetation", "groundcover", "spawns"]


# (name, module, function, keyword arguments): the steps that finish the level, in this order
FINISH = [
    ("optimize", "optimize_level", "level_step", {}),            # v2.5: fewer, lighter shapes
    ("bare_concrete", "bare_concrete", "bare_concrete_step", {"report": True}),   # v3.1 review: no bare Concrete layer
    ("bare_paved", "bare_paved", "bare_paved_step", {"report": True}),   # v3.2: no bare Asphalt blobs by the houses
    ("grass", "groundcover", "grass_step", {}),                  # v2.6: the game's grass
    ("unpaved", "network_mesh", "unpaved_step", {}),             # v2.7: tracks flush with the ground
    ("markings", "markings_rules", "markings_rules_step", {"report": True}),   # v3.0: the road paint by the Swiss rules
    ("road_wear", "road_wear", "road_wear_step", {"report": True}),   # v3.0: tyre tracks and dirty edges
    ("yard_wear", "yard_wear", "yard_wear_step", {"report": True}),   # v3.1 review: blotches, edges, patches on the yards
    ("islands", "islands", "islands_step", {"report": True}),          # v3.0: raised islands, keep-right signs
    ("far_trees", "far_trees", "far_trees_step", {}),            # v2.7: far trees
    ("signs", "signs_net", "signs_step", {"report": True}),      # v2.7: road signs
    ("paved_edges", "network_mesh", "paved_edges_step", {"report": True}),   # v2.8: the ground first
    ("wall_fill", "walls", "wall_fill_step", {"report": True}),
    ("wall_doubles", "walls", "double_faces_step", {"report": True}),    # no wall face drawn twice
    ("wall_feet", "walls", "wall_feet_step", {"report": True}),          # v3.0: no wall foot over the ground
    ("wall_gaps", "walls", "wall_gaps_step", {"report": True}),          # v3.0.40: no groove between two walls
    ("wall_teeth", "wall_teeth", "wall_teeth_step", {"report": True}),   # v3.2: no terrain teeth in front of the walls
    ("wall_textures", "wall_textures", "wall_textures_step", {"report": True}),   # v3.2: grey gneiss walls from the photos
    ("understory", "understory", "understory_step", {"report": True}),
    ("lamps", "lamps", "lamps_step", {"report": True}),           # then what stands on it
    ("roadside", "poles", "roadside_step", {"report": True}),
    ("catenary", "railway", "catenary_step", {"report": True}),
    ("signs_more", "signs_more", "signs_more_step", {"report": True}),
    ("direction_signs", "direction_signs", "direction_signs_step", {"report": True}),   # v3.0: at the roundabouts
    ("motorway", "motorway", "motorway_step", {"report": True}),   # Ticino zones only: signs, gantries, delineators, SOS posts of the motorways
    ("lake", "water", "lake_step", {"report": True}),
    ("house_details", "buildings_mesh", "house_details_step", {"report": True}),
    ("edifici_veri", "edifici_veri", "edifici_veri_step", {"report": True}),   # v3.1: 19 buildings as the photos show them
    ("house_extras", "house_extras", "house_extras_step", {"report": True}),   # v3.0: flower boxes, woodpiles
    ("roof_details", "roof_details", "roof_details_step", {"report": True}),   # v3.1: roof rims, ridge caps
    ("fuel_stations", "fuel_stations", "fuel_stations_step", {"report": True}),   # v3.0: canopies, pumps, totems
    ("roof_posts", "roof_posts", "roof_posts_step", {"report": True}),   # v3.1: posts under the roofs nothing holds
    ("facade_relief", "facade_relief", "facade_relief_step", {"report": True}),  # v3.2: 3D frames, sills, shutters, parapets, post cladding
    ("tall_posts", "roof_posts", "tall_posts_step", {"report": True}),   # v3.4: no posts over 7.5 m (portal frames at Agno)
    ("street_life", "street_life", "street_life_step", {"report": True}),   # v3.0: bins, hydrants, terraces, mirrors
    ("shopfronts", "shopfronts", "shopfronts_step", {"report": True}),      # v3.0: parody shop signs, awnings, props
    ("parking", "parking", "parking_step", {"report": True}),        # v3.0 review: parking spots for the game's parked cars
    ("bus_shelters", "bus_shelters", "bus_shelters_step", {"report": True}),   # v3.0 review: shelters at the bus stops
    ("stop_paint", "stop_paint", "stop_paint_step", {"report": True}),   # v3.1: yellow paint of the bus stops, as photographed
    ("sidewalks", "sidewalks", "sidewalks_step", {"report": True}),   # v3.1: pavements on kerbs, what stands on them up
    ("roundabouts", "roundabouts", "roundabouts_step", {"report": True}),   # v3.1: green middles on kerbs, rings of setts
    ("road_seams", "road_seams", "road_seams_step", {"report": True}),   # v3.1.1: ramps, not steps, between road pieces
    ("road_humps", "road_humps", "road_humps_step", {"report": True}),   # v3.6: no single vertices out of the asphalt's plane
    ("pavements", "pavements", "pavements_step", {"report": True}),   # v3.6: every pavement level with its road, no ramps to the next one
    ("edge_bites", "edge_bites", "edge_bites_step", {"report": True}),   # v3.6: no notches and steps in the edge of the asphalt
    ("wall_tops", "wall_tops", "wall_tops_step", {"report": True}),   # v3.6: straight tops for the roadside walls (walls.roadside_runs has them too)
    ("zebra_photo", "zebra_photo", "zebra_photo_step", {"report": True}),   # 2026-12-27: the pedestrian crossings as the aerial photo has them
    ("straight_lines", "straight_lines", "straight_lines_step", {"report": True}),   # v3.6: the painted lines as smooth curves on the finished asphalt
    ("lines_orto", "lines_orto", "lines_orto_step", {"report": True}),   # 2026-12-30: lines, arrows, stop lines as the 10 cm aerial photo has them
    ("steep_skin", "steep_skin", "steep_skin_step", {"report": True}),   # v3.0: the steep banks round, not faceted
    ("steep_yards", "steep_skin", "steep_yards_step", {"report": True}),   # v3.1.1: no asphalt on the steep yard faces
    ("skin_grass", "steep_skin", "skin_grass_step", {"report": True}),   # v3.1.2: the meadow banks grass, not pale earth
    ("skin_blend", "steep_skin", "skin_blend_step", {"report": True}),   # v3.1.3: one look for the banks (a no-op after a build)
    ("skin_rock", "skin_rock", "skin_rock_step", {"report": True}),   # v3.2: the rock in the ground's colour, broken up
    ("terrain_spikes", "terrain_spikes", "terrain_spikes_step", {"report": True}),   # v3.4: lone terrain spikes, notches round the roundabout setts
    ("forest_mosaic", "forest_mosaic", "forest_mosaic_step", {"report": True}),   # v3.1: the forest floor as a mosaic
    ("forest_grass", "forest_mosaic", "grass_step", {"report": True}),   # v3.1.1: grass under the crowns too
    ("season", "season", "season_step", {"report": True}),   # v3.2: summer meadows and sky (October as a preset)
    ("vineyards_ground", "vineyards", "ground_step", {"report": True}),   # v3.0: vine rows on the final terrain
    ("ponte_magliaso", "ponte_magliaso", "ponte_magliaso_step", {"report": True}),   # v3.2: Magliasina bridges from the photos (railings, lattice truss)
    ("photo_details", "photo_details", "photo_details_step", {"report": True}),   # v3.2: hiking signposts, main road lamps, less clutter (street photos)
    ("da_renato", "da_renato", "da_renato_step", {"report": True}),   # v3.2: Ristorante Da Renato from michi's photos
    ("negozi_magliaso", "negozi_magliaso", "negozi_magliaso_step", {"report": True}),   # v3.2: McDonald's, Denner, Coop Pronto by hand
    ("distributori_magliaso", "distributori_magliaso", "distributori_magliaso_step", {"report": True}),   # v3.2: AVIA, Eni, ANFRA/Planet Gomme by hand
    ("fila_renato", "fila_renato", "fila_renato_step", {"report": True}),   # v3.3: the houses round Da Renato by hand
    ("edifici_mcd", "edifici_mcd", "edifici_mcd_step", {"report": True}),   # v3.2: the buildings round the McDonald's by hand (Coop, ...)
    ("pura_cantonale", "pura_cantonale", "pura_cantonale_step", {"report": True}),   # v3.3: the Cantonale houses of Pura by hand
    ("stazione_ponte_tresa", "stazione_ponte_tresa", "stazione_ponte_tresa_step", {"report": True}),   # v3.3: FLP terminus under its deck by hand
    ("tresa_bay", "tresa_bay", "tresa_bay_step", {"report": True}),   # v3.3: Tresa Bay Hotel at Ponte Tresa by hand
    ("lungolago_ponte_tresa", "lungolago_ponte_tresa", "lungolago_step", {"report": True}),   # v3.2: Ponte Tresa lakefront facades by hand
    ("hotel_sole", "hotel_sole", "hotel_sole_step", {"report": True}),   # v3.3: Hotel Villa del Sole (Ponte Tresa) by hand
    ("caslano_flp", "caslano_flp", "caslano_flp_step", {"report": True}),   # v3.3: Caslano FLP stop, Migros, Posta by hand
    ("coop_caslano", "coop_caslano", "coop_caslano_step", {"report": True}),   # v3.3: Coop, Raiffeisen, Posta of Caslano by hand
    ("municipio_caslano", "municipio_caslano", "municipio_caslano_step", {"report": True}),   # v3.2: Municipio of Caslano, its square and Piazza Lago
    ("battello", "battello", "battello_step", {"report": True}),   # v3.2: Osteria del Battello and the lake front row at Caslano
    ("gardenia_caslano", "gardenia_caslano", "gardenia_caslano_step", {"report": True}),   # v3.2: Albergo Gardenia, Caslano, by hand
    ("stazioni_flp", "stazioni_flp", "stazioni_flp_step", {"report": True}),   # v3.2: FLP Magliaso + Magliaso Paese by hand
    ("golf_club", "golf_club", "golf_club_step", {"report": True}),   # v3.2: Golf Club Lugano club house by hand
    ("raiffeisen_agno", "raiffeisen_agno", "raiffeisen_agno_step", {"report": True}),   # v3.2: Raiffeisen bank on the Agno square by hand
    ("agno_flp", "agno_flp", "agno_flp_step", {"report": True}),   # v3.3: Agno FLP station by hand from Commons photos
    ("neggio_municipio", "neggio_municipio", "neggio_municipio_step", {"report": True}),   # v3.3: Neggio town hall by hand
    ("novaggio_centro", "novaggio_centro", "novaggio_centro_step", {"report": True}),   # v3.3: Novaggio centre by hand
    ("ospedale_malcantonese", "ospedale_malcantonese", "ospedale_malcantonese_step", {"report": True}),   # v3.2: Ospedale Malcantonese (Castelrotto) restyled by hand
    ("breno", "breno", "breno_step", {"report": True}),   # v3.2: municipio + Crai of Breno by hand
    ("croce_bedigliora", "croce_bedigliora", "croce_bedigliora_step", {"report": True}),   # v3.3: wayside cross, junction below the Bedigliora scuola media
    ("caslano_giro2", "caslano_giro2", "caslano_giro2_step", {"report": True}),   # v3.4: Caslano Piccadilly + car wash, Quickservice, Denner, scuola media by hand
    ("scuole_paladina_agno", "scuole_paladina_agno", "scuole_paladina_agno_step", {"report": True}),   # v3.4: Agno old square, Casa Paladina, Caslano primary school by hand
    ("aranno", "aranno", "aranno_step", {"report": True}),   # v3.3: municipio of Aranno by hand
    ("cademario", "cademario", "cademario_step", {"report": True}),   # v3.3: Kurhaus Cademario + Hotel Cacciatori
    ("bioggio", "bioggio", "bioggio_step", {"report": True}),   # v3.3: Migros, SOCAR, Coop, Aldi of Bioggio
    ("curio_bedigliora", "curio_bedigliora", "curio_bedigliora_step", {"report": True}),   # v3.4: Curio municipio, Osteria, fuel station; Bedigliora scuola media
    ("magliasina_caslano", "magliasina_caslano", "magliasina_caslano_step", {"report": True}),   # v3.4: Magliasina bridge rails + signs, pastry shop, pink house, rustico, site fence, bus stop (michi's moto photos 1-3)
    ("colomba_tornanti", "colomba_tornanti", "colomba_tornanti_step", {"report": True}),   # v3.4: Osteria OC Colomba, hairpin banners, yellow house (michi's motorbike photos 4-6)
    ("salita_bosco", "salita_bosco", "salita_bosco_step", {"report": True}),   # v3.4: Cantonale Magliaso-Pura climb (orange house, Ronchetti wall + fences, ferns)
    ("pura_arrivo", "pura_arrivo", "pura_arrivo_step", {"report": True}),   # v3.4: way into Pura and the San Martino square dressed from michi's photos 10-12
    ("dogana_ponte_tresa", "dogana_ponte_tresa", "dogana_step", {"report": True}),   # v3.4.1: the Swiss customs of Ponte Tresa by hand (canopy, office on the lake, booth)
    ("negozi_ovest", "negozi_ovest", "negozi_ovest_step", {"report": True}),   # v3.4.1: shops of Sessa, Lema villages and Bedigliora by hand
    ("negozi_d", "negozi_d", "negozi_d_step", {"report": True}),   # v3.4.1: shops of Bioggio, Manno, Gravesano, Cademario, Mugena by hand
    ("negozi_novaggio", "negozi_novaggio", "negozi_novaggio_step", {"report": True}),   # v3.4.1: the 12 shops, post office and bank of Novaggio by hand
    ("negozi_c", "negozi_c", "negozi_c_step", {"report": True}),   # v3.4.1: shops of Magliaso and Agno by hand (Panetteria Magliasino, Spartana Bike, ACCONCIATURE, istampo)
    ("negozi_caslano", "negozi_caslano", "negozi_caslano_step", {"report": True}),   # v3.5: the shops of Caslano by hand (pharmacies, salons, florist, KRAI, MDM, the Nautica boathouse)
    ("benzinai", "benzinai", "benzinai_step", {"report": True}),   # v3.4: the other petrol stations by hand (Italy's pumps) + refuel points of the hand-made ones
    ("ristoranti", "ristoranti", "ristoranti_step", {"report": True}),   # v3.4.1: the restaurants, grottos and bars by hand (dati/ristoranti.json)
    ("luoghi", "luoghi", "luoghi_step", {"report": True}),   # Ticino zones: the castles of Bellinzona (dati/luoghi_ticino.json)
    ("lugano", "lugano", "lugano_step", {"report": True}),   # Lugano by hand from free photos: Piazza Riforma, Riva Albertolli, LAC, the lake promenade
    ("lugano_riva", "lugano_riva", "riva_step", {"report": True}),   # Lugano by hand: Piazza Luini, Riva Vela, Piazza Rezzonico, Piazza Manzoni, Casinò, Villa Ciani
    ("lugano_casino", "lugano_casino", "casino_step", {"report": True}),   # Lugano by hand: Casinò, Palazzo dei Congressi, Piazza Castello, Piazza Indipendenza, Parco Ciani wall
    ("bellinzona_centro", "bellinzona_centro", "centro_step", {"report": True}),   # Bellinzona by hand: Collegiata, its square, Palazzo Civico, finish of Castelgrande
    ("castelli_bellinzona", "castelli_bellinzona", "castelli_step", {"report": True}),   # Bellinzona by hand: the castles of Montebello and Sasso Corbaro
    ("locarno_centro", "locarno_centro", "centro_step", {"report": True}),   # Locarno by hand: Castello Visconteo, Piazza Grande
    ("madonna_sasso", "madonna_sasso", "madonna_step", {"report": True}),   # Locarno by hand: sanctuary of the Madonna del Sasso, its funicular
    ("chiasso", "chiasso", "chiasso_step", {"report": True}),   # Chiasso by hand: the road crossing, the Corso, Piazza Indipendenza, San Vitale and the town hall
    ("mendrisio_centro", "mendrisio_centro", "centro_step", {"report": True}),   # Mendrisio by hand: church, Corso Bello, Via Stella
    ("morcote", "morcote", "morcote_step", {"report": True}),   # Morcote by hand: the arcades of the lake front, the quay, Santa Maria del Sasso
    ("gottardo", "gottardo", "gottardo_step", {"report": True}),   # the Gotthard Pass by hand: hospice, museum, hotel, monuments, the water of the small lakes
    ("brissago", "brissago", "brissago_step", {"report": True}),   # the Brissago islands by hand: Villa Emden, the park with the Roman bath, the landing stage, Sant'Apollinare
    ("mogno", "mogno", "mogno_step", {"report": True}),   # the church of Mario Botta at Mogno by hand, its court and square, the houses of the village
    ("corippo", "corippo", "corippo_step", {"report": True}),   # the village of Corippo by hand: church, bell tower, inn, stone houses
    ("sonogno", "sonogno", "sonogno_step", {"report": True}),   # the village of Sonogno by hand: church, bell tower, oven, stone houses
    ("gurin", "gurin", "gurin_step", {"report": True}),   # the Walser village of Bosco Gurin by hand: church, houses of beams, the barns of the Ferder
    ("foroglio", "foroglio", "foroglio_step", {"report": True}),   # Foroglio in Val Bavona by hand: the village of stone, its lanes and bridge, the waterfall
    ("ambri", "ambri", "ambri_step", {"report": True}),   # the Gottardo Arena of Ambrì by hand, the runway and the driving yard of the old aerodrome before it
    ("licei_lugano", "licei_lugano", "licei_step", {"report": True}),   # the two high schools of Lugano by hand: Palazzo degli Studi, library, science building, Savosa
    ("piazza_dante", "piazza_dante", "dante_step", {"report": True}),   # Lugano by hand: Piazza Dante with the department store
    ("via_nassa", "via_nassa", "nassa_step", {"report": True}),   # Lugano by hand: Via Nassa and the cathedral of San Lorenzo
    ("pensilina", "pensilina", "pensilina_step", {"report": True}),   # Lugano by hand: the bus terminal on Corso Pestalozzi and the houses round it
    ("lugano_tre", "lugano_tre", "tre_step", {"report": True}),   # Lugano by hand: the arena of Cornaredo, the USI campus, the funicular of Monte Brè
    ("ascona", "ascona", "ascona_step", {"report": True}),   # Ascona by hand: the houses of the lake front, the bell tower, the quay with planes and terraces
    ("generoso", "generoso", "generoso_step", {"report": True}),   # the top of Monte Generoso by hand: Fiore di pietra, station, chapel, summit
    ("airolo", "airolo", "airolo_step", {"report": True}),   # Airolo by hand: the station, the church, the houses along the main street
    ("rivera", "rivera", "rivera_step", {"report": True}),   # Rivera by hand: the water park with its slides, the lower station of the Monte Tamaro gondola
    ("tamaro_linea", "rivera_linea", "linea_step", {"report": True}),   # the ropes, pylons and cabins of that gondola up to Alpe Foppa (two zones)
    ("foppa", "foppa", "foppa_step", {"report": True}),   # Alpe Foppa on Monte Tamaro by hand: Botta's church, the hall of the gondola, the restaurant
    ("gandria", "gandria", "gandria_step", {"report": True}),   # Gandria by hand: the houses in the water, San Vigilio, the landing stage and its terraces
    ("biasca", "biasca", "biasca_step", {"report": True}),   # Biasca by hand: San Pietro e Paolo, San Carlo, the houses along Via Lucomagno
    ("faido", "faido", "faido_step", {"report": True}),   # Faido by hand: Sant'Andrea, Casa Selvini, Piazza Franscini, the houses along Via San Gottardo
    ("giornico", "giornico", "giornico_step", {"report": True}),   # Giornico by hand: the two stone bridges, San Nicolao
    ("san_salvatore", "san_salvatore", "salvatore_step", {"report": True}),   # the funicular of Monte San Salvatore by hand, from Paradiso to the top, and the summit (two zones)
    ("paradiso", "paradiso", "paradiso_step", {"report": True}),   # Paradiso by hand: the lake front with its hotels and the fountain, the railway station
    ("ospedale_civico", "ospedale_civico", "ospedale_civico_step", {"report": True}),   # Lugano by hand: the Ospedale Civico, the heart centre, the helicopter pad
    ("stazioni_ticino", "stazioni_ticino", "stazioni_step", {"report": True}),   # Ticino zones: the stations of Lugano, Bellinzona, Locarno, Chiasso, Mendrisio by hand
    ("cadenazzo", "cadenazzo", "cadenazzo_step", {"report": True}),   # Cadenazzo by hand: the Cantonale round the new traffic lights, junction, portals, houses
    ("trevano", "trevano", "trevano_step", {"report": True}),   # the campus of Trevano by hand: professional school, former Centro studi, lower secondary school
    ("icec", "icec", "icec_step", {"report": True}),   # Bellinzona by hand: the school of commerce by the river and what stands round it (zone ti_1_3)
    ("liceo_mendrisio", "liceo_mendrisio", "liceo_step", {"report": True}),   # Mendrisio by hand: the Liceo cantonale, its gymnasiums and car park deck
    ("mendrisio", "mendrisio", "mendrisio_step", {"report": True}),   # Mendrisio by hand: the KFC at the motorway exit, the FoxTown with its casino
    ("cinestar", "cinestar", "cinestar_step", {"report": True}),   # the Cinestar cinema of Lugano by hand, its car park, the ticket gates of the ice rink
    ("cpt_locarno", "cpt_locarno", "cpt_locarno_step", {"report": True}),   # Locarno by hand: the technical school, the emergency centre, the exhibition hall, the houses round them
    ("mcd_locarno", "mcd_locarno", "mcd_locarno_step", {"report": True}),   # Locarno by hand: the restaurant beside the station, the portal, the shops
    ("muralto", "muralto", "muralto_step", {"report": True}),   # Locarno by hand: the houses round the station, Via Stazione, the station square
    ("via_zurigo", "via_zurigo", "via_zurigo_step", {"report": True}),   # Lugano by hand: the houses along Via Zurigo and the lower Via San Gottardo, railings, boards, the gantry
    ("lugano_sud", "lugano_sud", "lugano_sud_step", {"report": True}),   # Grancia by hand: Centro Lugano Sud, the round centre, the halls and shops round them
    ("aree_a2", "aree_a2", "aree_a2_step", {"report": True}),   # the service areas of the A2 by hand: Bellinzona Sud and Nord, Coldrerio on both sides
    ("serfontana", "serfontana", "serfontana_step", {"report": True}),   # Morbio Inferiore by hand: the shopping centre, its roof and multi-storey car parks
    ("riva", "riva", "riva_step", {"report": True}),   # Riva San Vitale by hand: the baptistery, San Vitale, Santa Croce, the houses of Piazza Grande
    ("melide", "melide", "melide_step", {"report": True}),            # Melide by hand: the miniature park at the causeway, its entrance, the houses along the Cantonale
    ("shore", "shore", "shore_step", {"report": True}),   # jetties, posts, boats of a lake front from the laser and the aerial photo (after fsdviz)
    ("aeroporto", "aeroporto", "aeroporto_step", {"report": True}),   # the airport of Agno by hand: runway, apron, terminal, tower, hangars, planes (both levels)
    ("manno", "manno", "manno_step", {"report": True}),   # Manno by hand: Via Cantonale with its offices and halls, the old core, the roundabout with the globes
    ("case_auto", "case_auto", "case_auto_step", {"report": True}),   # v3.5: every other house dressed like the hand-made ones (pieces, tones from their palette)
    ("catene", "catene", "catene_step", {"report": True}),   # v3.5: the other chain stores: fascia, name and pylon as the hand-made ones
    ("cartelloni", "cartelloni", "cartelloni_step", {"report": True}),   # v3.5: roadside F12 boards where Mapillary saw ads
    ("benzinai_auto", "benzinai_auto", "benzinai_auto_step", {"report": True}),   # v3.5: the petrol stations no hand step built, from the hand-made kit
    ("vanilla_plants", "vanilla_plants", "vanilla_plants_step", {"report": True}),   # v3.4.1: BeamNG's own hedges, bushes, trees and ferns in place of the drawn ones
    ("vanilla_palms", "palms", "vanilla_palms_step", {"report": True}),   # v3.3.1: Italy's fan palms, not the drawn ones
    ("tall_hedges", "vanilla_plants", "tall_hedges_step", {"report": True}),   # v3.4.1: photo hedges over 2.2 m as Italy's bushes
    ("rock_faces", "rock_faces", "rock_faces_step", {"report": True}),   # v3.4.1: the cut rock as Italy's rockface meshes, as the game's cliffs
    ("lavertezzo", "lavertezzo", "lavertezzo_step", {"report": True}),   # Lavertezzo by hand: Ponte dei Salti, the gorge and its pools, church, stone houses
    ("diga_verzasca", "diga_verzasca", "diga_step", {"report": True}),   # the Verzasca dam by hand: arch, crest road, spillways
    ("opacity_maps", "opacity_maps", "opacity_maps_step", {"report": True}),   # v3.3.1: cut-outs need an opacityMap (palms, plants, letters)
    ("via_golf", "via_golf", "via_golf_step", {"report": True}),   # v3.4: Via Golf underpass under the FLP by hand (abutments, deck, railing)
    ("one_ground", "one_ground", "one_ground_step", {"report": True}),   # v3.6: the terrain takes the place of the terrain skin (after all that stands on it)
    ("ambient_sounds", "ambient_sounds", "ambient_sounds_step", {"report": True}),   # v3.0.40: rivers, streams, the lake
    ("races", "races", "races_step", {"report": True}),          # v3.0.40: time trials over the AI roads
    ("radars", "radars", "radars_step", {"report": True}),        # v3.2: fixed speed cameras with Swiss fines
    ("pasta_bus", "pasta_bus", "pasta_bus_step", {"report": True}),   # v3.6: the yellow bus and the police cars, vehicles/ beside levels/
    ("props_off_road", "props_off_road", "props_off_road_step", {"report": True}),   # v3.4: lamps/poles standing on the carriageway moved off it or dropped
    ("ai_graph", "ai_graph", "ai_graph_step", {"report": True}),   # v3.3: the AI network as map.lua must read it, spawns off the lanes
    ("traffic_lights", "traffic_lights", "traffic_lights_step", {"report": True}),   # v3.6: working lights at the OSM signals (on the final AI roads)
    ("pensilina_lights", "pensilina", "lights_step", {"report": True}),   # the lights at the bus terminal of Lugano out from under the canopy
    ("verge_grass", "verge_grass", "verge_grass_step", {"report": True}),   # v3.2: short grass on the verges
    ("edge_blend", "edge_blend", "edge_blend_step", {"report": True}),   # v3.4: no hard line between wood and meadow
    ("bank_ground", "bank_ground", "bank_ground_step", {"report": True}),   # v3.6: the banks in one look, their ground not stretched
    ("ground_colours", "ground_colours", "ground_colours_step", {"report": True}),   # v3.6: no black meadows: the base colours where they belong
    ("road_lips", "road_lips", "road_lips_step", {"report": True}),   # v3.5: the asphalt edge a slope, not a vertical lip (#15, tyres)
    ("edge_lips", "edge_lips", "edge_lips_step", {"report": True}),   # v3.6: the slopes road_lips left out, on the ground as it is now
    ("tunnels", "tunnels", "tunnels_step", {"report": True}),   # Ticino zones only (zone_steps.ZONE_ONLY): tunnels and galleries, holes in the final terrain
    ("madonna_passaggio", "madonna_sasso", "passage_step", {"report": True}),   # the footpath's tunnel out of the terrace, which has its own walk
    ("airolo_portale", "airolo", "portale_step", {"report": True}),   # the south portal of the Gotthard road tunnel by hand, fitted to the two mouths tunnels made
    ("passaggi", "passaggi", "passaggi_step", {"report": True}),   # Ticino zones: the passages for people under the station of Lugano, their stairs and ramps
    ("rampe_lugano", "rampe_lugano", "rampe_step", {"report": True}),   # Lugano: the car park under Piazza Castello to drive through, the dead ramps at the LAC and in Paradiso closed
    ("via_zurigo_tunnel", "via_zurigo_tunnel", "via_zurigo_tunnel_step", {"report": True}),   # Lugano by hand: the stone portals, the vault, the tiles and lamps of the tunnel at the end of Via Zurigo
    ("deck_notches", "deck_notches", "deck_notches_step", {"report": True}),   # Ticino zones: notches of the lane between a bridge deck and the road that meets it closed (Mendrisio)
    ("forest_props", "forest_props", "forest_props_step", {"report": True}),   # v3.2: street objects as forest items
    ("lod", "lod", "lod_step", {"report": True}),   # v3.2: Beamtal-like detail levels, culls, the skin's collision mesh
    ("same_textures", "same_textures", "same_textures_step", {"report": True}),   # v3.0.40: one file per texture
    ("game_paths", "game_paths", "game_paths_step", {"report": True}),   # v3.0.40: the game's files where 0.40 keeps them
    ("compile_shapes", "compile_shapes", "compile_shapes_step", {"report": True}),   # v3.2: .cdae (MAGLIASO_CDAE=1 only)
    ("roofs_two_sided", "roofs_two_sided", "roofs_two_sided_step", {"report": True}),   # v3.4: roofs drawn from below too (last: the houses write materials)
    # v3.5, the light map: these need the compiled .cdae shapes, in this order
    ("spawn_previews", "spawn_previews", "spawn_previews_step", {"report": True}),   # a picture and a name for every spawn point
    ("perf_clean", "perf_clean", "clean_step", {"report": True}),   # duplicates, things off the map, unused materials
    ("perf_collision", "perf_collision", "collision_step", {"report": True}),   # own light collision shapes (reads the finest drawn level: before what coarsens it)
    ("perf_joints", "perf_joints", "joints_step", {"report": True}),   # no walls between two paved pieces (after road_lips)
    ("perf_trim", "perf_trim", "trim_step", {"report": True}),   # building trim nobody can see, coarser rails
    ("perf_hidden", "perf_hidden", "hidden_step", {"report": True}),   # faces buried in walls, roofs and ground
    ("perf_edges", "perf_edges", "edges_step", {"report": True}),   # atlas borders, loose props to the forest (after perf_trim)
    ("perf_models", "perf_models", "models_step", {"report": True}),   # second detail level for heavy models
    ("perf_distance", "perf_distance", "distance_step", {"report": True}),   # sizes at which small things stop being drawn
    ("perf_far", "perf_far", "far_step", {"report": True}),   # far buildings and roads on one blurred material
    ("perf_textures", "perf_textures", "textures_step", {"report": True}),   # textures cropped to the part in use
    ("perf_atlas", "perf_atlas", "atlas_step", {"report": True}),   # the scattered building atlases packed into smaller sheets
    ("perf_settings", "perf_settings", "settings_step", {"report": True}),   # level settings, backdrop
    ("perf_forest", "perf_forest", "forest_step", {"report": True}),   # pairs of verge tufts as one item
    ("perf_stream", "perf_stream", "stream_step", {"report": True}),   # near shapes loaded in tiles round the car (last of the shape steps: cuts files up)
    ("rails_fix", "rails_fix", "rails_fix_step", {"report": True}),   # v3.6: the guard rails in one line, along the edge of the finished road (reads the streamed shapes)
    ("race_ground", "race_ground", "race_ground_step", {"report": True}),   # v3.6: the time trials a released level lacks, all of them at the height of its roads
    ("perf_race", "perf_race", "race_step", {"report": True}),   # the shapes along each time trial (reads stream/)
    ("tunnel_passages", "tunnel_passages", "tunnel_passages_step", {"report": True}),   # v3.8, Ticino zones only: no building across a road tunnel
    ("lane_clear", "lane_clear", "lane_clear_step", {"report": True}),   # v3.9, Ticino zones only: no wall, house or tub across a lane (needs the finished level)
    ("drive_check", "drive_check", "drive_check_step", {"report": True}),   # v3.8: every AI road driven over the finished level (a report)
    ("citta", "citta", "citta_step", {"report": True}),   # cities of the Ticino zones only: blocks, palazzi and offices with facades by rule (dati/citta.json)
    ("under_decks", "under_decks", "under_decks_step", {"report": True}),   # Ticino zones only: no roof out of the deck of a bridge above it (after citta, on the finished level)
    ("mouth_ramps", "mouth_ramps", "mouth_ramps_step", {"report": True}),   # Ticino zones only: a side road that begins on the deck of a bridge comes up to its edge (on the finished level, before the plants)
    ("lugano_corsie", "lugano_corsie", "lugano_corsie_step", {"report": True}),   # Lugano only: a wall in the crossing of Piazza Indipendenza, the deck of the ramp of Paradiso over the lane beside it
    # off (michi, 2026-12-28: "lascia perdere l'acqua intanto"); with it finish_guard.STEPS, water.THICK 16 and beamng/swap/all_lines.txt:
    # ("acqua", "acqua", "acqua_step", {"report": True}),    # water to drive into: Rivers in the beds, lakes with a deep volume, water in the small lakes
    ("one_tree", "one_tree", "one_tree_step", {"report": True}),   # 2026-12-29: the far trees in the game's own models (before trees_off_houses, which looks at their crowns)
    ("trees_off_houses", "trees_off_houses", "trees_off_houses_step", {"report": True}),   # 2026-12-28: no tree in a house, no crown deep in one (after every step that builds houses)
    ("entrance_signs", "entrance_signs", "entrance_signs_step", {"report": True}),   # Ticino zones only: where each motorway entrance leads, on the roads before it and at the fork
    ("dirt_roads", "dirt_roads", "dirt_roads_step", {"report": True}),   # 2026-12-28: gravel and earth roads with wheel tracks, grass, leaves (on the finished level)
    ("house_looks", "house_looks", "house_looks_step", {"report": True}),   # 2026-12-31, Ticino zones only: the generated houses with photo surfaces (CC0), calmer colours, rafters, dirt, windows on blank fronts (after every step that builds or cuts houses)
    ("calm_lines", "calm_lines", "calm_lines_step", {"report": True}),   # 2026-12-31, Ticino zones only: tops of walls without waves, pavements without fins, yards with a line for an edge, no ground up the fronts (before clean_ground)
    ("low_tubes", "low_tubes", "low_tubes_step", {"report": True}),   # 2026-12-31, Ticino zones only: no mound over a shallow railway tunnel on a street or a square
    ("clean_ground", "clean_ground", "clean_ground_step", {"report": True}),   # 2026-12-31, Ticino zones only: no ground through roads, tracks, floors and roofs, no blades before walls (after every step that moves the ground)
    ("street_ground", "street_ground", "street_ground_step", {"report": True}),   # 2026-12-31, Ticino zones only: the paint over the wear, an asphalt of their own for the yards (before stone_kerbs)
    ("piazze", "piazze", "piazze_step", {"report": True}),   # 2026-12-31, Ticino zones only: the empty squares with a paving, fountains, trees, benches, cafes (after clean_ground: on the final ground)
    ("stone_kerbs", "stone_kerbs", "stone_kerbs_step", {"report": True}),   # 2026-12-31, Ticino zones only: granite kerb stones and an asphalt of their own for the pavements (after every step that moves a pavement)
    ("shared_edits", "shared_edits", "shared_edits_step", {"report": True}),   # 2026-12-30, Ticino zones only: the changes made in the Godot editor or the World Editor (shared/edits), after every step that places something
    ("zone_names", "zone_names", "zone_names_step", {"report": True}),   # Ticino zones only: what one zone drew itself named by its content
    ("textures_dds", "textures_dds", "textures_dds_step", {"report": True}),   # 2026-12-29, Malcantone only, ALWAYS the last: the level's PNG textures as DDS (no cooking in the first drive)
    # wheel_ramps (invisible ramps against tyre punctures) is NOT here: in the game as many tyres went flat with it as without
    # (2026-12-24, docs/lezioni/strade_e_cordoli.md)
]


# which steps run in a Ticino zone (config.ZONE) and which only there: zone_steps.py
# each step in a child process (a zone: always; the Malcantone, whose build runs in one process, with MAGLIASO_STEP_FORK=1)
STEP_FORK = hasattr(os, "fork") and os.environ.get("MAGLIASO_STEP_FORK", "1" if ZONE else "0") != "0"


def props_group():
    """A zone with no prop at all (ti_2_0) has no props group: many finish steps add theirs to it, so make it empty."""
    mg = os.path.join(LEVEL_DIR, "main", "MissionGroup")
    pf = os.path.join(mg, "props", "items.level.json")
    if os.path.exists(pf):
        return
    os.makedirs(os.path.dirname(pf), exist_ok=True)
    open(pf, "w").close()
    top = os.path.join(mg, "items.level.json")
    rows = [json.loads(l) for l in open(top, encoding="utf-8") if l.strip()] if os.path.exists(top) else []
    if not any(r.get("name") == "props" for r in rows):
        rows.append({"name": "props", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "MissionGroup"})
        with open(top, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n")
    print("props group made (the level had none)", flush=True)


def nothing_there(e):
    """An error of a step that met no data at all (concatenate of nothing, max of an empty array): a sparse Ticino zone
    (mountains, a strip of Switzerland) has steps with nothing to do, and every such step crashed one at a time. A group
    the stages never made (no buildings at all in ti_m3_1: no buildings/items.level.json) is nothing there too."""
    if isinstance(e, KeyError):
        return "items.level.json" in str(e)
    return isinstance(e, ValueError) and any(m in str(e) for m in (
        "need at least one array to concatenate", "zero-size array to reduction operation"))


LINKED = (".dae", ".cdae", ".png", ".dds", ".jpg", ".ogg")      # the bulk of a level: new files take the place of old ones


class Before:
    """The level as it was before a step: hard links for the shapes and textures (nothing writes into those, a step puts a
    new file in their place), copies of the small files."""

    def __init__(self):
        self.at = os.path.join(os.path.dirname(os.path.dirname(LEVEL_DIR)), ".before_step")   # same disk, not in levels/
        self.linked = {}                             # {path in self.at: (size, time)}
        self.drop()
        part = self.at + ".part"                     # self.at is there only while it is whole (left_behind)

        def copy(src, dst):
            if src.lower().endswith(LINKED):
                os.link(src, dst)
                st = os.stat(dst)
                self.linked[self.at + dst[len(part):]] = (st.st_size, st.st_mtime_ns)
            else:
                shutil.copy2(src, dst)
        shutil.copytree(LEVEL_DIR, part, copy_function=copy)
        os.rename(part, self.at)

    def drop(self):
        shutil.rmtree(self.at + ".part", ignore_errors=True)
        if os.path.isdir(self.at):
            os.rename(self.at, self.at + ".part")
            shutil.rmtree(self.at + ".part", ignore_errors=True)

    @classmethod
    def left_behind(cls):
        """The copy an interrupted build left (the build itself was killed in the middle of a step), or None."""
        self = cls.__new__(cls)
        self.at = os.path.join(os.path.dirname(os.path.dirname(LEVEL_DIR)), ".before_step")
        self.linked = {}
        return self if os.path.isdir(self.at) else None

    def put_back(self):
        """The level is the one before the step again. Returns the linked files the step wrote into (none, or the level
        is not quite the one before)."""
        bad = [p for p, was in self.linked.items() if (os.stat(p).st_size, os.stat(p).st_mtime_ns) != was]
        shutil.rmtree(LEVEL_DIR)
        os.rename(self.at, LEVEL_DIR)
        return [os.path.relpath(p, self.at) for p in bad]


def run_step(root, name, mod, fn, kw, reg=None):
    """run_one; in a Ticino zone the level is put back as it was when an optimisation step stopped half way, and when
    any step failed: the build then stops, and its level can go on from there with a fixed step (zone_finish_part.yml keeps
    it: ti_0_0 lost 97 minutes of finishing steps to a fault of steep_skin, 2026-12-23). reg: the record of the steps,
    the failed one taken out of it again."""
    if not ZONE:
        return run_one(root, name, mod, fn, kw)
    before = Before()
    try:
        note = run_one(root, name, mod, fn, kw)
        if note and name.startswith("perf_") and "BrokenProcessPool" in note and tilepool.workers() > 1:
            # a worker killed for memory: once more with one process, not a zone without this step
            print(f"finish: {name} {note}; again with one process", flush=True)
            before.put_back()
            before = Before()
            many = os.environ["TILE_WORKERS"]
            os.environ["TILE_WORKERS"] = "1"
            try:
                note = run_one(root, name, mod, fn, kw)
            finally:
                os.environ["TILE_WORKERS"] = many
    except BaseException:
        bad = before.put_back()
        for d in glob.glob(os.path.join(root, ".level_step_*")):       # what a killed step had made (bng.LevelWriter)
            shutil.rmtree(d, ignore_errors=True)
        if bad:
            print(f"finish: the level is not the one before {name}: the step wrote into {len(bad)} files: "
                  f"{' '.join(bad[:5])}", flush=True)
        else:
            if reg is not None:
                import finish_guard as fg
                reg["history"].pop()                  # "started"
                fg.save(LEVEL_DIR, reg)
            print(f"finish: the level is again the one before {name}", flush=True)
        raise
    if note and name.startswith("perf_"):
        bad = before.put_back()
        if bad:
            print(f"finish: {name} wrote into {len(bad)} files of the level before it: {' '.join(bad[:5])}", flush=True)
    else:
        before.drop()
    return note


def run_one(root, name, mod, fn, kw):
    """One finish step. None when it ran; in a Ticino zone a note instead of an error when it met no data at all
    (nothing_there), and for the optimisation steps (perf_*) whatever stopped them, with the level put back as it was
    before (perf_* only ever replace files, so a copy made of hard links holds): a zone is hours of work, and it looks
    the same without one of them."""
    import importlib
    import traceback

    def note_of(e):
        if not ZONE or not (nothing_there(e) or name.startswith("perf_")):
            return None
        at = traceback.extract_tb(e.__traceback__)[-1]
        what = "nothing there" if nothing_there(e) and not name.startswith("perf_") else "stopped"
        return f"{what}: {type(e).__name__}: {str(e)[:200]} ({os.path.basename(at.filename)}:{at.lineno})"
    if not STEP_FORK:
        try:
            getattr(importlib.import_module(mod), fn)(root, **kw)
        except Exception as e:
            note = note_of(e)
            if note is None:
                raise
            traceback.print_exc()
            return note
        return None
    # in a child process: the memory a step leaves behind added up from one step to the next and the 14 GB server ran
    # out of it after two hours of steps (Ticino zone ti_1_0)
    sys.stdout.flush()
    sys.stderr.flush()
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        code = 0
        try:
            os.setpgid(0, 0)                         # with its workers in a group of its own
            os.close(r)
            getattr(importlib.import_module(mod), fn)(root, **kw)
        except BaseException as e:
            traceback.print_exc()
            note = note_of(e) if isinstance(e, Exception) else None
            code = 3 if note else 1
            os.write(w, (note or "").encode()[:2000])
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    os.close(w)
    try:
        status = os.waitpid(pid, 0)[1]
    finally:
        # the workers of a step that was killed (out of memory) wait for ever with the log's pipe open, and the job with
        # them until its 6 h limit
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    with os.fdopen(r, "rb") as f:                    # at most 2000 bytes: they fit in the pipe
        note = f.read().decode("utf-8", "replace")
    if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 3:
        return note or "nothing there"
    if status:
        raise SystemExit(f"finish step {name} failed (wait status {status})")
    return None


def finish(names=None, force=False, after=None, rest=False, minutes=None):
    """The FINISH steps (all, those named, those after the step `after`, or with `rest` those the level's record does not
    have yet) on the level folder. A step that is not idempotent (finish_guard.STEPS) is refused, before anything
    runs, when the level's record (finish_steps.json) has it already or the level has no record, unless force; each
    step is written into the record before and after it runs. minutes: start no step after so many minutes (the
    build of a zone goes on in the next job with `rest`). Returns the names of the steps left for later."""
    import finish_guard as fg
    fg.require_order(FINISH)
    if names:
        unknown = [n for n in names if n not in {f[0] for f in FINISH}]
        if unknown:                                 # before: a misspelt step was skipped without a word
            sys.exit(f"build_level.py: no finish step {' '.join(unknown)} (see --help)")
    if not os.path.isdir(LEVEL_DIR):
        sys.exit(f"build_level.py: no level at {LEVEL_DIR}")
    todo = [f for f in FINISH if not names or f[0] in names]
    if after:
        order = [f[0] for f in FINISH]
        if after not in order:
            sys.exit(f"build_level.py: no finish step {after} (see --help)")
        todo = todo[order.index(after) + 1:]
    reg = fg.load(LEVEL_DIR)
    if rest and reg and reg["history"] and reg["history"][-1].get("state") == "started":
        before = Before.left_behind()
        if before:
            before.put_back()
            reg = fg.load(LEVEL_DIR)
            print(f"finish: the level is again the one before {reg['history'].pop()['step']}", flush=True)
            fg.save(LEVEL_DIR, reg)
    if rest:
        todo = [f for f in todo if fg.state(reg, f[0]) not in ("done", "skipped")]
    try:
        warnings = fg.plan(reg, [f[0] for f in todo], force)
    except fg.FinishError as e:
        sys.exit(f"build_level.py --finish: {e}")
    for w in warnings:
        print("warning:", w, flush=True)
    if reg is None:
        reg = fg.new(LEVEL_NAME, "--finish on a level without a record", before_unknown=True)
    root = os.path.dirname(os.path.dirname(LEVEL_DIR))       # the folder that holds levels/<name>/
    rdir = os.path.join(WORK, "reports")
    os.makedirs(rdir, exist_ok=True)
    os.environ.setdefault("MAGLIASO_OSM_PINNED", "1")        # OpenStreetMap from the extract in beamng/dati
    if ZONE:
        props_group()
    late, t_start = [], time.time()
    for name, mod, fn, kw in todo:
        why = zone_steps.skip(name)
        if why:
            print(f"== finish: {name} left out: {why}", flush=True)
            fg.mark(reg, name, "skipped", note=why)
            fg.save(LEVEL_DIR, reg)
            continue
        if late or (minutes is not None and time.time() - t_start > minutes * 60):
            late.append(name)
            continue
        kw = dict(kw)
        if kw.get("report"):
            kw["report"] = os.path.join(rdir, f"{name}.json")
        forced = force and not fg.STEPS[name]["idempotent"]
        fg.mark(reg, name, "started", forced=forced)
        fg.save(LEVEL_DIR, reg)
        t0 = time.time()
        print(f"== finish: {name} ({mod}.{fn})", flush=True)
        note = run_step(root, name, mod, fn, kw, reg)
        if note:                                   # ::warning: on the page of the GitHub run
            print(f"::warning title={LEVEL_NAME}: {name} left out::{note}", flush=True)
        fg.mark(reg, name, "done", forced=forced, seconds=time.time() - t0, note=note)
        fg.save(LEVEL_DIR, reg)                    # after the step: a step that rewrote the folder cannot lose it
        print(f"[finish {name}: {time.time() - t0:.0f} s]", flush=True)
    if late:
        print(f"finish: {len(late)} steps left for the next run (--finish --rest): {' '.join(late)}", flush=True)
    return late


def main():
    flags = {a for a in sys.argv[1:] if a.startswith("-")}
    if flags & {"-h", "--help"}:                    # before: --help ran the whole build (it is not a stage name)
        print(__doc__)
        print("stages:", " ".join(STAGES))
        print("finish steps:", " ".join(step[0] for step in FINISH))
        print("level folder:", LEVEL_DIR)
        return
    known = {"--finish", "--reuse-roads", "--force", "--finish-after", "--rest", "--resume", "--no-finish"}
    known |= {a for a in flags if re.fullmatch(r"--minutes=\d+", a)}
    if flags - known:
        sys.exit(f"build_level.py: unknown option(s) {' '.join(sorted(flags - known))} (see --help)")
    import finish_guard as fg
    try:
        fg.require_order(FINISH)                    # at once, not after the hours of the stages
    except fg.FinishError as e:
        sys.exit(f"build_level.py: {e}")
    minutes = next((int(a.split("=")[1]) for a in flags if a.startswith("--minutes=")), None)
    if "--finish" in sys.argv[1:]:
        finish([a for a in sys.argv[1:] if not a.startswith("--")], force="--force" in flags, rest="--rest" in flags,
               minutes=minutes)
        return
    if "--finish-after" in sys.argv[1:]:                 # build_level.py --finish-after <step>: the rest of the chain
        k = sys.argv.index("--finish-after") + 1
        if k >= len(sys.argv) or sys.argv[k].startswith("--"):
            sys.exit("build_level.py: --finish-after needs the name of a finish step (see --help)")
        finish(after=sys.argv[k], force="--force" in flags, minutes=minutes)
        return
    if "--force" in flags:
        sys.exit("build_level.py: --force goes with --finish only (see --help)")
    reuse = "--reuse-roads" in sys.argv[1:]
    stages = [a for a in sys.argv[1:] if not a.startswith("--")] or STAGES
    fresh = set(stages) == set(STAGES) or not os.path.isdir(LEVEL_DIR) or not os.listdir(LEVEL_DIR)
    # MAGLIASO_CHECKPOINT=1 keeps (scene, ctx) after every stage in WORK; --resume goes on from there after a crash
    # (the Ticino zones: a fault in a late stage cost hours of stages before it)
    import pickle
    ckpt = os.path.join(WORK, "build_checkpoint.pkl")
    resume = "--resume" in sys.argv[1:] and os.path.exists(ckpt)
    if resume:
        scene, ctx, done = pickle.load(open(ckpt, "rb"))
        print("resumed after the stages", done, flush=True)
    else:
        scene, ctx, done = bng.Scene(), {"stages": stages}, []
    if set(stages) == set(STAGES) and os.path.exists(LEVEL_DIR) and not resume:
        roads, keep = level_path("art", "shapes", "roads"), LEVEL_DIR + "_roads"
        if reuse:                                   # everything goes except the road meshes
            shutil.rmtree(keep, ignore_errors=True)
            shutil.move(roads, keep)
        shutil.rmtree(LEVEL_DIR)
        if reuse:
            os.makedirs(os.path.dirname(roads))
            shutil.move(keep, roads)
    os.makedirs(LEVEL_DIR, exist_ok=True)
    for st in stages:
        if st in done:
            continue
        t0 = time.time()
        globals()["stage_roads_reuse" if st == "roads" and reuse else f"stage_{st}"](scene, ctx)
        print(f"[stage {st}: {time.time() - t0:.0f} s]", flush=True)
        done.append(st)
        if os.environ.get("MAGLIASO_CHECKPOINT") == "1":
            keep = {}
            for k, v in ctx.items():                 # what does not pickle (functions) is made again on use
                try:
                    pickle.dumps(v, protocol=5)
                    keep[k] = v
                except Exception:
                    print("  checkpoint: ctx[%r] left out" % k, flush=True)
            with open(ckpt + ".part", "wb") as f:
                pickle.dump((scene, keep, done), f, protocol=5)
            os.replace(ckpt + ".part", ckpt)
    scene.write(LEVEL_DIR)
    if "vegetation" in stages:
        # crowns out of the clearance profile of the roads, trunks out of walls and buildings, every
        # plant on the ground: on the level as written, with all its meshes (canopy.py)
        import canopy
        t0 = time.time()
        ctx["canopy"] = canopy.run(LEVEL_DIR, record=os.path.join(WORK, "canopy_fixes.json"))
        ctx["n_forest"] = ctx["canopy"]["items_after"]
        print(f"[stage canopy: {time.time() - t0:.0f} s]", flush=True)
    write_info(ctx)
    # what the v2.1 steps did, for the reports (zone_report.py)
    stats = {k: ctx[k] for k in ("canopy", "railway", "osm_props", "network_paint", "surfaces", "groundcover",
                                 "rivers", "vineyards") if k in ctx}
    if stats:
        json.dump(stats, open(os.path.join(WORK, "build_stats.json"), "w"), indent=1, default=float)
    # the record of the finish steps: a new level has had none yet; stages written again into a level keep its record
    reg = fg.new(LEVEL_NAME, "build_level.py stages") if fresh else fg.load(LEVEL_DIR)
    if reg is not None:
        reg["history"].append({"stages": stages, "at": fg.now()})
        fg.save(LEVEL_DIR, reg)
    if set(stages) == set(STAGES) and "--no-finish" not in sys.argv[1:]:
        finish()
    print("level written to", LEVEL_DIR)


if __name__ == "__main__":
    main()
