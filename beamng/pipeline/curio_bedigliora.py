"""Curio and Bedigliora by hand (v3.4, 2026-12-19, second round of hand-made buildings, group 4: michi "modella
altre case manualmente", "fai 4 thread e fanne 12"). Four places the level had as swissBUILDINGS3D boxes with the
generic facades:

- the Municipio of Curio (Via Scüpell 7), from the Mapillary photos of 2012-2021 (draft release foto-giro2): a
  one-storey neoclassical villa on the road side (two storeys on the downhill side), pale yellow plaster with
  white pilasters, cornice and frieze, a central avant-corps with a pediment and a lunette, CASA COMUNALE on the
  frieze, an arched door with a fan light in a granite frame, brown shutters, iron grilles, two wall lamps, an
  iron fence with a gate on granite pillars, the Swiss and Ticino banners, the siren mast on the roof; the hip
  roof of coppi with the solar panels of the 2024 orthophoto on its downhill side;
- the Osteria Righini in the village core (parody: OSTERIA RIGHONI, "La Tana del Lupone"): a three-storey house
  on the lane, warm peach plaster, dark wooden eaves, the sign band over the ground floor, an arched granite
  portal, geraniums in window boxes, a wrought iron hanging sign, a menu case and two lanterns;
- the self-service fuel station of the Garage Bivio at Curio (parody: GARAGE BIVO, "Garage plas"): the curved
  canopy on two concrete arches at the corner of the garage, one dispenser on its island, the shop front with
  its lean-to roof and striped valance, the price board and the "Self 24h" pylon, the CHIOSCO sign with a round
  beer sign (parody CARDINALE), the garage's pylon with its list of services; the garage itself stays the level's;
- the Scuola media of Bedigliora (no open street photo: from the SWISSIMAGE orthophoto and the level's own block
  heights): the long two-storey classroom block with ribbon windows between concrete bands and fins, the
  one-storey block with the solar panels, the gym with its high windows and the low block joining it, the covered
  walkway, the skylight strips on the long roof, the school's lettering, the flag.

The old pieces are cut out of the merged building shapes (every geometry of them) by the triangle centroids inside
each footprint grown by a margin (the fuel station: only the stub of roof over the pump). Two shapes: the
buildings with collision, the lettering, flags, lamps and plants without.

A finishing step (after croce_bedigliora); alone: python build_level.py --finish curio_bedigliora.
Not idempotent: it refuses a level that has the shapes already.
"""
import json, math, os, shutil, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bng
import optimize_level
import da_renato as dr
from config import LEVEL_NAME

GROUP = "curio_bedigliora"
DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INTER_B = dr.INTER_B
INTER = dr.INTER

PLASTER_MEAN = 226.0                    # the level's t_bld_plaster
STONE_TEX_MEAN = 190.0                  # the granite texture below
CONCRETE_MEAN = 178.0                   # the concrete texture below
WHITE_TRIM = (244, 240, 228)
GRANITE = (176, 174, 168)
IRON = (40, 42, 44)
WOOD_DARK = (84, 56, 38)
SHUTTER_BROWN = (118, 70, 44)
GERANIUM = (196, 32, 40)
LEAF = (58, 96, 44)


def tint(rgb, mean):
    return tuple(int(min(255, c * 255 / mean)) for c in rgb)


def P(rgb):
    """A colour on the level's plaster (vertex colour = colour / the texture's mean)."""
    return tint(rgb, PLASTER_MEAN)


G = tint(GRANITE, STONE_TEX_MEAN)
CONC = (255, 255, 255)


# ------------------------------------------------------------------ frames and meshes
class Frame:
    """A building's frame: u along T, v along N (N = T turned left), z up; O the origin (level coordinates)."""

    def __init__(self, O, T):
        self.O = np.asarray(O, float)
        T = np.asarray(T, float)
        self.T = T / np.linalg.norm(T)
        self.N = np.array([-self.T[1], self.T[0]])

    def W(self, u, v, z):
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        xy = self.O + u[..., None] * self.T + v[..., None] * self.N
        return np.concatenate([xy, z[..., None]], -1)

    def uv(self, P):
        d = np.asarray(P)[..., :2] - self.O
        return d @ self.T, d @ self.N

    def vec(self, a, b, z=0.0):
        """A frame direction (a, b, z) in level coordinates."""
        n = a * self.T + b * self.N
        return np.array([n[0], n[1], z])


class FMesh(dr.Mesh):
    """da_renato's mesh in a frame of its own (boxes, faces, flat polygons and signs in u, v, z)."""

    def __init__(self, F):
        super().__init__()
        self.F = F

    def set(self, F):
        self.F = F
        return self

    def face(self, mat, a, b, c, d, nf, col, tile=1.0, uvs=None):
        F = self.F
        Fp = [F.W(*p) for p in (a, b, c, d)]
        n = F.vec(nf[0], nf[1], nf[2])
        if uvs is None:
            ax = np.abs(np.array(nf, float))
            if ax[2] > 0.7:
                uvs = [(p[0] / tile, p[1] / tile) for p in (a, b, c, d)]
            else:
                h = np.array([b[0] - a[0], b[1] - a[1]], float)
                Lh = np.hypot(*h)
                if Lh < 1e-6:
                    h = np.array([c[0] - b[0], c[1] - b[1]], float)
                    Lh = np.hypot(*h)
                h = h / Lh if Lh > 1e-6 else np.array([1.0, 0.0])
                uvs = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c, d)]
        self.quad(mat, Fp, n, uvs, col)

    def ftri(self, mat, a, b, c, nf, col, tile=1.0):
        """A triangle of frame points with world uvs on its plane."""
        F = self.F
        Pp = [F.W(*p) for p in (a, b, c)]
        n = F.vec(nf[0], nf[1], nf[2])
        ax = np.abs(np.array(nf, float))
        if ax[2] > 0.7:
            uv = [(p[0] / tile, p[1] / tile) for p in (a, b, c)]
        else:
            h = np.array([-nf[1], nf[0]], float)
            h = h / max(np.hypot(*h), 1e-9)
            uv = [((p[0] * h[0] + p[1] * h[1]) / tile, p[2] / tile) for p in (a, b, c)]
        self.tri(mat, Pp, n, uv, col)

    def poly_flat(self, mat, pts, z, up, col, tile=1.0):
        for i in range(1, len(pts) - 1):
            self.ftri(mat, (*pts[0], z), (*pts[i], z), (*pts[i + 1], z), (0, 0, 1 if up else -1), col, tile)

    def wall(self, mat, a, b, z0, z1, out, col, tile=1.0):
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), (out[0], out[1], 0), col,
                  tile)

    def sign(self, mat, cu, cv, z0, w, h, out, A, cell, off=0.0, col=(255, 255, 255)):
        """An atlas picture on a vertical quad centred at (cu, cv), facing the frame direction out; its right edge on
        the viewer's right."""
        o = np.asarray(out, float)
        r = np.array([-o[1], o[0]])
        c = np.array([cu, cv]) + off * o
        a, b = c - r * w / 2, c + r * w / 2
        self.face(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h), (o[0], o[1], 0),
                  col, uvs=A.uv(cell))

    def slab(self, mat, pts, z0, z1, col, tile=1.0, sides=True):
        """A prism over a convex frame polygon (counter-clockwise)."""
        self.poly_flat(mat, pts, z1, True, col, tile)
        self.poly_flat(mat, pts[::-1], z0, False, col, tile)
        if sides:
            for p, q in zip(pts, pts[1:] + pts[:1]):
                e = np.subtract(q, p)
                out = np.array([e[1], -e[0]]) / max(np.hypot(*e), 1e-9)
                self.wall(mat, p, q, z0, z1, out, col, tile)


# ------------------------------------------------------------------ a rectangular building
class Bld:
    """Walls from u 0..L, v 0..-D (the front at v = 0 faces +v), its openings and roof; m with collision, d decor."""

    def __init__(self, F, L, D, m, d, A):
        self.F, self.L, self.D, self.A = F, L, D, A
        self.m, self.d = m.set(F), d.set(F)
        self.faces = {"front": ((0.0, 0.0), (L, 0.0), (0, 1)), "east": ((L, 0.0), (L, -D), (1, 0)),
                      "back": ((L, -D), (0.0, -D), (0, -1)), "west": ((0.0, -D), (0.0, 0.0), (-1, 0))}

    def bind(self):
        self.m.set(self.F)
        self.d.set(self.F)
        return self

    def face_at(self, face, s):
        a, b, out = self.faces[face]
        a, b, o = np.array(a), np.array(b), np.array(out, float)
        t = (b - a) / np.linalg.norm(b - a)
        return a + t * s, t, o

    def walls(self, z0, z1, mat, col, tile=5.0, faces=("front", "east", "back", "west")):
        for f in faces:
            a, b, out = self.faces[f]
            self.m.wall(mat, np.array(a), np.array(b), z0, z1, out, col, tile)

    def wall_part(self, face, s0, s1, z0, z1, mat, col, tile=5.0, proud=0.0):
        c0, t, o = self.face_at(face, s0)
        c1 = c0 + t * (s1 - s0)
        self.m.wall(mat, c0 + o * proud, c1 + o * proud, z0, z1, o, col, tile)

    def band(self, face, z0, z1, dv, col, mat="bld_plaster", s0=None, s1=None, tile=5.0, ends=True):
        """A horizontal band dv proud of a wall (from s0 to s1 along it; the whole face by default, then running on
        past both ends by dv to close the corners)."""
        a, b, out = self.faces[face]
        a, b, o = np.array(a), np.array(b), np.array(out, float)
        Lf = np.linalg.norm(b - a)
        t = (b - a) / Lf
        if s0 is None:
            s0, s1 = -dv, Lf + dv
        self.block(a, t, o, s0, s1, 0.0, dv, z0, z1, col, mat, tile=tile, ends=ends)

    def block(self, c, t, o, s0, s1, d0, d1, z0, z1, col, mat="mp_cb_granite", tile=1.5, ends=True, top=True,
              bottom=True, mesh=None):
        """A box beside a wall: s along it (from c along t), d out of it (along o). The back is left out."""
        m = mesh or self.m
        Pq = [c + t * s0 + o * d0, c + t * s1 + o * d0, c + t * s1 + o * d1, c + t * s0 + o * d1]
        m.wall(mat, Pq[3], Pq[2], z0, z1, o, col, tile)
        if ends:
            m.wall(mat, Pq[1], Pq[2], z0, z1, t, col, tile)
            m.wall(mat, Pq[3], Pq[0], z0, z1, -t, col, tile)
        if top:
            m.face(mat, (*Pq[0], z1), (*Pq[1], z1), (*Pq[2], z1), (*Pq[3], z1), (0, 0, 1), col, tile=tile)
        if bottom:
            m.face(mat, (*Pq[3], z0), (*Pq[2], z0), (*Pq[1], z0), (*Pq[0], z0), (0, 0, -1), col, tile=tile)

    def pilaster(self, face, s, w, z0, z1, dv, col, mat="bld_plaster"):
        c, t, o = self.face_at(face, s)
        self.block(c, t, o, -w / 2, w / 2, 0.0, dv, z0, z1, col, mat, tile=5.0, bottom=False)

    def corner_pilasters(self, w, z0, z1, dv, col, mat="bld_plaster"):
        L, D = self.L, self.D
        for face, s in (("front", w / 2 - dv), ("front", L - w / 2 + dv), ("back", w / 2 - dv), ("back", L - w / 2 + dv),
                        ("east", w / 2 - dv), ("east", D - w / 2 + dv), ("west", w / 2 - dv), ("west", D - w / 2 + dv)):
            self.pilaster(face, s, w, z0, z1, dv, col, mat)

    def window(self, face, s, z0, h, w=1.0, shutters=None, grille=False, surround=G, smat="mp_cb_granite",
               cell="window", proud=0.04, sill=True, boxes=False, rng=None, base_v=0.0):
        """A window on a face at s along it: the atlas picture `proud` out of the wall, a surround and a sill,
        open shutters (their colour) and/or an iron grille; with boxes, a flower box under it."""
        c, t, o = self.face_at(face, s)
        c = c + o * base_v
        m, d, A = self.m, self.d, self.A
        cu, cv = c + o * proud
        m.sign("mp_cb_atlas", cu, cv, z0, w, h, o, A, cell)
        if surround is not None:
            for p0, p1, za, zb in ((-w / 2 - 0.12, -w / 2, z0, z0 + h), (w / 2, w / 2 + 0.12, z0, z0 + h),
                                   (-w / 2 - 0.12, w / 2 + 0.12, z0 + h, z0 + h + 0.14)):
                self.block(c, t, o, p0, p1, 0.0, 0.07, za, zb, surround, smat)
            if sill:
                self.block(c, t, o, -w / 2 - 0.16, w / 2 + 0.16, 0.0, 0.11, z0 - 0.08, z0, surround, smat)
        if shutters is not None:
            for side in (-1, 1):
                p = c + t * side * (w / 2 + 0.13)
                q = p + t * side * (w / 2)
                mid = (p + q) / 2 + o * 0.03
                m.sign("mp_cb_atlas", mid[0], mid[1], z0 - 0.02, np.linalg.norm(q - p), h + 0.04, o, A, "shutter",
                       col=shutters)
                self.block(q, t, o, -0.015, 0.015, 0.0, 0.04, z0 - 0.02, z0 + h + 0.02, shutters, "mp_cb_white",
                           tile=1.0)
        if grille:
            for k in range(5):
                p = c + t * (-w / 2 + w * (k + 0.5) / 5) + o * 0.09
                m.tube("mp_cb_white", [self.F.W(p[0], p[1], z0 + 0.02), self.F.W(p[0], p[1], z0 + h - 0.02)], 0.012, IRON,
                       k=5)
            for zz in (z0 + 0.25, z0 + h - 0.25):
                p, q = c - t * w / 2 + o * 0.09, c + t * w / 2 + o * 0.09
                m.tube("mp_cb_white", [self.F.W(p[0], p[1], zz), self.F.W(q[0], q[1], zz)], 0.012, IRON, k=5)
        if boxes:
            self.block(c, t, o, -w / 2 - 0.05, w / 2 + 0.05, 0.12, 0.34, z0 - 0.02, z0 + 0.18, (96, 70, 50),
                       "mp_cb_white", tile=1.0)
            rng = rng or np.random.default_rng(5)
            for k in range(4):
                p = c + t * (-w / 2 + w * (k + 0.5) / 4) + o * 0.23
                d.blob("mp_cb_white", self.F.W(p[0], p[1], z0 + 0.28), (0.17, 0.17, 0.14), LEAF, rng, k=5)
                d.blob("mp_cb_white", self.F.W(p[0] + 0.02, p[1], z0 + 0.38), (0.09, 0.09, 0.07), GERANIUM, rng, k=4)

    # -- roofs
    def roof_plane(self, mat, pts, col, tile=4.0, mesh=None):
        """A sloping roof polygon of frame points (u, v, z): uvs as buildings_mesh.roof_uvs (along the eaves and
        down the slope)."""
        m = mesh or self.m
        Wp = [self.F.W(*p) for p in pts]
        n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
        if n[2] < 0:
            n = -n
        n /= np.linalg.norm(n)
        down = np.array([n[0], n[1]]) / max(np.hypot(n[0], n[1]), 1e-9)
        along = np.array([-down[1], down[0]])
        uv = [((p[:2] * along).sum() / tile, (p[:2] * down).sum() / max(abs(n[2]), 0.3) / tile) for p in Wp]
        for i in range(1, len(Wp) - 1):
            m.tri(mat, [Wp[0], Wp[i], Wp[i + 1]], n, [uv[0], uv[i], uv[i + 1]], col)
        return n

    def hip_roof(self, ze, pitch, over, mat="bld_roof_coppi", col=(255, 255, 255), edge=(150, 120, 96), soffit=None):
        """The hip roof over the walls (its ridge along u): eaves `over` out at ze. Returns the ridge's z and the
        plane z(u, v) of the downhill (back) side."""
        L, D = self.L, self.D
        e0, e1, f0, f1 = -over, L + over, -D - over, over
        half = (f1 - f0) / 2
        zr = ze + half * math.tan(pitch)
        vr = (f0 + f1) / 2
        r0, r1 = e0 + half, e1 - half
        a, b, c, d = (e0, f1, ze), (e1, f1, ze), (e1, f0, ze), (e0, f0, ze)
        R0, R1 = (r0, vr, zr), (r1, vr, zr)
        for pl in ([a, b, R1, R0], [c, d, R0, R1], [b, c, R1], [d, a, R0]):
            self.roof_plane(mat, pl, col)
        self._eaves([(e0, f1), (e1, f1), (e1, f0), (e0, f0)], ze, edge, soffit)
        return zr

    def gable_roof(self, ze, pitch, over, ends=0.5, mat="bld_roof_coppi", col=(255, 255, 255), edge=(150, 120, 96),
                   soffit=None, gable_col=None, wall_top=None):
        """A gable roof, ridge along u; the gable walls up to it (plaster in gable_col)."""
        L, D = self.L, self.D
        e0, e1, f0, f1 = -ends, L + ends, -D - over, over
        half = (f1 - f0) / 2
        zr = ze + half * math.tan(pitch)
        vr = (f0 + f1) / 2
        self.roof_plane(mat, [(e0, f1, ze), (e1, f1, ze), (e1, vr, zr), (e0, vr, zr)], col)
        self.roof_plane(mat, [(e1, f0, ze), (e0, f0, ze), (e0, vr, zr), (e1, vr, zr)], col)
        self._eaves([(e0, f1), (e1, f1), (e1, f0), (e0, f0)], ze, edge, soffit, gables=(zr, vr))
        if gable_col is not None:
            wt = wall_top if wall_top is not None else ze + over * math.tan(pitch)
            zt = lambda v: ze + (min(v - f0, f1 - v)) * math.tan(pitch)
            for u, out in ((0.0, (-1, 0, 0)), (L, (1, 0, 0))):
                self.m.ftri("bld_plaster", (u, 0.0, wt), (u, -D, wt), (u, vr, zt(vr) - 0.02), out, gable_col, 5.0)
        return zr

    def _eaves(self, ring, ze, edge, soffit, gables=None):
        """The edge of the roof (the tiles' thickness, a gutter along the eaves) and the soffit under the overhang."""
        m = self.m
        for i in range(len(ring)):
            p, q = np.array(ring[i]), np.array(ring[(i + 1) % len(ring)])
            e = q - p
            out = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            if gables is not None and abs(e[0]) < 1e-6:
                zr, vr = gables                                  # a gable's verge: the sloping edge board
                for (va, za), (vb, zb) in (((p[1], ze), (vr, zr)), ((vr, zr), (q[1], ze))):
                    m.face("mp_cb_white", (p[0], va, za - 0.16), (p[0], vb, zb - 0.16), (p[0], vb, zb + 0.02),
                           (p[0], va, za + 0.02), (out[0], out[1], 0), edge)
                continue
            m.wall("mp_cb_white", p, q, ze - 0.16, ze + 0.02, out, edge)
            m.tube("mp_cb_white", [self.F.W(p[0] + out[0] * 0.06, p[1] + out[1] * 0.06, ze - 0.08),
                                   self.F.W(q[0] + out[0] * 0.06, q[1] + out[1] * 0.06, ze - 0.08)], 0.06, (120, 110, 100), k=6)
        if soffit is not None:
            m.poly_flat("mp_cb_white", [tuple(r) for r in ring[::-1]], ze - 0.16, False, soffit)

    def flat_roof(self, z, parapet=0.5, col=(150, 148, 144), coping=(200, 198, 192), inset=0.3):
        """A flat roof (gravel) inside a parapet `parapet` high round the walls, a metal coping on it."""
        L, D, m = self.L, self.D, self.m
        m.poly_flat("bld_roof_flat", [(inset, -D + inset), (L - inset, -D + inset), (L - inset, -inset), (inset, -inset)],
                    z, True, col, tile=4.0)
        zt = z + parapet
        for f in self.faces:
            a, b, out = self.faces[f]
            a, b, o = np.array(a), np.array(b), np.array(out, float)
            t = (b - a) / np.linalg.norm(b - a)
            m.wall("mp_cb_concrete", a + t * 0 - o * inset, b - o * inset, z, zt, -o, CONC, 3.0)   # the inner face
            self.block(a, t, o, -0.05, np.linalg.norm(b - a) + 0.05, -inset, 0.05, zt, zt + 0.06, coping,
                       "mp_cb_white", tile=1.0)


# ------------------------------------------------------------------ textures
def _font(path, px):
    try:
        return ImageFont.truetype(path, px)
    except OSError:
        return ImageFont.load_default()


def _noise(n, scale, amp, seed):
    r = np.random.default_rng(seed)
    g = r.standard_normal((n // scale + 2, n // scale + 2))
    g = Image.fromarray(((g - g.min()) / np.ptp(g) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return (np.asarray(g, np.float32) / 255 - 0.5) * 2 * amp


def _flag_ch(n=384):
    im = Image.new("RGBA", (n, n), (218, 30, 40, 255))
    d = ImageDraw.Draw(im)
    a, b, c = n * 0.40, n * 0.60, n * 0.1875
    d.rectangle([a, c, b, n - c], fill=(255, 255, 255))
    d.rectangle([c, a, n - c, b], fill=(255, 255, 255))
    return im


def textures():
    """{file: PIL image} and the atlas."""
    rng = np.random.default_rng(7101)
    A = dr.Atlas(4096)                  # 2048 ran out at the fuel station's cells (shop windows showed CASA COMUNALE)
    dr_ctext = dr._ctext
    # a casement window: white frames, three panes a leaf, dark glass with a sky reflection at the top
    im = Image.new("RGBA", (256, 400), (238, 236, 230, 255))
    d = ImageDraw.Draw(im)
    for x0 in (14, 132):
        for k in range(3):
            y0 = 16 + k * 124
            g = Image.linear_gradient("L").resize((104, 112)).point(lambda p: 40 + p // 5)
            im.paste(Image.merge("RGB", (g, g.point(lambda p: p + 4), g.point(lambda p: p + 10))), (x0, y0))
            d.line([(x0 + 8, y0 + 100), (x0 + 60, y0 + 10)], fill=(120, 130, 140), width=3)
    d.rectangle([0, 0, 255, 399], outline=(222, 220, 214), width=10)
    d.line([(128, 0), (128, 399)], fill=(226, 224, 218), width=12)
    A.put("window", im)
    # a dark wooden casement (old houses of the village core)
    im = Image.new("RGBA", (256, 400), (92, 64, 44, 255))
    d = ImageDraw.Draw(im)
    for x0 in (16, 134):
        for k in range(2):
            y0 = 18 + k * 188
            g = Image.linear_gradient("L").resize((106, 172)).point(lambda p: 36 + p // 5)
            im.paste(Image.merge("RGB", (g, g.point(lambda p: p + 4), g.point(lambda p: p + 9))), (x0, y0))
    A.put("window_wood", im)
    # the louvred shutter leaf (white: the vertex colour gives its colour)
    im = Image.new("RGBA", (128, 400), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 127, 399], outline=(200, 200, 200), width=10)
    for y in range(16, 390, 14):
        d.rectangle([12, y, 115, y + 5], fill=(170, 170, 170))
    d.rectangle([10, 192, 117, 206], fill=(225, 225, 225))
    A.put("shutter", im)
    # the municipio's door: two leaves of brown wood with diamond panels under a fan light (an arch, plaster round it)
    im = Image.new("RGBA", (300, 620), (238, 222, 170, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 150, 299, 619], fill=(92, 50, 36))
    d.pieslice([0, 0, 299, 300], 180, 360, fill=(46, 44, 42))
    for k in range(9):
        a = math.pi * (k + 1) / 10
        d.line([(150, 150), (150 - 145 * math.cos(a), 150 - 145 * math.sin(a))], fill=(30, 30, 30), width=5)
    d.arc([40, 40, 260, 260], 180, 360, fill=(30, 30, 30), width=6)
    d.rectangle([0, 146, 299, 158], fill=(170, 168, 162))
    for x0 in (14, 156):
        for y0, y1 in ((176, 380), (396, 600)):
            d.rectangle([x0 + 6, y0, x0 + 124, y1], outline=(70, 36, 24), width=6)
            cx, cy = x0 + 65, (y0 + y1) // 2
            d.polygon([(cx, y0 + 20), (x0 + 112, cy), (cx, y1 - 20), (x0 + 18, cy)], outline=(66, 34, 22), fill=(102, 58, 40))
    d.line([(150, 158), (150, 619)], fill=(58, 30, 20), width=6)
    d.rectangle([138, 380, 146, 420], fill=(200, 200, 196))
    A.put("door_mun", im)
    # an old wooden door (osteria, back doors)
    im = Image.new("RGBA", (256, 480), (88, 56, 34, 255))
    d = ImageDraw.Draw(im)
    for x in range(0, 256, 32):
        d.line([(x, 0), (x, 479)], fill=(70, 44, 26), width=3)
    d.rectangle([0, 0, 255, 479], outline=(60, 38, 22), width=10)
    d.rectangle([186, 230, 200, 260], fill=(40, 40, 40))
    A.put("door_wood", im)
    # the glass door of the osteria (inside the portal): a lit room behind small panes
    im = Image.new("RGBA", (256, 480), (74, 48, 30, 255))
    d = ImageDraw.Draw(im)
    for k in range(4):
        for j in range(2):
            x0, y0 = 22 + j * 112, 20 + k * 84
            d.rectangle([x0, y0, x0 + 100, y0 + 74], fill=(156, 128, 90))
            d.rectangle([x0 + 6, y0 + 6, x0 + 94, y0 + 68], fill=(196, 160, 104))
    d.rectangle([22, 360, 234, 460], fill=(96, 62, 40))
    A.put("door_osteria", im)
    # the lunette in the pediment
    im = Image.new("RGBA", (320, 160), (238, 222, 170, 255))
    d = ImageDraw.Draw(im)
    d.pieslice([0, 0, 319, 319], 180, 360, fill=(244, 240, 228))
    d.pieslice([22, 22, 297, 297], 180, 360, fill=(48, 50, 54))
    for k in range(5):
        a = math.pi * (k + 1) / 6
        d.line([(160, 160), (160 - 140 * math.cos(a), 160 - 140 * math.sin(a))], fill=(236, 234, 228), width=8)
    A.put("lunette", im)
    # CASA COMUNALE on the frieze
    im = Image.new("RGBA", (1280, 120), (244, 240, 228, 255))
    d = ImageDraw.Draw(im)
    dr_ctext(d, (0, 0, 1280, 120), "CASA  COMUNALE", _font(SERIF, 84), (70, 66, 60), spacing=18)
    A.put("casa_comunale", im)
    # the plate beside the door
    im = Image.new("RGBA", (300, 200), (236, 234, 226, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 295, 195], outline=(150, 150, 146), width=5)
    dr_ctext(d, (0, 30, 300, 90), "COMUNE DI CURIO", _font(SERIF_B, 30), (60, 58, 56))
    dr_ctext(d, (0, 100, 300, 140), "Cancelleria", _font(SERIF, 26), (60, 58, 56))
    dr_ctext(d, (0, 142, 300, 176), "Ufficio tecnico", _font(SERIF, 26), (60, 58, 56))
    A.put("plate_curio", im)
    # banners: Switzerland, Ticino (red over blue), vertical
    im = Image.new("RGBA", (192, 480), (218, 30, 40, 255))
    im.paste(_flag_ch(192), (0, 60))
    A.put("banner_ch", im)
    im = Image.new("RGBA", (192, 480), (218, 30, 40, 255))
    ImageDraw.Draw(im).rectangle([96, 0, 191, 479], fill=(0, 80, 160))
    A.put("banner_ti", im)
    A.put("flag_ch", _flag_ch(256))
    # solar panel (dark blue cells, silver frame)
    im = Image.new("RGBA", (200, 340), (190, 192, 196, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 193, 333], fill=(24, 32, 56))
    for i in range(6):
        for j in range(10):
            x, y = 10 + i * 30.5, 10 + j * 32
            d.rectangle([x, y, x + 28, y + 29], fill=(30 + int(rng.integers(0, 10)), 42, 78))
    A.put("pv", im)
    # the osteria: the sign band on the plaster, the hanging sign, the menu
    im = Image.new("RGBA", (1600, 200), (240, 228, 200, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 1593, 193], outline=(120, 40, 34), width=8)
    dr_ctext(d, (0, 8, 1600, 150), "OSTERIA  RIGHONI", _font(SERIF_B, 118), (128, 38, 32), spacing=14)
    dr_ctext(d, (0, 140, 1600, 192), "dal 1898  \u00b7  cucina nostrana  \u00b7  vini ticinesi", _font(SERIF, 38), (90, 60, 40))
    A.put("osteria_band", im)
    im = Image.new("RGBA", (360, 300), (226, 204, 150, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 359, 299], outline=(60, 40, 26), width=14)
    dr_ctext(d, (0, 24, 360, 70), "La Tana", _font(SERIF_B, 40), (60, 40, 26))
    dr_ctext(d, (0, 68, 360, 114), "del Lupone", _font(SERIF_B, 40), (60, 40, 26))
    # a howling wolf's head (a dark silhouette)
    d.polygon([(130, 270), (150, 190), (170, 150), (196, 130), (210, 118), (214, 140), (236, 160), (252, 200),
               (238, 214), (226, 206), (222, 240), (240, 272)], fill=(52, 46, 44))
    d.polygon([(196, 130), (186, 104), (204, 122)], fill=(52, 46, 44))
    A.put("lupo", im)
    im = Image.new("RGBA", (220, 340), (60, 44, 30, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, 205, 325], fill=(28, 30, 28))
    dr_ctext(d, (14, 20, 206, 60), "MENU", _font(SERIF_B, 30), (240, 236, 220))
    for i, s in enumerate(["Polenta e brasato", "Risotto ai funghi", "Luganighe", "Formaggi d'alpe", "Torta di pane"]):
        dr_ctext(d, (14, 74 + 34 * i, 206, 104 + 34 * i), s, _font(SERIF, 17), (230, 226, 210))
    d.line([(40, 260), (180, 260)], fill=(200, 196, 180), width=2)
    dr_ctext(d, (14, 270, 206, 310), "Merlot del Ticino", _font(SERIF, 18), (230, 226, 210))
    A.put("menu", im)
    # the fuel station
    im = Image.new("RGBA", (300, 520), (236, 238, 240, 255))           # the dispenser's face
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 80], fill=(24, 96, 168))
    dr_ctext(d, (0, 8, 300, 74), "SELF 24h", _font(INTER_B, 44), (255, 255, 255))
    d.rectangle([40, 110, 260, 230], fill=(30, 34, 36))
    for k, s in enumerate(["068.42", "045.10", " 1.53"]):
        dr_ctext(d, (40, 112 + k * 38, 260, 150 + k * 38), s, _font(INTER_B, 30), (250, 190, 60))
    d.rectangle([40, 260, 260, 330], fill=(200, 202, 206))
    for k in range(3):
        d.rectangle([56 + k * 68, 272, 104 + k * 68, 318], fill=(30, 150, 60) if k == 0 else (250, 200, 30) if k == 1 else (30, 30, 30))
    d.rectangle([20, 360, 280, 500], fill=(196, 198, 202))
    d.rectangle([100, 390, 200, 470], fill=(60, 62, 66))
    A.put("dispenser", im)
    im = Image.new("RGBA", (300, 280), (30, 32, 34, 255))              # the price board
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 70], fill=(240, 240, 236))
    dr_ctext(d, (0, 6, 300, 64), "BIVO", _font(INTER_B, 44), (40, 40, 40))
    for k, (s, c) in enumerate((("1.52", (30, 150, 60)), ("1.62", (30, 30, 30)))):
        d.rectangle([12, 86 + k * 96, 70, 166 + k * 96], fill=c)
        dr_ctext(d, (12, 86 + k * 96, 70, 166 + k * 96), "95" if k == 0 else "D", _font(INTER_B, 30), (255, 255, 255))
        dr_ctext(d, (80, 82 + k * 96, 296, 170 + k * 96), s, _font(INTER_B, 76), (255, 70, 50))
    A.put("prices", im)
    im = Image.new("RGBA", (260, 400), (250, 250, 250, 255))           # the Self 24h pylon head
    d = ImageDraw.Draw(im)
    d.rectangle([0, 250, 259, 399], fill=(24, 96, 168))
    dr_ctext(d, (0, 262, 260, 320), "Self 24h", _font(INTER_B, 42), (255, 255, 255))
    dr_ctext(d, (0, 326, 260, 380), "Credit Cards", _font(INTER, 32), (255, 255, 255))
    d.rectangle([0, 0, 259, 399], outline=(160, 160, 160), width=6)
    A.put("self24", im)
    im = Image.new("RGBA", (300, 270), (246, 244, 238, 255))           # CHIOSCO with a sun
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 269], outline=(150, 150, 150), width=6)
    for k in range(12):
        a = math.pi * 2 * k / 12
        d.line([(150, 95), (150 + 80 * math.cos(a), 95 + 70 * math.sin(a))], fill=(250, 180, 30), width=7)
    d.ellipse([118, 63, 182, 127], fill=(250, 200, 40))
    d.text((40, 40), "L", font=_font(INTER_B, 44), fill=(220, 40, 40))
    d.text((228, 40), "S", font=_font(INTER_B, 44), fill=(30, 90, 170))
    d.rectangle([0, 190, 299, 269], fill=(255, 255, 255))
    dr_ctext(d, (0, 192, 300, 264), "chiosco", _font(INTER_B, 58), (30, 60, 130))
    A.put("chiosco", im)
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))                   # the round beer sign
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, 255, 255], fill=(240, 196, 30))
    d.ellipse([18, 18, 237, 237], fill=(250, 220, 70), outline=(30, 40, 110), width=6)
    dr_ctext(d, (0, 96, 256, 160), "CARDINALE", _font(INTER_B, 30), (180, 20, 30))
    dr_ctext(d, (0, 150, 256, 190), "birra dal 1788", _font(INTER, 18), (30, 40, 110))
    d.polygon([(110, 60), (146, 60), (150, 90), (106, 90)], fill=(180, 20, 30))
    A.put("beer", im)
    im = Image.new("RGBA", (300, 820), (226, 230, 234, 255))           # the garage pylon
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 200], fill=(250, 250, 250))
    d.text((22, 18), "Garage", font=_font(INTER_B, 52), fill=(214, 48, 120))
    d.text((176, 76), "plas", font=_font(INTER_B, 34), fill=(90, 90, 96))
    dr_ctext(d, (0, 118, 300, 160), "Garage", _font(INTER_B, 38), (40, 40, 44))
    dr_ctext(d, (0, 156, 300, 198), "Bivo SA", _font(INTER_B, 38), (40, 40, 44))
    for k, s in enumerate(["carrozzeria", "compra vendita", "ricarica A/C", "test gas di scarico", "auto e moto",
                           "servizio gomme", "collaudi"]):
        y = 214 + k * 86
        d.rectangle([10, y, 289, y + 76], fill=(196, 202, 210), outline=(150, 156, 164), width=3)
        dr_ctext(d, (10, y, 290, y + 76), s, _font(INTER_B, 28), (40, 44, 50))
    A.put("garage", im)
    im = Image.new("RGBA", (512, 300), (60, 64, 66, 255))              # the shop window (posters, a lit shelf)
    d = ImageDraw.Draw(im)
    for k in range(5):
        x = 20 + k * 98
        d.rectangle([x, 150, x + 80, 280], fill=(150, 146, 136))
        for j in range(4):
            d.rectangle([x + 4, 158 + j * 30, x + 76, 178 + j * 30], fill=tuple(int(v) for v in rng.integers(90, 230, 3)))
    d.rectangle([30, 30, 150, 120], fill=(240, 236, 220))
    dr_ctext(d, (30, 40, 150, 80), "APERTO", _font(INTER_B, 26), (200, 30, 30))
    dr_ctext(d, (30, 80, 150, 110), "6.30 - 20.00", _font(INTER, 18), (40, 40, 40))
    d.rectangle([330, 24, 480, 130], fill=(250, 210, 40))
    dr_ctext(d, (330, 40, 480, 110), "SWISSLAS", _font(INTER_B, 26), (200, 30, 30))
    d.rectangle([0, 0, 511, 299], outline=(196, 198, 200), width=12)
    d.line([(256, 0), (256, 299)], fill=(196, 198, 200), width=10)
    A.put("shop_window", im)
    im = Image.new("RGBA", (256, 520), (60, 64, 66, 255))              # the shop's glass door
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 255, 519], outline=(196, 198, 200), width=14)
    d.rectangle([110, 230, 146, 250], fill=(200, 200, 200))
    d.rectangle([40, 60, 216, 120], fill=(240, 240, 236))
    dr_ctext(d, (40, 60, 216, 120), "SPINGERE", _font(INTER_B, 22), (40, 40, 40))
    A.put("shop_door", im)
    im = Image.new("RGBA", (512, 64), (250, 250, 250, 255))            # the valance (red and white)
    d = ImageDraw.Draw(im)
    for k in range(0, 512, 64):
        d.rectangle([k, 0, k + 31, 63], fill=(196, 40, 36))
    A.put("valance", im)
    # the school
    im = Image.new("RGBA", (512, 256), (190, 192, 190, 255))           # ribbon windows: aluminium, 4 panes
    d = ImageDraw.Draw(im)
    for k in range(4):
        x0 = 8 + k * 126
        g = Image.linear_gradient("L").resize((112, 236)).point(lambda p: 46 + p // 4)
        im.paste(Image.merge("RGB", (g, g.point(lambda p: p + 6), g.point(lambda p: p + 14))), (x0, 10))
        d.line([(x0 + 10, 200), (x0 + 90, 40)], fill=(130, 140, 150), width=3)
        d.rectangle([x0, 150, x0 + 112, 158], fill=(178, 180, 182))
    A.put("ribbon", im)
    im = Image.new("RGBA", (512, 300), (178, 180, 182, 255))           # the glazed entrance
    d = ImageDraw.Draw(im)
    for k in range(4):
        x0 = 10 + k * 124
        d.rectangle([x0, 10, x0 + 114, 290], fill=(70, 80, 88))
        d.line([(x0 + 12, 260), (x0 + 90, 30)], fill=(130, 140, 150), width=3)
    d.rectangle([140, 150, 150, 200], fill=(200, 200, 200))
    d.rectangle([362, 150, 372, 200], fill=(200, 200, 200))
    A.put("entrance", im)
    im = Image.new("RGBA", (1800, 140), (0, 0, 0, 0))                  # the school's name in metal letters
    d = ImageDraw.Draw(im)
    dr_ctext(d, (0, 0, 1800, 140), "SCUOLA MEDIA BEDIGLIORA", _font(INTER_B, 110), (44, 46, 50, 255), spacing=8)
    A.put("scuola", im)
    im = Image.new("RGBA", (256, 512), (220, 228, 232, 255))           # a skylight's glass
    d = ImageDraw.Draw(im)
    for y in range(0, 512, 64):
        d.rectangle([0, y, 255, y + 6], fill=(170, 174, 178))
    d.rectangle([0, 0, 255, 511], outline=(170, 174, 178), width=8)
    A.put("skylight", im)
    assert min(c[1] for c in A.cells.values()) >= 0, "atlas full"
    files = {"t_cb_atlas.png": A.im.convert("RGBA")}
    n = 512
    gr = np.array([196, 191, 183], np.float32) + _noise(n, 32, 10, 3)[..., None] + rng.normal(0, 7, (n, n, 1))
    spk = rng.random((n, n))
    gr[spk < 0.05] *= 0.45
    gr[spk > 0.97] = [238, 236, 232]
    files["t_cb_granite.png"] = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    cc = np.array([178, 177, 172], np.float32) + _noise(n, 64, 9, 11)[..., None] + _noise(n, 8, 4, 12)[..., None] + \
        rng.normal(0, 3, (n, n, 1))
    for k in range(0, n, 128):                                          # board marks of the shuttering
        cc[k:k + 2] *= 0.9
    files["t_cb_concrete.png"] = Image.fromarray(np.clip(cc, 0, 255).astype(np.uint8))
    files["t_cb_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    return files, A


def materials(rel):
    Lp = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_cb_granite", color_map=f"{Lp}/t_cb_granite.png", roughness=0.6, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_cb_concrete", color_map=f"{Lp}/t_cb_concrete.png", roughness=0.85, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_cb_white", color_map=f"{Lp}/t_cb_white.png", roughness=0.5, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_cb_atlas", color_map=f"{Lp}/t_cb_atlas.png", roughness=0.6, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_cb_cutout", color_map=f"{Lp}/t_cb_atlas.png", roughness=0.6, alpha_test=110,
                     ground_type="METAL"),
        bng.material("mp_cb_cloth", color_map=f"{Lp}/t_cb_atlas.png", roughness=0.85, double_sided=True,
                     ground_type="METAL"),
        bng.material("mp_cb_glass", color_map=f"{Lp}/t_cb_white.png", roughness=0.1, metallic=0.2,
                     vert_color=True, ground_type="METAL", extra={"emissive": [True, False, False, False]}),
    ]


def banner(mesh, F, W, A, p, z, cell, w=0.62, h=1.9, along=(1, 0)):
    """A vertical banner hanging from a short arm at the top of a pole at frame point p (both faces printed)."""
    al = np.asarray(along, float)
    al = al / np.linalg.norm(al)
    out = np.array([-al[1], al[0]])
    q0 = np.asarray(p, float) + al * 0.08
    q1 = q0 + al * w
    mesh.tube("mp_cb_white", [F.W(*q0, z + 0.02), F.W(*(q1 + al * 0.05), z + 0.02)], 0.015, (210, 210, 206), k=5)
    uv = A.uv(cell)
    for side, uvs in ((1, uv), (-1, [uv[1], uv[0], uv[3], uv[2]])):
        o = out * 0.004 * side
        Pp = [F.W(*(q0 + o), z - h), F.W(*(q1 + o), z - h), F.W(*(q1 + o), z), F.W(*(q0 + o), z)]
        n = F.vec(out[0] * side, out[1] * side, 0)
        if side < 0:
            Pp = [Pp[1], Pp[0], Pp[3], Pp[2]]
        mesh.quad("mp_cb_cloth", Pp, n, uvs, (255, 255, 255))


def pole(mesh, F, p, z0, z1, r=0.05, col=(214, 214, 210)):
    mesh.tube("mp_cb_white", [F.W(*p, z0), F.W(*p, z1)], r, col, k=8)
    mesh.box("mp_cb_white", p[0] - r * 1.2, p[0] + r * 1.2, p[1] - r * 1.2, p[1] + r * 1.2, z1, z1 + 0.04, col) \
        if False else None


# ------------------------------------------------------------------ 1. the Municipio of Curio
MUN_F = Frame((-585.43, 1117.70), (0.9713, -0.2381))     # O: the front's west corner of the walls; the front faces NNE
MUN_L, MUN_D = 15.0, 6.9
MUN_ZF = 559.10                         # the paving in front (the road side)
MUN_ZB = 554.40                         # the garden at the back (downhill)
MUN_Z0 = 553.20
MUN_EAVE = 563.80
MUN_AV = (4.0, 11.0, 0.32)              # the avant-corps: from u, to u, proud
MUN_YELLOW = (240, 224, 172)


def municipio(m, d, A):
    F = MUN_F
    b = Bld(F, MUN_L, MUN_D, m, d, A)
    L, D = b.L, b.D
    PY, PW = P(MUN_YELLOW), P(WHITE_TRIM)
    # the walls: plaster over a granite plinth (on the road side 0.4 m high, on the garden side the lower floor's)
    for f in ("front", "east", "back", "west"):
        zp = MUN_ZF + 0.40 if f == "front" else MUN_ZB + 0.55
        a, bb, out = b.faces[f]
        m.wall("bld_plaster", np.array(a), np.array(bb), zp, MUN_EAVE, out, PY, 5.0)
        m.wall("mp_cb_granite", np.array(a), np.array(bb), MUN_Z0, zp, out, G, 1.5)
        b.band(f, zp - 0.06, zp + 0.06, 0.05, G, "mp_cb_granite", tile=1.5)
    # the cornice in three steps under the eaves, a frieze band, the corner pilasters, the floor band at the back
    for f in b.faces:
        for z0, z1, dv in ((MUN_EAVE - 0.90, MUN_EAVE - 0.80, 0.04), (MUN_EAVE - 0.30, MUN_EAVE - 0.12, 0.08),
                           (MUN_EAVE - 0.12, MUN_EAVE, 0.18)):
            b.band(f, z0, z1, dv, PW)
    b.corner_pilasters(0.55, MUN_ZB + 0.6, MUN_EAVE - 0.9, 0.04, PW)
    for f in ("back", "east", "west"):
        b.band(f, MUN_ZF - 0.12, MUN_ZF + 0.06, 0.04, PW)
    # the avant-corps: proud of the front, its own pilasters, a pediment with the lunette, CASA COMUNALE on its frieze
    u0, u1, pr = MUN_AV
    m.box("bld_plaster", u0, u1, 0.0, pr, MUN_ZF + 0.40, MUN_EAVE, PY, tile=5.0, skip=("-v", "-z", "+z"))
    m.box("mp_cb_granite", u0, u1, 0.0, pr + 0.02, MUN_Z0 + 5.0, MUN_ZF + 0.40, G, tile=1.5, skip=("-v",))
    for uu in (u0 + 0.27, u1 - 0.27):
        m.box("bld_plaster", uu - 0.3, uu + 0.3, pr, pr + 0.05, MUN_ZF + 0.46, MUN_EAVE - 0.9, PW, tile=5.0, skip=("-v",))
    for z0, z1, dv in ((MUN_EAVE - 0.90, MUN_EAVE - 0.80, 0.04), (MUN_EAVE - 0.30, MUN_EAVE - 0.12, 0.08),
                       (MUN_EAVE - 0.12, MUN_EAVE, 0.18)):
        m.box("bld_plaster", u0 - dv, u1 + dv, 0.0, pr + dv, z0, z1, PW, tile=5.0, skip=("-v",))
    d.sign("mp_cb_atlas", (u0 + u1) / 2, pr, MUN_EAVE - 0.72, 3.9, 0.36, (0, 1), A, "casa_comunale", off=0.012)
    # the pediment: a triangle of plaster framed by white mouldings, its roof back into the main roof
    pp = math.radians(24.0)
    half = (u1 - u0) / 2 + 0.25
    zt0 = MUN_EAVE + 0.02
    zt1 = zt0 + half * math.tan(pp)
    uc = (u0 + u1) / 2
    m.ftri("bld_plaster", (uc - half + 0.25, pr, zt0), (uc + half - 0.25, pr, zt0), (uc, pr, zt1 - 0.25), (0, 1, 0), PY, 5.0)
    for s in (-1, 1):                                    # the raking cornices
        p0 = (uc + s * (half + 0.05), pr + 0.20)
        b.roof_plane("bld_plaster", [(p0[0], pr + 0.20, zt0 - 0.05), (p0[0], pr + 0.20, zt0 + 0.12),
                                     (uc, pr + 0.20, zt1 + 0.07), (uc, pr + 0.20, zt1 - 0.10)], PW, tile=5.0)
    m.box("bld_plaster", uc - half, uc + half, 0.0, pr + 0.2, zt0 - 0.1, zt0 + 0.02, PW, tile=5.0, skip=("-v",))
    m.sign("mp_cb_atlas", uc, pr + 0.01, zt0 + 0.12, 1.2, 0.6, (0, 1), A, "lunette")
    back = -2.6
    for s in (-1, 1):
        b.roof_plane("bld_roof_coppi", [(uc + s * (half + 0.35), pr + 0.45, zt0 - 0.03), (uc, pr + 0.45, zt1 + 0.12),
                                        (uc, back, zt1 + 0.12), (uc + s * (half + 0.35), back, zt0 - 0.03)], (255, 255, 255))
    # the roof: coppi, hip; solar panels on the downhill side (the 2024 orthophoto)
    pitch = math.radians(30.0)
    over = 0.55
    zr = b.hip_roof(MUN_EAVE + 0.06, pitch, over, soffit=PW)
    zplane = lambda v: MUN_EAVE + 0.06 + (v + D + over) * math.tan(pitch)
    for row in range(2):
        v0 = -D - over + 0.5 + row * 1.72
        for k in range(7):
            ua = 1.2 + k * 1.82
            za, zb = zplane(v0) + 0.10, zplane(v0 + 1.68) + 0.10
            Pp = [(ua, v0, za), (ua + 1.0 * 1.78, v0, za), (ua + 1.78, v0 + 1.68, zb), (ua, v0 + 1.68, zb)]
            Wp = [F.W(*q) for q in Pp]
            n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
            n /= np.linalg.norm(n)
            uvc = A.uv("pv")
            m.quad("mp_cb_atlas", Wp, n, [uvc[1], uvc[2], uvc[3], uvc[0]], (255, 255, 255))
    # the openings: the front (road side), one storey with high windows; the garden side two storeys
    zf = MUN_ZF + 0.95
    for s in (1.9, 5.5, 9.5, 13.1):
        base = pr if u0 < s < u1 else 0.0
        b.window("front", s, zf, 1.95, w=1.05, shutters=tint(SHUTTER_BROWN, 210), grille=True, surround=G,
                 base_v=base)
    for s in (1.9, 4.7, 7.5, 10.3, 13.1):
        b.window("back", s, MUN_ZB + 0.95, 1.45, w=0.95, grille=True)
        b.window("back", s, zf, 1.95, w=1.05, shutters=tint(SHUTTER_BROWN, 210))
    for f in ("east", "west"):
        for s in (2.0, 4.9):
            b.window(f, s, zf, 1.95, w=1.05, shutters=tint(SHUTTER_BROWN, 210))
        b.window(f, 4.9 if f == "east" else 2.0, MUN_ZB + 0.95, 1.45, w=0.95, grille=True)
    # the door: an arch with a fan light in a granite frame, two steps, two globe lamps, the plate
    w, h = 1.5, 3.05
    m.sign("mp_cb_atlas", uc, pr + 0.02, MUN_ZF + 0.30, w, h, (0, 1), A, "door_mun")
    c, t, o = np.array([uc, pr]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    for s0, s1 in ((-w / 2 - 0.28, -w / 2), (w / 2, w / 2 + 0.28)):
        b.block(c, t, o, s0, s1, 0.0, 0.08, MUN_ZF + 0.30, MUN_ZF + 0.30 + h - w / 2, G)
    rr = w / 2
    zc = MUN_ZF + 0.30 + h - rr
    for k in range(9):                                  # the arch in nine voussoirs
        a0, a1 = math.pi * k / 9, math.pi * (k + 1) / 9
        pts = [(uc + rr * math.cos(a0), zc + rr * math.sin(a0)), (uc + (rr + 0.28) * math.cos(a0), zc + (rr + 0.28) * math.sin(a0)),
               (uc + (rr + 0.28) * math.cos(a1), zc + (rr + 0.28) * math.sin(a1)), (uc + rr * math.cos(a1), zc + rr * math.sin(a1))]
        vf = pr + 0.08
        m.face("mp_cb_granite", (pts[0][0], vf, pts[0][1]), (pts[3][0], vf, pts[3][1]), (pts[2][0], vf, pts[2][1]),
               (pts[1][0], vf, pts[1][1]), (0, 1, 0), G, tile=1.5)
        m.face("mp_cb_granite", (pts[1][0], pr, pts[1][1]), (pts[1][0], vf, pts[1][1]), (pts[2][0], vf, pts[2][1]),
               (pts[2][0], pr, pts[2][1]), (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)), G, tile=1.5)
    for k, (z, dv, wd) in enumerate(((MUN_ZF - 0.02, pr + 1.20, 3.0), (MUN_ZF + 0.14, pr + 0.70, 2.4))):
        m.box("mp_cb_granite", uc - wd / 2, uc + wd / 2, 0.0, dv, z - 0.25, z + 0.16, G, tile=1.5)
    for du in (-1.25, 1.25):
        lu = uc + du
        d.tube("mp_cb_white", [F.W(lu, pr, MUN_ZF + 2.35), F.W(lu, pr + 0.22, MUN_ZF + 2.35)], 0.015, IRON, k=5)
        d.blob("mp_cb_glass", F.W(lu, pr + 0.24, MUN_ZF + 2.42), (0.13, 0.13, 0.15), (250, 248, 238),
               np.random.default_rng(3), k=6)
    d.sign("mp_cb_atlas", uc + 1.25, pr, MUN_ZF + 1.45, 0.36, 0.24, (0, 1), A, "plate_curio", off=0.02)
    # the iron fence with a gate on granite pillars, along the road side
    vf = 2.9
    zw = MUN_ZF - 0.25
    for ua, ub in ((-0.6, uc - 1.25), (uc + 1.25, L + 0.6)):
        m.box("mp_cb_granite", ua, ub, vf - 0.18, vf + 0.18, zw - 0.3, MUN_ZF + 0.40, G, tile=1.5)
        nbar = int((ub - ua) / 0.14)
        for k in range(nbar + 1):
            uu = ua + (ub - ua) * k / max(nbar, 1)
            d.tube("mp_cb_white", [F.W(uu, vf, MUN_ZF + 0.40), F.W(uu, vf, MUN_ZF + 1.45)], 0.011, IRON, k=4)
            d.blob("mp_cb_white", F.W(uu, vf, MUN_ZF + 1.48), (0.025, 0.025, 0.05), IRON, np.random.default_rng(k), k=4)
        for zz in (MUN_ZF + 0.55, MUN_ZF + 1.30):
            m.tube("mp_cb_white", [F.W(ua, vf, zz), F.W(ub, vf, zz)], 0.016, IRON, k=5)
    for uu in (uc - 1.25, uc + 1.25, -0.6, L + 0.6):
        m.box("mp_cb_granite", uu - 0.24, uu + 0.24, vf - 0.24, vf + 0.24, zw - 0.3, MUN_ZF + 1.75, G, tile=1.5)
        m.box("mp_cb_granite", uu - 0.30, uu + 0.30, vf - 0.30, vf + 0.30, MUN_ZF + 1.75, MUN_ZF + 1.88, G, tile=1.5)
    for s, ang in ((-1, 70.0), (1, 70.0)):               # the gate's leaves stand open, turned in
        hinge = np.array([uc + s * 1.0, vf])
        a = math.radians(-90 + s * (90 - ang)) if s < 0 else math.radians(-90 - (90 - ang))
        dirv = np.array([-s * math.cos(math.radians(ang)), -math.sin(math.radians(ang))])
        tip = hinge + dirv * 1.0
        for k in range(8):
            q = hinge + dirv * (k + 0.5) / 8
            d.tube("mp_cb_white", [F.W(*q, MUN_ZF + 0.05), F.W(*q, MUN_ZF + 1.55)], 0.011, IRON, k=4)
        for zz in (MUN_ZF + 0.08, MUN_ZF + 0.8, MUN_ZF + 1.55):
            d.tube("mp_cb_white", [F.W(*hinge, zz), F.W(*tip, zz)], 0.016, IRON, k=5)
    # the banners of Switzerland and Ticino on a pole at the east corner of the front
    pp2 = np.array([L + 0.25, 1.6])
    m.tube("mp_cb_white", [F.W(*pp2, MUN_ZF), F.W(*pp2, MUN_ZF + 6.4)], 0.05, (220, 220, 216), k=8)
    banner(d, F, F.W, A, pp2, MUN_ZF + 6.2, "banner_ch", along=(0, 1))
    banner(d, F, F.W, A, pp2, MUN_ZF + 6.2, "banner_ti", along=(0, -1))
    # the siren mast on the roof (a lattice of steel tubes, six horns on top)
    sc = np.array([11.6, -4.7])
    zbase = zplane(sc[1]) - 0.1
    ztop = zr + 3.2
    for du, dv2 in ((-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)):
        m.tube("mp_cb_white", [F.W(sc[0] + du, sc[1] + dv2, zbase), F.W(sc[0] + du * 0.6, sc[1] + dv2 * 0.6, ztop)],
               0.03, (196, 198, 200), k=5)
    for k in range(6):
        za, zb2 = zbase + k * (ztop - zbase) / 6, zbase + (k + 1) * (ztop - zbase) / 6
        f0, f1 = 1 - 0.4 * (za - zbase) / (ztop - zbase), 1 - 0.4 * (zb2 - zbase) / (ztop - zbase)
        d.tube("mp_cb_white", [F.W(sc[0] - 0.25 * f0, sc[1] - 0.25 * f0, za), F.W(sc[0] + 0.25 * f1, sc[1] - 0.25 * f1, zb2)],
               0.015, (196, 198, 200), k=4)
        d.tube("mp_cb_white", [F.W(sc[0] + 0.25 * f0, sc[1] + 0.25 * f0, za), F.W(sc[0] - 0.25 * f1, sc[1] + 0.25 * f1, zb2)],
               0.015, (196, 198, 200), k=4)
    for k in range(6):
        a = 2 * math.pi * k / 6
        e = np.array([math.cos(a), math.sin(a)])
        for j in range(2):
            z = ztop - 0.2 - j * 0.5
            p0, p1 = sc + e * 0.18, sc + e * 0.62
            m.tube("mp_cb_white", [F.W(*p0, z), F.W(*p1, z)], 0.11, (206, 208, 210), k=8)
            m.tube("mp_cb_white", [F.W(*p1, z), F.W(*(p1 + e * 0.03), z)], 0.17, (186, 188, 190), k=8)
    m.tube("mp_cb_white", [F.W(*sc, ztop - 1.2), F.W(*sc, ztop + 0.1)], 0.12, (196, 198, 200), k=8)
    return zr


def mun_cut(c):
    u, v = MUN_F.uv(c)
    z = c[..., 2]
    return (u > -1.2) & (u < MUN_L + 1.2) & (v > -MUN_D - 1.2) & (v < 1.4) & (z > MUN_Z0 - 1.5) & (z < 572.0)


# ------------------------------------------------------------------ 2. the Osteria Righini (OSTERIA RIGHONI)
OST_F = Frame((-477.0, 1152.0), (-1.0, 0.0))     # O: the front's east corner; u runs west, the front faces south
OST_L, OST_D = 19.6, 7.8
OST_ZF = (566.30, 565.80)               # the lane along the front at u = 0 and u = L
OST_Z0 = 565.20
OST_EAVE = 574.30
OST_FLOORS = (566.05, 568.90, 571.60)
OST_PEACH = (234, 198, 160)


def osteria(m, d, A):
    F = OST_F
    b = Bld(F, OST_L, OST_D, m, d, A)
    L, D = b.L, b.D
    PC, PW = P(OST_PEACH), P((236, 228, 210))
    rng = np.random.default_rng(1898)
    zf = lambda u: OST_ZF[0] + (OST_ZF[1] - OST_ZF[0]) * u / L
    for f in ("front", "east", "back", "west"):
        a, bb, out = b.faces[f]
        m.wall("bld_plaster", np.array(a), np.array(bb), OST_Z0 + 1.4 if f != "front" else OST_Z0 + 0.9, OST_EAVE,
               out, PC, 5.0)
        m.wall("bld_stone", np.array(a), np.array(bb), OST_Z0, OST_Z0 + 1.4 if f != "front" else OST_Z0 + 0.9, out,
               (255, 255, 255), 2.0)
    # the lower metre of the walls in rough stone, a plaster band over it; a thin band at every floor
    for f in b.faces:
        b.band(f, OST_FLOORS[1] - 0.10, OST_FLOORS[1] + 0.02, 0.03, PW)
        b.band(f, OST_FLOORS[2] - 0.10, OST_FLOORS[2] + 0.02, 0.03, PW)
    # the roof: low gable, the old tiles darkened (the orthophoto's grey-brown), wooden rafters under the eaves
    pitch = math.radians(20.0)
    over = 0.75
    zr = b.gable_roof(OST_EAVE + 0.05, pitch, over, ends=0.45, col=(176, 166, 156), edge=WOOD_DARK,
                      soffit=tint(WOOD_DARK, 255), gable_col=PC, wall_top=OST_EAVE)
    for vv, sgn in ((0.0, 1), (-D, -1)):
        for k in range(int(L / 0.6) + 1):
            uu = 0.2 + k * 0.6
            if uu > L - 0.1:
                break
            m.box("mp_cb_white", uu - 0.05, uu + 0.05, min(vv, vv + sgn * (over - 0.05)), max(vv, vv + sgn * (over - 0.05)),
                  OST_EAVE - 0.18, OST_EAVE - 0.06, tint(WOOD_DARK, 255), skip=("-z",) if False else ())
    # the front (the lane): five axes; the portal in the middle; the sign band over the ground floor
    axes = (2.0, 5.8, 9.8, 13.8, 17.6)
    sh = tint((110, 44, 34), 210)
    for i, s in enumerate(axes):
        if i != 2:
            b.window("front", s, zf(s) + 0.95, 1.35, w=0.9, grille=True, cell="window_wood", surround=G)
        b.window("front", s, OST_FLOORS[1] + 0.75, 1.55, w=0.95, shutters=sh, surround=PW, smat="bld_plaster",
                 boxes=True, rng=rng)
        b.window("front", s, OST_FLOORS[2] + 0.70, 1.35, w=0.9, shutters=sh, surround=PW, smat="bld_plaster")
    d.sign("mp_cb_atlas", 9.8, 0.0, OST_FLOORS[1] - 0.68, 7.2, 0.9, (0, 1), A, "osteria_band", off=0.02)
    # the portal: a granite arch round a glazed wooden door, a step
    uc = axes[2]
    w = 1.35
    z0 = zf(uc) + 0.10
    m.sign("mp_cb_atlas", uc, 0.03, z0, w, 2.30, (0, 1), A, "door_osteria")
    c, t, o = np.array([uc, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    for s0, s1 in ((-w / 2 - 0.3, -w / 2), (w / 2, w / 2 + 0.3)):
        b.block(c, t, o, s0, s1, 0.0, 0.07, OST_Z0 + 0.8, z0 + 2.30, G)
    rr = w / 2
    zc = z0 + 2.30
    for k in range(7):
        a0, a1 = math.pi * k / 7, math.pi * (k + 1) / 7
        pts = [(uc + rr * math.cos(a0), zc + 0.5 * rr * math.sin(a0)), (uc + (rr + 0.3) * math.cos(a0), zc + (0.5 * rr + 0.3) * math.sin(a0)),
               (uc + (rr + 0.3) * math.cos(a1), zc + (0.5 * rr + 0.3) * math.sin(a1)), (uc + rr * math.cos(a1), zc + 0.5 * rr * math.sin(a1))]
        m.face("mp_cb_granite", (pts[0][0], 0.07, pts[0][1]), (pts[3][0], 0.07, pts[3][1]), (pts[2][0], 0.07, pts[2][1]),
               (pts[1][0], 0.07, pts[1][1]), (0, 1, 0), G, tile=1.5)
        m.face("mp_cb_granite", (pts[0][0], 0.0, pts[0][1]), (pts[0][0], 0.07, pts[0][1]), (pts[3][0], 0.07, pts[3][1]),
               (pts[3][0], 0.0, pts[3][1]), (0, 0, -1), G, tile=1.5)
    m.ftri("mp_cb_atlas", (uc - rr, 0.03, zc), (uc + rr, 0.03, zc), (uc, 0.03, zc + 0.5 * rr), (0, 1, 0), (60, 44, 30))
    m.box("mp_cb_granite", uc - 1.0, uc + 1.0, 0.0, 0.45, OST_Z0 + 0.4, z0, G, tile=1.5)
    # the hanging sign on a wrought iron bracket, two lanterns, the menu case, a bench
    hu = uc + 2.15
    zh = OST_FLOORS[1] + 0.35
    d.tube("mp_cb_white", [F.W(hu, 0.0, zh), F.W(hu, 1.05, zh)], 0.02, IRON, k=5)
    d.tube("mp_cb_white", [F.W(hu, 0.0, zh - 0.5), F.W(hu, 0.75, zh)], 0.012, IRON, k=4)
    for k in range(4):
        a0, a1 = math.pi * k / 4, math.pi * (k + 1) / 4
        d.tube("mp_cb_white", [F.W(hu, 0.3 + 0.18 * math.cos(a0), zh + 0.18 * math.sin(a0)),
                               F.W(hu, 0.3 + 0.18 * math.cos(a1), zh + 0.18 * math.sin(a1))], 0.01, IRON, k=4)
    for side in (1, -1):
        Pq = [(hu + 0.004 * side, 0.30, zh - 0.62), (hu + 0.004 * side, 1.00, zh - 0.62), (hu + 0.004 * side, 1.00, zh - 0.04),
              (hu + 0.004 * side, 0.30, zh - 0.04)]
        uvs = A.uv("lupo")
        if side < 0:
            Pq = [Pq[1], Pq[0], Pq[3], Pq[2]]
        d.face("mp_cb_cloth", *Pq, (side, 0, 0), (255, 255, 255), uvs=uvs)
    for k in range(2):
        d.tube("mp_cb_white", [F.W(hu, 0.38 + 0.55 * k, zh), F.W(hu, 0.38 + 0.55 * k, zh - 0.04)], 0.006, IRON, k=3)
    for du in (-1.25, 1.25):
        lu = uc + du
        zl = z0 + 2.65
        d.tube("mp_cb_white", [F.W(lu, 0.0, zl), F.W(lu, 0.3, zl)], 0.012, IRON, k=4)
        d.box("mp_cb_glass", lu - 0.09, lu + 0.09, 0.21, 0.39, zl - 0.34, zl - 0.05, (255, 226, 170))
        d.box("mp_cb_white", lu - 0.11, lu + 0.11, 0.19, 0.41, zl - 0.05, zl + 0.02, IRON)
    m.box("mp_cb_white", uc - 2.0, uc - 1.45, 0.0, 0.08, zf(uc) + 1.15, zf(uc) + 2.0, (60, 44, 30))
    d.sign("mp_cb_atlas", uc - 1.725, 0.0, zf(uc) + 1.18, 0.5, 0.78, (0, 1), A, "menu", off=0.082)
    for bu in (uc + 3.0, uc + 4.4):
        m.box("mp_cb_white", bu - 0.04, bu + 0.04, 0.1, 0.48, zf(bu) - 0.05, zf(bu) + 0.42, IRON)
    m.box("mp_cb_white", uc + 2.9, uc + 4.5, 0.08, 0.5, zf(uc + 3.7) + 0.42, zf(uc + 3.7) + 0.47, WOOD_DARK)
    # the back (the upper lane): windows on the two upper floors, a door at the lane's height
    for s in axes:
        b.window("back", s, OST_FLOORS[1] + 0.75, 1.45, w=0.9, shutters=sh, surround=PW, smat="bld_plaster")
        b.window("back", s, OST_FLOORS[2] + 0.70, 1.35, w=0.9, shutters=sh, surround=PW, smat="bld_plaster")
    zb = 567.4
    m.sign("mp_cb_atlas", L - 5.8, -D - 0.03, zb, 1.1, 2.15, (0, -1), A, "door_wood")
    b.block(np.array([L - 5.8, -D]), np.array([-1.0, 0.0]), np.array([0.0, -1.0]), -0.72, 0.72, 0.0, 0.07, zb + 2.15,
            zb + 2.3, G)
    # the west end: two axes on every floor; the east end leans on the next house
    for s in (2.4, 5.4):
        b.window("west", s, OST_FLOORS[1] + 0.75, 1.45, w=0.9, shutters=sh, surround=PW, smat="bld_plaster")
        b.window("west", s, OST_FLOORS[2] + 0.70, 1.35, w=0.9, shutters=sh, surround=PW, smat="bld_plaster")
    b.window("west", 3.9, zf(L) + 0.95, 1.25, w=0.8, grille=True, cell="window_wood")
    # the downpipes at the front corners
    for uu in (0.25, L - 0.25):
        m.tube("mp_cb_white", [F.W(uu, 0.08, zf(uu)), F.W(uu, 0.08, OST_EAVE - 0.9), F.W(uu, over - 0.08, OST_EAVE - 0.4),
                               F.W(uu, over - 0.08, OST_EAVE - 0.1)], 0.05, (110, 104, 98), k=6)
    return zr


def ost_cut(c):
    u, v = OST_F.uv(c)
    z = c[..., 2]
    return (u > -0.35) & (u < OST_L + 1.0) & (v > -OST_D - 1.0) & (v < 1.0) & (z > OST_Z0 - 1.5) & (z < 578.4)


# ------------------------------------------------------------------ 3. the fuel station of the Garage Bivio (GARAGE BIVO)
FUEL_F = Frame((-831.72, 1381.96), (0.65212501, -0.75811145))   # O: the SE end of the garage's NE wall; v out of it
FUEL_ZG = 574.45                        # the forecourt (yard faces 574.4-574.5)
FUEL_CAN = (-6.2, 0.25, 4.1)            # the canopy: from u, to u, out to v
FUEL_EAVE = 578.10


def fuel(m, d, A):
    F = FUEL_F
    m.set(F)
    d.set(F)
    zg = FUEL_ZG
    BEIGE = P((232, 214, 182))
    u0, u1, vo = FUEL_CAN
    t = 0.40
    # the two arches: a wall from the garage out to a pillar at the front, its underside a quarter ellipse
    for ua in (u0, u1 - t):
        ub = ua + t
        top = lambda v: FUEL_EAVE - 0.05
        prof = []
        K = 10
        for k in range(K + 1):
            f = k / K
            vv = f * (vo - 0.45)
            zz = zg + 2.7 + (FUEL_EAVE - 0.45 - zg - 2.7) * math.sqrt(max(0.0, 1 - f * f))
            prof.append((vv, zz))
        for (va, za), (vb, zb) in zip(prof[:-1], prof[1:]):
            for uu, s in ((ua, -1), (ub, 1)):
                m.face("bld_plaster", (uu, va, za), (uu, vb, zb), (uu, vb, top(vb)), (uu, va, top(va)), (s, 0, 0), BEIGE, 5.0)
            n2 = np.array([0.0, zb - za, -(vb - va)])
            n2 = n2 / np.linalg.norm(n2)
            m.face("bld_plaster", (ua, va, za), (ub, va, za), (ub, vb, zb), (ua, vb, zb), (0, n2[1], n2[2]), BEIGE, 5.0)
        # the pillar at the front, down to the ground, and the end faces
        vp0, vp1 = vo - 0.45, vo
        m.box("bld_plaster", ua, ub, vp0, vp1, zg, FUEL_EAVE - 0.05, BEIGE, tile=5.0, skip=("-z",))
        m.box("mp_cb_granite", ua - 0.04, ub + 0.04, vp0 - 0.04, vp1 + 0.04, zg, zg + 0.35, G, tile=1.5, skip=("-z",))
    # the canopy's roof: a gable, its ridge out towards the road, the gable over the front beam
    pitch = math.radians(28.0)
    e0, e1 = u0 - 0.45, u1 + 0.45
    uc = (e0 + e1) / 2
    zr = FUEL_EAVE + (uc - e0) * math.tan(pitch)
    tiles = (120, 110, 104)
    for a, b2 in ((e0, uc), (e1, uc)):
        Pp = [(a, vo + 0.55, FUEL_EAVE), (a, -0.3, FUEL_EAVE), (b2, -0.3, zr), (b2, vo + 0.55, zr)]
        Wp = [F.W(*q) for q in Pp]
        n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
        if n[2] < 0:
            n = -n
        n /= np.linalg.norm(n)
        uvs = [(q[1] / 4, abs(q[0] - uc) / 4 / math.cos(pitch)) for q in Pp]
        m.tri("bld_roof_tegole", [Wp[0], Wp[1], Wp[2]], n, uvs[:3], tiles)
        m.tri("bld_roof_tegole", [Wp[0], Wp[2], Wp[3]], n, [uvs[0], uvs[2], uvs[3]], tiles)
        # the underside (wooden boards) and the edge
        m.tri("mp_cb_white", [Wp[0] - [0, 0, 0.14], Wp[2] - [0, 0, 0.14], Wp[1] - [0, 0, 0.14]], -n, uvs[:3], (150, 110, 76))
        m.tri("mp_cb_white", [Wp[0] - [0, 0, 0.14], Wp[3] - [0, 0, 0.14], Wp[2] - [0, 0, 0.14]], -n, uvs[:3], (150, 110, 76))
        m.face("mp_cb_white", (a, vo + 0.55, FUEL_EAVE - 0.16), (a, -0.3, FUEL_EAVE - 0.16), (a, -0.3, FUEL_EAVE + 0.02),
               (a, vo + 0.55, FUEL_EAVE + 0.02), (-1 if a < uc else 1, 0, 0), WOOD_DARK)
    # the gable over the front: a plaster triangle on a beam
    m.box("bld_plaster", u0, u1, vo - 0.3, vo, FUEL_EAVE - 0.55, FUEL_EAVE, BEIGE, tile=5.0)
    m.ftri("bld_plaster", (u0, vo, FUEL_EAVE), (u1, vo, FUEL_EAVE), (uc, vo, zr - 0.15), (0, 1, 0), BEIGE, 5.0)
    m.ftri("bld_plaster", (u1, vo - 0.3, FUEL_EAVE), (u0, vo - 0.3, FUEL_EAVE), (uc, vo - 0.3, zr - 0.15), (0, -1, 0), BEIGE, 5.0)
    for s in (-1, 1):
        p0 = (e0 if s < 0 else e1)
        m.face("mp_cb_white", (p0, vo + 0.55, FUEL_EAVE - 0.05), (uc, vo + 0.55, zr - 0.05), (uc, vo + 0.55, zr + 0.12),
               (p0, vo + 0.55, FUEL_EAVE + 0.12), (0, 1, 0), WOOD_DARK)
    # lights under the canopy
    for uu in (u0 + 1.6, u1 - 1.6):
        d.box("mp_cb_glass", uu - 0.5, uu + 0.5, 1.6, 1.75, FUEL_EAVE - 0.22, FUEL_EAVE - 0.16, (255, 250, 236))
    # the island and the dispenser (its faces towards the two sides where the cars stand)
    ui0, ui1 = -4.4, -1.6
    m.box("mp_cb_concrete", ui0, ui1, 1.15, 2.35, zg - 0.1, zg + 0.17, CONC, tile=2.0)
    m.box("mp_cb_white", ui0 - 0.02, ui1 + 0.02, 1.13, 2.37, zg + 0.13, zg + 0.19, (230, 190, 30))
    dc = (ui0 + ui1) / 2
    zd = zg + 0.17
    m.box("mp_cb_white", dc - 0.55, dc + 0.55, 1.45, 2.05, zd, zd + 1.9, (236, 238, 240), skip=("-u", "+u"))
    for s, out in ((-1, (-1, 0)), (1, (1, 0))):
        m.sign("mp_cb_atlas", dc + s * 0.55, 1.75, zd, 0.6, 1.9, out, A, "dispenser", off=0.0)
    for s in (-1, 1):
        m.box("mp_cb_white", dc + s * 0.40 - 0.05, dc + s * 0.40 + 0.05, 1.50, 2.00, zd + 2.25, zd + 2.32, (24, 96, 168))
        d.tube("mp_cb_white", [F.W(dc + s * 0.6, 1.62, zd + 1.25), F.W(dc + s * 0.9, 1.5, zd + 0.6),
                               F.W(dc + s * 0.8, 1.4, zd + 0.25)], 0.02, (30, 30, 30), k=5)
    m.box("mp_cb_white", dc - 0.6, dc + 0.6, 1.4, 2.1, zd + 1.9, zd + 2.25, (24, 96, 168))
    for bu in (ui0 + 0.15, ui1 - 0.15):                   # bollards at the island's ends
        m.tube("mp_cb_white", [F.W(bu, 1.75, zg), F.W(bu, 1.75, zg + 0.9)], 0.08, (230, 190, 30), k=8)
    # the shop front on the NE wall: glass, a door, a lean-to roof with a striped valance
    s0, s1 = -14.2, -6.9
    zs0, zs1 = zg + 0.35, zg + 2.85
    m.box("mp_cb_granite", s0, s1, 0.0, 0.12, zg, zs0, G, tile=1.5, skip=("-v",))
    xs = np.linspace(s0, s1, 4)
    for k, (a, b2) in enumerate(zip(xs[:-1], xs[1:])):
        cell = "shop_door" if k == 2 else "shop_window"
        if k == 2:
            m.sign("mp_cb_atlas", (a + b2) / 2, 0.05, zg + 0.02, b2 - a - 0.1, zs1 - zg, (0, 1), A, cell)
        else:
            m.sign("mp_cb_atlas", (a + b2) / 2, 0.05, zs0, b2 - a - 0.1, zs1 - zs0, (0, 1), A, cell)
    for uu in xs:
        m.box("mp_cb_white", uu - 0.05, uu + 0.05, 0.0, 0.1, zg, zs1 + 0.1, (196, 198, 200))
    m.box("mp_cb_white", s0, s1, 0.0, 0.1, zs1, zs1 + 0.12, (196, 198, 200))
    lt0, lt1 = zs1 + 1.05, zs1 + 0.35
    Pp = [(s0 - 0.2, 1.7, lt1), (s1 + 0.2, 1.7, lt1), (s1 + 0.2, 0.0, lt0), (s0 - 0.2, 0.0, lt0)]
    Wp = [F.W(*q) for q in Pp]
    n = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
    n /= np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    uvs = [(q[0] / 4, q[1] / 4) for q in Pp]
    m.tri("bld_roof_tegole", [Wp[0], Wp[1], Wp[2]], n, uvs[:3], tiles)
    m.tri("bld_roof_tegole", [Wp[0], Wp[2], Wp[3]], n, [uvs[0], uvs[2], uvs[3]], tiles)
    m.tri("mp_cb_white", [Wp[0] - [0, 0, 0.1], Wp[2] - [0, 0, 0.1], Wp[1] - [0, 0, 0.1]], -n, uvs[:3], (150, 110, 76))
    m.tri("mp_cb_white", [Wp[0] - [0, 0, 0.1], Wp[3] - [0, 0, 0.1], Wp[2] - [0, 0, 0.1]], -n, uvs[:3], (150, 110, 76))
    d.sign("mp_cb_cloth", (s0 + s1) / 2, 1.72, lt1 - 0.34, s1 - s0 + 0.4, 0.34, (0, 1), A, "valance")
    # the poles: the price board under the Self 24h head at the canopy's corner; CHIOSCO and the beer sign further on
    p1 = np.array([1.5, 4.7])
    m.tube("mp_cb_white", [F.W(*p1, zg), F.W(*p1, zg + 6.2)], 0.08, (60, 62, 66), k=8)
    for out in ((0, 1), (0, -1)):
        m.box("mp_cb_white", p1[0] - 0.55, p1[0] + 0.55, p1[1] - 0.09, p1[1] + 0.09, zg + 4.4, zg + 6.1, (240, 240, 240))
        m.sign("mp_cb_atlas", p1[0], p1[1], zg + 4.42, 1.06, 1.64, out, A, "self24", off=0.092)
        m.box("mp_cb_white", p1[0] - 0.62, p1[0] + 0.62, p1[1] - 0.10, p1[1] + 0.10, zg + 2.4, zg + 3.55, (30, 32, 34))
        m.sign("mp_cb_atlas", p1[0], p1[1], zg + 2.42, 1.2, 1.12, out, A, "prices", off=0.102)
    p2 = np.array([-8.6, 4.8])
    m.tube("mp_cb_white", [F.W(*p2, zg), F.W(*p2, zg + 4.9)], 0.06, (60, 62, 66), k=8)
    for out in ((0, 1), (0, -1)):
        m.box("mp_cb_white", p2[0] + 0.08, p2[0] + 1.18, p2[1] - 0.05, p2[1] + 0.05, zg + 3.85, zg + 4.85, (246, 244, 238))
        m.sign("mp_cb_atlas", p2[0] + 0.63, p2[1], zg + 3.87, 1.06, 0.96, out, A, "chiosco", off=0.052)
        m.sign("mp_cb_cutout", p2[0] - 0.42, p2[1], zg + 3.3, 0.78, 0.78, out, A, "beer", off=0.03)
    m.box("mp_cb_white", p2[0] - 0.84, p2[0] - 0.02, p2[1] - 0.025, p2[1] + 0.025, zg + 3.3, zg + 4.08, (240, 196, 30))
    # the garage pylon south of the building, by the hedge
    p3 = np.array([3.6, -3.4])
    for s in (-0.72, 0.72):
        m.box("mp_cb_white", p3[0] + s - 0.05, p3[0] + s + 0.05, p3[1] - 0.1, p3[1] + 0.1, zg - 1.7, zg + 4.6, (200, 204, 210))
    m.box("mp_cb_white", p3[0] - 0.68, p3[0] + 0.68, p3[1] - 0.08, p3[1] + 0.08, zg + 0.9, zg + 4.55, (226, 230, 234))
    T2 = F.T
    for out in ((1, 0), (-1, 0)):
        pass
    for out in ((0.766, 0.643), (-0.766, -0.643)):
        pass
    # the pylon faces the road (north-east, +v) and the yard (-v)
    for out in ((0, 1), (0, -1)):
        m.sign("mp_cb_atlas", p3[0], p3[1], zg + 0.92, 1.34, 3.62, out, A, "garage", off=0.082)
    # a bench by the island
    for bu in (-8.6 + 1.3, -8.6 + 2.5):
        m.box("mp_cb_white", bu - 0.04, bu + 0.04, 3.4, 3.8, zg, zg + 0.44, IRON)
    m.box("mp_cb_white", -8.6 + 1.2, -8.6 + 2.6, 3.38, 3.82, zg + 0.44, zg + 0.49, (150, 104, 66))
    return zr


def fuel_cut(c):
    u, v = FUEL_F.uv(c)
    z = c[..., 2]
    return (u > -6.9) & (u < 1.3) & (v > 0.12) & (v < 5.0) & (z > FUEL_ZG - 1.0) & (z < 582.0)


# ------------------------------------------------------------------ 4. the Scuola media of Bedigliora
# blocks: frame (O, T), L, D, ground, roof top (from the level's flat roofs), kind
SC_LONG = (Frame((-1698.6, 1494.4), (0.0622, 0.9981)), 91.6, 23.1, 585.80, 593.0)        # front: west
SC_SQUARE = (Frame((-1700.9, 1565.4), (-0.5932, -0.8034)), 29.5, 21.4, 589.20, 593.0)    # front: south-east
SC_GYM = (Frame((-1688.6, 1598.3), (-0.6017, -0.7987)), 15.3, 27.1, 585.95, 597.3)       # front: south-east
SC_LINK = (Frame((-1697.8, 1586.0), (-0.6017, -0.7987)), 11.7, 27.2, 587.40, 593.0)      # the low block to the gym
SC_WALK = (Frame((-1693.0, 1566.9), (-0.7986, 0.6018)), 38.8, 3.1, 589.20, 591.6)        # the covered walkway
SC_SOUTH = (Frame((-1679.6, 1493.2), (-0.9976, 0.0694)), 14.5, 5.7, 585.75, 589.9)        # the annex at the south end


def _ribbons(b, face, z0, h, start, stop, step, mullion=(178, 180, 182), fin=None):
    """Ribbon windows on a face from s = start to stop in panes `step` wide; concrete fins between groups."""
    s = start
    while s + step <= stop + 1e-6:
        b.window(face, s + step / 2, z0, h, w=step - 0.06, surround=None, cell="ribbon", proud=0.02)
        s += step
    if fin:
        k = 0
        s = start
        while s <= stop + 1e-6:
            c, t, o = b.face_at(face, s)
            b.block(c, t, o, -0.12, 0.12, 0.0, fin, z0 - 0.35, z0 + h + 0.35, CONC, "mp_cb_concrete", tile=3.0)
            s += step * 2
            k += 1


def school(m, d, A):
    out = {}
    # the long classroom block: two storeys of ribbon windows between concrete bands, fins every two panes
    F, L, D, zg, zt = SC_LONG
    b = Bld(F, L, D, m, d, A)
    zroof = zt - 0.55
    b.walls(zg - 0.4, zroof, "mp_cb_concrete", CONC, 3.0)
    f1 = zg + (zroof - zg) / 2
    for face, lng in (("front", L), ("back", L)):
        for z0 in (zg + 0.95, f1 + 0.85):
            # on the west front the north part stands in the court at the upper floor (589.2): no lower row there
            stop = 55.2 if face == "front" and z0 < f1 else lng - 1.2
            _ribbons(b, face, z0, 2.05, 1.2, stop, 2.4, fin=0.18)
            b.band(face, z0 + 2.05, z0 + 2.15, 0.05, (200, 198, 192), "mp_cb_white")
    for face in ("east", "west"):                       # the ends: a stair window, high and narrow
        b.window(face, D / 2, zg + 0.4, zroof - zg - 1.0, w=1.6, surround=None, cell="ribbon", proud=0.02)
    b.flat_roof(zroof, parapet=0.55)
    # the entrance on the west side, near the north end: a glazed front under a concrete canopy
    ue = 76.0
    zc = 589.20                                         # the court in front of the entrance
    b.window("front", ue, zc + 0.02, 2.6, w=4.6, surround=None, cell="entrance", proud=0.03, sill=False)
    m.box("mp_cb_concrete", ue - 3.2, ue + 3.2, 0.0, 2.6, zc + 2.9, zc + 3.2, CONC, tile=3.0)
    for s in (-3.0, 3.0):
        m.tube("mp_cb_white", [F.W(ue + s, 2.4, zc), F.W(ue + s, 2.4, zc + 2.9)], 0.09, (180, 182, 184), k=8)
    d.sign("mp_cb_cutout", 66.0, 0.0, zroof - 0.15, 13.5, 1.05, (0, 1), A, "scuola", off=0.06)
    # skylight strips along the roof (the orthophoto)
    for sa, sb in ((14.0, 26.0), (36.0, 68.0)):
        vc = -D / 2 - 1.5
        for side in (-1, 1):
            Pq = [(sa, vc + side * 0.9, zroof + 0.35), (sb, vc + side * 0.9, zroof + 0.35), (sb, vc, zroof + 0.95),
                  (sa, vc, zroof + 0.95)]
            if side < 0:
                Pq = [Pq[1], Pq[0], Pq[3], Pq[2]]
            Wq = [F.W(*q) for q in Pq]
            n = np.cross(Wq[1] - Wq[0], Wq[2] - Wq[0])
            n /= np.linalg.norm(n)
            if n[2] < 0:
                n = -n
            uvc = A.uv("skylight")
            m.quad("mp_cb_atlas", Wq, n, uvc, (255, 255, 255))
        m.box("mp_cb_white", sa, sb, vc - 0.95, vc + 0.95, zroof, zroof + 0.35, (200, 202, 204), skip=("-z", "+z"))
        for s in (sa, sb):
            m.ftri("mp_cb_white", (s, vc - 0.9, zroof + 0.35), (s, vc + 0.9, zroof + 0.35), (s, vc, zroof + 0.95),
                   (1 if s == sb else -1, 0, 0), (200, 202, 204))
    # the flag at the entrance
    fp = np.array([ue + 6.0, 4.5])
    m.tube("mp_cb_white", [F.W(*fp, zc), F.W(*fp, zc + 8.0)], 0.06, (220, 220, 216), k=8)
    uvc = A.uv("flag_ch")
    for side in (1, -1):
        Pq = [F.W(fp[0] + 0.08, fp[1] + 0.004 * side, zc + 6.6), F.W(fp[0] + 1.5, fp[1] + 0.004 * side, zc + 6.6),
              F.W(fp[0] + 1.5, fp[1] + 0.004 * side, zc + 7.95), F.W(fp[0] + 0.08, fp[1] + 0.004 * side, zc + 7.95)]
        n = F.vec(0, side, 0)
        uvs = uvc if side > 0 else [uvc[1], uvc[0], uvc[3], uvc[2]]
        if side < 0:
            Pq = [Pq[1], Pq[0], Pq[3], Pq[2]]
        d.quad("mp_cb_cloth", Pq, n, uvs, (255, 255, 255))
    out["long"] = zroof
    # the one-storey block: tall windows to the court, solar panels on the roof
    F, L, D, zg, zt = SC_SQUARE
    b = Bld(F, L, D, m, d, A)
    zroof = zt - 0.5
    b.walls(zg - 0.6, zroof, "mp_cb_concrete", CONC, 3.0)
    for face, lng in (("front", L), ("back", L), ("east", D), ("west", D)):
        _ribbons(b, face, zg + 0.55, 2.2, 1.0, lng - 1.0, 2.5, fin=0.2)
    b.flat_roof(zroof, parapet=0.5)
    uvc = A.uv("pv")
    for r in range(3):
        for k in range(10):
            u0 = 4.0 + k * 1.15
            v0 = -4.0 - r * 2.2
            Pq = [(u0, v0 - 1.7, zroof + 0.25), (u0 + 1.05, v0 - 1.7, zroof + 0.25), (u0 + 1.05, v0, zroof + 0.75),
                  (u0, v0, zroof + 0.75)]
            Wq = [F.W(*q) for q in Pq]
            n = np.cross(Wq[1] - Wq[0], Wq[2] - Wq[0])
            n /= np.linalg.norm(n)
            m.quad("mp_cb_atlas", Wq, n, uvc, (255, 255, 255))
    out["square"] = zroof
    # the gym: high windows under the roof, a closed base; the low block joining it
    F, L, D, zg, zt = SC_GYM
    b = Bld(F, L, D, m, d, A)
    zroof = zt - 0.6
    b.walls(zg - 0.5, zroof, "mp_cb_concrete", CONC, 3.0)
    for face, lng in (("east", D), ("west", D)):
        _ribbons(b, face, zroof - 3.3, 2.3, 1.0, lng - 1.0, 2.5, fin=0.22)
    for face, lng in (("front", L), ("back", L)):
        _ribbons(b, face, zroof - 3.3, 2.3, 1.2, lng - 1.2, 2.6, fin=0.22)
    b.flat_roof(zroof, parapet=0.6)
    out["gym"] = zroof
    F, L, D, zg, zt = SC_LINK
    b = Bld(F, L, D, m, d, A)
    zroof = zt - 0.5
    b.walls(zg - 1.6, zroof, "mp_cb_concrete", CONC, 3.0, faces=("front", "east", "west"))
    for face, lng in (("front", L), ("east", D), ("west", D)):
        _ribbons(b, face, zg + 0.9, 2.1, 1.0, lng - 1.0, 2.4, fin=0.18)
    b.flat_roof(zroof, parapet=0.5)
    # the covered walkway: a concrete slab on round columns
    F, L, D, zg, zt = SC_WALK
    m.set(F)
    m.box("mp_cb_concrete", 0.0, L, -D, 0.0, zt - 0.32, zt, CONC, tile=3.0)
    for k in range(int(L / 4.3) + 1):
        uu = 0.6 + k * 4.3
        if uu > L - 0.3:
            break
        m.tube("mp_cb_white", [F.W(uu, -D + 0.35, zg - 1.5), F.W(uu, -D + 0.35, zt - 0.32)], 0.13, (190, 190, 186), k=8)
    # the annex at the south end
    F, L, D, zg, zt = SC_SOUTH
    b = Bld(F, L, D, m, d, A)
    b.walls(zg - 0.4, zt - 0.4, "mp_cb_concrete", CONC, 3.0)
    _ribbons(b, "front", zg + 0.9, 1.6, 1.0, L - 1.0, 2.5)
    b.window("east", D / 2, zg + 0.02, 2.4, w=1.8, surround=None, cell="entrance", proud=0.03, sill=False)
    b.flat_roof(zt - 0.4, parapet=0.4)
    return out


def _rect_cut(blk, grow, zlo, zhi):
    F, L, D, zg, zt = blk

    def rule(c):
        u, v = F.uv(c)
        z = c[..., 2]
        return (u > -grow) & (u < L + grow) & (v > -D - grow) & (v < grow) & (z > zlo) & (z < zhi)
    return rule


def school_cut(c):
    k = np.zeros(c.shape[:-1], bool)
    for blk in (SC_LONG, SC_SQUARE, SC_GYM, SC_LINK, SC_WALK, SC_SOUTH):
        k |= _rect_cut(blk, 0.6, 580.0, 602.0)(c)
    # the small canopy at the gym's corner (12.8 x 3 m, 588.5) goes with them
    u, v = SC_LINK[0].uv(c)
    return k


SITES = (("municipio", municipio, mun_cut, MUN_F.W(MUN_L / 2, -MUN_D / 2, 0)[:2]),
         ("osteria", osteria, ost_cut, OST_F.W(OST_L / 2, -OST_D / 2, 0)[:2]),
         ("distributore", fuel, fuel_cut, FUEL_F.W(-3.0, 2.0, 0)[:2]),
         ("scuola", school, school_cut, np.array([-1700.0, 1550.0])))
CUT_GROUPS = ("buildings", "buildings/relief", "buildings/details", "buildings/extras", "buildings/veri",
              "props/shopfronts")
REACH = {"municipio": 25.0, "osteria": 25.0, "distributore": 20.0, "scuola": 95.0}


def curio_bedigliora_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    if any(n.startswith(f"{lv}/{rel}/") for n in zi.namelist()):
        print("curio_bedigliora: the level has the buildings already, nothing done", flush=True)
        return 0
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}

    def cut(c):
        k = np.zeros(c.shape[:-1], bool)
        for _, _, rule, _ in SITES:
            k |= rule(c)
        return k
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/items" in f for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            s = new_files[sn].decode("utf-8") if sn in new_files else zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            near = False
            for name, _, _, c0 in SITES:
                near |= bool((np.hypot(V[:, 0] - c0[0], V[:, 1] - c0[1]) < REACH[name]).any())
            if not near:
                continue
            s2, nrem, _ = dr.rewrite_dae(s, pos, cut)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = stats["removed"].get(sn.rsplit("/", 1)[1], 0) + nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    new_files.pop(sn, None)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("curio_bedigliora: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A = textures()
    tmpd = os.path.join(os.environ.get("TEMP", "/tmp"), f"curio_bedigliora_{os.getpid()}")
    os.makedirs(tmpd, exist_ok=True)
    for fn, im in files.items():
        p = os.path.join(tmpd, fn)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn}"] = open(p, "rb").read()
    items = []
    for name, fn, _, c0 in SITES:
        mm, dd = FMesh(None), FMesh(None)
        stats[f"{name}_top"] = fn(mm, dd, A)
        origin = np.array([c0[0], c0[1], 500.0])
        for mesh, suffix, col in ((mm, "", True), (dd, "_decor", False)):
            if not mesh.parts:
                continue
            mb = mesh.builder(origin)
            stats[f"triangles_{name}{suffix}"] = mb.triangle_count()
            p = os.path.join(tmpd, f"{name}{suffix}.dae")
            mb.write_dae(p, name=f"{name}{suffix}", origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}{suffix}.dae"
            new_files[sp] = open(p, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    tri = sum(v for k, v in stats.items() if k.startswith("triangles_"))
    print("curio_bedigliora: %d triangles in %d shapes, written in %.0f s" % (tri, len(items), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1, default=float)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(curio_bedigliora_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
