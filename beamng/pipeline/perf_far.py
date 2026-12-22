"""Blurred far levels: distant buildings and roads stay visible but use ONE small low-detail texture (v3.5).

michi, 2026-12-21: "further away buildings, objects, and stuff are more blurry, but still visible". A blur filter costs
frame time; what saves it is a cheaper far version. The far levels of the building and road tiles already have fewer
triangles, but still about nine and seven materials each (plaster, plinth, every kind of roof, windows, asphalt, dirt,
walls...), and every one is a draw call with four or five large textures behind it.

Here every detail level that is drawn only from FROM_M m on gets its opaque materials joined into mp_far_blur: one
material over a 512 px picture that holds a flat cell with the mean colour of each material, and a small copy of the
window atlas. The vertex colours of the walls and roofs stay as they are (the new material multiplies them just as the
old ones do), so a yellow house stays yellow. Vertices that differed only in their uv become one.
- kept apart: the lit windows and landmarks (emissive: the villages must still glow at night) and the translucent wear of
  the asphalt.
- untouched: every nearer level, bit for bit, and all positions, so nothing changes shape or disappears earlier.
- the asphalts (road, yard, pavement, path) are one picture of the game, not readable here, with factors of 0.85-0.99:
  they become mp_far_asphalt, that picture alone with the factor ASPHALT_F.
- any other material whose picture is not in the level (the game's own cobbles) stays as it is.

Runs after perf_models (which makes the far levels) and after perf_collision. Idempotent: art/perf_far.json marks a
level that had it. Alone: python perf_far.py LEVELROOT [REPORT.json]
"""
import glob, io, json, os, re, sys, time
import numpy as np
from PIL import Image
import cdae
from config import LEVEL_NAME

PIX_K = 1000.0               # px of 1 m at 1 m (optimize_level.PIX_K)
FROM_M = 590.0               # m to the centre of the tile: levels first drawn nearer than this stay (lod.py: 600 m)
SHAPES = r"(buildings/bld_|roads/road_m3_)[^/]*[0-9]\.cdae$"
MIN_JOIN = 2                 # materials to join, or the level stays
NAME = "mp_far_blur"
TEX = "t_far_blur_b.color.png"
SIZE, CELL = 512, 32         # px: the picture and a flat cell; the window atlas fills the upper half
ATLAS = "bld_openings"       # its uv repeat over the picture, one opening per place: a small copy, not one colour
ASPHALT = "mp_far_asphalt"
ASPHALT_B = "t_asphalt_b.color.png"
ASPHALT_F = 0.88             # linear factor, between the carriageways (0.85) and the yards (0.90), the bulk of it
MARK = "art/perf_far.json"


def lin(c):
    c = np.asarray(c, np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.round(np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255.0).astype(np.uint8)


def read_materials(lv):
    out = {}
    for p in glob.glob(f"{lv}/**/*materials.json", recursive=True):
        with open(p, encoding="utf-8") as f:
            for k, m in json.load(f).items():
                if m.get("class", "Material") == "Material":
                    out[m.get("mapTo") or m.get("name") or k] = m
    return out


def picture(lv, ref):
    if not ref or "/levels/" + LEVEL_NAME + "/" not in "/" + ref.lstrip("/"):
        return None
    p = os.path.join(lv, ref.split(LEVEL_NAME + "/", 1)[1])
    return p if os.path.exists(p) else None


def small(lv, stage, size):
    """The colour picture in linear light, shrunk to size (w, h); see-through texels take the colour of the solid ones
    round them."""
    p = picture(lv, stage.get("baseColorMap"))
    if p is None:
        return None
    with Image.open(p) as im:
        im = im.convert("RGB")
        im.thumbnail((2048, 2048), Image.BOX)
        A = lin(np.asarray(im)).astype(np.float32)
    w = np.ones(A.shape[:2], np.float32)
    o = picture(lv, stage.get("opacityMap"))
    if o:
        with Image.open(o) as im:
            w = (np.asarray(im.convert("L").resize(A.shape[1::-1], Image.BOX), np.float32) > 110).astype(np.float32)
    mean = (A * w[..., None]).sum((0, 1)) / max(float(w.sum()), 1.0)

    def shrink(a, wh):
        return np.asarray(Image.fromarray(a).resize(wh, Image.BOX), np.float32)
    out, left = np.zeros((size[1], size[0], 3), np.float32), np.ones((size[1], size[0]), bool)
    f = 1
    while left.any() and f <= min(size):
        wh = (max(size[0] // f, 1), max(size[1] // f, 1))
        sw = shrink(w, wh)
        s = np.stack([shrink(A[..., c] * w, wh) for c in range(3)], 2) / np.maximum(sw, 1e-6)[..., None]
        up = lambda a: a.repeat(f, 0).repeat(f, 1)[:size[1], :size[0]]
        ok = left & up(sw > 0.05)
        out[ok] = up(s)[ok]
        left &= ~ok
        f *= 2
    out[left] = mean
    fac = np.asarray((stage.get("baseColorFactor") or [1, 1, 1, 1])[:3], np.float32)          # linear
    return out * fac


def opaque(m):
    s = (m.get("Stages") or [{}])[0]
    return not (m.get("translucent") or s.get("emissiveMap") or s.get("instanceEmissive") or s.get("glow"))


def palette(lv, M, names):
    """The picture (SIZE, SIZE, 3 uint8), {material: uv of its cell (engine convention, v down)}; the window atlas has
    None. Materials without a readable picture are left out."""
    img = np.full((SIZE, SIZE, 3), 128, np.uint8)
    cells, n, per = {}, 0, SIZE // CELL
    for k in sorted(names):
        st = (M[k].get("Stages") or [{}])[0]
        if k == ATLAS:
            s = small(lv, st, (SIZE, SIZE // 2))
            if s is not None:
                img[:SIZE // 2] = srgb(s)
                cells[k] = None
            continue
        if (st.get("baseColorMap") or "").endswith("/" + ASPHALT_B):
            cells[k] = ASPHALT
            continue
        if st.get("baseColorMap"):
            s = small(lv, st, (1, 1))
            if s is None:
                continue
            c = s[0, 0]
        elif st.get("baseColorFactor"):
            c = np.asarray(st["baseColorFactor"][:3])
        else:
            continue
        r, q = SIZE // 2 // CELL + n // per, n % per
        assert r < per, "perf_far: more materials than cells"
        img[r * CELL:(r + 1) * CELL, q * CELL:(q + 1) * CELL] = srgb(c)
        cells[k] = ((q + 0.5) * CELL / SIZE, (r + 0.5) * CELL / SIZE)
        n += 1
    return img, cells


def far_details(d):
    """[detail row] of the levels drawn only from FROM_M m on."""
    det = np.frombuffer(d["details"][2], "<i4").reshape(-1, 13)
    size = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    o = [int(k) for k in np.argsort(-size) if size[k] > 0]
    return [int(det[k, 2]) for a, k in zip(o, o[1:]) if d["radius"] * PIX_K / float(size[a]) >= FROM_M]


def join(d, m, cells, M):
    """Mesh m with its materials of `cells` made one. Returns the primitives saved (0: left as it is)."""
    a = cdae.mesh_arrays(m)
    names = [x["name"] for x in d["materials"]]
    prims = [(int(s), int(c), int(f) & cdae.PRIM_MATERIAL_MASK) for s, c, f in a["primitives"]]
    if sum(names[k] in cells for _, _, k in prims) < MIN_JOIN:
        return 0

    def index(name):
        if name not in names:
            d["materials"].append(dict(d["materials"][0], name=name, reflectanceMap=len(names)))
            names.append(name)
        return names.index(name)
    nv = len(a["verts"])
    col = np.full((nv, 4), 255, np.uint8) if m["colors"][0] != nv else \
        np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4)
    P, N, U, C, TM = [], [], [], [], []
    for s, c, k in prims:
        i = a["indices"][s:s + c].astype(np.int64)
        u, cc = a["tverts"][i].astype(np.float64), col[i]
        if cells.get(names[k]) == ASPHALT:
            cc, k = np.full_like(cc, 255), index(ASPHALT)
        elif names[k] in cells:
            if cells[names[k]] is None:                         # the window atlas: upper half, the repeat taken out
                t = u.reshape(-1, 3, 2)
                t = t - np.floor(t.min(1, keepdims=True) + 1e-4)
                u = np.clip(t, 0.0, 1.0).reshape(-1, 2) * (1.0, 0.5)
            else:
                u = np.tile(cells[names[k]], (len(i), 1))
            if not (M[names[k]].get("Stages") or [{}])[0].get("vertColor"):
                cc = np.full_like(cc, 255)
            k = index(NAME)
        P.append(a["verts"][i]), N.append(a["norms"][i]), U.append(u.astype(np.float32)), C.append(cc)
        TM.append(np.full(len(i) // 3, k, np.int64))
    P, N, U, C, TM = (np.concatenate(x) for x in (P, N, U, C, TM))
    key = np.concatenate([(np.concatenate([P, N, U], 1).astype("<f4") + np.float32(0)).view(np.uint8).reshape(len(P), -1),
                          C, np.repeat(TM, 3).astype("<u2").view(np.uint8).reshape(-1, 2)], 1)
    key = np.ascontiguousarray(key)
    _, first, inv = np.unique(key.view(np.dtype((np.void, key.shape[1]))).ravel(), return_index=True, return_inverse=True)
    if len(first) > cdae.MAX_MESH_VERTS:
        return 0
    T = inv.ravel().reshape(-1, 3)[:, ::-1]                     # encode_details turns the winding and v again
    UV = np.stack([U[first, 0], 1.0 - U[first, 1]], 1)
    one = cdae.decode(cdae.encode_details([(1.0, dict(positions=P[first], tris=T, tri_materials=TM, normals=N[first],
                                                     uvs=UV, colors=C[first]))], names))["meshes"]
    assert len(one) == 1 and one[0]["indices"][0] == len(T) * 3
    saved = len(prims) - one[0]["primitives"][0]
    m.update({k: v for k, v in one[0].items() if k not in ("bounds", "center", "radius", "flags", "parentMesh")})
    return saved


def far_step(root, report=None, workers=1):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_far: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    M = read_materials(lv)
    paths = [p for p in sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True))
             if re.search(SHAPES, p.replace(os.sep, "/")) and not p.endswith("_col.cdae")]
    if not paths:
        print("perf_far: no compiled building or road tiles (.cdae) in this level: nothing done", flush=True)
        return {"skipped": "no .cdae"}
    jobs, names = [], set()
    for p in paths:
        d = cdae.read(p)
        objs = np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6)
        idx = [int(ob[2] + k) for k in far_details(d) for ob in objs
               if k < ob[1] and d["meshes"][ob[2] + k]["type"] == 0]
        if idx:
            jobs.append((p, idx))
            for i in idx:
                names |= {d["materials"][int(f) & cdae.PRIM_MATERIAL_MASK]["name"]
                          for _, _, f in cdae.mesh_arrays(d["meshes"][i])["primitives"]}
    img, cells = palette(lv, M, [k for k in names if k in M and opaque(M[k])])
    st = dict(shapes_read=len(paths), shapes=0, meshes=0, primitives_before=0, primitives_after=0, vertices_before=0,
              vertices_after=0, bytes_before=0, bytes_after=0, joined=sorted(cells), kept=sorted(names - set(cells)))
    for p, idx in jobs:
        d, ch = cdae.read(p), False
        for i in idx:
            m = d["meshes"][i]
            b = m["primitives"][0], m["verts"][0]
            st["primitives_before"] += b[0]
            st["vertices_before"] += b[1]
            if join(d, m, cells, M):
                ch = True
                st["meshes"] += 1
            st["primitives_after"] += m["primitives"][0]
            st["vertices_after"] += m["verts"][0]
        if ch:
            st["shapes"] += 1
            data = cdae.encode_raw(d)
            st["bytes_before"] += os.path.getsize(p)
            st["bytes_after"] += len(data)
            _write(p, data)
    if st["shapes"]:
        buf = io.BytesIO()
        Image.fromarray(img).save(buf, "PNG")
        base = f"{lv}/art/shapes/far_blur"
        os.makedirs(base, exist_ok=True)
        _write(f"{base}/{TEX}", buf.getvalue())
        ref = f"/levels/{LEVEL_NAME}/art/shapes/far_blur/{TEX}"
        stages = {NAME: {"baseColorMap": ref, "vertColor": True}}
        asph = [M[k]["Stages"][0]["baseColorMap"] for k, c in cells.items() if c == ASPHALT]
        if asph:
            stages[ASPHALT] = {"baseColorMap": asph[0], "baseColorFactor": [ASPHALT_F] * 3 + [1.0]}
        _write(f"{base}/main.materials.json", json.dumps({k: {
            "name": k, "mapTo": k, "class": "Material", "version": 1.5, "doubleSided": k == NAME, "materialTag0": "beamng",
            "invertBackFaceNormals": k == NAME,
            "Stages": [dict(v, roughnessFactor=0.9, metallicFactor=0.0), {}, {}, {}]}
            for k, v in stages.items()}, indent=1).encode())
    st["seconds"] = round(time.time() - t0)
    _write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("perf_far:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    far_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
