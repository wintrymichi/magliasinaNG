"""The south portal of the Gotthard road tunnel at Airolo (step "airolo", group airolo_portale): the folded concrete roof
with its two raised wings, the leaning side walls, the beam, the fin between the two mouths, the signals and the boards.
Looks and plan from free photos and swisstopo's orthophoto (docs/airolo_foto.md).

The tunnel's own shape (step tunnels) stays whole: its fronts are measured in the level (mouths()), the portal stands
2-5 m before them and hides them. The frame: s along the front (from south-west to north-east, to the right for who drives
in), n out of the mountain towards the driver, z absolute; the origin is FRONT.
"""
import json
import math
import os

import airolo_kit as ak
import bng
import cdae
import gottardo_kit as gk
import numpy as np
import optimize_level
import shapely
from config import LEVEL_NAME
from gottardo_kit import METAL, SMOOTH, hue
from shapely.geometry import Polygon, box
from stazioni_kit import Side, pl, rect

FRONT = (-21700.0, 59200.0)
T = np.array([0.51, 0.86]) / math.hypot(0.51, 0.86)
N = np.array([T[1], -T[0]])
BETON = "mp_kit_beton"
TINTA = "mp_kit_tinta"                      # the pictures again, in the colour of the vertices (shutters)
gk.MEAN.setdefault(BETON, (193.0, 191.0, 186.0))
gk.TILE.setdefault(BETON, 4.0)
GREY, DARK, STEEL = (172, 166, 154), (112, 108, 101), (52, 56, 58)
AHEAD = 3.6              # m from the front of the foremost mouth to the edge of the roof
DEEP = 13.0              # m the wings reach back
RED, GREEN = (255, 40, 36), (40, 255, 170)


def sn(P):
    d = np.asarray(P, float)[..., :2] - FRONT
    return np.stack([d @ T, d @ N], -1)


def mouths(root):
    """The two fronts of the level: [{s0, s1 (the opening), a, b (the whole block), n (its outer face), z0 (road), z1 (crown), top}],
    in the order of s. Read from the shapes' faces of the material mp_tunnel_portal."""
    out = []
    lv = os.path.join(root, "levels", LEVEL_NAME)
    f = os.path.join(lv, "main", "MissionGroup", "tunnels", "items.level.json")
    if not os.path.isfile(f):
        return out
    for ln in open(f, encoding="utf-8"):
        o = json.loads(ln) if ln.strip() else {}
        name = o.get("shapeName", "")
        path = os.path.join(root, *name.lstrip("/").split("/"))
        if o.get("class") != "TSStatic" or "_col." in name or "/tunnel" not in name or not os.path.isfile(path):
            continue
        pos = np.array(o.get("position", (0, 0, 0)), float)
        V = [v + pos for v in _front_vertices(path)]
        V = np.concatenate(V) if V else np.zeros((0, 3))
        V = V[np.hypot(V[:, 0] + 21700, V[:, 1] - 59237) < 32]
        if len(V) < 12:
            continue
        q = np.c_[sn(V), V[:, 2]]
        top, low = q[:, 2].max(), q[:, 2].min()
        arc = q[(q[:, 2] > low + 3.2) & (q[:, 2] < top - 1.0)]    # the arch, over the straight foot of the opening
        arc = arc[arc[:, 1] > (arc[:, 1].min() + arc[:, 1].max()) / 2]
        n = float(arc[:, 1].max())
        face = q[abs(q[:, 1] - n) < 0.8]
        road = np.unique(np.round(q[(q[:, 2] > low + 0.3) & (q[:, 2] < low + 1.5), 2], 1))
        out.append({"s0": float(arc[:, 0].min()) - 0.15, "s1": float(arc[:, 0].max()) + 0.15, "a": float(face[:, 0].min()), "b": float(face[:, 0].max()),
                    "n": n, "z0": float(road[0]) if len(road) else float(low) + 0.6, "z1": float(arc[:, 2].max()), "top": float(top)})
    return sorted(out, key=lambda r: r["s0"])


def _front_vertices(path):
    if path.endswith(".cdae"):
        with open(path, "rb") as f:
            d = cdae.decode(f.read())
        want = {i for i, m in enumerate(d["materials"]) if m["name"].startswith("mp_tunnel_portal")}
        for m in cdae.finest_meshes(d):
            a = cdae.mesh_arrays(m)
            ix = a["indices"].astype(np.int64)
            for s, c, f in a["primitives"]:
                if not f & cdae.PRIM_NO_MATERIAL and f & cdae.PRIM_MATERIAL_MASK in want:
                    yield a["verts"][np.unique(ix[s:s + c])].astype(float)
    else:
        with open(path, encoding="utf-8") as f:
            V, _, _, _, parts, _ = optimize_level.parse(f.read())
        for mat, ix in parts:
            if mat.startswith("mp_tunnel_portal"):
                yield V[np.unique(ix[:, 0])]


class Portale(ak.Casa):
    """Everything from the slope to the edge of the roof. MOUTHS is set by the step before it builds."""
    MOUTHS = ()
    ZLO, ZHI = 1143.0, 1156.0

    def __init__(self):
        o = np.array(FRONT) - ak.ORIGIN
        self.S = Side(o, o + 60 * T)                              # s, z; out = n
        self.X = Side(o, o + 60 * N)                              # n, z; out = -s

    def sn(self, s, n):
        return tuple(self.S.uv(s, n))

    def outline(self):
        """The stone walls round the old fin and before the slope go."""
        return Polygon([self.sn(*p) for p in ((9.0, -31.0), (9.0, -7.5), (56.0, -7.5), (56.0, -31.0))])

    def solid(self, geom, n0, n1, col, mat=BETON, m=None, back=True):
        m = m or self.m
        self.S.plate(m, geom, col, n0, n1, mat, 4.0)
        if back:
            r = Side(self.S.b, self.S.a)
            r.panel(m, mat, shapely.affinity.affine_transform(geom, [-1, 0, 0, 1, self.S.L, 0]), col, -n0, 4.0)

    def cross(self, geom, s0, s1, col, mat=BETON):
        """A piece whose outline (n, z) runs from s0 to s1."""
        self.X.plate(self.m, geom, col, -s1, -s0, mat, 4.0)
        r = Side(self.X.b, self.X.a)
        r.panel(self.m, mat, shapely.affinity.affine_transform(geom, [-1, 0, 0, 1, self.X.L, 0]), col, s1, 4.0)

    def draw(self, m, d, A):
        L, R = self.MOUTHS
        c = hue(BETON, GREY)
        dk = hue(BETON, DARK)
        F = max(L["n"], R["n"]) + AHEAD
        B = F - 2.0                                               # the beam and the pillars stand back under the roof
        zt = max(L["top"], R["top"]) + 0.14
        zu = zt - 0.46
        zb = min(max(L["z1"], R["z1"]) + 0.04, zt - 1.75)          # under the beam
        zg = min(L["z0"], R["z0"]) - 1.2
        road = min(L["z0"], R["z0"])
        l0, l1 = L["s0"] - 1.75, L["s0"] - 0.15                   # the left pillar's inner edge: foot, head
        r0, r1 = R["s1"] + 1.75, R["s1"] + 0.15
        mid = (L["b"] + R["a"]) / 2 - 1.7                          # the fin
        w = 1.25
        # the frame of pillars and beam, the pillars go back into the slope
        back = min(L["n"], R["n"]) - 5.0
        for foot, head, q in ((l0, l1, -1), (r0, r1, 1)):
            p = Polygon([(foot, zg), (head, zu), (head + q * w, zu), (foot + q * w, zg)])
            self.solid(p, back, B, c)
            a, b = sorted((foot + q * w * 0.7, foot + q * (w + 5.0)))
            self.solid(box(a, zg, b, road + 1.75), B - 0.75, B - 0.3, c)
        beam = box(l1 - 0.6, zb, r1 + 0.6, zt - 0.95)
        self.solid(beam, B - 0.55, B, c)
        self.S.panel(m, BETON, box(l1, zb, r1, zu), dk, B - 0.6)   # what is seen over it is dark
        # the wall round the two mouths, before the level's own fronts
        for a, b, n in ((L["s1"] + 0.12, (L["b"] + R["a"]) / 2, L["n"]), ((L["b"] + R["a"]) / 2, R["s0"] - 0.12, R["n"])):
            self.solid(box(a, zg, b, zu), n - 0.3, n + 0.07, dk)
        for q in (L, R):                             # over the mouths too: it hides the tunnel's own board
            self.S.panel(m, BETON, box(q["s0"] - 1.6, q["z1"] + 0.1, q["s1"] + 0.2, zu), dk, q["n"] + 0.42)
        # the roof: flat over the mouths, folded up at both ends, a kerb at its edge
        fl, fr = L["s0"] + 1.7, R["s1"] - 1.7
        self.solid(box(fl, zu, fr, zt), min(L["n"], R["n"]) - 6.5, F, c)
        # behind, where the ground falls to the tubes, a wall closes the space under the roof
        nb = min(L["n"], R["n"]) - 6.4
        r = Side(self.S.b, self.S.a)
        r.panel(m, BETON, box(self.S.L - r0, max(L["z1"], R["z1"]) + 0.9, self.S.L - l0, zu), c, -nb)
        r.panel(m, BETON, box(self.S.L - R["s0"] + 0.4, zg, self.S.L - L["s1"] - 0.4, zu), c, -nb)
        for a, q in ((fl, -1), (fr, 1)):
            e = a + q * 5.6
            wing = Polygon([(a, zu), (e, zu + 1.95), (e, zt + 1.85), (a, zt)])
            self.solid(wing, F - DEEP, F, c)
            # the steel bars between the wing and the beam
            zz = lambda s, a=a, q=q: zu + 1.95 * abs(s - a) / 5.6
            for x in np.linspace(a + q * 0.9, l1 - 0.9 if q < 0 else r1 + 0.9, 9):
                for n in (B - 0.3, B - 5.4):
                    self.S.box(d, x - 0.05, x + 0.05, zu - 0.5, zz(x) + 0.02, STEEL, n + 0.09, n - 0.09, METAL)
            x1 = l1 - 1.0 if q < 0 else r1 + 1.0
            for n in (B - 0.3, B - 5.4):
                self.S.box(d, *sorted((a, x1)), zu - 0.52, zu - 0.36, STEEL, n + 0.1, n - 0.1, METAL)
        # the fin: a high sail through the roof, a lower wall beside it down to the ground
        f = [(back, zg), (F + 2.75, zg), (F + 2.75, road + 2.6), (F + 2.35, zt - 1.75), (F - 0.55, zt + 2.35), (F - 1.05, zt + 2.35), (F - 3.4, zt - 0.1), (back, zt - 0.1)]
        self.cross(Polygon(f), mid - 0.4, mid + 0.4, c)
        self.cross(Polygon([(F - 1.0, zg), (F + 6.2, zg), (F + 6.2, road + 0.1), (F + 4.0, road + 2.35), (F - 1.0, road + 2.6)]), mid + 0.4, mid + 1.0, c)
        self.signs(L, R, F, B, zt, zb)
        self.booth(mid + 0.9, F + 9.4)

    def disc(self, s, z, n, r, col, m=None):
        self.S.plate(m or self.d, shapely.Point(s, z).buffer(r, 8), col, n - 0.05, n, METAL)

    def signs(self, L, R, F, B, zt, zb):
        d, A, S = self.d, self.A, self.S
        c = (L["s0"] + L["s1"]) / 2
        z = (zb + zt - 0.95) / 2
        self.disc(c + 1.0, z + 0.12, B + 0.12, 0.62, (212, 40, 42))
        S.fill(d, A, "dist150", shapely.Point(c + 1.0, z + 0.12).buffer(0.61, 8), B + 0.125)
        g = rect(c + 3.55, z - 0.42, 3.4, 1.0)
        S.plate(d, g, (226, 226, 222), B, B + 0.1, METAL)
        S.fill(d, A, "nome", g, B + 0.105)
        # over the lanes and beside the mouth: red to the left, green to the right
        n = L["n"] + 0.62
        q = (L["s1"] - L["s0"]) / 4
        for x, zz, col in ((c - q, L["z1"] - 0.32, RED), (c + q, L["z1"] - 0.32, GREEN), (L["s1"] + 0.95, L["z0"] + 2.7, GREEN), (L["s0"] - 0.75, L["z0"] + 3.2, RED)):
            S.box(d, x - 0.24, x + 0.24, zz - 0.24, zz + 0.24, (22, 23, 24), n, n - 0.25, METAL)
            S.fill(d, A, "luce_r" if col is RED else "luce_v", shapely.Point(x, zz).buffer(0.17, 6), n + 0.01)
        x, zz = L["s1"] + 0.95, L["z0"] + 3.75
        S.box(d, x - 0.5, x + 0.5, zz - 0.5, zz + 0.5, (20, 21, 22), n, n - 0.2, METAL)
        S.fill(d, A, "led80", rect(x, zz - 0.5, 1.0, 1.0), n + 0.01)
        # the second mouth is the depot's: a red and white bar at each side
        for x in (R["s0"] - 0.35, R["s1"] + 0.35):
            for i in range(6):
                S.box(d, x - 0.1, x + 0.1, R["z0"] + i * 0.35, R["z0"] + (i + 1) * 0.35, (206, 44, 40) if i % 2 else (232, 232, 228), R["n"] + 0.2, R["n"] + 0.12, METAL)

    def booth(self, s, n):
        """The control hut before the fin."""
        m, d, A = self.m, self.d, self.A
        o = self.sn(s, n)
        z = self.g(*o)
        q = [self.sn(s + a, n + b) for a, b in ((-1.15, 1.0), (1.15, 1.0), (1.15, -1.0), (-1.15, -1.0))]
        m.prism(METAL, q, z - 0.3, z + 0.14, (120, 122, 122))
        m.prism(METAL, q, z + 0.14, z + 2.62, (196, 142, 66))
        r = [self.sn(s + a, n + b) for a, b in ((-1.28, 1.13), (1.28, 1.13), (1.28, -1.13), (-1.28, -1.13))]
        m.prism(METAL, r, z + 2.62, z + 2.76, (228, 228, 224), bottom=True)
        f = Side(self.sn(s - 1.15, n + 1.0), self.sn(s + 1.15, n + 1.0))
        f.fill(d, A, "guardiola", box(0.25, z + 1.05, 1.35, z + 2.2), 0.03)
        w = Side(self.sn(s - 1.15, n - 1.0), self.sn(s - 1.15, n + 1.0))
        w.fill(d, A, "guardiola", box(0.45, z + 1.05, 1.55, z + 2.2), 0.03)


def beton(rng, n=1024):
    """4 m of concrete cast against boards: boards of 0.125 m side by side, each with its own shade, stains that ran down."""
    from PIL import Image, ImageFilter
    k = 32
    w = n // k
    im = np.empty((n, n), np.float32)
    for i in range(k):
        cut = int(rng.integers(0, n))
        im[:, i * w:(i + 1) * w] = 196 + rng.normal(0, 7)
        im[cut:cut + n // 2, i * w:(i + 1) * w] += rng.normal(0, 4)
        im[:, i * w:i * w + 2] -= 17
        im[cut:cut + 3, i * w:(i + 1) * w] -= 14
    small = lambda a, b: np.asarray(Image.fromarray((rng.random((a, b)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) - 128
    im += small(5, 90) * 0.10 + small(9, 9) * 0.14 + rng.normal(0, 3, (n, n))
    for z in (0, n // 2):                                        # the joint of each lift, the holes of its ties
        im[z:z + 4] -= 26
    for z in (n // 4, 3 * n // 4):
        for x in range(w * 4, n, w * 8):
            im[z - 4:z + 4, x - 4:x + 4] -= 60
    rgb = np.stack([im + 2, im, im - 5], -1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def materials(group, rel):
    return gk.materials(group, rel) + [bng.material(f"mp_{group}_beton", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_beton.png",
                                                    roughness=0.9, vert_color=True, ground_type="ASPHALT"),
                                        bng.material(f"mp_{group}_tinta", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_atlas.png",
                                                     roughness=0.6, vert_color=True, ground_type="METAL")]


__all__ = ["Portale", "mouths", "beton", "materials", "BETON", "TINTA", "pl", "SMOOTH"]
