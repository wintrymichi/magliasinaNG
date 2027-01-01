"""Roadside billboards (2026-12-21, michi: "per le migros i denner i cartelloni pubblicitari, parti da quelli del
malcantone e per tutto il ticino fai una specie di media"): finishing step `cartelloni`.

Where: only where Mapillary saw a billboard (map feature object--billboard, triangulated from several photos,
dati/billboards_mly.json from mly_points.py), never invented spots. The point is snapped to the nearest AI road
(within SNAP m) and the board stands beside the carriageway, parallel to it, facing the traffic, on free ground of the
level as built (class Around): CLEAR m from the asphalt (at least CLEAR_MIN), off yards, pavements, paths, rails and
water, clear of houses, walls, rails, signs, lamps and trunks, seen from the road and out of the sight of whoever comes
out of a side road. Where the first place is not free it slides along or away from the road, else it is left out.
(Until 2026-12-25 it kept clear of the AI lines with their nominal width only, and boards stood on the asphalt.)

What: the Swiss roadside "F12" board (268.5 x 128 cm poster, the common format of the APG|SGA type boards seen on
the photos of the Malcantone, and the LA SELVAGGINA board of pura_cantonale): a grey aluminium frame 6 cm proud, two
grey posts, the poster from 1.0 m over the ground, a plain grey back. Two boards side by side where Mapillary saw a
group (points within PAIR m). The posters are ads of invented brands (ADS) with generic Italian slogans.

Pieces go in MissionGroup/props/cartelloni (one shape per 512 m tile). On a level that has the boards already (a
released one too, with .cdae shapes and streamed tiles) the step reads them from their shapes, leaves those that stand
well, moves the others to the nearest free place or takes them away: a second run finds nothing to do and writes nothing.
    python cartelloni.py <level root> [report.json]
    python cartelloni.py --check <level root> [report.json]     the boards that stand badly, and why; writes nothing
"""
import io, json, math, os, re, sys, tempfile, time, uuid
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import case_auto as ca
import catene
import lamps as pl
import level_shapes as ls
import marchi
import shopfronts as sf
from config import ZONE

LEVEL_NAME = ca.LEVEL_NAME
GROUP = "cartelloni"
D = "art/shapes/props/cartelloni"
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
POINTS = os.path.join(DATI, "billboards_mly.json")
SNAP = 18.0                 # m: a Mapillary point further from any AI road is left out
# distances: guides of the cantons for boards up to 7 m2 (an F12 is 3.4): 2 m from the carriageway (SZ), 3 m (AG); the
# federal rule (OSStr/SSV art. 96) forbids what hides road users at junctions and exits or stands in the way on pavements
CLEAR = 2.0                 # m from the asphalt to the board
CLEAR_MIN = 1.2             # m: where there is no room for CLEAR; a board that stands already stays from here on
BACK = 6.0                  # m: at most this far from the asphalt, to be read from a car
REACH = 40.0                # m round a board: what is looked at, also how far a side road's mouth matters
SLIDES = (0.0, 2.5, -2.5, 5.0, -5.0, 7.5, -7.5, 10.0, -10.0, 13.0, -13.0, 16.0, -16.0, 20.0, -20.0, 24.0, -24.0, 28.0,
          -28.0)            # m along the road
PAVED_GAP = 0.3             # m from yards, parking bays, pavements, paths, islands, tracks, water
THING_GAP = 0.3             # m from walls, rails, signs, lamps
TRUNK_GAP = 0.6             # m from the middle of a trunk
EYE = 3.0                   # m behind the main road's edge: the eyes of who comes out of a side road (VSS 40 273a)
SIGHT = 30.0                # m along the main road that they must see past a board
LEVEL_ROAD = (-1.2, 2.0)    # m, the board's ground under / over the road
SEEN_BACK = 20.0            # m: a road whose edge is this near behind a board gives its back a poster too
BACK_ROAD = (-8.0, 5.0)     # m, that road under / over the board's ground
BACK_SHIFT = 11             # the back's poster is this many further in the sheet than the front's
TILT = 0.8                  # m, the most its two ends may differ
POSTER = (2.685, 1.28)      # m, F12
FRAME = 0.06
FOOT = 1.0                  # m: poster bottom over the ground
PAIR = 6.0                  # m: Mapillary points closer than this are one group of two boards
FREE_M = 4.0               # m: an advertisement point nearer a wall is a shop sign, not a board
SAME_SIDE = 20.0            # m: two boards facing the same way stand at least this far apart, else one was seen twice
ANY_SIDE = 10.0             # m: and any two boards
AREA_R, AREA_MAX = 400.0, 8  # at most this many spots within AREA_R of one another (thin())
BLD_GAP = 0.6               # m from any wall point
TILE = 512.0
NO_BOARDS = {              # zone: [(x0, y0, x1, y1), ...], pedestrian squares where a roadside board is out of place
    "ti_1_0": [(6295.0, 1444.0, 6376.0, 1500.0),          # Piazza Riforma, Lugano
               (6655.0, 1590.0, 6800.0, 1668.0)],         # the Palazzo dei Congressi and Piazza Castello
    "ti_1_2": [(5010.0, 17870.0, 5945.0, 17992.0)],       # Cadenazzo by hand: its boards stand where the photos show them
    "ti_0_m1": [(3560.0, -7680.0, 4060.0, -7400.0)],      # the old village of Morcote and the church over it
    "ti_m1_2": [(-8260.0, 17750.0, -7870.0, 18005.0)],    # lake front and old town of Ascona
}
CELL = (1024, 488)          # px per poster
FRAME_COL = (150, 152, 154)
POST_COL = (120, 122, 124)
BACK_COL = (110, 112, 114)

# (key, name, field, letters, accent, logo, slogans): invented brands. No name, colours or mark near those of a real chain (the
# parodies of up to v3.8 kept all three); the order and number of the posters stay, the boards of a finished level point to their cells
ADS = [
    ("spesalago", "Spesalago", (22, 98, 112), (255, 255, 255), (250, 208, 120), "waves",
     ["Prezzi chiari ogni giorno", "Frutta e verdura della regione", "Natale a buon prezzo"]),
    ("valmerlo", "Valmerlo", (92, 58, 120), (255, 255, 255), (244, 190, 215), "bird",
     ["La spesa sotto casa", "Le offerte della settimana", "-30% sulla polenta"]),
    ("botteghin", "Botteghìn", (120, 72, 40), (255, 244, 222), (238, 178, 92), "barrel",
     ["Il vino del territorio", "Bottiglie a prezzi piccoli", "Questa settimana -40%"]),
    ("cestamatta", "Cestamatta", (236, 232, 214), (60, 82, 46), (150, 176, 84), "basket",
     ["Tanto dentro, poco fuori", "Novità ogni martedì"]),
    ("mezzaluna", "La Mezzaluna", (38, 62, 58), (240, 226, 180), (208, 170, 92), "moon",
     ["Conviene anche di sera", "Prodotti nostrani, prezzi gentili"]),
    ("tredicicase", "Tredici Case", (214, 226, 232), (46, 74, 98), (196, 112, 82), "house",
     ["Fresco e vicino", "Il negozio del paese"]),
    ("sciarpetta", "Sciarpetta", (64, 34, 58), (250, 226, 232), (226, 140, 160), "stripes",
     ["Saldi fino al -50%", "Moda per tutta la famiglia"]),
    ("martelmatto", "Martelmatto", (56, 62, 70), (255, 255, 255), (126, 206, 190), "hammer",
     ["Fai da te e giardino", "Tutto per la casa"]),
    ("spinotto", "Lo Spinotto", (28, 36, 74), (214, 240, 160), (150, 220, 90), "plug",
     ["Tecnologia senza misteri", "Super offerte TV"]),
    ("marmottina", "Banca Marmottina", (84, 104, 74), (255, 255, 255), (228, 214, 160), "mountain",
     ["La banca che non dorme (quasi)", "Il tuo mutuo casa"]),
    ("contolino", "Contolino", (226, 214, 238), (76, 48, 116), (150, 112, 196), "coins",
     ["Il conto per tutti", "Paga con l'app"]),
    ("marmottel", "Marmottel", (16, 84, 92), (255, 255, 255), (250, 150, 110), "signal",
     ["Internet fino in cima", "5G in tutto il Ticino"]),
    ("passolungo", "Passolungo", (196, 92, 58), (255, 250, 240), (60, 44, 40), "mountain",
     ["Sport per tutti", "Pronti per la neve"]),
]
NO_PRICE = {"marmottina", "contolino", "marmottel"}


class Ad:
    def __init__(self, key, title, field, letters, accent, logo):
        self.brand, self.title, self.colours, self.logo = key, title, (field, letters, accent), logo


def posters():
    """[(PIL image CELL, brand)] of every poster."""
    out = []
    for i, (key, title, field, letters, accent, logo, slogans) in enumerate(ADS):
        p = Ad(key, title, field, letters, accent, logo)
        out += [(poster(p, s, i * 7 + j), key) for j, s in enumerate(slogans)]
    return out[:32]


def poster(p, slogan, k):
    """A plain ad: the chain's sign at the top, the slogan big on its colour, a band with a dot pattern."""
    from PIL import Image
    W, H = CELL
    bg, fg, ac = (tuple(c) for c in p.colours)
    field = bg
    txt = fg
    sk = sf.Sketch(W, H, field)
    rng = np.random.default_rng(k)
    style = k % 3
    if style == 2 and p.brand in NO_PRICE:      # no discount burst on a bank, a phone or a car ad
        style = 0
    if style == 0:          # a big circle of the sign colour bleeding off the right edge
        r = H * 0.75
        sk.ellipse(W - r * 0.9, H * 0.5 - r, W + r * 1.1, H * 0.5 + r, fill=tuple(int(c * 0.82) for c in field))
    elif style == 1:        # diagonal stripes at the bottom
        for q in range(6):
            x = W * 0.5 + q * 90
            sk.poly([(x, H), (x + 45, H), (x + 45 + 160, H * 0.62), (x + 160, H * 0.62)],
                    tuple(min(255, int(c * 1.15 + 10)) for c in field))
    else:                   # a price burst
        cx, cy, r = W * 0.82, H * 0.62, H * 0.27
        pts = [(cx + (r if q % 2 == 0 else r * 0.78) * math.cos(q * math.pi / 12),
                cy + (r if q % 2 == 0 else r * 0.78) * math.sin(q * math.pi / 12)) for q in range(24)]
        sk.poly(pts, ac)
        sk.text("%d%%" % int(rng.choice([20, 25, 30, 40, 50])), (cx - r * 0.7, cy - r * 0.45, cx + r * 0.7,
                cy + r * 0.45), "sans", (30, 30, 34) if sum(ac) > 380 else (255, 255, 255))
    x1 = W * (0.66 if style == 2 else 0.9)
    words = slogan.split()
    if len(slogan) > 18 and len(words) > 1:     # two lines, split near the middle
        cut = min(range(1, len(words)), key=lambda q: abs(len(" ".join(words[:q])) - len(slogan) / 2))
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
    else:
        lines = [slogan]
    hl = H * (0.2 if len(lines) == 1 else 0.17)
    y = H * 0.48
    longest = max(len(ln) for ln in lines)
    for ln in lines:      # the same letter size on both lines: a shorter line gets a shorter box
        sk.text(ln, (44, y, 44 + (x1 - 44) * len(ln) / longest, y + hl), "sans", txt, align="l")
        y += hl * 1.15
    marchi.mark(sk, p.logo, (44, 44, 154, 154), ac, field)
    sk.text(p.title, (184, 44, 184 + min(46 * len(p.title), 640), 154), "sans", fg, align="l")
    return sk.done().convert("RGB")


class Atlas(catene.Atlas):
    """Posters in rows of four (4096 px wide, at most 32 posters: 8 rows)."""

    def __init__(self):
        super().__init__()

    def image(self):
        from PIL import Image
        cols = 4
        rows = (len(self.cells) + cols - 1) // cols
        H = 1 << max(8, int(math.ceil(math.log2(rows * CELL[1]))))
        self.W, self.H = cols * CELL[0], H
        im = Image.new("RGB", (self.W, H), (200, 200, 200))
        for i, (img, _) in enumerate(self.cells):
            im.paste(img, ((i % cols) * CELL[0], (i // cols) * CELL[1]))
        return im

    def uv(self, k):
        x, y = (k % 4) * CELL[0], (k // 4) * CELL[1]
        return (x / self.W, 1 - (y + CELL[1]) / self.H, (x + CELL[0]) / self.W, 1 - y / self.H)


def groups(pts):
    """Mapillary points joined into groups (closer than PAIR m): [(mean x, y, count)]."""
    if not len(pts):
        return []
    tree = cKDTree(pts)
    lab = -np.ones(len(pts), int)
    k = 0
    for i in range(len(pts)):
        if lab[i] >= 0:
            continue
        stack, lab[i] = [i], k
        while stack:
            j = stack.pop()
            for q in tree.query_ball_point(pts[j], PAIR):
                if lab[q] < 0:
                    lab[q] = k
                    stack.append(q)
        k += 1
    return [(pts[lab == g].mean(0), int((lab == g).sum())) for g in range(k)]


def axes(rows):
    """(x, y, z, half width, tangent x, y, road) every 1 m along the AI roads."""
    out = []
    for k, r in enumerate(rows):
        if r.get("class") != "DecalRoad" or len(r.get("nodes", [])) < 2:
            continue
        N = np.asarray(r["nodes"], np.float64)
        d = np.diff(N[:, :2], axis=0)
        L = np.hypot(*d.T)
        for a, b, v, l in zip(N[:-1], N[1:], d, L):
            if l > 1e-6:
                q = a + (b - a) * np.linspace(0, 1, max(int(math.ceil(l)), 1) + 1)[:, None]
                out.append(np.c_[q[:, :3], q[:, 3] / 2, np.tile(v / l, (len(q), 1)), np.full(len(q), k)])
    return np.concatenate(out) if out else np.zeros((0, 7))


def mouths(rows, ax, tree):
    """[(mouth (2,), eye (2,), direction (2,) of the main road)] of the side roads that end at a road that goes on."""
    out = []
    for k, r in enumerate(rows):
        N = np.asarray(r.get("nodes", []), np.float64)
        if r.get("class") != "DecalRoad" or len(N) < 2:
            continue
        for M in (N, N[::-1]):
            e = M[0, :2]
            far = M[np.hypot(*(M[:, :2] - e).T) > 3.0]
            if not len(far):
                continue
            u = (far[0, :2] - e) / np.hypot(*(far[0, :2] - e))
            near = [i for i in tree.query_ball_point(e, 3.0) if ax[i, 6] != k and abs(ax[i, 4:6] @ u) < 0.8
                    and abs(ax[i, 2] - M[0, 2]) < 2.0]
            for i in sorted(near, key=lambda i: np.hypot(*(ax[i, :2] - e))):
                t = ax[i, 4:6]
                on = [any(abs(ax[j, 4:6] @ t) > 0.8 for j in tree.query_ball_point(e + s * 8.0 * t, 3.0)) for s in (1, -1)]
                if all(on):
                    out.append((e, e + u * (ax[i, 3] + EYE), t))
                    break
    return out


CARRIAGE = re.compile(r"^mp_road_(?!wall)")
FLAT = re.compile(r"^mp_(hard_|path_|sidewalk|island_top|island_kerb|rb_grass)")
SKIP_GROUPS = re.compile(r"^(roads/markings|level_objects/(backdrop|terrain_skin)|landmarks$|props/cartelloni$)")
LOW_PLANTS = re.compile(r"^(edge_|lush_|italy_guardrails)")
BUSH = re.compile(r"^(skin_|fluffy|generibush|cypress_hedge)")
THINGS = "road paved building thing trunk bush".split()


def road_behind(c, f, z, ax, tree):
    """Whether a road runs past the back of a board at c (level x, y; ground z) facing f: its drivers would see a blank sheet
    (Lugano, 6253, 2098: the board faces the upper of two roads, the lower one passes 4 m behind it)."""
    if not len(ax):
        return False
    a = ax[tree.query_ball_point(c, SEEN_BACK + 12.0)]
    v = a[:, :2] - c
    d = np.hypot(*v.T)
    return bool(((d - a[:, 3] <= SEEN_BACK) & (v @ f < -0.7 * d) & (np.abs(a[:, 4:6] @ f) < 0.6)
                 & (a[:, 2] - z > BACK_ROAD[0]) & (a[:, 2] - z < BACK_ROAD[1])).any())


def other_poster(uv, sheet_h):
    """(u0, v0, u1, v1) of the poster on the back of the one at uv."""
    n = sum(len(a[6]) for a in ADS)
    k = int(round(uv[0] * 4)) + 4 * int(round((1 - uv[3]) * sheet_h / CELL[1]))
    k = (k + BACK_SHIFT) % n
    x, y = (k % 4) / 4, (k // 4) * CELL[1] / sheet_h
    return (x, 1 - y - CELL[1] / sheet_h, x + 0.25, 1 - y)


def footprint(c, t, f, width):
    """The ground a board takes: frame in front, posts behind."""
    a, b = c + f * 0.06, c - f * 0.16
    return shapely.polygons([a - t * width / 2, a + t * width / 2, b + t * width / 2, b - t * width / 2])


def board_width(n):
    return n * (POSTER[0] + 2 * FRAME) + (n - 1) * 0.3


class Around:
    """What the level has round the places C (k, 2): the asphalt and the paved ground as built, and everything a board
    must not touch, as outlines seen from above with their heights."""

    def __init__(self, zi, lv, C, ground, L=None):
        self.ground = ground
        L = L or ls.LevelShapes(zi, lv)
        f = f"{lv}/main/MissionGroup/AIRoads/items.level.json"
        rows = ls.read_rows(zi, f) if f in zi.NameToInfo else []
        self.ax = axes(rows)
        self.tree = cKDTree(self.ax[:, :2] if len(self.ax) else np.full((1, 2), 1e9))
        self.mouths = mouths(rows, self.ax, self.tree)
        self.mtree = cKDTree([m[0] for m in self.mouths]) if self.mouths else None
        C = np.asarray(C, float).reshape(-1, 2)
        near = cKDTree(C if len(C) else np.full((1, 2), 1e9))
        geo, zs, kind = [], [], []

        def add(k, g, z0, z1):
            geo.append(g), zs.append(np.c_[z0, z1]), kind.append(np.full(len(g), THINGS.index(k)))
        for s in L.shapes:
            if SKIP_GROUPS.match(s.group) or "backfill" in s.file:
                continue
            if s.file.endswith(".cdae"):              # (a .dae has no bounds of its own: it is read)
                b = L.bounds(s)
                if b is not None and near.query((b[0] + b[1])[:2] / 2)[0] > np.hypot(*(b[1] - b[0])[:2]) / 2 + REACH:
                    continue
            for mat, V, T in ls.parts_of(zi.read(s.file), s.file):
                if not len(T):
                    continue
                t = s.world(V)[T]
                m = t.mean(1)[:, :2]
                t = t[near.query(m)[0] <= np.linalg.norm(t[:, :, :2] - m[:, None], axis=2).max(1) + REACH]
                k = self.kind(s.group, ls.plain(mat))
                if k is None or not len(t):
                    continue
                if k in ("road", "paved"):
                    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                    t = t[np.abs(n[:, 2]) > 0.3 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)]
                if len(t):
                    g = shapely.convex_hull(shapely.multipoints(t[:, :, :2].reshape(-1, 2), indices=np.repeat(np.arange(len(t)), 3)))
                    add(k, g, t[:, :, 2].min(1), t[:, :, 2].max(1))
        for P, k in self.models(zi, lv):
            P = P[near.query(P[:, :2])[0] <= REACH] if len(P) else P
            if len(P):
                add(k, shapely.points(P[:, :2]), P[:, 2], P[:, 2] + 3.0)
        self.geo = np.concatenate(geo) if geo else np.zeros(0, object)
        self.z = np.concatenate(zs) if zs else np.zeros((0, 2))
        self.kinds = np.concatenate(kind) if kind else np.zeros(0, int)
        self.index = shapely.STRtree(self.geo)

    @staticmethod
    def kind(group, mat):
        if group.startswith("roads/"):
            return "road" if CARRIAGE.match(mat) else "paved" if FLAT.match(mat) else None if mat.startswith("mp_wear") else "thing"
        if group.startswith("level_objects/Water"):
            return "paved"
        return "building" if group.startswith("buildings") else "thing"

    @staticmethod
    def models(zi, lv):
        """[(positions (k, 3), kind)] of the game's own models, the trunks and the guard rails."""
        out, P = [], []
        for n in zi.namelist():
            if n.startswith(f"{lv}/main/MissionGroup/") and n.endswith("items.level.json"):
                P += [o["position"] for o in ls.read_rows(zi, n) if o.get("class") == "TSStatic" and o.get("position")
                      and o.get("shapeName", "").lstrip("/") not in zi.NameToInfo]
            elif n.startswith(f"{lv}/forest/") and n.endswith(".forest4.json") and not LOW_PLANTS.match(os.path.basename(n)):
                Q = [o["pos"] for o in ls.read_rows(zi, n) if o.get("pos")]
                b = os.path.basename(n)
                out.append((np.asarray(Q, float).reshape(-1, 3),
                            "thing" if b.startswith("prop_") else "bush" if BUSH.match(b) else "trunk"))
        out.append((np.asarray(P, float).reshape(-1, 3), "thing"))
        import guardrail_mesh
        p, R, _ = guardrail_mesh.read_modules(zi)
        if len(p):
            u = np.arange(-1.5, 1.51, 0.25)
            out.append(((p[None] + u[:, None, None] * R[None, :, 0]).reshape(-1, 3), "thing"))
        return out

    def near(self, g, dist, k, z0, z1):
        """The things of kind k within dist m of the outline g whose heights meet z0..z1."""
        i = self.index.query(g, predicate="dwithin", distance=dist)
        i = i[self.kinds[i] == THINGS.index(k)]
        return i[(self.z[i, 1] > z0) & (self.z[i, 0] < z1)]

    def faults(self, c, t, f, width, clear=CLEAR_MIN, first=False):
        """Why a board must not stand here ([]: it may). first: the first reason will do."""
        out = []
        g = footprint(c, t, f, width)
        hs = [self.ground(*(c + t * width * u)) for u in (-0.5, 0.0, 0.5)]
        z, top = hs[1], max(hs) + FOOT + POSTER[1] + FRAME

        def bad(why):
            out.append(why)
            return first
        i = self.near(g, clear, "road", z - 2.5, z + 3.5)
        if len(i):
            d = float(shapely.distance(g, self.geo[i]).min())
            if bad("on the road" if d <= 0 else "under 0.5 m from the road" if d < 0.5 else "near the road"):
                return out
        # a road without asphalt of its own: its nominal width
        a = self.ax[self.tree.query_ball_point(c, width / 2 + 15.0)] if len(self.ax) else self.ax
        a = a[np.abs(a[:, 2] - z) < 3.5]
        if (shapely.distance(g, shapely.points(a[:, :2])) < a[:, 3] + clear - 0.2).any() and not any(
                w.endswith("road") for w in out) and bad("near the road"):
            return out
        if len(self.near(g, PAVED_GAP, "paved", z - 1.5, z + 1.5)) and bad("on paved ground"):
            return out
        if len(self.near(g, BLD_GAP + 0.15, "building", min(hs) + 0.25, top)) and bad("in a house"):
            return out
        if (len(self.near(g, THING_GAP, "thing", min(hs) + 0.25, top)) or len(self.near(g, TRUNK_GAP, "trunk", z - 2, top))) \
                and bad("in another object"):
            return out
        d, j = self.tree.query(c)
        if np.isfinite(d) and d < 100:
            if (max(hs) - min(hs) > TILT or not LEVEL_ROAD[0] <= z - self.ax[j, 2] <= LEVEL_ROAD[1]) and bad("on a bank"):
                return out
            eye = shapely.linestrings([c + f * 0.4, self.ax[j, :2]])
            hides = max(hs) + FOOT + 0.4
            if any(len(k[self.z[k, 1] > hides]) for k in (self.near(eye, 0.0, w, z, top) for w in ("building", "thing"))) \
                    and bad("behind something"):
                return out
        if self.mtree is not None:
            for j in self.mtree.query_ball_point(c, REACH):
                m, eye, t2 = self.mouths[j]
                if any(shapely.intersects(g, shapely.linestrings([eye, m + s * SIGHT * t2])) for s in (1, -1)):
                    bad("hides a junction")
                    break
        return out

    def hidden(self, c, t, f, width):
        """Whether a bush stands between the board and the road (a place without one is looked for first)."""
        z = self.ground(*c)
        d, j = self.tree.query(c)
        q = self.ax[j, :2]
        strip = shapely.polygons([c - t * width / 2, c + t * width / 2, q + t * 2.0, q - t * 2.0])
        return len(self.near(strip, 0.5, "bush", z - 2.0, z + 3.0)) > 0

    def place(self, c0, n_boards, others=()):
        """(centre (2,), t (2,) along the road, f (2,) facing the road, width) of the boards, or None. others: [(centre,
        facing)] of boards to keep the distances of thin() from."""
        d, i = self.tree.query(c0)
        if d > SNAP:
            return None
        width = board_width(n_boards)
        q0, t0 = self.ax[i, :2], self.ax[i, 4:6]
        side = 1.0 if (c0 - q0) @ np.array([-t0[1], t0[0]]) >= 0 else -1.0
        tries = []
        for slide in SLIDES:                          # the road's own bend is followed: its nearest point there
            d, j = self.tree.query(q0 + t0 * slide)
            if d > 4.0:
                continue
            near = self.ax[self.tree.query_ball_point(self.ax[j, :2], 6.0)]
            near = near[near[:, 6] == self.ax[j, 6]]
            t = near[:, 4:6].mean(0)
            t = t / max(np.hypot(*t), 1e-9) if np.hypot(*t) > 0.5 else self.ax[j, 4:6]
            t = t if t @ t0 >= 0 else -t
            n = np.array([-t[1], t[0]]) * side
            q, hw = self.ax[j, :2], self.ax[j, 3]
            first = hw + CLEAR_MIN
            want = max(float(abs((c0 - q0) @ np.array([-t0[1], t0[0]]))), first)
            for off in np.arange(first, hw + BACK + 3.01, 0.4):       # (the asphalt may be 3 m wider than the AI road)
                tries.append((abs(slide) + 2.0 * abs(off - want), slide, q + n * off, t, -n))
        tries.sort(key=lambda r: (r[0], r[1]))
        others = [o for o in others if np.hypot(*(o[0] - c0)) < 100.0]
        tries = [r for r in tries if not crowded(r[2], r[4], others)]
        # most places lie on asphalt: those go at once, the others are looked at one by one
        z = np.array([self.ground(*r[2]) for r in tries])
        G = np.array([footprint(c, t, f, width) for _, _, c, t, f in tries])
        on = np.zeros(len(tries), bool)
        for k, dist, lo, hi in (("road", CLEAR_MIN, 2.5, 3.5), ("paved", PAVED_GAP, 1.5, 1.5)) if len(tries) else ():
            i, j = self.index.query(G, predicate="dwithin", distance=dist)
            on[i[(self.kinds[j] == THINGS.index(k)) & (self.z[j, 1] > z[i] - lo) & (self.z[j, 0] < z[i] + hi)]] = True
        tries = [r for r, o in zip(tries, on) if not o]
        for clear, bushes in ((CLEAR, False), (CLEAR_MIN, False), (CLEAR_MIN, True)):
            for _, _, c, t, f in tries:
                if not self.faults(c, t, f, width, clear, first=True) and len(self.near(
                        footprint(c, t, f, width), BACK, "road", -1e9, 1e9)) and (bushes or not self.hidden(c, t, f, width)):
                    return c, t, f, width
        return None


def crowded(c, f, others):
    """Whether a board at c facing f stands too near one of others: [(centre, facing)]."""
    return any(math.hypot(c[0] - o[0], c[1] - o[1]) < (SAME_SIDE if f[0] * g[0] + f[1] * g[1] > 0.5 else ANY_SIDE)
               for o, g in others)


def thin(spots):
    """The indices, in order, of the spots that stay; spots: [(centre (2,), facing (2,), Mapillary points)].
    object--sign--advertisement takes every sign with an ad on it, so in a town the points are ten times as dense as
    billboards are (Lugano 2026-12-23: 1.9 boards per km of road, the Malcantone 0.3), many a few metres apart: the same
    board triangulated twice, shop signs on a post, posters on a wall. The spots seen most often are taken first."""
    keep = []
    for i in sorted(range(len(spots)), key=lambda i: -spots[i][2]):
        c, f, _ = spots[i]
        near = 0
        for j in keep:
            d = float(np.hypot(*(c - spots[j][0])))
            if d < (SAME_SIDE if f @ spots[j][1] > 0.5 else ANY_SIDE):
                break
            near += d < AREA_R
        else:
            if near < AREA_MAX:
                keep.append(i)
    return sorted(keep)


def in_square(c, zone):
    """Whether a board at c (level x, y) stands in a square without billboards (NO_BOARDS)."""
    return any(x0 <= c[0] <= x1 and y0 <= c[1] <= y1 for x0, y0, x1, y1 in NO_BOARDS.get(zone, ()))


class Spot(tuple):
    """(centre, t, f, boards, [middle of the poster on the sheet]); back: whether the other side has posters too."""
    back = False


def spots_there(zi, L):
    """The boards of a level, read from their shapes: ([Spot], {material: its name here})."""
    P, names = [], {}
    for s in L.shapes:
        if s.group != f"props/{GROUP}":
            continue
        for mat, V, T, U in _poster_parts(zi.read(s.file), s.file):
            names[ls.plain(mat)] = mat
            if ls.plain(mat) != "mp_cart_poster":
                continue
            W, U = s.world(V)[T], U[T]
            for k in range(0, len(T) - 1, 2):
                q, u = W[k:k + 2].reshape(-1, 3), U[k:k + 2].reshape(-1, 2)
                n = np.cross(q[1] - q[0], q[2] - q[0])[:2]
                f = n / np.hypot(*n)
                P.append(((q[:, :2].min(0) + q[:, :2].max(0)) / 2 - f * 0.051, f, (u.min(0) + u.max(0)) / 2))
    out, used, backs = [], set(), set()
    tree = cKDTree([p[0] for p in P]) if P else None
    for i, (c, f, _) in enumerate(P):                 # the front was written first
        j = next((j for j in tree.query_ball_point(c, 0.05) if j > i and P[j][1] @ f < -0.99), None)
        if j is not None and i not in used:
            used.add(j), backs.add(i)
    for i, (c, f, u) in enumerate(P):
        if i in used:
            continue
        t = np.array([f[1], -f[0]])
        pair = next((j for j in range(len(P)) if j > i and j not in used and P[j][1] @ f > 0.999
                     and abs(np.hypot(*(P[j][0] - c)) - POSTER[0] - 2 * FRAME - 0.3) < 0.05), None)
        two = [i] if pair is None else sorted((i, pair), key=lambda j: P[j][0] @ t)
        used.update(two)
        out.append(Spot((np.mean([P[j][0] for j in two], 0), t, f, len(two), [P[j][2] for j in two])))
        out[-1].back = i in backs
    return out, names


def _poster_parts(data, name):
    """[(material, V, T counter-clockwise, U with v up)] of a board shape, .dae or .cdae."""
    if name.endswith(".cdae"):
        import cdae
        d = cdae.decode(data)
        out = []
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            I = a["indices"].astype(np.int64)
            for st, cnt, k in a["primitives"]:
                U = a["tverts"].astype(float) * (1, -1) + (0, 1)
                out.append((d["materials"][int(k) & cdae.PRIM_MATERIAL_MASK]["name"], a["verts"].astype(float),
                            I[st:st + cnt].reshape(-1, 3)[:, ::-1], U))
        return out
    import optimize_level
    V, _, U, _, parts, _ = optimize_level.parse(data.decode("utf-8"))
    out = []
    for mat, ix in parts:
        out.append((mat, V[ix[:, 0]], np.arange(len(ix)).reshape(-1, 3), U[ix[:, 2]]))
    return out


def tiles_of(spots, ground, names=None, roads=None, sheet_h=4096):
    """{tile: catene.Shape} of the boards; spots: [(centre, t, f, boards, [(u0, v0, u1, v1)])]; roads: (axes, their tree),
    for the boards with a road behind them, which get posters on both sides."""
    metal, sheet = ((names or {}).get(m, m) for m in ("mp_cart_metal", "mp_cart_poster"))
    tiles = {}
    bw = POSTER[0] + 2 * FRAME
    for c, t, f, nb, uvs in spots:
        key = (int(math.floor(c[0] / TILE)), int(math.floor(c[1] / TILE)))
        S = tiles.get(key)
        if S is None:
            S = tiles[key] = catene.Shape(((key[0] + 0.5) * TILE, (key[1] + 0.5) * TILE, 0.0))
        back = roads is not None and road_behind(c, f, ground(*c), *roads)
        for b in range(nb):
            bc = c + t * ((b - (nb - 1) / 2) * (bw + 0.3))
            pl_ = [bc - t * (bw / 2 - 0.25), bc + t * (bw / 2 - 0.25)]
            gs = [ground(*p) for p in pl_]
            z0 = max(gs) + FOOT
            z1 = z0 + POSTER[1]
            # the frame: a slab 10 cm deep, the poster on its face towards the road
            S.box(metal, bc, t, bw, 0.1, z0 - FRAME, z1 + FRAME, FRAME_COL)
            for p, g in zip(pl_, gs):
                S.box(metal, p - f * 0.1, t, 0.1, 0.1, g - 0.3, z0 - FRAME, POST_COL, skip=("-z",))
            # a viewer on the road looks along -f: his right is (-f_y, f_x), and right x up = f (the quad's normal)
            for g, uv in ((f, uvs[b]), *([(-f, other_poster(uvs[b], sheet_h))] if back else [])):
                right = np.array([-g[1], g[0]])
                fc = bc + g * 0.051
                pa, pb = fc - right * POSTER[0] / 2, fc + right * POSTER[0] / 2
                u0, v0, u1, v1 = uv
                S.quad(sheet, [np.r_[pa, z0], np.r_[pb, z0], np.r_[pb, z1], np.r_[pa, z1]],
                       [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (255, 255, 255))
    return tiles


def shape_files(lv, tiles, compiled=False, old=None):
    """({file: bytes}, rows) of the tiles. old: {shape file: row} of the level, whose rows are kept."""
    files, objs = {}, []
    with tempfile.TemporaryDirectory(prefix="magliaso_cartelloni_") as tmp:
        for key, S in sorted(tiles.items()):
            rel = f"{D}/cart_{key[0]:+03d}_{key[1]:+03d}" + (".cdae" if compiled else ".dae")
            path = os.path.join(tmp, "m.dae")
            S.builder().write_dae(path, name="cartelloni", origin=(0, 0, 0), detail=2)
            with open(path, "rb") as h:
                data = h.read()
            if compiled:
                import dae2cdae
                data = dae2cdae.compile_bytes(data)
            files[f"{lv}/{rel}"] = data
            ob = bng.tsstatic(f"/{lv}/{rel}", tuple(S.o), collision=True)
            # the same id at every run: a second one writes the same file
            ob["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{lv}/{rel}"))
            if old and f"{lv}/{rel}" in old:
                ob = {**old[f"{lv}/{rel}"], "position": ob["position"]}
            ob["__parent"] = GROUP
            objs.append(ob)
    return files, objs


def lines(rows):
    return ("\n".join(json.dumps(x, separators=(",", ":")) for x in rows) + "\n").encode("utf-8")


def _done(rep, report, t0):
    rep["seconds"] = round(time.time() - t0)
    print("cartelloni:", rep, flush=True)
    if report:
        with open(report, "w") as h:
            json.dump(rep, h, indent=1)
    return rep


def check(zi, lv, L, ground, spots):
    """[(place, why)] of the boards that stand badly, and what stands round all of them."""
    A = Around(zi, lv, [s[0] for s in spots], ground, L)
    return [A.faults(c, t, f, board_width(nb)) for c, t, f, nb, _ in spots], A


def correct(zi, lv, root, report, t0, write=True):
    """The boards a level has: the bad ones moved or taken away."""
    L = ls.LevelShapes(zi, lv)
    ground = ca.pc.Ground(root, lv)
    spots, names = spots_there(zi, L)
    why, A = check(zi, lv, L, ground, spots)
    at = lambda c: [round(float(v), 1) for v in c]
    rep = {"spots": len(spots), "boards": sum(s[3] for s in spots), "bad": sum(map(bool, why)), "moved": [], "dropped": []}
    if not write:
        rep["bad_places"] = [{"at": at(s[0]), "boards": s[3], "why": w} for s, w in zip(spots, why) if w]
        return _done(rep, report, t0)
    if not rep["bad"]:
        return _done(rep, report, t0)
    new = [None if w else s for s, w in zip(spots, why)]
    for i, (s, w) in enumerate(zip(spots, why)):
        if not w:
            continue
        for nb in range(s[3], 0, -1):
            r = A.place(s[0], nb, [(o[0], o[2]) for o in new if o is not None])
            if r is not None and not in_square(r[0], LEVEL_NAME):
                new[i] = (*r[:3], nb, s[4][:nb])
                rep["moved"].append({"from": at(s[0]), "to": at(r[0]), "boards": [s[3], nb], "why": w})
                break
        else:
            rep["dropped"].append({"at": at(s[0]), "boards": s[3], "why": w})
    new = [s for s in new if s is not None]
    rep["spots_after"], rep["boards_after"] = len(new), sum(s[3] for s in new)
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    rows = ls.read_rows(zi, gi)
    old = {o["shapeName"].lstrip("/"): o for o in rows if o.get("shapeName")}
    half = np.array([CELL[0] / 2 / (4 * CELL[0]), 0.0])       # the poster's place on the sheet, from its middle
    sheet_h = sheet_height(zi, lv)
    half[1] = CELL[1] / 2 / sheet_h
    cells = [(c, t, f, nb, [(*(u - half), *(u + half)) for u in us]) for c, t, f, nb, us in new]
    files, objs = shape_files(lv, tiles_of(cells, ground, names, (A.ax, A.tree), sheet_h), any(n.endswith(".cdae") for n in old), old)
    out = {n: None for n in old if n in zi.NameToInfo and n not in files}
    out.update(files)
    out[gi] = lines(objs) if objs else b""
    ls.write_files(zi, out)
    return _done(rep, report, t0)


def sheet_height(zi, lv):
    """px, the height of the posters' sheet of a level."""
    from PIL import Image
    n = next(n for n in zi.NameToInfo if n.startswith(f"{lv}/{D}/t_cart_posters") and n.endswith(".png"))
    with Image.open(zi.path(n)) as im:
        return im.size[1] * 4 * CELL[0] / im.size[0]


def cartelloni_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:
        return correct(zi, lv, root, report, t0)
    if ZONE:
        import zone_data
        pts = zone_data.billboards()
        if not pts:
            print("cartelloni: no billboard of Mapillary in the zone (dati/ticino_mly.json.gz, mly_points.py --ticino)",
                  flush=True)
            return 0
    elif not os.path.exists(POINTS):
        print("cartelloni: no", POINTS, "(run mly_points.py), nothing done", flush=True)
        return 0
    else:
        pts = json.load(open(POINTS))
    # Mapillary's object--billboard is empty here: every ad is an object--sign--advertisement, which also takes
    # the shop signs on facades. A free-standing board is one whose point lies FREE_M from any wall.
    P = np.array([[o["x"], o["y"]] for o in pts if o["v"] in ("billboard", "advertisement")], float).reshape(-1, 2)
    rep = {"mapillary_points": len(P), "groups": 0, "boards": 0, "skipped_far": 0, "skipped_no_room": 0}
    blds = catene.buildings(zi, lv)
    wpts = np.concatenate([b[1][:, :2] for b in blds]) if blds else np.zeros((0, 2))
    if len(wpts) and len(P):
        dw, _ = cKDTree(wpts).query(P)
        rep["on_facades"] = int((dw < FREE_M).sum())
        P = P[dw >= FREE_M]
    del blds, wpts
    ground = ca.pc.Ground(root, lv)
    posts = posters()
    A = Atlas()
    for img, _ in posts:
        A.add(img)
    atlas = A.image()
    where = groups(P)
    G = Around(zi, lv, [c for c, _ in where], ground)
    rng = np.random.default_rng(1221)
    spots = []
    for c0, cnt in where:
        rep["groups"] += 1
        nb = 2 if cnt >= 2 else 1
        r = G.place(c0, nb)
        if r is None and nb == 2:
            nb = 1
            r = G.place(c0, nb)
        if r is None:
            d, _ = G.tree.query(c0)
            rep["skipped_far" if d > SNAP else "skipped_no_room"] += 1
            continue
        if in_square(r[0], LEVEL_NAME):
            rep["skipped_square"] = rep.get("skipped_square", 0) + 1
            continue
        spots.append((cnt, nb, r))
    kept = thin([(r[0], r[2], cnt) for cnt, _, r in spots])
    rep["spots"], rep["too_dense"] = len(kept), len(spots) - len(kept)
    boards = []
    for _, nb, (c, t, f, width) in (spots[i] for i in kept):
        rep.setdefault("where", []).append([round(float(c[0]), 1), round(float(c[1]), 1), round(float(f[0]), 3),
                                            round(float(f[1]), 3), nb])
        boards.append((c, t, f, nb, [A.uv(int(rng.integers(len(posts)))) for _ in range(nb)]))
        rep["boards"] += nb
    new_files, objs = shape_files(lv, tiles_of(boards, ground, None, (G.ax, G.tree), A.H))
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="magliaso_cartelloni_") as tmp:
        for fn, im in (("t_cart_posters.png", atlas), ("t_cart_white.png", Image.new("RGB", (16, 16), (255,) * 3))):
            ap = os.path.join(tmp, fn)
            im.save(ap)
            with open(ap, "rb") as h:
                new_files[f"{lv}/{D}/{fn}"] = h.read()
        mf = os.path.join(tmp, "m.json")
        bng.write_materials(mf, materials(D))
        with open(mf, "rb") as h:
            new_files[f"{lv}/{D}/{GROUP}.materials.json"] = h.read()
    grp = f"{lv}/main/MissionGroup/props/items.level.json"
    gitems = [g for g in pl.read_items(zi, grp) if g.get("name") != GROUP]
    gitems.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[grp] = lines(gitems)
    new_files[gi] = lines(objs)
    ls.write_files(zi, new_files)
    return _done(rep, report, t0)


def ai_axes(zi, lv):
    f = f"{lv}/main/MissionGroup/AIRoads/items.level.json"
    ax = axes(ls.read_rows(zi, f)) if f in zi.NameToInfo else np.zeros((0, 7))
    return ax, cKDTree(ax[:, :2] if len(ax) else np.full((1, 2), 1e9))


def poster_backs(root, zi, lv, write=True):
    """The boards of a finished level with a road behind them get posters on that side too, in the compiled shapes as they
    are (the slicer has cut them: nothing else changes); how many boards lacked them."""
    import cdae
    shapes = [s for s in ls.LevelShapes(zi, lv).shapes if s.group == f"props/{GROUP}" and s.file.endswith(".cdae")]
    if not shapes:
        return 0
    ground, roads = ca.pc.Ground(root, lv), ai_axes(zi, lv)
    sheet_h = sheet_height(zi, lv) if write else 4096
    total, files = 0, {}
    for s in shapes:
        d = cdae.decode(zi.read(s.file))
        fine = {id(m) for m in cdae.finest_meshes(d)}
        hit = False
        for m in d["meshes"]:
            if m["type"] != 0 or not m["verts"][0]:
                continue
            a = cdae.mesh_arrays(m)
            I = a["indices"].astype(np.int64)
            rows, new_i, new_v = [], [], []
            nv, at = len(a["verts"]), 0
            for st, cnt, k in a["primitives"]:
                T = I[st:st + cnt]
                if ls.plain(d["materials"][int(k) & cdae.PRIM_MATERIAL_MASK]["name"]) == "mp_cart_poster":
                    Q = T.reshape(-1, 6)                                     # two triangles a poster
                    W = s.world(a["verts"].astype(float)[Q.ravel()]).reshape(-1, 6, 3)
                    N = a["norms"][Q[:, 0], :2].astype(float)
                    N = s.world(np.c_[N, np.zeros(len(N))])[:, :2] - s.world(np.zeros((1, 3)))[:, :2]
                    N /= np.hypot(*N.T)[:, None]
                    C = (W[:, :, :2].min(1) + W[:, :, :2].max(1)) / 2 - N * 0.051
                    for q, c, f in zip(Q, C, N):
                        if any(np.hypot(*(c - c2)) < 0.05 and f @ f2 < -0.99 for c2, f2 in zip(C, N)) \
                                or not road_behind(c, f, ground(*c), *roads):
                            continue
                        total += id(m) in fine
                        ids, inv = np.unique(q, return_inverse=True)
                        T = np.concatenate([T, nv + len(new_v) + inv.reshape(-1, 3)[:, ::-1].ravel()])
                        new_v += [(int(i), q) for i in ids]
                rows.append((at, len(T), int(k)))
                new_i.append(T)
                at += len(T)
            if not new_v:
                continue
            hit = True
            ids = np.array([i for i, _ in new_v])
            V, U, N, G = (np.concatenate([a[v], a[v][ids]]).copy() for v in ("verts", "tverts", "norms", "tangents"))
            V[nv:] -= N[nv:] * 0.102
            N[nv:] *= -1
            G[nv:, :3] *= -1                                                 # the lettering runs the other way, its up stays
            for j, (i, q) in enumerate(new_v):
                u = a["tverts"][q].astype(float)
                (u0, w0), (u1, w1) = u.min(0), u.max(0)                      # w = 1 - v
                to = other_poster((u0, 1 - w1, u1, 1 - w0), sheet_h)
                U[nv + j] = (to[2] - (a["tverts"][i, 0] - u0) / (u1 - u0) * (to[2] - to[0]),
                             1 - to[3] + (a["tverts"][i, 1] - w0) / (w1 - w0) * (to[3] - to[1]))
            for v, x in (("verts", V), ("tverts", U), ("norms", N), ("tangents", G)):
                m[v] = (len(x), m[v][1], x.astype("<f4").tobytes())
            for v in ("tverts2", "colors", "encodedNorms"):
                n, e, data = m[v]
                if n == nv:
                    x = np.frombuffer(data, np.uint8).reshape(nv, e)
                    m[v] = (nv + len(ids), e, np.concatenate([x, x[ids]]).tobytes())
            new_i = np.concatenate(new_i)
            m["indices"] = (len(new_i), m["indices"][1], new_i.astype("<u4").tobytes())
            m["primitives"] = (len(rows), m["primitives"][1], np.array(rows, "<i4").tobytes())
            m["vertsPerFrame"] = nv + len(ids)
        if hit and write:
            files[s.file] = cdae.encode_raw(d)
    if files:
        ls.write_files(zi, files)
    return total


def poster_names_step(root, report=None):
    """The posters of a finished level drawn again with the names of today, and on both sides of the boards between two
    roads (poster_backs); no board moves. In a zone the picture and its
    material carry the hash of their content (zone_names.py: the region takes a name once for all zones), so both get a new one,
    in the shapes too. Idempotent."""
    import hashlib
    import zone_names
    zi = bng.LevelFiles(root)
    base = f"levels/{LEVEL_NAME}/{D}/"
    have = sorted(n for n in zi.NameToInfo if n.startswith(base + "t_cart_posters"))
    if not have:
        print("poster_names: no billboard here", flush=True)
        return 0
    if len(have) != 1 or not have[0].endswith(".png"):
        raise ValueError(f"poster_names: the posters are {have}: run it before textures_dds, on a level with one picture")
    A = Atlas()
    for img, _ in posters():
        A.add(img)
    buf = io.BytesIO()
    A.image().save(buf, "PNG")
    data = buf.getvalue()
    backs = poster_backs(root, zi, f"levels/{LEVEL_NAME}")
    if zi.read(have[0]) == data:
        print("poster_names: %d boards got a poster on the back, else nothing to do" % backs, flush=True)
        return backs
    if "__" not in os.path.basename(have[0]):
        ls.write_files(zi, {have[0]: data})
    else:
        mf = base + f"{GROUP}.materials.json"
        text = zi.read(mf).decode("utf-8")
        h = hashlib.sha1(data).hexdigest()[:8]
        pic = f"{base}t_cart_posters__{h}.png"
        names = {m: f"mp_cart_poster__{h}" for m in json.loads(text) if m.startswith("mp_cart_poster__")}
        text = text.replace(os.path.basename(have[0]), os.path.basename(pic))
        for a, b in names.items():
            text = text.replace(a, b)
        for n in zi.NameToInfo:
            if n.startswith(base) and n.endswith((".cdae", ".dae")):
                zone_names.rename_shape((zi.path(n), names))
        ls.write_files(zi, {pic: data, mf: text.encode("utf-8"), have[0]: None})
    print("poster_names: %d posters drawn again, %d boards got one on the back" % (len(A.cells), backs), flush=True)
    return len(A.cells) + backs


def faults(root):
    """{"near_brand_boards": the billboards whose posters are not today's (up to v3.8 every one copied a real chain),
    "blank_boards": those that show a blank back to a road}; only reads."""
    from PIL import Image
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    pics = sorted(n for n in zi.NameToInfo if n.startswith(f"{lv}/{D}/t_cart_posters"))
    out = {"near_brand_boards": 0, "blank_boards": 0}
    if not pics:
        return out
    out["blank_boards"] = poster_backs(root, zi, lv, write=False)
    A = Atlas()
    for img, _ in posters():
        A.add(img)
    small = [np.asarray(im.convert("RGB").resize((256, 256), Image.BOX), float)
             for im in (A.image(), *(Image.open(io.BytesIO(zi.read(n))) for n in pics))]
    if not all(np.abs(b - small[0]).mean() < 4.0 for b in small[1:]):      # a .dds is not the same to the last bit
        out["near_brand_boards"] = sum(s[3] for s in spots_there(zi, ls.LevelShapes(zi, lv))[0])
    return out


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    metal = bng.material("mp_cart_metal", color_map=f"{L}/t_cart_white.png", roughness=0.5, vert_color=True,
                         ground_type="METAL")
    poster_ = bng.material("mp_cart_poster", color_map=f"{L}/t_cart_posters.png", roughness=0.6, vert_color=True,
                           ground_type="METAL")
    return [metal, poster_]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) < len(sys.argv) - 1:
        correct(bng.LevelFiles(args[0]), f"levels/{LEVEL_NAME}", args[0], args[1] if len(args) > 1 else None, time.time(), write=False)
    else:
        cartelloni_step(*args[:2])
