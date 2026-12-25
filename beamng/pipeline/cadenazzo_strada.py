"""Cadenazzo by hand, the road itself (cadenazzo.py): the station roundabout becomes the junction with traffic lights
that opened in November 2026, the lanes and arrows before the lights, the portals, posts and blue signs, trees, and what
the automatic steps had put there goes away. Lane layout read off Mapillary photos of August 2026 and the plans of the
federal roads office.

All positions in the frame of cadenazzo_kit (u east, v north). The traffic goes on the right: eastbound = lower v.
"""
import glob
import json
import math
import os
import tempfile
import time
import zipfile

import bng
import cadenazzo_kit as k
import case_kit as ck
import da_renato as dr
import numpy as np
import shapely
import shapely.ops
from cadenazzo_kit import GALV, INTER_B, METAL, ORIGIN, Way, bx, testo
from config import LEVEL_NAME
from shapely.geometry import LineString, Point, Polygon, box

FFS = (171.0, 40.0)                                      # the middle of the station junction
RING = 8.8                                               # m: the old island, its setts and the inner edge of the ring
FFS_ZONE = Polygon([(134, 30), (150, 31), (160, 24), (163, 9), (175, 9), (181, 26), (206, 34), (206, 49), (188, 51),
                    (181, 60), (178, 67), (160, 67), (156, 52), (134, 47)])
BRIDGE = box(303, 20, 322, 60)                           # the footbridge of the automatic build
PONTE_WEST = box(770, 17.5, 835.5, 32.6)                 # the lanes before Al Ponte, both sides: painted again
PONTE_EAST = box(849, 17.5, 888, 30.4)
CENTRO_WEST = Polygon([(603, 26.8), (639.5, 19), (639.5, 27.6), (625, 31.6), (603, 33.4)])
CORRIDOR = Polygon([(118, 14), (240, 28), (410, 24), (600, 12), (655, 2), (690, -2), (720, 18), (860, 8), (905, 14), (905, 44),
                    (842, 48), (700, 48), (600, 50), (330, 50), (206, 58), (180, 68), (150, 68), (118, 50)])
STRIPS = (box(336, 44, 470, 49.5), box(480, 41.5, 606, 45.5), box(696, 34.5, 824, 40.5))   # the rows of poplars stand here
VIEW = (box(408, 26, 432, 33), box(392, 28, 404, 34))   # bushes before the poster boards
RAIL_EAST = ((697.0, 38.4), (726.0, 37.8), (764.0, 37.0))  # the poplars' line; the rail stands before it
OLD_PROPS = ("props/osm", "props/direction_signs", "props/delineators", "props/cartelloni", "props/photo_details")
WHITE_P, YELLOW_P, ASPHALT = "mp_road_paint", "mp_road_paint_yellow", "mp_road_asphalt"
UV = 4.0                                                 # m of road per repeat of the asphalt


def uv_of(P):
    return np.asarray(P)[..., 0] - ORIGIN[0], np.asarray(P)[..., 1] - ORIGIN[1]


def inside(g, C):
    return shapely.contains_xy(g, *uv_of(C))


# ------------------------------------------------------------------ what goes away
def cut_rule(group, deck_z):
    """cut(centroids, material) for the shapes of a group of the level, None where the group stays."""
    if group in OLD_PROPS:
        return lambda C, m: inside(CORRIDOR, C)
    if group == "roads/islands":
        return lambda C, m: inside(FFS_ZONE, C)
    if group == "roads/roundabouts":
        return lambda C, m: inside(Point(FFS).buffer(12), C) | (inside(Point(661, 26).buffer(7.5), C) if "grass" in m else False)
    if group == "roads/markings":
        def rule(C, m):
            r = inside(Point(FFS).buffer(24 if "wear" in m else 5) if "wear" in m else FFS_ZONE, C)
            if not m.startswith("mp_wear"):
                r |= inside(PONTE_WEST, C) | inside(PONTE_EAST, C) | inside(CENTRO_WEST, C)
            return r
        return rule
    if group in ("roads/surfaces", "walls", "roads/fences"):
        def rule(C, m):
            r = inside(BRIDGE, C)
            if m in ("mp_path_paved", "mp_road_wall", "mp_bridge_parapet") or group != "roads/surfaces":
                return r
            _, v = uv_of(C)
            return r & (C[:, 2] > 206.25) & (v > 32) & (v < 46)
        return rule
    return None


def clean(root, footprints):
    """The old props, islands, paint and the footbridge of the corridor out of the level's shapes; the props that stand in
    the new buildings and on the junction out of the lists."""
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    pre = f"{lv}/main/MissionGroup/"
    solid = shapely.union_all([*footprints, FFS_ZONE.intersection(Point(FFS).buffer(17))])
    new, stats = {}, {}
    for f in zi.namelist():
        if not (f.startswith(pre) and f.endswith("items.level.json")):
            continue
        group = f[len(pre):-len("/items.level.json")]
        rule = cut_rule(group, None)
        loose = group.startswith("props/") and not group.startswith("props/cadenazzo")
        if rule is None and not loose:
            continue
        rows, keep = [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()], []
        for o in rows:
            sn = o.get("shapeName", "").lstrip("/")
            pos = np.asarray(o.get("position", [0, 0, 0]), float)
            if o.get("class") != "TSStatic":
                keep.append(o)
                continue
            if sn not in zi.NameToInfo or not sn.endswith(".dae"):
                if loose and (inside(solid, pos) or group == "props/traffic_lights" and inside(CORRIDOR.buffer(6), pos)):
                    stats[group] = stats.get(group, 0) + 1
                else:
                    keep.append(o)
                continue
            if rule is not None and abs(pos[0] - ORIGIN[0] - 510) < 1100 and abs(pos[1] - ORIGIN[1]) < 900:
                s, n, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), pos, rule, by_mat=True)
                if n:
                    stats[group] = stats.get(group, 0) + n
                    if "<triangles" not in s:
                        new[sn] = None
                        continue
                    new[sn] = s.encode("utf-8")
            keep.append(o)
        if len(keep) != len(rows):
            new[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")
    write(zi, new)
    print("cadenazzo: old pieces out of the road", stats, flush=True)
    return stats


def write(zi, new):
    """The level's files with those of `new` ({name: bytes, or None to leave it out})."""
    with zi.writer() as zo:
        for i in zi.infolist():
            if i.filename not in new:
                zo.keep(i)
        now = time.localtime()[:6]
        for name, data in sorted(new.items()):
            if data is not None:
                zo.writestr(zipfile.ZipInfo(name, now), data)


# ------------------------------------------------------------------ the asphalt where the island was
def surface(root, mats=("asphalt",)):
    """TriSurface of the road tops of the corridor (level coordinates)."""
    from markings_net import read_items, shape_tris, up_faces
    from road_mesh import TriSurface
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    T = []
    for m, t in shape_tris(zi, lv, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json")).items():
        if any(q in m for q in mats):
            u, v = uv_of(t.mean(1))
            T.append(up_faces(t[(u > 80) & (u < 960) & (np.abs(v - 25) < 60)]))
    return TriSurface(np.concatenate(T))


def deck(S):
    """The triangles (k, 3, 3) of the asphalt over the old island: at its rim on the ring's asphalt, smooth in between."""
    n = 48
    a = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    ring = lambda r: np.column_stack([ORIGIN[0] + FFS[0] + r * np.cos(a), ORIGIN[1] + FFS[1] + r * np.sin(a)])
    P = ring(RING + 0.25)
    zr = S.height(P[:, 0], P[:, 1], "high")
    ok = np.isfinite(zr)
    zr = np.interp(a, a[ok], zr[ok], period=2 * math.pi)
    F = np.fft.rfft(zr)                                  # Laplace on the disc: each wave fades towards the middle
    V, rows = [], (1.0, 0.8, 0.55, 0.28)
    for q in rows:
        z = np.fft.irfft(F * q ** np.arange(len(F)), n)
        V.append(np.column_stack([ring((RING + 0.25) * q), z + (0.004 if q == 1.0 else 0.006)]))
    mid = np.array([ORIGIN[0] + FFS[0], ORIGIN[1] + FFS[1], F[0].real / n + 0.006])
    T = []
    for A, B in zip(V[:-1], V[1:]):
        for i in range(n):
            j = (i + 1) % n
            T += [(A[i], A[j], B[j]), (A[i], B[j], B[i])]
    T += [(V[-1][i], V[-1][(i + 1) % n], mid) for i in range(n)]
    return np.array(T)


def patches(S, S_all):
    """[(polygon in the frame, triangles)]: asphalt where the splitter islands of the old roundabout and the foot of the
    old footbridge have left holes in the road."""
    from road_mesh import triangles_2d
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    out = []
    for i, zone in enumerate((FFS_ZONE.buffer(-1.0).difference(Point(FFS).buffer(RING + 0.2)), box(303, 34.5, 322, 45.0))):
        a, b, c, d = zone.bounds
        u, v = np.meshgrid(np.arange(a, c, 0.1), np.arange(b, d, 0.1))
        hole = ~np.isfinite(S_all.height(ORIGIN[0] + u.ravel(), ORIGIN[1] + v.ravel(), "high")).reshape(u.shape)
        hole &= shapely.contains_xy(zone, u, v)
        cells = [box(x - 0.055, y - 0.055, x + 0.055, y + 0.055) for x, y in zip(u[hole], v[hole], strict=True)]
        for g in getattr(shapely.union_all(cells), "geoms", [shapely.union_all(cells)]):
            # a verge that reaches out of the zone is no hole in the road
            if g.is_empty or not 0.3 < g.area < 45.0 or i == 0 and g.distance(FFS_ZONE.buffer(-1.0).exterior) < 0.3:
                continue
            g = Polygon(g.exterior).buffer(0.22, join_style="mitre").simplify(0.08)
            q = np.asarray(shapely.segmentize(g, 0.5).exterior.coords)
            z = S.height(ORIGIN[0] + q[:, 0], ORIGIN[1] + q[:, 1], "high")
            if np.isfinite(z).sum() < 0.5 * len(z):       # a flower bed or a verge, not a hole in the road
                continue
            q, z = q[np.isfinite(z)], z[np.isfinite(z)]
            lin, near = LinearNDInterpolator(q, z), NearestNDInterpolator(q, z)
            t = triangles_2d(shapely.segmentize(g, 0.5), 1.0)
            P = t.reshape(-1, 2)
            zz = lin(P)
            zz = np.where(np.isfinite(zz), zz, near(P)) + 0.004
            out.append((g, np.column_stack([P + np.array(ORIGIN), zz]).reshape(-1, 3, 3)))
    return out


def lower_ground(root, places):
    """The terrain under the new asphalt goes under it, bare (no grass grows through). places: [(polygon, triangles)]"""
    import walls as pw
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    g = ck.Ground(root, lv)
    name = f"{lv}/theTerrain.ter"
    data = zi.read(name)
    n, q, lay, names = pw.read_ter(data)
    q, lay = np.array(q).reshape(n, n), np.array(lay).reshape(n, n)
    for poly, T in places:
        a, b, c, d = poly.bounds
        i0, i1 = (int((ORIGIN[0] + t - g.x0) / g.sq) + e for t, e in ((a, -1), (c, 3)))
        j0, j1 = (int((ORIGIN[1] + t - g.y0) / g.sq) + e for t, e in ((b, -1), (d, 3)))
        yy, xx = np.mgrid[j0:j1, i0:i1]
        P = np.column_stack([(xx.ravel() * g.sq + g.x0 - ORIGIN[0]), (yy.ravel() * g.sq + g.y0 - ORIGIN[1])])
        near = shapely.distance(poly, shapely.points(P)).reshape(xx.shape)
        z = q[yy, xx] / 65535.0 * g.maxh + g.z0
        z = np.where(near < g.sq, np.minimum(z, float(T[:, :, 2].min()) - 0.18), z)
        q[yy, xx] = np.clip(np.round((z - g.z0) / g.maxh * 65535.0), 0, 65535).astype(q.dtype)
        if "Asphalt" in names:
            lay[yy, xx] = np.where(near < g.sq, names.index("Asphalt"), lay[yy, xx])
    write(zi, {name: data[:5] + q.astype("<u2").tobytes() + lay.astype(np.uint8).tobytes() + data[5 + 3 * n * n:]})


# ------------------------------------------------------------------ paint
class Paint:
    """Shapes of road paint, laid on the asphalt."""

    def __init__(self):
        self.white, self.yellow = [], []

    def line(self, P, w=0.15, dash=None, yellow=False):
        """A line along P; dash = (length, gap) from its start."""
        L = LineString(P)
        out = self.yellow if yellow else self.white
        if dash is None:
            out.append(L.buffer(w / 2, cap_style="flat"))
            return
        s = 0.0
        while s < L.length - 0.3:
            out.append(shapely.ops.substring(L, s, min(s + dash[0], L.length)).buffer(w / 2, cap_style="flat"))
            s += sum(dash)

    def stop(self, a, b, w=0.5):
        self.line([a, b], w)

    def arrow(self, kind, tip, heading, scale=1.0):
        """The 5 m arrow with its tail at `tip`, the driver going along heading."""
        from markings_std import templates
        P = np.asarray(templates()["arrows"][kind]) * scale
        a = math.radians(heading)
        t, left = np.array([math.sin(a), math.cos(a)]), np.array([-math.cos(a), math.sin(a)])
        self.white.append(Polygon(np.asarray(tip) + P[:, :1] * t + P[:, 1:2] * left))

    def text(self, txt, at, heading, h=2.4, w=2.6):
        from markings_rules import text_polys
        a = math.radians(heading)
        self.white += text_polys(txt, np.asarray(at, float), np.array([math.sin(a), math.cos(a)]), h, w)

    def zebra(self, a, b, length=4.0, bar=0.5, gap=0.5):
        """A pedestrian crossing from a to b (kerb to kerb), bars `length` long across that line."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.hypot(*(b - a)))
        t = (b - a) / L
        r = np.array([t[1], -t[0]])
        s = 0.35
        while s + bar < L - 0.2:
            p, q = a + t * s, a + t * (s + bar)
            self.yellow.append(Polygon([p - r * length / 2, q - r * length / 2, q + r * length / 2, p + r * length / 2]))
            s += bar + gap

    def hatch(self, P, step=1.6, w=0.35, heading=45.0):
        """A painted island: its outline and slanted bars."""
        g = Polygon(P)
        self.white.append(g.exterior.buffer(0.075).intersection(g.buffer(0.08)))
        a = math.radians(heading)
        t = np.array([math.sin(a), math.cos(a)])
        r = np.array([t[1], -t[0]])
        c = np.array(g.centroid.coords[0])
        for i in np.arange(-60, 60) * step:
            self.white.append(LineString([c + r * i - t * 60, c + r * i + t * 60]).buffer(w / 2, cap_style="flat").intersection(g.buffer(-0.1)))

    def mesh(self, S, mb, lift=0.02):
        """Into the MeshBuilder mb on the surface S; returns how many triangles found no road under them."""
        off = 0
        for mat, L in ((WHITE_P, self.white), (YELLOW_P, self.yellow)):
            V = []
            for g in L:
                for p in getattr(g, "geoms", [g]):
                    if isinstance(p, Polygon) and p.area > 0.004:
                        for t in shapely.constrained_delaunay_triangles(shapely.segmentize(p, 1.0)).geoms:
                            c = np.asarray(t.exterior.coords)[:3]
                            V.append(c if (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) > (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0]) else c[::-1])
            if not V:
                continue
            V = np.concatenate(V) + np.array(ORIGIN)
            z = S.height(V[:, 0], V[:, 1], "high").reshape(-1, 3)
            good = np.isfinite(z).all(1) & (np.ptp(np.nan_to_num(z), axis=1) < 0.4)
            off += int((~good).sum())
            V = np.column_stack([V, z.ravel() + lift])[np.repeat(good, 3)]
            mb.add(mat, V, uvs=V[:, :2], normals=np.repeat([[0, 0, 1.0]], len(V), 0))
        return off


def paint_ffs(p):
    # west: two lanes in, one out
    p.stop((150.5, 34.2), (150.5, 40.4))
    p.line([(127.0, 37.6), (150.2, 37.2)], dash=(3, 1.5))
    p.line([(150.4, 40.55), (136.0, 40.6), (118.0, 39.0)], 0.15)
    for u in (129.0, 141.5):
        p.arrow("left", (u, 39.0), 90)
        p.arrow("straight_right", (u, 35.7), 90)
    # east: two lanes in, one out, the yellow crossing before the lights
    p.stop((197.6, 40.6), (197.6, 46.4))
    p.line([(222.0, 43.4), (198.0, 43.5)], dash=(3, 1.5))
    p.line([(197.8, 40.45), (206.0, 40.6), (228.0, 42.2)], 0.15)
    p.zebra((193.4, 36.8), (193.4, 46.9), 3.4)
    for u in (206.0, 217.0):
        p.arrow("left", (u, 41.9), 270)
        p.arrow("straight_right", (u, 45.0), 270)
    # north and south
    p.stop((165.3, 58.2), (170.3, 58.2))
    p.line([(170.5, 58.0), (170.8, 66.0)], 0.15)
    p.stop((167.9, 19.6), (172.4, 19.6))
    p.line([(167.7, 19.8), (167.2, 9.5)], 0.15)
    # what leads the left turns through the middle
    for q in ([(151.5, 38.9), (163, 40.2), (170.6, 46.5), (173.4, 56)], [(196.0, 41.9), (180, 41.0), (171.0, 34.6), (165.6, 22)]):
        p.line(np.asarray(LineString(chaikin(q)).offset_curve(-1.6).coords), 0.12, dash=(0.6, 0.9))


def chaikin(P, n=3):
    P = np.asarray(P, float)
    for _ in range(n):
        Q = np.empty((2 * len(P) - 2, 2))
        Q[0::2], Q[1::2] = 0.75 * P[:-1] + 0.25 * P[1:], 0.25 * P[:-1] + 0.75 * P[1:]
        P = np.vstack([P[:1], Q, P[-1:]])
    return P


def paint_centro(p):
    p.stop((637.6, 20.9), (638.2, 26.9))
    p.line(chaikin([(604.0, 30.6), (616.0, 29.5), (628.0, 27.5), (637.0, 24.0)]), dash=(3, 1.5))
    for u, v, h in ((611.0, 31.6, 94), (623.0, 30.1, 99)):
        p.arrow("straight_left", (u, v), h)
        p.arrow("straight_right", (u, v - 3.3), h)


def paint_ponte(p):
    # from the west: straight on in the right lane, the left turn beside it, one lane the other way
    p.line([(783.6, 21.9), (800, 21.4), (828, 20.2)], 0.15)
    p.line([(782.0, 25.8), (800.0, 24.9), (833.2, 23.0)], dash=(3, 1.5))
    p.line([(782.6, 27.6), (795.0, 28.3), (833.4, 26.6)], 0.15)
    p.stop((833.6, 19.6), (833.6, 26.4))
    for u in (793.0, 805.5, 818.0):
        v = np.interp(u, (782, 800, 833), (25.8, 24.9, 23.0))
        p.arrow("straight_right" if u > 810 else "straight", (u, v - 1.7), 93)
        p.arrow("left", (u, v + 1.65), 93)
    p.line([(785.0, 31.4), (828.0, 30.4)], 0.15)
    # from the east
    p.stop((857.8, 23.0), (857.8, 29.0))
    p.line([(858.0, 26.0), (884.0, 25.2)], dash=(3, 1.5))
    p.line([(857.8, 22.7), (870.0, 22.6), (887.0, 22.8)], 0.15)
    p.line([(849.5, 29.5), (884.0, 28.2)], 0.15)
    p.line([(850.0, 19.4), (887.0, 18.4)], 0.15)
    for u in (866.0, 879.0):
        p.arrow("left", (u, 24.3), 270)
    p.arrow("straight_right", (866.0, 27.4), 270)
    p.text("LUGANO", (877.0, 27.0), 270, 3.4, 2.5)


# ------------------------------------------------------------------ portals, posts, signs
def arredo(m, d, A, z):
    """Everything that stands along the road and has to do with the lights."""
    k.LAMPS.clear()
    gz = lambda w: (lambda r: z(*w.at(0.0, r)))
    two = [("sign", 0.0, 2.0, 0.62, 0.55, "tri_giu"), ("sign", 0.0, 1.36, 0.6, 0.6, "tondo_rotonda")]
    # station junction, from the west
    w = Way((151.6, 37.1), 90)
    k.portal(m, d, A, w, gz(w), 5.5, -3.9, h=6.6, items=[("head", -2.9, "_sx"), ("sign", -0.75, 2.5, 1.65, "ffs_blu", -0.35), ("head", 1.4, "_su"), ("sign", 2.9, 0.9, 1.2, "no_dx_testo", -0.2)],
             post_items=[("head", 0.0, 2.35, ""), ("sign", 0.0, 3.75, 0.62, 0.62, "rombo_principale"), ("sign", 0.0, 4.5, 1.0, 0.26, "cadenazzo")])
    # from the east
    w = Way((196.6, 43.6), 270)
    k.portal(m, d, A, w, gz(w), 4.6, -3.0, h=6.6, items=[("head", -1.9, "_sx"), ("head", 1.4, "_su"), ("sign", -0.25, 1.9, 1.2, "bellinzona_su", -0.3)],
             post_items=[("head", 0.0, 2.35, ""), ("sign", 0.0, 3.75, 0.62, 0.62, "rombo_principale"), ("sign", 0.0, 4.5, 1.0, 0.26, "cadenazzo")])
    for p, h, dr_ in (((163.9, 58.0), 180, 0.0), ((174.0, 19.4), 0, 0.0)):
        palo_semaforo(m, d, A, Way(p, h), z, "")
    # Centro roundabout, from the west: the portal over both lanes, one post on the splitter
    w = Way((636.4, 23.9), 90)
    k.portal(m, d, A, w, gz(w), 3.8, -4.0, h=6.5, second=True, items=[("sign", -1.65, 2.15, 1.4, "c_bellinzona", -0.25), ("sign", 1.65, 2.15, 1.4, "c_lugano", -0.25)],
             post_items=[*two, ("head", 0.0, 2.75, "")], second_items=[*two, ("head", 0.0, 2.75, "")])
    # from the east
    w = Way((683.6, 34.6), 265)
    k.portal(m, d, A, w, gz(w), 4.4, -4.3, h=6.5, second=True, items=[("sign", 0.0, 3.0, 1.4, "bellinzona_est", -0.25)],
             post_items=[*two, ("head", 0.0, 2.75, "")], second_items=[*two, ("head", 0.0, 2.75, "")])
    # from Monte Ceneri
    w = Way((680.0, 14.0), 318)
    palo_semaforo(m, d, A, w, z, "", more=[("tri_giu", 0.62, 0.55), ("tondo_rotonda", 0.6, 0.6)])
    # the blue signs of the roundabout
    cartello(m, d, A, Way((588.6, 27.0), 90), z, "preavviso", 2.3, 2.65, 1.5)
    cartello(m, d, A, Way((683.2, 27.4), 90), z, "blocco_est", 2.7, 2.5, 0.9)
    cartello(m, d, A, Way((674.2, 8.7), 128), z, "fr_lugano", 1.9, 0.5, 0.75)
    cartello(m, d, A, Way((657.5, 3.4), 138), z, "passo", 2.6, 1.95, 1.7, col=(196, 199, 202))
    # Al Ponte, from the west: heads on a short arm, the second post on the splitter for the left turn
    cartello(m, d, A, Way((781.0, 19.7), 92), z, "corsie_ponte", 2.1, 2.6, 1.6)
    w = Way((834.4, 22.4), 91)
    k.portal(m, d, A, w, lambda r: z(*w.at(-1.5, 2.0)) + 0.1, 3.75, -2.6, h=6.4, items=[("head", -1.9, "_sx"), ("head", 1.6, "_su")],
             post_items=[("head", 0.0, 2.35, ""), ("sign", 0.0, 3.75, 0.62, 0.62, "rombo_principale"), ("sign", 0.0, 1.55, 0.9, 0.24, "scuole")])
    w = Way((859.0, 26.0), 270)
    k.portal(m, d, A, w, gz(w), 5.0, -2.9, h=6.4, items=[("head", -1.7, "_sx"), ("sign", 0.1, 1.9, 1.2, "lugano_su", -0.3), ("head", 1.9, "_su")],
             post_items=[("head", 0.0, 2.35, ""), ("sign", 0.0, 3.75, 0.62, 0.62, "rombo_principale")])
    palo_semaforo(m, d, A, Way((840.4, 32.6), 180), z, "")
    palo_semaforo(m, d, A, Way((853.6, 15.0), 340), z, "")
    # the cameras and the control box of the works
    for u, v in ((149.6, 30.6), (633.6, 18.8), (836.6, 17.2)):
        g = z(u, v)
        m.box(METAL, u - 0.45, u + 0.45, v - 0.2, v + 0.2, g - 0.1, g + 1.35, (188, 192, 190), skip=("-z",))
        m.box(METAL, u - 0.48, u + 0.48, v - 0.23, v + 0.23, g + 1.35, g + 1.4, (120, 124, 126), skip=("-z",))


def palo_semaforo(m, d, A, w, z, arrow, more=()):
    """The plain post of the side roads: a head at eye height, signs over it."""
    p = w.at()
    g = z(*p)
    s = w.side(0.0, -1.0, 1.0)
    h = 3.5 + sum(q[2] + 0.05 for q in more)
    k.tube(m, [(p[0], p[1], g - 0.25), (p[0], p[1], g + h)], 0.057, GALV)
    k.signal_head(m, d, A, s, 1.0, g + 2.35, arrow, o=0.06)
    zz = g + 3.5
    for cell, a, b in more:
        k.plate_sign(m, d, A, s, 1.0, zz, a, b, cell, 0.07)
        zz += b + 0.05


def cartello(m, d, A, w, z, cell, a, b, foot, col=GALV):
    """A large sign on two posts."""
    s = w.side(0.0, -a / 2, a / 2)
    g = z(*w.at())
    for x in ((0.22 * a, 0.78 * a) if a > 1.2 else (a / 2,)):
        q = s.uv(x)
        k.tube(m, [(q[0], q[1], g - 0.3), (q[0], q[1], g + foot + b - 0.05)], 0.05, col)
    k.plate_sign(m, d, A, s, a / 2, g + foot, a, b, cell, 0.07)


def textures():
    from cadenazzo_centro import lane_cells
    from cadenazzo_ovest import road_cells
    rng = np.random.default_rng(2614)
    A = ck.dr.Atlas(4096)
    k.segnali(A)
    lane_cells(A)
    road_cells(A)
    A.put("bellinzona_su", k.cartello_corsia(420, 266, [("num", ("2",)), ("t", "Lugano")], "su", 0.17))
    A.put("bellinzona_est", k.cartello_corsia(640, 300, [("num", ("2", "13")), ("t", "Locarno")], "giu", 0.5))
    A.put("lugano_su", k.cartello_corsia(420, 266, [("num", ("2",)), ("t", "Lugano")], "su", 0.17))
    A.put("scuole", testo("Scuole →", 300, 80, (250, 250, 248, 255), (20, 20, 22), 52, INTER_B))
    return k.files_of(A, rng), A


class Strada:
    F = k.FRAME
    ZLO, ZHI = 400.0, 401.0                              # cuts nothing (clean() has done it)
    HEIGHT = None

    def outline(self):
        return box(499, 24, 501, 26)

    def build(self, A, g):
        arredo(self.m, self.d, A, Strada.HEIGHT)
        Verde(self.m, self.d, A, Strada.HEIGHT)


def Verde(m, d, A, z):
    """The clipped hedges, the double guard rail before Al Ponte and the benches on the grass bank."""
    k.guardrail(m, d, [(766.0, 34.9), (800.0, 34.0), (822.0, 33.6)][::-1], z, double=True)
    k.guardrail(m, d, [(p[0], p[1] - 1.3) for p in RAIL_EAST][::-1], z, double=True)
    for u in (236.0, 251.0):
        v = 51.6
        g = z(u, v)
        s = k.Side((u + 0.9, v), (u - 0.9, v))
        for q in (0.0, 0.14, 0.28):
            bx(m, s, 0, 1.8, g + 0.43, g + 0.47, (150, 112, 74), -0.02 + q, -0.12 + q)
        for q in (0.62, 0.76):
            bx(m, s, 0, 1.8, g + q, g + q + 0.09, (150, 112, 74), -0.17, -0.2)
        for x in (0.25, 1.5):
            bx(m, s, x, x + 0.06, g - 0.1, g + 0.85, (70, 74, 78), -0.2, -0.24)
            bx(m, s, x, x + 0.06, g - 0.1, g + 0.43, (70, 74, 78), 0.24, 0.2)


# ------------------------------------------------------------------ trees
SHAPES = {"tree_aspen_forest_a": 15.56, "tree_beech_small_d": 11.71, "tree_oak_large_b": 15.89}


def tree_plan():
    """(u, v, height, kind): the poplars of the bank and of the stretch to Al Ponte, the planes at the station."""
    rng = np.random.default_rng(1874)
    out = [(u, v, h, "tree_beech_small_d") for u, v, h in ((228, 53.5, 14), (241, 54.5, 15), (256, 55, 14.5), (268, 54, 13.5))]
    for u in np.arange(338, 470, 8.5):
        out.append((u, 47.6 + rng.uniform(-0.4, 0.4), rng.uniform(13, 18), "tree_aspen_forest_a"))
    for u in np.arange(486, 604, 7.5):
        out.append((u, 44.0 - (u - 486) * 0.012 + rng.uniform(-0.3, 0.3), rng.uniform(12, 17), "tree_aspen_forest_a"))
    for u in np.arange(697, 822, 5.2):
        out.append((u, 38.4 - (u - 697) * 0.021 + rng.uniform(-0.25, 0.25), rng.uniform(17, 22), "tree_aspen_forest_a"))
    return out


def plant(root, footprints, z):
    """Trees into the forest, and out of it what stands in the new buildings, on the junction and in the way."""
    from lugano_lago import _replace
    lvl = os.path.join(root, "levels", LEVEL_NAME)
    if not os.path.isdir(os.path.join(lvl, "forest")):
        return 0
    paved = surface(root, ("asphalt", "sidewalk", "path"))
    g = ck.Ground(root, f"levels/{LEVEL_NAME}")
    away = shapely.union_all([*footprints, Point(FFS).buffer(17.5), *VIEW])
    rows, have, gone = {}, [], 0
    for f in glob.glob(os.path.join(lvl, "forest", "*.forest4.json")):
        t = os.path.basename(f).split(".")[0]
        L = [l for l in open(f).read().splitlines() if l.strip()]
        P = np.array([json.loads(l)["pos"][:2] for l in L]).reshape(-1, 2)
        if not len(P):
            continue
        near = (np.abs(P[:, 0] - ORIGIN[0] - 510) < 460) & (np.abs(P[:, 1] - ORIGIN[1] - 20) < 90)
        if not near.any():
            continue
        tree = t.startswith(("tree_", "holm", "cypress_tree", "far_"))
        kill = near & inside(away if not tree else shapely.union_all([away.buffer(1.2), *STRIPS]), P)
        gone += int(kill.sum())
        rows[t] = [[l for l, q in zip(L, kill) if not q], bool(kill.any())]
        if t.startswith(("tree_", "holm", "cypress_tree")):
            have.append(P[near & ~kill])
    have = np.concatenate(have) if have else np.zeros((0, 2))
    rng = np.random.default_rng(5)
    n = 0
    a = np.linspace(0, 2 * math.pi, 9)

    def free(u, v):
        """Grass under the trunk, no paving, no house."""
        x, y = ORIGIN[0] + u, ORIGIN[1] + v
        top = paved.height(x + 0.55 * np.cos(a), y + 0.55 * np.sin(a), "high")
        return not (np.isfinite(top) & (top > g(x, y) - 0.04)).any() and shapely.distance(away, Point(u, v)) > 1.5

    for u, v, h, t in tree_plan():
        v = next((v + e for e in (0, 0.5, -0.5, 1, -1, 1.6, -1.6, 2.2, -2.2) if free(u, v + e)), None)
        if v is None:
            continue
        x, y = ORIGIN[0] + u, ORIGIN[1] + v
        if len(have) and np.hypot(have[:, 0] - x, have[:, 1] - y).min() < 3.0:
            continue
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        if t not in rows:
            rows[t] = [open(f).read().splitlines() if os.path.exists(f) else [], True]
        rows[t][1] = True
        rows[t][0].append(json.dumps({"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(z(u, v) - 0.1, 3)],
                                      "rotationMatrix": bng.rot_local_x_to(rng.uniform(0, 2 * math.pi)),
                                      "scale": round(h / SHAPES[t], 4), "type": t}, separators=(",", ":")))
        n += 1
    for t, (L, changed) in rows.items():
        if changed:
            _replace(os.path.join(lvl, "forest", f"{t}.forest4.json"), "\n".join(L) + "\n" if L else "")
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    new = {}
    for t in SHAPES:
        if t not in managed and any(json.loads(l)["type"] == t for l in rows.get(t, [[]])[0]):
            like = next((dict(q) for n_, q in managed.items() if n_.startswith("tree_beech") or n_.startswith("tree_aspen")), None)
            if like:
                old = like["name"]
                new[t] = json.loads(json.dumps(like).replace(old, t))
                new[t]["persistentId"] = bng.pid()
    if new:
        _replace(md, json.dumps({**managed, **new}, indent=1))
    print(f"cadenazzo: {n} trees planted, {gone} plants and props out of the way, new kinds {sorted(new)}", flush=True)
    return n


# ------------------------------------------------------------------ the AI roads of the station junction
def ai_roads(root):
    """The ring's one-way pieces become four roads that meet in the middle, the way the lanes are painted."""
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    f = f"{lv}/main/MissionGroup/AIRoads/items.level.json"
    rows = [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
    c = np.array([ORIGIN[0] + FFS[0], ORIGIN[1] + FFS[1]])
    near = lambda n: float(np.hypot(n[0] - c[0], n[1] - c[1]))
    ring, arms, keep = [], [], []
    for o in rows:
        N = o.get("nodes") or []
        r = [near(n) for n in N]
        if o.get("class") != "DecalRoad" or not r or min(r) > 15.0:
            keep.append(o)
        elif max(r) < 15.0:
            ring.append(o)
        elif max(r) < 75.0 and o.get("oneWay") and min(r[0], r[-1]) < 15.0:
            arms.append(o)
        else:
            keep.append(o)
    if not ring or not arms:
        print("cadenazzo: no ring of AI roads at the station, left as it is", flush=True)
        return 0
    far = {}
    for o in arms:
        n = max((o["nodes"][0], o["nodes"][-1]), key=near)
        far.setdefault(tuple(np.round(n[:2], 1)), []).append((o, n))
    zc = float(np.mean([n[2] for o in ring for n in o["nodes"]]))
    mid = [float(c[0]), float(c[1]) + 0.8, zc, 7.0]
    # the way between the joint and the middle, by side: where the arm's axis runs, and its width
    via = {"E": [(205, 41.6, 9.0), (196, 41.3, 9.6), (184, 41.0, 9.0)], "W": [(130, 37.7, 7.0), (148, 37.2, 6.4), (160, 38.4, 6.4)],
           "N": [(170.6, 58, 8.0), (170.8, 50, 7.0)], "S": [(167.8, 18, 6.5), (169.2, 28, 7.0)]}
    for (x, y), L in far.items():
        u, v = x - ORIGIN[0] - FFS[0], y - ORIGIN[1] - FFS[1]
        side = ("E" if u > 0 else "W") if abs(u) > abs(v) else ("N" if v > 0 else "S")
        o, n = L[0]
        q = {a: b for a, b in o.items() if a not in ("nodes", "persistentId", "gatedRoad", "oneWay", "flipDirection", "lanesLeft", "lanesRight")}
        zj = float(n[2])
        D = near(n)
        pts = [[ORIGIN[0] + a, ORIGIN[1] + b, zj + (zc - zj) * (1 - math.hypot(a - FFS[0], b - FFS[1]) / D), w] for a, b, w in via[side] if math.hypot(a - FFS[0], b - FFS[1]) < D - 3]
        nodes = [[float(t) for t in n[:4]], *pts, mid]
        if len(L) > 1:                                   # in and out: one road with two ways
            q.update(autoLanes=False, lanesLeft=1, lanesRight=1)
        else:
            q.update(oneWay=True, lanesLeft=0, lanesRight=1)
            if near(o["nodes"][0]) < near(o["nodes"][-1]):
                nodes = nodes[::-1]
        q.update(name=f"cadenazzo_ffs_{side}", nodes=nodes, position=nodes[0][:3], persistentId=bng.pid())
        q["class"] = "DecalRoad"
        keep.append(q)
    new = {f: ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")}
    s = f"{lv}/signals.json"
    if s in zi.NameToInfo:
        sig = json.loads(zi.read(s))
        old = sig.get("instances") or []
        sig["instances"] = [i for i in old if not (near(i["pos"]) < 32.0 and i["name"].startswith(("give_way", "stop")))]
        if len(sig["instances"]) != len(old):
            new[s] = json.dumps(sig, indent=1).encode("utf-8")
    write(zi, new)
    print(f"cadenazzo: {len(ring)} pieces of the ring and {len(arms)} one-way arms -> {len(far)} roads", flush=True)
    return len(far)


# ------------------------------------------------------------------ deck and paint as road shapes
def road_shapes(root):
    """The asphalt over the old island and the new paint, among the level's own road shapes: the steps after this one
    (the ground under the roads, the lights that look for a stop line, the drive check) read them there."""
    from road_mesh import TriSurface
    S = surface(root)
    T = deck(S)
    P = patches(S, surface(root, ("asphalt", "sidewalk", "path")))
    lower_ground(root, [(Point(FFS).buffer(RING), T), *P])
    T = np.concatenate([T, *(t for _, t in P)])
    A = np.stack([S.t[:, 0], S.t[:, 1], S.t[:, 2]], 1)
    S2 = TriSurface(np.concatenate([A, T]))
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    new = {}
    p = Paint()
    paint_ffs(p)
    paint_centro(p)
    paint_ponte(p)
    mbp, mbd = bng.MeshBuilder(), bng.MeshBuilder()
    off = p.mesh(S2, mbp)
    V = T.reshape(-1, 3)
    mbd.add(ASPHALT, V, uvs=V[:, :2] / UV, normals=np.repeat([[0, 0, 1.0]], len(V), 0))
    for mb, group, name, at, col in ((mbd, "surfaces", "cadenazzo_deck", (ORIGIN[0] + FFS[0], ORIGIN[1] + FFS[1], 0.0), True),
                                     (mbp, "markings", "cadenazzo_paint", (ORIGIN[0] + 500, ORIGIN[1] + 25, 0.0), False)):
        rel = f"{lv}/art/shapes/roads/{name}.dae"
        with tempfile.TemporaryDirectory() as tmp:
            q = os.path.join(tmp, "a.dae")
            mb.write_dae(q, name=name, origin=np.array(at), orient=False)
            new[rel] = open(q, "rb").read()
        f = f"{lv}/main/MissionGroup/roads/{group}/items.level.json"
        rows = [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
        rows = [o for o in rows if o.get("shapeName") != "/" + rel]
        rows.append({**bng.tsstatic("/" + rel, np.array(at), collision=col), "__parent": next((o["__parent"] for o in rows if "__parent" in o), group)})
        new[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in rows) + "\n").encode("utf-8")
    write(zi, new)
    print(f"cadenazzo: asphalt over the old island {len(T)} triangles, paint {mbp.triangle_count()} triangles, {off} off the road", flush=True)
    return off
