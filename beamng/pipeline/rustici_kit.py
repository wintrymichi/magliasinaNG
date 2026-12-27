"""A house of the stone villages of Val Verzasca, for Corippo and Sonogno (2026-12-27, michi: "vai falli tutti", number 13 of the
second list; steps "corippo" and "sonogno").

The outline and the roof of every house are the survey's own (airolo_misure.py), as in Airolo and Mogno. By hand come the walls: dry
gneiss (SASSO), gneiss under a thin coat of lime out of which the stones look (RASA), plaster; the small windows, with a white surround
or under a beam, the board doors, the wooden galleries, the slabs that make the ragged edge and the ridge of the roofs, the chimneys.

Every material has a name of its own here: gk.MEAN and gk.TILE are one table for all kits. Every picture is drawn by code; the photos
looked at are named in docs/corippo_sonogno_foto.md.
"""
import math

import airolo_kit as ak
import bng
import cadenazzo_kit as cz
import gottardo_kit as gk
import numpy as np
import pietre
import shapely
from config import LEVEL_NAME
from lavertezzo_kit import lastra
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import LineString, Point, Polygon, box
from stazioni_kit import CUT, METAL, PLASTER, pl, rect

FULL = (255, 255, 255)
SASSO, RASA, LOSE, TAVOLE, LASTRONE, CUBETTI = (f"mp_kit_{k}" for k in ("gneiss", "rasa", "lose", "tavole", "lastrone", "cubetti"))
for _k, _t in ((SASSO, 2.2), (RASA, 2.2), (LOSE, 1.8), (TAVOLE, 2.0), (LASTRONE, 2.0), (CUBETTI, 1.6)):
    gk.TILE[_k], gk.MEAN[_k] = _t, FULL             # the picture times the vertex colour
MATS = {"sasso": SASSO, "rasa": RASA, "intonaco": PLASTER}
WHITE = (234, 231, 222)
WOOD, DARK, RED = (112, 80, 56), (74, 56, 44), (150, 60, 48)
SLAB = (196, 192, 184)


# ------------------------------------------------------------------ pictures
def gneiss(rng, n=1024):
    """2.2 m of dry wall: light grey stones, some of them brown, deep joints."""
    v, e, ids = pietre.secco(rng, n)
    v = v * (0.26 + 0.74 * np.clip(e / 0.42, 0, 1) ** 0.8)
    warm = np.clip(rng.normal(0.1, 0.42, ids.max() + 1), 0, 1.3)[ids][..., None] * np.clip(e, 0.2, 1)[..., None]
    a = v[..., None] * np.array([1.02, 1.0, 0.955]) + warm * np.array([10.0, -2.0, -20.0])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), pietre.normal(np.sqrt(e) * 7 + pietre.cloud(rng, n, (1.4, 10), 0.4), 0.8)


def rasa(rng, n=1024):
    """2.2 m of the same wall under lime: the joints are full, the faces of the larger stones look out."""
    v, e, ids = pietre.secco(rng, n, 210)
    out = np.clip(rng.normal(0.34, 0.3, ids.max() + 1), 0, 0.9)[ids]
    w = np.clip((e - 0.42 - pietre.cloud(rng, n, 14, 0.1)) * 3.2, 0, 1) * out
    lime = 214 + pietre.cloud(rng, n, 70, 4) + pietre.cloud(rng, n, 9, 5) + pietre.cloud(rng, n, 1.3, 5)
    a = lime[..., None] * np.array([1.015, 0.985, 0.93]) * (1 - w[..., None]) + (v * 0.92)[..., None] * np.array([1.02, 1.0, 0.96]) * w[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), pietre.normal(e * 3.2 + pietre.cloud(rng, n, 6, 0.7) + w * pietre.cloud(rng, n, (1.4, 10), 0.6), 0.8)


def lose(rng):
    """1.8 m of a roof of slabs as they are here: brown-grey, lighter lichens."""
    im, nm = pietre.piode(rng)
    a = np.asarray(im, np.float32)
    lich = np.clip(pietre.cloud(rng, 1024, 5, 1.0) - 1.5, 0, 1)[..., None]
    a = a * np.array([1.0, 0.97, 0.91]) * 0.95 + lich * np.array([26.0, 28.0, 18.0])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), nm


def cubetti(rng, n=1024):
    """1.6 m of a square paved with rows of split granite setts."""
    e = np.round(np.linspace(0, n, 14)).astype(int)
    ids, edge = pietre.bricks(rng, n, n, list(np.diff(e)), [118] * 13, 7.0, 0.25)
    v = 176 + rng.normal(0, 12, ids.max() + 1)[ids] + pietre.cloud(rng, n, 2, 8) + pietre.cloud(rng, n, 60, 5)
    return pietre.picture(v * (0.5 + 0.5 * edge), 2.0), pietre.normal(np.sqrt(edge) * 5 + pietre.cloud(rng, n, 3, 0.5), 0.7)


def planks(rng, w, h, base, k=6, bars=(0.16, 0.76), handle=False):
    """A door or a shutter of upright boards on two cross-bars."""
    im = Image.new("RGBA", (w, h), (*(int(c * 0.5) for c in base), 255))
    d = ImageDraw.Draw(im)
    for i in range(k):
        q = rng.normal(0, 7)
        d.rectangle([i * w / k, 0, (i + 1) * w / k - 2, h], fill=tuple(int(np.clip(c + q, 0, 255)) for c in base))
        for _ in range(4):
            x = int(rng.uniform(i * w / k + 1, (i + 1) * w / k - 3))
            d.line([(x, 0), (x, h)], fill=tuple(int(np.clip(c + q - 9, 0, 255)) for c in base))
    for y in bars:
        d.rectangle([2, y * h, w - 3, y * h + h * 0.055], fill=tuple(int(c * 0.76) for c in base))
    if handle:
        d.rectangle([w * 0.84, h * 0.46, w * 0.9, h * 0.56], fill=(38, 38, 40))
    return im


def pictures(P, rng):
    """The windows and doors of the houses."""
    brown, grey = (104, 72, 48), (146, 128, 108)
    P.put("r_fin", cz.finestra(96, 116, rng, frame=brown, leaves=2, curtain=0.2, bar=8))
    P.put("r_fin_b", cz.finestra(96, 116, rng, frame=(226, 222, 212), leaves=2, trans=0.4, bar=8, curtain=0.22))
    P.put("r_fin_v", cz.finestra(96, 116, rng, frame=grey, leaves=2, trans=0.4, bar=8))
    P.put("r_alta", cz.finestra(110, 220, rng, frame=brown, leaves=2, trans=0.3, bar=9, curtain=0.18))
    P.put("r_ampia", cz.finestra(260, 200, rng, frame=(150, 92, 52), leaves=3, trans=0.45, bar=9))
    dark = cz.finestra(80, 80, rng, frame=(40, 36, 32), leaves=1, base=(20, 22, 24), sky=12, bar=4)
    d = ImageDraw.Draw(dark)
    for q in (20, 40, 60):
        d.line([(q, 0), (q, 80)], fill=(74, 62, 54), width=3)
        d.line([(0, q), (80, q)], fill=(74, 62, 54), width=3)
    P.put("r_grata", dark)
    P.put("r_buco", Image.new("RGBA", (24, 24), (22, 20, 19, 255)))
    P.put("r_porta", planks(rng, 110, 210, (112, 80, 56), handle=True))
    P.put("r_porta_v", planks(rng, 110, 210, (92, 80, 70), handle=True))
    P.put("r_porta_n", planks(rng, 110, 210, (62, 50, 42), handle=True))
    P.put("r_scuro", planks(rng, 90, 110, (78, 60, 46), k=5))
    P.put("r_scuro_g", planks(rng, 90, 110, (118, 106, 94), k=5))
    f = Image.new("RGBA", (200, 90), (0, 0, 0, 0))
    k = ImageDraw.Draw(f)
    for n, cols in ((420, ((52, 92, 44), (66, 108, 50), (40, 72, 38))), (60, ((206, 44, 56), (222, 70, 84), (196, 36, 40)))):
        for _ in range(n):
            x, y, r = rng.integers(4, 196), 26 + abs(rng.normal(0, 1)) * 28, rng.integers(3, 6)
            k.ellipse([x - r, y - r, x + r, y + r], fill=(*cols[rng.integers(3)], 255))
    P.put("r_gerani", f)


def madonna(rng, w=190, h=220):
    """A worn fresco: a mother in blue with the child, in an arch of cloud."""
    im = Image.new("RGB", (w, h), (206, 196, 170))
    d = ImageDraw.Draw(im)
    for _ in range(60):
        x, y, q = rng.integers(0, w), rng.integers(0, h), rng.integers(14, 40)
        d.ellipse([x - q, y - q, x + q, y + q], fill=[(214, 204, 178), (190, 200, 206), (222, 206, 164)][rng.integers(3)])
    c = w * 0.5
    d.ellipse([c - 28, 22, c + 28, 78], fill=(226, 200, 120))
    d.polygon([(c - 20, 60), (c + 20, 60), (c + 62, h - 12), (c - 62, h - 12)], fill=(74, 100, 150))
    d.polygon([(c - 10, 72), (c + 14, 72), (c + 26, h - 40), (c - 28, h - 40)], fill=(178, 84, 76))
    d.ellipse([c - 15, 32, c + 15, 72], fill=(74, 100, 150))
    d.ellipse([c - 9, 40, c + 9, 66], fill=(222, 184, 150))
    d.ellipse([c + 14, 92, c + 32, 114], fill=(224, 188, 154))
    d.polygon([(c + 6, 112), (c + 40, 112), (c + 34, 160), (c, 158)], fill=(228, 214, 184))
    return im.filter(ImageFilter.GaussianBlur(1.6)).convert("RGBA")


def files_of(A, rng):
    out = gk.files_of(A, rng)
    out.pop("scaglie")
    for k, f in (("gneiss", gneiss), ("rasa", rasa), ("lose", lose), ("cubetti", cubetti)):
        out[k], out[k + "_nm.normal"] = f(rng)
    out["tavole"], out["lastrone"] = pietre.assi(rng), lastra(rng)
    return out


def materials(group, rel):
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return [x for x in gk.materials(group, rel) if not x["name"].endswith("_scaglie")] + [
        bng.material(f"mp_{group}_{k}", color_map=t(k), normal_map=t(k + "_nm.normal"), roughness=0.9, vert_color=True, ground_type=g)
        for k, g in (("gneiss", "ROCK"), ("rasa", "ROCK"), ("lose", "ROCK"), ("cubetti", "ASPHALT"))] + [
        bng.material(f"mp_{group}_tavole", color_map=t("tavole"), roughness=0.9, vert_color=True, ground_type="WOOD"),
        bng.material(f"mp_{group}_lastrone", color_map=t("lastrone"), roughness=0.88, vert_color=True, ground_type="ROCK")]


# ------------------------------------------------------------------ the roof
class Lose(ak.Tetto):
    """The measured roof with its slabs: a ragged row of them along every free edge, a row on each side of the ridge."""
    REACH = 0.12                           # m: a point so far outside still counts as under the roof (Tetto takes 0.3, and then the
                                           # overhang, which looks 0.25 m out, finds "another roof" there and is never built)

    def z(self, p, default=None):
        q = Point(*p[:2])
        d = [(g.distance(q), -(c[0] * p[0] + c[1] * p[1] + c[2])) for g, c in self.wide]
        if not d or min(d)[0] > self.REACH:
            return ak.Survey.z(self, p, default)
        return max(-z for x, z in d if x <= min(d)[0] + 0.005)

    def slabs(self, m, rng, col, th=0.2):
        at = lambda c, p: c[0] * p[0] + c[1] * p[1] + c[2]
        for a, b, pln in self.loops():
            e = (b - a)[:2]
            L = float(np.hypot(*e))
            if L < 0.35:
                continue
            e = e / L
            o = np.array([e[1], -e[0]])
            mid = (a + b)[:2] / 2
            over = self.reach(mid, o, pln)
            if not over or self.z(mid + 0.25 * o) is not None or self.blocked is not None and self.blocked.contains(Point(*(mid + 0.25 * o))):
                continue
            x = -0.05
            while x < L:
                w = float(rng.uniform(0.35, 0.8))
                x1 = min(x + w, L + 0.05)
                out, up, h = over + rng.uniform(0.0, 0.11), rng.uniform(0.015, 0.05), rng.uniform(0.05, 0.1)
                c = tuple(int(q * k) for q, k in zip(col, [rng.uniform(0.8, 1.08)] * 3))
                c = tuple(min(q, 255) for q in c)
                p, q = a[:2] + e * x, a[:2] + e * x1
                k = [p + o * (over - 0.3), p + o * out, q + o * out, q + o * (over - 0.3)]
                z = [at(pln, y) + up for y in k]
                T = gk.TILE[LASTRONE]
                m.face(LASTRONE, *((*y, v) for y, v in zip(k, z)), (-pln[0], -pln[1], 1), c, T)
                m.face(LASTRONE, (*k[1], z[1] - h), (*k[2], z[2] - h), (*k[2], z[2]), (*k[1], z[1]), (*o, 0), c, T)
                for i, j, s in ((0, 1, -1), (3, 2, 1)):
                    m.face(LASTRONE, (*k[i], z[i] - h), (*k[j], z[j] - h), (*k[j], z[j]), (*k[i], z[i]), (*(s * e), 0), c, T)
                x = x1

    def ridges(self):
        """[(a, b, plane left, plane right)]: the edges, nearly level, from which the roof goes down on both sides."""
        key = lambda p: (round(p[0], 1), round(p[1], 1))
        seen, out = {}, []
        for t, pln in zip(self.T, self.pl):
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                seen.setdefault(tuple(sorted((key(a), key(b)))), []).append((a, b, pln))
        for v in seen.values():
            if len(v) != 2:
                continue
            (a, b, p), (_, _, q) = v
            e = (b - a)[:2]
            L = np.hypot(*e)
            if L < 0.3 or abs(b[2] - a[2]) > 0.25 * L:
                continue
            o = np.array([e[1], -e[0]]) / L                       # out of the first triangle, into the second
            if -(p[:2] @ o) < -0.2 and q[:2] @ o < -0.2 and np.hypot(*p[:2]) < 2 and np.hypot(*q[:2]) < 2:
                out.append((a, b, p, q))
        return out

    def ridge(self, m, rng, col):
        T = gk.TILE[LASTRONE]
        for a, b, p, q in self.ridges():
            e = b - a
            L = float(np.hypot(*e[:2]))
            o = np.array([e[1], -e[0]]) / L
            x = 0.0
            while x < L - 0.05:
                x1 = min(x + float(rng.uniform(0.4, 0.75)), L)
                c = tuple(min(int(v * k), 255) for v, k in zip(col, [rng.uniform(0.82, 1.08)] * 3))
                y0, y1 = a + e * x / L, a + e * x1 / L
                up = rng.uniform(0.05, 0.09)
                for s, pln in ((-1, p), (1, q)):
                    w = 0.3
                    k = pln[:2] @ (s * o) * w
                    r0, r1 = np.array([*(y0[:2] + s * o * w), y0[2] + k]), np.array([*(y1[:2] + s * o * w), y1[2] + k])
                    lift = np.array([0, 0, up])
                    m.face(LASTRONE, y0 + lift, y1 + lift, r1 + lift, r0 + lift, (-pln[0], -pln[1], 1), c, T)
                    m.face(LASTRONE, r0 - lift * 0.5, r1 - lift * 0.5, r1 + lift, r0 + lift, (*(s * o), 0), c, T)
                x = x1


# ------------------------------------------------------------------ a house
class Rustico(ak.Casa):
    """A stone house: N its number; the row of TABLE (or of style()) says how it looks.
    k: sasso / rasa / intonaco; col: the colour of the walls; foot: stone up to so many m over the ground of the front; front: where the
    front looks to (else down the valley); corn: white surrounds; shut: the colour of the open shutters; gal: storeys with a gallery,
    counted from the eaves; galf: its share of the front; rail: "pali" (poles) or "assi" (bars); timp: the gable of boards;
    chim: chimneys; lose: the ragged slabs along the eaves; w, h, passo: the windows and their distance; tin: a roof of metal sheets."""
    TABLE = {}
    WIDE = {}
    OVER = 0.3
    FLOOR = 2.3
    ROOF = (232, 226, 216)

    def __init__(self):
        self.rng = np.random.default_rng(1300 + self.N)
        self.o = {**self.style(self.rng), **self.TABLE.get(self.N, {})}
        super().__init__()
        eaves = self.roof.eaves
        T = self.roof.T[self.roof.T[..., 2].max(1) < self.o.get("tetto", 9e9)]                  # "tetto": what is higher is not its roof
        self.roof = Lose(ak.filled(ak.slopes(T), self.P), self.OVER, self.near)
        self.roof.eaves = eaves

    def style(self, rng):
        k = str(rng.choice(["sasso", "rasa"], p=[0.68, 0.32]))
        return {"k": k, "corn": rng.random() < (0.45 if k == "sasso" else 0.7), "gal": int(rng.random() < 0.25), "chim": 1, "shut": None,
                "timp": rng.random() < 0.1}

    def outline(self):
        """The old house with what the level hangs on it, not the neighbours."""
        o = Polygon(self.P).buffer(self.WIDE.get(self.N, 1.9))
        near = [Polygon(self.V.uv(*q["poly"])) for k, q in self.V.data()["case"].items() if k != str(self.N) and int(k) not in self.V.made]
        near = [q.buffer(0.12) for q in near if q.distance(o) < 1.0]
        return o.difference(shapely.unary_union(near)) if near else o

    # -------------------------------------------------------------- the house
    def draw(self, m, d, A):
        o, P = self.o, gk.ccw(self.P)
        self.P = P
        self.z0 = z0 = self.foot(P)
        self.S = Sd = [s for s in gk.sides(P) if s.L > 0.05]
        self.main = main = self.front(Sd)
        H = [min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92)) for s in Sd if s.L > 2]
        self.eaves = float(np.median([h for h in H if h < 9e8] or [self.roof.T[..., 2].min()]))
        k = o["k"]
        mat = MATS[k]
        f = self.rng.uniform(0.9, 1.0)
        col = o.get("col") or {"sasso": (int(250 * f), int(248 * f), int(242 * f)), "rasa": (int(252 * f), int(250 * f), int(244 * f)), "intonaco": (214, 206, 190)}[k]
        self.col = col
        zf = z0
        foot = o.get("foot", 0.5 if k == "intonaco" else 0.0)
        if foot:
            zf = self.level(main) + foot
        self.galleries = self.plan(main)
        for s in Sd:
            shape = self.roof.under(s, z0)
            if not shape.is_valid:
                shape = shape.buffer(0)
            zones = [(z0, zf, (238, 235, 228), SASSO)] if zf > z0 + 0.05 else []
            top = min(self.roof.near(s, x * s.L) or 9e9 for x in (0.08, 0.92))
            if o.get("timp") and shape.bounds[3] > top + 1.2 and not self.half(s):
                zones.append((top + 0.05, 9999.0, (150, 138, 126), TAVOLE))
            self.wall(m, d, A, s, shape, self.openings(s, shape, s is main), col, mat, zones)
        for s in self.roof.risers():                              # where a roof of the house ends over a lower one
            g = self.roof.between(s)
            if g is not None:
                s.panel(m, mat, g, gk.hue(mat, col), 0.0, gk.TILE[mat])
        if o.get("tin"):
            self.roof.build(m, gk.SHEET, o["tin"], trim=(92, 80, 72), soffit=(96, 74, 56), th=0.08)
        else:
            self.roof.build(m, LOSE, self.ROOF, trim=(92, 88, 80), soffit=(88, 70, 54), th=0.16)
            if o.get("lose", True):
                self.roof.slabs(m, self.rng, SLAB)
            self.roof.ridge(m, self.rng, SLAB)
        self.rafters(Sd)
        self.dormers(m, d, (150, 144, 134))
        for i in range(o.get("chim", 1)):
            self.chimney(i)
        for z in self.galleries:
            self.gallery(main, z)
        self.more(m, d, A)

    def half(self, s):
        """The roof goes one way only over the wall s."""
        a, b, c = (self.roof.near(s, x * s.L) for x in (0.08, 0.92, 0.5))
        return None in (a, b, c) or c < max(a, b) + 0.3

    def foot(self, P, down=0.8):
        q = Polygon(P).exterior
        return min(self.g(*q.interpolate(t, normalized=True).coords[0]) for t in np.linspace(0, 1, 25)) - down

    def level(self, s):
        """The highest ground before the Side s."""
        return max(self.g(*s.uv(x, 0.5)) for x in (min(0.4, s.L / 2), s.L / 2, max(s.L - 0.4, s.L / 2)))

    def front(self, Sd):
        f = self.o.get("front")
        if f is None:                                             # down the slope
            c = np.array(Polygon(self.P).centroid.coords[0])
            a = np.arange(16) * math.pi / 8
            z = [self.g(*(c + 11 * np.array([math.cos(x), math.sin(x)]))) for x in a]
            f = -np.array([np.dot(z, np.cos(a)), np.dot(z, np.sin(a))])
        f = np.asarray(f, float) / max(np.hypot(*f), 1e-6)
        return max(Sd, key=lambda s: min(s.L, 9.0) * max(0.02, s.n @ f + 0.15) * (0.1 + self.free(s)))

    def plan(self, s):
        """The heights of the galleries' floors on the front."""
        out = []
        for i in range(self.o.get("gal", 0)):
            z = self.eaves - 2.15 - i * self.FLOOR
            if z > max(self.g(*s.uv(x * s.L, 0.7)) for x in (0.2, 0.5, 0.8)) + 1.8 and s.L > 2.8:
                out.append(z)
        return out

    def openings(self, s, shape, main):
        """[{g, cell, kind}] of a wall."""
        o, rng = self.o, self.rng
        if s.L < 1.9 or o.get("cieca") or not self.free(s):
            return []
        w, h = o.get("w", 0.62), o.get("h", 0.78)
        if o["k"] == "intonaco":
            w, h = o.get("w", 0.85), o.get("h", 1.1)
        inside = shape.buffer(-0.24)
        gz = lambda x: max(self.g(*s.uv(x + q, 0.4)) for q in (-0.5, 0, 0.5))
        ops = []
        clear = lambda g, r=0.32: inside.contains(g) and not any(g.buffer(r).intersects(q["g"]) for q in ops)
        doors = ["r_porta", "r_porta_n", "r_porta_v"]
        if main or rng.random() < 0.2:
            for x in np.array((0.3, 0.68, 0.5, 0.2, 0.82)) * s.L:
                r = rect(x, gz(x) + 0.08, 0.92, min(1.95, max(1.55, o.get("porta", 1.9))))
                if shape.buffer(-0.12).intersection(r).area > 0.99 * r.area and self.free(s, x):
                    ops.append({"g": r, "cell": doors[rng.integers(3)], "kind": "door"})
                    break
        if main:
            for z in self.galleries:                              # a door on every gallery
                x = s.L * rng.uniform(0.35, 0.65)
                r = rect(x, z + 0.02, 0.85, 1.75)
                if clear(r):
                    ops.append({"g": r, "cell": doors[rng.integers(3)], "kind": "door"})
        top = min(self.roof.near(s, x * s.L) or 9e9 for x in (0.1, 0.9))
        n = max(1, int(s.L / o.get("passo", 2.3)))
        z, row = top - 0.45 - h, 0
        while row < 5:
            for i in range(n):
                x = (i + 0.5) * s.L / n + rng.uniform(-0.2, 0.2) * (o["k"] != "intonaco")
                if z < gz(x) + 0.5 or not self.free(s, x) or rng.random() < (0.22 if main else 0.45):
                    continue
                low = z < gz(x) + 1.9 and o["k"] != "intonaco"
                r = rect(x, z + (0.2 if low else 0.0), *((0.5, 0.5) if low else (w, h)))
                if clear(r):
                    old = rng.random()
                    c = "r_grata" if low else ("r_scuro" if old < 0.12 and not o.get("shut") else ["r_fin", "r_fin", "r_fin_b", "r_fin_v"][rng.integers(4)])
                    ops.append({"g": r, "cell": c, "kind": "low" if low else "win"})
            z -= self.FLOOR if o["k"] != "intonaco" else 2.6
            row += 1
        if shape.bounds[3] > top + 1.3 and not o.get("timp"):     # the opening of the loft
            c = np.array(shape.exterior.coords)
            x = c[int(np.argmax(c[:, 1]))][0]
            for gw, gh, dz in ((0.8, 1.15, 1.75), (0.55, 0.6, 1.15)):
                r = rect(x, shape.bounds[3] - dz, gw, gh)
                if clear(r):
                    ops.append({"g": r, "cell": "r_scuro_g" if rng.random() < 0.5 else "r_fin", "kind": "loft"})
                    break
        return ops

    def wall(self, m, d, A, s, shape, ops, col, mat, zones=()):
        """The wall with its openings: a white surround, or a beam (a slab) over them; sills, shutters, flowers."""
        o, rng = self.o, self.rng
        inside = tuple(int(c * 0.8) for c in (col if mat == PLASTER else (196, 188, 174)))
        gk.wall(m, d, A, s, shape, [(q["g"], q["cell"]) for q in ops], col, mat, reveal=0.2, inside=inside, zones=zones)
        for q in ops:
            x0, z0, x1, z1 = q["g"].bounds
            corn = q.get("corn", o.get("corn")) and q["kind"] != "low"
            if corn:
                b = 0.13
                ring = box(x0 - b, z0 - (b if q["kind"] != "door" else 0), x1 + b, z1 + b).difference(q["g"]).intersection(shape)
                s.plate(d, ring, pl(q.get("ccol") or o.get("ccol") or WHITE), 0.0, 0.02)
            elif rng.random() < 0.75:
                e = 0.2
                stone = rng.random() < 0.35
                g = box(x0 - e, z1, x1 + e, z1 + 0.15).intersection(shape)
                s.plate(d, g, SLAB if stone else (150, 128, 108), -0.05, 0.03, LASTRONE if stone else TAVOLE, 2.0)
            if q["kind"] == "door" and z0 < self.level(s) + 0.6 and rng.random() < o.get("tettuccio", 0.22):
                s.box(m, x0 - 0.25, x1 + 0.25, z1 + 0.2, z1 + 0.27, SLAB, 0.62, -0.05, LASTRONE)      # a slab over the door
            if q["kind"] != "door":
                s.box(d, x0 - 0.1, x1 + 0.1, z0 - 0.06, z0, SLAB, 0.1, -0.12, LASTRONE)
                if q["kind"] == "win" and (q.get("fiori") or rng.random() < o.get("fiori", 0.06)):
                    s.fill(d, A, "r_gerani", box(x0 - 0.08, z0 - 0.08, x1 + 0.08, z0 + 0.3), 0.14, CUT)
            if o.get("shut") and q["kind"] == "win" or q.get("shut"):
                self.shutters(s, q["g"], q.get("shut") or o["shut"], 0.13 if corn else 0.0)

    def shutters(self, s, g, col, frame=0.0):
        x0, z0, x1, z1 = g.bounds
        w = (x1 - x0) / 2
        for a in (x0 - frame - w, x1 + frame):
            if a > 0.03 and a + w < s.L - 0.03:
                s.box(self.d, a, a + w, z0 - 0.02, z1 + 0.02, col, 0.06, 0.02, TAVOLE if col[0] < 140 else METAL)

    def rafters(self, Sd):
        for s in Sd:
            if s.L < 2.5 or not self.free(s):
                continue
            z = [self.roof.near(s, x * s.L) for x in (0.1, 0.5, 0.9)]
            if None in z:
                continue
            if np.ptp(z) > 0.25:                                  # up the gable: the ends of the purlins
                c = np.array(self.roof.under(s, 0.0).exterior.coords)
                xr = c[int(np.argmax(c[:, 1]))][0]
                xs = [x for x in (0.12, xr / 2, xr, (s.L + xr) / 2, s.L - 0.12) if 0.1 < x < s.L - 0.1]
            else:
                xs = np.linspace(0.15, s.L - 0.15, max(2, int(s.L / 1.1) + 1))
            for x in xs:
                zt = (self.roof.near(s, x) or z[1]) - 0.17
                s.box(self.d, x - 0.07, x + 0.07, zt - 0.17, zt, (84, 66, 50), self.OVER - 0.03, 0.0, METAL)

    def chimney(self, i=0):
        """A stack of stones under a slab on four stones, near the ridge."""
        c = np.array(Polygon(self.P).centroid.coords[0])
        e = self.main.n if self.roof.z(c + self.main.n) is not None else self.main.d
        p = c + (self.rng.uniform(0.6, 1.6) * (-1) ** i + (i > 1)) * e + self.rng.uniform(-0.5, 0.5) * np.array([-e[1], e[0]])
        zr = self.roof.z(p)
        if zr is None or not Polygon(self.P).contains(Point(*p)):
            return
        self.stack(p, zr - 0.6, max(zr + 0.95, self.roof.T[..., 2].max() + 0.4), self.rng.uniform(0.55, 0.75))

    def stack(self, p, z0, z1, w=0.65):
        m, lime = self.m, self.rng.random() < 0.55
        r = w / 2
        m.box(RASA if lime else SASSO, p[0] - r, p[0] + r, p[1] - r, p[1] + r, z0, z1, (250, 248, 242), 2.2, skip=("-z",))
        m.box(LASTRONE, p[0] - r - 0.07, p[0] + r + 0.07, p[1] - r - 0.07, p[1] + r + 0.07, z1, z1 + 0.06, SLAB, 2.0)
        for a in (-1, 1):
            for b in (-1, 1):
                q = p + np.array([a, b]) * (r - 0.09)
                self.d.box(LASTRONE, q[0] - 0.08, q[0] + 0.08, q[1] - 0.08, q[1] + 0.08, z1 + 0.06, z1 + 0.26, (170, 164, 154), 2.0, skip=("-z", "+z"))
        m.box(LASTRONE, p[0] - r - 0.13, p[0] + r + 0.13, p[1] - r - 0.13, p[1] + r + 0.13, z1 + 0.26, z1 + 0.33, SLAB, 2.0)

    def gallery(self, s, z, x0=None, x1=None, out=None, posts=None):
        """A wooden gallery before the front: planks on beam ends, posts up to the roof, poles or bars between them."""
        o, m, d = self.o, self.m, self.d
        q = o.get("galf", 0.92)
        x0, x1 = s.L * (1 - q) / 2 if x0 is None else x0, s.L * (1 + q) / 2 if x1 is None else x1
        out = out or o.get("galo", 0.85)
        col = o.get("wood", (178, 154, 134))
        dark = tuple(int(c * 0.5) for c in col)
        s.box(m, x0, x1, z - 0.06, z, col, out, 0.0, TAVOLE)
        for x in np.linspace(x0 + 0.12, x1 - 0.12, max(2, int((x1 - x0) / 1.5) + 1)):
            s.box(d, x - 0.07, x + 0.07, z - 0.22, z - 0.06, dark, out + 0.06, 0.0, METAL)
        k = max(2, int((x1 - x0) / 1.9) + 1)
        X = np.linspace(x0 + 0.06, x1 - 0.06, k)
        top = self.roof.near(s, s.L / 2)
        for x in X:
            zt = self.roof.z(s.uv(x, out - 0.06))                 # up to the roof where that reaches so far
            zt = zt - 0.15 if zt is not None else (posts or z + (1.95 if o.get("alti", True) and top and z + 1.95 < top else 1.0))
            s.box(m, x - 0.055, x + 0.055, z, zt, dark, out, out - 0.11, METAL)
        if o.get("rail", "pali") == "pali":
            for h in (0.35, 0.65, 0.95):
                s.box(d, x0, x1, z + h, z + h + 0.065, dark, out - 0.02, out - 0.085, METAL)
        else:
            for h in (0.1, 0.92):
                s.box(d, x0, x1, z + h, z + h + 0.07, dark, out, out - 0.06, METAL)
            for x in np.arange(x0 + 0.1, x1 - 0.05, 0.19):
                s.box(d, x, x + 0.09, z + 0.1, z + 0.95, dark, out - 0.01, out - 0.04, METAL)
        for x in (x0, x1 - 0.05):
            for h in (0.5, 0.95):
                s.box(d, x, x + 0.05, z + h, z + h + 0.065, dark, out, 0.0, METAL)
        if self.rng.random() < o.get("fiorig", 0.35):
            for x in np.arange(x0 + 0.5, x1 - 0.8, 1.0):
                s.fill(d, self.A, "r_gerani", box(x, z + 0.7, x + 0.9, z + 1.15), out + 0.05, CUT)

    def stairs(self, s, x0, x1, z1, w=1.0, col=(214, 210, 202)):
        """Stone steps along the wall s, from the ground at x0 up to z1 at x1."""
        z0 = min(self.g(*s.uv(x0, 0.6)), z1)
        n = max(2, int(math.ceil((z1 - z0) / 0.2)))
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            zt = z0 + (z1 - z0) * (i + 1) / n
            a, b = min(a, b), max(a, b)
            s.box(self.m, a, b, self.z0, zt - 0.06, col, w, 0.0, SASSO)
            s.box(self.m, a - 0.02, b + 0.02, zt - 0.06, zt, SLAB, w + 0.04, 0.0, LASTRONE)

    def more(self, m, d, A):
        """What a house has of its own."""


def village(V, base, special):
    """The classes of all houses of a village: base, or special[number]."""
    out = [type(f"Casa{n}", (special.get(int(n), base),), {"N": int(n)}) for n in V.data()["case"]]
    V.made.update(int(n) for n in V.data()["case"])
    return out


__all__ = ["CUT", "DARK", "FULL", "LASTRONE", "LOSE", "METAL", "PLASTER", "RASA", "RED", "SASSO", "CUBETTI", "SLAB", "TAVOLE", "WHITE", "WOOD", "Lose", "Rustico",
           "box", "files_of", "madonna", "materials", "pictures", "planks", "pl", "rect", "village"]
