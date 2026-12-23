"""Every other house dressed like the hand-made ones (v3.5, 2026-12-21, michi: "Hai modellato diversi edifici a mano
adesso. In base a quelli, il resto devi farlo proceduralmente ... Non inventarti negozi però ... per i colori dove
possibile usa foto aperte"; "alla fine tutto il ticino dovrà avere delle case con la stessa qualità").

Up to v3.4 a house of the level was its swissBUILDINGS3D walls and roofs with the generic facades of facades.py (v2.2):
every opening a flat quad of the openings atlas 3 cm in front of the wall (a window with its painted shutters, a
roller blind, a door, a garage door, the railing of a balcony drawn on a quad), facade_relief's boxes over the parts
that stand out, and a plaster tone per house. The houses dressed by hand since 2026-12-17 (Pura, Agno, Caslano,
Magliaso: dati/pura_cantonale.json, negozi_c.json, negozi_caslano.json, scuole_paladina_agno.json, 37 houses from the
open street photos) are built with pura_cantonale's engine instead: real frames and sills, shutter leaves with their
louvres, roller blinds part way down, doors with their stone frame and step, garage doors, balcony slabs with railings
of bars, glass or plaster, downpipes, painted corner stones; each house in its own colours.

This step dresses all the rest with that engine, on the built level, without inventing anything the level does not
have: the layout stays the one facades.py drew (where the openings are, which are doors, garages, balconies: it was
fitted to the walls, the floors, the ground and the party walls), and each generic piece is replaced by the engine's
piece of the same kind, size and place:
- win_<colour>[_closed|_granite] -> a window with shutter leaves (open, half or closed), a granite frame where the
  module had one; roller_*/modern_* -> a window with a roller blind part way down; french_*/bal_* -> the tall window
  of a balcony; door_* -> a door (wood, glass or metal) with its frame and step; garage_* -> a garage door;
  railing_* (the three drawn sides of a balcony) + the slab facades.py built in plaster -> the engine's balcony (slab,
  handrail, posts and the railing: bars, glass or a plastered parapet);
- shop / shop_light: kept only where OpenStreetMap has a shop, bar, restaurant, bank, post office... within SHOP_NEAR m
  (osm_pois): facades.py also drew them from the building register's use, and those shops are invented (michi: no
  invented shops); without a place they become windows, the ground floor ones French windows and a door;
- barns, small windows, vents, ribbons, church windows stay as they were.
The style of each house (a hash of its place, the same every build) is drawn from the hand-made houses (palette()):
their plaster tones, shutter and blind colours, plinth colours, the share of open / half / closed shutters, the
blinds' heights, the railings, by the age the federal register gives the house (GWR period: old up to 1945, mid
1946-80, late 1981-2000, new from 2001). Where an open photo measured the house's own colours (dati/case_auto_colori.json,
Mapillary / Panoramax, case_auto_colori.py) they win. A few things only the hand-made houses had are added by the same
rules: downpipes at the corners of the street facade, painted corner stones on some old houses.

The walls stay in the building shapes (collision, far level): only their plaster colour changes (the vertex colours,
the ground darkening kept), and the replaced quads and their relief (facade_relief), the balcony slabs and rails go.
The new pieces are written per TILE m tile in MissionGroup/buildings/case_auto, drawn up to DRAW m (the far level of
the building shapes keeps its painted openings), no collision (like the relief).

Houses dressed by hand (their walls left the building shapes in their own steps), edifici_veri's houses and the
landmarks are not touched. A finishing step after the hand-made steps (build_level.FINISH, before vanilla_plants);
alone:
    python build_level.py --finish case_auto
Not idempotent: it refuses a level that has its group already.
"""
import colorsys, functools, gzip, hashlib, json, math, os, re, shutil, tempfile, time, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import optimize_level
import area
import lamps as pl
import facade_relief as fr
import pura_cantonale as pc
import da_renato as dr
import tilepool
from config import LEVEL_NAME, PROJECT, ZONE, wgs_to_local

GROUP = "case_auto"
D = "art/shapes/buildings/case_auto"
PREFIX = "auto"
TILE = 128.0  # m: small, the game picks a detail level by the distance to the tile's middle (512 m tiles
              # put a house at the tile edge 360 m from it: never the near level)
NEAR = 140.0             # m: the whole pieces up to here, then the far level without the metal
BLOCK_AREA, BLOCK_CHROMA = 350.0, 0.45   # m2 of plan, (max - min) / max of a tone (outside the Malcantone: is_block)
DRAW = 400.0             # m: the pieces are not drawn further off (the far level of the walls has its painted openings)
SHOP_NEAR = 25.0         # m from a place of OSM to a house that may keep its shop windows
DATI = os.path.join(PROJECT, "dati")
HAND_SPECS = ("pura_cantonale.json", "negozi_c.json", "negozi_caslano.json", "scuole_paladina_agno.json")
AGES = os.path.join(DATI, "case_mano_eta.json")     # the age of every hand-made house (python case_auto.py eta)
COLORS = os.path.join(DATI, "case_auto_colori.json")
WALL_MATS = ("bld_plaster", "bld_stone")
OPEN_MATS = ("bld_openings", "bld_openings_lit")
LIFT = 0.02              # m: the new pieces' plane stands this far in front of the wall
OFFSET = fr.OFFSET       # m: the generic quads stand this far in front of the wall
WELD = 0.01              # m: wall corners closer than this are one (a house is a connected ring of walls)
SLAB = 0.16              # m: facades.BAL_SLAB
KEEP_MODULES = ("barn", "barn_door", "church", "small", "small_grille", "vent", "ribbon", "ribbon_dark")
SHOP_KINDS = {"shop", "amenity", "tourism", "office", "craft"}
NO_SHOP = {"school", "kindergarten", "townhall", "police", "library", "public_bookcase", "parking", "toilets",
           "place_of_worship", "bench", "fountain", "waste_basket", "recycling", "shelter", "car_wash", "fuel",
           "doctors", "dentist", "clinic", "hospital", "nursing_home", "community_centre", "fire_station"}


def _u(key, salt):
    return int.from_bytes(hashlib.md5(f"{salt}:{key}".encode()).digest()[:4], "little") / 2 ** 32


def _pick(seq, key, salt):
    return seq[int(_u(key, salt) * len(seq)) % len(seq)]


def _rgb(c):
    return tuple(int(v) for v in pc.col(c))


# ------------------------------------------------------------------ what the hand-made houses look like
def period(gbaup):
    if gbaup is None:
        return None
    if gbaup <= 8012:
        return "old"
    if gbaup <= 8015:
        return "mid"
    if gbaup <= 8019:
        return "late"
    return "new"


TIES = ("new", "old", "mid", "late")    # a house with as many entries of one period as of another: the first of these. The
# order the released Malcantone has (v3.5: 135 of 136 such houses); max(set(...)) took them in the order of Python's
# string hash, which another PYTHONHASHSEED changes: the zones (seed 0) had another one


def main_period(pers):
    """The period most of a house's register entries have (None: no entry with a date)."""
    return max((p for p in TIES if p in pers), key=pers.count, default=None)


def is_block(poly):
    """A city block of a Ticino zone (more than BLOCK_AREA on plan). Never a house of the Malcantone level: a zone
    builds those too, and they keep the colours they have there."""
    return bool(ZONE) and poly.area > BLOCK_AREA and not area.malcantone().intersects(shapely.box(*poly.bounds))


class Gwr:
    def __init__(self):
        p = os.path.join(DATI, "gwr_area.json.gz")
        self.B = json.load(gzip.open(p))["buildings"] if os.path.exists(p) else []
        self.P = np.array([[b["x"], b["y"]] for b in self.B]) if self.B else np.zeros((0, 2))
        self.tree = cKDTree(self.P) if len(self.P) else None

    def inside(self, poly, centre, r):
        if self.tree is None:
            return []
        out = []
        for k in self.tree.query_ball_point(centre, r):
            if poly.contains(shapely.Point(*self.P[k])):
                out.append(self.B[k])
        return out


def _shutter_class(c):
    """green, brown, wood, grey, white, red or blue of a shutter / blind colour."""
    r, g, b = [v / 255 for v in c]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s < 0.12 or max(r, g, b) - min(r, g, b) < 0.06:
        return "white" if l > 0.75 else "grey"
    h *= 360
    if 70 <= h < 170:
        return "green"
    if 170 <= h < 260:
        return "blue"
    if h >= 330 or h < 12:
        return "red"
    return "wood" if l > 0.36 else "brown"


def palette(record=None):
    """What the hand-made houses look like, by age (None: all of them): tones, shutter colours by class, blind colours,
    plinth colours, the shares of shutter states, the blinds' heights, the railings, downpipes and corner stones. record: a dict
    that takes the age of every hand-made house."""
    houses = []
    for f in HAND_SPECS:
        p = os.path.join(DATI, f)
        if os.path.exists(p):
            houses += json.load(open(p))["houses"]
    # a Ticino zone's register does not hold the hand-made houses: their ages were written down (without them every
    # zone house drew from one pool, a 1700 house and a 2015 one alike)
    ages = json.load(open(AGES)) if ZONE and os.path.exists(AGES) else None
    gwr = Gwr()
    P = {}

    def add(per, key, v):
        for k in (per, None):
            P.setdefault(k, {}).setdefault(key, []).append(v)
    for h in houses:
        r = shapely.Polygon(h["region"])
        c = r.centroid
        reg = gwr.inside(r, (c.x, c.y), 60.0)
        pers = [period(b.get("gbaup")) for b in reg if b.get("gbaup")]
        per = main_period(pers) if ages is None else ages.get(h["id"])
        if record is not None:
            record[h["id"]] = per
        add(per, "tone", tuple(_rgb(h.get("tone", "white"))))
        pl_ = h.get("plinth", {})
        if pl_.get("col"):
            add(per, "plinth", tuple(_rgb(pl_["col"])))
        items = [it for fa in h.get("facades", []) for it in fa.get("items", [])]
        a = h.get("auto") or {}
        if a.get("sh") is not None:
            items.append({"t": "win", "kind": "roll" if a.get("style") == "roll" else "shutter", "sh": a["sh"]})
        npipe = 0
        for it in items:
            t = it["t"]
            if t == "win":
                kind = it.get("kind", "shutter")
                if it.get("sh") is not None:
                    c_ = tuple(_rgb(it["sh"]))
                    if kind == "roll":
                        add(per, "blind", c_)
                    elif kind == "shutter":
                        add(per, "sh_" + _shutter_class(c_), c_)
                if kind == "shutter" and it.get("state"):
                    add(per, "state", it["state"])
                if kind == "roll":
                    add(per, "down", float(it.get("down", 0.3)))
                if it.get("frame") is not None:
                    add(per, "frame", tuple(_rgb(it["frame"])))
            elif t == "balcony":
                add(per, "rail", it.get("rail", "bars"))
                if it.get("rail_col") is not None:
                    add(per, "rail_col", tuple(_rgb(it["rail_col"])))
            elif t == "door":
                add(per, "door", (it.get("kind", "wood"), tuple(_rgb(it.get("col", "wood")))))
            elif t == "garage":
                add(per, "garage", tuple(_rgb(it.get("col", "white"))))
            elif t == "pipe":
                npipe += 1
            elif t == "quoins":
                add(per, "quoins_house", h["id"])
        add(per, "pipes", npipe)
        add(per, "house", h["id"])
    return P


DEFAULTS = {   # what the hand-made houses never showed (no house of the 2000s with blinds of its own): the look of the
    # new houses of the area (white or light grey plaster, anthracite frames, grey blinds)
    "new": {"tone": [(236, 234, 228), (226, 224, 218), (214, 212, 206), (232, 226, 212), (204, 202, 198)],
            "blind": [(150, 152, 154), (110, 112, 114), (200, 196, 186)], "frame": [(60, 60, 60), (84, 86, 86)],
            "rail": ["glass", "glass", "bars", "solid"], "rail_col": [(60, 60, 60), (84, 86, 86)]},
    None: {"blind": [(214, 212, 204), (176, 178, 176), (120, 84, 58)], "down": [0.2, 0.35, 0.5, 0.0, 0.8],
           "state": ["open", "open", "closed", "half"], "rail": ["bars", "bars", "solid", "glass"],
           "rail_col": [(84, 86, 86), (40, 40, 40), (104, 70, 44)], "garage": [(124, 88, 58), (110, 112, 112),
                                                                                (170, 172, 170)],
           "frame": [(232, 230, 224)], "plinth": [(150, 146, 140)], "tone": [(236, 228, 202)]},
}
SH_GENERIC = {"verde": "green", "verde_scuro": "green", "marrone": "brown", "legno": "wood", "grigio": "grey",
              "bianco": "white", "bordeaux": "red", "azzurro": "blue"}
SH_FALLBACK = {"green": [(70, 104, 72), (56, 94, 62)], "brown": [(104, 72, 48), (92, 64, 46)],
               "wood": [(120, 92, 66), (120, 84, 58)], "grey": [(176, 178, 176), (150, 150, 146)],
               "white": [(238, 232, 222)], "red": [(150, 50, 40), (176, 52, 48)], "blue": [(84, 110, 130)]}


def _pick_tone(tones, per, key):
    """A tone from the hand-made houses' pool, with the coloured ones (ochre, pink, orange, yellow) weighted up: the
    hand-made sample is mostly new-built white houses, and drawn evenly it turned whole old cores white-grey (first
    Pura run, 2026-12-21). `tones` is a list of (tone, weight)."""
    if not tones:
        return (230, 226, 216)
    w = []
    for t, wt in tones:
        sat = (max(t) - min(t)) / max(max(t), 1)
        w.append(wt * (1.0 + (COLOUR_BOOST.get(per, 1.0) - 1.0) * min(sat / 0.25, 1.0)))
    w = np.cumsum(w)
    i = int(np.searchsorted(w, _u(key, "tone") * w[-1], side="right").clip(0, len(tones) - 1))
    return tuple(tones[i][0])


# how much more often a coloured tone is drawn than a white one, per GWR period. michi 2026-12-21 ("più colori
# diversi e vari, come a Pura"): Pura's hand-made row is about half coloured; the first weights (1.0-1.8) left most
# streets white.
COLOUR_BOOST = {"old": 2.4, "mid": 2.2, None: 2.0, "late": 1.8, "new": 1.3}


def tone_pool(P, per):
    """Every hand-made tone, those of the house's own period weighted 3 to 1: one period alone held a single tone
    ("late", "new": 1 house each), and every house of that age came out the same colour."""
    own = list((P.get(per, {}) or {}).get("tone", [])) if per is not None else []
    if per == "new":
        own += DEFAULTS["new"]["tone"]
    every = list((P.get(None, {}) or {}).get("tone", [])) or DEFAULTS[None]["tone"]
    return [(t, 3.0) for t in own] + [(t, 1.0) for t in every]


def vary(tone, key):
    """The house's own shade of its tone: lighter or darker by up to 5 %, the colour a little stronger or weaker
    (saturation x 0.8-1.25) and the hue turned a few degrees, so two houses with the same tone never look alike."""
    r, g, b = (c / 255.0 for c in tone)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + (_u(key, "hue") - 0.5) * 0.03) % 1.0
    s = min(1.0, s * (0.8 + 0.45 * _u(key, "sat")))
    l = min(0.97, l * (0.95 + 0.10 * _u(key, "tone_j")))
    return tuple(int(round(min(255, max(0, c * 255)))) for c in colorsys.hls_to_rgb(h, l, s))


class Style:
    """One house's colours and choices, drawn from the hand-made houses of its age."""

    def __init__(self, P, per, key, photo=None, block=False):
        """block: a city block of a Ticino zone (BLOCK_AREA): none of the few strong tones, which are village houses."""
        self.key = key
        self.per = per
        tones = tone_pool(P, per)
        if block:
            tones = [(t, w) for t, w in tones if max(t) - min(t) <= BLOCK_CHROMA * max(t)] or tones

        def pool(name):
            for k in ((per,) if per != "new" else ("new",)) + (None,):
                v = (P.get(k, {}) or {}).get(name) or (DEFAULTS.get(k, {}) or {}).get(name)
                if v:
                    return v
            return DEFAULTS[None].get(name, [])
        self.pool = pool
        self.tone = tuple(photo["tone"]) if photo and photo.get("tone") else _pick_tone(tones, per, key)
        self.tone = vary(self.tone, key)
        self.plinth = _pick(pool("plinth"), key, "plinth")
        self.blind = tuple(photo["blind"]) if photo and photo.get("blind") else _pick(pool("blind"), key, "blind")
        self.frame = _pick(pool("frame"), key, "frame")
        self.rail = _pick(pool("rail"), key, "rail")
        self.rail_col = _pick(pool("rail_col"), key, "rail_col")
        self.garage = _pick(pool("garage"), key, "garage")
        doors = pool("door") or [("wood", (104, 70, 44))]
        self.door = _pick(doors, key, "door")
        self.states = pool("state")
        self.downs = pool("down")
        self.photo_sh = tuple(photo["shutter"]) if photo and photo.get("shutter") else None
        self.quoins = per == "old" and _u(key, "quoins") < 0.18
        self.pipes = _u(key, "pipes") < 0.75

    def shutter(self, cls):
        if self.photo_sh is not None:
            return self.photo_sh
        cls = SH_GENERIC.get(cls, "brown")
        pool = self.pool("sh_" + cls) or SH_FALLBACK[cls]
        return _pick(pool, self.key, "sh_" + cls)

    def state(self, i, closed):
        if closed:
            return "closed"
        s = [x for x in self.states if x != "closed"] or ["open"]
        return s[int(_u(f"{self.key}:{i}", "state") * len(s)) % len(s)]

    def down(self, i, down):
        if down:
            return 1.0
        return float(self.downs[int(_u(f"{self.key}:{i}", "down") * len(self.downs)) % len(self.downs)])


# ------------------------------------------------------------------ the generic pieces
def classify(name):
    """(kind, details) of a module of the openings atlas (facades.py / bld_textures.py)."""
    if name in KEEP_MODULES:
        return "keep", {}
    if name.startswith("railing_"):
        return "rail", {"rail": name[8:]}
    if name.startswith("shop"):
        return "shop", {}
    if name.startswith("garage_"):
        return "garage", {"col": name[7:]}
    if name.startswith("door_"):
        k = name[5:]
        return "door", {"kind": "glass" if k == "modern" else ("wood" if "wood" in k or "boards" in k or k == "brown"
                                                               else "metal" if k == "grey" else "wood"),
                        "granite": "granite" in k, "col": k}
    if name.startswith("bal_roller_"):
        return "tall", {"roll": name[11:]}
    if name.startswith("bal_") or name.startswith("french_"):
        return "tall", {"sh": name.split("_", 1)[1]}
    if name.startswith("roller_"):
        return "win", {"roll": name[7:].replace("_down", ""), "down": name.endswith("_down")}
    if name.startswith("modern_"):
        k = name[7:]
        return ("tall" if k == "tall" else "win"), {"roll": "modern", "down": k == "blind_down", "modern": True,
                                                    "open": k == "open"}
    if name.startswith("win_"):
        k = name[4:]
        granite = "granite" in k
        closed = "closed" in k
        sh = k.replace("_granite", "").replace("_closed", "").replace("_boards", "")
        return "win", {"sh": sh, "granite": granite, "closed": closed, "boards": "boards" in k}
    return "keep", {}


_GLASS = {}


@functools.lru_cache(None)
def _atlas():
    """The modules of the openings atlas and facade_relief.module_specs from one drawing of them, without the blur of
    its noise: here only sizes and places count, not the pixels."""
    got, was = [], (fr.bt.modules, fr.bt.gaussian_filter)

    def modules(rng):
        got.append(was[0](rng))
        return got[0]
    fr.bt.modules, fr.bt.gaussian_filter = modules, lambda a, *_, **__: a
    try:
        specs = fr.module_specs()
    finally:
        fr.bt.modules, fr.bt.gaussian_filter = was
    return got[0], specs


def glass_frac(name):
    """(x0, x1, z0, z1) of the opening itself (glass, door leaf) in a module, as fractions of its width and height:
    between the jambs of its surround, from its sill to its lintel (facade_relief.module_specs)."""
    if not _GLASS:
        mods, specs = _atlas()
        for n, cv in mods.items():
            w, h = cv.w, cv.h
            parts = specs.get(n, (w, h, []))[2]
            bands = sorted([p for p in parts if p[0] == "band" and p[4] - p[2] > 0.5 * h], key=lambda p: p[1])
            lint = [p for p in parts if p[0] == "band" and p[4] - p[2] <= 0.5 * h]
            sill = [p for p in parts if p[0] == "sill"]
            leaves = sorted([p for p in parts if p[0] == "leaf"], key=lambda p: p[1])
            x0, x1 = 0.04 * w, 0.96 * w
            if len(bands) >= 2:
                x0, x1 = bands[0][3], bands[-1][1]
            elif len(leaves) >= 2:
                x0, x1 = leaves[0][3], leaves[-1][1]
            z0 = max([p[4] for p in sill], default=0.0)
            z1 = min([p[2] for p in lint], default=h - 0.04 * h)
            if leaves and not lint:
                z1 = max(p[4] for p in leaves)
            _GLASS[n] = (x0 / w, x1 / w, z0 / h, z1 / h)
    return _GLASS.get(name, (0.05, 0.95, 0.04, 0.96))


def opening_quads(W, T, ix, R, names):
    """The quads (4, 3) of one opening material, with their module name, their triangle numbers and uvs."""
    tri = W[ix[:, 0]].reshape(-1, 3, 3)
    uv = T[ix[:, 2 if ix.shape[1] > 2 else 1]].reshape(-1, 3, 2)
    q6 = tri[:len(tri) // 2 * 2].reshape(-1, 6, 3)
    at, first = [], []                              # the pairs of triangles with four corners, and these corners
    for k, key in enumerate(np.round(q6 * 1000).astype(np.int64).tolist()):
        seen = {}
        for i, p in enumerate(key):
            seen.setdefault(tuple(p), i)
        if len(seen) == 4:
            at.append(k)
            first.append(list(seen.values()))
    if not at:
        return []
    at = np.array(at)
    first = np.array(first)
    q = q6[at[:, None], first]
    w = uv[:len(q6) * 2].reshape(-1, 6, 2)[at[:, None], first]
    uc = (w - np.floor(w.mean(1))[:, None]).mean(1)[:, None]
    hit = ((R[None, :, :2] - 1e-4 <= uc) & (uc <= R[None, :, 2:] + 1e-4)).all(-1)
    return [(names[j], q[i], (int(at[i]) * 2, int(at[i]) * 2 + 1)) for i, j in enumerate(hit.argmax(1)) if hit[i, j]]


def components(tris):
    """House number of every wall triangle: the walls of a house are a ring of triangles that share corners."""
    n = len(tris)
    if n == 0:
        return np.zeros(0, int)
    P = tris.reshape(-1, 3)
    key = np.round(P / WELD).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    first = {}
    for i, v in enumerate(inv):
        t = i // 3
        if v in first:
            a, b = find(first[v]), find(t)
            if a != b:
                parent[a] = b
        else:
            first[v] = t
    lab = np.array([find(i) for i in range(n)])
    _, lab = np.unique(lab, return_inverse=True)
    return lab


class Places:
    """The places of OSM that have a shop front (a shop, bar, restaurant, bank, post office, hotel ...)."""

    def __init__(self):
        p = os.path.join(DATI, "osm_pois.json.gz")
        pts = []
        if os.path.exists(p):
            for e in json.load(gzip.open(p)).get("elements", []):
                t = e.get("tags", {})
                c = e.get("center") or ({"lat": e["lat"], "lon": e["lon"]} if "lat" in e else None)
                if c is None or not (SHOP_KINDS & set(t)):
                    continue
                if t.get("amenity") in NO_SHOP or t.get("tourism") in ("information", "viewpoint", "picnic_site"):
                    continue
                pts.append(wgs_to_local(c["lat"], c["lon"]))
        self.P = np.array(pts, float).reshape(-1, 2)
        self.tree = cKDTree(self.P) if len(self.P) else None

    def near(self, poly):
        if self.tree is None:
            return False
        c = poly.centroid
        for k in self.tree.query_ball_point((c.x, c.y), SHOP_NEAR + 60.0):
            if poly.distance(shapely.Point(*self.P[k])) <= SHOP_NEAR:
                return True
        return False


def skip_regions():
    """Plan polygons of houses this step leaves alone (edifici_veri's houses, the places of luoghi.py, the stations of
    stazioni_ticino.py)."""
    import luoghi
    import stazioni_ticino
    out = luoghi.areas() + stazioni_ticino.areas()
    p = os.path.join(DATI, "edifici_veri.json")
    if os.path.exists(p):
        for s in json.load(open(p)).get("sites", []):
            for k in ("region", "poly", "footprint"):
                if s.get(k):
                    out.append(shapely.Polygon(s[k]).buffer(1.0))
                    break
            else:
                if s.get("center") or s.get("c"):
                    out.append(shapely.Point(*(s.get("center") or s.get("c"))[:2]).buffer(s.get("r", 12.0)))
    return shapely.unary_union(out) if out else None


# ------------------------------------------------------------------ the engine on the level
def _dot(a, b):
    return a[:, 0] * b[:, 0] + a[:, 1] * b[:, 1] + a[:, 2] * b[:, 2]


class Quads(pc.Mesh):
    """pura_cantonale's mesh for millions of faces: quads and boxes are only noted down (parts: material -> notes) and
    become arrays all at once (pack); expand() gives the triangles that da_renato.Mesh.quad would have made of them, in
    the same order and to the same bit."""
    tri = None                                      # quads and boxes only

    def quad(self, mat, P, n, uv, col):
        self.parts.setdefault(mat, []).append((P, n, math.sqrt(n.dot(n)), uv, col))

    def box3(self, mat, o, ex, ey, ez, c, uvs=None, skip=()):
        o, ex, ey, ez = (np.asarray(v, float) for v in (o, ex, ey, ez))
        self.parts.setdefault(mat, []).append((o, ex, ey, ez, c, (uvs or {}).get("+y"), skip,
                                               math.sqrt(ex.dot(ex)), math.sqrt(ey.dot(ey)), math.sqrt(ez.dot(ez))))

    def pack(self):
        """{material: (corners (k, 4, 3), unit normals (k, 3), which of the two triangles are turned round (k, 2),
        uvs (k, 4, 2), colours (k, 3))}; a material without a face keeps its place in the order."""
        return {mat: self._pack(notes) for mat, notes in self.parts.items()}

    @staticmethod
    def _pack(notes):
        at, Q, N, L, U, C = [], [], [], [], [], []      # at: 6 places per note, one per face of a box
        k = [i for i, r in enumerate(notes) if len(r) == 5]
        if k:
            P, n, ln, uv, c = zip(*(notes[i] for i in k))
            at.append(np.array(k) * 6)
            Q.append(np.array(P, float)); N.append(np.array(n, float)); L.append(np.array(ln))
            U.append(np.array(uv, float)); C.append(np.array(c, float))
        k = [i for i, r in enumerate(notes) if len(r) != 5]
        if k:
            o, ex, ey, ez, c, front, skip, lx, ly, lz = zip(*(notes[i] for i in k))
            o, ex, ey, ez, c = (np.array(v, float) for v in (o, ex, ey, ez, c))
            lx, ly, lz = np.array(lx), np.array(ly), np.array(lz)
            k = np.array(k) * 6
            for f, (name, P, n, ln, a, b) in enumerate((       # the faces of pura_cantonale.Mesh.box3
                    ("+y", (o + ey, o + ey + ex, o + ey + ex + ez, o + ey + ez), ey, ly, lx, lz),
                    ("-y", (o + ex, o, o + ez, o + ex + ez), -ey, ly, lx, lz),
                    ("+x", (o + ex + ey, o + ex, o + ex + ez, o + ex + ey + ez), ex, lx, ly, lz),
                    ("-x", (o, o + ey, o + ey + ez, o + ez), -ex, lx, ly, lz),
                    ("+z", (o + ez, o + ez + ex, o + ez + ex + ey, o + ez + ey), ez, lz, lx, ly),
                    ("-z", (o + ey, o + ey + ex, o + ex, o), -ez, lz, lx, ly))):
                on = np.array([name not in s for s in skip])
                z = np.zeros(len(a))
                uv = np.stack([z, z, a, z, a, b, z, b], 1).reshape(-1, 4, 2)
                if name == "+y":
                    for i, u in enumerate(front):
                        if u:
                            uv[i] = u
                at.append(k[on] + f)
                Q.append(np.stack(P, 1)[on]); N.append(n[on]); L.append(ln[on]); U.append(uv[on]); C.append(c[on])
        if not at:
            return (np.zeros((0, 4, 3)), np.zeros((0, 3)), np.zeros((0, 2), bool), np.zeros((0, 4, 2)),
                    np.zeros((0, 3)))
        order = np.argsort(np.concatenate(at))
        Q, N, L, U, C = (np.concatenate(v)[order] for v in (Q, N, L, U, C))
        turned = np.zeros((len(Q), 2), bool)
        for t in (0, 1):
            nn = np.cross(Q[:, t + 1] - Q[:, 0], Q[:, t + 2] - Q[:, 0])
            d = _dot(nn, N)
            turned[:, t] = d < 0
            for i in np.flatnonzero((np.abs(d) <= 1e-9 * _dot(np.abs(nn), np.abs(N))) & nn.any(1)):   # a sliver: as
                turned[i, t] = np.dot(nn[i], N[i]) < 0                        # quad() decided, to the last bit
        return Q, N / L[:, None], turned, U, C


_CORNERS = np.array([[[0, 1, 2], [0, 2, 1]], [[0, 2, 3], [0, 3, 2]]])           # triangle, turned round or not


def expand(packs):
    """The mesh builder of a tile from the packs of its shapes: {material: [pack]}."""
    mb = bng.MeshBuilder()
    for mat, ps in packs.items():
        Q, N, turned, U, C = (np.concatenate(v) for v in zip(*ps))
        ix = _CORNERS[np.arange(2), turned.astype(int)].reshape(-1, 6)          # (k, 6) corners of the two triangles
        r = np.arange(len(Q))[:, None]
        mb.add(mat, Q[r, ix].reshape(-1, 3), uvs=U[r, ix].reshape(-1, 2), normals=np.repeat(N, 6, 0),
               colors=np.repeat(np.c_[C, np.full(len(C), 255.0)] / 255.0, 6, 0))
    return mb


class Dresser(pc.House):
    """pura_cantonale's House writing into the meshes of a tile, one house's style after the other."""

    def __init__(self, A, ground):
        super().__init__({"tone": "white"}, A, ground)

    def use(self, style, m, d):
        self.st = style
        self.tone = style.tone
        self.m, self.d = m, d

    # balconies with a cut-out railing of bars (the engine's bars are boxes, 8 triangles each, too many for a map)
    def i_balcony(self, F, it):
        if it.get("rail") != "bartex":
            return super().i_balcony(F, it)
        u0, u1, z, dd = it["u0"], it["u1"], it["z"], it.get("d", 1.2)
        th = it.get("th", SLAB)
        c = pc.col(it.get("col")) or self.tone
        self.d.box3("mp_pura_plaster", F.P(u0, z - th, 0), F.ex(u1 - u0), F.ey(dd), [0, 0, th], dr.tint(c, pc.PLASTER_MEAN),
                    skip=("-y",))
        rh = it.get("rh", 1.0)
        rc = pc.col(it.get("rail_col", "dkgrey"))
        sides = [(F.P(u0, z, dd - 0.03), F.ex(u1 - u0)), (F.P(u0 + 0.03, z, 0.05), F.ey(dd - 0.08)),
                 (F.P(u1 - 0.03, z, 0.05), F.ey(dd - 0.08))]
        for o, e in sides:
            L = float(np.linalg.norm(e))
            if L < 0.2:
                continue
            et = e / L
            nn = np.array([-et[1], et[0], 0.0])
            self.d.box3("mp_pura_metal", o - nn * 0.025 + [0, 0, rh - 0.05], e, nn * 0.05, [0, 0, 0.05], rc, skip=("-z",))
            self.d.box3("mp_pura_metal", o - nn * 0.015 + [0, 0, 0.06], e, nn * 0.03, [0, 0, 0.03], rc,
                        skip=("-z", "+z"))
            for k in range(int(L / 1.4) + 2):
                p = o + et * min(L - 0.02, k * L / max(1, int(L / 1.4) + 1))
                self.d.box3("mp_pura_metal", p - et * 0.02 - nn * 0.02, et * 0.04, nn * 0.04, [0, 0, rh - 0.05], rc,
                            skip=("-z", "+z"))
            q = [o + [0, 0, 0.09], o + e + [0, 0, 0.09], o + e + [0, 0, rh - 0.05], o + [0, 0, rh - 0.05]]
            k = max(1.0, round(L / 1.0))
            cc = tuple(int(v) for v in rc)
            self.d.wq("mp_pura_rails", q, nn, [(0, 0), (k, 0), (k, 1), (0, 1)], cc)
            self.d.wq("mp_pura_rails", [q[1], q[0], q[3], q[2]], -nn, [(k, 0), (0, 0), (0, 1), (k, 1)], cc)

    def i_win(self, F, it):
        """The engine's window; a window lit at night (bld_openings_lit) gets its glass in the lit material."""
        lit = it.pop("lit", False)
        n0 = len(self.d.parts.get("mp_pura_atlas", ()))
        super().i_win(F, it)
        if lit:
            self.d.parts.setdefault("mp_pura_lit", []).append(self.d.parts["mp_pura_atlas"].pop(n0))


def _bars(w=128, h=128):
    """A repeating railing of round bars (one cell = 1 m wide), white on nothing: the vertex colour paints it."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    n = 8
    for i in range(n):
        x = (i + 0.5) * w / n
        d.rectangle([x - 2, 0, x + 2, h - 1], fill=(255, 255, 255, 255))
    return im


def textures():
    """The engine's atlas (pura_cantonale.textures with no signs) and a tiling railing texture."""
    files, A = pc.textures({"houses": []})
    from PIL import Image
    files["t_pura_bars.png"] = _bars()
    # the lit windows: the glass of the window cells glows warm at night (the curtains lighter), the rest dark
    a = np.asarray(A.im.convert("RGB"), np.float32)
    e = np.zeros_like(a)
    for k in [f"window{i}" for i in range(4)] + ["window_plain"]:
        u0, v0, u1, v1 = A.cells[k]
        S = A.S
        x0, x1, y0, y1 = int(u0 * S), int(u1 * S), int((1 - v1) * S), int((1 - v0) * S)
        cell = a[y0:y1, x0:x1]
        lum = cell.mean(-1, keepdims=True)
        glow = np.clip((lum - 20) / 140, 0.25, 1.0) * np.array([255, 196, 128], np.float32)
        frame = (cell.min(-1, keepdims=True) > 200)          # the white frame bars stay dark
        e[y0:y1, x0:x1] = np.where(frame, 0, glow)
    files["t_pura_lit.png"] = Image.fromarray(e.astype(np.uint8))
    return files, A


def materials(rel):
    mats = pc.materials(rel, PREFIX)
    L = f"/levels/{LEVEL_NAME}/{rel}"
    mats.append(bng.material(f"mp_{PREFIX}_rails", color_map=f"{L}/t_{PREFIX}_bars.png", roughness=0.5, alpha_test=90,
                             vert_color=True, double_sided=False, ground_type="METAL"))
    lit = bng.material(f"mp_{PREFIX}_lit", color_map=f"{L}/t_{PREFIX}_atlas.png", roughness=0.55, vert_color=True,
                       ground_type="METAL")
    lit["Stages"][0].update(emissiveMap=f"{L}/t_{PREFIX}_lit.png", emissiveFactor=[1, 1, 1], instanceEmissive=True)
    mats.append(lit)
    # cut-outs need an opacityMap (BeamNG 1.5 materials ignore the alpha of the colour map, v3.3 palms)
    for m in mats:
        if m.get("alphaTest"):
            st = m["Stages"][0]
            st["opacityMap"] = st["baseColorMap"].replace(".png", "_o.data.png")
    return mats


def _opacity(im):
    from PIL import Image
    a = np.asarray(im.convert("RGBA"))[..., 3]
    return Image.fromarray(np.repeat(a[..., None], 3, -1).astype(np.uint8))


# ------------------------------------------------------------------ the step
def _wall_sign(wtree, wall_tris, wn, c, n):
    """facade_relief.wall_sign with the walls' unit normals wn at hand."""
    ks = np.array(wtree.query_ball_point(c, 1.5), int)
    ks = ks[np.abs(wn[ks] @ n) >= 0.95]
    if not len(ks):
        return 0
    d = (c - wall_tris[ks, 0]) @ n
    d = d[np.abs(d).argmin()]
    return 0 if abs(d) >= 0.12 or abs(d) < 0.005 else 1 if d > 0 else -1


def _set_array(G, aid, A, fmt):
    m = re.search(r'(<float_array id="%s" count=")(\d+)(">)([^<]*)(</float_array>)' % re.escape(aid), G)
    txt = ((fmt + " ") * A.size)[:-1] % tuple(A.ravel().tolist())
    return G[:m.start()] + m.group(1) + str(A.size) + m.group(3) + txt + m.group(5) + G[m.end():]


def case_auto_step(root, report=None, only=None):
    """only: a function (x, y) -> bool of the house centres to dress (previews of one village)."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/buildings/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:
        print("case_auto: the level has the houses already, nothing done", flush=True)
        return 0
    P = palette()
    gwr = Gwr()
    places = Places()
    skip = skip_regions()
    photos = json.load(open(COLORS)) if os.path.exists(COLORS) else {}
    ptree = None
    if photos.get("houses"):
        PP = np.array([h["c"] for h in photos["houses"]], float)
        ptree = cKDTree(PP)
    rects = fr.bt.pack(_atlas()[0])        # facade_relief.atlas_rects
    AW, AH = fr.bt.ATLAS
    names = list(rects)
    R = np.array([[rects[k][0] / AW, 1 - (rects[k][1] + rects[k][3]) / AH, (rects[k][0] + rects[k][2]) / AW,
                   1 - rects[k][1] / AH] for k in names])
    files, A = textures()
    ground = pc.Ground(root, lv)
    H = Dresser(A, ground)
    _plaster_mean(zi, lv)                         # read once, for all the workers
    glass_frac("")
    rep = {"shapes": 0, "houses": 0, "houses_skipped": 0, "replaced": {}, "kept": {}, "shops_kept": 0,
           "shops_removed": 0, "balconies": 0, "pipes": 0, "quoins": 0, "photo_colours": 0, "by_age": {}}
    new_files = {}

    def dress(item):
        """The houses of one building shape: (its counts, {tile: Quads.pack}, the replaced quads, its new text or None);
        None for a shape without dressed walls."""
        sn, o = item
        tiles = {}                                    # (tx, ty) -> Quads (decor)
        removed_quads = []                            # (centre, t, n, half w, half h) of every replaced quad
        rep = {"houses": 0, "houses_skipped": 0, "replaced": {}, "kept": {}, "shops_kept": 0, "shops_removed": 0,
               "balconies": 0, "pipes": 0, "quoins": 0, "photo_colours": 0, "by_age": {}}

        def tile_mesh(p):
            k = (int(math.floor(p[0] / TILE)), int(math.floor(p[1] / TILE)))
            if k not in tiles:
                tiles[k] = Quads()
            return tiles[k]

        def result(data=None):
            return rep, {k: m.pack() for k, m in tiles.items()}, removed_quads, data
        pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
        text = zi.read(sn).decode("utf-8")
        V, N, T, C, parts, _ = fr.parse_near(text)
        if C is None:
            return None
        W = V + pos
        pm = {}
        for m, ix in parts:
            pm.setdefault(m, []).append(ix)
        pm = {m: np.concatenate(v) for m, v in pm.items()}
        wm = [m for m in WALL_MATS if m in pm]
        if not wm or not any(m in pm for m in OPEN_MATS):
            return None
        wall_ix = np.concatenate([pm[m] for m in wm])
        wall_tris = W[wall_ix[:, 0]].reshape(-1, 3, 3)
        lab = components(wall_tris)
        wtree = cKDTree(wall_tris.mean(1))
        wn = np.cross(wall_tris[:, 1] - wall_tris[:, 0], wall_tris[:, 2] - wall_tris[:, 0])      # their unit normals
        wl = np.linalg.norm(wn, axis=1)
        wn /= np.maximum(wl, 1e-12)[:, None]
        wn[wl < 1e-9] = 0
        wz0, wz1 = wall_tris[:, :, 2].min(1), wall_tris[:, :, 2].max(1)
        nh = lab.max() + 1
        polys, style = {}, {}
        for h in range(nh):
            pts = wall_tris[lab == h].reshape(-1, 3)[:, :2]
            if len(pts) < 3:
                continue
            hull = shapely.MultiPoint(pts).convex_hull
            if hull.area < 6.0:
                continue
            polys[h] = hull
        # the house of every quad: the wall triangle nearest its middle
        quads = {m: opening_quads(W, T, pm[m], R, names) for m in OPEN_MATS if m in pm}
        kill = {m: set() for m in quads}          # triangle numbers of each opening material that go
        house_of = {}
        for m, lst in quads.items():
            if not lst:
                continue
            dist, k = wtree.query(np.array([q.mean(0) for _, q, _ in lst]))
            house_of.update({(m, lst[i][2]): lab[k[i]] for i in np.flatnonzero(dist <= 3.0)})

        def style_of(h):
            if h in style:
                return style[h]
            poly = polys.get(h)
            if poly is None:
                style[h] = None
                return None
            cen = poly.centroid
            if (only is not None and not only(cen.x, cen.y)) or (skip is not None and skip.intersects(poly)):
                style[h] = None
                rep["houses_skipped"] += 1
                return None
            reg = gwr.inside(poly.buffer(1.0), (cen.x, cen.y), 80.0)
            pers = [period(b.get("gbaup")) for b in reg if b.get("gbaup")]
            per = main_period(pers)
            key = f"{round(cen.x, 1)}:{round(cen.y, 1)}"
            photo = None
            if ptree is not None:
                d_, k_ = ptree.query((cen.x, cen.y))
                if d_ < 4.0:
                    ph = photos["houses"][k_]
                    if poly.buffer(1.0).contains(shapely.Point(*ph["c"])):
                        photo = ph
                        rep["photo_colours"] += 1
            s = Style(P, per, key, photo, block=is_block(poly))
            s.poly = poly
            s.shops = places.near(poly)
            s.n_open = 0
            style[h] = s
            rep["houses"] += 1
            rep["by_age"][str(per)] = rep["by_age"].get(str(per), 0) + 1
            return s

        # pass 1: balconies (the drawn railings and the plaster slab under them)
        rails = []
        for m, lst in quads.items():
            for name, q, tk in lst:
                kind, info = classify(name)
                if kind != "rail":
                    continue
                h = house_of.get((m, tk))
                if h is None or style_of(h) is None:
                    continue
                rails.append((h, m, tk, q, info))
        slab_kill = set()
        if rails:
            pla = pm.get("bld_plaster")
            pla_tris = W[pla[:, 0]].reshape(-1, 3, 3) if pla is not None else np.zeros((0, 3, 3))
            pla_c = pla_tris.mean(1) if len(pla_tris) else np.zeros((0, 3))
            ptree_ = cKDTree(pla_c) if len(pla_c) else None
            used = set()
            RC = np.array([q.mean(0) for _, _, _, q, _ in rails])
            rtree = cKDTree(RC)
            for i, (h, m, tk, q, info) in enumerate(rails):
                if i in used:
                    continue
                # the rails of one balcony: chained within 1.7 m at the same height
                grp, todo = [i], [i]
                used.add(i)
                while todo:
                    j = todo.pop()
                    for k in rtree.query_ball_point(RC[j], 1.7):
                        if k not in used and abs(rails[k][3][:, 2].min() - rails[j][3][:, 2].min()) < 0.1 and rails[k][0] == h:
                            used.add(k)
                            grp.append(k)
                            todo.append(k)
                Q = np.concatenate([rails[k][3] for k in grp])
                zf = float(Q[:, 2].min())
                # the wall: a wall triangle facing along a rail's normal, 0.3-2.5 m behind the middle
                cen = Q.mean(0)
                best = None
                ball = np.array(wtree.query_ball_point(cen, 3.5), int)
                ball = ball[(wz0[ball] < zf) & (zf < wz1[ball] + 0.5)]
                for k in grp:
                    qq = rails[k][3]
                    nrm = np.cross(qq[1] - qq[0], qq[2] - qq[0])
                    nrm[2] = 0
                    if np.linalg.norm(nrm) < 1e-6:
                        continue
                    nrm /= np.linalg.norm(nrm)
                    for kk in ball[np.abs(wn[ball] @ nrm) >= 0.97]:
                        t = wall_tris[kk]
                        for sgn in (1, -1):
                            n_ = nrm * sgn
                            dd = float(np.dot(Q - t[0], n_).max())
                            back = float(np.dot(Q - t[0], n_).min())
                            if 0.3 < dd < 2.6 and -0.05 < back:
                                if best is None or dd < best[1]:
                                    best = (n_, dd, t[0])
                if best is None:
                    continue
                n_, depth, p0 = best
                t_ = np.array([-n_[1], n_[0], 0.0])
                us = (Q - p0) @ t_
                u0, u1 = float(us.min()), float(us.max())
                if u1 - u0 < 0.6:
                    continue
                a = p0[:2] + t_[:2] * u0
                b = p0[:2] + t_[:2] * u1
                F = pc.Facade(a, b, zf, n_[:2])
                s = style_of(h)
                info = rails[i][4]
                rail = {"glass": "glass", "dark": "bartex", "green": "bartex", "light": "bartex"}.get(info["rail"], "bartex")
                if s.rail == "solid" and rail == "bartex" and s.per in ("mid", "late"):
                    rail = "solid"
                rc = s.rail_col if info["rail"] != "green" else (62, 96, 62)
                if info["rail"] == "light":
                    rc = (214, 212, 204)
                H.use(s, tile_mesh(cen), tile_mesh(cen))
                H.i_balcony(F, {"u0": 0.0, "u1": u1 - u0, "z": 0.0, "d": depth + 0.03, "th": SLAB, "rail": rail,
                                "rail_col": rc, "rh": 1.0, "col": s.tone})
                rep["balconies"] += 1
                for k in grp:
                    kill[rails[k][1]].update(rails[k][2])
                # the slab facades.py built: plaster triangles inside the balcony's box
                if ptree_ is not None:
                    kk = np.array(ptree_.query_ball_point(cen, max(4.0, (u1 - u0) / 2 + 2.0)), int)
                    tt = pla_tris[kk]
                    dn, du, tz = (tt - p0) @ n_, (tt - p0) @ t_, tt[:, :, 2]
                    slab_kill.update(kk[(dn.min(1) > 0.005) & (dn.max(1) < depth + 0.1) & (du.min(1) > u0 - 0.1)
                                        & (du.max(1) < u1 + 0.1) & (tz.min(1) > zf - SLAB - 0.05)
                                        & (tz.max(1) < zf + 0.05)].tolist())
        # pass 2: every other opening
        for m, lst in quads.items():
            for name, q, tk in lst:
                kind, info = classify(name)
                if kind in ("keep", "rail"):
                    rep["kept"][kind] = rep["kept"].get(kind, 0) + (kind == "keep")
                    continue
                h = house_of.get((m, tk))
                if h is None:
                    continue
                s = style_of(h)
                if s is None:
                    continue
                if kind == "shop":
                    if s.shops:
                        rep["shops_kept"] += 1
                        continue
                    rep["shops_removed"] += 1
                c = q.mean(0)
                nrm = np.cross(q[1] - q[0], q[2] - q[0])
                nrm[2] = 0
                if np.linalg.norm(nrm) < 1e-6:
                    continue
                nrm /= np.linalg.norm(nrm)
                sg = _wall_sign(wtree, wall_tris, wn, c, nrm)
                if sg == 0:
                    continue
                n_ = nrm * sg
                t_ = np.array([-n_[1], n_[0], 0.0])
                us = (q - c) @ t_
                zs = q[:, 2]
                w, hgt = float(us.max() - us.min()), float(zs.max() - zs.min())
                if w < 0.3 or hgt < 0.3:
                    continue
                base = c - n_ * (OFFSET - LIFT)   # over the plinth band (facades.PLINTH_OFF 1.5 cm)
                a = base[:2] + t_[:2] * us.min()
                b = base[:2] + t_[:2] * us.max()
                z0 = float(zs.min())
                F = pc.Facade(a, b, z0, n_[:2])
                i = s.n_open
                s.n_open += 1
                H.use(s, tile_mesh(c), tile_mesh(c))
                lit = m == "bld_openings_lit"
                if kind == "shop":                       # an invented shop: a French window and its door
                    k = max(1, int(round(w / 1.6)))
                    for j in range(k):
                        uc = w * (j + 0.5) / k
                        if j == k // 2:
                            H.i_door(F, {"u": uc, "w": min(1.1, w / k - 0.3), "h": min(2.2, hgt - 0.1), "kind": "glass",
                                         "col": s.frame, "frame": "granite", "step": False})
                        else:
                            H.i_win(F, {"u": uc, "z": 0.25, "w": min(1.2, w / k - 0.4), "h": min(2.0, hgt - 0.4),
                                        "kind": "roll", "down": s.down(i + j, False), "sh": s.blind, "frame": s.frame})
                elif kind == "garage":
                    gcol = {"brown": (124, 88, 58), "wood": (120, 84, 58), "grey": (110, 112, 112),
                            "white": (214, 212, 204)}.get(info["col"], s.garage)
                    H.i_garage(F, {"u": w / 2, "w": w, "h": hgt, "col": gcol})
                elif kind == "door":
                    kd = info["kind"]
                    dc = s.door[1] if kd == "wood" else ((200, 200, 196) if kd == "glass" else (120, 122, 122))
                    gx0, gx1, gz0, gz1 = glass_frac(name)
                    H.i_door(F, {"u": w * (gx0 + gx1) / 2, "w": w * (gx1 - gx0), "h": hgt * gz1, "kind": kd, "col": dc,
                                 "frame": "granite" if info.get("granite") or s.per == "old" else s.frame,
                                 "step": True})
                elif kind in ("win", "tall"):
                    gx0, gx1, gz0, gz1 = glass_frac(name)
                    it = {"u": w * (gx0 + gx1) / 2, "z": hgt * gz0, "w": w * (gx1 - gx0), "h": hgt * (gz1 - gz0)}
                    if "sh" in info:
                        it.update(sh=s.shutter(info["sh"]), state=s.state(i, info.get("closed")))
                        if info.get("granite"):
                            it.update(frame="granite", sill_col="granite")
                        elif s.per == "old":
                            it.update(frame=s.tone, sill_col="granite")
                    else:
                        it.update(kind="roll", sh=s.blind, down=s.down(i, info.get("down")),
                                  frame=s.frame if info.get("modern") or s.per in ("late", "new") else "frame",
                                  sill=True)
                    if lit:
                        it["lit"] = True
                    H.i_win(F, it)
                    if kind == "tall" and z0 - ground(*(base[:2] + n_[:2] * 1.5)) > 2.0:
                        # a French window over the ground with no balcony drawn: a little railing across it
                        H.d.box3("mp_pura_metal", F.P(w / 2 - it["w"] / 2 - 0.05, 0.95, 0.04), F.ex(it["w"] + 0.1),
                                 F.ey(0.04), [0, 0, 0.04], s.rail_col)
                for kk in tk:
                    kill[m].add(kk)
                rep["replaced"][kind] = rep["replaced"].get(kind, 0) + 1
                removed_quads.append((c, t_, n_, w / 2 + 0.12, hgt / 2 + 0.12))
        # pass 3: per house: downpipes at the ends of its longest facade, corner stones of the old houses
        for h, s in style.items():
            if s is None or s.n_open < 3:
                continue
            sel = lab == h
            tt = wall_tris[sel]
            nn = np.cross(tt[:, 1] - tt[:, 0], tt[:, 2] - tt[:, 0])
            ln = np.linalg.norm(nn, axis=1)
            vert = (ln > 1e-6) & (np.abs(nn[:, 2]) < 0.05 * ln)
            if vert.sum() < 2:
                continue
            groups = {}
            for k in np.flatnonzero(vert):
                n2 = nn[k, :2] / np.linalg.norm(nn[k, :2])
                key = (int(round(math.degrees(math.atan2(n2[1], n2[0])) / 5)) % 72,
                       int(round(float(tt[k, 0, :2] @ n2) / 0.3)))
                g = groups.setdefault(key, [n2, []])
                g[1].append(k)
            best = max(groups.values(), key=lambda g: sum(ln[k] for k in g[1]))
            n2, ks = best
            T3 = tt[ks]
            t2 = np.array([-n2[1], n2[0]])
            us = T3[:, :, :2].reshape(-1, 2) @ t2
            zs = T3[:, :, 2].reshape(-1)
            u0, u1 = float(us.min()), float(us.max())
            if u1 - u0 < 4.0:
                continue
            off = float(T3[:, :, :2].reshape(-1, 2).mean(0) @ n2)
            # outward: the house's middle is behind the wall
            cen = np.array([s.poly.centroid.x, s.poly.centroid.y])
            if float(cen @ n2) > off:
                n2, t2 = -n2, -t2
                us, u0, u1 = -us, -u1, -u0
                off = -off
            a = n2 * off + t2 * u0
            b = n2 * off + t2 * u1
            ztop = float(zs.max())
            zg = float(zs.min())
            F = pc.Facade(a, b, zg, n2)
            H.use(s, tile_mesh(np.r_[a, zg]), tile_mesh(np.r_[a, zg]))
            if s.pipes:
                for uu in (0.18, F.L - 0.18):
                    # the wall must stand at this end up to the eaves (not a lower annex)
                    H.i_pipe(F, {"u": uu, "z0": 0.0, "z1": max(2.5, ztop - zg - 0.25),
                                 "col": (84, 86, 86) if s.per in ("late", "new") else (120, 116, 110)})
                    rep["pipes"] += 1
            if s.quoins and ztop - zg > 4.0:
                qc = tuple(max(0, int(c * 0.86)) for c in s.tone)
                H.i_quoins(F, {"u": 0.0, "z0": 0.3, "z1": ztop - zg - 0.4, "col": qc, "side": 1})
                H.i_quoins(F, {"u": F.L, "z0": 0.3, "z1": ztop - zg - 0.4, "col": qc, "side": -1})
                rep["quoins"] += 1
        # the building shape: replaced quads and balcony slabs out, plaster in the houses' new tones
        changed = any(kill[m] for m in kill) or slab_kill or any(s is not None for s in style.values())
        if not changed:
            return result()
        new_C = C.copy()
        mats_of = np.concatenate([np.full(len(pm[m]) // 3, i) for i, m in enumerate(wm)])
        ccol = 3 if wall_ix.shape[1] > 3 else 0
        far_tint = []
        for h, s in style.items():
            if s is None:
                continue
            sel = np.flatnonzero((lab == h) & (mats_of == 0)) if wm[0] == "bld_plaster" else np.zeros(0, int)
            if not len(sel):
                continue
            rows = (sel[:, None] * 3 + np.arange(3)[None]).ravel()
            pla = np.unique(wall_ix[rows][:, ccol])         # only the plaster (stone keeps its own)
            cur = C[pla, :3]
            ref = np.percentile(cur, 90, axis=0)       # the tone over the darkening at the foot
            tgt = np.clip(np.array(s.tone) / 255.0 / _plaster_mean(zi, lv), 0, 1)
            ratio = tgt / np.maximum(ref, 1e-3)
            new_C[pla, :3] = np.clip(cur * ratio, 0, 1)
            if os.environ.get("CASE_AUTO_DEBUG"):
                c0 = s.poly.centroid
                print("tone", round(c0.x), round(c0.y), s.per, s.tone, "ref", np.round(ref, 3), "tgt", np.round(tgt, 3),
                      "new", np.round(np.median(new_C[pla, :3], 0), 3))
            far_tint.append((s.poly.buffer(0.6), ratio))
        G_text = text
        # near geometry: colours and the triangles that go
        end = G_text.find("</geometry>") + len("</geometry>")
        near, rest = G_text[:end], G_text[end:]
        near = _set_array(near, "g-ca", new_C, "%.4g")
        tri_kill = {m: kill[m] for m in kill}
        if slab_kill:
            tri_kill.setdefault("bld_plaster", set()).update(slab_kill)

        seen_n = {}

        def rewrite(mt):
            mat = mt.group(1)
            nin = mt.group(2).count("<input")
            idx = np.fromstring(mt.group(3), np.int64, sep=" ").reshape(-1, 3 * nin)
            o0 = seen_n.get(mat, 0)
            seen_n[mat] = o0 + len(idx)
            ks = tri_kill.get(mat)
            if not ks:
                return mt.group(0)
            keep = np.ones(len(idx), bool)
            kk = np.array([k - o0 for k in ks if o0 <= k < o0 + len(idx)], int)
            keep[kk] = False
            if not keep.any():
                return ""
            return '<triangles material="%s-mat" count="%d">%s<p>%s</p></triangles>' % (
                mat, int(keep.sum()), mt.group(2), " ".join(map(str, idx[keep].ravel().tolist())))
        near = re.sub(r'<triangles material="([^"]*)-mat" count="\d+">(.*?)<p>([^<]*)</p></triangles>', rewrite, near,
                      flags=re.S)
        # far geometry: the plaster of the same houses in their new tone
        if far_tint and 'id="gf-ca"' in rest:
            mf = re.search(r'<float_array id="gf-pa" count="\d+">([^<]*)</float_array>', rest)
            mc = re.search(r'<float_array id="gf-ca" count="\d+">([^<]*)</float_array>', rest)
            if mf and mc:
                Vf = np.fromstring(mf.group(1), float, sep=" ").reshape(-1, 3) + pos
                Cf = np.fromstring(mc.group(1), float, sep=" ").reshape(-1, 4)
                for poly, ratio in far_tint:
                    b = poly.bounds
                    cand = np.flatnonzero((Vf[:, 0] > b[0]) & (Vf[:, 0] < b[2]) & (Vf[:, 1] > b[1]) & (Vf[:, 1] < b[3]))
                    if not len(cand):
                        continue
                    ins = shapely.contains_xy(poly, Vf[cand, 0], Vf[cand, 1])
                    sel = cand[ins]
                    # walls only: vertices whose colour is near the plaster of the near level (roofs are not touched)
                    Cf[sel, :3] = np.clip(Cf[sel, :3] * np.where(np.abs(Cf[sel, :3].mean(1) - 0.85)[:, None] < 0.2,
                                                                 ratio, 1.0), 0, 1)
                rest = _set_array(rest, "gf-ca", Cf, "%.4g")
        return result((near + rest).encode("utf-8"))

    shapes = [(o.get("shapeName", "").lstrip("/"), o)
              for o in pl.read_items(zi, f"{lv}/main/MissionGroup/buildings/items.level.json") if o.get("class") == "TSStatic"]
    shapes = [(sn, o) for sn, o in shapes if sn in zi.NameToInfo and "/buildings/bld_" in sn]
    tiles = {}                                        # (tx, ty) -> {material: [the shapes' packs]}
    removed_quads = []
    n = tilepool.level_workers(zi)
    for (sn, _), r in zip(shapes, tilepool.pmap(dress, shapes, n, label="case_auto, shapes")):
        if r is None:
            continue
        part, packs, quads, data = r
        rep["shapes"] += 1
        for k, v in part.items():
            if isinstance(v, dict):
                tilepool.merge_report(rep[k], v)
            else:
                rep[k] += v
        for k, mats in packs.items():
            tile = tiles.setdefault(k, {})
            for mat, pack in mats.items():
                tile.setdefault(mat, []).append(pack)
        removed_quads += quads
        if data is not None:
            new_files[sn] = data
        if rep["shapes"] % 20 == 0:
            print("case_auto: %d shapes, %d houses, %.0f s" % (rep["shapes"], rep["houses"], time.time() - t0), flush=True)
    print("case_auto: dressed", {k: v for k, v in rep.items() if k != "by_age"}, flush=True)
    # the relief of the replaced quads (facade_relief) goes with them
    if removed_quads:
        QC = np.array([q[0] for q in removed_quads])
        qtree = cKDTree(QC[:, :2])
        rel_items = f"{lv}/main/MissionGroup/buildings/relief/items.level.json"
        nrel = 0
        if rel_items in zi.NameToInfo:
            QT, QN = np.array([q[1] for q in removed_quads]), np.array([q[2] for q in removed_quads])
            QH = np.array([q[3:] for q in removed_quads])

            def strip(item):
                """The relief shape without the triangles on replaced quads (None: it has none), their number."""
                sn, pos = item
                nrel = 0
                text = zi.read(sn).decode("utf-8")
                end = text.find("</geometry>")
                mpa = re.search(r'<float_array id="g-pa" count="\d+">([^<]*)</float_array>', text)
                Vr = np.fromstring(mpa.group(1), float, sep=" ").reshape(-1, 3) + pos

                def rw(mt):
                    nonlocal nrel
                    if mt.start() > end:
                        return mt.group(0)
                    nin = mt.group(2).count("<input")
                    idx = np.fromstring(mt.group(3), np.int64, sep=" ").reshape(-1, 3 * nin)
                    Cn = Vr[idx[:, ::nin]].mean(1)
                    near = qtree.query_ball_point(Cn[:, :2], 2.0)
                    i = np.repeat(np.arange(len(Cn)), [len(ks) for ks in near])
                    k = np.fromiter((k for ks in near for k in ks), int, len(i))
                    d = Cn[i] - QC[k]
                    dn = _dot(d, QN[k])
                    keep = np.ones(len(idx), bool)
                    keep[i[(np.abs(_dot(d, QT[k])) < QH[k, 0]) & (np.abs(d[:, 2]) < QH[k, 1]) & (-0.1 < dn)
                           & (dn < 0.35)]] = False
                    nrel += int((~keep).sum())
                    if keep.all():
                        return mt.group(0)
                    if not keep.any():
                        return ""
                    return '<triangles material="%s-mat" count="%d">%s<p>%s</p></triangles>' % (
                        mt.group(1), int(keep.sum()), mt.group(2), " ".join(map(str, idx[keep].ravel().tolist())))
                t2 = re.sub(r'<triangles material="([^"]*)-mat" count="\d+">(.*?)<p>([^<]*)</p></triangles>', rw, text,
                            flags=re.S)
                return (t2.encode("utf-8") if nrel else None), nrel
            todo = [(o.get("shapeName", "").lstrip("/"), np.asarray(o.get("position", [0, 0, 0]), float))
                    for o in pl.read_items(zi, rel_items)]
            todo = [(sn, pos) for sn, pos in todo if "relief_f_" in sn and sn in zi.NameToInfo]
            for (sn, _), (data, k) in zip(todo, tilepool.pmap(strip, todo, n, label="case_auto, relief")):
                nrel += k
                if data is not None:
                    new_files[sn] = data
        rep["relief_triangles_removed"] = nrel
    # the new meshes
    tmp = tempfile.mkdtemp(prefix="magliaso_case_auto_")
    try:
        objs, ntri, ntri_far = [], 0, 0

        def write(item):
            """(the tile's shape, its triangles near and far), None when nothing is in it."""
            (tx, ty), mats = item
            mats = {k.replace("mp_pura_", f"mp_{PREFIX}_"): v for k, v in mats.items() if any(len(p[0]) for p in v)}
            if not mats:
                return None
            origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
            mb = expand(mats)
            count = mb.triangle_count()
            allv = np.concatenate([p[0].reshape(-1, 3) for v in mats.values() for p in v])
            r = 0.5 * float(np.linalg.norm(np.ptp(allv, axis=0))) * optimize_level.PIX_K
            mb._weld()                              # material by material: the far level takes the welded ones
            # two levels: everything up to NEAR m, then without the metal (frames, sills, pipes: 3/4 of the
            # triangles, a few cm proud of the wall) up to DRAW m
            lods, far = [], 0
            fb = bng.MeshBuilder()
            fb.parts = {k: v for k, v in mb.parts.items() if k != f"mp_{PREFIX}_metal"}
            if fb.parts:
                lods = [(max(2, int(round(r / DRAW))), fb)]
                far = sum(2 * len(p[0]) for k, v in mats.items() if k != f"mp_{PREFIX}_metal" for p in v)
            f = os.path.join(tmp, f"auto_{tx:+03d}_{ty:+03d}.dae")
            mb.write_dae(f, name="auto", origin=origin, detail=max(3, int(round(r / NEAR))), lods=lods, weld=False)
            return origin, open(f, "rb").read(), count, far
        todo = sorted(tiles.items())
        for ((tx, ty), _), r in zip(todo, tilepool.pmap(write, todo, n, chunksize=4, label="case_auto, tiles")):
            if r is None:
                continue
            origin, data, near, far = r
            ntri += near
            ntri_far += far
            rel = f"{D}/auto_{tx:+03d}_{ty:+03d}.dae"
            new_files[f"{lv}/{rel}"] = data
            ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", origin, collision=False)
            ob["__parent"] = GROUP
            ob["nightEmissive"] = "1"
            ob["nightEmissiveColor"] = "255 214 160"
            objs.append(ob)
        for fn, im in files.items():
            fn2 = fn.replace("t_pura_", f"t_{PREFIX}_")
            p = os.path.join(tmp, fn2)
            im.save(p)
            new_files[f"{lv}/{D}/{fn2}"] = open(p, "rb").read()
            if fn in ("t_pura_atlas.png", "t_pura_bars.png"):
                po = p.replace(".png", "_o.data.png")
                _opacity(im).save(po)
                new_files[f"{lv}/{D}/{os.path.basename(po)}"] = open(po, "rb").read()
        mf = os.path.join(tmp, "m.json")
        bng.write_materials(mf, materials(D))
        new_files[f"{lv}/{D}/{GROUP}.materials.json"] = open(mf, "rb").read()
        grp = f"{lv}/main/MissionGroup/buildings/items.level.json"
        gitems = [g for g in pl.read_items(zi, grp) if g.get("name") != GROUP]
        gitems.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"})
        enc = lambda objs_: ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs_) + "\n").encode("utf-8")
        new_files[grp] = enc(gitems)
        new_files[gi] = enc(objs)
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new_files:
                    continue
                zo.keep(inf)
            now = time.localtime()[:6]
            for name, data in sorted(new_files.items()):
                zo.writestr(zipfile.ZipInfo(name, now), data)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep.update(tiles=len(tiles), triangles=ntri, triangles_far=ntri_far, seconds=round(time.time() - t0))
    print("case_auto: %d houses, %d tiles, %d triangles, %.0f s" % (rep["houses"], len(tiles), ntri, time.time() - t0),
          flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return 0


_PM = {}


def _plaster_mean(zi, lv):
    """The mean of the building plaster texture (0..1): a vertex colour is the tone over it (buildings_mesh)."""
    if "m" not in _PM:
        from PIL import Image
        import io
        p = f"{lv}/art/shapes/buildings/t_bld_plaster_b.color.png"
        try:
            im = Image.open(io.BytesIO(zi.read(p))).convert("RGB")
            _PM["m"] = np.asarray(im, np.float32).reshape(-1, 3).mean(0) / 255.0
        except Exception:
            _PM["m"] = np.array([0.85, 0.85, 0.85])
    return _PM["m"]


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "eta":                       # after a change of the hand-made houses (test_zone_data.py checks it)
        ages_ = {}
        palette(ages_)
        json.dump(ages_, open(AGES, "w"), indent=0, sort_keys=True)
        sys.exit()
    box = None
    if len(sys.argv) > 2:
        x0, y0, x1, y1 = map(float, sys.argv[2].split(","))
        box = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
    sys.exit(case_auto_step(sys.argv[1], only=box))
