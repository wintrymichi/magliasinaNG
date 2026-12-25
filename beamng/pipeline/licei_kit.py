"""What the hand-made schools of Lugano share (licei_lugano.py): whole buildings of concrete, drawn volume by volume.

A Volume is a flat-roofed body on a polygon of the survey: each side gets a facciate.Front whose outer face lies on the
survey's line (the wall is DEPTH thick, so the polygon is moved in by DEPTH first) and which is a little longer at an outer
corner, so that the walls meet. `bays` fills a side with windows by itself: only where they stand clear of the ground and
of the neighbour volumes, so that a wing half hidden behind a lower one needs no hand-made list.
"""
import math
import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
import bng
import case_kit as kit
import facciate as fc
from breno import Frame
from config import LEVEL_NAME
from facciate import DEPTH, STONE

BOARDS = "mp_kit_cemento"       # board-marked concrete, vertex coloured
METAL, ATLAS, GRAVEL = "mp_kit_metal", "mp_kit_atlas", "mp_kit_gravel"
SCREEN = "mp_kit_griglia"       # the library's grid of small panes, repeated


def clockwise(pts):
    """The polygon walked with the outside on the left (facciate's rule)."""
    return np.array(orient(Polygon(pts), -1.0).exterior.coords)[:-1]


def inset(P, d):
    """The clockwise polygon P with every side moved in by d; vertex i stays vertex i."""
    n = len(P)
    T = np.roll(P, -1, 0) - P
    T = T / np.linalg.norm(T, axis=1)[:, None]
    N = np.c_[-T[:, 1], T[:, 0]]                              # the outside, on the left
    out = []
    for i in range(n):
        a, b = N[i - 1], N[i]
        out.append(P[i] - d * (a + b) / (1.0 + a @ b))
    return np.array(out)


def corner(a, b, c):
    """How much longer the side a-b must be at b for its wall to meet the one of b-c."""
    s, t = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
    turn = math.atan2(s[0] * t[1] - s[1] * t[0], s @ t)
    return DEPTH * math.tan(min(-turn, 1.6) / 2) if turn < 0 and turn > -1.35 else DEPTH if turn < 0 else 0.0


class House:
    """A building of the level replaced whole by volumes. PTS: list of footprints (world) that go; draw(p) fills it."""
    PTS, ZLO, ZHI = (), 0.0, 0.0

    @classmethod
    def footprint(cls):
        import shapely
        return shapely.union_all([Polygon(p) for p in cls.PTS])

    def __init__(self):
        P = clockwise(self.PTS[0])
        self.F = Frame(tuple(P[0]), tuple(P[1]))

    def outline(self):
        def local(p):
            u, v = self.F.uv(np.c_[np.asarray(p, float), np.zeros(len(p))])
            return Polygon(np.c_[u, v]).buffer(0.7, join_style="mitre")
        import shapely
        return shapely.union_all([local(p) for p in self.PTS])

    def build(self, A, g):
        self.draw(Pen(self.m, self.d, A, g))


class Pen:
    """Draws in world coordinates: m solid, d decor without collision, A atlas, g ground height."""

    def __init__(self, m, d, A, g):
        self.m, self.d, self.A, self.g = m, d, A, g
        self.done = []                                       # (polygon, top) of the volumes, for bays()

    def at(self, F):
        self.m.F = self.d.F = F

    world = Frame((0.0, 0.0), (1.0, 0.0))

    def low_ground(self, x, y):
        return float(self.g(x, y))

    def low(self, x, y, own=None):
        """What stands at (x, y): the ground or the roof of another volume."""
        q = Point(x, y)
        return max([float(self.g(x, y))] + [z for P, z in self.done if P is not own and P.contains(q)])

    def plan(self, blocks):
        """Tell the pen every volume before the first is drawn."""
        self.done = [(Polygon(p), z) for p, z in blocks]

    def volume(self, pts, z0, z1, sides, roof=(168, 166, 160), rim=(222, 222, 216), parapet=0.35):
        """sides: one drawer f(front) for all, or {side number or "*": drawer}; the front knows .a, .b (world), .pen."""
        P = clockwise(pts)
        Q = inset(P, DEPTH)
        n = len(P)
        for i in range(n):
            a, b, c = Q[i], Q[(i + 1) % n], Q[(i + 2) % n]
            L = float(np.linalg.norm(b - a)) + corner(a, b, c)
            F = Frame(tuple(a), tuple(b))
            self.at(F)
            f = fc.Front(self.m, self.d, self.A, L, z0, z1)
            f.pen, f.own = self, next((q for q, z in self.done if q.equals(Polygon(pts))), None)
            (sides if callable(sides) else sides.get(i, sides.get("*")))(f)
        self.roof(P, z1, roof, rim, parapet)

    def roof(self, P, z1, col, rim, parapet):
        W = self.world
        self.at(W)
        uv = [tuple(np.ravel(W.uv(np.array([x, y, 0.0])))) for x, y in P]
        self.m.poly_flat(GRAVEL, uv, z1 - parapet, True, col, 2.0)
        inner = Polygon(uv).buffer(-0.32, join_style="mitre")
        if parapet > 0 and not inner.is_empty and inner.geom_type == "Polygon":
            self.m.ring(STONE, np.array(inner.exterior.coords)[:-1], z1 - parapet, z1, rim, 2.0, inward=True)
            f = fc.Front(self.m, self.d, self.A, 1.0, 0, 0)
            import shapely
            for t in shapely.constrained_delaunay_triangles(Polygon(uv).difference(inner)).geoms:
                q = np.array(t.exterior.coords)[:3]
                self.m.tri(METAL, [W.W(x, y, z1) for x, y in q], (0, 0, 1), [(x, y) for x, y in q], rim)

    def slab(self, pts, z0, z1, col, mat=STONE):
        """A plate with its underside: a projecting roof, a canopy."""
        W = self.world
        self.at(W)
        uv = [tuple(np.ravel(W.uv(np.array([x, y, 0.0])))) for x, y in pts]
        self.m.prism(mat, uv, z0, z1, col, 2.0, bottom=True)

    def canopy(self, pts, z, col, step=4.0, post=0.13):
        """A flat roof on two rows of posts along its long sides."""
        self.slab(pts, z - 0.35, z, col)
        P = inset(clockwise(pts), 0.4)
        S = [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
        S = sorted(S, key=lambda s: -np.linalg.norm(s[1] - s[0]))[:2]
        for a, b in S:
            n = max(2, int(np.linalg.norm(b - a) / step) + 1)
            for t in np.linspace(0, 1, n):
                x, y = a + (b - a) * t
                self.post((x, y), self.g(x, y) - 0.3, z - 0.35, post, col)

    def post(self, p, z0, z1, r, col, mat=STONE):
        self.at(self.world)
        u, v = np.ravel(self.world.uv(np.array([*p, 0.0])))
        self.m.box(mat, u - r, u + r, v - r, v + r, z0, z1, col, 2.0)

    def shed(self, c, along, length, width, h, z, col=(142, 158, 176)):
        """A roof light: glass upright on one side, metal sloping down on the other. along: unit vector of its length."""
        t = np.asarray(along, float)
        F = Frame(tuple(np.asarray(c, float) - t * length / 2), tuple(np.asarray(c, float) + t * length / 2))
        self.at(F)
        d, w = self.d, width / 2
        d.picture(ATLAS, length / 2, w, z, length, h, "+v", self.A, "shed", off=0.0)
        d.face(METAL, (0, -w, z), (length, -w, z), (length, w, z + h), (0, w, z + h), (0, -h, width), col, 2.0)
        for u, s in ((0, -1), (length, 1)):
            d.tri(METAL, [F.W(u, -w, z), F.W(u, w, z), F.W(u, w, z + h)], (*(s * F.T), 0), [(0, 0), (1, 0), (1, 1)], col)


def bays(f, col, step=3.2, storey=3.6, h=1.75, sill=0.85, top=0.75, cell="nastro", mat=BOARDS, pier=0.16, most=9, fascia=None, clear=0.55):
    """The wall with bands of windows from the roof down, storey by storey, in every bay where nothing stands before it."""
    n = max(1, int(round((f.L - 0.6) / step)))
    w = (f.L - 0.6) / n
    holes, F = [], f.m.F
    for i in range(n) if f.L > 2.6 else ():
        u = 0.3 + (i + 0.5) * w
        stands = max(f.pen.low(*F.W(u + s * w * 0.45, DEPTH + 0.5, 0)[:2], f.own) for s in (-1, 0, 1))
        for k in range(most):
            z = f.z1 - top - h - k * storey
            if z < stands + clear:
                break
            holes.append((rect_(u, z, w - pier, h), cell))
    f.wall(f.z0, f.z1, col, mat, holes)
    if fascia:
        f.band(f.z1 - 0.45, 0.47, 0.05, fascia)
    return holes


def rect_(u, z, w, h):
    return box(u - w / 2, z, u + w / 2, z + h)


def plain(col, mat=BOARDS, fascia=None):
    def draw(f):
        f.wall(f.z0, f.z1, col, mat)
        if fascia:
            f.band(f.z1 - 0.45, 0.47, 0.05, fascia)
    return draw


def capsule(a, b, r):
    """The outline of a half-round stair: from a in the wall out to b, round at the end."""
    return np.array(LineString([a, b]).buffer(r, quad_segs=6).exterior.coords)[:-1]


# ------------------------------------------------------------------ textures
def boards(rng):
    """2 m of concrete cast against rough boards 12.5 cm wide: a tone per board, thin joints, streaks along the grain."""
    n = 512
    s = np.zeros((n, n))
    for r in range(16):
        x = int(rng.integers(0, n))
        for part in (x, (x + n // 2 + int(rng.integers(-60, 60))) % n):
            k = (np.arange(n // 2 + 80) + part) % n
            s[r * 32:(r + 1) * 32, k] = 222 + rng.normal(0, 4.5)
        s[r * 32:r * 32 + 2] -= 20
        s[r * 32 + 2:r * 32 + 32] += np.repeat(rng.normal(0, 3.0, (30, 1)), n, 1)
    blot = np.asarray(Image.fromarray((rng.random((16, 16)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), float) - 128
    s += blot * 0.07 + rng.normal(0, 3.0, (n, n))
    return Image.fromarray(np.clip(np.repeat(s[..., None], 3, -1), 0, 255).astype(np.uint8))


def grid(rng):
    """1 m of the screen in front of the library's book store: small panes in a concrete lattice."""
    n = 256
    im = np.full((n, n, 3), (196, 190, 174), float) + rng.normal(0, 4, (n, n, 1))
    for i in range(4):
        for j in range(4):
            a, b = i * 64 + 9, j * 64 + 9
            im[a:a + 46, b:b + 46] = np.array((58, 70, 74)) + rng.normal(0, 7) + np.linspace(26, -8, 46)[:, None, None]
            im[a:a + 5, b:b + 46] = (52, 52, 48)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def files(rng):
    f = fc.files(rng)
    f.pop("fiori")
    return {**f, "cemento": boards(rng), "griglia": grid(rng)}


def materials(group, rel):
    t = f"/levels/{LEVEL_NAME}/{rel}/t_{group}_"
    return [m for m in fc.materials(group, rel) if not m["name"].endswith("_fiori")] + [
        bng.material(f"mp_{group}_{k}", color_map=t + k + ".png", roughness=r, vert_color=True, ground_type="ASPHALT")
        for k, r in (("cemento", 0.9), ("griglia", 0.7))]
