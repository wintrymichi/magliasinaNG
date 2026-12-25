"""The lake front of Ascona itself, by hand from free photos, the orthophoto and the heights of the survey (2026-12-26): the
quay with its rubble wall and its granite slabs from the promontory to the landing by the castle, the row of round planes,
benches and lamps along it, the terraces of the restaurants with their umbrellas, tables and plants.

QUAY is the crest of the survey's ground model (0.5 m); the ground of the level falls away 3-5 m before it, in teeth. The slabs
lie W m wide over that edge, level with the ground behind them, and have collision. The trees stand where the height model of
the survey shows them. Trees, benches, lamps, tables, chairs and pots are the game's own models, as forest items; the
umbrellas are drawn here, for their colours. The lane of the AI cars along the houses (ROAD_FREE m) stays empty.
"""
import glob, json, math, os
import numpy as np
from shapely.geometry import LineString, Point, box
import bng
import case_kit as kit
import facciate as fc
import lugano_lago as ll
from breno import Frame, Ground
from config import LEVEL_NAME
from lugano_lago import _replace

QUAY = ((-8129.0, 17913.4), (-8116.7, 17905.1), (-8108.2, 17899.7), (-8100.0, 17894.2), (-8091.8, 17888.5), (-8083.4, 17883.0), (-8078.6, 17879.6),
        (-8071.6, 17874.6), (-8058.9, 17865.9), (-8046.4, 17857.3), (-8034.1, 17849.0), (-8021.7, 17840.5), (-8009.5, 17832.3),
        (-7997.4, 17823.7), (-7986.0, 17816.2), (-7977.9, 17810.2), (-7969.8, 17804.0), (-7962.4, 17797.3), (-7954.8, 17790.7),
        (-7946.7, 17783.9), (-7939.2, 17777.2), (-7934.6, 17773.4))
W, STEP, FOOT = 8.0, 3.0, 192.6
# the quay of the boat harbour, before the houses at the west end: x, y, height of its slabs (the survey's), HW m wide
HARBOUR, HW = ((-8224.0, 17979.3, 195.75), (-8218.0, 17975.6, 195.75), (-8210.5, 17970.9, 195.95), (-8200.5, 17964.8, 195.98), (-8186.4, 17956.2, 195.95)), 4.6
OVER, RAMP = 0.13, 1.2    # m: the paving of the level lies up to 0.1 m over its ground; the slabs run out in a ramp behind
SLAB, COPING, STONEWORK = (196, 194, 188), (208, 206, 200), "mp_wall_stone"
PLANES = ((-8198.5, 17966, 7.5), (-8186, 17958, 7.5), (-8177, 17941, 7.5), (-8165, 17940, 7.5), (-8157, 17934, 7.5), (-8174, 17933, 7.5),
          (-8169, 17928, 7.0), (-8164, 17924, 7.0), (-8157, 17919, 7.0), (-8138, 17916, 7.5), (-8143, 17909, 7.0), (-8132, 17910, 7.5),
          (-8136, 17903, 7.0), (-8121, 17912, 7.5), (-8113, 17905, 7.5), (-8092, 17893, 7.5), (-8081, 17886, 7.5), (-8064, 17871.5, 5.5),
          (-8054, 17866, 7.5), (-8046, 17859, 5.5), (-8037, 17853, 7.5), (-8028, 17847, 5.5), (-8018, 17840, 7.5), (-8009, 17835, 5.5),
          (-7999, 17828, 7.5), (-7989, 17821, 7.5), (-7981, 17815, 7.5), (-7973, 17808, 7.5), (-7964, 17801, 8.0), (-7955, 17794, 8.0),
          (-7946, 17787, 8.0), (-7939, 17780, 8.0), (-7932, 17773, 8.0))
PALMS = ((-8262, 17969, 9.5), (-8249, 17972, 8.0), (-7892.5, 17767.5, 6.0), (-7888.5, 17763.5, 6.5), (-7883.5, 17758.5, 6.0), (-7898.0, 17771.5, 5.0))
PLANE, PALM = ("tree_beech_small_d", 11.71), ("fanpalm_short", 10.61)
WHITE, GREEN, YELLOW, ORANGE, SAND, DARK = (240, 238, 230), (52, 112, 58), (240, 200, 70), (226, 110, 44), (222, 206, 170), (54, 56, 58)
# terraces: the front's ends (the outside on the left), the rows' distances from the wall, the umbrellas' colours, chairs or not
TERRACES = (
    ((-8172.5, 17969.0), (-8185.0, 17976.4), (2.0, 4.4), (WHITE,)), ((-8150.0, 17953.4), (-8165.4, 17964.8), (4.6, 7.0), (SAND, WHITE)),
    ((-8105.5, 17924.4), (-8127.0, 17937.4), (4.4,), (WHITE,)), ((-8076.9, 17911.4), (-8102.0, 17922.6), (4.6, 7.0), (DARK, WHITE)),
    ((-8062.0, 17899.6), (-8076.4, 17911.6), (5.0, 7.6), (WHITE, YELLOW)), ((-8042.6, 17884.4), (-8061.4, 17898.9), (5.0, 7.6), (WHITE,)),
    ((-8019.0, 17868.8), (-8041.8, 17883.0), (4.6, 7.0), (YELLOW, WHITE)), ((-7961.0, 17821.6), (-7974.6, 17835.2), (4.4, 6.6), (GREEN,)),
    ((-7943.8, 17808.3), (-7959.8, 17820.6), (4.6, 6.4), (WHITE, GREEN)),
)
# the same between the planes, as stretches of the quay (from x, to x), the distance from the crest
LAKE_SIDE = ((-8078, -8030, 4.2, (WHITE,)), (-7996, -7966, 4.0, (GREEN,)), (-7962, -7936, 4.0, (WHITE, DARK)))
UMB = 2.9
BENCH_EVERY, LAMP_EVERY = 9.5, 24.0
IT = "/levels/italy/art/shapes/"
PROPS = {"prop_italy_clutter_round_mtable": IT + "buildings/italy_clutter_round_mtable.DAE",
         "prop_italy_clutter_metal_chair": IT + "buildings/italy_clutter_metal_chair.DAE",
         "prop_italy_city_tree_pot_wplant": IT + "buildings/italy_city_tree_pot_wplant.dae",
         "prop_italy_light_single": IT + "buildings/italy_light_single.dae",
         "prop_clutter_city_bench_wood": "/levels/east_coast_usa/art/shapes/clutter/clutter_city_bench_wood.dae",
         "tree_beech_small_d": ll.SHAPES["tree_beech_small_d"], "fanpalm_short": IT + "trees/trees_italy/fanpalm_short.dae"}
_line = LineString(QUAY)
_harbour = LineString([p[:2] for p in HARBOUR])


def at(s, off, line=_line):
    """The point off m inland of the crest at arc length s, and the direction along it (eastwards, the lake on the right)."""
    p, q = (np.array(line.interpolate(min(max(k, 0.0), line.length)).coords[0]) for k in (s - 1.0, s + 1.0))
    t = (q - p) / np.hypot(*(q - p))
    return np.array(line.interpolate(s).coords[0]) + off * np.array([-t[1], t[0]]), t


def deck(g):
    """[(arc length, height)] of the slabs: OVER the highest ground under them, smoothed along the quay."""
    S = np.linspace(0, _line.length, int(_line.length / STEP) + 1)
    z = np.array([max(g(*at(s, o)[0]) for o in np.arange(0.0, W + 0.1, 1.0)) for s in S])
    k = np.pad(z, 2, "edge")
    return S, np.maximum(z, np.mean([k[i:len(z) + i] for i in range(5)], 0)) + OVER


def spots(roads, g):
    """[(x, y, colour, angle)] of the umbrellas."""
    out = []
    free = lambda p, r: not any(d.distance(Point(p)) < r for d in roads)
    for a, b, offs, cols in TERRACES:
        a, b = np.array(a), np.array(b)
        L = np.hypot(*(b - a))
        t = (b - a) / L
        n = np.array([-t[1], t[0]])
        k = max(1, int(L / 3.15))
        for j, v in enumerate(offs):
            for i in range(k):
                p = a + t * (i + 0.5) * L / k + n * v
                if free(p, UMB / 2 + 0.1):
                    out.append((p[0], p[1], cols[(i // 3 + j) % len(cols)], math.atan2(t[1], t[0])))
    for x0, x1, off, cols in LAKE_SIDE:
        s = [q for q in np.arange(0, _line.length, 0.5) if x0 <= _line.interpolate(q).x <= x1]
        for i, q in enumerate(np.arange(min(s), max(s), 3.6)):
            p, t = at(q, off)
            if free(p, UMB / 2 + 0.1) and all(math.hypot(p[0] - x, p[1] - y) > 2.4 for x, y, _ in PLANES):
                out.append((p[0], p[1], cols[(i // 3) % len(cols)], math.atan2(t[1], t[0])))
    keep = []
    for p in out:
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 2.6 for q in keep):
            keep.append(p)
    return keep


def umbrella(d, x, y, z, a, col):
    """A square market umbrella: pole, four sails, a valance, a foot."""
    F0, d.F = d.F, Frame((x, y), (x + math.cos(a), y + math.sin(a)))
    r, h0, h1 = UMB / 2, 2.35, 2.95
    c = [(-r, -r), (r, -r), (r, r), (-r, r)]
    for i in range(4):
        (u0, v0), (u1, v1) = c[i], c[(i + 1) % 4]
        shade = tuple(int(k * (1.0 if i % 2 else 0.93)) for k in col)
        n = ((v1 - v0) * 0.4, (u0 - u1) * 0.4, UMB)
        d.face("mp_kit_tenda", (u0, v0, z + h0), (u1, v1, z + h0), (0.05 * (u1 + u0), 0.05 * (v1 + v0), z + h1), (0, 0, z + h1), n, shade)
        d.face("mp_kit_tenda", (u0, v0, z + h0 - 0.2), (u1, v1, z + h0 - 0.2), (u1, v1, z + h0), (u0, v0, z + h0), (n[0], n[1], 0), col)
    d.tube("mp_kit_metal", [d.F.W(0, 0, z), d.F.W(0, 0, z + h1 + 0.12)], 0.035, (206, 200, 186), k=5)
    d.box("mp_kit_stone", -0.32, 0.32, -0.32, 0.32, z, z + 0.09, (120, 120, 116), 2.0)
    d.F = F0


def ground(g):
    """The height one stands on: the slabs over the quay, else the ground of the level."""
    S, z = deck(g)
    strip = _line.buffer(W - RAMP, single_sided=True)

    def h(x, y):
        k = g(x, y)
        p = Point(x, y)
        return max(k, float(np.interp(_line.project(p), S, z))) if strip.contains(p) else k
    return h


class Riva:
    """All along the quay. Nothing of the level is cut (an empty outline)."""
    F = Frame((-8060.0, 17880.0), (-8059.0, 17880.0))
    KEEP_WALLS = True
    ZLO, ZHI = 0.0, 0.1

    def outline(self):
        return box(0, 0, 0.01, 0.01)

    def build(self, A, g):
        d = self.d
        self.quay(g, _line, W, *deck(g))
        S = np.linspace(0, _harbour.length, int(_harbour.length / STEP) + 1)
        self.quay(g, _harbour, HW, S, np.interp(S, [_harbour.project(Point(p[:2])) for p in HARBOUR], [p[2] for p in HARBOUR]))
        h = ground(g)
        for x, y, _ in PLANES:                               # the square of earth round each tree
            if _line.distance(Point(x, y)) < W:
                F0, d.F = d.F, Frame((x, y), tuple(np.array([x, y]) + at(_line.project(Point(x, y)), 0)[1]))
                d.box("mp_kit_gravel", -0.75, 0.75, -0.75, 0.75, h(x, y) - 0.1, h(x, y) + 0.015, (128, 112, 92), 1.0)
                d.F = F0
        for x, y, col, a in spots(ll.carriageways(self.root), g):
            umbrella(d, x, y, h(x, y), a, col)

    def quay(self, g, line, wide, S, z):
        """The slabs along `line`, `wide` m to the land side, z high at the arc lengths S, and the wall down into the lake."""
        m = self.m
        P = [[at(s, o, line)[0] for s in S] for o in (0.0, 0.45, wide - RAMP, wide)]
        low = np.minimum(np.array([g(*p) for p in P[3]]) - 0.05, z)
        T3 = lambda p, h: np.array([p[0], p[1], h])
        for i in range(len(S) - 1):
            a, b = z[i], z[i + 1]
            for k, col, mat in ((0, COPING, "mp_kit_sasso"), (1, SLAB, "mp_kit_bugnato"), (2, SLAB, "mp_kit_bugnato")):
                q = [T3(P[k][i], a), T3(P[k][i + 1], b), T3(P[k + 1][i + 1], low[i + 1] if k == 2 else b), T3(P[k + 1][i], low[i] if k == 2 else a)]
                o0, o1 = (0.0, 0.45, wide - RAMP, wide)[k:k + 2]
                m.quad(mat, q, (0, 0, 1), [(S[i] / 2.4, o0 / 2.4), (S[i + 1] / 2.4, o0 / 2.4), (S[i + 1] / 2.4, o1 / 2.4), (S[i] / 2.4, o1 / 2.4)], col)
            t = at((S[i] + S[i + 1]) / 2, 0, line)[1]
            out = np.array([t[1], -t[0], 0.0])
            # the wall down into the lake
            m.quad(STONEWORK, [T3(P[0][i], FOOT), T3(P[0][i + 1], FOOT), T3(P[0][i + 1], b), T3(P[0][i], a)], out,
                   [(S[i] / 2.0, FOOT / 2.0), (S[i + 1] / 2.0, FOOT / 2.0), (S[i + 1] / 2.0, b / 2.0), (S[i] / 2.0, a / 2.0)], (255, 255, 255))
        for i, s in ((0, -1), (len(S) - 1, 1)):              # the two ends
            t = at(S[i], 0, line)[1]
            m.quad(STONEWORK, [T3(P[0][i], FOOT), T3(P[3][i], FOOT), T3(P[3][i], low[i]), T3(P[0][i], z[i])], (*(t * s), 0),
                   [(0, FOOT / 2), (wide / 2, FOOT / 2), (wide / 2, z[i] / 2), (0, z[i] / 2)], (255, 255, 255))


def items(roads, g):
    """[(forest type, x, y, z, angle, scale)] of everything planted or placed."""
    h = ground(g)
    rng = np.random.default_rng(1910)
    free = lambda p, r=0.3: not any(d.distance(Point(p)) < r for d in roads)
    out = [(PLANE[0], x, y, h(x, y) - 0.1, rng.uniform(0, 6.28), k / PLANE[1] * rng.uniform(0.95, 1.05)) for x, y, k in PLANES if free((x, y))]
    out += [(PALM[0], x, y, h(x, y) - 0.1, rng.uniform(0, 6.28), k / PALM[1]) for x, y, k in PALMS if free((x, y))]
    U = spots(roads, g)
    for i, (x, y, _, a) in enumerate(U):
        out.append(("prop_italy_clutter_round_mtable", x + 0.75 * math.cos(a), y + 0.75 * math.sin(a), h(x, y), a, 1.0))
        for k in (0, 1):
            b = a + math.pi / 2 + k * math.pi + rng.uniform(-0.3, 0.3)
            p = (x + 0.75 * math.cos(a) + 0.8 * math.cos(b), y + 0.75 * math.sin(a) + 0.8 * math.sin(b))
            if free(p):
                out.append(("prop_italy_clutter_metal_chair", *p, h(*p), b + math.pi / 2, 1.0))
    trees = [(x, y) for x, y, _ in PLANES]
    clear = lambda p, r: all(math.hypot(p[0] - q[0], p[1] - q[1]) > r for q in trees) and all(math.hypot(p[0] - u[0], p[1] - u[1]) > r + 0.5 for u in U)
    for s in np.arange(4.0, _line.length - 3, BENCH_EVERY):
        for ds in (0.0, 2.0, -2.0, 4.0):
            p, t = at(s + ds, 1.5)
            if clear(p, 1.5) and free(p):
                out.append(("prop_clutter_city_bench_wood", *p, h(*p), math.atan2(t[1], t[0]), 1.0))
                break
    for s in np.arange(10.0, _line.length - 3, LAMP_EVERY):
        for ds in (0.0, 1.5, -1.5, 3.0, -3.0):
            p, t = at(s + ds, 3.0)
            if clear(p, 2.0) and free(p):
                out.append(("prop_italy_light_single", *p, h(*p), math.atan2(-t[0], t[1]), 1.0))
                break
    for a, b, offs, _ in TERRACES:                           # a pot at the ends of each terrace
        a, b = np.array(a), np.array(b)
        t = (b - a) / np.hypot(*(b - a))
        n = np.array([-t[1], t[0]])
        for p in (a + n * offs[0], b + n * offs[0], (a + b) / 2 + n * (offs[-1] + 1.7)):
            if free(p) and all(math.hypot(p[0] - u[0], p[1] - u[1]) > 1.2 for u in U):
                out.append(("prop_italy_city_tree_pot_wplant", *p, h(*p), 0.0, 1.0))
    return out


def place(root):
    """Write the items into the forest files (new files, never written in place). Returns {type: how many}."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    g = Ground(root, f"levels/{LEVEL_NAME}")
    have, big = {}, []
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        P = [json.loads(ln)["pos"][:2] for ln in open(f) if ln.strip()] if t in PROPS or t.startswith(("tree_", "holm", "italy_palm")) else []
        have[t] = P
        if t.startswith(("tree_", "holm", "italy_palm", "fanpalm")):
            big += P
    big = np.array(big).reshape(-1, 2)
    rows, n = {}, {}
    for t, x, y, z, a, k in items(ll.carriageways(root), g):
        near = big if t in (PLANE[0], PALM[0]) else np.array(have.get(t, [])).reshape(-1, 2)
        if len(near) and np.hypot(near[:, 0] - x, near[:, 1] - y).min() < (3.0 if near is big else 1.0):
            continue
        rows.setdefault(t, []).append(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in (x, y, z)], "rotationMatrix": bng.rot_local_x_to(a),
                                                  "scale": round(float(k), 4), "type": t}, separators=(",", ":")))
        n[t] = n.get(t, 0) + 1
    for t, L in rows.items():
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        old = open(f).read() if os.path.exists(f) else ""
        _replace(f, old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(L) + "\n")
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    new = {t: {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(), "radius": 0.5, "shapeFile": PROPS[t]}
           for t in rows if t not in managed}
    if new:
        _replace(md, json.dumps({**managed, **new}, indent=1))
    return n


def textures():
    rng = np.random.default_rng(1910)
    A = kit.dr.Atlas(256)
    A.put("x", kit.Image.new("RGBA", (16, 16), (255, 255, 255, 255)))
    f = fc.files(rng)
    f.pop("fiori")
    return f, A


def materials(group, rel):
    return [m for m in fc.materials(group, rel) if m["name"].rsplit("_", 1)[1] != "fiori"]


def riva_step(root, report=None):
    if os.path.exists(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", "ascona_riva")):
        print("ascona_riva: the level has it already, nothing done", flush=True)
        return 0
    Riva.root = root
    kit.run_step("ascona_riva", (Riva,), textures, root, report, origin_z=196.0, near=0.0, mats=materials)
    print(f"ascona_riva: placed {place(root)}", flush=True)
    return 0
