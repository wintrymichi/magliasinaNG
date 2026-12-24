"""The wayside cross in the middle of the junction below the scuola media of Bedigliora (v3.3, moved in v3.6).

michi (2026-12-18): "una croce alta 3/4 m in mezzo all'incrocio sotto la scuola media [di Bedigliora], dove inizia la
zona 30"; (2026-12-24): the first spot (-1738, 1601), the bend at the school's yard, was the wrong junction. The right one
is 180 m further down, node (-1779.8, 1777.8), 574 m: Via Maria Boschetti-Alberti comes down from the school, Via Cruseta
goes left to Banco, Via Banghes right to Curio. SWISSIMAGE shows the real cross there: on a small island with plants in the
mouth of the school's road, its shadow on the asphalt, "ZONA 30" painted a few metres south. No open street photo exists
(Mapillary and Panoramax had none in 70 m), so the cross keeps the shape of v3.3: a dark larch cross with a small
sheet-metal roof over the arms, on a two-step granite base. Island (2.9 m) and direction of the arms are the ortho's.

What it writes: art/shapes/croce_bedigliora/croce.dae (.cdae on a level of compiled shapes; + its textures and materials)
and one TSStatic in MissionGroup/props/croce_bedigliora (it collides: a car that hits it stops). The island follows the
asphalt under it, its kerb and the base go BASE_DIVE m under it. On the island grow the level's own grass tufts (BeamNG's,
forest items). The AI road from the school ran through the island: it is split there into two one-way roads, one each side
(island_roads), as islands.island_lanes does.

A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish croce_bedigliora
Idempotent: a rerun replaces its own group and files (so on a released level it moves the cross from the old spot), puts
the same tufts and leaves AI roads that are split already. Where the old cross stood in the lane, ai_graph had closed the school's
road to the traffic (gatedRoad): reopen() opens it again when the cross leaves that spot.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
import italy_mats
import optimize_level
from config import LEVEL_NAME
from road_mesh import TriSurface

GROUP = "croce_bedigliora"
REL = f"art/shapes/{GROUP}"
SPOT = (-1779.3, 1773.0)                # the middle of the real island (SWISSIMAGE)
AZ = math.radians(-52.0)                # the way the cross faces; the arms point to 38 degrees (their shadow in SWISSIMAGE)
T = np.array([math.sin(AZ), math.cos(AZ)])
N = np.array([T[1], -T[0]])             # the arms of the cross
BASE_DIVE = 0.25                        # m the base goes under the lowest road face under it
STEP1, STEP1_H = 1.30, 0.32             # lower granite step: side, height over the highest road face under it
ISLAND_R, ISLAND_N = 1.42, 24            # the island: radius, corners of its outline
KERB_H, KERB_W = 0.12, 0.15              # m its kerb stands over the asphalt, width of the kerb stone
STEP2, STEP2_H = 0.80, 0.30             # upper block
CROSS_H = 3.20                          # m of the cross over the top of the base (the whole thing 3.8 m over the road)
POST, BAR = 0.17, 0.15                  # square sections of the post and the arms
ARM = 1.60                              # m from the tip of one arm to the other
ARM_Z = 2.25                            # m of the arms' axis over the base
ROOF_W, ROOF_L, ROOF_RISE = 0.34, 1.90, 0.12   # the small roof over the arms (across, along the arms, ridge)
WOOD = (118, 84, 56)                    # sRGB multipliers on the textures
STONE = (190, 188, 182)
METAL = (96, 100, 104)
TUFTS = ("edge_tuft_a", "edge_tuft_b", "edge_tuft_c")      # forest items of the level (verge_grass) on the island
TUFT_N, TUFT_R = 14, 1.08               # how many, how far from the middle
OLD_SPOT = (-1737.9, 1602.0)           # of v3.3 to v3.5
JUNCTION = (-1779.8, 1777.8)            # the node of the three roads
GRASS = "/assets/materials/terrain/grass/t_grass_01/t_grass_01"        # of the roundabouts' middles (roundabouts.py)
AI_ITEMS = "main/MissionGroup/AIRoads/items.level.json"
AI_IN = ((-1783.3, 1774.3), (-1783.0, 1770.2), (-1781.4, 1766.0))     # the AI lane down to the school, west of the island
AI_OUT = ((-1777.5, 1766.0), (-1776.0, 1769.8), (-1775.7, 1773.4))    # up from the school, east of it
AI_W = 3.6                              # m, width of the two one-way roads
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


def island(m, c, height):
    """The raised island on m: kerb all round (its face down into the road), grass inside, following the asphalt.
    height(points) -> heights of the asphalt. Returns the function of the island's top."""
    ang = np.arange(ISLAND_N) * 2 * np.pi / ISLAND_N
    ring = np.stack([np.cos(ang), np.sin(ang)], -1)
    P = np.concatenate([c + ring * r for r in (0.5, 1.0, ISLAND_R)])
    A = np.c_[P - c, np.ones(len(P))]
    z = height(P)
    ok = np.isfinite(z)
    if ok.sum() < 0.8 * len(P):
        raise RuntimeError(f"croce_bedigliora: only {ok.sum()} of {len(P)} points of the island are on paving")
    k = np.linalg.lstsq(A[ok], z[ok], rcond=None)[0]                     # one plane: an even kerb
    k[2] += max(0.0, float((z[ok] - A[ok] @ k).max()) - KERB_H / 3)      # never sunk under a crowned road

    def top(p):
        return float(np.r_[np.asarray(p, float) - c, 1.0] @ k) + KERB_H
    out = [c + v * ISLAND_R for v in ring]
    inn = [c + v * (ISLAND_R - KERB_W) for v in ring]
    per = 2 * np.pi * ISLAND_R / ISLAND_N
    v3 = lambda p, dz=0.0: np.array([p[0], p[1], top(p) + dz])          # noqa: E731
    white = (255, 255, 255)
    for i in range(ISLAND_N):
        j = (i + 1) % ISLAND_N
        n = ring[i] + ring[j]
        d = KERB_H + BASE_DIVE
        m.quad("mp_croce_kerb", [v3(out[i], -d), v3(out[j], -d), v3(out[j]), v3(out[i])], (n[0], n[1], 0),
               [(i * per, 0), ((i + 1) * per, 0), ((i + 1) * per, d), (i * per, d)], white)
        m.quad("mp_croce_kerb", [v3(out[i]), v3(out[j]), v3(inn[j]), v3(inn[i])], (0, 0, 1),
               [(i * per, 0), ((i + 1) * per, 0), ((i + 1) * per, KERB_W), (i * per, KERB_W)], white)
        T3 = [v3(c), v3(inn[i]), v3(inn[j])]
        m.tri("mp_croce_grass", T3, (0, 0, 1), [(p[0] / 2, p[1] / 2) for p in T3], white)
    return top


def tufts(zi, lv, c, top):
    """{forest file: new content}: the level's grass tufts on the island, whatever grew there before gone."""
    new = {}
    have = [t for t in TUFTS if f"{lv}/forest/{t}.forest4.json" in zi.NameToInfo]
    add = {t: [] for t in have}
    rng = np.random.default_rng(1918)
    for i in range(TUFT_N if have else 0):
        a = (i + rng.uniform(-0.25, 0.25)) * 2 * np.pi / TUFT_N
        p = c + (TUFT_R + rng.uniform(-0.06, 0.06)) * np.array([math.cos(a), math.sin(a)])
        y, t = rng.uniform(0, 2 * np.pi), have[i % len(have)]
        cy, sy = round(math.cos(y), 6), round(math.sin(y), 6)
        add[t].append(json.dumps({"ctxid": 1, "pos": [round(float(v), 3) for v in (p[0], p[1], top(p) - 0.02)],
                                  "rotationMatrix": [cy, -sy, 0, sy, cy, 0, 0, 0, 1],
                                  "scale": round(float(rng.uniform(0.75, 1.0)), 3), "type": t}))
    gone = 0
    for n in sorted(zi.NameToInfo):
        if not (n.startswith(f"{lv}/forest/") and n.endswith(".forest4.json")):
            continue
        name = n.split("/")[-1][:-len(".forest4.json")]
        lines = [l for l in zi.read(n).decode("utf-8").splitlines() if l.strip()]
        keep = []
        for l in lines:
            if f"[{int(c[0])}." in l or f"[{int(c[0]) - 1}." in l or f"[{int(c[0]) + 1}." in l:          # cheap: most lines are far away
                q = json.loads(l)["pos"]
                if math.hypot(q[0] - c[0], q[1] - c[1]) < ISLAND_R:
                    continue
            keep.append(l)
        gone += len(lines) - len(keep)
        if len(keep) != len(lines) or add.get(name):
            new[n] = ("\n".join(keep + add.get(name, [])) + "\n").encode("utf-8")
    return new, sum(map(len, add.values())), gone


def island_roads(roads, height):
    """The AI road from the school split round the island, in place. Returns what was done.

    At JUNCTION three two-way roads end: the school's (going south), Banco's (west) and Curio's (east). The school's keeps
    its part south of the island; from there one one-way road goes up east of the island to Curio's first node after
    the junction, another comes down west of it from Banco's last node before it (a turn at the junction's own node would fold back on
    itself)."""
    import ai_graph
    names = {o.get("name") for o in roads}
    if any((n or "").endswith("_croce_in") for n in names):
        return "already split"
    J = np.array(JUNCTION)
    arms = {}
    for o in roads:
        N = o.get("nodes") or []
        if len(N) < 5 or o.get("oneWay"):
            continue
        for rev in (False, True):
            M = N[::-1] if rev else N
            if math.hypot(M[0][0] - J[0], M[0][1] - J[1]) < 0.5:
                d = np.array(M[3][:2]) - J
                a = math.degrees(math.atan2(d[0], d[1])) % 360
                k = "school" if 150 < a < 210 else "banco" if 270 < a < 330 else "curio" if 90 < a < 130 else None
                if k and k not in arms:
                    arms[k] = (o, rev)
    if len(arms) < 3:
        return f"not split: found only {sorted(arms)} at the junction"
    o, rev = arms["school"]
    N = o["nodes"][::-1] if rev else o["nodes"]
    s = next(i for i, v in enumerate(N) if v[1] < min(AI_IN[-1][1], AI_OUT[0][1]) - 2)
    S = list(N[s])
    o["nodes"] = N[s:][::-1] if rev else N[s:]
    o["position"] = o["nodes"][0][:3]
    second = {k: list((arms[k][0]["nodes"][::-1] if arms[k][1] else arms[k][0]["nodes"])[1]) for k in ("banco", "curio")}

    def lane(name, pts):
        q = {k: v for k, v in o.items() if k not in ("nodes", "position")}
        q.update(name=name, persistentId=bng.pid(), nodes=pts, position=pts[0][:3], oneWay=True, lanesLeft=0, lanesRight=1)
        roads.append(q)
        return q

    def mid(P):
        return [[x, y, round(float(z), 4), AI_W] for (x, y), z in zip(P, height(np.array(P)))]
    b = lane(o["name"] + "_croce_in", [second["banco"], *mid(AI_IN), list(S)])
    e = lane(o["name"] + "_croce_out", [list(S), *mid(AI_OUT), second["curio"]])
    # both ends are inner nodes of Banco's and Curio's roads: junctions have to be road ends (ai_graph)
    sub = [arms["banco"][0], arms["curio"][0], o, b, e]
    n = len(sub)
    first = {id(q): q for q in sub}
    ai_graph.split_at_junctions(sub, {})
    for q in sub:                                                        # a split gives new dicts: the first keeps the name
        old = next((r for r in first.values() if r["name"] == q["name"]), None)
        if old is None:
            roads.append(q)
        else:
            old.update(q)
    return f"split: {b['name']}, {e['name']}, {len(sub) - n} pieces more"


def reopen(roads):
    """The two-lane roads closed at OLD_SPOT open to the traffic again. Returns their names."""
    names = []
    for o in roads:
        N = o.get("nodes") or []
        if o.get("gatedRoad") and N and min(v[3] for v in N) >= 4.5 \
                and min(math.hypot(v[0] - OLD_SPOT[0], v[1] - OLD_SPOT[1]) for v in N) < 3.0:
            del o["gatedRoad"]
            names.append(o["name"])
    return names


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
        italy_mats.material("mp_croce_kerb", "italy_curb_concrete", ground_type="CONCRETE"),
        bng.material("mp_croce_grass", color_map=f"{GRASS}_b.png", normal_map=f"{GRASS}_nm.png", roughness=0.95,
                     base_color=[0.78, 0.86, 0.70, 1], ground_type="GRASS"),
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


def paving(zi, lv, c, r):
    """height(points) of the paved top faces within r m of c (nan where there is none)."""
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
    tris = [t for t in tris if len(t)]
    if not tris:
        raise RuntimeError(f"croce_bedigliora: no paved face round {c}")
    surf = TriSurface(np.concatenate(tris))
    return lambda P: np.asarray(surf.height(np.asarray(P)[:, 0], np.asarray(P)[:, 1], "high"), float)


def ground(height, c):
    """Heights (low, high) of the paving under the base's footprint, points of it off the paving."""
    s = STEP1 / 2
    uu, vv = np.meshgrid(np.linspace(-s, s, 7), np.linspace(-s, s, 7))
    h = height(np.array([W(u, v, 0, c)[:2] for u, v in zip(uu.ravel(), vv.ravel())]))
    if np.isnan(h).all():
        raise RuntimeError(f"croce_bedigliora: no paved face under the spot {c}")
    return float(np.nanmin(h)), float(np.nanmax(h)), int(np.isnan(h).sum())


def croce_bedigliora_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    c = np.array(SPOT)
    height = paving(zi, lv, c, 14.0)
    lo, hi, missing = ground(height, c)
    m, z_base, top = cross(c, lo - BASE_DIVE, hi)
    island_top = island(m, c, height)
    origin = np.array([c[0], c[1], round(lo, 1)])
    mb = m.builder()
    stats = {"xy": [float(v) for v in c], "road_low": round(lo, 3), "road_high": round(hi, 3),
             "footprint_points_off_paving": missing, "base_top": round(z_base, 3), "top": round(top, 3),
             "height_over_road": round(top - hi, 2), "triangles": mb.triangle_count()}
    import tempfile, shutil
    tmpd = tempfile.mkdtemp(prefix="croce_")
    new = {}
    p = os.path.join(tmpd, "croce.dae")
    mb.write_dae(p, name="croce", origin=origin, detail=2, orient=False)
    compiled = any(n.startswith(f"{lv}/art/shapes/roads/") and n.endswith(".cdae") for n in zi.NameToInfo)
    shape = "croce.cdae" if compiled else "croce.dae"                   # a released level has no .dae left in the scene
    data = open(p, "rb").read()
    if compiled:
        import dae2cdae
        data = dae2cdae.compile_bytes(data)
    new[f"{lv}/{REL}/{shape}"] = data
    for fn, im in textures().items():
        q = os.path.join(tmpd, fn)
        im.save(q)
        new[f"{lv}/{REL}/{fn}"] = open(q, "rb").read()
    q = os.path.join(tmpd, "m.json")
    bng.write_materials(q, materials())
    new[f"{lv}/{REL}/{GROUP}.materials.json"] = open(q, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    o = bng.tsstatic(f"/{lv}/{REL}/{shape}", origin, collision=True, name="croce_bedigliora_croce")   # a TSStatic named like its SimGroup is dropped by the game
    o["__parent"] = GROUP
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = (json.dumps(o, separators=(",", ":")) + "\n").encode()
    plants, stats["tufts"], stats["plants_removed"] = tufts(zi, lv, c, island_top)
    new.update(plants)
    f = f"{lv}/{AI_ITEMS}"
    if f in zi.NameToInfo:
        roads = [json.loads(l) for l in zi.read(f).decode("utf-8").splitlines() if l.strip()]
        stats["ai_roads"] = island_roads(roads, height)
        items = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
        was = [json.loads(l)["position"] for l in zi.read(items).decode("utf-8").splitlines() if l.strip()] \
            if items in zi.NameToInfo else []
        stats["reopened"] = reopen(roads) if any(math.hypot(q[0] - OLD_SPOT[0], q[1] - OLD_SPOT[1]) < 3 for q in was) else []
        if stats["ai_roads"].startswith("split") or stats["reopened"]:
            new[f] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in roads) + "\n").encode("utf-8")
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
    print("croce_bedigliora: (%.1f, %.1f), road %.2f-%.2f m, top %.2f m (%.2f m over the road), %d triangles, %d tufts, "
          "AI roads %s, reopened %s, %.0f s" % (c[0], c[1], lo, hi, top, top - hi, stats["triangles"], stats["tufts"],
                                   stats.get("ai_roads", "none"), stats.get("reopened"), time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0
