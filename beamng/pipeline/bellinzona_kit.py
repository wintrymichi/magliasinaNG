"""What the hand-made parts of the old town of Bellinzona share (2026-12-26, step "bellinzona_centro"): walls of any outline,
cornices that break forward over the pilasters, turned pieces (statues, balusters, columns), an ashlar texture, and the
walls of the survey's own building taken out of the level's shapes to be written again in stone (soup / Reskin).

Frame of a front as in facciate.py: u along a to b with the outside on the LEFT, v out of the wall, z absolute.
"""
import glob
import json
import math
import os
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from PIL import Image
import bng
import case_kit as kit
import da_renato as dr
import facade_relief as fr
import facciate as fc
from breno import Ground
from buildings_mesh import WALL_TWO_SIDED, wall_uvs
from config import LEVEL_NAME
from facciate import DEPTH, STONE
from lugano_lago import _replace

ASHLAR = "mp_kit_concio"  # dressed blocks of uneven size and shade, vertex coloured
ASHLAR_TILE = 4.0        # m
WALLS = ("bld_plaster", "bld_stone", "bld_ashlar")


# ------------------------------------------------------------------ pieces
def lathe(mesh, mat, u, v, prof, col, k=8, squash=1.0, fold=0.0, tile=2.0):
    """A turned piece round the upright axis (u, v): prof = [(radius, z)] from the bottom; squash: depth over width;
    fold: the drapery of a statue, its radius goes in and out by this share round the piece."""
    a = np.arange(k) * 2 * math.pi / k
    f = 1.0 + fold * np.where(np.arange(k) % 2, 1.0, -1.0)
    ring = lambda r, z: [mesh.F.W(u + r * g * math.cos(t), v + r * g * squash * math.sin(t), z) for t, g in zip(a, f)]
    R = [ring(max(r, 1e-3), z) for r, z in prof]
    for (r0, z0), (r1, z1), A, B in zip(prof[:-1], prof[1:], R[:-1], R[1:]):
        s = math.hypot(z1 - z0, r1 - r0) or 1.0
        for i in range(k):
            j, t = (i + 1) % k, a[i] + math.pi / k
            n = (*((math.cos(t) * mesh.F.T + math.sin(t) * mesh.F.N) * (z1 - z0) / s), (r0 - r1) / s)
            w = 2 * math.pi * max(r0, r1) / k / tile
            mesh.quad(mat, [A[i], A[j], B[j], B[i]], n, [(i * w, z0 / tile), ((i + 1) * w, z0 / tile), ((i + 1) * w, z1 / tile),
                                                         (i * w, z1 / tile)], col)


def statue(d, u, v, z, h, col=(214, 210, 200), arm=0, halo=False, wings=False):
    """A robed saint h high. arm: -1 / 1 one arm raised with a trumpet or staff to that side, 0 both at the breast."""
    lathe(d, STONE, u, v, [(0.21 * h, z), (0.21 * h, z + 0.05 * h), (0.15 * h, z + 0.055 * h)], col, 8, 0.9)
    lathe(d, STONE, u, v, [(0.155 * h, z + 0.05 * h), (0.12 * h, z + 0.3 * h), (0.105 * h, z + 0.52 * h), (0.135 * h, z + 0.68 * h),
                           (0.125 * h, z + 0.78 * h), (0.045 * h, z + 0.835 * h)], col, 10, 0.72, 0.1)
    lathe(d, STONE, u, v, [(0.035 * h, z + 0.82 * h), (0.06 * h, z + 0.88 * h), (0.062 * h, z + 0.93 * h), (0.04 * h, z + 0.985 * h),
                           (0.0, z + h)], col, 7)
    W = d.F.W
    for s in (-1, 1):
        sh = (u + s * 0.125 * h, v, z + 0.755 * h)
        if s == arm:
            el, ha = (u + s * 0.23 * h, v + 0.05 * h, z + 0.76 * h), (u + s * 0.25 * h, v + 0.08 * h, z + 0.9 * h)
            d.tube(STONE, [W(*ha), W(u + s * 0.42 * h, v + 0.12 * h, z + 0.98 * h)], 0.016 * h, col, k=4)
        else:
            el, ha = (u + s * 0.17 * h, v + 0.03 * h, z + 0.58 * h), (u + s * 0.03 * h, v + 0.12 * h, z + 0.62 * h)
        d.tube(STONE, [W(*sh), W(*el), W(*ha)], 0.036 * h, col, k=5)
        if wings:
            f = fc.Front(d, d, None, 1, 0, 0)
            f.relief(Polygon([(u + s * 0.05 * h, z + 0.8 * h), (u + s * 0.24 * h, z + 0.95 * h), (u + s * 0.27 * h, z + 0.7 * h),
                              (u + s * 0.15 * h, z + 0.42 * h)][::s]), v - 0.13 * h, v - 0.09 * h, col)
    if halo:
        a = np.linspace(0, 2 * math.pi, 13)
        d.tube("mp_kit_metal", [W(u + 0.13 * h * math.cos(t), v - 0.02 * h, z + 0.94 * h + 0.13 * h * math.sin(t)) for t in a], 0.012 * h,
               (150, 128, 70), k=4)


def baluster_row(d, u0, u1, z, h, v, col, step=0.3, thick=0.3, piers=0.0):
    """A stone balustrade with turned balusters: rail, plinth and, every `piers` m, a pier."""
    d.box(STONE, u0, u1, v - thick / 2, v + thick / 2, z, z + 0.14, col, 2.0)
    d.box(STONE, u0, u1, v - thick / 2 - 0.03, v + thick / 2 + 0.03, z + h - 0.16, z + h, col, 2.0)
    n = max(1, int(round((u1 - u0) / piers))) if piers else 1
    P = np.linspace(u0 + 0.16, u1 - 0.16, n + 1)
    for p in P:
        d.box(STONE, p - 0.16, p + 0.16, v - thick / 2, v + thick / 2, z + 0.14, z + h - 0.16, col, 2.0, skip=("-z", "+z"))
    b, t = z + 0.14, h - 0.30
    for p, q in zip(P[:-1], P[1:]):
        k = max(1, int(round((q - p - 0.32) / step)))
        for i in range(k):
            lathe(d, STONE, p + 0.16 + (q - p - 0.32) * (i + 0.5) / k, v,
                  [(0.06, b), (0.105, b + 0.3 * t), (0.045, b + 0.72 * t), (0.075, b + t)], col, 5)


def merge(mesh, other):
    """The pieces of another mesh (in a frame of its own) into this one."""
    for mat, L in other.parts.items():
        D = mesh.parts.setdefault(mat, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])


def outline_wall(f, poly, holes, col, mat, v=DEPTH, back=None, tile=2.0, top=None):
    """A wall of any outline in the (u, z) plane with its openings [(shape, atlas cell or None)]. back: the v of its rear
    face, drawn (looking away from the street) above the height `top`: what stands higher than the roof behind."""
    cuts = [h for h, _ in holes]
    body = poly.difference(shapely.unary_union(cuts)) if cuts else poly
    f.plate(f.m, mat, body, v, col, tile)
    f.rim(f.m, mat, poly.exterior.coords, 0.0 if back is None else back, v, col, inward=False, tile=tile)
    for h, cell in holes:
        f.rim(f.m, mat, h.exterior.coords, fc.GLASS, v, col, inward=True, tile=tile)
        if cell:
            f.pane(h, cell)
    if back is not None:
        u0, _, u1, z1 = poly.bounds
        for g in [poly.intersection(box(u0, top, u1, z1 + 1))]:
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                P = np.array(t.exterior.coords)[:3]
                f.m.tri(mat, [f.m.F.W(p[0], back, p[1]) for p in P], (*(-f.m.F.N), 0), [(p[0] / tile, p[1] / tile) for p in P], col)


def breaking_cornice(f, z, h, out, col, u0, u1, breaks, dv, v=DEPTH, lead=None):
    """A cornice from u0 to u1 that comes forward dv over the pilasters `breaks` [(u, width)]; lead: colour of the metal
    sheet on its top."""
    for a, b, w in [(u0, u1, v)] + [(u - s / 2, u + s / 2, v + dv) for u, s in breaks]:
        end = 1.0 if (a, b) != (u0, u1) else 0.0
        for z0, dz, o in ((z, 0.3, 0.3), (z + 0.3 * h, 0.35, 0.55), (z + 0.65 * h, 0.35, 1.0)):
            f.d.box(STONE, a - o * out * end, b + o * out * end, 0.0, w + o * out, z0, z0 + dz * h, col, 2.0, skip=("-v",))
        if lead:
            f.d.box("mp_kit_metal", a - out * end - 0.03, b + out * end + 0.03, 0.0, w + out + 0.03, z + h, z + h + 0.05, lead, 2.0,
                    skip=("-v", "-z"))


def door_case(f, u, z, w, h, cell, col, hat="tri", frame=0.2, out=0.16):
    """What stands round a small door or window: frame, frieze and a steep little pediment. The opening is cut elsewhere."""
    f.relief(fc.around(fc.rect(u, z, w, h), frame), DEPTH - 0.01, DEPTH + out * 0.6, col)
    t, r = z + h + frame, w / 2 + frame + 0.14
    f.d.box(STONE, u - r + 0.1, u + r - 0.1, DEPTH, DEPTH + out * 0.7, t, t + 0.3, col, 2.0, skip=("-v",))
    f.d.box(STONE, u - r, u + r, DEPTH, DEPTH + out + 0.14, t + 0.3, t + 0.42, col, 2.0, skip=("-v",))
    k = 0.75 if hat == "steep" else 0.42
    p = Polygon([(u - r, t + 0.42), (u + r, t + 0.42), (u, t + 0.42 + r * k)])
    f.relief(p, DEPTH, DEPTH + 0.06, col)
    f.relief(p.difference(p.buffer(-0.13, join_style="mitre")), DEPTH, DEPTH + out + 0.12, col)


def steps(m, mat, outline, n, z_top, rise, col, foot=0.6):
    """n steps down from z_top; outline(i) = the plan (frame polygon) of the i-th from the top. Each lies on the next."""
    for i in range(n):
        z1 = z_top - i * rise
        ring = np.array(outline(i).exterior.coords)[:-1]
        shade = tuple(int(c * (1.0 if i % 2 else 0.96)) for c in col)
        m.prism(mat, ring, z1 - rise - (foot if i == n - 1 else 0.02), z1, shade, 2.0)


# ------------------------------------------------------------------ the survey's walls again in stone
COL = "_col.dae"        # a collision shape (perf_collision, on a finished level): cut like the drawn one, never written again


def take(root, classes):
    """The walls of the survey inside each class's `poly` (Reskin) out of the shells: their triangles into cls.parts, to be
    written again by build(), and out of the level's shapes, with the drawn windows and doors of DROP. Roofs stay in the shape
    they are in: on a finished level (swap_buildings) a step sees them without colours and pictures. -> triangles taken out."""
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    f = f"{lv}/main/MissionGroup/buildings/items.level.json"
    for c in classes:
        c.parts = []
    new, n = {}, 0
    for ln in zi.read(f).decode("utf-8").splitlines() if f in zi.NameToInfo else ():
        o = json.loads(ln) if ln.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo \
                or any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0])[1:4]):
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), float)
        if all(c.poly.distance(shapely.Point(pos[:2])) > 800.0 for c in classes):
            continue
        text = zi.read(sn).decode("utf-8")
        V, _, _, _, parts, _ = fr.parse_near(text)
        W = V + pos
        near = [c for c in classes if shapely.contains_xy(c.poly, W[:, 0], W[:, 1]).any()]
        for c in near:
            for mat, ix in parts:
                if mat in c.AGAIN and not sn.endswith(COL):
                    tri = W[ix[:, 0]].reshape(-1, 3, 3)
                    k = c.takes(tri.mean(1), mat)
                    if k.any():
                        c.parts.append(tri[k])
        if near:
            text, k, _ = dr.rewrite_dae(text, pos, lambda C, mat, near=near: np.any([c.takes(C, mat) for c in near], axis=0), by_mat=True)
            if k:
                new[sn], n = text.encode("utf-8"), n + k
    _rewrite(zi, new)
    print("bellinzona: %d triangles of old walls taken out for %s" % (n, ", ".join(c.__name__ for c in classes)), flush=True)
    return n


class Reskin:
    """The survey's building inside `poly` (world): its walls written again in a stone material, the roofs as they are.
    dress(A) adds what a subclass wants. take() comes before the kit's run_step."""
    KEEP_WALLS = True
    ZLO, ZHI = -1e6, 1e6
    AGAIN = WALLS                                            # the materials whose triangles come back in MAT
    parts = ()
    poly, F = None, None
    MAT, COL, TILE = ASHLAR, (204, 200, 188), ASHLAR_TILE
    DROP = ("bld_plinth", "bld_openings", "bld_openings_lit", "mp_far_blur")

    def outline(self):
        P = np.array(self.poly.exterior.coords)
        return Polygon(np.c_[self.F.uv(np.c_[P, np.zeros(len(P))])])

    @classmethod
    def takes(cls, c, mat):
        """Which triangles of the shell with middles c (k,3) go."""
        if mat not in WALLS and mat not in cls.DROP:
            return np.zeros(len(c), bool)
        return shapely.contains_xy(cls.poly, c[:, 0], c[:, 1])

    def colour(self, c):
        """The colour of the wall triangles with middles c (k,3)."""
        return np.tile(np.array(self.COL, float), (len(c), 1))

    def build(self, A, g):
        for tri in self.parts:
            c = np.concatenate([self.colour(tri.mean(1)) / 255.0, np.ones((len(tri), 1))], 1)
            P, N, T, C = self.m.parts.setdefault(self.MAT, ([], [], [], []))
            P.extend(tri)
            N.extend(bng.flat_normals_soup(tri.reshape(-1, 3)).reshape(-1, 3, 3))
            T.extend((wall_uvs(tri) / self.TILE).reshape(-1, 3, 2))
            C.extend(np.repeat(c[:, None], 3, 1))
        self.dress(A)

    def dress(self, A):
        pass


def has(root, group):
    """Whether the level has the group already."""
    return f"levels/{LEVEL_NAME}/art/shapes/{group}/{group}.dae" in bng.LevelFiles(root).NameToInfo


def take_ground(root, poly, mats, wear=("mp_wear_",), lift=0.012, group="roads"):
    """The triangles of the level's road surfaces of the materials `mats` inside poly, taken out of their shapes to be written
    again in another paving at the same height; with them the wear drawn on them (`wear`, prefixes). A triangle on the edge of
    poly stays, and its part inside comes back `lift` m higher. group: another group of the scene (walls).
    -> [(k,3,3) world]"""
    zi = bng.LevelFiles(root)
    out, new, seen, n = [], {}, set(), 0
    for f in zi.namelist():
        if not f.endswith("items.level.json") or f"/MissionGroup/{group}/" not in f:
            continue
        for ln in zi.read(f).decode("utf-8").splitlines():
            o = json.loads(ln) if ln.strip() else {}
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or not sn.endswith(".dae") or sn not in zi.NameToInfo or sn in seen \
                    or any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0])[1:4]):
                continue
            seen.add(sn)
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if poly.distance(shapely.Point(pos[:2])) > 800.0:
                continue
            text = zi.read(sn).decode("utf-8")
            V, _, _, _, parts, _ = fr.parse_near(text)
            W = V + pos
            edge = set()
            for mat, ix in parts:
                if mat not in mats:
                    continue
                tri = W[ix[:, 0]].reshape(-1, 3, 3)
                P = shapely.polygons(tri[:, [0, 1, 2, 0], :2])
                hit = shapely.area(P) > 1e-6
                hit[hit] = shapely.intersects(poly, P[hit])
                whole = hit.copy()
                whole[hit] = shapely.covers(poly, P[hit])
                drawn = not sn.endswith(COL)
                if drawn:
                    out.append(tri[whole])
                for t, p in zip(tri[hit & ~whole], P[hit & ~whole]):
                    edge.add(tuple(np.round(t.mean(0), 2)))
                    if not drawn:
                        continue
                    nn = np.cross(t[1] - t[0], t[2] - t[0])
                    for g in shapely.constrained_delaunay_triangles(p.intersection(poly)).geoms:
                        q = np.array(g.exterior.coords)[2::-1]       # shapely turns them clockwise: seen from above they would be gone
                        z = t[0, 2] - ((q - t[0, :2]) @ nn[:2]) / nn[2] + lift
                        out.append(np.c_[q, z][None])

            def cut(C, mat, edge=edge):
                if mat not in mats and not mat.startswith(wear):
                    return np.zeros(len(C), bool)
                k = shapely.contains_xy(poly, C[:, 0], C[:, 1])
                if mat in mats:
                    k[k] = [tuple(np.round(c, 2)) not in edge for c in C[k]]
                return k

            if shapely.contains_xy(poly, W[:, 0], W[:, 1]).any():
                text, k, _ = dr.rewrite_dae(text, pos, cut, by_mat=True)
                if k:
                    new[sn], n = text.encode("utf-8"), n + k
    _rewrite(zi, new)
    print("bellinzona: %d triangles of paving taken out" % n, flush=True)
    return out


def _rewrite(zi, new):
    if not new:
        return
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new:
                zo.writestr(inf, new[inf.filename])
            else:
                zo.keep(inf)


def clear_plants(root, polys):
    """The grass, trees and street objects of the forest whose foot stands in one of the plan polygons go."""
    area, n = shapely.unary_union(polys), 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        L = [ln for ln in open(f).read().splitlines() if ln.strip()]
        P = np.array([json.loads(ln)["pos"][:2] for ln in L]).reshape(-1, 2)
        bad = shapely.contains_xy(area, P[:, 0], P[:, 1])
        if bad.any():
            _replace(f, "".join(ln + "\n" for ln, b in zip(L, bad) if not b))
            n += int(bad.sum())
    print(f"bellinzona: {n} plants in the new pieces taken away", flush=True)
    return n


def plant(root, spots, kind, scale=1.0):
    """Trees of a kind the level has at spots = [(x, y, m over the ground)]."""
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    f, g = os.path.join(lvl, "forest", f"{kind}.forest4.json"), Ground(root, f"levels/{LEVEL_NAME}")
    if not os.path.exists(f):
        print(f"bellinzona: the level has no {kind}, nothing planted", flush=True)
        return 0
    L = [ln for ln in open(f).read().splitlines() if ln.strip()]
    for k, (x, y, up) in enumerate(spots):
        L.append(json.dumps({"ctxid": 1, "pos": [x, y, round(float(g(x, y)) + up, 3)], "rotationMatrix": bng.rot_local_x_to(0.7 + 2.1 * k),
                             "scale": scale, "type": kind}, separators=(",", ":")))
    _replace(f, "\n".join(L) + "\n")
    return len(spots)


def step(group, buildings, textures, root, report=None, origin_z=230.0, near=60.0, mats=None):
    """kit.run_step with the walls of the Reskin classes taken out first; nothing on a level that has the group."""
    skins = [c for c in buildings if issubclass(c, Reskin)]
    if skins and not has(root, group):
        take(root, skins)
    return kit.run_step(group, buildings, textures, root, report, origin_z=origin_z, near=near, mats=mats or materials)


# ------------------------------------------------------------------ textures
def ashlar(rng, n=1024, courses=10, blocks=9, shade=(232, 252), joint=0.7):
    """ASHLAR_TILE m of dressed stone: courses of blocks of uneven length, each with its own shade, thin joints."""
    im = np.zeros((n, n, 3), np.float32)
    ys = np.round(np.linspace(0, n, courses + 1)).astype(int)
    noise = lambda k, s: np.asarray(Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) * s / 255 - s / 2
    for y0, y1 in zip(ys[:-1], ys[1:]):
        w = rng.uniform(0.6, 1.5, blocks)
        xs = np.round(np.cumsum(w) / w.sum() * n).astype(int)
        off, x0 = int(rng.integers(0, n)), 0
        for x1 in xs:
            t, s = rng.uniform(-1, 1), rng.uniform(*shade)
            c = np.array([s + 5 * t, s, s - 8 * t - 4])
            X = (np.arange(x0, x1) + off) % n
            im[y0:y1, X] = c
            im[y0:y1, X[:2]] *= 0.72
            x0 = x1
        im[y0:y0 + 3] *= joint
        im[y0 + 3:y0 + 5] *= 1.03
    im += (noise(16, 16) + noise(96, 10) + rng.normal(0, 3, (n, n)))[..., None]
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def files(rng):
    return {**fc.files(rng), "concio": ashlar(rng)}


def materials(group, rel):
    return fc.materials(group, rel) + [
        bng.material(f"mp_{group}_concio", color_map=f"/levels/{LEVEL_NAME}/{rel}/t_{group}_concio.png", roughness=0.85, vert_color=True,
                     ground_type="ASPHALT", extra=WALL_TWO_SIDED)]


