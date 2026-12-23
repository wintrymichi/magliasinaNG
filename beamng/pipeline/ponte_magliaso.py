"""The two bridges over the Magliasina at the Magliaso roundabout, beside Ristorante Da Renato, as the open street
photos show them (v3.2, thread "Rifare il ponte di Magliaso dalle foto", michi 2026-12-17: "non mi convince mai, e'
sempre tutto storto e sbagliato").

Up to v3.2 both decks (bridges.survey_geometry, v3.1) carried the same 1 m concrete parapets, and nothing else:
- the Via Cantonale bridge (ponti.json segs 39 and 238) has, in the photos of 2012-2021, a concrete edge beam on each
  side with a galvanised railing of vertical bars on it, a raised pavement along the west edge (towards the old
  bridge) and a narrower one along the east edge;
- the old bridge upstream (seg 2014), from the car park of Da Renato to the car park by the roundabout, is a riveted
  iron lattice girder bridge painted rust red: two trusses 6.5 m apart (swissSURFACE3D) about 1.6 m high, a dense
  lattice of crossing flat bars between a top and a bottom chord, verticals, and a granite pillar with a cap at each
  of its four corners.

This step takes the old parapets out of the road shapes (the mp_bridge_parapet triangles over the two decks) and adds
one shape with the new pieces, on the drivable deck tops the build made (read from the road meshes: they agree with
the LiDAR within +-15 cm). The deck tops, the AI roads and the river stay as they are. The lines come from the
cadastral survey (SOSF/SOLI ponte_passerella) and the LiDAR, in dati/ponte_magliaso.json.

A finishing step (after vineyards_ground, before lod); alone: python build_level.py --finish ponte_magliaso.
Not idempotent: it refuses a level that has the shape already.
"""
import json, math, os, re, time, zipfile
import numpy as np
import shapely
from PIL import Image
import bng
import optimize_level
from config import LEVEL_NAME, PROJECT

DATA = os.path.join(PROJECT, "dati", "ponte_magliaso.json")
GROUP = "ponte_magliaso"
CUT_MATS = ("mp_bridge_parapet",)        # the old parapets of the two decks
CUT_NEAR = 4.5                           # m round the deck outlines: 2.5 left stubs of the parapets (up to 3.8 m out)
TOP_MATS = ("mp_road_asphalt", "mp_sidewalk", "mp_hard_asphalt")
LOW_MATS = ("mp_sidewalk", "mp_sidewalk_kerb", "mp_hard_asphalt", "mp_hard_bank", "mp_road_wall")
LOW_Z = 299.5            # under the bridges: survey paving and skirts down the banks lower than this go (white teeth)
# the channel between the two bridges (photos: granite slab bed, upright banks, paved landings at road level)
BED_Z = 294.5            # m, under every water face there (294.6-296.0)
LANDING_DOWN = 0.02      # the landings lie this far under the road tops round them (the asphalt wins where both are)
# street signs standing on the carriageway at the roundabout entry (pole on asphalt, in or near an AI lane)
SIGN_SHAPES = ("art/shapes/props/props_signs.dae", "art/shapes/props/props_signs_v28.dae",
               "art/shapes/props/props_poles.dae", "art/shapes/signs/dir/direction_signs.dae")
POLE_MATS = ("mp_ch_pole", "mp_pole_steel", "mp_dir_pole", "mp_pole")
SIGN_R = 45.0            # m round the bridges
SIGN_CLEAR = 1.5         # m: a pole on asphalt closer than this to an AI road's edge goes
WALL_IN_ROAD_R = 0.25    # a survey wall triangle whose middle lies on the asphalt (within this) by a deck
WALL_IN_ROAD_UP = 0.6    # and stands no higher than this over it is a stub in the road: it goes
SIGN_KEEP = 1.6          # m round a removed pole: its plates (nearer to it than to any kept pole)

# the Cantonale deck (photos): edge beam, railing, pavements
BEAM_W = 0.30            # m, the concrete edge beam
BEAM_UP = 0.15           # m over the pavement
FASCIA = 1.35            # m of the beam's outer face under the road top (hides the deck skirt, mp_road_wall, down to its foot)
KERB = 0.12              # m, the pavements over the road
RAMP = 1.5               # m along the line at each end where a pavement comes down to the road
RAIL_H = 1.05            # m over the beam top, the handrail
POST_STEP = 2.0
BAR_STEP = 0.125
# the old lattice bridge
TRUSS_H = 1.62           # top chord's top over the deck (LiDAR 303.1 over 301.48)
CHORD_LOW = 0.45         # the bottom chord reaches this far under the deck
PANEL = 2.2              # m between verticals
LATTICE = 0.55           # m between the crossing bars along the truss
PILLAR = 0.85            # m, the granite pillars (square)
PILLAR_UP = 1.35         # m over the deck to the cap
# colours (sRGB) from the photos
GALV = (176, 180, 178)
RUST = (138, 66, 40)
GRANITE = (196, 192, 184)
CONCRETE = (190, 188, 182)


def load():
    return json.load(open(DATA, encoding="utf-8"))


# ------------------------------------------------------------------ the deck tops of the built level
class Tops:
    """The highest road top face at (x, y), on a 0.25 m grid over a window (read from the road shapes)."""

    def __init__(self, tris, box, cell=0.25):
        self.x0, self.y0, x1, y1 = box
        self.c = cell
        nx, ny = int((x1 - self.x0) / cell) + 1, int((y1 - self.y0) / cell) + 1
        Z = np.full((ny, nx), np.nan)
        gx = self.x0 + np.arange(nx) * cell
        gy = self.y0 + np.arange(ny) * cell
        for a, b, c in tris:
            xs, ys = (a[0], b[0], c[0]), (a[1], b[1], c[1])
            j0, j1 = np.searchsorted(gx, min(xs)), np.searchsorted(gx, max(xs), "right")
            i0, i1 = np.searchsorted(gy, min(ys)), np.searchsorted(gy, max(ys), "right")
            if j1 <= j0 or i1 <= i0:
                continue
            X, Y = np.meshgrid(gx[j0:j1], gy[i0:i1])
            v0, v1 = b - a, c - a
            d = v0[0] * v1[1] - v0[1] * v1[0]
            if abs(d) < 1e-9:
                continue
            px, py = X - a[0], Y - a[1]
            u = (px * v1[1] - py * v1[0]) / d
            w = (v0[0] * py - v0[1] * px) / d
            ins = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
            z = a[2] + u * v0[2] + w * v1[2]
            sub = Z[i0:i1, j0:j1]
            sub[ins] = np.fmax(sub[ins], z[ins])
        self.Z = Z

    def at(self, x, y, r=0.6):
        """The top at (x, y): the grid cell, or the nearest filled cell within r m."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        out = np.full(x.shape, np.nan)
        k = int(math.ceil(r / self.c))
        for n in range(len(x)):
            j, i = int(round((x[n] - self.x0) / self.c)), int(round((y[n] - self.y0) / self.c))
            for rad in range(k + 1):
                sub = self.Z[max(i - rad, 0):i + rad + 1, max(j - rad, 0):j + rad + 1]
                if np.isfinite(sub).any():
                    out[n] = np.nanmax(sub) if rad else np.nanmax(sub)
                    break
        return out


def top_triangles(zi, box, mats=TOP_MATS):
    """The up faces of the road top materials in box, level coordinates (k, 3, 3)."""
    x0, y0, x1, y1 = box
    T = []
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/roads/" not in f:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if abs(pos[0] - (x0 + x1) / 2) > 700 or abs(pos[1] - (y0 + y1) / 2) > 700:
                continue
            for mat, t in _parts(zi.read(sn).decode("utf-8")):
                if mat not in mats:
                    continue
                t = t + pos
                c = t.mean(1)
                k = (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)
                t = t[k]
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                T.append(t[n[:, 2] > 0.5 * np.linalg.norm(n, axis=1)])
    return np.concatenate(T) if T else np.zeros((0, 3, 3))


def _parts(s):
    """[(material, triangles (k, 3, 3))] of the FIRST geometry of a DAE (after lod a shape has far levels too)."""
    g = re.search(r'<geometry id="([^"]+)".*?</geometry>', s, re.S)
    if not g:
        return []
    G, gid = g.group(0), g.group(1)
    pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
    V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3)
    out = []
    for b in re.finditer(r'<triangles material="([^"]+)-mat" count="\d+">(.*?)<p>([^<]*)</p>', G, re.S):
        stride = len(re.findall(r'<input ', b.group(2)))
        idx = np.fromstring(b.group(3), np.int64, sep=" ").reshape(-1, 3, stride)
        out.append((b.group(1), V[idx[:, :, 0]]))
    return out


# ------------------------------------------------------------------ mesh helpers
class Mesh:
    def __init__(self):
        self.parts = {}

    def tri(self, mat, P, col, uv=None):
        P = np.asarray(P, float)
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if uv is None:
            ax = np.argmax(np.abs(n))
            ij = [(1, 2), (0, 2), (0, 1)][ax]
            uv = P[:, ij] / 2.0
        d = self.parts.setdefault(mat, ([], [], [], []))
        d[0].append(P)
        d[1].append(np.repeat((n / max(np.linalg.norm(n), 1e-12))[None], 3, 0))
        d[2].append(np.asarray(uv, float))
        d[3].append(np.repeat(np.asarray([*col, 255], float)[None] / 255.0, 3, 0))

    def quad(self, mat, a, b, c, d, col):
        """a-b-c-d counter-clockwise seen from the side it faces."""
        self.tri(mat, [a, b, c], col)
        self.tri(mat, [a, c, d], col)

    def prism(self, mat, base, z0, z1, col, top=True, bottom=False):
        """A vertical prism over a convex polygon (counter-clockwise (n, 2)), z0/z1 scalars or per corner."""
        base = np.asarray(base, float)
        n = len(base)
        z0 = np.broadcast_to(np.asarray(z0, float), (n,))
        z1 = np.broadcast_to(np.asarray(z1, float), (n,))
        lo = np.c_[base, z0]
        hi = np.c_[base, z1]
        for i in range(n):
            j = (i + 1) % n
            self.quad(mat, lo[i], lo[j], hi[j], hi[i], col)
        if top:
            for i in range(1, n - 1):
                self.tri(mat, [hi[0], hi[i], hi[i + 1]], col)
        if bottom:
            for i in range(1, n - 1):
                self.tri(mat, [lo[0], lo[i + 1], lo[i]], col)

    def bar(self, mat, a, b, w, h, col, up=(0, 0, 1.0)):
        """A bar of section w (across, horizontal) x h (along `up`) from point a to point b (centre line)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        up = np.asarray(up, float)
        e1 = np.cross(up, d)
        if np.linalg.norm(e1) < 1e-6:
            e1 = np.cross([1.0, 0, 0], d)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        c = [e1 * w / 2 + e2 * h / 2, -e1 * w / 2 + e2 * h / 2, -e1 * w / 2 - e2 * h / 2, e1 * w / 2 - e2 * h / 2]
        for i in range(4):
            j = (i + 1) % 4
            self.quad(mat, a + c[i], a + c[j], b + c[j], b + c[i], col)
        self.quad(mat, b + c[0], b + c[1], b + c[2], b + c[3], col)
        self.quad(mat, a + c[3], a + c[2], a + c[1], a + c[0], col)

    def builder(self):
        mb = bng.MeshBuilder()
        for mat, (P, Nn, UV, C) in self.parts.items():
            mb.add(mat, np.concatenate(P).reshape(-1, 3), uvs=np.concatenate(UV).reshape(-1, 2),
                   normals=np.concatenate(Nn).reshape(-1, 3), colors=np.concatenate(C).reshape(-1, 4))
        return mb


def _quad_out(m, mat, a, b, c, d, col, out):
    """A quad facing `out` whatever the corner order."""
    n = np.cross(np.asarray(b) - a, np.asarray(c) - a)
    if np.dot(n, out) < 0:
        a, b, c, d = a, d, c, b
    m.quad(mat, a, b, c, d, col)


# ------------------------------------------------------------------ the Cantonale deck
def _line(P, step):
    """Points every <= step m along a polyline, their tangents and the distance from the start."""
    ls = shapely.LineString(P)
    s = np.linspace(0, ls.length, max(int(math.ceil(ls.length / step)), 1) + 1)
    Q = np.array([ls.interpolate(v).coords[0] for v in s])
    T = np.gradient(Q, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    return Q, T, s, ls.length


def railing(m, c, zb, s, L, tan):
    """Galvanised railing of vertical bars along the line c (n, 2) standing on heights zb, s the distance along it."""
    for zz, w, hh in ((RAIL_H, 0.06, 0.05), (0.10, 0.05, 0.04), (RAIL_H - 0.10, 0.04, 0.04)):
        R = np.c_[c, zb + zz]
        for k in range(len(R) - 1):
            m.bar("mp_ponte_galv", R[k], R[k + 1], w, hh, GALV)
    posts = np.arange(0.15, L - 0.1, POST_STEP).tolist() + [L - 0.15]
    up = np.r_[tan, 0.0]
    for sp in posts:
        p = np.array([np.interp(sp, s, c[:, 0]), np.interp(sp, s, c[:, 1])])
        z0 = np.interp(sp, s, zb)
        m.bar("mp_ponte_galv", np.r_[p, z0], np.r_[p, z0 + RAIL_H + 0.03], 0.06, 0.06, GALV, up=up)
    nb = 0
    for sp in np.arange(0.15 + BAR_STEP / 2, L - 0.15, BAR_STEP):
        if min(abs(sp - q) for q in posts) < 0.06:
            continue
        p = np.array([np.interp(sp, s, c[:, 0]), np.interp(sp, s, c[:, 1])])
        z0 = np.interp(sp, s, zb)
        m.bar("mp_ponte_galv", np.r_[p, z0 + 0.10], np.r_[p, z0 + RAIL_H - 0.10], 0.018, 0.018, GALV, up=up)
        nb += 1
    return posts, nb


def cantonale_edge(m, tops, P, inside, walk, stats, name):
    """Edge beam, railing and pavement along one edge line P of the Cantonale deck."""
    Q, Tn, s, L = _line(np.asarray(P, float), 0.5)
    N = np.c_[-Tn[:, 1], Tn[:, 0]]
    if np.dot(np.asarray(inside) - Q.mean(0), N.mean(0)) < 0:
        N = -N                                                   # N points into the deck
    zr = tops.at(*(Q + N * (BEAM_W + walk + 0.4)).T)            # the carriageway beside the pavement
    zr = np.where(np.isfinite(zr), zr, np.nanmedian(zr))
    zr = np.convolve(np.pad(zr, 2, mode="edge"), np.ones(5) / 5, "valid")   # no steps from the grid
    ramp = np.clip(np.minimum(s, L - s) / RAMP, 0, 1)
    zw = zr + KERB * ramp                                        # pavement top
    zb = zr + KERB + BEAM_UP                                     # beam top (does not ramp: it is the parapet)
    o = Q                                                        # outer edge
    i1 = Q + N * BEAM_W                                          # beam inner face
    i2 = Q + N * (BEAM_W + walk)                                 # kerb line
    up = np.array([0, 0, 1.0])
    for k in range(len(Q) - 1):
        a, b = k, k + 1
        out = np.r_[-N[k], 0.0]
        # beam: outer fascia down under the deck, top, inner face down to the pavement
        _quad_out(m, "mp_bridge_parapet", np.r_[o[a], zr[a] - FASCIA], np.r_[o[b], zr[b] - FASCIA], np.r_[o[b], zb[b]],
                  np.r_[o[a], zb[a]], CONCRETE, out)
        _quad_out(m, "mp_bridge_parapet", np.r_[o[a], zb[a]], np.r_[o[b], zb[b]], np.r_[i1[b], zb[b]], np.r_[i1[a], zb[a]],
                  CONCRETE, up)
        _quad_out(m, "mp_bridge_parapet", np.r_[i1[a], zw[a] - 0.02], np.r_[i1[b], zw[b] - 0.02], np.r_[i1[b], zb[b]],
                  np.r_[i1[a], zb[a]], CONCRETE, -out)
        _quad_out(m, "mp_bridge_parapet", np.r_[o[a], zr[a] - FASCIA], np.r_[o[b], zr[b] - FASCIA],
                  np.r_[i1[b], zr[b] - FASCIA], np.r_[i1[a], zr[a] - FASCIA], CONCRETE, -up)
        # pavement top and kerb face
        _quad_out(m, "mp_sidewalk", np.r_[i1[a], zw[a]], np.r_[i1[b], zw[b]], np.r_[i2[b], zw[b]], np.r_[i2[a], zw[a]],
                  (255, 255, 255), up)
        _quad_out(m, "mp_sidewalk_kerb", np.r_[i2[a], zr[a] - 0.03], np.r_[i2[b], zr[b] - 0.03], np.r_[i2[b], zw[b]],
                  np.r_[i2[a], zw[a]], (255, 255, 255), -out)
    for k, sgn in ((0, -1.0), (len(Q) - 1, 1.0)):              # beam ends
        e = np.r_[Tn[k] * sgn, 0.0]
        _quad_out(m, "mp_bridge_parapet", np.r_[o[k], zr[k] - FASCIA], np.r_[i1[k], zr[k] - FASCIA], np.r_[i1[k], zb[k]],
                  np.r_[o[k], zb[k]], CONCRETE, e)
    # railing on the beam, 0.12 m in from the outer edge
    posts, nb = railing(m, Q + N * 0.12, zb, s, L, Tn[0])
    stats[name] = {"length_m": round(L, 1), "posts": len(posts), "bars": nb, "pavement_m": walk,
                   "road_z": [round(float(zr.min()), 2), round(float(zr.max()), 2)]}


# ------------------------------------------------------------------ the old lattice bridge
def lattice(m, tops, spec, stats):
    sw, ne = np.asarray(spec["sw"], float), np.asarray(spec["ne"], float)
    a0, a1 = sw.mean(0), ne.mean(0)
    L = float(np.linalg.norm(a1 - a0))
    t = (a1 - a0) / L
    n = np.array([-t[1], t[0]])
    hw = spec["truss_w"]
    W = lambda u, v, z: np.array([*(a0 + u * t + v * n), z])
    us = np.linspace(0, L, 45)
    zd = tops.at(*np.array([a0 + u * t for u in us]).T)
    zd = np.where(np.isfinite(zd), zd, np.nanmedian(zd))
    zf = lambda u: float(np.interp(u, us, zd))
    up = np.array([0, 0, 1.0])
    u0, u1 = PILLAR + 0.1, L - PILLAR - 0.1                     # the truss between the pillars
    for side in (-1.0, 1.0):
        v = side * hw
        across = np.r_[n * side, 0.0]
        # bottom chord: a plate girder from under the deck to just over it; top chord: an angle
        for ua, ub in zip(np.linspace(u0, u1, 9)[:-1], np.linspace(u0, u1, 9)[1:]):
            m.bar("mp_ponte_rust", W(ua, v, zf(ua) - CHORD_LOW / 2 + 0.06), W(ub, v, zf(ub) - CHORD_LOW / 2 + 0.06),
                  0.22, CHORD_LOW + 0.12, RUST, up=across)
            m.bar("mp_ponte_rust", W(ua, v, zf(ua) + TRUSS_H - 0.08), W(ub, v, zf(ub) + TRUSS_H - 0.08), 0.24, 0.16,
                  RUST, up=across)
        zlo, zhi = 0.18, TRUSS_H - 0.16                          # the lattice between the chords
        # verticals
        nv = int(round((u1 - u0) / PANEL))
        for u in np.linspace(u0, u1, nv + 1):
            m.bar("mp_ponte_rust", W(u, v, zf(u) + zlo - 0.05), W(u, v, zf(u) + zhi + 0.05), 0.04, 0.16, RUST,
                  up=np.r_[t, 0.0])
        # crossing flat bars, both ways (a run of about 0.8 of the height)
        run = (zhi - zlo) * 0.8
        nd = 0
        for u in np.arange(u0 - run, u1, LATTICE):
            for sgn in (1, -1):
                ua, ub = (u, u + run) if sgn > 0 else (u + run, u)
                ca, cb = np.clip(ua, u0, u1), np.clip(ub, u0, u1)
                if abs(cb - ca) < 0.05:
                    continue
                # clip the bar's height to the part between u0 and u1
                fa, fb = (ca - ua) / (ub - ua), (cb - ua) / (ub - ua)
                za, zb = zlo + fa * (zhi - zlo), zlo + fb * (zhi - zlo)
                off = 0.035 * sgn                                # the two families lie on either side of the web
                m.bar("mp_ponte_rust", W(ca, v + off * side, zf(ca) + za), W(cb, v + off * side, zf(cb) + zb), 0.012,
                      0.075, RUST, up=across)
                nd += 1
        # the rivet heads along the top of the bottom girder: a narrow strip of plates (a darker band)
        for ua, ub in zip(np.linspace(u0, u1, 9)[:-1], np.linspace(u0, u1, 9)[1:]):
            m.bar("mp_ponte_rust", W(ua, v - side * 0.13, zf(ua) + 0.13), W(ub, v - side * 0.13, zf(ub) + 0.13), 0.04,
                  0.06, tuple(int(c * 0.8) for c in RUST), up=across)
        stats.setdefault("lattice_bars", 0)
        stats["lattice_bars"] += nd
    # granite pillars: plinth, shaft, cap
    for u in (PILLAR / 2, L - PILLAR / 2):
        for side in (-1.0, 1.0):
            v = side * hw
            z = zf(u)
            for (h0, h1, half) in ((-2.0, 0.25, PILLAR / 2 + 0.08), (0.25, PILLAR_UP - 0.2, PILLAR / 2),
                                   (PILLAR_UP - 0.2, PILLAR_UP, PILLAR / 2 + 0.07)):
                base = [a0 + (u + du) * t + (v + dv) * n for du, dv in ((-half, -half), (half, -half), (half, half),
                                                                         (-half, half))]
                if np.cross(np.r_[base[1] - base[0], 0], np.r_[base[2] - base[1], 0])[2] < 0:
                    base = base[::-1]
                m.prism("mp_ponte_granite", base, z + h0, z + h1, GRANITE)
    stats["lattice"] = {"length_m": round(L, 1), "trusses_m_apart": 2 * hw, "deck_z": [round(float(zd.min()), 2),
                                                                                      round(float(zd.max()), 2)]}


# ------------------------------------------------------------------ textures and materials
def textures():
    rng = np.random.default_rng(7)
    out = {}
    # galvanised steel: light grey with faint streaks
    a = 228 + rng.normal(0, 4, (256, 256))
    a += np.repeat(rng.normal(0, 5, (1, 256)), 256, 0)
    out["t_ponte_galv.png"] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB")
    # rust paint: blotches of darker and lighter rust (the vertex colour gives the hue)
    from PIL import ImageFilter
    b = Image.fromarray(np.clip(200 + rng.normal(0, 30, (128, 128)), 0, 255).astype(np.uint8)).resize((512, 512))
    b = np.asarray(b.filter(ImageFilter.GaussianBlur(6)), float)
    b += rng.normal(0, 10, b.shape)
    rgb = np.stack([b * 1.0, b * 0.93, b * 0.88], -1)
    out["t_ponte_rust.png"] = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    # granite: fine grey speckle with dark and white grains
    g = 205 + rng.normal(0, 10, (512, 512))
    k = rng.random((512, 512))
    g[k < 0.06] -= 70
    g[k > 0.97] += 35
    g = np.asarray(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)), float)
    out["t_ponte_granite.png"] = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGB")
    # the bed: granite slabs about 1.0 x 0.75 m in rows (the texture spans 3 m), dark joints, each slab its own tone
    n = 768
    h = g[:n // 2, :n // 2] if g.shape[0] >= n // 2 else g
    sl = np.asarray(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).resize((n, n)), float)
    rows = 4
    rh = n // rows
    for r in range(rows):
        off = rng.integers(0, n // 3)
        cuts = np.sort(np.r_[0, rng.choice(np.arange(n // 5, n - 40, 16), 2, replace=False), n])
        for c0, c1 in zip(cuts[:-1], cuts[1:]):
            tone = rng.normal(0, 12)
            xs = (np.arange(c0, c1) + off) % n
            sl[r * rh:(r + 1) * rh][:, xs] += tone
        sl[r * rh:r * rh + 5] -= 80
        for c in cuts[1:-1]:
            xs = (np.arange(c - 3, c + 3) + off) % n
            sl[r * rh:(r + 1) * rh][:, xs] -= 80
    out["t_ponte_slabs.png"] = Image.fromarray(np.clip(sl, 0, 255).astype(np.uint8)).convert("RGB")
    return out


def materials(tex_dir):
    L = f"/levels/{LEVEL_NAME}/{tex_dir}"
    return [
        bng.material("mp_ponte_galv", color_map=f"{L}/t_ponte_galv.png", roughness=0.45, metallic=0.7, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_ponte_rust", color_map=f"{L}/t_ponte_rust.png", roughness=0.85, metallic=0.2, vert_color=True,
                     ground_type="METAL"),
        bng.material("mp_ponte_granite", color_map=f"{L}/t_ponte_granite.png", roughness=0.8, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_ponte_slabs", color_map=f"{L}/t_ponte_slabs.png", roughness=0.7, vert_color=True,
                     ground_type="ROCK"),
    ]


# ------------------------------------------------------------------ removing old pieces
def rewrite_dae(s, pos, cut):
    """The DAE text with the triangles that cut(material, triangles (k, 3, 3) in level coordinates) marks removed,
    in every geometry (far levels too), and the count removed."""
    removed = 0
    out, last = [], 0
    for gm in re.finditer(r'<geometry id="([^"]+)".*?</geometry>', s, re.S):
        gid, G = gm.group(1), gm.group(0)
        pa = re.search(r'<float_array id="%s-pa"[^>]*>([^<]*)</float_array>' % re.escape(gid), G)
        V = np.fromstring(pa.group(1), np.float64, sep=" ").reshape(-1, 3) + pos
        Gs, lastg = [], 0
        for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
            stride = len(re.findall(r'<input ', b.group(3)))
            idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, stride)
            kill = cut(b.group(1)[:-4], V[idx[:, :, 0]])
            if not kill.any():
                continue
            removed += int(kill.sum())
            keep = idx[~kill]
            Gs.append(G[lastg:b.start()])
            if len(keep):
                Gs.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                          % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
            lastg = b.end()
        Gs.append(G[lastg:])
        out.append(s[last:gm.start()])
        out.append("".join(Gs))
        last = gm.end()
    out.append(s[last:])
    return "".join(out), removed


def _in(poly, C):
    """Which points C (k, >=2) lie in poly (bounds test first)."""
    x0, y0, x1, y1 = poly.bounds
    k = (C[:, 0] > x0) & (C[:, 0] < x1) & (C[:, 1] > y0) & (C[:, 1] < y1)
    if k.any():
        k[k] = shapely.contains_xy(poly, C[k, 0], C[k, 1])
    return k


# ------------------------------------------------------------------ the channel between the two bridges
def channel(m, tops, spec, stats):
    """Granite slab bed under the water, upright granite banks at both ends of the gap between the decks, paved
    landings at road level behind them and a railing along each bank (where the survey walls and paving stood)."""
    up = np.array([0, 0, 1.0])
    out = {}
    land_z = {}
    for end in ("sw", "ne"):
        P = np.asarray(spec["landing_" + end], float)
        z = tops.at(*P.T, r=3.0)
        z = np.where(np.isfinite(z), z, np.nanmedian(z) if np.isfinite(z).any() else 300.8) - LANDING_DOWN
        land_z[end] = z
        if np.cross(np.r_[P[1] - P[0], 0], np.r_[P[2] - P[1], 0])[2] < 0:
            P, z = P[::-1], z[::-1]
        for i in range(1, len(P) - 1):
            m.tri("mp_sidewalk", [np.r_[P[0], z[0]], np.r_[P[i], z[i]], np.r_[P[i + 1], z[i + 1]]], (255, 255, 255))
        for i in range(len(P)):                                  # a skirt round it, so no gap shows under its edge
            j = (i + 1) % len(P)
            mid = (P[i] + P[j]) / 2 - P.mean(0)
            _quad_out(m, "mp_wall_stone", np.r_[P[i], z[i] - 1.5], np.r_[P[j], z[j] - 1.5], np.r_[P[j], z[j] - 0.01],
                      np.r_[P[i], z[i] - 0.01], (255, 255, 255), np.r_[mid, 0.0])
        out["landing_" + end + "_z"] = [round(float(z.min()), 2), round(float(z.max()), 2)]
    for end in ("sw", "ne"):
        B = np.asarray(spec["bank_" + end], float)                 # the bank line, from the lattice to the Cantonale
        toward = np.asarray(spec["inside"], float)                   # a point over the water
        Q, Tn, s, L = _line(B, 0.5)
        N = np.c_[-Tn[:, 1], Tn[:, 0]]
        if np.dot(toward - Q.mean(0), N.mean(0)) < 0:
            N = -N                                                   # N points over the water
        zt = tops.at(*(Q - N * 0.8).T, r=3.0)
        zt = np.where(np.isfinite(zt), zt, np.nanmedian(zt) if np.isfinite(zt).any() else 300.8)
        zt = np.convolve(np.pad(zt, 2, mode="edge"), np.ones(5) / 5, "valid")
        zc = zt + 0.10                                               # the coping over the landing
        f = Q                                                        # the face over the water
        bk = Q - N * 0.45                                            # the coping's back
        for k in range(len(Q) - 1):
            a, b = k, k + 1
            o = np.r_[N[k], 0.0]
            _quad_out(m, "mp_wall_stone", np.r_[f[a], BED_Z - 0.2], np.r_[f[b], BED_Z - 0.2], np.r_[f[b], zc[b] - 0.12],
                      np.r_[f[a], zc[a] - 0.12], (255, 255, 255), o)        # dressed stone, as the walls of the banks
            _quad_out(m, "mp_ponte_granite", np.r_[f[a], zc[a] - 0.12], np.r_[f[b], zc[b] - 0.12], np.r_[f[b], zc[b]],
                      np.r_[f[a], zc[a]], GRANITE, o)
            _quad_out(m, "mp_ponte_granite", np.r_[f[a], zc[a]], np.r_[f[b], zc[b]], np.r_[bk[b], zc[b]],
                      np.r_[bk[a], zc[a]], GRANITE, up)
            _quad_out(m, "mp_ponte_granite", np.r_[bk[a], zt[a] - 0.03], np.r_[bk[b], zt[b] - 0.03],
                      np.r_[bk[b], zc[b]], np.r_[bk[a], zc[a]], GRANITE, -o)
        posts, nb = railing(m, Q - N * 0.15, zc, s, L, Tn[0])
        out["bank_" + end] = {"length_m": round(L, 1), "top_z": [round(float(zc.min()), 2), round(float(zc.max()), 2)],
                              "posts": len(posts)}
    # the bed: slabs of granite from bank to bank, under both decks too
    Pb = np.asarray(spec["bed"], float)
    if np.cross(np.r_[Pb[1] - Pb[0], 0], np.r_[Pb[2] - Pb[1], 0])[2] < 0:
        Pb = Pb[::-1]
    for i in range(1, len(Pb) - 1):
        tri = [np.r_[Pb[0], BED_Z], np.r_[Pb[i], BED_Z], np.r_[Pb[i + 1], BED_Z]]
        m.tri("mp_ponte_slabs", tri, (150, 146, 138), uv=np.asarray(tri)[:, :2] / 3.0)
    out["bed_m2"] = round(float(shapely.Polygon(Pb).area), 1)
    stats["channel"] = out


# ------------------------------------------------------------------ signs planted on the carriageway
def _ai_roads(zi):
    R = []
    f = f"levels/{LEVEL_NAME}/main/MissionGroup/AIRoads/items.level.json"
    if f not in zi.NameToInfo:
        return R
    for l in zi.read(f).decode("utf-8").splitlines():
        if l.strip():
            o = json.loads(l)
            if o.get("class") == "DecalRoad" and o.get("nodes"):
                N = np.asarray(o["nodes"], float)
                R.append((o.get("name", ""), N[:, :2], N[:, 3]))
    return R


def _ai_edge(R, p):
    """Distance from p to the nearest AI road's edge (negative inside its width)."""
    best = 1e9
    for _, N, W in R:
        if np.abs(N - p).min(0).max() > 60:
            continue
        a, b = N[:-1], N[1:]
        ab = b - a
        L2 = (ab * ab).sum(1)
        ok = L2 > 0
        u = np.zeros(len(a))
        u[ok] = np.clip(((p - a[ok]) * ab[ok]).sum(1) / L2[ok], 0, 1)
        d = np.hypot(*(a + u[:, None] * ab - p).T) - (W[:-1] + u * (W[1:] - W[:-1])) / 2
        best = min(best, float(d.min()))
    return best


def doomed_poles(zi, centre, asphalt, raised):
    """Poles of the merged sign shapes near centre that stand on the carriageway: [(xy, shape)] and the kept ones."""
    R = _ai_roads(zi)
    gone, kept = [], []
    for sn in SIGN_SHAPES:
        f = f"levels/{LEVEL_NAME}/{sn}"
        if f not in zi.NameToInfo:
            continue
        for mat, t in _parts(zi.read(f).decode("utf-8")):
            if mat not in POLE_MATS:
                continue
            c = t.mean(1)
            near = np.hypot(c[:, 0] - centre[0], c[:, 1] - centre[1]) < SIGN_R
            P = c[near, :2]
            cl = []
            for p in P:                                              # one pole = triangles within 0.6 m
                for q in cl:
                    if np.hypot(*(q[0] / q[1] - p)) < 0.6:
                        q[0] += p
                        q[1] += 1
                        break
                else:
                    cl.append([p.copy(), 1])
            for q in cl:
                xy = q[0] / q[1]
                za = asphalt.at([xy[0]], [xy[1]], r=0.1)[0]
                zr = raised.at([xy[0]], [xy[1]], r=0.3)[0]
                on_road = np.isfinite(za) and not (np.isfinite(zr) and zr > za - 0.05)
                d = _ai_edge(R, xy)
                (gone if on_road and d < SIGN_CLEAR else kept).append((xy, sn, round(d, 2)))
    return gone, kept


def ponte_magliaso_step(root, report=None):
    t0 = time.time()
    spec = load()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel_dir = f"art/shapes/{GROUP}"
    shape = f"{lv}/{rel_dir}/{GROUP}.dae"
    if shape in zi.NameToInfo:
        print("ponte_magliaso: the level has the bridges already, nothing done", flush=True)
        return 0
    decks = shapely.union(shapely.Polygon(spec["cantonale"]["outline"]), shapely.Polygon(spec["lattice"]["outline"]))
    near = decks.buffer(CUT_NEAR)
    ch = spec["channel"]
    gap = shapely.union_all([shapely.Polygon(ch["landing_sw"]), shapely.Polygon(ch["landing_ne"]),
                             shapely.Polygon(ch["gap"])]).buffer(0.3)
    under = shapely.union(gap, decks.buffer(1.5))
    x0, y0, x1, y1 = shapely.union(near, under).bounds
    box = (x0 - 3, y0 - 3, x1 + 3, y1 + 3)
    stats = {"removed": {}}
    asphalt = Tops(top_triangles(zi, box + np.array([-40, -40, 40, 40]), ("mp_road_asphalt",)),
                   tuple(np.array(box) + [-40, -40, 40, 40]))
    raised = Tops(top_triangles(zi, box + np.array([-40, -40, 40, 40]), ("mp_sidewalk", "mp_island_top")),
                  tuple(np.array(box) + [-40, -40, 40, 40]))
    centre = np.array(decks.centroid.coords[0])
    gone, kept = doomed_poles(zi, centre, asphalt, raised)
    stats["signs_removed"] = [[round(float(v), 1) for v in xy] + [sn.rsplit("/", 1)[1], d] for xy, sn, d in gone]
    G = np.array([g[0] for g in gone]) if gone else np.zeros((0, 2))
    K = np.array([k[0] for k in kept]) if kept else np.zeros((0, 2))

    def cut_signs(mat, T):
        if not len(G):
            return np.zeros(len(T), bool)
        C = T.mean(1)[:, :2]
        dg = np.hypot(C[:, None, 0] - G[None, :, 0], C[:, None, 1] - G[None, :, 1]).min(1)
        dk = (np.hypot(C[:, None, 0] - K[None, :, 0], C[:, None, 1] - K[None, :, 1]).min(1) if len(K)
              else np.full(len(C), 1e9))
        return (dg < SIGN_KEEP) & (dg < dk)

    def cut_roads(mat, T):
        C = T.mean(1)
        if mat in CUT_MATS:                                      # the old parapets
            return _in(near, C)
        if mat in LOW_MATS:                                      # paving and skirts down the banks under the decks
            k = T[:, :, 2].max(1) < LOW_Z
            if k.any():
                k[k] = _in(under, C[k])
            return k
        return np.zeros(len(T), bool)

    def cut_walls(mat, T):                                       # the survey walls of the banks (the U and S walls)
        C = T.mean(1)
        k = _in(gap, C)
        m = ~k & _in(near, C)                                    # wall tops coming up through the asphalt by the
        if m.any():                                              # deck ends (stone patches and a step in the road)
            z = asphalt.at(C[m, 0], C[m, 1], r=WALL_IN_ROAD_R)
            m[m] = np.isfinite(z) & (T[m][:, :, 2].max(1) < z + WALL_IN_ROAD_UP)
        return k | m

    new_files = {}
    seen = set()
    for f in zi.namelist():
        if not f.endswith("items.level.json") or "/MissionGroup/" not in f:
            continue
        group = f.split("/MissionGroup/", 1)[1]
        if not group.startswith(("roads/", "walls/", "props/")):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae") or sn in seen:
                continue
            rel = sn.split(f"levels/{LEVEL_NAME}/", 1)[-1]
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if rel in SIGN_SHAPES:
                cut = cut_signs
            elif rel.startswith("art/shapes/roads/road_"):
                cut = cut_roads
            elif rel.startswith("art/shapes/walls/walls_"):
                cut = cut_walls
            else:
                continue
            if abs(pos[0]) + abs(pos[1]) > 1 and np.hypot(pos[0] - centre[0], pos[1] - centre[1]) > 800:
                continue
            seen.add(sn)
            s2, nrem = rewrite_dae(zi.read(sn).decode("utf-8"), pos, cut)
            if nrem:
                new_files[sn] = s2.encode("utf-8")
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
    print("ponte_magliaso: triangles removed %s, signs off the carriageway %s" % (stats["removed"],
                                                                                 stats["signs_removed"]), flush=True)
    T = top_triangles(zi, box)
    tops = Tops(T[T[:, :, 2].min(1) > LOW_Z], box)              # not the paving down the banks that goes
    m = Mesh()
    c = spec["cantonale"]
    cantonale_edge(m, tops, c["west"], c["inside"], c["west_walk"], stats, "cantonale_west")
    cantonale_edge(m, tops, c["east"], c["inside"], c["east_walk"], stats, "cantonale_east")
    lattice(m, tops, spec["lattice"], stats)
    channel(m, tops, ch, stats)
    origin = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 300.0])
    mb = m.builder()
    stats["triangles"] = mb.triangle_count()
    import tempfile, shutil
    tmpd = tempfile.mkdtemp(prefix="ponte_")
    for fn, im in textures().items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel_dir}/{fn}"] = open(p, "rb").read()
    p = os.path.join(tmpd, f"{GROUP}.dae")
    mb.write_dae(p, name=GROUP, origin=origin, detail=2, orient=False)
    new_files[shape] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel_dir))
    new_files[f"{lv}/{rel_dir}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel_dir}/{GROUP}.dae", origin, collision=True)
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        (json.dumps(o, separators=(",", ":")) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.keep(inf)
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("ponte_magliaso: %d triangles, %s, written in %.0f s" % (stats["triangles"], stats, time.time() - t0),
          flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(ponte_magliaso_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
