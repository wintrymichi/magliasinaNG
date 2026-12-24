"""v3.6 finish step ground_colours (michi 2026-12-24, screenshots of v3.5): the terrain's colours where they belong, and
no black meadows.

Two faults, both found by reading the game's terrain shader (shaders/common/terrain/terrain.h.hlsl) and checked on nine
in-game stills of v3.5 and on michi's screenshots:

1. The size of a terrain texture (baseColorBaseTexSize and the others) counts terrain SQUARES, not metres: the shader
   divides the position in squares by it. Every game level says so: johnson_valley has 4096 squares of 0.75 m and a
   base map of size 4096, derby 2048 of 0.3 m and 2048, hirochi_raceway 2048 of 0.75 m and 2048. Our 12288 (metres, for
   8192 squares of 1.5 m) drew the base colour map 1.5 times too large from the south-west corner: every place took
   its colour from another one up to 4 km away. As long as a layer had one colour of its own nobody could see it.
   Since v3.4 the meadow and the wood share one map (edge_blend), and a meadow whose place falls on a wood in the
   stretched map took the wood's dark base: black ground (Via Pianca, the bends after Pura, Novaggio, Arosio).
2. What one sees is base + (macro - 0.5) * 2 * strength + (detail - 0.5) * 2 * strength, the base in linear light, the
   other two as stored. The game's textures are not neutral: t_macro_grass takes 0.055 off every channel (a third to a
   half of a meadow's base), t_macro_forest and t_forest_ground add 0.13 of red. One base for both layers therefore is
   not one colour: beside a wood the litter shone and the grass went black.

So the step writes the size in squares and gives every natural layer a base map of its own, made from the shared one
(edge_blend.SHARED_BASE, which stays as the source): away from the edges the layers look as they always did, and
across an edge the base makes up for the difference of the textures, so the ground passes from wood to meadow in one
colour with only the texture changing. The banks (bank_ground's layers) and the rock (Rock, ForestRock) lean towards the
colour of the ground round them (BANK_LOCAL, ROCK_LOCAL): with the terrain skin gone (one_ground) they are what one sees on
a cut slope, and a dark olive patch in the brown litter would be the next "pezza".
Runs after bank_ground. Idempotent: it always starts from the shared map and the layers.
"""
import io, json, os, struct, sys, time
import numpy as np
from scipy import ndimage as ndi
import bng
from config import LEVEL_NAME, TER_SQUARE
from level_shapes import read_rows

SHARED = "art/terrains/t_base_natural_b.png"          # edge_blend.SHARED_BASE
SIZES = ("baseColorBaseTexSize", "normalBaseTexSize", "roughnessBaseTexSize", "aoBaseTexSize", "heightBaseTexSize")
# Mean raw value (0..255) of the game's terrain textures (BeamNG 0.41): the shader adds (value - 0.5) * 2 * strength.
TEX_MEAN = {
    "t_grass_01": (124, 124, 124), "t_macro_grass": (110, 110, 110), "t_dirt_vegetation": (131, 131, 130),
    "t_forest_ground": (147, 141, 132), "t_macro_forest": (155, 129, 127),
    "t_forest_ground_02": (121, 125, 97), "t_macro_dirt_forest": (103, 103, 103),
    "t_macro_rocky": (131, 131, 131), "t_dirt_rocky": (121, 121, 121),
}
AT_M = 60.0            # m from the camera where the layers' colours are made to meet (the strengths change with it)
BLUR_M = 14.0          # m (sigma) of the passage from wood to meadow, as the shared map's own (edge_blend.BASE_BLUR_M)
FAR_MAX, FAR_MIN = 0.03, 0.05   # linear: a base stands at most this much over / under the colour it is meant to give
                       # (or as the shared map does): beyond the detail's 160 m only base and macro are left
FAMILIES = {           # base layer: (its twins, how the map is called, "wood" | "meadow" | "bank" | "rock")
    "Grass": ("grass", "meadow"), "GardenGrass": ("gardengrass", "meadow"),
    "ForestFloor": ("forest", "wood"), "ForestFloor2": ("forest2", "wood"),
    "BankFall0": ("bank", "bank"), "Bank": ("bank", "bank"),       # (the map is made for the first layer that has it)
    "BankWood": ("forest", "wood"),                                # bank_ground: it looks like the litter round it
    "Rock": ("rockground", "rock"), "ForestRock": ("rockground", "rock"),
}
TWINS = ("", "Verge", "Light", "Litter", "Edge")
WOOD, MEADOW = ("ForestFloor", "ForestFloor2"), ("Grass", "GardenGrass")
BANK_EARTH = (78, 80, 48)     # sRGB: damp earth and moss, mixed with the colour of the ground round the bank
BANK_LOCAL = 0.8              # share of that ground's colour
ROCK_GREY = (108, 107, 97)    # sRGB: gneiss (terrain_colors: 110, 110, 100)
ROCK_LOCAL = 0.35


def to_linear(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def strength(s, d, dist):
    """The share of an overlay at dist m (terrain.h.hlsl calculateStrenth, no attenuation): s = [near, far], d = the four
    distances."""
    f = lambda a, b: 1.0 if b <= a else min(max((dist - a) / (b - a), 0.0), 1.0)
    return s[0] * (1 - f(d[1], d[2])) + s[1] * f(d[1], d[2])


def overlay(m, dist=AT_M):
    """(3,) what the macro and detail textures of a terrain material add to its base colour at dist m (linear)."""
    out = np.zeros(3)
    for k, cut in (("Macro", 1000.0), ("Detail", 250.0)):
        tex = os.path.basename(m.get(f"baseColor{k}Tex", "")).rsplit(".", 1)[0]
        tex = tex[:-2] if tex.endswith("_b") else tex
        d = m.get("macroDistances" if k == "Macro" else "detailDistances", [0, 10, 100, 1000])
        if tex in TEX_MEAN and dist < min(cut, d[3]):
            out += (np.array(TEX_MEAN[tex]) / 127.5 - 1) * strength(m.get(f"baseColor{k}Strength", [0, 0]), d, dist)
    return out


def family(name):
    """The base layer of a terrain layer (GrassVerge -> Grass), None for the others."""
    if name.startswith("BankFall"):                                # bank_ground.FALL: one layer for every direction
        return "BankFall0"
    for b in FAMILIES:
        if name.startswith(b) and name[len(b):] in TWINS:
            return b
    return None


def share_of_wood(lay, names, px):
    """(px, px) share of wood in the natural ground round every pixel of a base map (row 0 = south), blurred as the
    shared map; and the weight of the natural ground there."""
    n = lay.shape[0]
    f = n // px
    s = {}
    for kind, bases in (("wood", WOOD), ("meadow", MEADOW)):
        ids = [i for i, m in enumerate(names) if family(m) in bases]
        lut = np.zeros(256, np.float32)
        lut[ids] = 1
        s[kind] = np.concatenate([lut[lay[r:r + f * 64]].reshape(-1, f, px, f).mean((1, 3))
                                  for r in range(0, px * f, f * 64)])
    sig = BLUR_M / (n * TER_SQUARE / px)
    a, b = (ndi.gaussian_filter(s[k], sig) for k in ("wood", "meadow"))
    # far from both (lake, towns): the nearest natural ground
    tot = a + b
    w = a / np.maximum(tot, 1e-6)
    no = tot < 1e-3
    if no.any() and not no.all():
        i = ndi.distance_transform_edt(no, return_distances=False, return_indices=True)
        w = w[tuple(i)]
    return w


def base_maps(S, w, mats):
    """{map name: (px, px, 3) linear base colours, row 0 = south}: S the shared base (linear), w the share of wood."""
    by = {m["internalName"]: m for m in mats}
    ref = {}
    for kind, bases in (("wood", WOOD), ("meadow", MEADOW)):
        b = next(b for b in bases if b in by)
        ref[kind] = overlay(by[b])
    # the colour one sees: wood and meadow each with its own textures, mixed by the share of wood
    seen = S + w[..., None] * ref["wood"] + (1 - w[..., None]) * ref["meadow"]
    out = {}
    for b, (name, kind) in FAMILIES.items():
        if b not in by or name in out:
            continue
        off = overlay(by[b])
        # wood and meadow: on its own side a layer stays as it always was (goal - off = S there), the difference of the
        # textures comes in only where the other side begins
        goal = seen
        if kind in ("bank", "rock"):
            tone, loc = (BANK_EARTH, BANK_LOCAL) if kind == "bank" else (ROCK_GREY, ROCK_LOCAL)
            goal = loc * seen + (1 - loc) * to_linear(np.array(tone) / 255.0)
        base = np.clip(goal - off, np.minimum(S, goal - FAR_MIN), np.maximum(S, goal + FAR_MAX))
        out[name] = np.clip(base, 0.0, 1.0)
    return out


def png(a):
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(np.clip(to_srgb(a) * 255 + 0.5, 0, 255).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def ground_colours_step(root, report=None):
    t0 = time.time()
    from PIL import Image
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    blk = next(o for o in read_rows(zi, f"{lv}/main/MissionGroup/level_objects/terrain/items.level.json")
               if o.get("class") == "TerrainBlock")
    data = zi.read(f"{lv}/theTerrain.ter")
    n = struct.unpack("<I", data[1:5])[0]
    lay = np.frombuffer(data, np.uint8, n * n, 5 + 2 * n * n).reshape(n, n)
    names = json.loads(zi.read(f"{lv}/theTerrain.terrain.json"))["materials"]
    side = n * float(blk.get("squareSize", TER_SQUARE))
    mf = f"{lv}/art/terrains/main.materials.json"
    mats = json.loads(zi.read(mf))
    tm = [m for m in mats.values() if isinstance(m, dict) and m.get("class") == "TerrainMaterial"]
    st = {"sizes_in_squares": 0, "maps": []}
    # 1. a map of the whole block: its size in squares
    for m in tm:
        for k in SIZES:
            if k in m and abs(float(m[k]) - side) < 1.0 and side != n:
                m[k] = n
                st["sizes_in_squares"] += 1
    files = {}
    # 2. a base map for every natural layer
    if f"{lv}/{SHARED}" in zi.NameToInfo:
        im = Image.open(io.BytesIO(zi.read(f"{lv}/{SHARED}"))).convert("RGB")
        S = to_linear(np.asarray(im, np.float64)[::-1] / 255.0)            # row 0 = south
        w = share_of_wood(lay, names, S.shape[0])
        maps = base_maps(S, w, tm)
        for name, a in maps.items():
            files[f"{lv}/art/terrains/t_base_{name}_b.png"] = png(a[::-1])
            st["maps"].append(name)
        for m in tm:
            b = family(m["internalName"])
            if b is None or FAMILIES[b][0] not in maps:
                continue
            m["baseColorBaseTex"] = f"/{lv}/art/terrains/t_base_{FAMILIES[b][0]}_b.png"
            for k in SIZES:
                if k in m:
                    m[k] = n
    files[mf] = json.dumps(mats, indent=1).encode("utf-8")
    for name, payload in files.items():
        p = zi.path(name)                      # a new file (os.replace): hard-linked copies stay as they were
        with open(p + ".tmp", "wb") as f:
            f.write(payload)
        os.replace(p + ".tmp", p)
    st["seconds"] = round(time.time() - t0, 1)
    print("ground_colours: %s" % json.dumps(st), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(st, open(report, "w"), indent=1)
    return st


if __name__ == "__main__":
    ground_colours_step(sys.argv[1])
