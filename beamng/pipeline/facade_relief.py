"""The relief of the facades and the flat roofs (v3.2).

michi 2026-12-13, after the nightly v3.1.2: "Più dettaglio negli edifici!!!" (houses like boxes, grey patchy flat
roofs, every window a flat picture). Until now an opening of a facade was a quad 3 cm in front of the wall carrying
its module of the openings atlas (bld_textures.modules): the granite or plaster surround, the sill and the open
shutters only painted. Here, on the built level, every such quad gets the parts of its module that stand out of the
wall in real life as small boxes, textured with the same pixels of the atlas they replace (no seam, no new texture):
- the sill: RELIEF["sill"] m out of the wall, as tall as the painted one, wider by its overhang;
- the surround: its two jambs and the lintel, RELIEF["plaster"] / RELIEF["granite"] m out (the bands' inner
  sides are the reveal of the opening, the window seems set into the wall);
- the open shutters: leaves SHUTTER_T m thick, standing off the wall (seen edge-on they are real boards).
Modern windows get their metal sill. Shops, garages, doors without a surround, ribbons stay as they are.
And on the flat roofs (bld_roof_flat): a parapet round every roof plan big enough (PARAPET_H over the roof,
PARAPET_W thick, a metal coping), and on the larger ones the things that stand on a real flat roof: the box of the
stairs/lift, ventilation units, vents and skylights, by a hash of the place (the same every build).

Meshes in MissionGroup/buildings/relief (DETAIL_TILE m tiles, drawn up to RELIEF_DRAW m), collision only for the
parapets. The building shapes themselves are not rewritten: the step writes its own files and replaces them when it
runs again (it can run on a zip more than once).

The building shapes carry more than one geometry since the step lod (v3.2): only the first one (the near level) is
read here (optimize_level.parse would take the far level's triangles with the near level's vertices).

A finishing step of build_level.py (FINISH, after roof_posts); alone: python build_level.py --finish facade_relief
"""
import hashlib, json, math, os, re, shutil, tempfile, time, zipfile
import numpy as np
from scipy.spatial import cKDTree
import bng
import optimize_level
import bld_textures as bt
import lamps as pl
import road_mesh
import tilepool
from house_extras import outward
from config import LEVEL_NAME

D = "art/shapes/buildings/relief"
SHAPE = re.compile(r"art/shapes/buildings/relief/relief_[-+]\d+_[-+]\d+\.dae$")
TILE = 512.0
RELIEF_DRAW = 380.0          # m: not drawn further off (the facades' own pixels do the work there)
ROOF_DRAW = 900.0            # m: the parapets and roof boxes (seen from the hills)
OFFSET = 0.03                # m: the opening quads stand this much in front of the wall (facades.OFFSET)
RELIEF = {"sill": 0.065, "plaster": 0.022, "granite": 0.04, "metal": 0.045}   # m out of the wall
SHUTTER_T = 0.035            # m: a shutter leaf
SHUTTER_OFF = 0.012          # m between the wall and an open leaf
PARAPET_H, PARAPET_W, COPING = 0.45, 0.22, 0.05   # m
PARAPET_MIN = 25.0           # m2 of flat roof
PARAPET_OVER = 2.4           # m over the lowest wall foot within 20 m
RAMP_DZ = 0.6                # m: a flat roof whose level part rises more than this is a ramp (no parapet)
FLAT_DEG = 6.0               # a roof face less steep than this is flat
UNIT_MIN = 120.0             # m2: a flat roof with units on it
WELD = 0.02


def _u(key, salt):
    return int.from_bytes(hashlib.md5(f"{salt}:{key}".encode()).digest()[:4], "little") / 2 ** 32


# ------------------------------------------------------------------ the openings atlas
def module_specs():
    """name -> (canvas w, h, parts): the parts of every module that stand out, in module metres from its bottom-left
    corner: ("sill", x0, y0, x1, y1, depth), ("band", x0, y0, x1, y1, depth) (jambs and lintel), ("leaf", ...)."""
    rec = {}
    orig = {n: getattr(bt, n) for n in ("surround", "sill", "louvres")}

    def wrap(name):
        def g(cv, *a, **k):
            rec.setdefault(id(cv), []).append((name, a, k))
            return orig[name](cv, *a, **k)
        return g
    try:
        for n in orig:
            setattr(bt, n, wrap(n))
        mods = bt.modules(np.random.default_rng(bt.SEED))
    finally:
        for n, f in orig.items():
            setattr(bt, n, f)
    out = {}
    for name, cv in mods.items():
        parts, sur = [], None
        for kind, a, k in rec.get(id(cv), []):
            if kind == "surround":
                x0, y0, x1, y1, w, fr = a[:6]
                top = k.get("top") or (a[6] if len(a) > 6 and a[6] else w)
                dep = RELIEF["granite"] if fr == "granite" else RELIEF["plaster"]
                sur = (x0 - w, x1 + w)
                parts.append(("band", x0 - w, y0, x0, y1 + top, dep))            # left jamb
                parts.append(("band", x1, y0, x1 + w, y1 + top, dep))            # right jamb
                parts.append(("band", x0, y1, x1, y1 + top, dep))                # lintel between them
            elif kind == "sill":
                x0, x1, y0 = a[:3]
                h = a[3] if len(a) > 3 else k.get("h", 0.06)
                over = k.get("over", 0.05)
                parts.append(("sill", x0 - over, y0, x1 + over, y0 + h, RELIEF["sill"]))
            elif kind == "louvres":
                x0, y0, x1, y1 = a[:4]
                parts.append(("leaf", x0, y0, x1, y1, SHUTTER_T))
        if sur is not None:                   # closed shutters lie inside the surround: flat in the opening
            parts = [p for p in parts if p[0] != "leaf" or p[1] < sur[0] - 1e-3 or p[3] > sur[1] + 1e-3]
        if name.startswith("modern_"):        # the metal sill under the glass (m_modern)
            parts.append(("sill", 0.03, 0.0, cv.w - 0.03, 0.05, RELIEF["metal"]))
        if parts:
            out[name] = (cv.w, cv.h, parts)
    return out


def atlas_rects():
    """name -> (x, y, w, h) pixels of the module in the atlas (y from the top), as bld_textures lays it out."""
    rng = np.random.default_rng(bt.SEED)
    return bt.pack(bt.modules(rng))


# ------------------------------------------------------------------ geometry
def parse_near(text):
    """optimize_level.parse of the first geometry of a shape only (the near level)."""
    end = text.find("</geometry>")
    if end < 0:
        return optimize_level.parse(text)
    rest = text[end:]
    node = re.search(r'<node id="[^"]+" name="[^"]+" type="NODE"><instance_geometry', text)
    head = text[:end] + "</geometry>"
    return optimize_level.parse(head + (rest[node.start() - end:] if node and node.start() > end else rest))


class Out:
    """Triangles per tile and material, with uvs."""

    def __init__(self):
        self.tiles = {}

    def add(self, mat, tri, uv, kind="relief"):
        tri = np.asarray(tri, float)
        c = tri.reshape(-1, 3).mean(0)
        k = (kind, int(math.floor(c[0] / TILE)), int(math.floor(c[1] / TILE)))
        self.tiles.setdefault(k, {}).setdefault(mat, []).append((tri, np.asarray(uv, float)))


def _side(t, want):
    """dot(cross(t1 - t0, t2 - t0), want) in plain numbers: np.cross on one triangle was half of this step's time."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t.tolist()
    ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    return (uy * vz - uz * vy) * want[0] + (uz * vx - ux * vz) * want[1] + (ux * vy - uy * vx) * want[2]


def box_faces(P0, ex, ey, n, d0, d1, uvf, keep="tblr"):
    """The faces of a box standing out of a wall: P0 its bottom-left corner on the wall plane, ex, ey the module's
    axes (3D vectors of its width and height), n out of the wall; from d0 to d1 along n. uvf(s, t): the atlas uv of the
    point s, t in [0, 1] of its front. Front, and of top, bottom, left, right those in `keep`; no back. Triangles turned
    out."""
    F = [P0 + n * d1, P0 + ex + n * d1, P0 + ex + ey + n * d1, P0 + ey + n * d1]
    B = [P0 + n * d0, P0 + ex + n * d0, P0 + ex + ey + n * d0, P0 + ey + n * d0]
    st = [(0, 0), (1, 0), (1, 1), (0, 1)]
    faces = [((F[0], F[1], F[2], F[3]), [st[0], st[1], st[2], st[3]], n)]
    # top (y = 1), bottom (y = 0), left (x = 0), right (x = 1): the front's edge pixels stretched over the depth
    ey_u = ey / max(np.linalg.norm(ey), 1e-9)
    ex_u = ex / max(np.linalg.norm(ex), 1e-9)
    if "t" in keep:
        faces.append(((B[3], F[3], F[2], B[2]), [(0, 1), (0, 0.97), (1, 0.97), (1, 1)], ey_u))
    if "b" in keep:
        faces.append(((B[0], B[1], F[1], F[0]), [(0, 0), (1, 0), (1, 0.03), (0, 0.03)], -ey_u))
    if "l" in keep:
        faces.append(((B[0], F[0], F[3], B[3]), [(0, 0), (0.03, 0), (0.03, 1), (0, 1)], -ex_u))
    if "r" in keep:
        faces.append(((F[1], B[1], B[2], F[2]), [(0.97, 0), (1, 0), (1, 1), (0.97, 1)], ex_u))
    tris, uvs = [], []
    for q, s, want in faces:
        for i, j, k in ((0, 1, 2), (0, 2, 3)):
            t = np.array([q[i], q[j], q[k]])
            w = np.array([uvf(*s[i]), uvf(*s[j]), uvf(*s[k])])
            if _side(t, want) < 0:
                t, w = t[::-1], w[::-1]
            tris.append(t)
            uvs.append(w)
    return tris, uvs


def opening_relief(out, q, quv, name, spec, rect, n, aw, ah, shift):
    """The relief parts of one opening quad q (4, 3) with atlas uvs quv (4, 2) (fraction), module `name`."""
    mw, mh, parts = spec
    x, y, w, h = rect
    # the module's corner (0, 0) and its axes in 3D, from the affine fit of the quad's uvs
    A = np.column_stack([quv, np.ones(4)])
    M, *_ = np.linalg.lstsq(A, q, rcond=None)                  # q = u * M0 + v * M1 + M2
    du_m, dv_m = w / aw / mw, h / ah / mh                      # atlas uv per module metre
    eu, ev = M[0] * du_m, M[1] * dv_m                          # 3D per module metre along x and y
    u0, v0 = x / aw, 1 - (y + h) / ah                          # uv of the module corner (0, 0)
    origin = M[0] * u0 + M[1] * v0 + M[2]
    wall = -OFFSET                                             # the wall plane, along n from the quad
    for kind, x0, y0, x1, y1, dep in parts:
        P0 = origin + eu * x0 + ev * y0
        ex, ey = eu * (x1 - x0), ev * (y1 - y0)
        uvf = lambda s, t, x0=x0, y0=y0, x1=x1, y1=y1: (shift[0] + u0 + (x0 + s * (x1 - x0)) * du_m,
                                                      shift[1] + v0 + (y0 + t * (y1 - y0)) * dv_m)
        keep = "tblr"
        if kind == "leaf":
            d0, d1 = wall + SHUTTER_OFF, wall + SHUTTER_OFF + dep
            keep = "lr"                     # 3.5 cm thick: the long edges catch the light, the ends are not seen
        else:
            d0, d1 = wall, wall + dep
        if kind == "sill":                  # its ends are 4-6 cm squares
            keep = "tb"
        if kind == "band":                  # a jamb shows its reveal into the opening, a lintel its underside
            if (x1 - x0) < (y1 - y0):
                keep = "r" if (x0 + x1) < mw else "l"
            else:
                keep = "b" if (y0 + y1) > mh else "t"
        tris, uvs = box_faces(P0, ex, ey, n, d0, d1, uvf, keep)
        for t, uv in zip(tris, uvs):
            out.add("bld_openings", t, uv)
    return len(parts)


# ------------------------------------------------------------------ flat roofs
def flat_roof_parts(out, F, key, rep, ground=None):
    """Parapet and roof boxes of one flat roof (triangles F (k, 3, 3), welded into plans).

    The flat faces of a building at different heights (the terraces of a house stepping down a slope) are taken one
    level at a time (connected through shared corners in 3D): welded into one plan, the parapet ran from one level's
    edge to the other's and stood as slanted bars over the street (Agno, 2026-12-21)."""
    from fuel_stations import _pieces
    n, lab = _pieces(F)
    if n > 1:
        for k in range(n):
            flat_level_parts(out, F[lab == k], key, rep, ground)
        return
    flat_level_parts(out, F, key, rep, ground)


def flat_level_parts(out, F, key, rep, ground=None):
    import shapely
    polys = [shapely.Polygon(t[:, :2]) for t in F]
    polys = [p for p in polys if p.is_valid and p.area > 1e-4]
    if not polys:
        return
    plan = shapely.union_all([p.buffer(0.01) for p in polys]).buffer(-0.01)
    z_of = cKDTree(F.reshape(-1, 3)[:, :2])
    Z = F.reshape(-1, 3)[:, 2]
    for g in getattr(plan, "geoms", [plan]):
        if g.area < PARAPET_MIN:
            continue
        g = g.simplify(0.05)
        if ground is not None:
            zr = float(Z[z_of.query([g.centroid.x, g.centroid.y])[1]])
            if zr - ground(g.centroid.x, g.centroid.y) < PARAPET_OVER:
                rep["flat_low"] += 1
                continue        # a deck at the ground (a garage roof, a terrace on the slope): no parapet
        # a ramp (the roof over a stair climbing the slope, up to FLAT_DEG) or a strip under 2 m wide is no flat
        # roof: a parapet round it stood as grey frames and slanted bars in front of the houses (Agno, 2026-12-21)
        zin = Z[z_of.query_ball_point([g.centroid.x, g.centroid.y], max(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1]))]
        if (len(zin) and np.ptp(zin) > RAMP_DZ) or g.buffer(-1.0).is_empty:
            rep["flat_ramps"] = rep.get("flat_ramps", 0) + 1
            continue
        rep["flat_roofs"] += 1
        inner = g.buffer(-PARAPET_W, join_style=2)
        for ring in [g.exterior] + list(g.interiors):
            c = np.asarray(ring.coords)
            for a, b in zip(c[:-1], c[1:]):
                L = float(np.hypot(*(b - a)))
                if L < 0.2:
                    continue
                za = float(Z[z_of.query(a)[1]])
                zb = float(Z[z_of.query(b)[1]])
                if abs(zb - za) > max(0.3, 0.05 * L):
                    rep["parapet_sloped_skipped"] = rep.get("parapet_sloped_skipped", 0) + 1
                    continue                                       # no parapet climbs: that edge is no roof edge
                u = (b - a) / L
                nn = np.array([u[1], -u[0]])                        # right of the ring direction
                mid = (a + b) / 2
                if not g.buffer(1e-3).contains(shapely.Point(mid + nn * 0.05)):
                    nn = -nn                                       # nn now points into the roof
                a_i, b_i = a + nn * PARAPET_W, b + nn * PARAPET_W
                top_a, top_b = za + PARAPET_H, zb + PARAPET_H
                wall_face = [(np.r_[a, za - 0.25], np.r_[b, zb - 0.25], np.r_[b, top_b], np.r_[a, top_a], -nn)]
                in_face = [(np.r_[b_i, zb], np.r_[a_i, za], np.r_[a_i, top_a], np.r_[b_i, top_b], nn)]
                for p0, p1, p2, p3, want in wall_face + in_face:
                    _quad(out, "bld_plaster", (p0, p1, p2, p3), want, L, kind="roof")
                # the coping: a metal cap over the top, a little over both faces
                ao, bo = a - nn * 0.03, b - nn * 0.03
                ai, bi = a_i + nn * 0.03, b_i + nn * 0.03
                _quad(out, "mp_coping", (np.r_[ao, top_a + COPING], np.r_[bo, top_b + COPING], np.r_[bi, top_b + COPING],
                                          np.r_[ai, top_a + COPING]), np.array([0, 0, 1.0]), L, kind="roof")
                _quad(out, "mp_coping", (np.r_[ao, top_a - 0.02], np.r_[bo, top_b - 0.02], np.r_[bo, top_b + COPING],
                                          np.r_[ao, top_a + COPING]), np.r_[-nn, 0], L, kind="roof")
                _quad(out, "mp_coping", (np.r_[bi, top_b - 0.02], np.r_[ai, top_a - 0.02], np.r_[ai, top_a + COPING],
                                          np.r_[bi, top_b + COPING]), np.r_[nn, 0], L, kind="roof")
                rep["parapet_m"] += L
        # what stands on the roof
        if g.area < UNIT_MIN or inner.is_empty:
            continue
        kk = f"{key}:{g.centroid.x:.0f},{g.centroid.y:.0f}"
        z0 = float(np.median(Z[z_of.query_ball_point([g.centroid.x, g.centroid.y], 30.0)] if len(Z) else 0))
        mr = shapely.minimum_rotated_rectangle(inner)
        rc = np.asarray(mr.exterior.coords)[:4]
        ax = rc[1] - rc[0]
        ay = rc[3] - rc[0]
        la, lb = np.linalg.norm(ax), np.linalg.norm(ay)
        if la < 3 or lb < 3:
            continue
        ax, ay = ax / la, ay / lb
        things = []
        if g.area > 250 and _u(kk, "stairs") < 0.7:
            things.append(("mp_roofbox", 3.2, 2.6, 2.5))                # stairs / lift housing
        for i in range(int(min(6, g.area / 120))):
            things.append(("mp_hvac", 1.6 + 0.8 * _u(kk, f"hw{i}"), 1.0 + 0.4 * _u(kk, f"hd{i}"), 1.1))
        for i in range(int(min(8, g.area / 60))):
            things.append(("mp_vent", 0.3, 0.3, 0.6 + 0.4 * _u(kk, f"vh{i}")))
        if g.area > 180:
            for i in range(int(min(4, g.area / 200))):
                things.append(("mp_skylight", 1.4, 1.0, 0.35))
        placed = []
        for j, (m, w, d, h) in enumerate(things):
            for tries in range(12):
                s = _u(kk, f"s{j}:{tries}")
                t = _u(kk, f"t{j}:{tries}")
                c = rc[0] + ax * (w / 2 + 0.5 + s * max(la - w - 1, 0)) + ay * (d / 2 + 0.5 + t * max(lb - d - 1, 0))
                fp = shapely.Polygon([c + ax * sx * w / 2 + ay * sy * d / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
                if not inner.contains(fp) or any(fp.buffer(0.6).intersects(p) for p in placed):
                    continue
                zc = float(Z[z_of.query(c)[1]])
                placed.append(fp)
                _block(out, m, c, ax * w / 2, ay * d / 2, zc - 0.05, zc + h)
                rep["roof_things"] += 1
                break


def _quad(out, mat, P, want, L, kind="roof"):
    P = [np.asarray(p, float) for p in P]
    want = np.asarray(want, float)
    if len(want) == 2:
        want = np.r_[want, 0.0]
    h0 = max(np.linalg.norm(P[3] - P[0]), 1e-3)
    uvq = [(0, 0), (L / 2, 0), (L / 2, h0 / 2), (0, h0 / 2)]
    for i, j, k in ((0, 1, 2), (0, 2, 3)):
        t = np.array([P[i], P[j], P[k]])
        w = np.array([uvq[i], uvq[j], uvq[k]])
        if _side(t, want) < 0:
            t, w = t[::-1], w[::-1]
        out.add(mat, t, w, kind)


def _block(out, mat, c, hx, hy, z0, z1, bottom=False):
    C = [c - hx - hy, c + hx - hy, c + hx + hy, c - hx + hy]
    for a, b in zip(C, C[1:] + C[:1]):
        L = float(np.linalg.norm(b - a))
        e = (b - a) / max(L, 1e-9)
        _quad(out, mat, (np.r_[a, z0], np.r_[b, z0], np.r_[b, z1], np.r_[a, z1]), np.r_[e[1], -e[0], 0] *
              np.sign(np.dot(np.r_[(a + b) / 2 - c, 0], np.r_[e[1], -e[0], 0]) or 1), L)
    _quad(out, mat, [np.r_[p, z1] for p in C], np.array([0, 0, 1.0]), float(np.linalg.norm(2 * hx)))
    if bottom:
        _quad(out, mat, [np.r_[p, z0] for p in C], np.array([0, 0, -1.0]), float(np.linalg.norm(2 * hx)))


# ------------------------------------------------------------------ posts and beams
POST_CLAD = 0.30             # m: the posts (0.20 m, buildings_mesh / roof_posts) clad to this
BEAM_W, BEAM_H = 0.20, 0.30  # m: the beam from post to post under the roof
BEAM_MAX = 6.5               # m between two posts a beam joins
FOOT_W, FOOT_H = 0.42, 0.18  # m: the concrete foot of a post, out of the ground


def find_posts(Wv, ix, C, pc):
    """(c (2,), z0, z1) of the posts of the building parts in bld_plaster: the faces in the posts' vertex colour,
    joined into columns no wider than 0.3 m."""
    if C is None or ix.shape[1] < 4:
        return []
    col = C[ix[:, 3]]
    on = np.abs(col[:, :3] - pc[:3]).max(1) < 0.01
    on = on.reshape(-1, 3).all(1)
    if not on.any():
        return []
    T = Wv[ix[:, 0]].reshape(-1, 3, 3)[on]
    c = T.mean(1)[:, :2]
    tree = cKDTree(c)
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    pairs = tree.query_pairs(0.25, output_type="ndarray")
    n = len(c)
    _, lab = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)),
                                  directed=False) if len(pairs) else (n, np.arange(n))
    out = []
    for k in np.unique(lab):
        P = T[lab == k].reshape(-1, 3)
        if np.ptp(P[:, :2], axis=0).max() > 0.35 or np.ptp(P[:, 2]) < 1.0:
            continue
        out.append((P[:, :2].mean(0), float(P[:, 2].min()), float(P[:, 2].max())))
    return out


def post_parts(out, posts, wood, rep):
    """Cladding, foot and the beams joining the posts of one building."""
    m = "mp_post_wood" if wood else "mp_post_conc"
    for c, z0, z1 in posts:
        h = POST_CLAD / 2
        _block(out, m, c, np.array([h, 0.0]), np.array([0.0, h]), z0 + 0.3, z1 - 0.01)
        if not wood:
            _block(out, "mp_post_conc", c, np.array([FOOT_W / 2, 0.0]), np.array([0.0, FOOT_W / 2]), z0 + 0.3,
                   z0 + 0.5 + FOOT_H)
        else:   # a stone under the wooden post
            _block(out, "mp_post_stone", c, np.array([FOOT_W / 2, 0.0]), np.array([0.0, FOOT_W / 2]), z0 + 0.3,
                   z0 + 0.5 + FOOT_H)
        rep["posts"] += 1
    if len(posts) < 2:
        return
    P = np.array([p[0] for p in posts])
    Z = np.array([p[2] for p in posts])
    tree = cKDTree(P)
    done = set()
    for i, j in tree.query_pairs(BEAM_MAX):
        if abs(Z[i] - Z[j]) > 0.4:
            continue
        # only the nearest neighbours along a line: no beam across a square of four posts
        d = np.linalg.norm(P[j] - P[i])
        mid = (P[i] + P[j]) / 2
        if len(tree.query_ball_point(mid, d / 2 - 0.05)) > 0:
            continue
        a, b = P[i], P[j]
        u = (b - a) / d
        nn = np.array([-u[1], u[0]])
        zt = min(Z[i], Z[j]) - 0.01
        c = (a + b) / 2
        _block(out, m, c, u * (d / 2 + POST_CLAD / 2), nn * BEAM_W / 2, zt - BEAM_H, zt, bottom=True)
        rep["beams"] += 1


# ------------------------------------------------------------------ textures and materials
def textures(dst):
    rng = np.random.default_rng(311)
    n = 256
    # metal coping / flashing: galvanised, a few seams
    v = 0.62 * (1 + 0.04 * bt.noise(n, n, 2, rng) + 0.05 * bt.aniso_noise(n, n, 1, 40, rng))
    seam = (np.arange(n) % 128 < 2)[None, :]
    v = np.where(seam, v * 0.7, v)
    bt.save(os.path.join(dst, "t_coping_b.color.png"), bt.to8(np.stack([v, v * 1.0, v * 0.98], -1)))
    # roof units: painted sheet metal with louvres
    Y = np.arange(n)[:, None] * np.ones((1, n))
    lv = 0.72 * (1 + 0.03 * bt.noise(n, n, 2, rng)) * (0.85 + 0.15 * ((Y % 16) > 3))
    bt.save(os.path.join(dst, "t_hvac_b.color.png"), bt.to8(np.stack([lv, lv * 1.01, lv * 1.02], -1)))
    # skylight: dark glass in a frame
    g = np.full((n, n), 0.15)
    fr = np.zeros((n, n), bool)
    fr[:12], fr[-12:], fr[:, :12], fr[:, -12:] = True, True, True, True
    fr[:, n // 2 - 4:n // 2 + 4] = True
    col = np.stack([g, g * 1.1, g * 1.3], -1)
    col[fr] = 0.7
    bt.save(os.path.join(dst, "t_skylight_b.color.png"), bt.to8(col))
    # dark stained timber, grain along v
    g = bt.aniso_noise(n, n, 40, 1.2, rng)
    wv = 0.30 * (1 + 0.12 * g + 0.04 * bt.noise(n, n, 3, rng))
    bt.save(os.path.join(dst, "t_wood_b.color.png"), bt.to8(np.stack([wv, wv * 0.78, wv * 0.58], -1)))


FLAT_OLD = 0.81          # mean of bld_textures.roof_flat: the built roofs' vertex colours are 0.62 / this
FLAT_MEAN = 0.60         # new mean: the roofs come out about 0.42 (they read near white at 0.62 in the sun)


def flat_roof_texture(dst, n=1024, tile_m=4.0):
    """v3.2: the flat roofs were one light, even gravel (michi's screenshots: white slabs from above). Now darker,
    as weathered ballast and membrane: 1 m bitumen sheets with lapped seams across the tile, gravel ballast in
    drifts over them, dark water marks where puddles dry, a little moss. Same file names, so a built level takes
    it as it is; the buildings' vertex colours stay (the mean drops from FLAT_OLD to FLAT_MEAN)."""
    rng = np.random.default_rng(3121)
    px = n / tile_m
    X = np.arange(n)[None, :] / px * np.ones((n, 1))
    sheet = (X % 1.0)
    seam = np.exp(-((sheet - 0.02) / 0.012) ** 2)            # the lap of each sheet over the next
    sh_id = np.floor(X).astype(int) % 4
    memb = 0.46 + 0.03 * (sh_id - 1.5) / 1.5 + 0.03 * bt.noise(n, n, 0.3 * px, rng)
    memb = memb * (1 - 0.25 * seam)
    peb = bt.noise(n, n, 1.2, rng)
    grav = 0.55 * (1 + 0.08 * peb + 0.06 * bt.noise(n, n, 6, rng))
    drift = bt.noise(n, n, 0.35 * px, rng) + 0.5 * bt.noise(n, n, 0.08 * px, rng)
    w = np.clip((drift + 0.2) / 1.2, 0, 1)                    # ballast over about two thirds
    v = memb * (1 - w) + grav * w
    stain = np.clip(bt.noise(n, n, 0.25 * px, rng) - 0.9, 0, 1.2)
    v = v * (1 - 0.22 * stain)
    moss = np.clip(bt.noise(n, n, 0.05 * px, rng) - 2.0, 0, 1) * (w > 0.5)
    col = np.stack([v * 1.0, v * 0.985, v * 0.95], -1)
    col = col * (1 - 0.6 * moss[..., None]) + np.array([0.30, 0.34, 0.20]) * 0.6 * moss[..., None]
    col = col * (FLAT_MEAN / float(col.mean()))
    bt.save(os.path.join(dst, "t_roof_flat_b.color.png"), bt.to8(col))
    hgt = peb * w * 1.5 + seam * 2.0
    bt.save(os.path.join(dst, "t_roof_flat_nm.normal.png"), bt.normal_map(hgt, 0.8))
    bt.save(os.path.join(dst, "t_roof_flat_r.data.png"), bt.to8(0.88 + 0.06 * w - 0.1 * stain))


def materials():
    t = f"/levels/{LEVEL_NAME}/{D}"
    return [bng.material("mp_coping", f"{t}/t_coping_b.color.png", roughness=0.45, metallic=0.6),
            bng.material("mp_hvac", f"{t}/t_hvac_b.color.png", roughness=0.5, metallic=0.4),
            bng.material("mp_vent", f"{t}/t_coping_b.color.png", roughness=0.5, metallic=0.5),
            bng.material("mp_roofbox", f"/levels/{LEVEL_NAME}/art/shapes/buildings/t_bld_plaster_b.color.png",
                         roughness=0.9, base_color=[0.62, 0.61, 0.58, 1]),
            bng.material("mp_skylight", f"{t}/t_skylight_b.color.png", roughness=0.15, metallic=0.2),
            bng.material("mp_post_conc", f"/levels/{LEVEL_NAME}/art/shapes/buildings/t_bld_plaster_b.color.png",
                         roughness=0.9, base_color=[0.42, 0.42, 0.40, 1]),
            bng.material("mp_post_wood", f"{t}/t_wood_b.color.png", roughness=0.85),
            bng.material("mp_post_stone", f"/levels/{LEVEL_NAME}/art/shapes/buildings/t_bld_ashlar_b.color.png",
                         roughness=0.85)]


# ------------------------------------------------------------------ the step
TERRACE_MODULES = (("modern_tall", "modern_tall", "bal_roller_white"), ("bal_roller_grey", "modern_tall"),
                   ("modern_tall",), ("bal_roller_white", "modern_tall", "modern_tall"))
TERRACE_H = (2.3, 4.5)   # m: the height of a wall standing on a flat roof that gets doors (one storey)
TERRACE_STEP = 2.8       # m between the doors along it
TERRACE_END = 0.6        # m kept free at each end of a wall run
TERRACE_MIN = 4.0        # m: shorter walls on a roof (a stair head, a chimney block) get none


def terrace_fronts(out, W_walls, F_flat, open_c, key, specs, rects, AW, AH, rep):
    """Glass doors and roller-shutter doors on the walls that stand on a flat roof (the fronts of stepped terrace
    houses, a storey set back over a flat roof) and have no opening: buildings_mesh put openings only on the
    facades that stand on the ground, and michi's screenshot showed a stepped house of five blank white fronts.
    W_walls (k, 3, 3) wall triangles, F_flat (m, 3, 3) the flat roof triangles, open_c (j, 3) the middles of the
    shape's openings."""
    if not len(W_walls) or not len(F_flat):
        return
    flat = road_mesh.TriSurface(F_flat)
    otree = cKDTree(open_c) if len(open_c) else None
    T = W_walls
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(nz, axis=1)
    vert = np.abs(nz[:, 2]) < 0.05 * np.maximum(ln, 1e-12)
    runs = {}
    for t in T[vert]:
        zs = np.sort(t[:, 2])
        lo = t[np.abs(t[:, 2] - zs[0]) < 0.05]
        if len(lo) != 2:
            continue
        a, b = lo[0], lo[1]
        d = b[:2] - a[:2]
        L = float(np.linalg.norm(d))
        if L < 0.3:
            continue
        u = d / L
        nrm = np.array([-u[1], u[0]])
        if u[0] < 0 or (abs(u[0]) < 1e-6 and u[1] < 0):     # one direction per line, so the pieces of a run join
            u, nrm = -u, -nrm
        off = float(nrm @ a[:2])
        k = (round(u[0], 2), round(u[1], 2), round(off * 4) / 4, round(float(zs[0]) * 4) / 4)
        r = runs.setdefault(k, [u, nrm, off, float(zs[0]), []])
        r[4].append((float(u @ a[:2]), float(u @ b[:2]), float(zs[2])))
    sets = TERRACE_MODULES[int(hashlib.md5(key.encode()).hexdigest(), 16) % len(TERRACE_MODULES)]
    for u, nrm, off, z0, pieces in runs.values():
        pieces = sorted((min(p, q), max(p, q), top) for p, q, top in pieces)
        merged = []
        for s0, s1, top in pieces:
            if merged and s0 <= merged[-1][1] + 0.05:
                merged[-1][1] = max(merged[-1][1], s1)
                merged[-1][2] = min(merged[-1][2], top)
            else:
                merged.append([s0, s1, top])
        for s0, s1, top in merged:
            h = top - z0
            L = s1 - s0
            if not (TERRACE_H[0] <= h <= TERRACE_H[1]) or L < TERRACE_MIN:
                continue
            mid = u * (s0 + s1) / 2 + nrm * off
            side = 0
            for sg in (1, -1):              # the roof the wall stands on lies in front of it, at its foot
                p = mid + nrm * sg * 0.8
                zr = flat.height([p[0]], [p[1]], "near", zhint=[z0])[0]
                if np.isfinite(zr) and abs(zr - z0) < 0.3:
                    side = sg if side == 0 else 2
            if side not in (1, -1):
                continue
            n3 = np.r_[nrm * side, 0.0]
            cnt = max(1, int((L - 2 * TERRACE_END) // TERRACE_STEP))
            for i in range(cnt):
                name = sets[i % len(sets)]
                if name not in specs or name not in rects:
                    continue
                mw, mh, _ = specs[name]
                c = s0 + TERRACE_END + (L - 2 * TERRACE_END) * (i + 0.5) / cnt
                base = u * c + nrm * off
                if otree is not None and otree.query_ball_point([base[0], base[1], z0 + mh / 2], 1.2):
                    continue
                if mh > h - 0.15:
                    continue
                e = np.r_[u, 0.0]
                if np.dot(np.cross(e, [0, 0, 1.0]), n3) < 0:       # left to right seen from outside
                    e = -e
                P = np.r_[base, z0 + 0.02] - e * mw / 2 + n3 * OFFSET
                q = np.array([P, P + e * mw, P + e * mw + [0, 0, mh], P + [0, 0, mh]])
                x, y, w, hh = rects[name]
                quv = np.array([[x / AW, 1 - (y + hh) / AH], [(x + w) / AW, 1 - (y + hh) / AH],
                                [(x + w) / AW, 1 - y / AH], [x / AW, 1 - y / AH]])
                for tri, uv in (((q[0], q[1], q[2]), (quv[0], quv[1], quv[2])),
                                ((q[0], q[2], q[3]), (quv[0], quv[2], quv[3]))):
                    t3, w3 = np.array(tri), np.array(uv)
                    if np.dot(np.cross(t3[1] - t3[0], t3[2] - t3[0]), n3) < 0:
                        t3, w3 = t3[::-1], w3[::-1]
                    out.add("bld_openings", t3, w3)
                rep["terrace_doors"] += 1
                rep["parts"] += opening_relief(out, q, quv, name, specs[name], rects[name], n3, AW, AH,
                                               np.zeros(2))


def wall_sign(walls_tree, wall_tris, c, n):
    """+1 if the wall the opening at c lies on is behind it along n (n points out), -1 if in front, 0 unknown."""
    if walls_tree is None:
        return 0
    ks = walls_tree.query_ball_point(c, 1.5)
    best = None
    for k in ks:
        t = wall_tris[k]
        m = np.cross(t[1] - t[0], t[2] - t[0])
        lm = np.linalg.norm(m)
        if lm < 1e-9 or abs(np.dot(m / lm, n)) < 0.95:
            continue
        d = float(np.dot(c - t[0], n))
        if abs(d) < 0.12 and (best is None or abs(d) < abs(best)):
            best = d
    if best is None or abs(best) < 0.005:
        return 0
    return 1 if best > 0 else -1


def facade_relief_step(root, report=None, only=None):
    """only: a function (x, y) -> bool, the building shapes whose position passes it (previews)."""
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    specs = module_specs()
    rects = atlas_rects()
    AW, AH = bt.ATLAS
    names = [k for k in specs if k in rects]
    R = np.array([[rects[k][0] / AW, 1 - (rects[k][1] + rects[k][3]) / AH, (rects[k][0] + rects[k][2]) / AW,
                   1 - rects[k][1] / AH] for k in names])
    rep = {"shapes": 0, "openings": 0, "openings_relief": 0, "parts": 0, "unknown_side": 0, "flat_roofs": 0,
           "parapet_m": 0.0, "roof_things": 0, "flat_low": 0, "posts": 0, "beams": 0,
           "terrace_doors": 0}
    out = Out()
    from roof_posts import post_color
    pc = post_color(zi, lv)
    shapes = []
    for o in pl.read_items(zi, f"{lv}/main/MissionGroup/buildings/items.level.json"):
        sn = o.get("shapeName", "").lstrip("/")
        if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or "/buildings/bld_" not in sn:
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
        if only is not None and not only(pos[0], pos[1]):
            continue
        shapes.append((sn, pos))

    def relief(shape):
        """The parts of one building shape and their counts."""
        sn, pos = shape
        out, rep = Out(), dict.fromkeys(empty, 0)
        V, N, T, C, parts, _ = parse_near(zi.read(sn).decode("utf-8"))
        W = V + pos
        pm = {}
        for m, ix in parts:
            pm.setdefault(m, []).append(ix)
        pm = {m: np.concatenate(v) for m, v in pm.items()}
        wall_m = [m for m in pm if m in ("bld_plaster", "bld_stone") or m.startswith("mp_bld_photo")]
        wall_tris = np.concatenate([W[pm[m][:, 0]].reshape(-1, 3, 3) for m in wall_m]) if wall_m else np.zeros((0, 3, 3))
        wtree = cKDTree(wall_tris.mean(1)) if len(wall_tris) else None
        roofs = [W[pm[m][:, 0]].reshape(-1, 3, 3) for m in pm if m.startswith("bld_roof")]
        roof = road_mesh.TriSurface(np.concatenate(roofs)) if roofs else None
        ocs = []
        for m in ("bld_openings", "bld_openings_lit"):
            if m not in pm:
                continue
            ix = pm[m]
            tri = W[ix[:, 0]].reshape(-1, 3, 3)
            uv = T[ix[:, 2 if ix.shape[1] > 2 else 1]].reshape(-1, 3, 2)
            for k in range(0, len(tri) - 1, 2):
                q6 = np.concatenate([tri[k], tri[k + 1]])
                w6 = np.concatenate([uv[k], uv[k + 1]])
                key = np.round(q6 * 1000).astype(np.int64)
                _, first = np.unique(key, axis=0, return_index=True)
                if len(first) != 4:
                    continue
                q, quv = q6[np.sort(first)], w6[np.sort(first)]
                if q[:, 2].max() - q[:, 2].min() < 0.3:
                    continue
                rep["openings"] += 1
                ocs.append(q.mean(0))
                shift = np.floor(quv.mean(0))
                fr = quv - shift
                uc = fr.mean(0)
                j = np.flatnonzero((R[:, 0] - 1e-4 <= uc[0]) & (uc[0] <= R[:, 2] + 1e-4) &
                                   (R[:, 1] - 1e-4 <= uc[1]) & (uc[1] <= R[:, 3] + 1e-4))
                if not len(j):
                    continue
                name = names[j[0]]
                nrm = np.cross(q[1] - q[0], q[2] - q[0])
                nrm[2] = 0
                ln = np.linalg.norm(nrm)
                if ln < 1e-6:
                    continue
                nrm /= ln
                s = wall_sign(wtree, wall_tris, q.mean(0), nrm)
                if s == 0 and roof is not None:
                    s = outward(roof, q.mean(0)[:2], nrm[:2])
                if s == 0:
                    rep["unknown_side"] += 1
                    continue
                rep["parts"] += opening_relief(out, q, fr, name, specs[name], rects[name], nrm * s, AW, AH, shift)
                rep["openings_relief"] += 1
        if "bld_plaster" in pm:
            posts = find_posts(W, pm["bld_plaster"], C, pc)
            if posts:
                tiled = [W[pm[m][:, 0]].reshape(-1, 3, 3) for m in pm if m in ("bld_roof_coppi", "bld_roof_tegole",
                                                                                  "bld_roof_piode")]
                tiles_xy = np.concatenate(tiled).mean(1)[:, :2] if tiled else np.zeros((0, 2))
                tt = cKDTree(tiles_xy) if len(tiles_xy) else None
                groups = {}
                for p in posts:          # wood under a tiled roof (a porch), concrete elsewhere
                    wood = tt is not None and tt.query(p[0])[0] < 2.5
                    groups.setdefault(wood, []).append(p)
                for wood, ps in groups.items():
                    post_parts(out, ps, wood, rep)
        if "bld_roof_flat" in pm:
            F = W[pm["bld_roof_flat"][:, 0]].reshape(-1, 3, 3)
            nz = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])
            ln = np.linalg.norm(nz, axis=1)
            flat = np.abs(nz[:, 2]) > np.cos(np.radians(FLAT_DEG)) * np.maximum(ln, 1e-12)
            if flat.any():
                feet = cKDTree(wall_tris.reshape(-1, 3)[:, :2]) if len(wall_tris) else None
                wz = wall_tris.reshape(-1, 3)[:, 2] if len(wall_tris) else None

                def ground(x, y):
                    if feet is None:
                        return -1e9
                    k = feet.query_ball_point([x, y], 20.0)
                    return float(wz[k].min()) if k else -1e9
                flat_roof_parts(out, F[flat], sn, rep, ground)
                terrace_fronts(out, wall_tris, F[flat], np.array(ocs).reshape(-1, 3), sn, specs, rects, AW, AH, rep)
        return out.tiles, rep
    # every shape on its own (tilepool), its triangles put in the tiles in the order of the shapes
    empty = [k for k in rep if k != "shapes"]
    for tiles, part in tilepool.pmap(relief, shapes, tilepool.level_workers(zi), chunksize=2, label="facade relief"):
        for k, mats in tiles.items():
            for m, lst in mats.items():
                out.tiles.setdefault(k, {}).setdefault(m, []).extend(lst)
        rep["shapes"] += 1
        tilepool.merge_report(rep, part)
        if rep["shapes"] % 50 == 0:
            print("facade relief: %d shapes, %.0f s" % (rep["shapes"], time.time() - t0), flush=True)
    rep["parapet_m"] = round(rep["parapet_m"])
    print("facade relief:", rep, flush=True)

    tmp = tempfile.mkdtemp(prefix="magliaso_relief_")
    try:
        new_files, items, ntri = {}, [], 0

        def write(tile):
            """(file, position, triangles, bytes) of one tile."""
            (kind, tx, ty), mats = tile
            ntri = 0
            mb = bng.MeshBuilder()
            origin = np.array([(tx + 0.5) * TILE, (ty + 0.5) * TILE, 0.0])
            allv = []
            for m, lst in sorted(mats.items()):
                Tm = np.array([t for t, _ in lst])
                Vv = Tm.reshape(-1, 3)
                UV = np.concatenate([w for _, w in lst]).reshape(-1, 2)
                mb.add(m, Vv, uvs=UV, normals=bng.flat_normals_soup(Vv))
                ntri += len(Tm)
                allv.append(Vv)
            allv = np.concatenate(allv)
            far = RELIEF_DRAW if kind == "relief" else ROOF_DRAW
            detail = max(2, int(round(0.5 * float(np.linalg.norm(np.ptp(allv, axis=0))) * optimize_level.PIX_K / far)))
            rel = f"{D}/relief_{'r' if kind == 'roof' else 'f'}{tx:+03d}_{ty:+03d}.dae".replace("relief_r", "relief_r_").replace("relief_f", "relief_f_")
            f = os.path.join(tmp, os.path.basename(rel))
            mb.write_dae(f, name="relief", origin=origin, detail=detail)
            return rel, origin, ntri, open(f, "rb").read()
        tiles = sorted(out.tiles.items(), key=lambda t: t[0])
        for rel, origin, k, data in tilepool.pmap(write, tiles, tilepool.workers(), chunksize=2, label="facade tiles"):
            new_files[f"{lv}/{rel}"] = data
            ntri += k
            # no collision: the facade relief lies on the walls, the roof relief 2.4 m or more over the ground (lod.py
            # NO_COLLISION does the same on a level built before)
            ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", origin, collision=False)
            ob["__parent"] = "relief"
            items.append(ob)
        textures(tmp)
        for name in ("t_coping_b.color.png", "t_hvac_b.color.png", "t_skylight_b.color.png", "t_wood_b.color.png"):
            new_files[f"{lv}/{D}/{name}"] = open(os.path.join(tmp, name), "rb").read()
        flat_roof_texture(tmp)
        for name in ("t_roof_flat_b.color.png", "t_roof_flat_nm.normal.png", "t_roof_flat_r.data.png"):
            new_files[f"{lv}/art/shapes/buildings/{name}"] = open(os.path.join(tmp, name), "rb").read()
        mf = os.path.join(tmp, "m.json")
        bng.write_materials(mf, materials())
        new_files[f"{lv}/{D}/relief.materials.json"] = open(mf, "rb").read()
        grp = f"{lv}/main/MissionGroup/buildings/items.level.json"
        gitems = [g for g in pl.read_items(zi, grp) if g.get("name") != "relief"]
        gitems.append({"name": "relief", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "buildings"})
        enc = lambda objs: ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs) + "\n").encode("utf-8")
        new_files[grp] = enc(gitems)
        new_files[f"{lv}/main/MissionGroup/buildings/relief/items.level.json"] = enc(items)
        stale = re.compile(r"art/shapes/buildings/relief/relief_[rf]_[-+]\d+_[-+]\d+\.dae$")
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new_files or stale.search(inf.filename):
                    continue
                zo.keep(inf)
            now = time.localtime()[:6]
            for name, data in sorted(new_files.items()):
                ni = zipfile.ZipInfo(name, now)
                ni.compress_type = zipfile.ZIP_STORED if name.endswith(".png") else zipfile.ZIP_DEFLATED
                zo.writestr(ni, data)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep.update(tiles=len(out.tiles), triangles=ntri, seconds=round(time.time() - t0))
    print("facade relief written: %d tiles, %d triangles, %.0f s" % (len(out.tiles), ntri, time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return 0
