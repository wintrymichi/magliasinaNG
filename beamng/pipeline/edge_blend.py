"""v3.4 finish step edge_blend (michi 2026-12-19, screenshot of v3.3 at a road in the wood: "puoi fixxare anche questi
cambiamenti di texture improvvisi?"): no hard line where the forest floor meets the meadow.

The terrain has one material per vertex (1.5 m apart) and the game blends two neighbours over one square only, so the
edge between a forest floor layer (brown leaf litter) and a meadow layer (green grass) is a sharp 1.5 m switch along
the land cover outline (terrain.WARP only makes that line wavy). A real edge of the wood is a band of some metres where
leaves lie in the grass and grass grows in tongues between the litter.

This step dithers the layers in a band of BAND_M (varied by BAND_VAR) on both sides of every forest/meadow edge: the
chance of a vertex being forest floor goes smoothly from 0 to 1 across the band (smoothstep of its distance to the
edge), and a noise field of small clumps (FINE_M) and tongues (TONGUE_M) decides which vertices take it. Neighbouring
vertices of the two materials then blend into each other over the whole band, in patches, instead of along a line.

What a vertex becomes keeps every rule of the other steps:
- only the plain natural layers take part (FOREST: the forest floors with their light, litter and verge twins;
  MEADOW: Grass, GardenGrass and their verge twins); roads, yards, Bank, rock, water, ForestRock, BankWood stay;
- a meadow vertex that turns forest takes the twin of the nearest forest vertex's floor: its verge twin (no
  undergrowth) if it was a verge itself or lies within CLEAR squares of anything that must keep plants off (a steep
  slope where the terrain skin is, a Bank/rock/paved/verge vertex), its light twin (the edge of the wood) otherwise;
- a forest vertex that turns meadow takes the nearest meadow vertex's layer, its verge twin if it was a verge.
So nothing new grows under the skin or by a road, and no new terrain layer, texture or GroundCover is added.

Beside the roads (michi 2026-12-19, the Cantonale above Magliaso: "fixxa ste cose con i guard rail anche") the strip
between the asphalt and the bank behind the guard rails is a patchwork of bare layers, each a 1.5 m block with a hard
edge: the verge twins (leaf litter, grass), Bank and Rock (gravelly). None of them carries a GroundCover, so they can
swap freely: verge_dither gives every such vertex within STRIP_M of paved ground the layer of a bare vertex up to
JITTER_M away (a random offset per vertex, clumped a little), so their edges become a dithered band of about 2 x
JITTER_M instead of a line. Paved ground and everything with plants never spreads or changes there.

The heights stay as they are. Not idempotent (a second run would blend the blended band again): the step writes
MARKER and does nothing on a level that has it.
"""
import json, os, struct, time
import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtr
import bng
import tilepool
from config import LEVEL_NAME, TER_SQUARE

BAND_M = 7.0          # m on either side of the edge over which the share of forest floor goes from 0 to 1
BAND_VAR = 0.3        # the band is this share wider or narrower along the edge (noise of about TONGUE_M)
FINE_M = 1.2          # m (sigma) of the small clumps of leaves in the grass / grass in the leaves
TONGUE_M = 6.0        # m (sigma) of the larger tongues
FINE_W = 0.7          # weight of the fine noise against the tongues
# v2 (michi 2026-12-20, nightly v3.4: "non hai sfumato niente"): with a 3 m band and sub-square clumps the dither only
# made the line ragged by one vertex, and each layer had a base colour of its own (the meadow's from the orthophoto,
# the wood's a 256 m tile), so the colour still switched at the line. Now a 7 m band with clumps of 1-2 squares, and
# the forest and meadow layers share ONE base colour map of the whole block (as Italy does with t_terrain_base_b):
# the two colours blended over BASE_BLUR_M across the edge, so only the detail texture changes, in patches.
BASE_BLUR_M = 14.0    # m (sigma) of the blend of the forest and meadow base colours across their edges
SHARED_BASE = "art/terrains/t_base_natural_b.png"
STEEP_DEG = 35.0      # the terrain skin covers the banks from terrain.STEEP_BANK (40) down: no undergrowth from here
CLEAR = 2             # squares kept free of undergrowth round the skin, rock, Bank, paved ground and the verges
ROWS = 512            # terrain rows per band (with a margin of MARGIN rows on either side)
SEED = 1912
STRIP_M = 6.0         # m from paved ground (the road edge and its guard rails) where the bare layers are dithered
JITTER_M = 2.5        # m: the largest offset a bare vertex takes its layer from (the band is about twice that)
JITTER_SIGMA = 0.5    # m (sigma) of the clumping of the offsets
BARE = ("GrassVerge", "GardenGrassVerge", "ForestFloorVerge", "ForestFloor2Verge", "Bank", "BankWood", "Rock",
        "ForestRock")
PAVED = ("Asphalt", "Concrete")
MARKER = "art/terrains/edge_blend.txt"   # json inside; not .json, so the game never reads it as a level file

FOREST_BASE = ("ForestFloor", "ForestFloor2")
FOREST_TWINS = {b: (b, b + "Light", b + "Litter", b + "Verge") for b in FOREST_BASE}
MEADOW_BASE = ("Grass", "GardenGrass")
MEADOW_TWINS = {b: (b, b + "Verge") for b in MEADOW_BASE}
# not plain ground: plants must keep CLEAR squares from these (the verge twins mark the road edges)
KEEP_OFF = ("Asphalt", "Concrete", "Gravel", "Rock", "Mud", "Bank", "BankWood", "ForestRock",
            "GrassVerge", "GardenGrassVerge", "ForestFloorVerge", "ForestFloor2Verge")


def _noise(shape, sigma_px, rng):
    """A smooth gaussian field of std 1 (filtered white noise, renormalised)."""
    f = tilepool.gaussian_filter(rng.standard_normal(shape).astype(np.float32), sigma_px, mode="wrap")
    return f / max(float(f.std()), 1e-6)


def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def blend(lay, names, H):
    """(new layers, stats): lay (n, n) uint8 with names, H (n, n) float32 heights (m) for the slope."""
    n = lay.shape[0]
    idx = {m: names.index(m) for m in names}
    fam_of = np.zeros(256, np.int8)                       # 1 forest, -1 meadow, 0 other
    base_of = np.full(256, -1, np.int16)                  # the base layer's index
    verge_of = np.zeros(256, bool)
    for fams, sign in ((FOREST_TWINS, 1), (MEADOW_TWINS, -1)):
        for b, twins in fams.items():
            for t in twins:
                if t in idx:
                    fam_of[idx[t]] = sign
                    base_of[idx[t]] = idx.get(b, -1)
                    verge_of[idx[t]] = t.endswith("Verge")
    keep_off = np.zeros(256, bool)
    for m in KEEP_OFF:
        if m in idx:
            keep_off[idx[m]] = True
    light_of = {idx[b]: idx.get(b + "Light", idx[b]) for b in FOREST_BASE if b in idx}
    fverge_of = {idx[b]: idx.get(b + "Verge", idx[b]) for b in FOREST_BASE if b in idx}
    mverge_of = {idx[b]: idx.get(b + "Verge", idx[b]) for b in MEADOW_BASE if b in idx}

    band_px = BAND_M * (1 + BAND_VAR) / TER_SQUARE
    margin = int(np.ceil(band_px + 4 * TONGUE_M / TER_SQUARE)) + CLEAR + 2
    out = lay.copy()
    # one noise over the whole block (no seams between the row bands), float32: 3 x 268 MB at 8192
    rng = np.random.default_rng(SEED)
    width = (BAND_M * (1 + BAND_VAR * np.clip(_noise((n, n), TONGUE_M * 2 / TER_SQUARE, rng), -1.5, 1.5) / 1.5)
             ).astype(np.float32)
    u = _noise((n, n), FINE_M / TER_SQUARE, rng)
    u *= FINE_W
    u += (1 - FINE_W) * _noise((n, n), TONGUE_M / TER_SQUARE, rng)
    u /= np.float32(np.hypot(FINE_W, 1 - FINE_W))           # std about 1 again (the two fields are independent)
    st = {"to_forest_light": 0, "to_forest_verge": 0, "to_meadow": 0, "to_meadow_verge": 0, "band_vertices": 0}
    tan_steep = np.tan(np.radians(STEEP_DEG))
    for r0 in range(0, n, ROWS):
        r1 = min(n, r0 + ROWS)
        a0, a1 = max(0, r0 - margin), min(n, r1 + margin)
        L = lay[a0:a1]
        fam = fam_of[L]
        F, M = fam > 0, fam < 0
        if not F.any() or not M.any():
            continue
        dF, iF = ndi.distance_transform_edt(~F, return_indices=True)    # to the nearest forest vertex (squares)
        dM, iM = ndi.distance_transform_edt(~M, return_indices=True)
        s = np.where(F, dM - 0.5, -(dF - 0.5)) * TER_SQUARE            # m from the edge, + into the wood
        w = width[a0:a1]
        p = _smoothstep((s + w) / (2 * w))                                 # share of forest floor
        want_f = ndtr(u[a0:a1]) < p                                        # uniform 0..1 noise, clumped
        inband = (F | M) & (np.abs(s) < w)
        flip_to_f = inband & M & want_f
        flip_to_m = inband & F & ~want_f
        st["band_vertices"] += int(inband[r0 - a0:r1 - a0].sum())
        # where the undergrowth must not grow: the skin's slopes and CLEAR squares round them and round KEEP_OFF
        Hb = H[a0:a1]
        gy, gx = np.gradient(Hb, TER_SQUARE)
        bad = (np.hypot(gx, gy) > tan_steep) | keep_off[L]
        bad = ndi.binary_dilation(bad, np.ones((2 * CLEAR + 1,) * 2, bool))
        # meadow -> forest: the floor of the nearest forest vertex, verge twin or light twin
        nb = base_of[L[iF[0], iF[1]]]                    # the floor of the nearest forest vertex
        new = out[r0:r1]
        own = slice(r0 - a0, r1 - a0)
        for b in np.unique(nb[flip_to_f]):
            sel = (flip_to_f & (nb == b))[own]
            v = sel & (verge_of[L] | bad)[own]
            new[sel & ~v] = light_of[int(b)]
            new[v] = fverge_of[int(b)]
            st["to_forest_light"] += int((sel & ~v).sum())
            st["to_forest_verge"] += int(v.sum())
        mb = base_of[L[iM[0], iM[1]]]
        for b in np.unique(mb[flip_to_m]):
            sel = (flip_to_m & (mb == b))[own]
            v = sel & verge_of[L][own]
            new[sel & ~v] = int(b)
            new[v] = mverge_of[int(b)]
            st["to_meadow"] += int((sel & ~v).sum())
            st["to_meadow_verge"] += int(v.sum())
        del dF, iF, dM, iM
    return out, st


def verge_dither(lay, names, seed=SEED + 1):
    """(new layers, changed count): the bare layers (BARE) within STRIP_M of PAVED take the layer of a bare vertex at
    a random offset of up to JITTER_M (both from the input, so the result does not depend on the order)."""
    n = lay.shape[0]
    idx = {m: i for i, m in enumerate(names)}
    bare_of = np.zeros(256, bool)
    paved_of = np.zeros(256, bool)
    for m in BARE:
        if m in idx:
            bare_of[idx[m]] = True
    for m in PAVED:
        if m in idx:
            paved_of[idx[m]] = True
    amp = JITTER_M / TER_SQUARE
    rng = np.random.default_rng(seed)
    offs = []
    for _ in range(2):        # the offsets: mostly per vertex, a little clumped, about uniform over -amp..amp
        f = 0.85 * rng.standard_normal((n, n)).astype(np.float32)
        f += 0.15 * _noise((n, n), JITTER_SIGMA / TER_SQUARE, rng)
        f /= np.float32(np.hypot(0.85, 0.15))
        offs.append(np.rint((2 * ndtr(f) - 1) * amp).astype(np.int8))
        del f
    dy, dx = offs
    strip = int(np.ceil(STRIP_M / TER_SQUARE))
    k = int(np.ceil(amp))
    out = lay.copy()
    changed = 0
    for r0 in range(0, n, ROWS):
        r1 = min(n, r0 + ROWS)
        a0, a1 = max(0, r0 - strip - k), min(n, r1 + strip + k)
        L = lay[a0:a1]
        near = ndi.distance_transform_edt(~paved_of[L]) <= strip
        rr, cc = np.nonzero((bare_of[L] & near)[r0 - a0:r1 - a0])
        rr = rr + r0
        sr = np.clip(rr + dy[rr, cc], 0, n - 1)
        sc = np.clip(cc + dx[rr, cc], 0, n - 1)
        src = lay[sr, sc]
        ok = bare_of[src]
        new = np.where(ok, src, lay[rr, cc])
        changed += int((new != lay[rr, cc]).sum())
        out[rr, cc] = new
    return out, changed


def _tex(zi, path):
    from PIL import Image
    import io
    return np.asarray(Image.open(io.BytesIO(zi.read(path.lstrip("/")))).convert("RGB"), np.float32)


def shared_base(zi, lv, lay, names, st):
    """[(file, bytes)]: one base colour map for every forest and meadow layer (SHARED_BASE, the size and orientation of
    the meadow maps: the whole block, terrain.BASE_TEX px, row 0 at the north) and the terrain materials pointing to
    it. Each pixel takes the base colour of the wood (its layer's map, tiled as the game tiles it) and of the meadow
    (its whole-block map), mixed by the share of forest layers round it, blurred over BASE_BLUR_M."""
    from PIL import Image
    import io
    import terrain
    mf = f"{lv}/art/terrains/main.materials.json"
    mats = json.loads(zi.read(mf))
    by_name = {m["internalName"]: (k, m) for k, m in mats.items()
               if isinstance(m, dict) and m.get("class") == "TerrainMaterial"}
    fam = {}
    for fams, sign in ((FOREST_TWINS, 1), (MEADOW_TWINS, -1)):
        for b, twins in fams.items():
            for t in twins:
                if t in by_name and t in names:
                    fam[t] = (sign, b)
    n = lay.shape[0]
    px = terrain.BASE_TEX
    f = n // px                                     # vertices per base pixel
    size_m = n * TER_SQUARE                         # (the sizes in the materials count squares: terrain.BASE_SIZE)
    # share of each base layer per pixel (rows as the .ter: row 0 = south)
    share = {}
    for t, (sign, b) in fam.items():
        m = (lay == names.index(t)).reshape(px, f, px, f).mean((1, 3), dtype=np.float32)
        share[b] = share.get(b, 0) + m
    cols = {}
    yy, xx = np.mgrid[0:px, 0:px].astype(np.float32)
    for b in set(b for _, b in fam.values()):
        k, m = by_name[b]
        im = _tex(zi, m["baseColorBaseTex"])
        tile = float(m.get("baseColorBaseTexSize", n)) * TER_SQUARE
        h, w = im.shape[:2]
        # the pixel's centre in m from the block's south-west corner, then the texel of the layer's own map
        xm, ym = (xx + 0.5) * size_m / px, (yy + 0.5) * size_m / px
        u = ((xm % tile) / tile * w).astype(int).clip(0, w - 1)
        v = ((ym % tile) / tile * h).astype(int).clip(0, h - 1)
        if terrain.BASE_FLIP:
            v = h - 1 - v
        cols[b] = im[v, u]
    sig = BASE_BLUR_M / (size_m / px)
    wsum = {b: ndi.gaussian_filter(s_, sig) for b, s_ in share.items()}
    tot = sum(wsum.values())
    out = np.zeros((px, px, 3), np.float32)
    for b, w_ in wsum.items():
        out += cols[b] * (w_ / np.maximum(tot, 1e-6))[..., None]
    none = tot < 1e-4                                 # far from any natural layer: the meadow's colour (never seen)
    if none.any():
        out[none] = cols.get("Grass", next(iter(cols.values())))[none]
    if terrain.BASE_FLIP:
        out = out[::-1]
    buf = io.BytesIO()
    Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8)).save(buf, "PNG")
    path = f"/{lv}/{SHARED_BASE}"
    for t in fam:
        k, m = by_name[t]
        m["baseColorBaseTex"] = path
        for key in ("baseColorBaseTexSize", "normalBaseTexSize", "roughnessBaseTexSize", "aoBaseTexSize",
                    "heightBaseTexSize"):
            m[key] = n                              # the flat base maps of the layer go with it (one size each)
    st["shared_base_layers"] = sorted(fam)
    return [(f"{lv}/{SHARED_BASE}", buf.getvalue()), (mf, json.dumps(mats, indent=1).encode("utf-8"))]


def edge_blend_step(root, report=None):
    """Finish step: the .ter's layers blended across the forest/meadow edges (heights, names and everything else
    as they were) and MARKER written; nothing on a level that has MARKER already."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    if f"{lv}/{MARKER}" in zi.NameToInfo:
        print("edge_blend: the level is blended already (%s), nothing to do" % MARKER, flush=True)
        return 0
    blk = next(json.loads(l) for l in zi.read(f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               .decode("utf-8").splitlines() if l.strip() and '"TerrainBlock"' in l)
    Z0, MAXH = float(blk["position"][2]), float(blk["maxHeight"])
    ter_name = f"{lv}/theTerrain.ter"
    data = zi.read(ter_name)
    n = struct.unpack("<I", data[1:5])[0]                   # as walls.read_ter (not imported: it needs rasterio)
    q = np.frombuffer(data, "<u2", n * n, 5).reshape(n, n)
    lay = np.frombuffer(data, np.uint8, n * n, 5 + 2 * n * n).reshape(n, n)
    names = json.loads(zi.read(f"{lv}/theTerrain.terrain.json"))["materials"]
    H = Z0 + q.astype(np.float32) * np.float32(MAXH / 65535.0)
    new_lay, st = blend(lay, names, H)
    del H
    new_lay, st["verge_dithered"] = verge_dither(new_lay, names)
    shared = shared_base(zi, lv, new_lay, names, st)
    head = 5 + 2 * n * n
    new_ter = data[:head] + np.ascontiguousarray(new_lay).tobytes() + data[head + n * n:]
    assert len(new_ter) == len(data) and new_ter[:head] == data[:head]        # heights and names as they were
    st.update(changed=int((new_lay != lay).sum()), seconds=round(time.time() - t0),
              params=dict(BASE_BLUR_M=BASE_BLUR_M, BAND_M=BAND_M, BAND_VAR=BAND_VAR, FINE_M=FINE_M, TONGUE_M=TONGUE_M, FINE_W=FINE_W,
                          STEEP_DEG=STEEP_DEG, CLEAR=CLEAR, STRIP_M=STRIP_M, JITTER_M=JITTER_M))
    for name, payload in [(ter_name, new_ter), (f"{lv}/{MARKER}", json.dumps(st, indent=1).encode("utf-8"))] + shared:
        p = zi.path(name)                            # a new file (os.replace): hard-linked copies stay as they were
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(payload)
        os.replace(p + ".tmp", p)
    print("edge_blend: %s (%.0f s)" % (json.dumps(st), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(st, open(report, "w"), indent=1)
    return 0
