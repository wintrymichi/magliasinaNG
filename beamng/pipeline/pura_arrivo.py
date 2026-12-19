"""The way into Pura from Magliaso and the little square under San Martino, dressed by hand from michi's photos 10-12
(v3.3, 2026-12-19, "modella maniacalmente tutto quello che puoi, case, cespugli, ringhiere, cartelli"; the ride from
Magliaso up the Magliasina valley, photos taken from his motorbike). The houses of the Cantonale are pura_cantonale's
(its spec now has the painted PRESTINO house and the Osteria MILA one house further north); this step adds what
stands round them:

- photo 10, the climb to the Piazzale Lateria: the guard rail on the left between the Cantonale and the lane under the
  stone wall, its sloped end, a white delineator post where it ends, a granite road post (paracarro) on the lawn;
- photo 11, by the PRESTINO house: the salmon-pink bands along both edges of the carriageway (broken at the two side
  roads), the galvanised pipe railing on the right pavement, the menu board on its A frame and the red and white pole
  at the corner of the house;
- photo 12, the square under the church: the shelter built into the church terrace (two rubble stone blocks, two white
  round columns, a flat slab with a hedge over it, the notice boards of the commune inside, a bench, the P 35 m sign
  and a yellow letter box on the left block), a row of granite bollards in front of it, the yellow hiking signpost at
  the corner of the stone house, the painted saint on that house's east wall, and the rock bed in the gore where the
  upper lane joins the Cantonale (boulders, the white weed fleece, a few tufts, a traffic cone at its tip).

Positions are level coordinates read from the level's own road meshes (the guard rail and the bands follow the
asphalt edges found in the roads/surfaces faces), checked against SWISSIMAGE and the Mapillary pictures of the
foto-arrivo / foto-pura draft releases. A finishing step (after pura_cantonale); alone:
    python build_level.py --finish pura_arrivo
Not idempotent: it refuses a level that has the shape already.
"""
import json, math
import numpy as np
import shapely
from PIL import Image, ImageDraw
import case_kit as kit
import markings_net as mn
from case_kit import Frame, tint, PLASTER, PLASTER_MEAN
from road_mesh import TriSurface
from config import LEVEL_NAME

GROUP = "pura_arrivo"
GALV = (172, 176, 178)
GRANITE = (176, 172, 164)
PINK = (206, 128, 120)
STONE_MAT = "mp_kit_rubble"          # rubble stone of the shelter blocks, bollards, road post (t_<group>_rubble, 2 m)
NONE_Z = (1e5, 1e5 + 1)              # nothing of the level is cut under these pieces

ROAD = ("mp_road_asphalt", "mp_road_asphalt_fresh")
PAVED = ROAD + ("mp_hard_asphalt", "mp_path_paved", "mp_road_sett", "mp_hard_sett", "mp_sidewalk", "mp_island_top")
SURF = {}                            # filled by pura_arrivo_step: name -> TriSurface


def load_surfaces(root):
    """TriSurfaces of the up faces of roads/surfaces and roads/sidewalks round the three places."""
    zi = kit.bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    tris = {}
    for grp in ("roads/surfaces", "roads/sidewalks", "roads/islands"):
        f = f"{lv}/main/MissionGroup/{grp}/items.level.json"
        if f not in zi.NameToInfo:
            continue
        for m, t in mn.shape_tris(zi, lv, mn.read_items(zi, f)).items():
            c = t.mean(1)
            k = (c[:, 0] > -30) & (c[:, 0] < 190) & (c[:, 1] > -900) & (c[:, 1] < -620)
            if k.any():
                tris.setdefault(m, []).append(mn.up_faces(t[k]))
    tris = {m: np.concatenate(v) for m, v in tris.items()}
    SURF["road"] = TriSurface(np.concatenate([tris[m] for m in ROAD if m in tris]))
    SURF["paved"] = TriSurface(np.concatenate([tris[m] for m in PAVED if m in tris]))


def zs(name, x, y, g=None):
    z = SURF[name].height(np.atleast_1d(x), np.atleast_1d(y), "high")
    if g is not None:
        z = np.where(np.isnan(z), [g(a, b) for a, b in zip(np.atleast_1d(x), np.atleast_1d(y))], z)
    return z


def resample(P, step):
    P = np.asarray(P, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = np.arange(0, d[-1] + 1e-6, step)
    return np.c_[np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])], s


def normals(P):
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return t, np.c_[-t[:, 1], t[:, 0]]           # tangent, left normal


def edge(P, nL, side, lo=2.0, hi=7.0):
    """Distance from P along side * nL to the end of the carriageway faces (the last covered point)."""
    out = []
    for p, n in zip(P, nL):
        r = np.arange(lo, hi, 0.1)
        q = p + side * n * r[:, None]
        ok = ~np.isnan(zs("road", q[:, 0], q[:, 1]))
        out.append(r[np.flatnonzero(ok)[-1]] if ok.any() else np.nan)
    out = np.asarray(out)
    good = ~np.isnan(out)
    return np.interp(np.arange(len(out)), np.flatnonzero(good), out[good]) if good.any() else out


def merge(dst, src):
    for mat, L in src.parts.items():
        D = dst.parts.setdefault(mat, ([], [], [], []))
        for k in range(4):
            D[k].extend(L[k])


def flat_quad(mesh, mat, P, col, uvs=None):
    """A quad lying on world points P (4, 3), facing up."""
    P = np.asarray(P, float)
    n = np.cross(P[1] - P[0], P[2] - P[0])
    if n[2] < 0:
        P = P[::-1]
        n = -n
    mesh.quad(mat, list(P), n / np.linalg.norm(n), uvs or [(0, 0), (1, 0), (1, 1), (0, 1)], col)


def board(mesh, A, cell, c, t, z0, w, h, mat="mp_kit_cut"):
    """A thin sign printed on both faces, centre c (x, y), its face along t (unit), from z0, w x h."""
    t = np.asarray(t, float) / np.linalg.norm(t)
    n = np.array([-t[1], t[0], 0.0])
    a = np.array([c[0], c[1], z0]) - np.r_[t, 0] * w / 2
    b = a + np.r_[t, 0] * w
    up = np.array([0, 0, h])
    uv = A.uv(cell)
    mesh.quad(mat, [a + n * 0.01, b + n * 0.01, b + n * 0.01 + up, a + n * 0.01 + up], n, uv, (255, 255, 255))
    mesh.quad(mat, [b - n * 0.01, a - n * 0.01, a - n * 0.01 + up, b - n * 0.01 + up], -n, uv, (255, 255, 255))


# ------------------------------------------------------------------ textures
def _arrow(text, time_, right=True, w=600, h=150):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tip = 60
    if right:
        poly = [(0, 0), (w - tip, 0), (w - 1, h // 2), (w - tip, h - 1), (0, h - 1)]
        box = (16, 0, w - tip - 10, h)
    else:
        poly = [(tip, 0), (w - 1, 0), (w - 1, h - 1), (tip, h - 1), (0, h // 2)]
        box = (tip + 10, 0, w - 16, h)
    d.polygon(poly, fill=(240, 196, 30, 255), outline=(40, 40, 40, 255))
    f = kit.font(kit.INTER_B, 42)
    d.text((box[0], h * 0.34), text, font=f, fill=(20, 20, 20), anchor="lm")
    d.text((box[2], h * 0.34), time_, font=kit.font(kit.INTER_B, 36), fill=(20, 20, 20), anchor="rm")
    d.text((box[0], h * 0.74), "Sentiero escursionistico", font=kit.font(kit.INTER_B, 24), fill=(40, 40, 40), anchor="lm")
    return im


def textures():
    rng = np.random.default_rng(1912)
    A = kit.dr.Atlas(2048)
    # the yellow hiking arrows (signs of the Swiss footpath network: place, time; no brand)
    for k, (t, tm, r) in enumerate((("Pura, chiesa", "5 min", False), ("Curio", "1 h 10 min", False),
                                    ("Ponte Tresa", "55 min", True), ("Monte Mondini", "50 min", False))):
        A.put(f"arrow{k}", _arrow(t, tm, r))
    # the white head plate of the post: place name and altitude
    A.put("arrow_head", kit.letters("Pura  450 m", 600, 110, (250, 250, 250, 255), (20, 20, 20), kit.INTER_B, 52))
    # notice boards of the commune: green framed glass cases with papers
    for k in range(3):
        im = Image.new("RGBA", (300, 220), (60, 86, 70, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([12, 12, 287, 207], fill=(226, 226, 220))
        for i in range(7):
            x, y = int(rng.integers(18, 220)), int(rng.integers(18, 140))
            d.rectangle([x, y, x + 56, y + 70], fill=(250, 250, 246), outline=(190, 190, 186))
            for j in range(5):
                d.line([(x + 6, y + 10 + 11 * j), (x + 48, y + 10 + 11 * j)], fill=(100, 100, 100), width=2)
        if k == 0:
            d.rectangle([12, 12, 287, 46], fill=(180, 40, 40))
            d.text((150, 29), "COMUNE DI PURA", font=kit.font(kit.INTER_B, 24), fill=(255, 255, 255), anchor="mm")
        A.put(f"albo{k}", im)
    # P sign with the distance plate under it
    im = Image.new("RGBA", (200, 280), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 199, 199], 14, fill=(20, 80, 170, 255), outline=(250, 250, 250, 255), width=8)
    d.text((100, 104), "P", font=kit.font(kit.INTER_BL, 150), fill=(255, 255, 255), anchor="mm")
    d.rectangle([0, 210, 199, 279], fill=(250, 250, 250, 255), outline=(30, 30, 30, 255), width=4)
    d.text((100, 245), "35 m", font=kit.font(kit.INTER_B, 50), fill=(20, 20, 20), anchor="mm")
    A.put("p35", im)
    # the yellow letter box face (posthorn-free)
    im = Image.new("RGBA", (200, 260), (246, 196, 20, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 40, 170, 60], fill=(40, 40, 40))
    d.rectangle([40, 140, 160, 220], outline=(150, 110, 10), width=4)
    A.put("postbox", im)
    # the menu board on its A frame
    im = Image.new("RGBA", (300, 420), (34, 34, 32, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 299, 419], outline=(214, 214, 210), width=12)
    d.text((150, 60), "OSTERIA", font=kit.font(kit.INTER_B, 40), fill=(246, 246, 240), anchor="mm")
    d.text((150, 110), "MILA", font=kit.font(kit.INTER_BL, 58), fill=(246, 246, 240), anchor="mm")
    for i, s in enumerate(("menu del giorno", "polenta e brasato", "pizza al forno", "griglia")):
        d.text((150, 190 + 52 * i), s, font=kit.font(kit.INTER_B, 26), fill=(230, 226, 200), anchor="mm")
    A.put("aboard", im)
    # the painted saint on the stone house: an arched fresco, faded, a figure in a red robe and blue mantle with a halo
    im = Image.new("RGBA", (400, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 120, 399, 519], fill=(196, 170, 132, 255))
    d.ellipse([0, 0, 399, 260], fill=(196, 170, 132, 255))
    d.rectangle([24, 130, 375, 495], fill=(222, 206, 172, 255))
    d.ellipse([24, 24, 375, 250], fill=(222, 206, 172, 255))
    d.rectangle([40, 300, 360, 470], fill=(170, 186, 200, 255))                 # a landscape behind
    d.polygon([(40, 330), (130, 270), (220, 320), (300, 260), (360, 300), (360, 360), (40, 360)], fill=(120, 140, 110, 255))
    d.ellipse([152, 62, 248, 158], fill=(226, 188, 90, 255))                   # halo
    d.ellipse([176, 84, 224, 138], fill=(214, 172, 140, 255))                  # face
    d.polygon([(176, 112), (200, 80), (224, 112), (230, 170), (170, 170)], fill=(70, 50, 36, 255))   # veil edge
    d.ellipse([181, 92, 219, 136], fill=(214, 172, 140, 255))
    d.polygon([(168, 150), (232, 150), (262, 300), (138, 300)], fill=(160, 54, 46, 255))              # red dress
    d.polygon([(160, 140), (200, 128), (240, 140), (300, 470), (238, 470), (226, 300), (174, 300), (162, 470),
               (100, 470)], fill=(58, 88, 140, 255))                                                  # blue mantle
    d.polygon([(174, 300), (226, 300), (232, 470), (168, 470)], fill=(150, 50, 44, 255))
    d.ellipse([186, 186, 214, 214], fill=(214, 172, 140, 255))                 # hands together
    d.rectangle([80, 470, 320, 492], fill=(140, 110, 80, 255))
    fade = Image.new("L", im.size, 0)
    fd = np.clip(rng.normal(205, 30, (im.size[1] // 8, im.size[0] // 8)), 120, 255).astype(np.uint8)
    fade = Image.fromarray(fd).resize(im.size, Image.BILINEAR)
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3].astype(np.float32) * np.asarray(fade, np.float32) / 255).astype(np.uint8)
    A.put("fresco", Image.fromarray(a))
    files = kit.base_files(rng)
    files["rubble"] = _rubble(rng)
    return files, A


def _rubble(rng, n=512):
    """Grey gneiss rubble stones in a light mortar, 2 m a repeat (the shelter blocks and the road posts)."""
    from scipy.spatial import cKDTree
    pts = rng.uniform(0, n, (170, 2))
    P = np.vstack([pts + [dx, dy] for dx in (-n, 0, n) for dy in (-n, 0, n)])
    yy, xx = np.mgrid[0:n, 0:n]
    q = np.c_[xx.ravel(), yy.ravel()]
    d, i = cKDTree(P * [1.0, 1.6]).query(q * [1.0, 1.6], k=2)
    edge = (d[:, 1] - d[:, 0]).reshape(n, n)
    tone = rng.uniform(0.75, 1.15, len(P))[i[:, 0]].reshape(n, n)
    base = np.array([168, 164, 156], np.float32) * tone[..., None]
    base += rng.normal(0, 8, (n, n, 1))
    mortar = np.array([196, 190, 178], np.float32)
    w = np.clip((edge - 2.0) / 3.0, 0, 1)[..., None]
    shade = np.clip(edge / 14, 0.75, 1.0)[..., None]
    im = mortar * (1 - w) + base * shade * w
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))


def materials(group, rel):
    L = f"/levels/{kit.LEVEL_NAME}/{rel}"
    return kit.materials(group, rel) + [
        kit.bng.material(f"mp_{group}_rubble", color_map=f"{L}/t_{group}_rubble.png", roughness=0.9, vert_color=True,
                         ground_type="ASPHALT")]


# ------------------------------------------------------------------ photo 10: the climb to the Piazzale Lateria
class Approach:
    """Guard rail, its end, the delineator and the road post along the Cantonale below the Piazzale Lateria."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = NONE_Z
    CL = [(162.6, -872.0), (158.2, -869.4), (153.9, -866.9), (149.7, -864.2), (145.2, -861.9), (139.9, -860.8),
          (135.8, -858.0), (132.7, -853.6), (128.5, -850.9)]          # strada_cantonale_i1_0 (AI road)
    RAIL = (0.0, 24.0)       # m along CL: the guard rail on the left
    TAIL = 3.5               # m of its sloped end

    def outline(self):
        return shapely.box(135, -880, 165, -850)

    def build(self, A, g):
        m, d = self.m, self.d
        P, s = resample(self.CL, 1.0)
        t, nL = normals(P)
        eL = edge(P, nL, 1)
        eR = edge(P, nL, -1)
        rng = np.random.default_rng(10)
        # the guard rail: posts every 2 m, a W beam 0.31 m at 0.45-0.76 m, the end sloping into the ground
        k = np.flatnonzero((s >= self.RAIL[0]) & (s <= self.RAIL[1]))
        line = P[k] + nL[k] * (eL[k] + 0.4)[:, None]
        Z = zs("paved", line[:, 0], line[:, 1], g)
        road = -nL[k]                                       # the beam's face looks at the carriageway
        tl = t[k[-1]]
        tail = np.array([line[-1] + tl * self.TAIL * f - road[-1] * 0.8 * f * f for f in np.linspace(0, 1, 6)[1:]])
        L = np.vstack([line, tail])
        Z = np.r_[Z, [g(*p) for p in tail]]
        R = np.vstack([road, np.repeat(road[-1:], len(tail), 0)])
        hb = np.r_[np.full(len(line), 0.45), np.linspace(0.45, -0.05, 6)[1:]]
        uvq = [(0, 0), (1, 0), (1, 0.3), (0, 0.3)]
        for i in range(len(L) - 1):
            a, b = L[i], L[i + 1]
            ra, rb = R[i], R[i + 1]
            nrm = np.r_[(ra + rb) / 2, 0.0]
            for z0, z1, off in ((0.0, 0.10, 0.06), (0.10, 0.21, 0.0), (0.21, 0.31, 0.06)):   # the W profile
                q = [np.r_[a + ra * off, Z[i] + hb[i] + z0], np.r_[b + rb * off, Z[i + 1] + hb[i + 1] + z0],
                     np.r_[b + rb * off, Z[i + 1] + hb[i + 1] + z1], np.r_[a + ra * off, Z[i] + hb[i] + z1]]
                m.quad("mp_kit_metal", q, nrm, uvq, GALV)
                m.quad("mp_kit_metal", [q[1], q[0], q[3], q[2]], -nrm, uvq, tuple(int(c * 0.8) for c in GALV))
            m.quad("mp_kit_metal", [np.r_[a, Z[i] + hb[i] + 0.31], np.r_[b, Z[i + 1] + hb[i + 1] + 0.31],
                                    np.r_[b + rb * 0.06, Z[i + 1] + hb[i + 1] + 0.31],
                                    np.r_[a + ra * 0.06, Z[i] + hb[i] + 0.31]], (0, 0, 1), uvq, GALV)
        for i in range(0, len(line), 2):
            p = L[i] - R[i] * 0.04
            pm = kit.Mesh(Frame(tuple(p), tuple(p + t[k[i]])))
            pm.box("mp_kit_metal", -0.05, 0.05, -0.05, 0.05, Z[i] - 0.3, Z[i] + 0.74, (120, 124, 126), skip=("-z",))
            merge(m, pm)
        # the white delineator post where the rail ends, 0.6 m off the asphalt, and the granite road post on the lawn
        i = int(np.searchsorted(s, self.RAIL[1] + 5.0))
        p = P[i] + nL[i] * (eL[i] + 0.6)
        zp = zs("paved", p[0], p[1], g)[0]
        fr = kit.Mesh(Frame(tuple(p), tuple(p + t[i])))
        fr.box("mp_kit_metal", -0.06, 0.06, -0.06, 0.06, zp - 0.2, zp + 1.0, (240, 240, 236), skip=("-z",))
        fr.box("mp_kit_metal", -0.065, 0.065, -0.065, 0.065, zp + 0.72, zp + 0.92, (30, 30, 30), skip=("-z",))
        fr.box("mp_kit_metal", -0.03, 0.03, -0.07, -0.06, zp + 0.78, zp + 0.88, (236, 120, 40), skip=("-z",))
        merge(m, fr)
        i = int(np.searchsorted(s, 15.0))
        p = P[i] - nL[i] * (eR[i] + 1.7)
        zp = g(*p)
        pr = kit.Mesh(Frame(tuple(p), tuple(p + t[i])))
        pr.box(STONE_MAT, -0.14, 0.14, -0.14, 0.14, zp - 0.3, zp + 0.85, GRANITE, skip=("-z",))
        pr.box(STONE_MAT, -0.11, 0.11, -0.11, 0.11, zp + 0.85, zp + 0.92, GRANITE, skip=("-z",))
        merge(m, pr)


# ------------------------------------------------------------------ photo 11: by the PRESTINO house
class Prestino:
    """The pink edge bands, the pipe railing on the right pavement, the menu board and the pole at the house."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = NONE_Z
    CL = [(91.5, -816.0), (84.5, -804.0), (80.5, -793.0), (76.5, -785.2), (72.3, -776.1)]
    BAND_W = 0.95
    GAPS = {1: (-830.0, -805.5), -1: (-797.5, -786.5)}     # left (west): the open junction south of the house; right: the side road

    def outline(self):
        return shapely.box(65, -820, 100, -770)

    def build(self, A, g):
        m, d = self.m, self.d
        P, s = resample(self.CL, 0.5)
        t, nL = normals(P)
        # the bands lie along the kerbs: the edge of the carriageway faces, smoothed, read where it is a kerb (not
        # at the mouths of the side roads, where the faces run on)
        E = {}
        for side in (1, -1):
            e = edge(P, nL, side, 2.0, 6.0)
            e = np.where((e > 2.4) & (e < 4.6), e, np.nan)
            ok = ~np.isnan(e)
            e = np.interp(np.arange(len(e)), np.flatnonzero(ok), e[ok])
            E[side] = np.convolve(np.pad(e, 6, mode="edge"), np.ones(13) / 13, "valid")
        for side in (1, -1):
            lo, hi = self.GAPS[side]
            run = []
            for i in range(len(P)):
                gap = lo <= P[i, 1] <= hi
                if not gap:
                    run.append(i)
                if (gap or i == len(P) - 1) and len(run) > 1:
                    self._band(d, P[run], nL[run], side, E[side][run])
                    run = []
                elif gap:
                    run = []
        # the railing: two pipes at 0.5 and 1.0 m on posts every 2 m, along the kerb from 813 to 801, then to the wall
        k = (P[:, 1] > -813.5) & (P[:, 1] < -800.5)
        line = P[k] - nL[k] * 4.1
        end = line[-1] + np.array([0.95, -0.3]) * 2.2
        line = np.vstack([line[::2], end])
        z = zs("paved", line[:, 0], line[:, 1], g)
        for h in (0.5, 1.0):
            m.tube("mp_kit_metal", [np.r_[p, zz + h] for p, zz in zip(line, z)], 0.03, (196, 198, 196), k=6)
        for i in range(0, len(line), 4):
            m.tube("mp_kit_metal", [np.r_[line[i], z[i] - 0.1], np.r_[line[i], z[i] + 1.03]], 0.03, (196, 198, 196), k=6)
        m.tube("mp_kit_metal", [np.r_[line[-1], z[-1] - 0.1], np.r_[line[-1], z[-1] + 1.03]], 0.03, (196, 198, 196), k=6)
        # the menu board (A frame) and the red and white pole at the south-east corner of the house
        c = np.array([76.6, -801.2])
        zc = g(*c) if np.isnan(zs("paved", *c)[0]) else zs("paved", *c)[0]
        tt = np.array([0.38, 0.92])
        nn = np.array([0.92, -0.38])
        for sgn in (1, -1):
            o = c + nn * 0.18 * sgn
            q = [np.r_[o - tt * 0.3, zc], np.r_[o + tt * 0.3, zc], np.r_[c + tt * 0.3, zc + 0.95], np.r_[c - tt * 0.3, zc + 0.95]]
            nrm = np.r_[nn * sgn, 0.35]
            uv = A.uv("aboard")
            if sgn < 0:
                q = [q[1], q[0], q[3], q[2]]
            d.quad("mp_kit_atlas", q, nrm / np.linalg.norm(nrm), uv, (255, 255, 255))
            d.quad("mp_kit_metal", [q[1], q[0], q[3], q[2]], -nrm / np.linalg.norm(nrm), [(0, 0), (1, 0), (1, 1), (0, 1)],
                   (60, 60, 58))
        p = np.array([75.7, -802.4])
        zp = g(*p) if np.isnan(zs("paved", *p)[0]) else zs("paved", *p)[0]
        for j in range(6):
            m.tube("mp_kit_metal", [np.r_[p, zp + 0.3 * j], np.r_[p, zp + 0.3 * (j + 1)]], 0.05,
                   (200, 40, 36) if j % 2 == 0 else (240, 240, 236), k=8)

    def _band(self, mesh, P, n, side, e):
        a = P + n * side * (e - 0.12 - self.BAND_W)[:, None]
        b = P + n * side * (e - 0.12)[:, None]
        za = zs("road", a[:, 0], a[:, 1]) + 0.025
        zb = zs("road", b[:, 0], b[:, 1]) + 0.025
        for i in range(len(P) - 1):
            Z = (za[i], za[i + 1], zb[i + 1], zb[i])
            if np.isnan(Z).any():
                continue
            q = [np.r_[a[i], Z[0]], np.r_[a[i + 1], Z[1]], np.r_[b[i + 1], Z[2]], np.r_[b[i], Z[3]]]
            col = tuple(int(c * (0.95 + 0.08 * ((i * 7919) % 13) / 13)) for c in PINK)
            flat_quad(mesh, "mp_kit_stone", q, col)


# ------------------------------------------------------------------ photo 12: the square under San Martino
class Shelter:
    """The shelter built into the church terrace, facing the lane at the square (frame: u along the front from the
    west end, v out of the front, to the south)."""
    F = Frame((6.5, -657.3), (17.5, -657.3), right=True)
    ZLO, ZHI = NONE_Z
    U1, D, H = 11.0, 3.6, 2.85

    def outline(self):
        return shapely.box(-0.5, -self.D - 0.5, self.U1 + 0.5, 1.8)

    def build(self, A, g):
        m, d, F = self.m, self.d, self.F
        U1, D, H = self.U1, self.D, self.H
        c = F.W(U1 / 2, -D / 2, 0)
        z0 = float(zs("paved", c[0], c[1], g)[0])
        rng = np.random.default_rng(12)
        st = lambda u0, u1, v0, v1, z_0, z_1: m.box(STONE_MAT, u0, u1, v0, v1, z_0, z_1, (255, 255, 255), tile=2.0)
        # floor, the two rubble stone blocks, the back wall, the white columns
        m.box("mp_kit_stone", -0.2, U1 + 0.2, -D, 0.15, z0 - 0.4, z0 + 0.05, (170, 166, 160), skip=("-z",))
        st(0.0, 2.4, -D, 0.0, z0 - 0.3, z0 + H)
        st(U1 - 2.3, U1, -D, 0.0, z0 - 0.3, z0 + H)
        m.box(PLASTER, 2.4, U1 - 2.3, -D, -D + 0.25, z0, z0 + H, tint((236, 234, 228), PLASTER_MEAN), tile=2.0)
        for u in (4.5, 6.6):
            m.tube("mp_kit_metal", [F.W(u, -0.35, z0 + 0.05), F.W(u, -0.35, z0 + H)], 0.16, (242, 242, 238), k=12)
            m.box("mp_kit_stone", u - 0.22, u + 0.22, -0.57, -0.13, z0 + 0.05, z0 + 0.2, (226, 226, 222))
        # the slab: white fascia, the lawn and the hedge over it (the terrace of the church runs on behind)
        m.box(PLASTER, -0.25, U1 + 0.25, -D - 0.3, 0.35, z0 + H, z0 + H + 0.32, tint((244, 244, 240), PLASTER_MEAN), tile=2.0)
        m.box("mp_kit_leaf", -0.1, U1 + 0.1, -D - 0.3, 0.2, z0 + H + 0.32, z0 + H + 0.38, (92, 128, 64), tile=2.0,
              skip=("-z",))
        m.shrub_row([(u, -2.4) for u in np.arange(0.4, U1, 0.9)], rng, col=(58, 100, 46), r=(0.65, 0.65, 0.55),
                    z=z0 + H + 0.3)
        # inside: three notice boards on the back wall, a bench; on the left block the P 35 m sign and the letter box
        for k, u in enumerate((3.2, 5.6, 8.0)):
            d.picture("mp_kit_atlas", u, -D + 0.25, z0 + 1.1, 1.5, 1.1, "+v", A, f"albo{k}")
        m.box("mp_kit_bark", 2.8, 8.4, -D + 0.25, -D + 0.7, z0 + 0.42, z0 + 0.48, (120, 86, 54))
        for u in (3.0, 5.6, 8.2):
            m.box("mp_kit_stone", u - 0.12, u + 0.12, -D + 0.3, -D + 0.65, z0, z0 + 0.42, (200, 198, 192))
        d.picture("mp_kit_cut", 1.2, 0.0, z0 + 1.55, 0.45, 0.63, "+v", A, "p35", off=0.03)
        m.box("mp_kit_metal", 1.75, 2.15, 0.0, 0.3, z0 + 0.95, z0 + 1.45, (240, 196, 24))
        d.picture("mp_kit_atlas", 1.95, 0.3, z0 + 0.95, 0.4, 0.5, "+v", A, "postbox", off=0.005)
        # granite bollards in front of it, along the lane
        for u in np.arange(1.5, U1, 2.0):
            w = F.W(u, 1.45, 0)
            zb = float(zs("paved", w[0], w[1], g)[0])
            m.tube(STONE_MAT, [F.W(u, 1.45, zb - 0.2), F.W(u, 1.45, zb + 0.6)], 0.15, (255, 255, 255), k=10)
            m.blob(STONE_MAT, F.W(u, 1.45, zb + 0.6), (0.15, 0.15, 0.1), (255, 255, 255), rng, k=5)


class Corner:
    """The hiking signpost and the painted saint at the stone house west of the square, and the rock bed in the gore
    where the upper lane joins the Cantonale."""
    F = Frame((0.0, 0.0), (1.0, 0.0))
    ZLO, ZHI = NONE_Z
    POST = (11.2, -665.6)
    WALL = ((8.04, -668.83), (9.30, -662.93))           # the east wall of the stone house (from its mesh)
    BED = [(25.6, -681.0), (28.2, -681.0), (27.7, -677.0), (26.7, -672.6), (25.9, -675.5)]
    MAIN_X = 26.4

    def outline(self):
        return shapely.box(5, -685, 30, -660)

    def build(self, A, g):
        m, d = self.m, self.d
        rng = np.random.default_rng(1966)
        # the signpost: a grey pole, the white head plate, four yellow arrows facing the Cantonale
        p = np.array(self.POST)
        zp = float(zs("paved", p[0], p[1], g)[0])
        m.tube("mp_kit_metal", [np.r_[p, zp - 0.3], np.r_[p, zp + 3.0]], 0.04, (150, 152, 152), k=8)
        face = np.array([0.0, 1.0])                         # plates along north-south, read from the Cantonale (east)
        board(d, A, "arrow_head", p + [0.06, 0], face, zp + 2.78, 0.6, 0.11)
        for k, right in enumerate((False, False, True, False)):
            c = p + [0.06, 0] + face * (0.28 if right else -0.28) * -1
            board(d, A, f"arrow{k}", c, face, zp + 2.56 - 0.19 * k, 0.6, 0.15)
        # the painted saint on the stone house
        F2 = Frame(self.WALL[0], self.WALL[1], right=True)
        fm = kit.Mesh(F2)
        fm.picture("mp_kit_cut", 2.6, 0.0, zp + 0.9, 1.9, 2.47, "+v", A, "fresco", off=0.025)
        merge(d, fm)
        # the rock bed: a kerb of granite setts, a soil top over the slope of the gore, boulders, fleece, tufts, cone
        B = np.array(self.BED)
        # the bed sits on the main road's level: its west side stands against the wall of the upper lane, so the
        # heights are read on the main road's faces east of that wall (x >= MAIN_X)
        base = lambda x, y: float(zs("road", max(x, self.MAIN_X), y, g)[0])
        zf = lambda x, y: base(x, y) + 0.22
        low = lambda x, y: min(base(x, y), g(x, y), np.nan_to_num(zs("road", x, y)[0], nan=1e9)) - 0.15
        ring = shapely.Polygon(B)
        inner = ring.buffer(-0.18, join_style="mitre")
        for i in range(len(B)):
            a, b = B[i], B[(i + 1) % len(B)]
            e = (b - a) / np.linalg.norm(b - a)
            nrm = np.array([e[1], -e[0], 0.0])
            if ring.contains(shapely.Point(*(0.5 * (a + b) + nrm[:2] * 0.2))):
                nrm = -nrm
            q = [np.r_[a, low(*a)], np.r_[b, low(*b)], np.r_[b, zf(*b)], np.r_[a, zf(*a)]]
            m.quad("mp_kit_stone", q, nrm, [(0, 0), (1, 0), (1, 0.2), (0, 0.2)], GRANITE)
        tri = shapely.constrained_delaunay_triangles(ring)
        for t in tri.geoms:
            T3 = np.array([np.r_[q, zf(*q)] for q in np.array(t.exterior.coords)[:3]])
            m.tri("mp_kit_gravel", T3, (0, 0, 1), T3[:, :2] / 2.0, (120, 96, 70))
        pts = []
        while len(pts) < 16:
            x, y = rng.uniform(*B[:, 0][[0, 1]]), rng.uniform(B[:, 1].min(), B[:, 1].max())
            if inner.contains(shapely.Point(x, y)):
                pts.append((x, y))
        for x, y in pts:
            r = rng.uniform(0.18, 0.4)
            c = np.array([170, 164, 154]) * rng.uniform(0.75, 1.05)
            m.blob("mp_kit_stone", (x, y, zf(x, y) + r * 0.35), (r * 1.2, r, r * 0.8), tuple(int(v) for v in c), rng, k=5)
        for x, y in pts[::3]:
            q = [np.r_[x - 0.4, y - 0.3, zf(x, y) + 0.03], np.r_[x + 0.5, y - 0.35, zf(x, y) + 0.03],
                 np.r_[x + 0.45, y + 0.4, zf(x, y) + 0.03], np.r_[x - 0.35, y + 0.35, zf(x, y) + 0.03]]
            flat_quad(d, "mp_kit_metal", q, (236, 236, 232))
        for x, y in pts[1::4]:
            d.blob("mp_kit_leaf", (x + 0.3, y, zf(x, y) + 0.15), (0.25, 0.25, 0.2), (88, 128, 60), rng, k=5)
        tip = B[3] - (B[3] - B[:3].mean(0)) * 0.2
        zc = zf(*tip)
        for j in range(3):
            m.tube("mp_kit_metal", [np.r_[tip, zc + 0.24 * j], np.r_[tip, zc + 0.24 * (j + 1)]], 0.16 - 0.045 * j,
                   (236, 90, 30) if j != 1 else (244, 244, 240), k=8)


BUILDINGS = (Approach, Prestino, Shelter, Corner)


def pura_arrivo_step(root, report=None):
    load_surfaces(root)
    return kit.run_step(GROUP, BUILDINGS, textures, root, report, near=1.0, mats=materials)
