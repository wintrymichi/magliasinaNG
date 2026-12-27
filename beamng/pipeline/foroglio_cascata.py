"""The waterfall of Foroglio (step "foroglio"): the Calnegia falls about a hundred metres out of its hanging valley, then runs between boulders as
large as houses down to the Bavona. The rock is one surface of the survey's own points (lavertezzo_gola.Gorge) under swisstopo's orthophoto,
its cliffs under a gneiss drawn by code; the falling water is three sheets of white streaks one before the other, the stream one sheet
between the boulders, mist at the foot. From the files foroglio_dati.py wrote.

The water's pictures slide (animFlags, scrollDir, scrollSpeed of the material: Torque's own names; that the game follows them in a material of
version 1.5 is not tried). Where it does not, the water stands still like the level's other rivers.
"""
import io
import json
import os
import tempfile

import bng
import lavertezzo_gola as lg
import numpy as np
import shapely
from config import LEVEL_NAME
from foroglio_dati import AREA, BASE, DATA, FALL, PIC, PICTURE, WIDE, X0, Y0, P, Q, line
from PIL import Image
from scipy import ndimage as ndi

GROUP = "foroglio_cascata"
REL = f"art/shapes/{GROUP}"
ROCK, CLIFF = "mp_foroglio_roccia", "mp_foroglio_parete"
FALLS, VEIL, WHITE, MIST = "mp_foroglio_cascata", "mp_foroglio_velo", "mp_foroglio_schiuma", "mp_foroglio_nebbia"
STEEP_PLANT = 0.5                               # the upward part of the normal under which no tree stands
FOOT = (-25677.0, 41784.0, 726.6)
UPPER = ((-25744.0, 41736.0), (-25737.0, 41739.0), (-25730.0, 41742.0), (-25722.0, 41743.0), (-25713.6, 41750.5))      # the stream before the lip


class Cascata(lg.Gorge):
    AREA, AT = AREA, (X0, Y0)
    ROCK, CLIFF, STEEP, RIM = ROCK, CLIFF, 0.84, 3.5       # the sides of the boulders too: the orthophoto would be drawn out over them

    def __init__(self, ground):
        super().__init__(ground)
        gy, gx = np.gradient(ndi.gaussian_filter(self.z, 1.2), lg.CELL)
        self.up = 1 / np.sqrt(1 + gx * gx + gy * gy)
        self.weight = self.up                   # what a height counts across a cliff
        d = np.load(DATA)
        self.plant = np.unpackbits(d["plant"])[:self.z.size].reshape(self.z.shape).astype(bool)
        self.way = d["way"].astype(float)

    @staticmethod
    def read():
        h = np.load(DATA)["h"].astype(float)
        return np.where(h > 0, h / 100.0 + BASE, 0.0), np.zeros(h.shape)

    @staticmethod
    def along(x, y):
        return (np.asarray(x) - PIC[0]) / WIDE, (np.asarray(y) - PIC[1]) / WIDE

    def colour(self, x, y, z=None):
        """The cliffs in patches of grey and ochre, as on the photos, dark and wet beside the water; the boulders as pale as the orthophoto has them."""
        if not hasattr(self, "pic"):
            a = np.asarray(Image.open(PICTURE).resize((416, 416), Image.BOX), float).mean(-1)
            self.pic = ndi.gaussian_filter(a, 1.6)
            q = [ndi.gaussian_filter(np.random.default_rng(k).normal(0, 1, (32, 32, 32)), 0.8, mode="wrap") for k in (3, 4)]
            self.noise = [v / v.std() for v in q]
        u, v = self.along(x, y)
        n = len(self.pic)
        top = ndi.map_coordinates(self.pic, [(1 - v) * n - 0.5, u * n - 0.5], order=1, mode="nearest")
        big, small = (ndi.map_coordinates(q, [x / a, y / a, z / b], order=1, mode="grid-wrap") for q, a, b in zip(self.noise, (7.0, 2.6), (9.0, 3.4)))
        far = shapely.distance(shapely.LineString([P, Q]), shapely.points(np.c_[x, y]))
        high = np.clip((z - 742.0) / 12.0, 0, 1)                  # the cliff; below lie the boulders
        warm = high * np.clip(0.42 + 0.34 * big, 0, 1) * np.clip((far - 7) / 14, 0, 1)
        grey = (1 - high) * np.clip(top, 88, 168) + high * 116 + 9 * small + 5 * big
        c = grey[:, None] * (1 - warm[:, None]) * np.array([1.0, 0.985, 0.955]) + warm[:, None] * np.array([176.0, 144.0, 112.0]) * (1 + 0.07 * small[:, None])
        moss = high * np.clip(0.9 * small - 1.1, 0, 0.6)
        c = c * (1 - moss[:, None]) + moss[:, None] * np.array([84.0, 104.0, 62.0])
        wet = 0.6 + 0.4 * np.clip((far - 4) / 12, 0, 1)
        return np.clip(c * wet[:, None] / lg.GNEISS, 0.15, 1.0)


# ------------------------------------------------------------------ the water
def frames(c):
    """The unit vectors along and to the left of the way c."""
    e = np.gradient(c[:, :2], axis=0)
    e /= np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None]
    return e, np.stack([-e[:, 1], e[:, 0]], -1)


def ribbon(mb, mat, c, half, tile, across=5, bulge=0.0, lift=0.0, wave=0.0, seed=0, v0=0.0):
    """A sheet of water along c (x, y, z): `half` m to both sides, higher by `bulge` in its middle, raised `lift` m along its own normal.
    Its picture runs once across and every `tile` m down."""
    c = np.asarray(c, float)
    half = np.broadcast_to(half, len(c))
    e, left = frames(c)
    dz = np.gradient(c[:, 2]) / np.maximum(np.linalg.norm(np.gradient(c[:, :2], axis=0), axis=1), 1e-3)
    nr = np.c_[-e * dz[:, None], np.ones(len(c))]
    nr /= np.linalg.norm(nr, axis=1)[:, None]
    s = v0 + np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    t = np.linspace(-1, 1, across)
    rng = np.random.default_rng(seed)
    q = ndi.gaussian_filter(rng.normal(0, 1, (len(c), across)), (1.5, 0.7))
    off = lift + bulge * (1 - t[None] ** 2) + wave * q / q.std()
    V = c[:, None] + np.concatenate([left, np.zeros((len(c), 1))], 1)[:, None] * (t[None] * half[:, None])[..., None] + nr[:, None] * off[..., None]
    uv = np.stack([np.broadcast_to((t + 1) / 2, off.shape), np.broadcast_to(-s[:, None] / tile, off.shape)], -1)
    k = np.arange(len(c) * across).reshape(len(c), across)
    a, b, d, f = k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]
    T = np.concatenate([np.stack([a, d, b], -1), np.stack([a, f, d], -1)]).reshape(-1, 3)
    n = np.cross(V.reshape(-1, 3)[T[:, 1]] - V.reshape(-1, 3)[T[:, 0]], V.reshape(-1, 3)[T[:, 2]] - V.reshape(-1, 3)[T[:, 0]])
    if n[:, 2].mean() < 0:
        T = T[:, ::-1]
    up = nr + [0, 0, 0.8]                       # white water is lit from the sky, also where it falls
    up /= np.linalg.norm(up, axis=1)[:, None]
    mb.add(mat, V.reshape(-1, 3), uvs=uv.reshape(-1, 2), normals=np.repeat(up, across, 0), tris=T)


def fall_line():
    """(x, y, z) and half width of the falling water, a point every 0.7 m of its way."""
    t = (Q - P) / np.hypot(*(Q - P))
    s = np.linspace(FALL[0, 0], FALL[-1, 0], 400)
    z = ndi.gaussian_filter1d(np.interp(s, FALL[:, 0], FALL[:, 1]), 3, mode="nearest")
    way = np.r_[0, np.cumsum(np.hypot(np.diff(s), np.diff(z)))]
    k = np.linspace(0, way[-1], int(way[-1] / 0.7))
    s = np.interp(k, way, s)
    return np.c_[P + s[:, None] * t, np.interp(k, way, z)], np.interp(s, FALL[:, 0], FALL[:, 2]) / 2


def water(g):
    """{shape name: (MeshBuilder, origin)}."""
    c, half = fall_line()
    fall = bng.MeshBuilder()
    ribbon(fall, FALLS, c, half, 22.0, 7, 0.25, 0.1, 0.12, 1)
    ribbon(fall, VEIL, c[4:], half[4:] * 1.25, 31.0, 7, 0.5, 0.35, 0.25, 2, 9.0)
    ribbon(fall, FALLS, c[10:], half[10:] * 0.62, 27.0, 5, 0.6, 0.75, 0.3, 3, 17.0)
    up = line(UPPER)
    zu = np.interp(np.arange(len(up)), [0, len(up) - 1], [840.7, c[0, 2] + 0.05])
    ribbon(fall, WHITE, np.c_[up, zu], np.interp(np.arange(len(up)), [0, len(up) - 1], [2.6, 1.3]), 9.0, 5, 0.06, 0.0, 0.04, 4)
    stream = bng.MeshBuilder()
    w = g.way
    n = len(w)
    ribbon(stream, WHITE, w, np.interp(np.arange(n), [0, 6, 14, n], [6.6, 6.0, 3.8, 4.4]), 11.0, 7, 0.0, 0.0, 0.05, 5)
    mist = bng.MeshBuilder()
    for x, y, z, r, a in ((0, 0, 5.0, 13.0, 0.3), (3.0, 4.0, 3.5, 11.0, 1.5), (-4.0, 1.0, 5.0, 10.0, 2.4), (1.5, -4.0, 9.0, 9.0, 0.9), (5.5, 10.0, 2.4, 9.0, 1.9)):
        e = np.array([np.cos(a), np.sin(a)])
        o = np.array(FOOT) + [x, y, z]
        V = np.array([[*(o[:2] + i * r * e), o[2] + j * r * 0.62] for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        mist.add(MIST, V, uvs=np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float), normals=np.tile([0, 0, 1.0], (4, 1)), tris=np.array([(0, 1, 2), (0, 2, 3)]))
    return {"cascata": (fall, np.array([-25695.0, 41767.0, 780.0])), "torrente": (stream, np.array([-25625.0, 41840.0, 700.0])),
            "nebbia": (mist, np.array(FOOT))}


# ------------------------------------------------------------------ pictures
def streaks(rng, w, h, base, a, edge=0.16, tall=90):
    """White falling water with gaps in it: long threads down the picture, seamless there, thin at both edges."""
    q = sum(k * ndi.gaussian_filter(rng.normal(0, 1, (h, w)), s, mode="wrap") / f for k, s, f in ((1.0, (tall, 3.0), 0.02), (0.8, (tall / 3, 1.2), 0.05), (0.5, (6, 1.6), 0.1)))
    q /= q.std()
    x = np.linspace(0, 1, w)[None]
    rim = np.clip(np.minimum(x, 1 - x) / edge + 0.25 * q * np.clip(np.minimum(x, 1 - x) / edge * 3, 0, 1), 0, 1)
    al = np.clip(base + a * q, 0, 1) * rim
    v = np.clip(226 + 15 * q, 150, 252)
    return Image.fromarray(np.stack([v - 6, v - 1, v + 3, al * 255], -1).clip(0, 255).astype(np.uint8), "RGBA")


def foam(rng, n=512):
    """The stream: green-grey water under broken white."""
    q = sum(k * ndi.gaussian_filter(rng.normal(0, 1, (n, n)), s, mode="wrap") / f for k, s, f in ((1.0, (22, 9), 0.02), (0.8, (7, 3), 0.06), (0.4, 1.0, 0.28)))
    q /= q.std()
    t = np.clip(0.6 + 0.4 * q, 0, 1)[..., None]
    c = np.array([112, 158, 164]) * (1 - t) + np.array([240, 246, 247]) * t
    x = np.linspace(0, 1, n)[None]
    al = (0.62 + 0.36 * t[..., 0]) * np.clip(np.minimum(x, 1 - x) / 0.1, 0, 1)
    return Image.fromarray(np.concatenate([c, al[..., None] * 255], -1).clip(0, 255).astype(np.uint8), "RGBA")


def parete(rng, n=1024):
    """The cliffs and the sides of the boulders: massive gneiss, blotched and speckled, a few slanting cracks; seamless, as bright as lg.GNEISS."""
    y, x = np.mgrid[0:n, 0:n]
    g = lambda s: (lambda q: q / q.std())(ndi.gaussian_filter(rng.normal(0, 1, (n, n)), s, mode="wrap"))
    bend = 26 * g(70) + 5 * g(12)
    v = lg.GNEISS + 13 * g(45) + 11 * g(14) + 8 * g(5) + 9 * g(0.8) + 5 * g((1.5, 30))
    for kx, ky, w in ((1, 3, 1.6), (4, 1, 1.4), (-2, 3, 1.0)):                # families of cracks, broken off here and there
        d = (kx * x + ky * y + bend * (abs(kx) + abs(ky)) / 2) % n
        d = np.minimum(d, n - d) / np.hypot(kx, ky)
        v -= 66 * np.clip(1 - d / (3.2 * w), 0, 1) * np.clip(0.55 + 0.6 * g(40), 0, 1)
    v += lg.GNEISS - v.mean()
    t = 4 * g(30)
    return Image.fromarray(np.clip(np.stack([v + t, v, v - t - 3], -1), 0, 255).astype(np.uint8))


def cloud(rng, n=256):
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    q = ndi.gaussian_filter(rng.normal(0, 1, (n, n)), 16)
    al = np.clip(1 - np.hypot(x, y), 0, 1) ** 1.4 * np.clip(0.62 + 0.16 * q / q.std(), 0, 1)
    return Image.fromarray(np.stack([np.full((n, n), v) for v in (236, 241, 244)] + [al * 255], -1).clip(0, 255).astype(np.uint8), "RGBA")


def pictures():
    """{end of the file's name: picture}; those with an alpha as colour and opacity apart."""
    rng = np.random.default_rng(108)
    out = {"b": Image.open(PICTURE), "parete": parete(rng), "cascata": streaks(rng, 256, 1024, 0.86, 0.16), "velo": streaks(rng, 256, 1024, 0.3, 0.3, 0.3, 60),
            "schiuma": foam(rng), "nebbia": cloud(rng)}
    for k in [k for k, im in out.items() if im.mode == "RGBA"]:
        out[k + "_o.data"], out[k] = out[k].getchannel("A"), out[k].convert("RGB")
    return out


def materials():
    from rock_faces import PIECE_DETAIL
    t = f"/levels/{LEVEL_NAME}/{REL}/t_{GROUP}"
    detail = {"detailMap": PIECE_DETAIL + "b.data.png", "detailNormalMap": PIECE_DETAIL + "nm.normal.png", "detailBaseColorMapStrength": 0.35,
              "detailNormalMapStrength": 1.3, "detailScale": [round(WIDE / 3.2)] * 2}
    out = [bng.material(ROCK, color_map=f"{t}_b.png", roughness=0.88, ground_type="ROCK", detail=detail),
           bng.material(CLIFF, color_map=f"{t}_parete.png", roughness=0.8, ground_type="ROCK", vert_color=True, detail={
               "detailNormalMap": PIECE_DETAIL + "nm.normal.png", "detailNormalMapStrength": 1.3, "detailScale": [2, 2]})]
    for name, key, speed, rough in ((FALLS, "cascata", 0.55, 0.6), (VEIL, "velo", 0.36, 0.7), (WHITE, "schiuma", 0.14, 0.35), (MIST, "nebbia", 0.0, 1.0)):
        m = bng.material(name, color_map=f"{t}_{key}.png", roughness=rough, double_sided=True, extra={
            "castShadows": False, "translucent": True, "translucentBlendOp": "LerpAlpha", "translucentZWrite": False})
        m["Stages"][0]["opacityMap"] = f"{t}_{key}_o.data.png"           # the game takes no opacity from the colour's alpha
        if speed:
            m["Stages"][0].update(animFlags=1, scrollDir=[0, 1], scrollSpeed=speed)
        out.append(m)
    return out


# ------------------------------------------------------------------ the level
def plants(zi, lv, g):
    """The loose rocks go; a tree or a bush stays where the survey has plants and the rock is not a cliff, and stands on it."""
    new, gone, kept = {}, 0, 0
    way = shapely.LineString(g.way[:, :2]).buffer(4.5).union(shapely.LineString([P, Q]).buffer(8.0))
    for f in zi.namelist():
        if not (f.startswith(f"{lv}/forest/") and f.endswith(".forest4.json")):
            continue
        L = [s for s in zi.read(f).decode("utf-8").splitlines() if s.strip()]
        if not L:
            continue
        at = np.array([json.loads(s)["pos"] for s in L], float).reshape(-1, 3)
        k = shapely.contains_xy(AREA, at[:, 0], at[:, 1])
        if not k.any():
            continue
        out = []
        for i, s in enumerate(L):
            if not k[i]:
                out.append(s)
                continue
            x, y = at[i, :2]
            r, c = (int((v - o) / lg.CELL) for v, o in ((y, Y0), (x, X0)))
            z = float(g.at([x], [y])[0])
            low = float(g.z[r - 1:r + 2, c - 1:c + 2].min())
            if os.path.basename(f).startswith("italy_rockface") or np.isnan(z) or not g.plant[r, c] or g.up[r, c] < STEEP_PLANT or shapely.contains_xy(way, x, y):
                gone += 1
                continue
            o = json.loads(s)
            if g.d[r, c] > 0.6:
                o["pos"][2] = round(low - 0.05, 3)
            kept += 1
            out.append(json.dumps(o, separators=(",", ":")))
        new[f] = "".join(s + "\n" for s in out).encode("utf-8")
    return new, gone, kept


def blocks(zi, lv, g, new):
    """Loose blocks between the fall and the river, BeamNG's own rocks (forest items) on the surveyed ones, whose edges the survey's half metre rounds
    off: {file: bytes} to add to `new` (the files plants() has written), and how many."""
    from gottardo_rocce import KINDS
    rng = np.random.default_rng(3009)
    way = shapely.LineString(g.way[4:, :2])
    room = AREA.buffer(-3.0).difference(shapely.LineString([P, Q]).buffer(9.0))
    x0, y0, x1, y1 = room.bounds
    have, rows = [], {}
    for _ in range(9000):
        x, y, w = rng.uniform(x0, x1), rng.uniform(y0, y1), 1.5 + 4.2 * rng.random() ** 2.2
        if not shapely.contains_xy(room, x, y) or any(np.hypot(x - a, y - b) < 0.52 * (w + c) for a, b, c in have):
            continue
        r, c = (int((v - o) / lg.CELL) for v, o in ((y, Y0), (x, X0)))
        d = way.distance(shapely.Point(x, y))
        q = max(1, int(0.35 * w / lg.CELL))
        z = g.z[r - q:r + q + 1, c - q:c + q + 1]
        if g.z[r, c] > 736 or g.plant[r, c] or np.ptp(z) > 1.3 * w or d < 2.0 + w / 2 and w > 1.9 or d > 26:
            continue
        have.append((x, y, w))
        kind, size = min(KINDS, key=lambda k: abs(np.log(w / k[1])) + 0.35 * rng.random())
        s = float(np.clip(w / size, 0.45, 2.0))
        o = {"ctxid": 1, "pos": [round(x, 3), round(y, 3), round(float(np.percentile(z, 30)) - 0.1 * w, 3)], "rotationMatrix": bng.rot_local_x_to(float(rng.uniform(0, 2 * np.pi))),
             "scale": round(s, 3), "type": kind}
        rows.setdefault(kind, []).append(json.dumps(o, separators=(",", ":")) + "\n")
    out, n = {}, 0
    for kind, L in rows.items():
        f = f"{lv}/forest/{kind}.forest4.json"
        if f in zi.NameToInfo:                                    # a level without this rock goes without it
            old = new.get(f, zi.read(f)).decode("utf-8")
            out[f] = (old.rstrip("\n") + "\n" * bool(old.strip()) + "".join(L)).encode("utf-8")
            n += len(L)
    return out, n


def sound(zi, lv):
    """The roar of the fall: one more of the level's own water sounds, at its foot."""
    f = f"{lv}/main/MissionGroup/ambient_sounds/ambient_water/items.level.json"
    if f not in zi.NameToInfo:
        return {}
    rows = [json.loads(s) for s in zi.read(f).decode("utf-8").splitlines() if s.strip()]
    if not rows or any(o.get("name") == GROUP + "_suono" for o in rows):
        return {}
    o = {"class": "SFXEmitter", "name": GROUP + "_suono", "persistentId": bng.pid(), "__parent": "ambient_water", "position": [FOOT[0], FOOT[1], FOOT[2] + 4],
         "track": "event:>Ambient>Water>River", "fileName": "", "playOnAdd": True, "useTrackDescriptionOnly": False, "is3D": True, "isLooping": True, "volume": 1.0}
    return {f: ("\n".join(json.dumps(r, separators=(",", ":")) for r in [*rows, o]) + "\n").encode("utf-8")}


def fall_in(root):
    """The waterfall in the level at root; returns its report."""
    import stazione_ponte_tresa as spt
    from cadenazzo_strada import write
    zi, lv = bng.LevelFiles(root), f"levels/{LEVEL_NAME}"
    ter = spt.Terrain(zi, lv)
    g = Cascata(lg.ground_of(ter, (X0, Y0), len(Cascata.read()[0]) - 1))
    rep = {"ground": lg.lower(ter, g)}
    new, rep["old_river"] = lg.old_river(zi, lv, AREA, FOOT[:2])
    more, rep["plants_out"], rep["plants_kept"] = plants(zi, lv, g)
    new.update(more)
    more, rep["blocks"] = blocks(zi, lv, g, new)
    new.update(more)
    new.update(sound(zi, lv))
    new[ter.name] = bytes(ter.data)
    items = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, (mb, o) in {**g.meshes(), **water(g)}.items():
            p = os.path.join(tmp, name + ".dae")
            mb.write_dae(p, name=name, origin=o, detail=2)
            new[f"{lv}/{REL}/{name}.dae"] = open(p, "rb").read()
            rep.setdefault("triangles", {})[name] = mb.triangle_count()
            row = bng.tsstatic(f"/{lv}/{REL}/{name}.dae", o, collision=name.startswith("roccia"))
            row["__parent"] = GROUP
            items.append(row)
        p = os.path.join(tmp, "m.json")
        bng.write_materials(p, materials())
        new[f"{lv}/{REL}/{GROUP}.materials.json"] = open(p, "rb").read()
    for key, im in pictures().items():
        b = io.BytesIO()
        im.save(b, "PNG")
        new[f"{lv}/{REL}/t_{GROUP}_{key}.png"] = b.getvalue()
    props = f"{lv}/main/MissionGroup/props/items.level.json"
    rows = [json.loads(s) for s in zi.read(props).decode("utf-8").splitlines() if s.strip()]
    if GROUP not in {x.get("name") for x in rows}:
        rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
        new[props] = ("\n".join(json.dumps(x, separators=(",", ":")) for x in rows) + "\n").encode("utf-8")
    new[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    write(zi, new)
    print("foroglio: waterfall", rep, flush=True)
    return rep
