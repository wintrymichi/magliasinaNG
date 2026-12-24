"""v3.6 finish step bank_ground: the banks in one look, and their ground not stretched (michi, October 2026: "rendi più
omogeneo", "scarpate stirate"; December: "macchie non naturali").

Since one_ground a cut slope is the terrain itself, so one sees the terrain's own layers on it, which the terrain skin had
hidden. They were not made to be seen:

1. Patches. terrain.py gives every vertex of more than 40 degrees the Bank layer, one by one. Most slopes of the Malcantone
   are about that steep, so they were a mosaic of 123,000 pieces of Bank, half of them a vertex or two, in the brown
   litter of the woods or the grass; and Bank looks different: t_forest_ground_02 takes all blue out of its dark colour
   (olive with black holes). Now a bank is a whole: ground of CORE degrees and more, with the ground of LOW and more round
   it, REACH squares at most; pieces under SPECK squares go, holes in it close. The rest of the old Bank becomes what lies
   round it, the wood's litter or the grass (one_ground.QUIET: without plants). Squares with a wall or a house in them do
   not count: their steep faces are inside it. BankWood (the ferns of the steep woods) keeps its plants and looks like
   the litter round it. Specks of the Rock layer go, too.
2. Stretching. The game lays the textures of a terrain on it from straight above: on a bank of 60 degrees a picture is drawn
   out to twice its length down the slope, on one of 70 degrees to three times. (TerrainMaterial.useSideProjection does
   nothing in the game's own shaders of 0.41: shaders/common/terrain.) A picture that is squeezed beforehand comes out
   right: the banks get DIRS layers, one for every direction they can fall, each with the drawing squeezed RATIO times
   along that direction: right at 60 degrees, one and a half times too short or too long at 45 and 70.

The drawing is our own (drawing(): earth, moss, small stones, twigs, dead leaves), because a picture of the game cannot be
squeezed without a copy of it in the zip. Its mean is neutral (0.5): the banks have the colour of their base map at
every distance, and ground_colours, which runs after this step, takes that from the ground round them.

At most MAX_LAYERS layers go into the game's terrain shader. Idempotent: a second run starts from the layers of the first.
"""
import io, json, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import bng
from config import LEVEL_NAME
from level_shapes import write_files
from one_ground import QUIET, Ground, clip_box, ground, near_box, parity, raster, up_faces

BANK, BANK_WOOD, LITTER = "Bank", "BankWood", "ForestFloor"
DIRS = 8                       # directions of the fall: 0 = east-west, then counterclockwise in steps of 22.5 degrees
FALL = tuple(f"BankFall{k}" for k in range(DIRS))
MAX_LAYERS = 32                # the terrain shader's
WOOD = tuple(f"ForestFloor{a}{b}" for a in ("", "2") for b in ("", "Verge", "Light", "Litter"))
MEADOW = tuple(f"{a}Grass{b}" for a in ("", "Garden") for b in ("", "Verge"))
CORE, LOW = 50.0, 43.0         # degrees: the ground round a vertex, as much as it draws a picture out on average
REACH = 8                      # squares from the steep ground the bank goes on
SPECK = 8                      # vertices (18 m2): a smaller piece is none
NATURAL_M = 96                 # m: how far the natural ground round a piece of the old Bank is looked for
SUB = 3                        # samples per side of a square: what stands on it
BLOCK = 512                    # squares

RATIO = 2                      # how much a picture is squeezed: right at 60 degrees
TILE = 3.0                     # squares per repeat (4.5 m)
TEX = 1024                     # px, detailTexSize of the level
SEAM = 0.25                    # of the tile: over this much a picture passes into its next copy
STRENGTH = 0.45                # baseColorDetailStrength near the camera: there the drawing has its own contrast
PICTURES = "art/terrains/t_bank_fall%d_%s.png"
SOIL, MOSS, TWIG = ((66, 55, 39), (108, 91, 66)), (80, 86, 50), (62, 49, 38)                                 # sRGB
LEAVES = ((128, 99, 62), (114, 84, 52), (142, 115, 76), (92, 69, 46), (124, 110, 84), (106, 77, 49))
STONES = ((124, 120, 110), (104, 100, 92), (140, 134, 120))


# ---------------------------------------------------------------- the drawing
def drawing(n=2 * TEX, seed=61):
    """(n, n, 5) tileable: the ground of a bank as one looks at it, TILE squares wide. Its colour (linear light) and the
    normal's part along the columns and along the rows."""
    from bld_textures import noise, normal_map
    from ground_colours import to_linear
    from surface_textures import _domes
    rng = np.random.default_rng(seed)
    m = n / (TILE * 1.5)                                            # px per metre
    lin = lambda c: to_linear(np.asarray(c, np.float64) / 255).astype(np.float32)
    fine, grain, clod, patch = (noise(n, n, s * m, rng) for s in (0.0022, 0.009, 0.04, 0.14))
    t = np.clip(0.5 + 0.16 * fine + 0.20 * grain + 0.24 * clod + 0.12 * patch, 0, 1)[..., None]
    col = lin(SOIL[0]) * (1 - t) + lin(SOIL[1]) * t
    hgt = 1.2 * fine + 2.2 * grain + 5 * clod                       # mm
    # moss and small green in the hollows
    g = np.clip(0.4 * noise(n, n, 0.07 * m, rng) + 0.45 * noise(n, n, 0.022 * m, rng) - 0.15, 0, 1)[..., None] * 0.7
    col = col * (1 - g) + lin(MOSS) * (1 + 0.28 * fine[..., None] + 0.12 * grain[..., None]) * g
    hgt += 4 * g[..., 0] * (1 + 0.4 * fine)
    for count, r0, r1, sunk in ((420, 0.006, 0.014, 0.35), (70, 0.014, 0.034, 0.45)):              # stones
        h, sid = _domes(n, rng, count, (r0 * m, r1 * m), aspect=(1.0, 1.7), embed=sunk)
        on = (sid >= 0) & (h > 0)
        tone = lin(STONES)[rng.integers(0, len(STONES), count)] * rng.uniform(0.75, 1.1, count)[:, None]
        col = np.where(on[..., None], tone[np.maximum(sid, 0)] * (0.72 + 0.38 * h + 0.05 * fine)[..., None], col)
        hgt = np.where(on, hgt + h * r1 * 450, hgt)
    for _ in range(90):                                             # twigs and roots
        length, a, w = rng.uniform(0.10, 0.45) * m, rng.uniform(0, np.pi), rng.uniform(0.0022, 0.0057) * m
        s = np.linspace(0, 1, int(length * 1.5))
        bend = np.sin(s * np.pi * rng.uniform(0.7, 2.2)) * length * rng.uniform(0.02, 0.10)
        p = rng.random(2) * n
        for o in np.arange(-w, w + 0.1, 0.7):
            x = (p[0] + np.cos(a) * s * length - np.sin(a) * (bend + o)).astype(int) % n
            y = (p[1] + np.sin(a) * s * length + np.cos(a) * (bend + o)).astype(int) % n
            k = np.sqrt(max(1 - (o / (w + 0.3)) ** 2, 0))
            col[y, x] = lin(TWIG) * (0.6 + 0.7 * k)
            hgt[y, x] = np.maximum(hgt[y, x], 3 + 5 * k)
    tones = lin(LEAVES)
    for i in range(5200):                                           # leaves one over the other, with a little shade
        length = rng.uniform(0.014, 0.0375) * m
        width, a, r = length * rng.uniform(0.38, 0.62), rng.uniform(0, 2 * np.pi), int(length) + 3
        cx, cy = rng.random(2) * n
        yy, xx = np.mgrid[int(cy) - r:int(cy) + r + 1, int(cx) - r:int(cx) + r + 1]
        u = ((xx - cx) * np.cos(a) + (yy - cy) * np.sin(a)) / length
        v = ((yy - cy) * np.cos(a) - (xx - cx) * np.sin(a)) / width
        e = np.clip(1 - u * u, 0, 1) ** 0.75 * (1 + 0.12 * np.sin(u * rng.uniform(8, 16) + i))
        on = (np.abs(v) < e) & (np.abs(u) < 1)
        shade = (np.abs(v - 0.28) < e) & (np.abs(u + 0.05) < 1) & ~on
        I, J = yy % n, xx % n
        col[I[shade], J[shade]] *= 0.62
        I, J, v, e = I[on], J[on], v[on], e[on]
        edge = np.abs(v) / np.maximum(e, 1e-3)
        s = (0.92 + 0.22 * v * (1 if i % 2 else -1) + 0.10 * edge) * np.where(np.abs(v) < 0.07, 0.7, 1)
        tone = tones[rng.integers(0, len(tones))] * rng.uniform(0.62, 1.12)
        col[I, J] = 0.07 * col[I, J] + 0.93 * tone * (s * (1 + 0.05 * fine[I, J]))[:, None]
        hgt[I, J] = 0.35 * hgt[I, J] + 2.5 + 3.0 * edge ** 2
    nm = normal_map(ndi.gaussian_filter(hgt, 0.6, mode="wrap"), 0.65 * m / 1000).astype(np.float32) / 127.5 - 1
    # (normal_map: green points up the picture, against the rows)
    return np.concatenate([col.astype(np.float32), nm[..., :1], -nm[..., 1:2]], -1)


def squeezed(img, k, n=TEX):
    """(n, n, c) tileable picture: img (without its mean) squeezed RATIO times along direction k. Its columns go east, its
    rows north: the terrain shader puts the first row of a detail texture in the south (it turns base textures only)."""
    a = np.pi * k / DIRS
    co, si = np.cos(a), np.sin(a)
    m = img.shape[0]
    t = (np.arange(n) + 0.5) / n
    e = np.clip(t / SEAM, 0, 1)
    e = e * e * (3 - 2 * e)
    straight = abs(co * si) < 1e-9                                  # tileable as it is
    norm = np.sqrt(e ** 2 + (1 - e) ** 2)                           # keeps the contrast in the seam
    out = np.zeros((n, n, img.shape[2]), np.float32)
    # RATIO x 2 points a pixel along the fall, 2 across it
    for du, dv in ((i, j) for i in (np.arange(2 * RATIO) + 0.5) / (2 * RATIO) - 0.5 for j in (-0.25, 0.25)):
        ox, oy = (du * co - dv * si) / n, (du * si + dv * co) / n
        for sy in (0,) if straight else (0, 1):
            for sx in (0,) if straight else (0, 1):
                X, Y = t[None] + sx + ox, t[:, None] + sy + oy
                u, v = RATIO * (X * co + Y * si), Y * co - X * si
                p = img[np.floor(v * m).astype(np.int64) % m, np.floor(u * m).astype(np.int64) % m]
                if not straight:
                    p = p * ((((1 - e) if sy else e) / norm)[:, None] * (((1 - e) if sx else e) / norm)[None])[..., None]
                out += p
    return out / (4 * RATIO)


def picture(k):
    """[(k, "b" | "nm", PNG)] of direction k."""
    img = G - G.reshape(-1, G.shape[2]).mean(0)
    p = squeezed(img, k)
    b = np.clip((0.5 + p[..., :3] / (2 * STRENGTH)) * 255 + 0.5, 0, 255).astype(np.uint8)
    # the relief as steep as the drawing's, turned from (down the fall, along the bank) to (east, north)
    uv = p[..., 3:] * (img[..., 3:].std() / p[..., 3:].std())
    a = np.pi * k / DIRS
    x, y = uv[..., 0] * np.cos(a) - uv[..., 1] * np.sin(a), uv[..., 0] * np.sin(a) + uv[..., 1] * np.cos(a)
    z = np.sqrt(np.clip(1 - x * x - y * y, 0.05, 1))
    nm = np.clip(np.stack([x, GREEN * y, z], -1) * 127.5 + 128, 0, 255).astype(np.uint8)
    out = []
    for kind, im in (("b", b), ("nm", nm)):
        f = io.BytesIO()
        Image.fromarray(im).save(f, "PNG", compress_level=9)
        out.append((k, kind, f.getvalue()))
    return out


GREEN = 1                      # the sign of north in the green channel of a detail normal map


# ---------------------------------------------------------------- how steep the ground is
G = None                       # what the processes share: the level (Ground), or the drawing


def _init(what):
    global G
    G = Ground(what) if isinstance(what, str) else what


def open_ground(r0, r1, c0, c1):
    """(r1 - r0, c1 - c0): how much of the squares one sees: 0 with a wall or a house in it, less under a road."""
    step = G.sq / SUB
    ny, nx = (r1 - r0) * SUB, (c1 - c0) * SUB
    ox, oy = G.x0 + c0 * G.sq, G.y0 + r0 * G.sq
    lo, hi = np.array([ox, oy]), np.array([ox + nx * step, oy + ny * step])
    gr = ground(G.heights(r0, r1 + 1, c0, c1 + 1), parity(r0, c0, r1 - r0, c1 - c0), SUB).ravel()
    solid, under = np.zeros(ny * nx, bool), np.zeros(ny * nx, bool)
    for s in near_box(G, G.faces, lo, hi):
        kind = s.group.split("/")[0]
        if kind == "props":
            continue
        for _, t in G.shapes.tris(s):
            k, z = raster(clip_box(up_faces(t), lo, hi), ox, oy, step, ny, nx)
            over = z - gr[k]
            if kind in ("roads", "railway"):
                under[k[(over > -0.05) & (over < 1.0)]] = True
            else:
                solid[k[over > -0.3]] = True
    sq = lambda a: a.reshape(r1 - r0, SUB, c1 - c0, SUB)
    return np.where(sq(solid).any((1, 3)), 0.0, 1.0 - sq(under).mean((1, 3))).astype(np.float32)


def _steepness(job):
    """(job, v, k) for the vertices of a block: the mean logarithm of how much the ground round each draws a picture out
    (x 100, uint8), and the direction it falls along (0..DIRS - 1)."""
    r0, c0 = job
    n = G.n
    r1, c1 = min(r0 + BLOCK, n), min(c0 + BLOCK, n)
    a0, a1, b0, b1 = max(r0 - 2, 0), min(r1 + 2, n), max(c0 - 2, 0), min(c1 + 2, n)
    H = G.q[a0:a1, b0:b1].astype(np.float32) * (G.maxh / 65535.0 / G.sq)
    see = open_ground(a0, a1 - 1, b0, b1 - 1)
    p, q, r, s = H[:-1, :-1], H[:-1, 1:], H[1:, :-1], H[1:, 1:]
    even = parity(a0, b0, *see.shape)
    W, L, C, S = (np.zeros(H.shape, np.float32) for _ in range(4))
    # the two triangles of a square, in even and in odd squares: gradient, corners (row, column)
    for (ge, ce), (go, co) in ((((q - p, s - q), ((0, 0), (0, 1), (1, 1))), ((q - p, r - p), ((0, 0), (0, 1), (1, 0)))),
                               (((s - r, r - p), ((0, 0), (1, 1), (1, 0))), ((s - r, s - q), ((0, 1), (1, 1), (1, 0))))):
        gx, gy = np.where(even, ge[0], go[0]), np.where(even, ge[1], go[1])
        g2 = gx * gx + gy * gy
        w = np.sqrt(1 + g2)
        ln = w * np.log(w) * see
        f = ln / np.maximum(g2, 1e-9)
        # (twice the angle: up and down the fall are one direction)
        for a, v in ((W, w * see), (L, ln), (C, (gx * gx - gy * gy) * f), (S, 2 * gx * gy * f)):
            for corners, m in ((ce, even), (co, ~even)):
                for i, j in corners:
                    a[i:i + see.shape[0], j:j + see.shape[1]] += v * m
    v = np.where(W > 0.5, L / np.maximum(W, 1e-9), 0)
    cross = np.array([1, 2, 1], np.float32) / 4                     # one direction for a piece of bank, not one a vertex
    C, S = (ndi.correlate1d(ndi.correlate1d(a, cross, 0), cross, 1) for a in (C, S))
    k = np.rint(np.arctan2(S, C) / 2 / (np.pi / DIRS)).astype(np.int64) % DIRS
    at = (slice(r0 - a0, r1 - a0), slice(c0 - b0, c1 - b0))
    return job, np.minimum(v[at] * 100 + 0.5, 255).astype(np.uint8), k[at].astype(np.uint8)


# ---------------------------------------------------------------- the layers
def pieces(m):
    """(numbers of the pieces of m, how many vertices each has; piece 0 is what is not in m)."""
    lab, _ = ndi.label(m, np.ones((3, 3), bool))
    size = np.bincount(lab.ravel())
    size[0] = 0
    return lab, size


def steep_ground(v, soft):
    """The vertices of the banks: v as _steepness gives it, soft: the ground that can be one."""
    f = lambda deg: -100 * np.log(np.cos(np.radians(deg)))
    core = soft & (v >= f(CORE))
    bank = ndi.binary_dilation(core, np.ones((3, 3), bool), iterations=REACH, mask=core | (soft & (v >= f(LOW))))
    lab, size = pieces(bank)
    bank &= size[lab] >= SPECK
    lab, size = pieces(soft & ~bank)                                # holes: small pieces that touch a bank
    touch = np.zeros(len(size), bool)
    touch[np.unique(lab[ndi.binary_dilation(bank, np.ones((3, 3), bool))])] = True
    return bank | ((touch & (size < SPECK) & (size > 0))[lab])


def nearest_natural(lay, names, todo, natural):
    """The layers with the vertices todo as the nearest natural ones (within NATURAL_M), without their plants."""
    out = lay.copy()
    n, mar = lay.shape[0], int(NATURAL_M / 1.5)
    quiet = np.arange(256, dtype=np.uint8)
    for a, b in QUIET.items():
        if a in names and b in names:
            quiet[names.index(a)] = names.index(b)
    for r0 in range(0, n, 1024):
        for c0 in range(0, n, 1024):
            at = (slice(r0, r0 + 1024), slice(c0, c0 + 1024))
            if not todo[at].any():
                continue
            a0, b0 = max(r0 - mar, 0), max(c0 - mar, 0)
            box = (slice(a0, r0 + 1024 + mar), slice(b0, c0 + 1024 + mar))
            src = natural[box]
            if not src.any():
                continue
            d, (i, j) = ndi.distance_transform_edt(~src, return_indices=True)
            own = (slice(r0 - a0, r0 - a0 + 1024), slice(c0 - b0, c0 - b0 + 1024))
            m = todo[at] & (d[own] <= mar)
            out[at][m] = quiet[lay[box][i[own][m], j[own][m]]]
    return out


def bank_layers(lay, names, v, k):
    """(new layer map, counts); names: with FALL."""
    ids = lambda some: [names.index(a) for a in some if a in names]
    was = np.isin(lay, ids((BANK,) + FALL))
    if "Rock" in names:                                             # specks of rock
        lab, size = pieces(lay == names.index("Rock"))
        was |= ((size > 0) & (size < SPECK))[lab]
    natural = np.isin(lay, ids(WOOD + MEADOW))
    bank = steep_ground(v, was | natural)
    out = nearest_natural(lay, names, was & ~bank, natural)
    out[bank] = np.array(ids(FALL), np.uint8)[k[bank]]
    n = lambda m: int((pieces(m)[1] > 0).sum())
    return out, dict(bank_before=int(was.sum()), pieces_before=n(was), bank=int(bank.sum()), pieces=n(bank),
                     from_natural=int((bank & natural).sum()), left=int((out == names.index(BANK)).sum()))


# ---------------------------------------------------------------- the step
def bank_ground_step(root, report=None, workers=4):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    _init(root)
    ter, zi = G, bng.LevelFiles(root)
    mats_file = f"{lv}/art/terrains/main.materials.json"
    mats = {k: m for k, m in json.loads(zi.read(mats_file)).items() if m.get("internalName") not in FALL}
    by = {m.get("internalName"): m for m in mats.values() if m.get("class") == "TerrainMaterial"}
    names = ter.names + [n for n in FALL if n not in ter.names]
    if BANK not in by or BANK not in ter.names or len(names) > MAX_LAYERS:
        print(f"bank_ground: no {BANK} layer, or no room for {DIRS} layers more: nothing done", flush=True)
        return {}
    # 1. how steep, and the layers
    v, k = np.zeros((ter.n, ter.n), np.uint8), np.zeros((ter.n, ter.n), np.uint8)
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(root,)) as ex:
        for (r, c), a, b in ex.map(_steepness, [(r, c) for r in range(0, ter.n, BLOCK) for c in range(0, ter.n, BLOCK)]):
            v[r:r + BLOCK, c:c + BLOCK], k[r:r + BLOCK, c:c + BLOCK] = a, b
    print("bank_ground: steepness (%.0f s)" % (time.time() - t0), flush=True)
    lay, rep = bank_layers(ter.lay, names, v, k)
    del v, k
    print("bank_ground: layers (%.0f s)" % (time.time() - t0), flush=True)
    # 2. the pictures and the materials
    out = {}
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(drawing(),)) as ex:
        for some in ex.map(picture, range(DIRS)):
            for i, kind, data in some:
                out[f"{lv}/" + PICTURES % (i, kind)] = data
    for i, name in enumerate(FALL):
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, name))
        m = {a: b for a, b in by[BANK].items() if a != "useSideProjection"}
        m.update(internalName=name, persistentId=pid, baseColorDetailStrength=[STRENGTH, 0.2],
                 baseColorDetailTex=f"/{lv}/" + PICTURES % (i, "b"), normalDetailTex=f"/{lv}/" + PICTURES % (i, "nm"),
                 **{f"{c}DetailTex": f"/{lv}/art/terrains/t_grey_h.png" for c in ("roughness", "ao", "height")},   # neutral
                 **{f"{c}DetailTexSize": TILE for c in ("baseColor", "normal", "roughness", "ao", "height")})
        mats[f"{name}-{pid}"] = m
    if BANK_WOOD in by and LITTER in by:
        m = by[BANK_WOOD]
        own = {a: m[a] for a in ("internalName", "persistentId", "groundmodelName", "name") if a in m}
        m.clear()
        m.update({**by[LITTER], **own})
    out[mats_file] = json.dumps(mats, indent=1).encode("utf-8")
    tj = f"{lv}/theTerrain.terrain.json"
    out[tj] = json.dumps(dict(json.loads(zi.read(tj)), materials=names), indent=1).encode("utf-8")
    out[ter.name] = ter.file(lay=lay, names=names)
    write_files(zi, out)
    rep.update(directions=[int((lay == names.index(a)).sum()) for a in FALL], layers=len(names),
               pictures_mb=round(sum(len(d) for a, d in out.items() if a.endswith(".png")) / 1e6, 1),
               seconds=round(time.time() - t0))
    print("bank_ground:", json.dumps(rep), flush=True)
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1)
    return rep


if __name__ == "__main__":
    bank_ground_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
