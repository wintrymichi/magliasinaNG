"""A wayside cross in the middle of the junction below the scuola media of Bedigliora (v3.3).

michi (2026-12-18): "una croce alta 3/4 m in mezzo all'incrocio sotto la scuola media [di Bedigliora], dove inizia la
zona 30". The junction is the one at level (-1738, 1601), 585 m: the main road from Banco (north) up to Bedigliora
(south), the road into the school's yard (east) and the path from the west; the zone 30 starts there for the traffic
that comes up from Banco (its paint lies on the road a few metres north). No open street photo of the place exists
(Mapillary and Panoramax had none in 140 m), so the cross is the usual one of the Malcantone roadsides: a dark larch
cross with a small sheet-metal roof over the arms, on a two-step granite base.

What it writes: art/shapes/croce_bedigliora/croce.dae (+ its textures and materials) and one TSStatic in
MissionGroup/props/croce_bedigliora (it collides: a car that hits it stops). The base stands on the highest road face
under it and goes BASE_DIVE m under the lowest one, so it never floats over a crowned or sloping road.

SPOT "centre": in the middle of the carriageway (as asked; the AI lanes pass through it, so AI cars can hit it),
"corner": on the green triangle between the main road and the school's road, out of every lane.

A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish croce_bedigliora
Idempotent: a rerun replaces its own group and files.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import optimize_level
from config import LEVEL_NAME
from road_mesh import TriSurface

GROUP = "croce_bedigliora"
REL = f"art/shapes/{GROUP}"
SPOTS = {"centre": (-1737.9, 1602.0), "corner": (-1729.8, 1605.1)}
SPOT = os.environ.get("MAGLIASO_CROCE_SPOT", "centre")
AZ = math.radians(23.4)                 # the main road through the junction (towards Banco, north-north-east)
T = np.array([math.sin(AZ), math.cos(AZ)])
N = np.array([T[1], -T[0]])             # across the road: the arms of the cross
BASE_DIVE = 0.25                        # m the base goes under the lowest road face under it
STEP1, STEP1_H = 1.30, 0.32             # lower granite step: side, height over the highest road face under it
STEP2, STEP2_H = 0.80, 0.30             # upper block
CROSS_H = 3.20                          # m of the cross over the top of the base (the whole thing 3.8 m over the road)
POST, BAR = 0.17, 0.15                  # square sections of the post and the arms
ARM = 1.60                              # m from the tip of one arm to the other
ARM_Z = 2.25                            # m of the arms' axis over the base
ROOF_W, ROOF_L, ROOF_RISE = 0.34, 1.90, 0.12   # the small roof over the arms (across, along the arms, ridge)
WOOD = (118, 84, 56)                    # sRGB multipliers on the textures
STONE = (190, 188, 182)
METAL = (96, 100, 104)
SURF_GROUPS = ("roads/surfaces", "roads/sidewalks", "roads/islands")


def W(u, v, z, c):
    """Frame (u along the road, v across it, z) round the centre c -> world."""
    xy = np.asarray(c) + u * T + v * N
    return np.array([xy[0], xy[1], z])


class Mesh:
    def __init__(self):
        self.parts = {}

    def tri(self, mat, P, n, uv, col):
        P = np.asarray(P, float)
        if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n) < 0:
            P, uv = P[[0, 2, 1]], np.asarray(uv)[[0, 2, 1]]
        d = self.parts.setdefault(mat, ([], [], [], []))
        d[0].append(P)
        d[1].append(np.repeat(np.asarray(n, float)[None] / np.linalg.norm(n), 3, 0))
        d[2].append(np.asarray(uv, float))
        d[3].append(np.repeat(np.asarray([*col, 255], float)[None] / 255.0, 3, 0))

    def quad(self, mat, P, n, uv, col):
        self.tri(mat, [P[0], P[1], P[2]], n, [uv[0], uv[1], uv[2]], col)
        self.tri(mat, [P[0], P[2], P[3]], n, [uv[0], uv[2], uv[3]], col)

    def box(self, mat, c, u0, u1, v0, v1, z0, z1, col, tile=1.0, grain="z", bottom=False):
        """A box of the frame; uvs in metres / tile, the texture's v along `grain` (the wood's fibres)."""
        def uv(p, axis):
            a, b = [k for k in "uvz" if k != axis]
            q = dict(zip("uvz", p))
            if grain in (a, b) and grain != b:
                a, b = b, a
            return (q[a] / tile, q[b] / tile)
        faces = {
            "+u": ([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], (1, 0, 0), "u"),
            "-u": ([(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)], (-1, 0, 0), "u"),
            "+v": ([(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)], (0, 1, 0), "v"),
            "-v": ([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], (0, -1, 0), "v"),
            "+z": ([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], (0, 0, 1), "z"),
            "-z": ([(u0, v1, z0), (u1, v1, z0), (u1, v0, z0), (u0, v0, z0)], (0, 0, -1), "z"),
        }
        for k, (pts, nf, axis) in faces.items():
            if k == "-z" and not bottom:
                continue
            n2 = nf[0] * T + nf[1] * N
            self.quad(mat, [W(*p, c) for p in pts], (n2[0], n2[1], nf[2]), [uv(p, axis) for p in pts], col)

    def builder(self):
        mb = bng.MeshBuilder()
        for mat, (P, Nn, UV, C) in self.parts.items():
            mb.add(mat, np.concatenate(P).reshape(-1, 3), uvs=np.concatenate(UV).reshape(-1, 2),
                   normals=np.concatenate(Nn).reshape(-1, 3), colors=np.concatenate(C).reshape(-1, 4))
        return mb


def cross(c, z_lo, z_hi):
    """The base from z_lo (under the road) to z_hi + the steps, the cross on top, the roof over the arms."""
    m = Mesh()
    a, b = STEP1 / 2, STEP2 / 2
    z1 = z_hi + STEP1_H
    z2 = z1 + STEP2_H
    m.box("mp_croce_stone", c, -a, a, -a, a, z_lo, z1, STONE, tile=1.2)
    m.box("mp_croce_stone", c, -b, b, -b, b, z1, z2, STONE, tile=1.2)
    p, q = POST / 2, BAR / 2
    top = z2 + CROSS_H
    m.box("mp_croce_wood", c, -p, p, -p, p, z2, top, WOOD, tile=1.0, grain="z")
    za = z2 + ARM_Z
    m.box("mp_croce_wood", c, -q, q, -ARM / 2, ARM / 2, za - q, za + q, WOOD, tile=1.0, grain="v")
    # the roof: two sloping sheets over the arms (they reach past the post), a ridge along the arms
    zr = za + q + 0.05
    w, L = ROOF_W / 2, ROOF_L / 2
    for s in (1, -1):
        P = [W(0, -L, zr + ROOF_RISE, c), W(0, L, zr + ROOF_RISE, c), W(s * w, L, zr, c), W(s * w, -L, zr, c)]
        n = np.cross(P[1] - P[0], P[2] - P[0])
        n = n if n[2] > 0 else -n
        m.quad("mp_croce_metal", P, n, [(0, 0), (ROOF_L, 0), (ROOF_L, w), (0, w)], METAL)
        m.quad("mp_croce_metal", P[::-1], -n, [(0, w), (ROOF_L, w), (ROOF_L, 0), (0, 0)], METAL)   # underside
    return m, z2, top


def textures():
    rng = np.random.default_rng(1918)
    S = 512
    # larch: fibres along v, darker rings, a few knots; weathered (grey-brown)
    y = np.arange(S)[:, None] / S
    x = np.arange(S)[None, :] / S
    fib = np.sin(2 * np.pi * (x * 9 + 0.35 * np.sin(2 * np.pi * (y * 1.3 + x * 0.7)))) * 0.5 + 0.5
    noise = rng.random((S // 8, S // 8))
    noise = np.asarray(Image.fromarray((noise * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), float) / 255
    streak = np.asarray(Image.fromarray((rng.random((S, 32)) * 255).astype(np.uint8)).resize((S, S), Image.BILINEAR),
                        float) / 255
    v = 0.78 + 0.14 * fib + 0.10 * (noise - 0.5) + 0.12 * (streak - 0.5)
    for _ in range(4):
        kx, ky, r = rng.integers(40, S - 40), rng.integers(40, S - 40), rng.integers(6, 14)
        d = np.hypot((np.arange(S)[None] - kx), (np.arange(S)[:, None] - ky) * 0.45)
        v -= 0.35 * np.exp(-(d / r) ** 2)
    v = np.clip(v, 0, 1)
    wood = np.stack([v * 1.02, v * 0.97, v * 0.92], -1)
    wood_im = Image.fromarray(np.clip(wood * 235, 0, 255).astype(np.uint8))
    # granite: fine grey speckle, a few darker grains, the faces dressed with a pick
    g = 0.80 + 0.10 * (rng.random((S, S)) - 0.5)
    g = np.asarray(Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)),
                   float) / 255
    dark = rng.random((S, S)) < 0.035
    g = np.where(dark, g * 0.55, g)
    light = rng.random((S, S)) < 0.02
    g = np.where(light, np.minimum(1, g * 1.18), g)
    big = np.asarray(Image.fromarray((rng.random((8, 8)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), float) / 255
    g = g * (0.92 + 0.12 * big)
    stone_im = Image.fromarray(np.clip(np.stack([g, g * 0.99, g * 0.96], -1) * 235, 0, 255).astype(np.uint8))
    # sheet metal: flat, standing seams every 0.25 m
    met = np.full((S // 4, S // 4), 0.78)
    met[:, ::16] = 0.55
    metal_im = Image.fromarray(np.clip(np.stack([met] * 3, -1) * 255, 0, 255).astype(np.uint8)).resize((S, S))
    return {"t_croce_wood.png": wood_im, "t_croce_stone.png": stone_im, "t_croce_metal.png": metal_im}


def materials():
    L = f"/levels/{LEVEL_NAME}/{REL}"
    return [
        bng.material("mp_croce_wood", color_map=f"{L}/t_croce_wood.png", roughness=0.85, vert_color=True,
                     ground_type="WOOD"),
        bng.material("mp_croce_stone", color_map=f"{L}/t_croce_stone.png", roughness=0.8, vert_color=True,
                     ground_type="ROCK"),
        bng.material("mp_croce_metal", color_map=f"{L}/t_croce_metal.png", roughness=0.5, metallic=0.6,
                     vert_color=True, ground_type="METAL"),
    ]


def _shape_tris(zi, path, pos):
    """{material: (k, 3, 3)} world triangles of a .dae or .cdae shape."""
    out = {}
    if path.endswith(".cdae"):
        import cdae, tempfile
        with tempfile.NamedTemporaryFile(suffix=".cdae") as f:
            f.write(zi.read(path))
            f.flush()
            d = cdae.read(f.name)
        mats = [m["name"] for m in d["materials"]]
        m = next((m for m in d["meshes"] if m.get("type") == 0), None)
        if m is None:
            return out
        a = cdae.mesh_arrays(m)
        V = a["verts"].astype(np.float64) + pos
        for st, n, mi in a["primitives"]:
            k = int(mi) & 0xFFFF
            out.setdefault(mats[k] if k < len(mats) else "?", []).append(V[a["indices"][st:st + n].reshape(-1, 3)])
        return {k: np.concatenate(v) for k, v in out.items()}
    V, _, _, _, parts, _ = optimize_level.parse(zi.read(path).decode("utf-8"))
    V = V + pos
    for mat, idx in parts:
        idx = np.asarray(idx)
        out[mat] = V[(idx[:, 0] if idx.ndim == 2 else idx).reshape(-1, 3)]     # one row per corner: vertex first
    return out


def ground(zi, lv, c, r=3.0):
    """Heights (low, high) of the paved top faces under the base's footprint (the terrain where there is none)."""
    tris = []
    for g in SURF_GROUPS:
        f = f"{lv}/main/MissionGroup/{g}/items.level.json"
        if f not in zi.NameToInfo:
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo:
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if pos[2] == 0 and (abs(pos[0] - c[0]) > 700 or abs(pos[1] - c[1]) > 700):
                continue                             # a merged tile (384 m, its position a corner) far from here
            for mat, t in _shape_tris(zi, sn, pos).items():
                if not mat.startswith(("mp_road_", "mp_hard_", "mp_sidewalk", "mp_path_")) or mat == "mp_road_wall":
                    continue
                k = np.hypot(t[:, :, 0].mean(1) - c[0], t[:, :, 1].mean(1) - c[1]) < r + 3
                n = np.cross(t[k, 1] - t[k, 0], t[k, 2] - t[k, 0])
                up = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12) > 0.5   # .cdae winds the other way
                tris.append(t[k][up])
    s = STEP1 / 2
    uu, vv = np.meshgrid(np.linspace(-s, s, 7), np.linspace(-s, s, 7))
    P = np.array([W(u, v, 0, c)[:2] for u, v in zip(uu.ravel(), vv.ravel())])
    tris = [t for t in tris if len(t)]
    h = TriSurface(np.concatenate(tris)).height(P[:, 0], P[:, 1], "high") if tris else np.full(len(P), np.nan)
    if np.isnan(h).all():
        raise RuntimeError(f"croce_bedigliora: no paved face under the spot {c}")
    return float(np.nanmin(h)), float(np.nanmax(h)), int(np.isnan(h).sum())


def croce_bedigliora_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    c = np.array(SPOTS[SPOT])
    lo, hi, missing = ground(zi, lv, c)
    m, z_base, top = cross(c, lo - BASE_DIVE, hi)
    origin = np.array([c[0], c[1], round(lo, 1)])
    mb = m.builder()
    stats = {"spot": SPOT, "xy": [float(v) for v in c], "road_low": round(lo, 3), "road_high": round(hi, 3),
             "footprint_points_off_paving": missing, "base_top": round(z_base, 3), "top": round(top, 3),
             "height_over_road": round(top - hi, 2), "triangles": mb.triangle_count()}
    import tempfile, shutil
    tmpd = tempfile.mkdtemp(prefix="croce_")
    new = {}
    p = os.path.join(tmpd, "croce.dae")
    mb.write_dae(p, name="croce", origin=origin, detail=2, orient=False)
    new[f"{lv}/{REL}/croce.dae"] = open(p, "rb").read()
    for fn, im in textures().items():
        q = os.path.join(tmpd, fn)
        im.save(q)
        new[f"{lv}/{REL}/{fn}"] = open(q, "rb").read()
    q = os.path.join(tmpd, "m.json")
    bng.write_materials(q, materials())
    new[f"{lv}/{REL}/{GROUP}.materials.json"] = open(q, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/{lv}/{REL}/croce.dae", origin, collision=True, name="croce_bedigliora_croce")   # a TSStatic named like its SimGroup is dropped by the game
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = (json.dumps(o, separators=(",", ":")) + "\n").encode()
    old = {n for n in zi.NameToInfo if n.startswith(f"{lv}/{REL}/")} - set(new)     # a rerun: its own old files go
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in old:
                continue
            if inf.filename in new:
                zo.writestr(inf, new.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("croce_bedigliora: %s at (%.1f, %.1f), road %.2f-%.2f m, top %.2f m (%.2f m over the road), %d triangles, "
          "%.0f s" % (SPOT, c[0], c[1], lo, hi, top, top - hi, stats["triangles"], time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
