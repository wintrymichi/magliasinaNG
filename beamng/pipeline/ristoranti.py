"""The restaurants, grottos, osterias, bars and cafés of the Malcantone by hand (v3.4, 2026-12-20, michi: "e ristoranti
e bar", every amenity=restaurant/cafe/bar/pub/fast_food/ice_cream of OSM on the Swiss side that no other hand-made step
has built yet).

Up to here such a place was a swissBUILDINGS3D box with the generic facades, the sign, awning and terrace of
shopfronts.py (drawn by rule from its OSM tags) and street_life's tables. Here every place is one entry of
dati/ristoranti.json, set by hand from its photos (Mapillary / Panoramax, draft release foto-ristoranti) and the
orthophoto: the building's footprint (a rectangle on the level's own block, or the part of a village block the place
has), its height and roof, the plaster and shutter colours, the stone base or the dry stone walls of a grotto, the
ground floor of its kind (an osteria's portal and wooden windows under a painted sign band; a bar's or pizzeria's shop
windows under a light box and a striped awning with the name on its valance), a pergola, and its terrace.

The rules of the project apply: every business name is a parody (the "nome" of an entry), and wherever the game has a
thing the game's is used, never one drawn here: the terrace furniture is Italy's (tables, chairs, umbrellas, picnic
tables and benches of the grottos, planters), placed as TSStatic objects, and the plants beside the terraces are
Italy's bushes and cypress hedges as forest items (vanilla_plants.write_items). Only the buildings, their signs,
awnings and pergolas are drawn here (one shape with collision, one decor shape without).

The old pieces are cut: the level's building shapes (all their geometries) by triangle centroid inside each footprint
grown by CUT_GROW m and between the ground and the old roof; shopfronts' signs, awnings and terrace meshes within
FRONT_GROW m; street_life's and shopfronts' table/chair/umbrella objects within FRONT_GROW m.

A finishing step (after vanilla_plants: its plants would be read as hand-drawn leaves otherwise, and it draws none);
alone: python build_level.py --finish ristoranti. Not idempotent: it refuses a level that has its shapes already.
"""
import json, math, os, re, shutil, time, zipfile
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter
import bng
from area import here
import optimize_level
import da_renato as dr
import curio_bedigliora as cb
from config import LEVEL_NAME, ZONE

GROUP = "ristoranti"
DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
SPEC = os.environ.get("RISTORANTI_SPEC") or os.path.join(DATI, "ristoranti.json")
SERIF, SERIF_B, SANS_B = cb.SERIF, cb.SERIF_B, cb.SANS_B
INTER_B = dr.INTER_B
TERRACE_DZ = 0.8       # m: a table only where the ground is within this of the place's floor
SNAP_M = 1.5           # m: a block front snaps to the old walls within this distance of its given line
CUT_GROW = 0.6          # m round a footprint: the old walls and eaves inside go
FRONT_GROW = 6.0        # m round a footprint: shopfronts' signs, awnings, terrace meshes and the street life's tables go
FLOOR_H = 3.0           # m, a storey (the ground floor of a place a little higher: GROUND_H)
GROUND_H = 3.4
WIN_PITCH = 3.1         # m between the window axes of an upper floor
EDGE = 1.1              # m from a corner to the first window axis
OVER = {"gable": 0.7, "hip": 0.7, "flat": 0.0}
WALL_MATS = ("bld_plaster", "bld_plinth", "bld_stone", "bld_brick")
CUT_GROUPS = ("buildings", "buildings/relief", "buildings/details", "buildings/extras", "buildings/veri")
FRONT_GROUPS = ("props/shopfronts",)
LOOSE_GROUPS = ("props/street_life", "props/furniture")
LOOSE_KINDS = ("table", "chair", "umbrella", "ptable", "bench", "planter", "menu")
IT = "/levels/italy/art/shapes/buildings"
IM = "/levels/italy/art/shapes/misc"
ITT = "/levels/italy/art/shapes/trees/trees_italy/"
FRONT_Y = -math.pi / 2
# Italy's terrace furniture: (shape, footprint radius m, the model's front in its own frame, collision)
FURN = {
    "table": (f"{IT}/italy_clutter_round_mtable.DAE", 0.3, 0.0, True),
    "chair": (f"{IT}/italy_clutter_metal_chair.DAE", 0.31, FRONT_Y, True),
    "umbrella": (f"{IT}/italy_clutter_bar_umbrella.DAE", 0.76, 0.0, False),
    "ptable": (f"{IT}/italy_clutter_round_ptable.DAE", 0.36, 0.0, True),
    "pchair": (f"{IT}/italy_clutter_plastic_chair_a.DAE", 0.29, FRONT_Y, True),
    "picnic": (f"{IT}/italy_clutter_pwood_table.DAE", 1.0, 0.0, True),
    "bench": (f"{IT}/italy_clutter_pwood_bench.DAE", 0.8, FRONT_Y, True),
    "planter": (f"{IT}/italy_city_tree_pot_wplant.dae", 0.95, 0.0, True),
    "planter_round": (f"{IM}/italy_planter_round_1.dae", 0.29, 0.0, True),
    "planter_square": (f"{IM}/italy_planter_square_2.dae", 0.79, 0.0, True),
}
BUSH = (ITT + "generibush_small.dae", 1.41)
BUSH_L = (ITT + "fluffy_bush.dae", 2.41)
HEDGE = (ITT + "cypress_hedge_3m.dae", 3.0, 1.69)
CYPRESS = (ITT + "cypress_tree.dae", 7.18)
PALM = (ITT + "fanpalm_short.dae", 10.61)
WOOD = (96, 66, 44)
IRON = cb.IRON
GLASS_KINDS = ("bar", "caffe", "gelateria", "pizzeria", "asiatico", "pub", "fast_food")


def tint(rgb, mean=cb.PLASTER_MEAN):
    return cb.tint(rgb, mean)


# ------------------------------------------------------------------ the ground: terrain and the paved tops
class Ground:
    """Height of the ground under level (x, y): the terrain, or a paved top face (roads/surfaces) within 1.5 m over it."""

    def __init__(self, root, lv, centres):
        self.t = cb_ground(root, lv)
        tops = []
        for f in ("roads/surfaces",):
            p = os.path.join(root, lv, "main", "MissionGroup", *f.split("/"), "items.level.json")
            if not os.path.exists(p):
                continue
            for l in open(p):
                if not l.strip():
                    continue
                o = json.loads(l)
                sn = o.get("shapeName", "").lstrip("/")
                fp = os.path.join(root, sn)
                if o.get("class") != "TSStatic" or not sn.endswith(".dae") or not os.path.exists(fp):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), float)
                s = open(fp, encoding="utf-8").read()
                V, _, _, _, parts, _ = optimize_level.parse(s)
                V = V + pos
                for m, idx in parts:
                    T = V[idx[:, 0].reshape(-1, 3)]
                    c = T.mean(1)
                    near = np.zeros(len(T), bool)
                    for x, y in centres:
                        near |= np.hypot(c[:, 0] - x, c[:, 1] - y) < 60
                    if near.any():
                        T = T[near]
                        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                        up = n[:, 2] > 0.6 * np.linalg.norm(n, axis=1)
                        tops.append(T[up])
        self.tops = np.concatenate(tops) if tops else np.zeros((0, 3, 3))
        self.box = (np.c_[self.tops[:, :, 0].min(1), self.tops[:, :, 1].min(1), self.tops[:, :, 0].max(1),
                          self.tops[:, :, 1].max(1)] if len(self.tops) else np.zeros((0, 4)))

    def __call__(self, x, y):
        zt = self.t(x, y)
        if not len(self.tops):
            return zt
        k = np.flatnonzero((self.box[:, 0] <= x) & (self.box[:, 2] >= x) & (self.box[:, 1] <= y) & (self.box[:, 3] >= y))
        best = zt
        for i in k:
            a, b, c = self.tops[i]
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
            l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) < -1e-6:
                continue
            z = l1 * a[2] + l2 * b[2] + l3 * c[2]
            if zt - 0.5 < z < zt + 1.5:
                best = max(best, z)
        return float(best)


def cb_ground(root, lv):
    import breno
    return breno.Ground(root, lv)


# ------------------------------------------------------------------ one place
class Place:
    def __init__(self, e, ground):
        self.e = e
        self.id, self.kind, self.name = e["id"], e["tipo"], e["nome"]
        R = np.asarray(e["rect"], float)[:4]
        f = int(e.get("fronte", 0))
        a, b = R[f], R[(f + 1) % 4]
        c = R.mean(0)
        T = (b - a) / np.linalg.norm(b - a)
        N = np.array([-T[1], T[0]])
        if np.dot(c - a, N) > 0:                 # the building must lie on the -v side (v out of the front)
            a, b = b, a
            T = -T
        self.facade = e.get("modo") == "facciata"
        if self.facade:                          # the front 6 cm out of the block's wall
            a = a + np.array([-T[1], T[0]]) * 0.06
        self.F = cb.Frame(a, T)
        self.L = float(np.linalg.norm(b - a))
        u, v = self.F.uv(R)
        self.D = max(float(-v.min()), 0.3)
        g = ground
        self.zf = float(e["z_fronte"]) if "z_fronte" in e else g(*self.F.W(self.L / 2, 0.6, 0)[:2])
        corners = [g(*p) for p in R]
        self.zlow = min(corners + [self.zf])
        self.z0 = self.zlow - 0.6
        self.roof = e.get("tetto", "gable")
        self.pitch = math.radians(float(e.get("pendenza", 24)))
        span = self.D if e.get("colmo", "u") == "u" else self.L
        rise = (span / 2 + OVER[self.roof]) * math.tan(self.pitch) if self.roof != "flat" else 0.0
        if "gronda" in e:
            self.eave = self.zf + float(e["gronda"])
        elif "zmax" not in e:                    # a front in a block: only its ground floor is drawn
            self.eave = self.zf + GROUND_H + FLOOR_H
        else:
            self.eave = float(e["zmax"]) - rise
        self.floors = int(e.get("piani", max(1, round((self.eave - self.zf - GROUND_H) / FLOOR_H) + 1)))
        if "gronda" not in e and self.floors == 1:
            self.eave = max(self.eave, self.zf + GROUND_H)
        self.zfl = [self.zf] + [self.zf + GROUND_H + FLOOR_H * k for k in range(self.floors - 1)]
        self.eave = max(self.eave, self.zfl[-1] + 2.8)
        self.rng = np.random.default_rng(abs(hash(self.id)) % (2 ** 32))
        self.centre = self.F.W(self.L / 2, -self.D / 2, 0)[:2]

    def outline(self, grow=0.0):
        return shapely.Polygon([self.F.W(u, v, 0)[:2] for u, v in
                                ((-grow, grow), (self.L + grow, grow), (self.L + grow, -self.D - grow), (-grow, -self.D - grow))])

    def cut_top(self):
        return max(float(self.e.get("zmax", 0.0)), self.eave) + 5.0


# ------------------------------------------------------------------ the textures
def _band(text, sub, bg, fg, font_path, w=1024, h=144, border=True):
    im = Image.new("RGBA", (w, h), tuple(bg) + (255,))
    d = ImageDraw.Draw(im)
    if border:
        d.rectangle([5, 5, w - 6, h - 6], outline=tuple(fg), width=6)
    size = 86 if not sub else 72
    fnt = cb._font(font_path, size)
    while d.textlength(text, font=fnt) > w - 60 and size > 20:
        size -= 4
        fnt = cb._font(font_path, size)
    if sub:
        dr._ctext(d, (0, 4, w, int(h * 0.68)), text, fnt, tuple(fg))
        sf = cb._font(SERIF, 26)
        while d.textlength(sub, font=sf) > w - 40:
            sf = cb._font(SERIF, sf.size - 2)
        dr._ctext(d, (0, int(h * 0.64), w, h - 8), sub, sf, tuple(fg))
    else:
        dr._ctext(d, (0, 0, w, h), text, fnt, tuple(fg))
    return im


def _stripes(c1, c2, w=256, h=128, n=8):
    im = Image.new("RGBA", (w, h), tuple(c1) + (255,))
    d = ImageDraw.Draw(im)
    if c2 is not None:
        for k in range(0, n, 2):
            d.rectangle([k * w // n, 0, (k + 1) * w // n - 1, h], fill=tuple(c2))
    return im


def textures(places):
    rng = np.random.default_rng(2012)
    A = dr.Atlas(4096)
    _, Acb = None, None
    # the common cells: windows, shutters, doors (as curio_bedigliora draws them), shop windows, a menu
    im = Image.new("RGBA", (256, 400), (238, 236, 230, 255))
    d = ImageDraw.Draw(im)
    for x0 in (14, 132):
        for k in range(3):
            y0 = 16 + k * 124
            g = Image.linear_gradient("L").resize((104, 112)).point(lambda p: 40 + p // 5)
            im.paste(Image.merge("RGB", (g, g.point(lambda p: p + 4), g.point(lambda p: p + 10))), (x0, y0))
            d.line([(x0 + 8, y0 + 100), (x0 + 60, y0 + 10)], fill=(120, 130, 140), width=3)
    d.rectangle([0, 0, 255, 399], outline=(222, 220, 214), width=10)
    d.line([(128, 0), (128, 399)], fill=(226, 224, 218), width=12)
    A.put("window", im)
    im = Image.new("RGBA", (256, 400), (92, 64, 44, 255))
    for x0 in (16, 134):
        for k in range(2):
            y0 = 18 + k * 188
            g = Image.linear_gradient("L").resize((106, 172)).point(lambda p: 36 + p // 5)
            im.paste(Image.merge("RGB", (g, g.point(lambda p: p + 4), g.point(lambda p: p + 9))), (x0, y0))
    A.put("window_wood", im)
    im = Image.new("RGBA", (128, 400), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 127, 399], outline=(200, 200, 200), width=10)
    for y in range(16, 390, 14):
        d.rectangle([12, y, 115, y + 5], fill=(170, 170, 170))
    d.rectangle([10, 192, 117, 206], fill=(225, 225, 225))
    A.put("shutter", im)
    im = Image.new("RGBA", (256, 480), (74, 48, 30, 255))                 # an osteria's glazed wooden door
    d = ImageDraw.Draw(im)
    for k in range(4):
        for j in range(2):
            x0, y0 = 22 + j * 112, 20 + k * 84
            d.rectangle([x0, y0, x0 + 100, y0 + 74], fill=(156, 128, 90))
            d.rectangle([x0 + 6, y0 + 6, x0 + 94, y0 + 68], fill=(196, 160, 104))
    d.rectangle([22, 360, 234, 460], fill=(96, 62, 40))
    A.put("door_osteria", im)
    im = Image.new("RGBA", (256, 480), (88, 56, 34, 255))                  # a plain wooden door
    d = ImageDraw.Draw(im)
    for x in range(0, 256, 32):
        d.line([(x, 0), (x, 479)], fill=(70, 44, 26), width=3)
    d.rectangle([0, 0, 255, 479], outline=(60, 38, 22), width=10)
    d.rectangle([186, 230, 200, 260], fill=(40, 40, 40))
    A.put("door_wood", im)
    # a shop window of a bar: a lit room, a counter, chairs and the bottles on the shelves behind
    im = Image.new("RGBA", (512, 400), (62, 64, 66, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 501, 389], fill=(150, 124, 92))
    d.rectangle([10, 10, 501, 70], fill=(210, 196, 170))
    for x in range(30, 500, 90):
        d.ellipse([x, 34, x + 30, 50], fill=(255, 244, 210))
    for r in range(3):
        y = 110 + r * 46
        d.rectangle([10, y, 501, y + 4], fill=(90, 70, 50))
        for i in range(26):
            x = int(rng.integers(14, 490))
            d.rectangle([x, y - int(rng.integers(16, 34)), x + 6, y], fill=tuple(int(v) for v in rng.integers(40, 220, 3)))
    d.rectangle([10, 270, 501, 389], fill=(80, 56, 40))
    d.rectangle([10, 262, 501, 272], fill=(190, 186, 176))
    for x in (60, 190, 320, 450):
        d.ellipse([x - 22, 300, x + 22, 316], fill=(40, 40, 40))
        d.rectangle([x - 3, 316, x + 3, 380], fill=(40, 40, 40))
    g = Image.linear_gradient("L").resize((492, 380)).point(lambda p: p // 6)
    glare = Image.merge("RGBA", (g, g, g, g.point(lambda p: p * 3)))
    im.alpha_composite(glare, (10, 10))
    d.rectangle([0, 0, 511, 399], outline=(54, 56, 58), width=12)
    d.line([(256, 0), (256, 399)], fill=(54, 56, 58), width=8)
    A.put("vetrina", im)
    im = Image.new("RGBA", (256, 480), (54, 56, 58, 255))                  # its glass door
    d = ImageDraw.Draw(im)
    d.rectangle([16, 16, 239, 463], fill=(126, 108, 84))
    d.rectangle([16, 16, 239, 90], fill=(206, 192, 166))
    g = Image.linear_gradient("L").resize((224, 448)).point(lambda p: p // 6)
    im.alpha_composite(Image.merge("RGBA", (g, g, g, g.point(lambda p: p * 3))), (16, 16))
    d.rectangle([200, 220, 210, 300], fill=(200, 200, 200))
    A.put("door_glass", im)
    im = Image.new("RGBA", (220, 340), (60, 44, 30, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, 205, 325], fill=(28, 30, 28))
    dr._ctext(d, (14, 20, 206, 60), "MENU", cb._font(SERIF_B, 30), (240, 236, 220))
    for i, s in enumerate(["Polenta e brasato", "Risotto", "Luganighe", "Formaggi", "Torta di pane"]):
        dr._ctext(d, (14, 74 + 34 * i, 206, 104 + 34 * i), s, cb._font(SERIF, 17), (230, 226, 210))
    A.put("menu", im)
    stripes = {}
    for p in places:
        e = p.e
        if e.get("annesso"):
            continue
        ins = e.get("insegna", {})
        bg, fg = ins.get("sfondo", (240, 228, 200)), ins.get("testo", (128, 38, 32))
        font = {"serif": SERIF_B, "sans": SANS_B, "inter": INTER_B}.get(ins.get("font", "serif"), SERIF_B)
        A.put(f"sign_{p.id}", _band(p.name, e.get("sotto", ""), bg, fg, font, border=ins.get("bordo", True)))
        t = e.get("tenda")
        if t:
            key = (tuple(t[0]), tuple(t[1]) if t[1] else None)
            if key not in stripes:
                stripes[key] = f"awn_{len(stripes)}"
                A.put(stripes[key], _stripes(*key))
            p.awn_cell = stripes[key]
            vb = Image.new("RGBA", (768, 64), tuple(t[0]) + (255,))
            dv = ImageDraw.Draw(vb)
            fnt = cb._font(font, 40)
            while dv.textlength(p.name, font=fnt) > 720:
                fnt = cb._font(font, fnt.size - 2)
            dr._ctext(dv, (0, 0, 768, 64), p.name, fnt, tuple(t[2] if len(t) > 2 else (250, 250, 246)))
            A.put(f"val_{p.id}", vb)
    assert min(c[1] for c in A.cells.values()) >= 0, "atlas full"
    files = {"t_rst_atlas.png": A.im.convert("RGBA"), "t_rst_white.png": Image.new("RGB", (8, 8), (255, 255, 255))}
    n = 512
    gr = np.array([196, 191, 183], np.float32) + cb._noise(n, 32, 10, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.45
    gr[spk > 0.97] = [238, 236, 232]
    if ZONE:                    # the slab edges (kit of curio_bedigliora: t_cb_concrete); see materials()
        cr = np.random.default_rng(13)
        cc = np.array([178, 177, 172], np.float32) + cb._noise(512, 64, 9, 11)[..., None] + \
            cb._noise(512, 8, 4, 12)[..., None] + cr.normal(0, 3, (512, 512, 1))
        for k in range(0, 512, 128):
            cc[k:k + 2] *= 0.9
        files["t_rst_concrete.png"] = Image.fromarray(np.clip(cc, 0, 255).astype(np.uint8))
    files["t_rst_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    wd = np.array([150, 112, 80], np.float32) + cb._noise(n, 16, 14, 5)[..., None] * np.array([1, 1, 1])
    wd += (np.sin(np.arange(n) / 3.0)[None, :, None] * 6)
    files["t_rst_wood.png"] = Image.fromarray(np.clip(wd, 0, 255).astype(np.uint8))
    return files, A


def materials(rel):
    Lp = f"/levels/{LEVEL_NAME}/{rel}"
    # nobody defined mp_rst_concrete: the Malcantone gets it in perf_textures (MISSING), which the zones leave out
    more = [bng.material("mp_rst_concrete", color_map=f"{Lp}/t_rst_concrete.png", roughness=0.85, vert_color=True,
                         ground_type="ROCK")] if ZONE else []
    return more + [
        bng.material("mp_rst_granite", color_map=f"{Lp}/t_rst_granite.png", roughness=0.6, vert_color=True, ground_type="ROCK"),
        bng.material("mp_rst_white", color_map=f"{Lp}/t_rst_white.png", roughness=0.5, metallic=0.3, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_rst_wood", color_map=f"{Lp}/t_rst_wood.png", roughness=0.8, vert_color=True, ground_type="WOOD"),
        bng.material("mp_rst_atlas", color_map=f"{Lp}/t_rst_atlas.png", roughness=0.6, vert_color=True, ground_type="WOOD"),
        bng.material("mp_rst_cloth", color_map=f"{Lp}/t_rst_atlas.png", roughness=0.85, double_sided=True,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_rst_glass", color_map=f"{Lp}/t_rst_white.png", roughness=0.1, metallic=0.2, vert_color=True,
                     ground_type="METAL", extra={"emissive": [True, False, False, False]}),
    ]


# ------------------------------------------------------------------ the building
def building(p, m, d, A):
    """The walls, openings, signs, awning, pergola and roof of place p (frame meshes m: solid, d: decor). A place in
    a village block ("modo": "facciata") keeps the block's house: only its ground floor front, sign, awning and terrace
    are drawn, on the wall line given by its rect's front edge."""
    e, F, L, D = p.e, p.F, p.L, p.D
    b = cb.Bld(F, L, D, m, d, A)
    if p.facade:
        PW = cb.P(tuple(e.get("cornici", (240, 238, 230))))
        sh = tint(tuple(e["imposte"]), 210) if e.get("imposte") else None
        # a plaster skin 6 cm in front of the block's wall over the ground floor: the old openings are cut behind it
        m.wall("bld_plaster", np.array([0.0, 0.0]), np.array([L, 0.0]), p.z0, p.zf + GROUND_H - 0.1, (0, 1),
               cb.P(tuple(e.get("intonaco", (232, 226, 210)))), 5.0)
        for u in (0.0, L):
            m.wall("bld_plaster", np.array([u, -0.06]), np.array([u, 0.0]), p.z0, p.zf + GROUND_H - 0.1,
                   (-1 if u == 0 else 1, 0), cb.P(tuple(e.get("intonaco", (232, 226, 210)))), 5.0)
        m.face("bld_plaster", (0, -0.06, p.zf + GROUND_H - 0.1), (L, -0.06, p.zf + GROUND_H - 0.1),
               (L, 0.0, p.zf + GROUND_H - 0.1), (0, 0.0, p.zf + GROUND_H - 0.1), (0, 0, 1),
               cb.P(tuple(e.get("cornici", (240, 238, 230)))), 5.0)
        p.axes = np.linspace(EDGE, L - EDGE, max(1, int((L - 2 * EDGE) / WIN_PITCH) + 1))
        ground_floor(p, b, m, d, A, PW, sh)
        if e.get("pergola"):
            pergola(p, m, d, e["pergola"])
        p.top = p.zf + GROUND_H
        return
    PC = cb.P(tuple(e.get("intonaco", (232, 226, 210))))
    PW = cb.P(tuple(e.get("cornici", (240, 238, 230))))
    sh = tint(tuple(e["imposte"]), 210) if e.get("imposte") else None
    stone_all = e.get("pietra", False)
    base = e.get("zoccolo", 0.6 if not stone_all else 0.0)
    blind = set(e.get("ciechi", []))
    z0, zf = p.z0, p.zf
    # walls: rough stone (a grotto all of it), else plaster over a stone base
    for f in ("front", "east", "back", "west"):
        a, bb, out = b.faces[f]
        if stone_all:
            m.wall("bld_stone", np.array(a), np.array(bb), z0, p.eave, out, (255, 255, 255), 2.0)
        else:
            zb = (zf + base) if base else z0
            if base:
                m.wall("bld_stone", np.array(a), np.array(bb), z0, zb, out, (255, 255, 255), 2.0)
            m.wall("bld_plaster", np.array(a), np.array(bb), zb, p.eave, out, PC, 5.0)
    if not stone_all:
        for f in b.faces:
            if f in blind:
                continue
            for zl in p.zfl[1:]:
                b.band(f, zl - 0.12, zl + 0.02, 0.03, PW)
    # the roof
    over = OVER[p.roof]
    rc = tint(tuple(e.get("tetto_col", (172, 160, 150))), 255)
    rmat = {"coppi": "bld_roof_coppi", "tegole": "bld_roof_tegole", "piode": "bld_roof_piode",
            "metal": "bld_roof_metal"}.get(e.get("copertura", "coppi"), "bld_roof_coppi")
    if p.roof == "gable":
        gc = PC if not stone_all else (176, 170, 160)
        zr = b.gable_roof(p.eave + 0.05, p.pitch, over, ends=0.45, mat=rmat, col=rc, edge=WOOD,
                          soffit=tint(WOOD, 255), gable_col=gc, wall_top=p.eave)
    elif p.roof == "hip":
        zr = b.hip_roof(p.eave + 0.05, p.pitch, over, mat=rmat, col=rc, edge=WOOD, soffit=tint(WOOD, 255))
    else:
        b.flat_roof(p.eave, parapet=0.4, col=(150, 148, 144))
        zr = p.eave + 0.5
    p.top = zr
    # the upper floors: windows on every face (shutters where the place has them)
    for f in ("front", "east", "back", "west"):
        if f in blind:
            continue
        Lf = L if f in ("front", "back") else D
        n = max(1, int((Lf - 2 * EDGE) / WIN_PITCH) + 1)
        axes = np.linspace(EDGE, Lf - EDGE, n) if n > 1 else np.array([Lf / 2])
        p.axes = axes if f == "front" else getattr(p, "axes", axes)
        for zl in p.zfl[1:]:
            for s in axes:
                b.window(f, s, zl + 0.9, 1.4, w=0.95, shutters=sh, surround=PW if not stone_all else cb.G,
                         smat="bld_plaster" if not stone_all else "mp_cb_granite", cell="window" if sh is None else "window")
        if f != "front" and (f not in ("east", "west") or Lf > 4):
            for s in axes[::2]:
                b.window(f, s, zf + 1.0, 1.25, w=0.9, grille=True, cell="window_wood",
                         surround=PW if not stone_all else cb.G, smat="bld_plaster" if not stone_all else "mp_cb_granite")
    if e.get("annesso"):
        return
    ground_floor(p, b, m, d, A, PW, sh)
    if e.get("pergola"):
        pergola(p, m, d, e["pergola"])


def ground_floor(p, b, m, d, A, PW, sh):
    e, F, L = p.e, p.F, p.L
    zf = p.zf
    zt = zf + GROUND_H                                   # the top of the ground floor
    du = float(e.get("porta", L / 2))
    glass = p.kind in GLASS_KINDS
    if glass:
        # the shop front: glazing between the corners, the glass door at `porta`, a dark frame round it
        u0, u1 = 0.6, L - 0.6
        hgt = 2.45
        n = max(1, int(round((u1 - u0) / 2.6)))
        w = (u1 - u0) / n
        for i in range(n):
            uc = u0 + (i + 0.5) * w
            cell = "door_glass" if abs(uc - du) < w / 2 else "vetrina"
            ww = 1.2 if cell == "door_glass" else w - 0.12
            m.sign("mp_cb_atlas", uc, 0.04, zf + 0.12, ww, hgt, (0, 1), A, cell)
            if cell == "door_glass" and w > 1.6:
                for side in (-1, 1):
                    m.sign("mp_cb_atlas", uc + side * (0.6 + (w - 1.32) / 4), 0.04, zf + 0.5, (w - 1.32) / 2,
                           hgt - 0.38, (0, 1), A, "vetrina")
        m.box("mp_cb_white", u0 - 0.1, u1 + 0.1, 0.0, 0.07, zf + 0.12 + hgt, zf + 0.12 + hgt + 0.12, (60, 62, 64))
        # the light box over the shop windows
        sw = min(L - 1.2, max(3.0, len(p.name) * 0.42))
        sz = zf + 2.75
        m.box("mp_cb_white", du - sw / 2 - 0.05 if abs(du - L / 2) < L / 4 else L / 2 - sw / 2 - 0.05,
              (du + sw / 2 + 0.05) if abs(du - L / 2) < L / 4 else L / 2 + sw / 2 + 0.05, 0.0, 0.16, sz - 0.04,
              sz + 0.62, (54, 56, 58))
        cu = du if abs(du - L / 2) < L / 4 else L / 2
        d.sign("mp_cb_atlas", cu, 0.16, sz, sw, sw / 7.1, (0, 1), A, f"sign_{p.id}", off=0.005)
    else:
        # an osteria: the portal (a glazed wooden door in a granite frame) and wooden windows with grilles
        axes = [s for s in getattr(p, "axes", [L / 2]) if abs(s - du) > 1.3]
        for s in axes:
            b.window("front", s, zf + 0.95, 1.4, w=0.95, grille=not e.get("senza_grate", False), cell="window_wood",
                     surround=PW if not e.get("pietra") else cb.G,
                     smat="bld_plaster" if not e.get("pietra") else "mp_cb_granite")
        w = 1.3
        m.sign("mp_cb_atlas", du, 0.03, zf + 0.05, w, 2.3, (0, 1), A, "door_osteria")
        c, t, o = np.array([du, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        for s0, s1 in ((-w / 2 - 0.25, -w / 2), (w / 2, w / 2 + 0.25)):
            b.block(c, t, o, s0, s1, 0.0, 0.07, zf, zf + 2.55, cb.G)
        b.block(c, t, o, -w / 2 - 0.25, w / 2 + 0.25, 0.0, 0.08, zf + 2.35, zf + 2.6, cb.G)
        # the sign: painted on a band over the ground floor (or a board on a stone house)
        sw = min(L - 1.0, max(3.2, len(p.name) * 0.38))
        sz = min(zt - 0.75, zf + 2.75) if p.floors > 1 else zf + 2.7
        su = float(e.get("insegna_u", du if (L - sw) / 2 < du < L - (L - sw) / 2 else L / 2))
        su = min(max(su, sw / 2 + 0.3), L - sw / 2 - 0.3)
        if e.get("pietra"):
            m.box("mp_cb_white", su - sw / 2 - 0.05, su + sw / 2 + 0.05, 0.0, 0.05, sz - 0.04, sz + sw / 7.1 + 0.04, WOOD)
        d.sign("mp_cb_atlas", su, 0.05 if e.get("pietra") else 0.0, sz, sw, sw / 7.1, (0, 1), A, f"sign_{p.id}", off=0.02)
        # two lanterns at the portal and the menu case
        for dd in (-1.1, 1.1):
            lu = du + dd
            zl = zf + 2.75
            d.tube("mp_cb_white", [F.W(lu, 0.0, zl), F.W(lu, 0.3, zl)], 0.012, IRON, k=4)
            d.box("mp_cb_glass", lu - 0.09, lu + 0.09, 0.21, 0.39, zl - 0.34, zl - 0.05, (255, 226, 170))
            d.box("mp_cb_white", lu - 0.11, lu + 0.11, 0.19, 0.41, zl - 0.05, zl + 0.02, IRON)
        mu = du - 1.9 if du - 1.9 > 0.5 else du + 1.9
        m.box("mp_cb_white", mu - 0.27, mu + 0.27, 0.0, 0.08, zf + 1.15, zf + 2.0, WOOD)
        d.sign("mp_cb_atlas", mu, 0.0, zf + 1.18, 0.5, 0.78, (0, 1), A, "menu", off=0.082)
    # the awning over the front (bars, pizzerias; an osteria only where its photo shows one)
    t = e.get("tenda")
    if t:
        a0, a1 = float(e.get("tenda_da", 0.4)), float(e.get("tenda_a", L - 0.4))
        dep = float(e.get("tenda_prof", 1.8))
        zt0 = zf + (3.25 if glass else 2.95)
        zt1 = zt0 - 0.55
        uv = A.uv(p.awn_cell)
        nseg = max(1, int(round((a1 - a0) / 1.6)))
        for i in range(nseg):                        # one stripe cell of the atlas per 1.6 m (no tiling in an atlas)
            s0, s1 = a0 + (a1 - a0) * i / nseg, a0 + (a1 - a0) * (i + 1) / nseg
            Pq = [F.W(s0, 0.05, zt0), F.W(s1, 0.05, zt0), F.W(s1, dep, zt1), F.W(s0, dep, zt1)]
            n = np.cross(Pq[1] - Pq[0], Pq[3] - Pq[0])
            n = n if n[2] > 0 else -n
            d.quad("mp_cb_cloth", Pq, n, uv, (255, 255, 255))
        vu = A.uv(f"val_{p.id}")
        nv = F.vec(0, 1, 0)
        # the valance's text reads from the street: its u runs against the frame's (the first renders were mirrored)
        d.quad("mp_cb_cloth", [F.W(a1, dep, zt1 - 0.28), F.W(a0, dep, zt1 - 0.28), F.W(a0, dep, zt1), F.W(a1, dep, zt1)],
               nv, vu, (255, 255, 255))
        for uu in (a0, a1):
            d.tube("mp_cb_white", [F.W(uu, 0.05, zt0 - 0.05), F.W(uu, dep, zt1 - 0.02)], 0.015, (80, 80, 80), k=4)


def pergola(p, m, d, spec):
    """A wooden pergola in front (or on a side) of the house: posts, beams and slats (the vine is left to the
    imagination: no plant is drawn here)."""
    F = p.F
    side = spec.get("lato", "front")
    dep = float(spec.get("prof", 3.5))
    u0, u1 = float(spec.get("da", 0.3)), float(spec.get("a", p.L - 0.3))
    zg = p.zf
    h = float(spec.get("alto", 2.5))
    col = tint(tuple(spec.get("colore", WOOD)), 150)
    if side != "front":
        return
    posts = np.linspace(u0, u1, max(2, int((u1 - u0) / 3.0) + 1))
    for u in posts:
        m.box("mp_cb_wood", u - 0.07, u + 0.07, dep - 0.14, dep, zg - 0.3, zg + h, col)
    m.box("mp_cb_wood", u0 - 0.1, u1 + 0.1, dep - 0.16, dep + 0.02, zg + h, zg + h + 0.18, col)
    m.box("mp_cb_wood", u0 - 0.1, u1 + 0.1, 0.05, 0.2, zg + h + 0.05, zg + h + 0.2, col)
    for u in np.arange(u0, u1 + 0.01, 0.6):
        d.box("mp_cb_wood", u - 0.04, u + 0.04, 0.05, dep + 0.25, zg + h + 0.18, zg + h + 0.28, col)
    if spec.get("telo"):
        tc = tuple(spec["telo"])
        Pq = [F.W(u0, 0.1, zg + h + 0.3), F.W(u1, 0.1, zg + h + 0.3), F.W(u1, dep, zg + h + 0.3), F.W(u0, dep, zg + h + 0.3)]
        d.quad("mp_cb_white", Pq, np.array([0, 0, 1.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], tc)


# ------------------------------------------------------------------ the terrace: Italy's furniture and plants
def _lanes():
    return None


def terrace(p, ground, lanes, taken):
    """[(furniture key, x, y, z, yaw)] and [(forest model, x, y, z, yaw, scale)] of place p's terrace."""
    e = p.e.get("dehors")
    if not e:
        return [], []
    F = p.F
    style = e.get("stile", "bistro")
    n = int(e.get("tavoli", 3))
    v0, v1 = float(e.get("da_v", 1.2)), float(e.get("a_v", 4.0))
    u0, u1 = float(e.get("da_u", 0.8)), float(e.get("a_u", p.L - 0.8))
    if p.e.get("pergola"):
        v1 = min(v1, float(p.e["pergola"].get("prof", 3.5)) - 0.3)
    pitch = {"bistro": 2.3, "garden": 2.4, "grotto": 3.8}.get(style, 2.4)
    rows = max(1, int((v1 - v0) / pitch) + 1)
    cols = max(1, int((u1 - u0) / pitch) + 1)
    cand = [(u0 + (i + 0.5) * (u1 - u0) / cols, v0 + (j + 0.5) * (v1 - v0) / rows) for j in range(rows) for i in range(cols)]
    rng = p.rng
    out, plants = [], []
    for uu, vv in cand:
        if len([o for o in out if o[0] in ("table", "ptable", "picnic")]) >= n:
            break
        x, y = F.W(uu, vv, 0)[:2]
        if lanes is not None and lanes(x, y) < 1.2:
            continue
        if any(math.hypot(x - a, y - b) < r for a, b, r in taken):
            continue
        z = ground(x, y)
        if abs(z - p.zf) > TERRACE_DZ:                          # a wall, a bank or the water below the terrace
            continue
        yaw = math.atan2(F.T[1], F.T[0]) + (math.pi / 2 if style == "grotto" else rng.uniform(0, 0.4))
        if style == "grotto":
            out.append(("picnic", x, y, z, yaw))         # Italy's picnic table has its benches
            taken.append((x, y, 1.6))
        else:
            tk, ck = ("table", "chair") if style == "bistro" else ("ptable", "pchair")
            out.append((tk, x, y, z, yaw))
            for k in range(int(e.get("sedie", 2 if style == "bistro" else 3))):
                a = yaw + k * 2 * math.pi / int(e.get("sedie", 2 if style == "bistro" else 3)) + rng.uniform(-0.2, 0.2)
                cx, cy = x + 0.62 * math.cos(a), y + 0.62 * math.sin(a)
                out.append((ck, cx, cy, ground(cx, cy), a + math.pi))      # facing the table
            if e.get("ombrelloni", style == "bistro"):
                out.append(("umbrella", x, y, z, yaw))
            taken.append((x, y, 1.0))
    for k, pl in enumerate(e.get("vasi", [])):                    # planters at frame points (u, v)
        x, y = F.W(pl[0], pl[1], 0)[:2]
        out.append((pl[2] if len(pl) > 2 else "planter_round", x, y, ground(x, y), math.atan2(F.T[1], F.T[0])))
    for pl in e.get("piante", []):                                 # the game's bushes / hedges at frame points
        x, y = F.W(pl[0], pl[1], 0)[:2]
        kind = pl[2] if len(pl) > 2 else "bush"
        z = ground(x, y)
        if kind == "hedge":
            yaw = math.atan2(F.T[1], F.T[0])
            plants.append((HEDGE[0], x, y, z, yaw, float(pl[3]) if len(pl) > 3 else 0.8))
        elif kind == "cypress":
            plants.append((CYPRESS[0], x, y, z, rng.uniform(0, 6.28), float(pl[3]) if len(pl) > 3 else 1.0))
        elif kind == "palm":
            plants.append((PALM[0], x, y, z, rng.uniform(0, 6.28), float(pl[3]) if len(pl) > 3 else 0.5))
        else:
            mdl = BUSH_L[0] if kind == "bush_l" else BUSH[0]
            plants.append((mdl, x, y, z, rng.uniform(0, 6.28), float(pl[3]) if len(pl) > 3 else rng.uniform(0.8, 1.1)))
    return out, plants


def lane_distance(root, lv):
    """f(x, y) -> m from the nearest AI road's edge (its half width)."""
    from scipy.spatial import cKDTree
    P, W = [], []
    for l in open(os.path.join(root, lv, "main", "MissionGroup", "AIRoads", "items.level.json")):
        if not l.strip():
            continue
        o = json.loads(l)
        nodes = np.asarray(o.get("nodes", []), float)
        for a, b in zip(nodes[:-1], nodes[1:]):
            k = max(1, int(np.hypot(*(b[:2] - a[:2])) / 0.5))
            t = np.linspace(0, 1, k + 1)[:, None]
            P.append(a[:2] + (b[:2] - a[:2]) * t)
            W.append(np.repeat((a[3] + b[3]) / 4, k + 1))
    P, W = np.concatenate(P), np.concatenate(W)
    tr = cKDTree(P)

    def f(x, y):
        idx = tr.query_ball_point([x, y], 15.0)
        if not idx:
            return 99.0
        q = P[idx]
        return float((np.hypot(q[:, 0] - x, q[:, 1] - y) - W[idx]).min())
    return f


def _rename(mesh):
    out = dr.Mesh()
    for mat, L in mesh.parts.items():
        name = mat.replace("mp_cb_", "mp_rst_")
        D = out.parts.setdefault(name, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])
    return out


# ------------------------------------------------------------------ the step
def load_spec(path=SPEC):
    return [e for e in json.load(open(path, encoding="utf-8"))["luoghi"] if e.get("rect")]


def rewrite_dae(s, pos, cut):
    """The DAE text without the triangles cut(corners, material) takes, in every geometry (lod's far one too)."""
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid = gm.group(1)
        G = gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        if not pa:
            continue
        V = np.array(pa.group(1).split(), np.float64).reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            mat, body = b.group(1), b.group(3)
            stride = len(re.findall(r'<input ', body))
            idx = np.array(b.group(4).split(), np.int64).reshape(-1, 3, stride)
            kill = cut(V[idx[:, :, 0]], mat[:-4] if mat.endswith("-mat") else mat)
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (mat, len(keep), body, " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed


def _front_line(e):
    R = np.asarray(e["rect"], float)[:4]
    f = int(e.get("fronte", 0))
    a, b = R[f], R[(f + 1) % 4]
    T = (b - a) / np.linalg.norm(b - a)
    N = np.array([-T[1], T[0]])
    if np.dot(R.mean(0) - a, N) > 0:
        N = -N
    return a, b, T, N


def snap_fronts(zi, lv, spec):
    """A front in a block ("modo": "facciata") is drawn on the block's own wall: its rect moves along its normal to the
    area-weighted median of the old wall faces that face the same way within SNAP_M of its front edge. An "intonaco"
    of "auto" (or none on a block front) takes the median colour of those walls over the ground floor: a block front
    goes on in the colour of the house above it, a house built again keeps the colour the level gave it."""
    fac = [e for e in spec if e.get("modo") == "facciata" or e.get("intonaco", "auto") == "auto"]
    if not fac:
        return
    lines = [_front_line(e) for e in fac]
    acc = [[] for _ in fac]
    cen = np.array([(a + b) / 2 for a, b, _, _ in lines])
    f = f"{lv}/main/MissionGroup/buildings/items.level.json"
    for l in zi.read(f).decode("utf-8").splitlines():
        if not l.strip():
            continue
        o = json.loads(l)
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), float)
        if (np.hypot(cen[:, 0] - pos[0] - 192, cen[:, 1] - pos[1] - 192) > 480).all():
            continue
        V, _, _, C, parts, _ = optimize_level.parse(zi.read(sn).decode("utf-8"))
        V = V + pos
        for mat, idx in parts:
            if not mat.startswith("bld_") or "roof" in mat:
                continue
            Tr = V[idx[:, 0].reshape(-1, 3)]
            col = C[idx[:, 3].reshape(-1, 3)].mean(1) if C is not None and idx.shape[1] > 3 else None
            n = np.cross(Tr[:, 1] - Tr[:, 0], Tr[:, 2] - Tr[:, 0])
            area = np.linalg.norm(n, axis=1) / 2
            n2 = n[:, :2] / (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
            c = Tr.mean(1)
            for i, (a, b, T, N) in enumerate(lines):
                L = float(np.linalg.norm(b - a))
                d = c[:, :2] - a
                u, v = d @ T, d @ N
                k = (u > 0.5) & (u < L - 0.5) & (np.abs(v) < SNAP_M) & (n2 @ N > 0.9) & (area > 0.05)
                if k.any():
                    acc[i].append((v[k], area[k], c[k, 2], col[k] if col is not None and mat.startswith("bld_plaster")
                                   else None))
    for e, (a, b, T, N), A in zip(fac, lines, acc):
        if not A:
            continue
        v = np.concatenate([q[0] for q in A]); w = np.concatenate([q[1] for q in A])
        o = np.argsort(v); cw = np.cumsum(w[o])
        dv = float(v[o][np.searchsorted(cw, cw[-1] / 2)])
        if e.get("modo") == "facciata":
            e["rect"] = [[round(x + N[0] * dv, 2), round(y + N[1] * dv, 2)] for x, y in e["rect"]]
            e["snap"] = round(dv, 2)
        if e.get("intonaco", "auto") == "auto":
            cols = [(q[3], q[2], q[1]) for q in A if q[3] is not None]
            if cols:
                cc = np.concatenate([q[0] for q in cols]); zz = np.concatenate([q[1] for q in cols])
                zt = np.percentile(zz, 60)
                cc = cc[zz >= zt] if (zz >= zt).sum() > 3 else cc
                e["intonaco"] = [int(min(255, x * cb.PLASTER_MEAN)) for x in np.median(cc[:, :3], 0)]
    for e in fac:
        if e.get("intonaco", "auto") == "auto":
            e["intonaco"] = [232, 226, 210]


def ristoranti_step(root, report=None, only=None):
    import vanilla_plants
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    zi = bng.LevelFiles(root)
    if any(n.startswith(f"{lv}/{rel}/") for n in zi.namelist()):
        print("ristoranti: the level has the places already, nothing done", flush=True)
        return 0
    spec = load_spec()
    if only:
        spec = [e for e in spec if e["id"] in only]
    spec = [e for e in spec if here(*np.asarray(e["rect"], float)[:4].mean(0))]      # a Ticino zone: its own places
    snap_fronts(zi, lv, spec)
    print("ristoranti: %d block fronts snapped to their walls (median %.2f m)" % (
        sum("snap" in e for e in spec), float(np.median([abs(e["snap"]) for e in spec if "snap" in e] or [0]))), flush=True)
    cents = [np.asarray(e["rect"], float)[:4].mean(0) for e in spec]
    ground = Ground(root, lv, cents)
    full = []
    for e in spec:
        full.append(e)
        for k, a in enumerate(e.get("annessi", [])):     # annexes: more blocks of the same house, same colours
            sub = {kk: vv for kk, vv in e.items() if kk not in ("annessi", "dehors", "pergola", "tenda", "modo")}
            sub.update(a)
            sub["id"] = f"{e['id']}_{k + 1}"
            sub["annesso"] = True
            full.append(sub)
    spec = full
    places = [Place(e, ground) for e in spec]
    lanes = lane_distance(root, lv)
    npd = 0
    for p in places:                     # a pergola never reaches into a lane: it is left out there
        pg = p.e.get("pergola")
        if pg and not p.e.get("annesso"):
            dep = float(pg.get("prof", 3.5)) + 0.3
            u0, u1 = float(pg.get("da", 0.3)), float(pg.get("a", p.L - 0.3))
            if min(lanes(*p.F.W(u, dep, 0)[:2]) for u in np.linspace(u0, u1, 6)) < 0.5:
                p.e = dict(p.e)
                p.e.pop("pergola")
                npd += 1
    stats = {"places": len(places), "removed": {}, "loose_dropped": 0, "pergolas_dropped": npd}
    new_files, gone, drop = {}, set(), {}
    cuts = [(p, p.outline(CUT_GROW), p.z0 - 3.0, p.cut_top(), False) for p in places if not p.facade]
    # a place in a block: the old openings, sills and shutters of its ground floor go (the skin covers the rest). The
    # block's plaster stays: its walls are single triangles from the foot to the eaves, a cut by centroid opened holes
    # up to the first floor.
    cuts += [(p, shapely.Polygon([p.F.W(u, v, 0)[:2] for u, v in ((0, 0.6), (p.L, 0.6), (p.L, -0.4), (0, -0.4))]),
              p.z0 - 1.0, p.zf + GROUND_H - 0.2, True) for p in places if p.facade]
    fronts = [(p, p.outline(FRONT_GROW), p.z0 - 3.0, p.cut_top(), False) for p in places]

    def rule_of(lst):
        def rule(P, mat):
            c = P.mean(1)
            k = np.zeros(len(c), bool)
            wall = mat.startswith(WALL_MATS)
            for p, o, zlo, zhi, skin in lst:
                if skin and wall:
                    continue
                k |= shapely.contains_xy(o, c[:, 0], c[:, 1]) & (c[:, 2] > zlo) & (c[:, 2] < zhi)
            return k
        return rule
    groups = [(g, rule_of(cuts)) for g in CUT_GROUPS] + [(g, rule_of(fronts)) for g in FRONT_GROUPS]
    for f in zi.namelist():
        if not f.endswith("items.level.json"):
            continue
        grp = f.split("/MissionGroup/")[-1].rsplit("/items.level.json", 1)[0]
        hit = [r for g, r in groups if grp == g]
        loose = grp in LOOSE_GROUPS or grp in FRONT_GROUPS
        if not hit and not loose:
            continue
        lines = zi.read(f).decode("utf-8").splitlines()
        keep_lines, changed = [], False
        for l in lines:
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if loose and o.get("class") == "TSStatic" and not sn.startswith(lv) and \
                    any(k in sn.lower() for k in ("table", "chair", "umbrella", "bench", "planter")):
                if any(shapely.contains_xy(fo, pos[0], pos[1]) for _, fo, _, _, _ in fronts):
                    stats["loose_dropped"] += 1
                    changed = True
                    continue
            keep_lines.append(l)
            if not hit or o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            s = new_files[sn].decode("utf-8") if sn in new_files else zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 80).any() for c in cents):
                continue
            s2, nrem = rewrite_dae(s, pos, hit[0])
            if nrem:
                key = sn.rsplit("/", 1)[1]
                stats["removed"][key] = stats["removed"].get(key, 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    new_files.pop(sn, None)
                    keep_lines.pop()
                    changed = True
        if changed:
            new_files[f] = ("\n".join(keep_lines) + "\n").encode("utf-8")
    print("ristoranti: old pieces removed from %d shapes (%d triangles), %d loose terrace objects dropped, %d emptied"
          % (len(stats["removed"]), sum(stats["removed"].values()), stats["loose_dropped"], len(gone)), flush=True)
    files, A = textures(places)
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"ristoranti_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        pth = os.path.join(tmpd, fn)
        im.save(pth)
        new_files[f"{lv}/{rel}/{fn}"] = open(pth, "rb").read()
    items, furn, plants, taken = [], [], [], []
    for p in places:
        mm, dd = cb.FMesh(None), cb.FMesh(None)
        building(p, mm, dd, A)
        origin = np.array([p.centre[0], p.centre[1], round(p.zf)])
        for mesh, suffix, col in ((mm, "", True), (dd, "_decor", False)):
            if not mesh.parts:
                continue
            mesh = _rename(mesh)
            mb = mesh.builder(origin)
            stats[f"tri_{p.id}{suffix}"] = mb.triangle_count()
            pth = os.path.join(tmpd, f"r_{p.id}{suffix}.dae")
            mb.write_dae(pth, name=f"r_{p.id}{suffix}", origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/r_{p.id}{suffix}.dae"
            new_files[sp] = open(pth, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
        fu, pl = terrace(p, ground, lanes, taken)
        furn += fu
        plants += pl
    for key, x, y, z, yaw in furn:
        shape, _, front, col = FURN[key]
        o = bng.tsstatic(shape, (x, y, z), rot=bng.rot_local_x_to(yaw - front), collision=col)
        o["__parent"] = GROUP
        items.append(o)
    stats["furniture"] = len(furn)
    pth = os.path.join(tmpd, "m.json")
    bng.write_materials(pth, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(pth, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    grp = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in grp}:
        grp.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in grp) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    if plants:
        stats["plants"] = vanilla_plants.write_items(os.path.join(root, lv), plants)
    tri = sum(v for k, v in stats.items() if k.startswith("tri_"))
    print("ristoranti: %d places, %d triangles, %d furniture objects, %d plants, written in %.0f s"
          % (len(places), tri, len(furn), len(plants), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1, default=float)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(ristoranti_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
