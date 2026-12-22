"""Edge strips of the shutters read one white texel, and the last single street objects become forest items (v3.5).

Two small repairs on a built level that the later steps gain from:

- STRIPS: the shutters of the houses are boxes 3 cm deep. Their front shows the louvres of the atlas; the four thin sides
  got uvs in metres (pura_cantonale.box3 without uvs), so on an atlas they read a slice through whatever lies there:
  windows, shelves, signs. Most of it is blank white, which the vertex colour paints in the colour of the shutter; about a
  tenth of their area (a third on the shops of Caslano) was a piece of a picture. Now every corner of such a side has the
  uv of ONE white texel, in the first rows of the picture, so the whole side has the colour of its shutter. This is meant
  to be seen, on strips 3 cm wide. A uv without a slope is read from the sharpest mipmap, so nothing bleeds in from far.
  A strip is known by its uvs: the uv triangle has the size of the triangle in metres (within ISO m) and a side of THIN m
  at most; a picture of an atlas is never drawn at one whole atlas per metre. Only opaque materials with vertex colours
  on a *_atlas.png, without lights or cut-outs; a strip that shares a corner with another triangle stays as it is.
  These uvs were also why perf_textures.py could not crop the pages of case_auto and negozi_c: they ran over whole tiles
  and over the last rows. It does so afterwards by its own rules; no picture is changed here.
- PROPS: the street objects written after forest_props ran (chairs and tables of the restaurants, lamps, planters...) are
  still objects of their own. forest_props.py runs again on a copy of the few files it needs and the files it changed are
  renamed into the level. Same model, place (1 mm), turn and scale; the collision is the model's own mesh instead of the
  visible one, as for the 18,000 moved before. A stretched lamp stays. Lights are not touched, and perf_settings finds
  lamps in both places.

Not done: packing the seven atlases that are a little over half full into 2048 rows. A denser packing changes the
neighbours of the cells, and with the room there is the mipmaps from the second to the fourth on would no longer be the
same.

Runs after perf_trim and before perf_models, perf_distance, perf_textures (which crops the pages), perf_settings and
perf_stream. It reads one shape at a time. Idempotent: art/perf_edges.json marks a level that had it. Alone: python
perf_edges.py LEVELROOT [REPORT.json]
"""
import glob, json, os, re, shutil, sys, tempfile, time
import numpy as np
from PIL import Image
import cdae
import forest_props
from config import LEVEL_NAME

Image.MAX_IMAGE_PIXELS = None
MARK = "art/perf_edges.json"
ATLAS = re.compile(r"_atlas\.png$")
SKIP = re.compile(r"/(terrain_skin|roads|walls|trees|vineyards)/|/bld_[^/]*$")      # never on such an atlas, and large
THIN = 0.035                 # m, the depth of a shutter (0.03)
ISO = 0.003                  # m between a side of the triangle and the same side in the uvs
BORDER = 64                  # px of white on every side of the texel (perf_textures.BORDER)


def local(ref):
    head = "/levels/" + LEVEL_NAME + "/"
    ref = "/" + str(ref or "").lstrip("/")
    return ref[len(head):] if ref.startswith(head) else None


def stem(r):
    """Name for the report: perf_textures leaves a picture (or material) alone that any .json of the level names."""
    return os.path.basename(r).rsplit(".", 1)[0]


def pages(lv):
    """{material: picture} of the materials whose strips may be painted white."""
    out, bad = {}, set()
    for p in sorted(glob.glob(f"{lv}/**/*materials.json", recursive=True)):
        with open(p, encoding="utf-8") as f:
            for k, m in json.load(f).items():
                if not isinstance(m, dict) or m.get("class", "Material") != "Material":
                    continue
                k = m.get("mapTo") or m.get("name") or k
                st = [s for s in m.get("Stages") or [] if s]
                s = st[0] if st else {}
                r = local(s.get("baseColorMap"))
                other = [a for a, v in s.items() if a.endswith("Map") and v and a != "baseColorMap"]
                if len(st) != 1 or not r or not ATLAS.search(r) or other or not s.get("vertColor") or \
                        m.get("translucent") or m.get("alphaTest") or s.get("glow") or s.get("instanceEmissive") or \
                        out.get(k, r) != r:
                    bad.add(k)
                else:
                    out[k] = r
    return {k: r for k, r in out.items() if k not in bad}


def white_texel(path):
    """uv (v down) of a point with BORDER px of white on every side, as high and then as far left as there is one;
    None without one."""
    with Image.open(path) as im:
        W, H = im.size
        if W % (2 * BORDER) or H % (2 * BORDER):
            return None
        a = np.asarray(im.convert("RGB"))
    w = np.concatenate([(a[y:y + BORDER] == 255).all(2).all(0).reshape(-1, BORDER).all(1)[None]
                        for y in range(0, H, BORDER)])          # whole blocks: the point is a corner of four
    k = np.argwhere(w[:-1, :-1] & w[1:, :-1] & w[:-1, 1:] & w[1:, 1:])
    return ((int(k[0, 1]) + 1) * BORDER / W, (int(k[0, 0]) + 1) * BORDER / H) if len(k) else None


def strips(V, U):
    """bool per triangle: V (n, 3, 3) m, U (n, 3, 2)."""
    a = np.linalg.norm(V - np.roll(V, 1, 1), axis=2)
    b = np.linalg.norm(U - np.roll(U, 1, 1), axis=2)
    return (np.abs(a - b) < ISO).all(1) & (a.min(1) <= THIN) & (a.max(1) > ISO)


def find(d, page):
    """[(mesh number, material, vertices of its strips, triangles, triangles left for a shared corner)]"""
    out = []
    for i, m in enumerate(d["meshes"]):
        if m["type"] != 0 or not m["verts"][0] or m["tverts"][0] != m["verts"][0]:
            continue
        a, free, T, K = cdae.mesh_arrays(m), np.ones(m["verts"][0], bool), [], []
        for s, c, f in a["primitives"]:
            ix = a["indices"][s:s + c].reshape(-1, 3)
            k = int(f) & cdae.PRIM_MATERIAL_MASK
            q = np.zeros(len(ix), bool)
            if k < len(d["materials"]) and d["materials"][k]["name"] in page:
                q = strips(a["verts"][ix].astype(np.float64), a["tverts"][ix].astype(np.float64))
            free[ix[~q]] = False
            T.append(ix[q]), K.append(np.full(int(q.sum()), k))
        T, K = np.concatenate(T or [np.zeros((0, 3), int)]), np.concatenate(K or [[]])
        ok = np.ones(len(T), bool)
        while (ok & ~free[T].all(1)).any():                     # a strip left as it is keeps all its corners
            ok &= free[T].all(1)
            free[T[~ok]] = False
        for k in np.unique(K):
            q = K == k
            out.append((i, d["materials"][int(k)]["name"], np.unique(T[ok & q]), int((ok & q).sum()), int((~ok & q).sum())))
    return out


def edge_strips(lv, st):
    page = pages(lv)
    uv, keys = {}, [k.encode() for k in page]
    st.update(shapes=0, triangles=0, shared_left=0, no_white=[], pictures={})
    for p in sorted(glob.glob(f"{lv}/art/shapes/**/*.cdae", recursive=True)) if page else ():
        if SKIP.search(p.replace(os.sep, "/")):
            continue
        with open(p, "rb") as f:
            data = f.read()
        if not any(k in data for k in keys):
            continue
        d, new = cdae.decode(data), {}
        for i, name, v, n, left in find(d, page):
            st["shared_left"] += left
            r = page[name]
            if not n:
                continue
            if r not in uv:
                uv[r] = white_texel(os.path.join(lv, r)) if os.path.exists(os.path.join(lv, r)) else None
            if uv[r] is None:
                if stem(r) not in st["no_white"]:
                    st["no_white"].append(stem(r))
                continue
            t = new.setdefault(i, cdae.mesh_arrays(d["meshes"][i])["tverts"].copy())
            t[v] = uv[r]
            st["triangles"] += n
            e = st["pictures"].setdefault(stem(r), dict(uv=list(uv[r]), triangles=0))
            e["triangles"] += n
        for i, t in new.items():
            n, size, _ = d["meshes"][i]["tverts"]
            d["meshes"][i]["tverts"] = (n, size, t.astype("<f4").tobytes())
        if new:
            _write(p, cdae.encode_raw(d))
            st["shapes"] += 1


def props(lv, st):
    """forest_props on a copy of the files it reads: its own writer compares every file of the level it is given."""
    st.update(moved={}, groups={}, moved_total=0)
    pre = f"levels/{LEVEL_NAME}/"
    src = glob.glob(f"{lv}/{forest_props.GROUPS}**/items.level.json", recursive=True)
    n = 0
    for p in src:
        with open(p, encoding="utf-8") as f:
            n += sum(forest_props.movable(json.loads(line), pre[:-1]) is not None for line in f if '"TSStatic"' in line)
    if not n:
        return
    src += glob.glob(f"{lv}/forest/{forest_props.PREFIX}*.forest4.json")
    src += [p for p in [f"{lv}/art/forest/managedItemData.json"] if os.path.exists(p)]
    with tempfile.TemporaryDirectory(prefix=".perf_edges_", dir=lv) as tmp:
        for p in src:
            q = os.path.join(tmp, pre, os.path.relpath(p, lv))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copyfile(p, q)
        rep = forest_props.forest_props_step(tmp)
        assert rep["moved_total"] == n, "perf_edges: %d street objects moved, not %d" % (rep["moved_total"], n)
        new = []
        for dp, _, fs in os.walk(os.path.join(tmp, "levels")):
            for f in fs:
                q = os.path.join(dp, f)
                p = os.path.join(lv, os.path.relpath(q, os.path.join(tmp, pre)))
                with open(q, "rb") as h:
                    data = h.read()
                if os.path.exists(p) and os.path.getsize(p) == len(data):
                    with open(p, "rb") as h:
                        if h.read() == data:
                            continue
                new.append((p, data))
        new.sort(key=lambda x: "/forest/" not in x[0].replace(os.sep, "/"))             # never in neither place
        for p, data in new:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _write(p, data)
    st.update(moved=rep["moved"], groups=rep["groups"], moved_total=n)


def edges_step(root, report=None, workers=1):
    """workers is not used: a few seconds."""
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_edges: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    st = dict(strips={}, props={})
    edge_strips(lv, st["strips"])
    props(lv, st["props"])
    if not st["strips"]["triangles"] and not st["props"]["moved_total"]:
        print("perf_edges: no edge strips on an atlas and no single street objects: nothing done", flush=True)
        return dict(st, skipped="nothing to do")
    st["seconds"] = round(time.time() - t0)
    _write(os.path.join(lv, MARK), json.dumps(st, indent=1).encode())
    print("perf_edges:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


if __name__ == "__main__":
    edges_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
