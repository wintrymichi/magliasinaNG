"""The lake promenade of Lugano from free photos and the orthophoto (2026-12-23, michi: "sul lungo lago ci sono gli
alberi"): the pollarded trees in rows from the LAC to the Rivetta Tell, the cast iron railing along the quay, the lamps
with three globes, the red benches, the blue fountain of Piazza Manzoni, the one of Piazza Rezzonico, the red pedal boats.

Photos (draft release foto-lugano, never in git): Wikimedia Commons "Lugano - img 47971" (railing), "Lakefront Lugano
2017-05-29 13.01.17" (lamp, benches), "Pedalos am Lago di Lugano", "Lake Lugano in Lugano city 16", "Riva Giocondo
Albertolli, Lugano (2017)". Trees: counted on SWISSIMAGE (swisstopo).

QUAY is the edge of the level's own quay (the crest of its terrain, jetties and spits taken off, smoothed), so that the railing
stands on the stone also where the survey's edge and the picture differ by 2-3 m. The rows of trees are given as distances
from it, as on the picture; a tree that would stand on a carriageway of the level moves towards the lake or is left out,
and so is one where a tree of the level already stands.
"""
import glob, json, math, os
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, MultiPoint, Point, Polygon
import bng
import case_kit as kit
import facciate as fc
from breno import Frame, Ground
from config import LEVEL_NAME

QUAY = (
    (6234.2, 905.2), (6244.9, 912.3), (6246.9, 914.4), (6247.9, 916.0), (6248.6, 918.7), (6252.9, 940.1), (6253.7, 945.9),
    (6253.3, 951.4), (6252.0, 956.9), (6241.9, 979.7), (6240.4, 983.7), (6238.9, 992.7), (6237.3, 999.7), (6236.7, 1004.9),
    (6236.8, 1019.1), (6238.3, 1027.2), (6238.7, 1038.0), (6240.9, 1048.0), (6241.1, 1053.7), (6240.9, 1057.0),
    (6240.4, 1059.4), (6236.7, 1067.9), (6236.3, 1070.1), (6236.3, 1073.4), (6237.6, 1083.4), (6237.7, 1097.3),
    (6239.0, 1108.3), (6239.1, 1121.2), (6240.5, 1131.3), (6240.8, 1144.2), (6242.2, 1153.2), (6242.8, 1162.1),
    (6244.1, 1170.1), (6246.6, 1182.0), (6248.5, 1188.8), (6286.6, 1297.4), (6288.5, 1301.0), (6293.8, 1308.4),
    (6297.7, 1316.5), (6304.2, 1324.3), (6310.1, 1333.5), (6313.1, 1336.4), (6322.8, 1343.4), (6325.6, 1344.3),
    (6331.5, 1345.0), (6334.4, 1346.1), (6360.8, 1362.3), (6363.5, 1363.1), (6369.3, 1363.6), (6371.2, 1364.3),
    (6373.5, 1366.5), (6376.9, 1372.6), (6380.2, 1376.4), (6384.0, 1379.5), (6388.7, 1382.8), (6402.5, 1390.6),
    (6404.7, 1392.9), (6407.0, 1397.5), (6408.9, 1399.8), (6411.4, 1401.2), (6419.2, 1403.3), (6422.9, 1405.2),
    (6437.7, 1415.7), (6447.6, 1424.0), (6450.0, 1425.5), (6453.4, 1427.0), (6457.0, 1427.9), (6459.8, 1428.2),
    (6473.7, 1427.5), (6489.8, 1428.8), (6514.6, 1432.6), (6580.6, 1444.1), (6617.0, 1450.0), (6620.7, 1449.7),
    (6622.3, 1449.0), (6623.8, 1447.9), (6625.4, 1445.6), (6629.0, 1438.5), (6631.2, 1436.1), (6634.2, 1434.7),
    (6638.5, 1434.6), (6652.3, 1437.2), (6663.9, 1440.5), (6675.6, 1443.0), (6683.3, 1445.0), (6686.1, 1446.3),
    (6688.4, 1448.0), (6693.9, 1454.9),
)
LAKE = 270.48
IRON, POST = (44, 46, 48), (70, 74, 78)
RED, STEEL = (206, 58, 52), (150, 154, 158)
# (from y or x, to, axis, distance from the quay, spacing, height, phase): the rows, along the quay
ROWS = (
    (1071, 1166, "y", 3.2, 5.4, 5.4, 0.0), (1071, 1166, "y", 7.0, 5.4, 5.4, 0.5),
    (1166, 1292, "y", 3.4, 6.6, 7.2, 0.3), (1170, 1292, "y", 7.0, 9.5, 6.4, 0.7),
    (6290, 6313, "x", 6.5, 5.6, 6.2, 0.0), (6313, 6374, "x", 3.6, 6.2, 7.0, 0.4),
    (6377, 6444, "x", 7.2, 5.5, 5.6, 0.0), (6377, 6444, "x", 12.0, 5.5, 5.6, 0.5),
    (6464, 6618, "x", 3.0, 5.4, 5.4, 0.2), (6464, 6618, "x", 6.6, 5.4, 5.4, 0.7),
)
# single trees: x, y, height, model (0 round, 1 broad)
SINGLE = (
    # the ring of planes of the Rivetta Tell
    *[(x, y, 8.6, 1) for x, y in ((6625.6, 1451.6), (6634, 1455), (6641, 1456), (6652, 1456.4), (6659, 1457.4), (6666, 1459),
                                  (6672, 1460.4), (6629, 1445), (6632, 1437.5), (6640, 1437), (6648, 1439), (6660, 1440),
                                  (6671.4, 1443.6), (6680, 1448), (6686, 1449.6), (6685.6, 1454.6))],
    # the square on the lake side of Via Nassa
    *[(x, y, 5.6, 0) for x, y in ((6218, 1176), (6224.2, 1174.4), (6213.6, 1170.8), (6226.6, 1167.8), (6211.8, 1166.8), (6210.8, 1162.6),
                                  (6210.6, 1158), (6223.2, 1155.8), (6212.8, 1152.6), (6219.8, 1150.6))],
    # the six round trees before the Hotel Palace
    *[(x, y, 5.2, 0) for x, y in ((6204.9, 1022.6), (6207.9, 1018.7), (6207.9, 1014.7), (6205.4, 999), (6205.4, 994.4), (6207.5, 990.5))],
    # east of the town hall and round Piazza Manzoni
    (6386.4, 1422, 6.4, 0), (6377.6, 1417, 6.4, 0), (6381.6, 1410, 6.4, 0), (6409.6, 1452, 8, 1), (6406, 1444, 7, 0),
    (6476, 1449, 13, 1), (6481, 1461, 8, 0),
    # the umbrella pines of Piazza Rezzonico
    (6322.8, 1392.6, 13, 1), (6294.3, 1372, 12, 1), (6340.9, 1378.4, 13, 1), (6304.6, 1356.4, 11, 1), (6317.6, 1363, 11, 1),
)
MODEL = ("holm_oak", 11.93), ("tree_beech_small_d", 11.71)
SHAPES = {"holm_oak": "/levels/italy/art/shapes/trees/trees_italy/holm_oak.dae",
          "tree_beech_small_d": "/levels/east_coast_usa/art/shapes/trees/trees_beech/tree_beech_small_d.dae"}
# trees the level has inside the walls of the town hall and of the Hotel Palace
WRONG = ((6350.9, 1394.0), (6357.3, 1396.6), (6199.5, 998.3), (6199.5, 995.3), (6199.5, 1009.2), (6199.5, 990.3), (6199.4, 1027.2))
GAPS = ((6242.7, 983.8, 14), (6318.0, 1340.0, 5), (6452.0, 1428.2, 9), (6519.5, 1435.0, 4))     # landing stages: no railing
FOUNTAIN = (6427.0, 1449.0, 7.4)
BASIN = (6321.4, 1371.4, 2.6)
PEDALOS = ((6296.6, 1290.0, 0.5), (6300.8, 1294.4, 0.5), (6305.4, 1298.2, 0.7), (6310.4, 1302.6, 0.8), (6402.6, 1391.0, 1.1),
           (6409.4, 1395.4, 1.1), (6416.0, 1398.6, 1.1), (6614.4, 1441.6, 2.5), (6616.4, 1437.4, 2.5), (6619.0, 1433.4, 2.4),
           (6621.6, 1429.4, 2.4), (6612.0, 1434.6, 2.5), (6616.0, 1427.6, 2.4))
BENCH_EVERY, LAMP_EVERY, PANEL = 10.8, 27.0, 2.4

_line = LineString(QUAY)


class Smooth:
    """Stands in for the random generator of Mesh.blob: a plain ball instead of a lumpy shrub."""

    @staticmethod
    def standard_normal(size):
        return np.zeros(size)

    @staticmethod
    def random():
        return 0.5


def _at(s, off):
    """The point `off` m inland of the quay at arc length s, and the direction along it (the lake on the right)."""
    p, q = np.array(_line.interpolate(max(0, s - 0.6)).coords[0]), np.array(_line.interpolate(s + 0.6).coords[0])
    t = (q - p) / np.hypot(*(q - p))
    return (p + q) / 2 + off * np.array([-t[1], t[0]]), t


def _span(a, b, axis):
    """Arc lengths of the stretch whose x (or y) runs from a to b."""
    k = 0 if axis == "x" else 1
    s = [i for i in np.arange(0, _line.length, 0.5) if a <= _line.interpolate(i).coords[0][k] <= b]
    return min(s), max(s)


# ------------------------------------------------------------------ trees
def carriageways(root):
    """The level's roads for cars as polygons a tree keeps clear of."""
    out = []
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "AIRoads", "items.level.json")
    for l in open(f):
        n = json.loads(l).get("nodes") if l.strip() else None
        if n and n[0][3] >= 5.5:
            out.append(LineString([p[:2] for p in n]).buffer(n[0][3] / 2 + 0.9) if len(n) > 1 else Point(n[0][:2]).buffer(4))
    return out


def tree_plan(roads):
    """[(x, y, height, model)] of the trees to plant."""
    zone = MultiPoint(QUAY).buffer(60)
    roads = [r for r in roads if r.intersects(zone)]
    out = []
    for a, b, axis, off, step, h, phase in ROWS:
        s0, s1 = _span(a, b, axis)
        for i in range(int((s1 - s0) / step)):
            for o in np.arange(off, 2.0, -0.8):
                p, _ = _at(s0 + (i + phase) * step, o)
                if not any(r.contains(Point(p)) for r in roads):
                    if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 3.0 for q in out):
                        out.append((float(p[0]), float(p[1]), h, 1 if h > 7 else 0))
                    break
    for x, y, h, m in SINGLE:
        if not any(r.contains(Point(x, y)) for r in roads):
            out.append((x, y, h, m))
    return out


def plant(root, plan=None):
    """Write the trees into the forest files; returns how many. New files replace the old ones (never written in place).
    plan: (x, y, height, index of MODEL) of each; without it the trees of the promenade."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    g = Ground(root, f"levels/{LEVEL_NAME}")
    rng = np.random.default_rng(1928)
    have, rows = [], {}
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        if "guardrail" in t:
            continue
        L = [l for l in open(f).read().splitlines() if l.strip()]
        P = [json.loads(l)["pos"] for l in L]
        keep = [l for l, p in zip(L, P) if all(math.hypot(p[0] - x, p[1] - y) > 0.6 for x, y in WRONG)]
        rows[t] = [keep, len(keep) != len(L)]
        if t.startswith(("tree_", "holm", "cypress_tree", "palm")):
            have += [p[:2] for p in P]
    have = np.array(have).reshape(-1, 2)
    n = 0
    for x, y, h, m in plan or tree_plan(carriageways(root)):
        if len(have) and np.hypot(have[:, 0] - x, have[:, 1] - y).min() < 3.0:
            continue
        z = g(x, y)
        if z < LAKE + 0.9:
            continue
        t, mh = MODEL[m]
        r = rows.setdefault(t, [[], True])
        r[1] = True
        r[0].append(json.dumps({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(z - 0.1, 3)],
                                "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * math.pi)),
                                "scale": round(h / mh * rng.uniform(0.93, 1.07), 4), "type": t}, separators=(",", ":")))
        n += 1
    for t, (L, changed) in rows.items():
        if changed:
            _replace(os.path.join(lvl, "forest", f"{t}.forest4.json"), "\n".join(L) + "\n")
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    new = {t: {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(), "radius": 0.5, "shapeFile": p}
           for t, p in SHAPES.items() if t not in managed}
    if new:
        _replace(md, json.dumps({**managed, **new}, indent=1))
    return n


def _replace(path, text):
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def red_benches(root):
    """Take the level's wooden benches off the quay: the red ones of the photos stand there."""
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "props", "osm", "furniture", "items.level.json")
    if not os.path.exists(f):
        return 0
    L = [l for l in open(f).read().splitlines() if l.strip()]
    lo, hi = _span(1071, 1300, "y")[0], _span(6464, 6618, "x")[1]

    def on_quay(o):
        if "bench" not in o.get("shapeName", ""):
            return False
        p = Point(o["position"][:2])
        return p.distance(_line) < 6 and lo < _line.project(p) < hi
    keep = [l for l in L if not on_quay(json.loads(l))]
    if len(keep) != len(L):
        _replace(f, "\n".join(keep) + "\n")
    return len(L) - len(keep)


# ------------------------------------------------------------------ the pieces
def lamp(d, x, y, z):
    """Cast iron, 6 m: a foot, a fluted post, three globes under curled arms."""
    P = lambda a, b, h: np.array([x + a, y + b, z + h])
    for h0, h1, r in ((-0.2, 0.12, 0.24), (0.12, 0.75, 0.15), (0.75, 0.85, 0.19), (0.85, 3.3, 0.085), (3.3, 3.4, 0.12), (3.4, 4.75, 0.06),
                      (4.75, 5.0, 0.13)):
        d.tube("mp_kit_metal", [P(0, 0, h0), P(0, 0, h1)], r, POST, k=8)
    t = np.array(_tangent(x, y))
    n = np.array([-t[1], t[0]])
    for e, h, r in ((t, 5.0, 0.95), (-t, 5.0, 0.95), (n * 0, 5.75, 0.0)):
        c = [P(*(e * r * k), h + dz) for k, dz in ((0.1, 0), (0.45, 0.0), (0.7, 0.32), (0.95, 0.36), (1.0, 0.2))] if r else [P(0, 0, 5.0), P(0, 0, h)]
        d.tube("mp_kit_metal", c, 0.03, POST, k=5)
        top = c[-1]
        d.tube("mp_kit_metal", [top - (0, 0, 0.02), top - (0, 0, 0.14)], 0.1, POST, k=6)
        d.blob("mp_kit_globo", top - (0, 0, 0.31) if r else top + (0, 0, 0.2), (0.2, 0.2, 0.2), (250, 248, 238), Smooth(), k=8)


def _tangent(x, y):
    return _at(_line.project(Point(x, y)), 0)[1]


def bench(d, F, z):
    """The red bench of the town: slats on bent steel tubes. F: u along the bench, v the way it looks."""
    B = lambda *a: d.box("mp_kit_stone", *a[:6], a[6], 2.0)
    F0, d.F = d.F, F
    for v in (0.02, 0.15, 0.28, 0.41):
        B(-1.0, 1.0, v, v + 0.1, z + 0.42, z + 0.45, RED)
    for k in range(4):
        B(-1.0, 1.0, -0.06 - k * 0.035, -0.02 - k * 0.035, z + 0.55 + k * 0.115, z + 0.64 + k * 0.115, RED)
    for u in (-0.75, 0.75):
        for c in ([(0.5, 0.0), (0.44, 0.42), (0.0, 0.41), (-0.18, 1.0)], [(0.5, 0.0), (-0.2, 0.0), (0.02, 0.41)]):
            d.tube("mp_kit_metal", [F.W(u, v, z + h + 0.02) for v, h in c], 0.02, STEEL, k=5)
    d.F = F0


def pedalo(d, x, y, a):
    """Two white floats, the red body like a little car, seats."""
    F0, d.F = d.F, Frame((x, y), (x + math.cos(a), y + math.sin(a)))
    z = LAKE
    for v in (-0.72, 0.42):
        d.box("mp_kit_stone", -1.5, 1.4, v, v + 0.34, z - 0.1, z + 0.22, (232, 232, 228), 2.0)
        d.box("mp_kit_stone", 1.4, 1.75, v + 0.08, v + 0.26, z, z + 0.24, (232, 232, 228), 2.0)
    d.box("mp_kit_stone", -1.2, 1.2, -0.5, 0.5, z + 0.2, z + 0.32, (196, 196, 192), 2.0)
    d.blob("mp_kit_stone", d.F.W(0.85, 0, z + 0.45), (0.62, 0.62, 0.32), (204, 28, 36), Smooth(), k=8)
    d.blob("mp_kit_stone", d.F.W(-1.05, 0, z + 0.42), (0.42, 0.5, 0.3), (204, 28, 36), Smooth(), k=8)
    for v in (-0.62, 0.52):
        d.box("mp_kit_stone", -0.95, 0.9, v, v + 0.1, z + 0.3, z + 0.62, (204, 28, 36), 2.0)
    for v in (-0.45, 0.05):
        d.box("mp_kit_stone", -0.55, -0.1, v, v + 0.4, z + 0.32, z + 0.48, (238, 236, 230), 2.0)
        d.box("mp_kit_stone", -0.65, -0.5, v, v + 0.4, z + 0.32, z + 0.86, (238, 236, 230), 2.0)
    d.F = F0


def basin(m, d, x, y, r, g, rim=0.5):
    """A round pool: white kerb, blue bottom with the water over it, bronze in the middle."""
    z = max(g(x + r * math.cos(a), y + r * math.sin(a)) for a in np.arange(0, 6.3, 0.5))
    lo = min(g(x + r * math.cos(a), y + r * math.sin(a)) for a in np.arange(0, 6.3, 0.5))
    ring = lambda q: [(x + q * math.cos(a), y + q * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 37)[:-1]]
    F0, G = m.F, Frame((0, 0), (1, 0))
    m.F = d.F = G
    uv = lambda P: [tuple(np.ravel(G.uv(np.array([p[0], p[1], 0.0])))) for p in P]
    A, B = uv(ring(r)), uv(ring(r - 0.45))
    m.ring("mp_kit_sasso", A, lo - 0.4, z + rim, (226, 226, 222), 2.0)
    m.ring("mp_kit_sasso", B[::-1], z - 0.1, z + rim, (90, 170, 210), 2.0)
    for i in range(36):
        j = (i + 1) % 36
        q = [G.W(*A[i], z + rim), G.W(*A[j], z + rim), G.W(*B[j], z + rim), G.W(*B[i], z + rim)]
        m.quad("mp_kit_sasso", q, (0, 0, 1), [(0, 0), (1, 0), (1, 1), (0, 1)], (236, 236, 232))
    m.poly_flat("mp_kit_acqua", B, z + rim - 0.16, True, (92, 184, 226), 2.0)
    rng = np.random.default_rng(7)
    k = r / 7.4
    for i in range(7 if r > 4 else 1):
        a, q = i * 0.9, (0.0 if i == 0 else 1.7 * k)
        c = np.array([x + q * math.cos(a), y + q * math.sin(a), z + rim])
        d.blob("mp_kit_stone", c + (0, 0, 0.25), (0.6 * k + 0.1, 0.6 * k + 0.1, 0.4), (74, 84, 78), rng, k=7)
        d.tube("mp_kit_metal", [c, c + (0, 0, 1.2 * k + 0.5)], 0.06, (70, 78, 74), k=6)
        d.blob("mp_kit_stone", c + (0, 0, 1.2 * k + 0.6), (0.34 * k + 0.08,) * 2 + (0.12,), (226, 240, 246), rng, k=7)
    m.F = d.F = F0


class Riva:
    """All along the quay. Nothing of the level is cut (an empty outline)."""
    F = Frame((6240.0, 1070.0), (6241.0, 1070.0))
    KEEP_WALLS = True
    ZLO, ZHI = 0.0, 0.1

    def outline(self):
        return Polygon([(u - 190, v + 200) for u, v in ((0, 0), (0.01, 0), (0, 0.01))])

    def build(self, A, g):
        m, d = self.m, self.d
        s0, s1 = _span(1071, 1166, "y")[0], _span(6464, 6624, "x")[1]
        gap = lambda p: any(math.hypot(p[0] - x, p[1] - y) < r for x, y, r in GAPS)
        n = int((s1 - s0) / PANEL)
        for i in range(n):
            (p, _), (q, _) = _at(s0 + i * PANEL, 0.35), _at(s0 + (i + 1) * PANEL, 0.35)
            if gap((p + q) / 2):
                continue
            z = max(g(*_at(s0 + (i + k) * PANEL, o)[0]) for k in (0, 1) for o in (0.45, 0.9, 1.4))
            if z < LAKE + 0.8:                               # a slipway
                continue
            F = Frame(tuple(p), tuple(q))
            L = float(np.hypot(*(q - p)))
            m.F = d.F = F
            m.box("mp_kit_metal", 0, L, -0.035, 0.035, z + 0.98, z + 1.05, IRON, 2.0)
            m.box("mp_kit_metal", -0.04, 0.04, -0.04, 0.04, z - 0.6, z + 1.0, IRON, 2.0)
            d.picture("mp_kit_ferro", L / 2, 0.0, z + 0.04, L, 0.96, "+v", A, "ringhiera", off=0.0)
        m.F = d.F = self.F
        lo, hi = _span(1071, 1300, "y")[0], _span(6464, 6618, "x")[1]
        roads = carriageways(self.root)
        free = lambda p: not any(r.contains(Point(p)) for r in roads) and g(*p) > LAKE + 0.9
        for s in np.arange(lo + 2.7, hi, BENCH_EVERY):
            p, t = _at(s, 1.9)
            if free(p) and not gap(p):
                bench(d, Frame(tuple(p), tuple(p - t)), g(*p))
        for s in np.arange(lo + 8.1, hi, LAMP_EVERY):
            p, t = _at(s, 4.9)
            if free(p):
                lamp(d, p[0], p[1], g(*p))
        for x, y, a in PEDALOS:                              # out from the shore until the water is deep enough
            n = -_at(_line.project(Point(x, y)), 1.0)[0] + _at(_line.project(Point(x, y)), 0.0)[0]
            for k in np.arange(0, 20, 0.5):
                if max(g(x + n[0] * k + i, y + n[1] * k + j) for i in (-1.8, 0, 1.8) for j in (-1.8, 0, 1.8)) < LAKE - 0.2:
                    pedalo(d, x + n[0] * k, y + n[1] * k, a)
                    break
        basin(m, d, *FOUNTAIN, g)
        basin(m, d, *BASIN, g, rim=0.7)


def railing_picture(w=420, h=168):
    """One panel of the railing: two bars, a ring with a lily, fleurs over it, twisted stays to rosettes."""
    im = Image.new("RGBA", (w, h), IRON + (0,))
    d = ImageDraw.Draw(im)
    c = IRON + (255,)
    y1 = int(h * 0.36)
    d.rectangle([0, 0, w, 7], fill=c)
    d.rectangle([0, y1 - 4, w, y1 + 4], fill=c)
    d.rectangle([0, h - 12, w, h - 5], fill=c)
    for cx in (w // 4, 3 * w // 4):
        r = 40
        cy = (y1 + h - 8) // 2
        d.ellipse([cx - r - 8, cy - r, cx + r + 8, cy + r], outline=c, width=8)
        d.line([(cx, cy - 22), (cx, cy + 26)], fill=c, width=7)
        d.arc([cx - 24, cy - 14, cx, cy + 14], 160, 360, fill=c, width=6)
        d.arc([cx, cy - 14, cx + 24, cy + 14], 180, 20, fill=c, width=6)
        d.line([(cx, 8), (cx, y1)], fill=c, width=8)
        d.arc([cx - 42, 14, cx - 2, 46], 150, 400, fill=c, width=7)
        d.arc([cx + 2, 14, cx + 42, 46], 140, 30, fill=c, width=7)
        for s in (-1, 1):
            x = cx + s * 80
            d.line([(x, y1), (cx + s * 36, cy - 18)], fill=c, width=6)
            d.line([(x, y1), (x, h - 8)], fill=c, width=6)
            d.ellipse([x - 11, y1 - 11, x + 11, y1 + 11], fill=c)
    d.rectangle([0, 0, 7, h], fill=c)
    return im


def textures():
    rng = np.random.default_rng(1928)
    A = kit.dr.Atlas(1024)
    A.put("ringhiera", railing_picture())
    f = fc.files(rng)
    f.pop("bugnato"), f.pop("fiori")
    return f, A


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    keep = [m for m in fc.materials(group, rel) if m["name"].rsplit("_", 1)[1] not in ("bugnato", "fiori")]
    return keep + [bng.material(f"mp_{group}_globo", color_map=t + "white.png", roughness=0.25, vert_color=True, ground_type="METAL"),
                   bng.material(f"mp_{group}_acqua", color_map=t + "white.png", roughness=0.08, vert_color=True, ground_type="ASPHALT")]


def lago_step(root, report=None):
    if os.path.exists(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", "lugano_lago")):
        print("lugano_lago: the level has it already, nothing done", flush=True)
        return 0
    Riva.root = root
    kit.run_step("lugano_lago", (Riva,), textures, root, report, origin_z=272.0, near=0.0, mats=materials)
    print(f"lugano_lago: {plant(root)} trees planted, {red_benches(root)} wooden benches replaced", flush=True)
    return 0
