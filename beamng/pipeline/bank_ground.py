"""v3.6 finish step bank_ground: the ground of the steep banks is not stretched, and no bank of a meadow has patches (michi,
October 2026: "scarpate stirate", "rendi più omogeneo"; December: "macchie non naturali").

Since one_ground a cut slope is the terrain itself, so one sees the terrain's own layers on it, which the terrain skin had
hidden: Bank above all, the game's mossy ground with dead leaves (t_forest_ground_02). In the game it looks well in the
woods, but for two things (the photos of 24 December):

1. Stretching. The game lays the textures of a terrain on it from straight above: on a bank of 60 degrees a picture is drawn
   out to twice its length down the slope, on one of 70 degrees to three times. (TerrainMaterial.useSideProjection does
   nothing in the game's own shaders of 0.41: shaders/common/terrain.) A picture that is squeezed beforehand comes out
   right: the banks get DIRS layers, one for every direction they can fall, each with a picture RATIO times shorter along
   that direction: right at 60 degrees, one and a half times too short or too long at 45 and 70. They go on the ground of
   CORE degrees and more with that of LOW and more round it, REACH squares at most; pieces under SPECK squares go, holes in
   them close. Squares with a wall or a house in them do not count: their steep faces are inside it.
2. Patches. terrain.py gives every vertex of more than 40 degrees the Bank layer, one by one: 123,000 pieces, half of them a
   vertex or two. In the brown litter of a wood that is moss. In a lawn it is a yellow spot: between meadows a bank becomes
   a meadow, all of it (one_ground.QUIET: without plants). Specks of the Rock layer go, too.

The pictures are our own, because a picture of the game cannot be squeezed without a copy of it in the zip: moss, bare
earth, dead leaves, stones and twigs, their colours measured on the game's in the photos (drawing()). Every direction is
drawn by itself, with the same things at the same places. The rest of the layers is Bank (base map, macro texture,
strengths), and the pictures have the mean colour of its detail texture: a steep bank and the moss round it are alike.

At most MAX_LAYERS layers go into the game's terrain shader. A second run does nothing: the level has the layers.
"""
import io, json, sys, time, uuid
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy import fft, ndimage as ndi
import bng
from config import LEVEL_NAME
from ground_colours import TEX_MEAN, share_of_wood
from level_shapes import write_files
from one_ground import QUIET, Ground, clip_box, ground, near_box, parity, raster, up_faces

BANK = "Bank"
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
STRENGTH = 0.45                # baseColorDetailStrength of Bank near the camera
RELIEF = 0.6                   # of the drawing's true relief (the terrain shader makes it 1.4 times as strong)
GREEN = -1                     # north in the green channel of a detail normal map (terrain.h.hlsl turns it round)
PICTURES = "art/terrains/t_bank_fall%d_%s.png"
# Colours in linear light, from the photos. The game's picture has little blue, and with the base map its mean is under
# nothing there. Ours has the same mean, so the dark of the moss is under nothing: else the leaves would have no blue, either.
MOSS = (0.006, 0.006, -0.100), (0.080, 0.072, -0.080), (0.205, 0.195, 0.030)        # between the tufts, tufts, their tips
SOIL, TWIG = ((0.055, 0.038, 0.026), (0.175, 0.132, 0.096)), (0.050, 0.037, 0.024)
LEAVES = ((0.126, 0.090, 0.068), (0.148, 0.106, 0.080), (0.140, 0.078, 0.034), (0.096, 0.063, 0.041), (0.160, 0.108, 0.040),
          (0.112, 0.083, 0.069))
STONES = ((0.150, 0.135, 0.115), (0.105, 0.098, 0.088))
PER_M2 = dict(leaves=26, stones=7, twigs=0.5)
HEAPS = 0.75                   # of the leaves lie together, where there is no moss


# ---------------------------------------------------------------- the drawing
def drawing(k, seed=61):
    """((TEX, TEX, 3) colour in linear light, (TEX, TEX, 2) normal to the east and to the north): the ground of a bank that
    falls along direction k, seen from straight above, TILE squares wide and tileable: moss, bare earth between it, dead
    leaves that it grows over, small stones and twigs. Columns go east, rows north: the terrain shader puts the first row of
    a detail texture in the south (it turns base textures only). Every direction has the same things at the same places:
    one passes into the next."""
    rng = np.random.default_rng(seed)
    n = 2 * TEX
    m = n / (TILE * 1.5)                                            # px per metre
    a = np.pi * k / DIRS
    co, si = np.cos(a), np.sin(a)
    # down the fall a pixel is RATIO times as long as along the bank
    fx, fy = np.fft.rfftfreq(n)[None], np.fft.fftfreq(n)[:, None]
    f2 = (((fx * co + fy * si) / RATIO) ** 2 + (fy * co - fx * si) ** 2).astype(np.float32)
    rgb = lambda c: np.asarray(c, np.float32)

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

    step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    fine, sprig, grain, clod, patch, wide = (noise(s) for s in (0.0030, 0.0068, 0.014, 0.035, 0.11, 0.30))
    # moss: tufts with dark gaps between them, lighter and darker by the hand's breadth
    tone = np.clip(0.55 + 0.18 * sprig + 0.10 * fine + 0.05 * grain + 0.08 * clod + 0.12 * patch, 0, 1)
    tone *= 1 - 0.9 * step(-sprig - 0.15 * fine - 0.20 * clod - 0.30 * patch, 1.05, 1.75)
    dark, mid, tip = (rgb(c) for c in MOSS)
    t = tone[..., None]
    col = np.where(t < 0.5, dark + (mid - dark) * (t / 0.5), mid + (tip - mid) * ((t - 0.5) / 0.5))
    hgt = 10 + 2.6 * sprig + 1.5 * grain + 9 * clod                 # mm
    # bare earth, the moss gets thin round it
    heap = 0.80 * patch + 0.60 * wide
    bare = step(heap + 0.30 * clod + 0.25 * grain + 0.35 * sprig, 0.35, 1.55)
    t = np.clip(0.50 + 0.12 * fine + 0.17 * grain + 0.20 * clod - 0.12 * patch, 0, 1)[..., None]
    col = col * (1 - bare[..., None]) + (rgb(SOIL[0]) * (1 - t) + rgb(SOIL[1]) * t) * bare[..., None]
    hgt = hgt * (1 - bare) + (2 * grain + 5 * clod + 0.8 * fine) * bare
    count = {a: int(c * RATIO * (TILE * 1.5) ** 2) for a, c in PER_M2.items()}

    def lies_well(i, j):                                            # its middle, away from the moss
        return len(i) > 0 and heap[i[len(i) // 2], j[len(j) // 2]] > 0.45

    for _ in range(count["stones"]):
        size = 0.008 + 0.035 * rng.random() ** 3
        i, j, u, v = thing(size, size * rng.uniform(0.6, 1.0))
        h2 = 1 - u * u - v * v - 0.25
        on = h2 > 0
        if not lies_well(i, j):
            continue
        i, j, h = i[on], j[on], np.sqrt(h2[on])
        col[i, j] = rgb(STONES[rng.integers(0, len(STONES))]) * rng.uniform(0.75, 1.1) * (0.6 + 0.5 * h + 0.05 * fine[i, j])[:, None]
        hgt[i, j] += h * size * 500
    for q in range(count["leaves"]):                                # one over the other, each with its shade
        length = rng.uniform(0.045, 0.080)
        shape, bend, own = length * rng.uniform(0.42, 0.66), rng.uniform(-0.35, 0.35), q >= HEAPS * count["leaves"]
        for _ in range(40):
            i, j, u, v = thing(length, shape, 1.12, bend)
            if own or lies_well(i, j):
                break
        e = np.clip(1 - u * u, 0, 1) ** rng.uniform(0.7, 1.0) * (1 + 0.03 * np.sin(u * rng.uniform(30, 45) + q) + 0.10 * clod[i, j] + 0.08 * grain[i, j])
        d = np.abs(v) - e                                           # its edge
        on = (d < 0) & (np.abs(u) < 1)
        out = (d < 0.5) & ~on
        col[i[out], j[out]] *= (0.6 + 0.8 * np.clip(d[out], 0, 0.5))[:, None]
        i, j, u, v, e = i[on], j[on], u[on], v[on], e[on]
        rib = np.abs(((u + 0.35 * np.abs(v)) * 7) % 1 - 0.5)
        s = (1 + rng.uniform(-0.3, 0.3) * v + rng.uniform(-0.15, 0.15) * u) * (0.95 + 0.10 * rib)
        s = s * np.where(np.abs(v) < 0.06, 0.82, 1) * (1 + 0.05 * fine[i, j] + 0.09 * grain[i, j] + 0.07 * clod[i, j])
        tone = rgb(LEAVES[rng.integers(0, len(LEAVES))]) * rng.uniform(0.7, 1.15)
        free = sprig[i, j] + 0.8 * grain[i, j] + 0.6 * clod[i, j] < rng.uniform(0.6, 2.5) + 2 * bare[i, j]       # moss over the rest
        i, j, u, v, s, rib = (x[free] for x in (i, j, u, v, s, rib))
        col[i, j] = tone * s[:, None]
        hgt[i, j] = (0.3 * hgt[i, j] + 9 + rng.uniform(-8, 8) * u + rng.uniform(-7, 7) * v      # how it lies
                     + rng.uniform(-4, 9) * v ** 2 + 0.6 * rib)
    for _ in range(count["twigs"]):
        length, wide = rng.uniform(0.06, 0.22), rng.uniform(0.003, 0.006)
        i, j, u, v = thing(length, wide, 1.0, rng.uniform(-0.12, 0.12) * length / wide)
        on = np.abs(v) < 1
        i, j, h = i[on], j[on], np.sqrt(1 - v[on] ** 2)
        col[i, j] = rgb(TWIG) * (0.6 + 0.7 * h)[:, None]
        hgt[i, j] = np.maximum(hgt[i, j], 8 + 7 * h)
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
    # The mean of the game's own picture: the bank has the colour of the Bank layer round it at every distance.
    b = (col - col.mean((0, 1))) / (2 * STRENGTH) * 255 + TEX_MEAN["t_forest_ground_02"]
    b = np.clip(b + 0.5, 0, 255).astype(np.uint8)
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
    bank, speck = lay == names.index(BANK), np.zeros(lay.shape, bool)
    if "Rock" in names:                                             # specks of rock
        lab, size = pieces(lay == names.index("Rock"))
        speck = ((size > 0) & (size < SPECK))[lab]
    meadow = np.isin(lay, ids(MEADOW))
    natural = bank | meadow | np.isin(lay, ids(WOOD))
    steep = steep_ground(v, natural | speck)
    out = nearest_natural(lay, names, speck, natural)
    # In a wood or between meadows? The ground round a place says so, not the strip of grass along the road.
    wood = np.repeat(np.repeat(share_of_wood(lay, names, lay.shape[0] // 2) > 0.5, 2, 0), 2, 1)
    lawn = (bank | speck | steep) & ~wood & ~meadow
    out = nearest_natural(out, names, lawn, meadow)
    fall = steep & (wood | (out == names.index(BANK)))
    out[fall] = np.array(ids(FALL), np.uint8)[k[fall]]
    n = lambda m: int((pieces(m)[1] > 0).sum())
    return out, dict(bank=int(bank.sum()), pieces=n(bank), steep=int(fall.sum()), steep_pieces=n(fall),
                     to_meadow=int((lawn & np.isin(out, ids(MEADOW))).sum()), left=int((out == names.index(BANK)).sum()))


# ---------------------------------------------------------------- the step
def bank_ground_step(root, report=None, workers=4):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    _init(root)
    ter, zi = G, bng.LevelFiles(root)
    mats_file = f"{lv}/art/terrains/main.materials.json"
    mats = json.loads(zi.read(mats_file))
    by = {m.get("internalName"): m for m in mats.values() if m.get("class") == "TerrainMaterial"}
    names = ter.names + [n for n in FALL if n not in ter.names]
    if BANK not in ter.names or BANK not in by or len(names) > MAX_LAYERS or len(names) == len(ter.names):
        print(f"bank_ground: no {BANK} layer, no room for {DIRS} layers more, or done before: nothing to do", flush=True)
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
        m = {**by[BANK], "internalName": name, "persistentId": pid,
             "baseColorDetailTex": f"/{lv}/" + PICTURES % (i, "b"), "normalDetailTex": f"/{lv}/" + PICTURES % (i, "nm"),
             **{f"{c}DetailTex": f"/{lv}/art/terrains/t_grey_h.png" for c in ("roughness", "ao", "height")},       # neutral
             **{f"{c}DetailTexSize": TILE for c in ("baseColor", "normal", "roughness", "ao", "height")}}
        mats[f"{name}-{pid}"] = m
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
