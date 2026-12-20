"""Procedural textures of the walls, from street photos of the area (v3.2, thread "Rifare la texture dei muri").

Up to v3.1.2 the stone walls (survey walls mp_wall_stone, roadside walls along the Cantonale, the stone faces of the
road meshes mp_road_wall) were drawn with Italy's medieval_stone_wall, a baked prop texture of pale limestone: in the
game they read nearly white with big blotches, while the walls of the Malcantone are grey gneiss. Their concrete caps
and the concrete walls took Italy's light t_concrete_damaged.

What the Mapillary photos of the area show (Magliaso Cantonale, Magliaso-Pura road, Pura, Agno; CC BY-SA, only looked
at, nothing of them is in the textures):
- the common wall is split gneiss laid in courses: blocks 0.18-0.45 m high and 0.35-1.1 m long, roughly rectangular
  with broken corners, faces split flat with a low relief, joints 1.5-3 cm, mortar recessed and dark; the courses wave
  a little and the blocks of one course differ in height by a few cm;
- the stones are mid grey, some cooler (blue-grey), some warmer (brownish, rusty), a few light; gneiss shows thin bands
  along the bed; mortar and the shadow in the joints are much darker than the stones;
- the caps are grey cast concrete, weathered darker than new concrete; the concrete retaining walls are mid grey with
  board prints and rain streaks.

All maps are drawn with numpy (tileable), at the metres per repeat of the meshes' uvs (walls.WALL_TILE: stone 3 m,
caps and concrete 4 m; the road meshes' stone faces 1.6 m, build_level / bridges box uvs), so the stones keep their
real size on every mesh. The finish step `wall_textures` writes them into art/shapes/walls and points the materials
at them: only textures and material files change, so a built level (nightly zip) can be patched.

    python wall_textures.py <folder>     writes the textures and a preview sheet into <folder>
"""
import json, os, sys
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from bld_textures import noise, aniso_noise, normal_map, ao_map, to8, save

SEED = 431
N_STONE = 2048            # px per tile of the stone walls (3 m: 1.5 mm per px)
STONE_TILE = 3.0          # walls.WALL_TILE["mp_wall_stone"]
ROAD_WALL_TILE = 1.6      # uv tile of mp_road_wall (build_level, bridges)
CAP_TILE = 4.0            # walls.WALL_TILE["mp_wall_*_top"]
CONCRETE_TILE = 4.0       # walls.WALL_TILE["mp_wall_concrete"]
MACRO_M = 24.0            # m of wall per repeat of the detail map t_wall_macro (breaks up the 3 m repeats)
MACRO = "t_wall_macro_d.data.png"   # v3 own detail map: NOT written any more (see VANILLA_DETAIL)
# michi 2026-12-20, nightly v3.4 in game: every wall was black with the game's "NO TEXTURE" pattern at the detail map's
# scale (letters about 5 m high), although t_wall_macro_d.data.png was in the zip and the game cooked it without an
# error. Every other detail map of the level that renders is a game file (Italy's t_macro_concrete_detail on islands,
# parapets, decks). So the walls take BeamNG's own detail map, at the same 24 m repeat (michi: use BeamNG's things).
VANILLA_DETAIL = "/levels/italy/art/shapes/buildings/t_macro_concrete_detail.data.png"

# stone colours (sRGB 0..1) read off the photos in sunlight and shade: mid greys, a cool and a warm family, a few light
STONE_PALETTE = np.array([
    [0.50, 0.50, 0.48],   # grey gneiss
    [0.47, 0.47, 0.46],   # darker grey
    [0.53, 0.525, 0.50],  # light grey
    [0.47, 0.47, 0.46],   # cool grey (bluer read blue in the game's light, 2026-12-17)
    [0.50, 0.485, 0.455], # brownish (a touch: strong browns/pales are the stones the eye finds again every 3 m)
    [0.49, 0.465, 0.43],  # rusty
    [0.54, 0.535, 0.51],  # pale
    [0.43, 0.43, 0.42],   # dark
])
STONE_P = [0.32, 0.20, 0.14, 0.08, 0.11, 0.04, 0.03, 0.08]   # few pale stones: they repeat visibly
MORTAR = np.array([0.46, 0.45, 0.42])     # recessed mortar, shade in the joints (0.40 read near black in game)
STONE_WARM = np.array([1.02, 1.0, 0.965])  # the game's sky light cools the grey: a touch warmer
HEAD_LEAN = 0.15          # head joints lean up to this much (dx/dy), each its own way
SPLIT_P = 0.28            # share of the blocks laid as two thinner stones in their course
STONE_GAIN = 1.14                         # the photos' walls are mid-light grey: the renders of 1.0 read too dark


def _courses(n, rng, tile_m, h_rng, l_rng):
    """Block id per pixel (-1 in the joints) of coursed masonry on a tileable n x n grid of tile_m metres,
    the bevel distance to the joint (px), the joint mask and px per metre."""
    px = n / tile_m
    hs = []
    while sum(hs) < tile_m - h_rng[0]:
        hs.append(rng.uniform(*h_rng))
    hs = np.array(hs) * tile_m / sum(hs)
    edges = np.concatenate([[0], np.cumsum(hs)]) * px
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # courses wave a little (a tileable wave along x per bed joint) and the joints are not ruler-straight
    wav = gaussian_filter(rng.standard_normal(n), 80, mode="wrap")
    wav = 0.016 * px * wav / max(float(wav.std()), 1e-6)
    rag = 0.005 * px * noise(n, n, 3, rng) + 0.006 * px * noise(n, n, 12, rng)   # broken stone edges
    yw = (yy + wav[None, :] + rag) % n
    xw = (xx + 0.8 * rag.T) % n
    ids = -np.ones((n, n), np.int32)
    course = np.searchsorted(edges, yw, side="right") - 1
    course = np.clip(course, 0, len(hs) - 1)
    sid = 0
    for c in range(len(hs)):
        ls = []
        while sum(ls) < tile_m - l_rng[0]:
            ls.append(rng.uniform(*l_rng) * (hs[c] / 0.3) ** 0.4)
        ls = np.array(ls) * tile_m / sum(ls)
        xe = np.concatenate([[0], np.cumsum(ls)]) * px + rng.uniform(0, n)
        rows = course == c
        y0, y1 = edges[c], edges[c + 1]
        # head joints are not plumb: each leans its own way (split stones are never square), the last one is the
        # first one again so the course still closes round the tile
        lean = rng.uniform(-HEAD_LEAN, HEAD_LEAN, len(ls) + 1)
        lean[-1] = lean[0]
        ym = 0.5 * (y0 + y1)
        for k in range(len(ls)):
            a, b = xe[k], xe[k + 1]
            xr = (xw - a) % n
            sh0 = lean[k] * (yw - ym)                         # where the left and right joints stand on this row
            sh1 = lean[k + 1] * (yw - ym)
            xr = (xr - sh0 + n / 2) % n - n / 2
            wid = (b - a) + sh1 - sh0
            sel = rows & (xr >= 0) & (xr < wid)
            if not sel.any():
                continue
            u = xr[sel] / wid[sel]
            v = (yw[sel] - y0) / (y1 - y0)
            # a block: rectangle with its own height in the course, broken corners and ragged edges
            top = rng.uniform(0.0, 0.035) * px / (y1 - y0)          # blocks a little lower than the course
            bot = 1.0 - rng.uniform(0.0, 0.02) * px / (y1 - y0)
            gu = rng.uniform(0.006, 0.011) * px / (b - a)           # half joint as a fraction of the block
            gv = rng.uniform(0.006, 0.011) * px / (y1 - y0)
            m = (u > gu) & (u < 1 - gu) & (v > top + gv) & (v < bot - gv)
            for cu, cv in ((0, 0), (1, 0), (0, 1), (1, 1)):
                r = rng.uniform(0.0, 0.16) if rng.random() < 0.6 else 0.0
                du = np.abs(u - cu) * (b - a) / (y1 - y0)
                dv = np.abs(v - cv)
                m &= (du + dv) > r                              # chipped corner
            idx = np.flatnonzero(sel)[m]
            if rng.random() < SPLIT_P and (y1 - y0) > 0.2 * px:
                # two thinner stones laid on each other in the course, the bed between them a little tilted:
                # the courses stop reading as a grid of equal bricks
                cut = rng.uniform(0.35, 0.65) + rng.uniform(-0.12, 0.12) * (u[m] - 0.5)
                gap = rng.uniform(0.006, 0.010) * px / (y1 - y0)
                vm = v[m]
                ids.ravel()[idx[vm < cut - gap]] = sid
                ids.ravel()[idx[vm > cut + gap]] = sid + 1
                sid += 2
            else:
                ids.ravel()[idx] = sid
                sid += 1
    joint = ids < 0
    # small wedge stones in the wider joints (pinning spalls, common in the old walls)
    dj = distance_transform_edt(joint)
    seeds = (dj > 0.014 * px) & (rng.random((n, n)) < 0.0004)
    sy, sx = np.nonzero(seeds)
    for y, x in zip(sy, sx):
        r = rng.uniform(0.012, 0.022) * px
        y0, y1, x0, x1 = int(y - r), int(y + r) + 1, int(x - r), int(x + r) + 1
        Y, X = np.mgrid[y0:y1, x0:x1]
        m = ((X - x) / r) ** 2 + ((Y - y) / (r * 0.7)) ** 2 < 1
        Yi, Xi = Y[m] % n, X[m] % n
        ok = joint[Yi, Xi]
        ids[Yi[ok], Xi[ok]] = sid
        sid += 1
    joint = ids < 0
    dist = distance_transform_edt(~joint)
    return ids, dist, joint, px


def stone(n=N_STONE, tile_m=STONE_TILE, seed=SEED):
    """Coursed split gneiss: (colour, normal, roughness, ao) arrays."""
    rng = np.random.default_rng(seed)
    ids, dist, joint, px = _courses(n, rng, tile_m, (0.15, 0.48), (0.3, 1.1))
    k = ids.max() + 2
    pick = rng.choice(len(STONE_PALETTE), k, p=STONE_P)
    tone = rng.uniform(0.96, 1.03, k)   # the tone of a stone comes mostly from the macro map (macro())
    base = STONE_PALETTE[pick] * tone[:, None] * STONE_GAIN * STONE_WARM
    col = base[ids]
    # gneiss: thin bands along the bed (anisotropic noise), each stone's bands at its own small tilt
    band = aniso_noise(n, n, 1.5, 20, rng)
    band2 = aniso_noise(n, n, 5, 60, rng)
    # each split face catches the light its own way: a gentle gradient across the stone
    ga = rng.normal(0, 0.06, (k, 2))
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    g1 = noise(n, n, 0.7, rng)                       # grain, mica glints
    g2 = noise(n, n, 5, rng)
    g3 = noise(n, n, 40, rng)                        # broad patches over several stones (damp, dirt)
    lum = (1 + 0.025 * band + 0.03 * band2 + 0.05 * g1 + 0.05 * g2 + 0.05 * g3
           + ga[ids, 0] * np.sin(2 * np.pi * xx * 9) + ga[ids, 1] * np.sin(2 * np.pi * yy * 13))
    glint = (rng.random((n, n)) > 0.9985) & ~joint
    # relief: a split face with a low dome and a broken edge, the joint recessed 2-3 cm
    bev = np.clip(dist / (0.03 * px), 0, 1)
    face = 0.6 * noise(n, n, 10, rng) + 0.35 * noise(n, n, 2.5, rng) + 0.5 * noise(n, n, 40, rng)
    hgt = 3.0 * bev ** 0.5 + face
    hgt[joint] = -0.9 + 0.3 * g2[joint]
    hb = gaussian_filter(hgt, 1.0, mode="wrap")
    # the face lit by the relief a little (the normal map does the rest in the game), darker at the broken edges
    edge = 0.88 + 0.12 * bev
    col = col * (lum * edge)[..., None]
    col[glint] = np.minimum(col[glint] * 1.35, 1)
    # lichen: a few pale grey-green specks, and dark moss in the joints (grey, not green: the photos are winter)
    lichen = (noise(n, n, 3, rng) > 2.0) & (noise(n, n, 50, rng) > 0.4) & ~joint
    col[lichen] = col[lichen] * 0.5 + np.array([0.62, 0.63, 0.57]) * 0.5
    mort = MORTAR * (0.85 + 0.2 * np.clip(g2, -1.5, 1.5))[..., None]
    shade = np.clip(1 - distance_transform_edt(joint) / (0.02 * px), 0.88, 1)   # deeper in the joint = darker
    col = np.where(joint[..., None], mort * shade[..., None], col)
    moss = np.clip(noise(n, n, 25, rng) - 1.0, 0, 1) * joint
    col = col * (1 - 0.4 * moss[..., None]) + 0.4 * moss[..., None] * np.array([0.22, 0.25, 0.17])
    rough = np.where(joint, 0.97, 0.86 + 0.04 * g2 - 0.08 * glint)
    return (to8(np.clip(col, 0, 1)), normal_map(hb, 0.7), to8(np.clip(rough, 0, 1)), ao_map(hb, 6, 0.06))


def cap(n=1024, tile_m=CAP_TILE, seed=SEED + 1):
    """Cast concrete coping, weathered: grey, darker than new concrete, fine pores, broad stains."""
    rng = np.random.default_rng(seed)
    g1 = noise(n, n, 0.8, rng); g2 = noise(n, n, 6, rng); g3 = noise(n, n, 50, rng)
    pores = rng.random((n, n)) > 0.993
    lichen = np.clip(noise(n, n, 3, rng) - 1.9, 0, 1) * (noise(n, n, 60, rng) > 0.3)
    v = 0.50 * (1 + 0.03 * g1 + 0.05 * g2 + 0.08 * g3 - 0.2 * pores + 0.25 * lichen)
    col = np.stack([v * 1.0, v * 0.99, v * 0.96], -1)
    hgt = 0.5 * g1 + 0.3 * g2 - 2.0 * pores
    rough = 0.88 + 0.04 * g3
    return to8(np.clip(col, 0, 1)), normal_map(hgt, 0.5), to8(np.clip(rough, 0, 1)), ao_map(hgt, 4, 0.08)


def concrete(n=1024, tile_m=CONCRETE_TILE, seed=SEED + 2):
    """Board-formed concrete of the retaining walls: mid grey, board prints 0.25 m, panels 2 m, tie holes,
    rain streaks down from the board joints."""
    rng = np.random.default_rng(seed)
    px = n / tile_m
    X, Y = np.meshgrid(np.arange(n) / px, np.arange(n) / px)
    Yup = tile_m - Y
    board = (Yup / 0.25) % 1.0
    bi = np.floor(Yup / 0.25).astype(int)
    pi_ = np.floor(X / 2.0).astype(int)
    tone = 0.52 + 0.02 * np.sin(bi * 12.9898 + pi_ * 78.233)
    grain = noise(n, n, 0.9, rng)
    wood = aniso_noise(n, n, 1.5, 40, rng)             # the boards' grain printed in the concrete
    blot = noise(n, n, 45, rng)
    streak = np.clip(aniso_noise(n, n, 120, 6, rng) - 1.0, 0, None)
    pores = rng.random((n, n)) > 0.992
    v = tone * (1 + 0.03 * grain + 0.02 * wood + 0.07 * blot - 0.08 * streak - 0.2 * pores)
    jb = np.minimum(board, 1 - board) < 0.010
    jp = np.minimum((X / 2.0) % 1.0, 1 - (X / 2.0) % 1.0) < 0.004
    ties = np.hypot(((X + 0.25) % 0.5) - 0.25, ((Yup + 0.25) % 0.75) - 0.375) < 0.012
    v = np.where(jb, v * 0.85, v)
    v = np.where(jp, v * 0.8, v)
    v = np.where(ties, v * 0.55, v)
    col = np.stack([v * 1.0, v * 0.99, v * 0.965], -1)
    hgt = 0.3 * grain + 0.4 * wood - 1.5 * jb - 2.0 * jp - 3.0 * ties - 1.0 * pores
    return (to8(np.clip(col, 0, 1)), normal_map(hgt, 0.6), to8(np.clip(0.9 + 0.03 * blot, 0, 1)),
            ao_map(hgt, 4, 0.1))


def macro(n=2048, period_m=MACRO_M, seed=SEED + 7):
    """Grey detail map (neutral 128, the game multiplies the base colour by it) laid over the wall textures at
    detailScale = tile / period_m: one repeat every ~24 m of wall. The base tile repeats every 3 m (1.6 m on the
    road meshes) and its stones are the same in every repeat (michi 2026-12-19: "si vedono i pattern subito"):
    this map tones every stone of every repeat differently (blotches of a stone's size), adds damp and dirt patches
    of a few metres and rain streaks down the face, so no two repeats look alike."""
    rng = np.random.default_rng(seed)
    px = n / period_m
    st = aniso_noise(n, n, 0.10 * px, 0.22 * px, rng)      # stone-sized tone changes (stones are wider than high)
    mid = noise(n, n, 0.6 * px, rng)                       # a few stones together
    big = noise(n, n, 2.5 * px, rng)                       # damp / dirty / sun-bleached stretches
    streak = np.clip(aniso_noise(n, n, 1.2 * px, 0.15 * px, rng) - 0.6, 0, None)   # rain runs, down the face
    streak *= np.clip(noise(n, n, 1.5 * px, rng), 0, None)
    v = 0.11 * st + 0.06 * mid + 0.07 * big - 0.10 * streak
    v = v - v.mean()
    g = to8(np.clip(0.5 + 0.5 * v, 0, 1))                  # 128 neutral, about +-15 % at one sigma
    return np.repeat(g[..., None], 3, -1)


# the textures: file stem -> generator, tile
TEXTURES = {
    "t_wall_gneiss": lambda: stone(),
    "t_wall_gneiss_road": lambda: stone(n=1024, tile_m=ROAD_WALL_TILE, seed=SEED + 5),
    "t_wall_cap": lambda: cap(),
    "t_wall_concrete_grey": lambda: concrete(),
}
SUFFIX = ("_b.color.png", "_nm.normal.png", "_r.data.png", "_ao.data.png")


def write(dst):
    for stem, gen in TEXTURES.items():
        maps = gen()
        for suf, a in zip(SUFFIX, maps):
            save(os.path.join(dst, stem + suf), a)
    return list(TEXTURES)


def materials(level_name):
    """The wall materials on the new textures (names as the meshes use them)."""
    import bng
    L = f"/levels/{level_name}/art/shapes/walls/"

    def mat(name, stem, ground, tile):
        s = round(tile / MACRO_M, 5)                   # uv repeats of the base -> one repeat of the macro map
        detail = {"detailMap": VANILLA_DETAIL, "detailScale": [s, s]}
        return bng.material(name, L + stem + SUFFIX[0], L + stem + SUFFIX[1], L + stem + SUFFIX[2],
                            L + stem + SUFFIX[3], ground_type=ground, detail=detail)
    return [mat("mp_wall_stone", "t_wall_gneiss", "ROCK", STONE_TILE),
            mat("mp_wall_stone_top", "t_wall_cap", "CONCRETE", CAP_TILE),
            mat("mp_wall_concrete", "t_wall_concrete_grey", "CONCRETE", CONCRETE_TILE),
            mat("mp_wall_concrete_top", "t_wall_cap", "CONCRETE", CAP_TILE)], \
        mat("mp_road_wall", "t_wall_gneiss_road", "ROCK", ROAD_WALL_TILE)


def _replace(path, mats):
    """Replace the named materials of a materials.json in place (new file: hard-linked copies stay as they are)."""
    d = json.load(open(path))
    hit = []
    for m in mats:
        if m["name"] in d:
            m["persistentId"] = d[m["name"]].get("persistentId", m["persistentId"])
            d[m["name"]] = m
            hit.append(m["name"])
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, path)
    return hit


def wall_textures_step(root, report=None, level_name=None):
    """Finish step (root = the folder that holds levels/<name>/): write the wall textures and point the wall
    materials at them. Idempotent (same files, same materials on every run). The material of the stone faces of
    the road meshes (mp_road_wall) is in whichever materials file under art/shapes defines it."""
    if level_name is None:
        from config import LEVEL_NAME as level_name
    level_dir = os.path.join(root, "levels", level_name)
    tdir = os.path.join(level_dir, "art", "shapes", "walls")
    write(tdir)
    walls_m, road_m = materials(level_name)
    rep = {"walls": _replace(os.path.join(tdir, "main.materials.json"), walls_m), "road_wall": []}
    for root, _, files in os.walk(os.path.join(level_dir, "art", "shapes")):
        for f in files:
            if f.endswith(".materials.json"):
                p = os.path.join(root, f)
                if '"mp_road_wall"' in open(p).read():
                    rep["road_wall"] += [os.path.relpath(p, level_dir)] if _replace(p, [road_m]) else []
    print("wall_textures", rep)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    write(out)
