"""v3.6 finish step bank_ground: the banks in one look, and their ground not stretched (michi, October 2026: "rendi più
omogeneo", "scarpate stirate"; December: "macchie non naturali").

Since one_ground a cut slope is the terrain itself, so one sees the terrain's own layers on it, which the terrain skin had
hidden. They were not made to be seen:

1. Patches. terrain.py gives every vertex of more than 40 degrees the Bank layer, one by one. Most slopes of the Malcantone
   are about that steep, so they were a mosaic of 123,000 pieces of Bank, half of them a vertex or two, in the brown
   litter of the woods or the grass; and Bank looks different: t_forest_ground_02 takes all blue out of its dark colour
   (olive with black holes). Now a bank is a whole: ground of CORE degrees and more, with the ground of LOW and more round
   it, REACH squares at most; pieces under SPECK squares go, holes in it close. The rest of the old Bank becomes what lies
   round it, the wood's litter or the grass (one_ground.QUIET: without plants). A bank between meadows stays a meadow, all
   of it. Squares with a wall or a house in them do not count: their steep faces are inside it. BankWood (the ferns of the
   steep woods) keeps its plants and looks like the litter round it. Specks of the Rock layer go, too.
2. Stretching. The game lays the textures of a terrain on it from straight above: on a bank of 60 degrees a picture is drawn
   out to twice its length down the slope, on one of 70 degrees to three times. (TerrainMaterial.useSideProjection does
   nothing in the game's own shaders of 0.41: shaders/common/terrain.) A picture that is squeezed beforehand comes out
   right: the banks get DIRS layers, one for every direction they can fall, each with a picture RATIO times shorter along
   that direction: right at 60 degrees, one and a half times too short or too long at 45 and 70.

The pictures are our own (drawing(): earth, moss, small stones, twigs, the leaves of the chestnuts), because a picture of
the game cannot be squeezed without a copy of it in the zip. Every direction is drawn by itself, with the same leaves at
the same places. All the rest of the layers is the wood's litter (ForestFloor): base map, macro texture, strengths; and the
pictures have the mean colour of the litter's detail texture. So a bank has the litter's colour from near and from far.

At most MAX_LAYERS layers go into the game's terrain shader. Idempotent: a second run starts from the layers of the first.
"""
import io, json, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy import fft, ndimage as ndi
import bng
from config import LEVEL_NAME
from ground_colours import TEX_MEAN, share_of_wood, to_linear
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
STRENGTH = 0.45                # baseColorDetailStrength of the litter near the camera
GROUND = (0.165, 0.102, 0.037)  # the litter's colour from near, base, macro and detail together (linear light)
CONTRAST = 1.5                 # with it the banks have 4/5 of the contrast of the game's wood floor (measured in a screenshot)
RELIEF = 0.6                   # of the drawing's true relief (the terrain shader makes it 1.4 times as strong)
GREEN = -1                     # north in the green channel of a detail normal map (terrain.h.hlsl turns it round)
PICTURES = "art/terrains/t_bank_fall%d_%s.png"
SOIL, MOSS, TWIG = ((40, 33, 24), (84, 69, 50)), (70, 78, 42), (58, 46, 36)                                  # sRGB
LEAVES = ((142, 110, 74), (128, 97, 65), (136, 116, 88), (112, 86, 61), (134, 104, 70), (118, 92, 67), (124, 104, 80))
PALE = (162, 148, 126)         # the underside of a leaf
STONES = ((124, 120, 110), (104, 100, 92), (140, 134, 120))
PER_M2 = dict(leaves=230, stones=15, twigs=2.5)


# ---------------------------------------------------------------- the drawing
def drawing(k, seed=61):
    """((TEX, TEX, 3) colour in linear light, (TEX, TEX, 2) normal to the east and to the north): the ground of a bank that
    falls along direction k, seen from straight above, TILE squares wide and tileable: earth with moss, stones and twigs
    under the leaves of the chestnuts, as large as those in the game's wood floor (one sees the two side by side). Columns
    go east, rows north: the terrain shader puts the first row of a detail texture in the south (it turns base textures
    only). Every direction has the same things at the same places: one passes into the next."""
    rng = np.random.default_rng(seed)
    n = 2 * TEX
    m = n / (TILE * 1.5)                                            # px per metre
    a = np.pi * k / DIRS
    co, si = np.cos(a), np.sin(a)
    lin = lambda c: to_linear(np.asarray(c, np.float64) / 255).astype(np.float32)
    # down the fall a pixel is RATIO times as long as along the bank
    fx, fy = np.fft.rfftfreq(n)[None], np.fft.fftfreq(n)[:, None]
    f2 = (((fx * co + fy * si) / RATIO) ** 2 + (fy * co - fx * si) ** 2).astype(np.float32)

    def noise(size):                                                # blobs of so many metres, spread 1
        w = fft.rfft2(rng.standard_normal((n, n), np.float32), workers=1)
        w = fft.irfft2(w * np.exp(-2 * np.pi ** 2 * (size * m) ** 2 * f2), s=(n, n), workers=1)
        return w / w.std()

    def thing(length, width, reach=1.0, bend=0.0):
        """A thing of these half sizes (m) somewhere, turned somehow: (rows, columns, along it, across it: -1..1)."""
        cx, cy, w = rng.random() * n, rng.random() * n, rng.uniform(0, 2 * np.pi) - a
        r = int(length * m * reach) + 2
        x = np.arange(int(cx) - r, int(cx) + r + 1, dtype=np.float32)[None]
        y = np.arange(int(cy) - r, int(cy) + r + 1, dtype=np.float32)[:, None]
        s, t = RATIO * ((x - cx) * co + (y - cy) * si), (y - cy) * co - (x - cx) * si
        u, v = (s * np.cos(w) + t * np.sin(w)) / (length * m), (t * np.cos(w) - s * np.sin(w)) / (width * m)
        keep = np.abs(u) < reach
        i, j = np.nonzero(keep)
        u, v = u[keep], v[keep]
        return (i + int(cy) - r) % n, (j + int(cx) - r) % n, u, v + bend * u * u

    fine, grain, clod, patch = (noise(s) for s in (0.0022, 0.009, 0.04, 0.14))
    t = np.clip(0.45 + 0.14 * fine + 0.20 * grain + 0.26 * clod + 0.10 * patch, 0, 1)[..., None]
    col = lin(SOIL[0]) * (1 - t) + lin(SOIL[1]) * t
    hgt = 1.0 * fine + 2.0 * grain + 7 * clod                       # mm
    g = np.clip(0.5 * noise(0.08) + 0.35 * noise(0.022) - 0.1, 0, 1)[..., None] * 0.8                       # moss
    col = col * (1 - g) + lin(MOSS) * (1 + 0.28 * fine[..., None] + 0.12 * grain[..., None]) * g
    hgt += 5 * g[..., 0] * (1 + 0.4 * fine)
    count = {a: int(c * RATIO * (TILE * 1.5) ** 2) for a, c in PER_M2.items()}
    for _ in range(count["stones"]):
        size = 0.008 + 0.037 * rng.random() ** 4
        i, j, u, v = thing(size, size * rng.uniform(0.6, 1.0))
        h2 = 1 - u * u - v * v - 0.25
        on = h2 > 0
        i, j, h = i[on], j[on], np.sqrt(h2[on])
        col[i, j] = lin(STONES[rng.integers(0, len(STONES))]) * rng.uniform(0.75, 1.1) * (0.7 + 0.4 * h + 0.05 * fine[i, j])[:, None]
        hgt[i, j] += h * size * 500
    tones, pale = lin(LEAVES), lin(PALE)
    for q in range(count["leaves"]):                                # one over the other, each with its shade
        length = rng.uniform(0.045, 0.085)
        i, j, u, v = thing(length, length * rng.uniform(0.48, 0.70), 1.12, rng.uniform(-0.35, 0.35))
        e = np.clip(1 - u * u, 0, 1) ** 0.8 * (1 + 0.07 * np.sin(u * 42 + q))                               # its edge
        d = np.abs(v) - e
        on = (d < 0) & (np.abs(u) < 1)
        out = (d < 0.4) & ~on
        col[i[out], j[out]] *= (0.35 + 1.6 * np.clip(d[out], 0, 0.4))[:, None]
        i, j, u, v, e = i[on], j[on], u[on], v[on], e[on]
        rib = np.abs(((u + 0.35 * np.abs(v)) * 7) % 1 - 0.5)
        s = (1 + rng.uniform(-0.22, 0.22) * v + 0.10 * np.abs(v) / np.maximum(e, 0.05)) * (0.94 + 0.16 * rib)
        s = s * np.where(np.abs(v) < 0.06, 0.72, 1) * (1 + 0.05 * fine[i, j])
        tone = pale * rng.uniform(0.8, 1.0) if rng.random() < 0.03 else tones[rng.integers(0, len(tones))] * rng.uniform(0.7, 1.15)
        col[i, j] = tone * s[:, None]
        hgt[i, j] = (0.25 * hgt[i, j] + 5 + rng.uniform(-6, 6) * u + rng.uniform(-5, 5) * v     # how it lies
                     + rng.uniform(1, 7) * v ** 2 + 0.6 * rib)
    for _ in range(count["twigs"]):
        length, wide = rng.uniform(0.06, 0.25), rng.uniform(0.003, 0.007)
        i, j, u, v = thing(length, wide, 1.0, rng.uniform(-0.12, 0.12) * length / wide)
        on = np.abs(v) < 1
        i, j, h = i[on], j[on], np.sqrt(1 - v[on] ** 2)
        col[i, j] = lin(TWIG) * (0.6 + 0.7 * h)[:, None]
        hgt[i, j] = np.maximum(hgt[i, j], 6 + 7 * h)
    hgt = ndi.gaussian_filter(hgt, 0.8, mode="wrap")
    gx, gy = ((np.roll(hgt, -1, ax) - np.roll(hgt, 1, ax)) * (0.5 * RELIEF * m / 1000) for ax in (1, 0))
    down, along = (gx * co + gy * si) / RATIO, gy * co - gx * si
    # on the ground itself the fall lies nearer to the east than on the map
    f = np.arctan2(si / RATIO, co)
    nrm = -np.stack([down * np.cos(f) - along * np.sin(f), down * np.sin(f) + along * np.cos(f)], -1)
    nrm /= np.sqrt(1 + (nrm ** 2).sum(-1, keepdims=True))
    half = lambda p: p.reshape(TEX, 2, TEX, 2, -1).mean((1, 3)).astype(np.float32)
    return half(col), half(nrm)


def picture(k):
    """[(k, "b" | "nm", PNG)] of direction k."""
    col, nrm = drawing(k)
    # The mean of the game's own picture of the litter, so that the bank has the litter's colour at every distance; round
    # it lighter and darker by a part of that colour: no hue of its own, no channel below nothing (black or green holes).
    rel = np.clip(CONTRAST * (col / col.mean((0, 1)) - 1), -0.85, 1.8)
    rel -= rel.mean((0, 1))
    b = np.clip((rel * np.array(GROUND) / (2 * STRENGTH)) * 255 + TEX_MEAN["t_forest_ground"] + 0.5, 0, 255).astype(np.uint8)
    z = np.sqrt(np.clip(1 - (nrm ** 2).sum(-1), 0.05, 1))
    nm = np.clip(np.stack([nrm[..., 0], GREEN * nrm[..., 1], z], -1) * 127.5 + 128, 0, 255).astype(np.uint8)
    out = []
    for kind, im in (("b", b), ("nm", nm)):
        f = io.BytesIO()
        Image.fromarray(im).save(f, "PNG", compress_level=9)
        out.append((k, kind, f.getvalue()))
    return out


# ---------------------------------------------------------------- how steep the ground is
G = None                       # the level (Ground), in every process


def _init(root):
    global G
    G = Ground(root)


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
    meadow = np.isin(lay, ids(MEADOW))
    natural = meadow | np.isin(lay, ids(WOOD))
    bank = steep_ground(v, was | natural)
    out = nearest_natural(lay, names, was, natural)
    # A bank between meadows is a meadow, too, all of it. The ground round it says so, not the strip of grass along the road.
    wood = np.repeat(np.repeat(share_of_wood(lay, names, lay.shape[0] // 2) > 0.5, 2, 0), 2, 1)
    out = nearest_natural(out, names, bank & ~wood & ~np.isin(out, ids(MEADOW)), meadow)
    bank &= wood | np.isin(out, ids((BANK,) + FALL))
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
    if BANK not in ter.names or LITTER not in by or len(names) > MAX_LAYERS:
        print(f"bank_ground: no {BANK} or {LITTER} layer, or no room for {DIRS} layers more: nothing done", flush=True)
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
    with ProcessPoolExecutor(workers) as ex:
        for some in ex.map(picture, range(DIRS)):
            for i, kind, data in some:
                out[f"{lv}/" + PICTURES % (i, kind)] = data
    for i, name in enumerate(FALL):
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, name))
        m = {**by[LITTER], "internalName": name, "persistentId": pid,
             "baseColorDetailTex": f"/{lv}/" + PICTURES % (i, "b"), "normalDetailTex": f"/{lv}/" + PICTURES % (i, "nm"),
             **{f"{c}DetailTex": f"/{lv}/art/terrains/t_grey_h.png" for c in ("ao", "height")},                   # neutral
             **{f"{c}DetailTexSize": TILE for c in ("baseColor", "normal", "roughness", "ao", "height")}}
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
