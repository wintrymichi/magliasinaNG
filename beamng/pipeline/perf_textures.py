"""Smaller building atlases with the same pixels: the blank part of the picture goes, the uvs follow (v3.5).

The hand-made buildings draw their windows, signs and shutters from an atlas of 2048 or 4096 px a side, and the builders
always save the whole square: some are 98 % blank. The game keeps the blank texels in memory with all the others. This
step works on the pictures and the compiled shapes (.cdae) of a built level; only MISSING is meant to be seen:

- CROP: a picture whose used part (measured on the uvs of every triangle of every detail level, plus BORDER px) fits in
  the first half, quarter... of its height or width is cut to that size. All the maps of the materials that share it
  (colour, opacity, light, normal...) are cut alike. The uvs are multiplied by old size / new size, a power of two: that
  is exact in floating point, so every triangle reads the same texels as before, and the whole tiles the builders leave
  in the uvs (v = 128.3) stay whole. The texels do not move, so the first mipmaps and the 4x4 blocks of the compressed
  picture are the same too. Where a uv lies on the first rows or columns the filter reads round the edge: there the
  last BORDER rows of the new picture must equal those of the old one, or the next larger size is taken.
- FLAT: a page read only by triangles whose uv is one point (flat colours) becomes a small page with those colours at
  the same uvs.
- MISSING: mp_rst_concrete, the slab edge on two restaurants, was defined nowhere (drawn as "no material").
  It gets the definition of mp_cb_concrete: ristoranti.py takes these shapes from the kit of curio_bedigliora and
  renames mp_cb_ to mp_rst_, so the vertex colours were made for that picture.

Hands off (the picture stays whole, the reason is in the report): a material defined twice with different content, one
that also uses a picture of the game, a detail map or a setting not in STAGE_KEYS, maps of different sizes, a picture or
material named in any other file of the level (decals, ground cover, .dae), a vertex shared with a material that is not
cropped alike, and any axis on which a triangle spans a whole tile (the thin edge strips of case_auto and negozi_c with
uvs in metres). The atlases more than half full in height would need a new packing: not done here. The two copies of the
Caslano atlas (t_caslano_atlas.png, black under the cut-out letters, and _a.png, which carries the letter colour there)
stay two: reading the first would darken the letter edges, and one picture for both could not be cropped, so joining
them saves nothing over cropping the second.

Order: after perf_clean (it gives the materials defined twice a name each and drops the pictures nobody uses) and after
every step that makes shapes or picks colours out of the atlases by uv (perf_models, perf_far). The new pictures and
shapes are all written beside the old ones first and then renamed together. Idempotent: art/perf_textures.json marks a
level that had it. Alone: python perf_textures.py LEVELROOT [REPORT.json]
"""
import collections, glob, io, json, os, re, sys, time, uuid
import numpy as np
from PIL import Image
import cdae
from config import LEVEL_NAME

Image.MAX_IMAGE_PIXELS = None
MARK = "art/perf_textures.json"
MIN_SIDE = 1024              # px: smaller pictures are not worth a change
BORDER = 64                  # px kept round the used part: the mipmaps 0-6 read nothing new
EPS = 0.25                   # px: a uv this little under a whole tile belongs to the next one
FLAT_MIN = 64                # px, the smallest page of flat colours
MAPS = ("baseColorMap", "opacityMap", "emissiveMap", "normalMap", "roughnessMap", "metallicMap", "ambientOcclusionMap")
STAGE_KEYS = MAPS + ("baseColorFactor", "roughnessFactor", "metallicFactor", "emissiveFactor", "opacityFactor",
                     "normalMapStrength", "vertColor", "instanceEmissive", "glow", "useAnisotropic")
MISSING = {"mp_rst_concrete": ("mp_cb_concrete", "mp_no_concrete")}     # name: where the definition comes from
TEXT = (".json", ".cs", ".lua", ".js", ".html", ".txt", ".dae", ".mis", ".prefab")
DAE_FACES = re.compile(rb"<(triangles|polylist|polygons|tristrips|trifans)\b")


def local(ref):
    """Path inside the level of a picture reference, or None for one of the game."""
    ref = "/" + ref.lstrip("/")
    head = "/levels/" + LEVEL_NAME + "/"
    return ref[len(head):] if ref.startswith(head) else None


def read_materials(lv):
    """{material name in a shape: [(file, key, definition)]}"""
    out = collections.defaultdict(list)
    for p in sorted(glob.glob(f"{lv}/**/*materials.json", recursive=True)):
        with open(p, encoding="utf-8") as f:
            for k, m in json.load(f).items():
                if isinstance(m, dict) and m.get("class", "Material") == "Material":
                    out[m.get("mapTo") or m.get("name") or k].append((p, k, m))
    return out


def pictures(m):
    return {(i, k): v for i, s in enumerate(m.get("Stages") or []) for k, v in s.items() if k.endswith("Map")
            and isinstance(v, str) and v}


def families(lv, M):
    """[{materials, pictures, size, why}]: the pictures of MIN_SIDE px and more with every material that reads them and
    every other picture of those materials. why: the reason to leave the family alone."""
    size, users = {}, collections.defaultdict(set)
    for k, defs in M.items():
        for _, _, m in defs:
            for ref in pictures(m).values():
                r = local(ref)
                if r and r not in size:
                    try:
                        with Image.open(os.path.join(lv, r)) as im:
                            size[r] = im.size
                    except OSError:
                        size[r] = None
                if r:
                    users[r].add(k)
    done, out = set(), []
    for r0 in sorted(r for r, s in size.items() if s and max(s) >= MIN_SIDE):
        if r0 in done:
            continue
        pics, mats, todo, why = set(), set(), [r0], ""
        while todo:
            r = todo.pop()
            if r in pics:
                continue
            pics.add(r)
            for k in users[r] - mats:
                mats.add(k)
                for _, _, m in M[k]:
                    for ref in pictures(m).values():
                        if local(ref):
                            todo.append(local(ref))
                        else:
                            why = "a picture of the game in " + k
                    bad = {a for s in m.get("Stages") or [] for a, v in s.items() if a not in STAGE_KEYS and v}
                    if bad:
                        why = "%s in %s" % (", ".join(sorted(bad)), k)
                if len(M[k]) > 1:
                    why = "material defined twice: " + k
        done |= pics
        if not why and len({size[r] for r in pics}) > 1:
            why = "maps of different sizes"
        if not why and any(not r.lower().endswith(".png") or size[r] is None for r in pics):
            why = "not a png"
        if not why and any(s & (s - 1) for s in size[r0]):
            why = "not a power of two"
        out.append(dict(materials=sorted(mats), pictures=sorted(pics), size=size[r0], why=why,
                        lo=[9e9, 9e9], hi=[0.0, 0.0], triangles=0, shapes=0, flat=set()))
    return out


def named_elsewhere(lv, F):
    """Marks the families whose materials or pictures stand in a file that is not a materials.json."""
    words = collections.defaultdict(list)
    for f in F:
        if not f["why"]:
            for w in f["materials"] + [os.path.basename(r) for r in f["pictures"]]:
                words[w.encode()].append(f)
    for p in glob.glob(f"{lv}/**/*", recursive=True) if words else ():
        if p.endswith(("materials.json", ".forest4.json")) or not p.lower().endswith(TEXT):
            continue
        if re.fullmatch(r"perf_\w+\.json", os.path.basename(p)):        # the marker of another step: only a report
            continue
        with open(p, "rb") as f:
            if p.lower().endswith(".dae") and not DAE_FACES.search(f.read()):
                continue                                        # a Collada file without a face: it draws nothing
            f.seek(0)
            for line in f:                                      # the names are whole words between quotes or slashes
                for w in words.keys() & set(re.split(rb"[\"'/<>\s#]+", line)):
                    for g in words[w]:
                        g["why"] = "%s named in %s" % (w.decode(), os.path.relpath(p, lv))


def prims(d, m):
    a = cdae.mesh_arrays(m)
    for s, c, f in a["primitives"]:
        k = int(f) & cdae.PRIM_MATERIAL_MASK
        yield (None if int(f) & cdae.PRIM_NO_MATERIAL or k >= len(d["materials"]) else d["materials"][k]["name"],
               a["indices"][s:s + c], a["tverts"])


def candidate(f):
    """False once nothing can be gained: left alone, or read over more than half of both axes."""
    return f is not None and not f["why"] and (
        f["flat"] is not None or bool((np.asarray(f["hi"]) + BORDER <= np.asarray(f["size"]) / 2).any()))


def scan(d, by):
    """Adds the uvs of a shape to its families. Returns the materials that are used by a triangle."""
    used, seen = set(), {}
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        P = [x for x in prims(d, m) if len(x[1])]
        used |= {name for name, _, _ in P}
        if not any(candidate(by.get(name)) for name, _, _ in P):
            continue
        owner = np.full(m["verts"][0], -1, np.int32)            # a vertex of two families cannot follow both
        for k, (name, ix, tv) in enumerate(P):
            f = by.get(name)
            for o in np.unique(owner[ix]):
                g = by.get(P[o][0]) if o >= 0 else f
                if g is not f:
                    for h in (f, g):
                        if h:
                            h["why"] = h["why"] or "vertices shared with another material"
            owner[ix] = k
            if not candidate(f):
                continue
            if m["tverts"][0] != m["verts"][0] or m["tverts2"][0] or len(ix) % 3:
                f["why"] = "a second uv set or no uv"
                continue
            wh = np.asarray(f["size"], np.float64)
            t = tv[ix].astype(np.float64).reshape(-1, 3, 2)
            if not np.isfinite(t).all():
                f["why"] = "a uv that is not a number"
                continue
            t = (t - np.floor(t.min(1, keepdims=True) + EPS / wh)) * wh
            lo, hi = t.min(1), t.max(1)
            f["lo"], f["hi"] = np.minimum(f["lo"], lo.min(0)), np.maximum(f["hi"], hi.max(0))
            f["triangles"] += len(t)
            seen[id(f)] = f
            if f["flat"] is not None:
                if (hi - lo).max() > 1e-6:
                    f["flat"] = None
                else:
                    f["flat"] |= {tuple(x) for x in np.unique(t[:, 0], axis=0).tolist()}
                    if len(f["flat"]) > 1000:
                        f["flat"] = None
    for f in seen.values():
        f["shapes"] += 1
    return used


def load(lv, r):
    with Image.open(os.path.join(lv, r)) as im:
        im.load()
        return im


def rows(im, a, b, n):
    """Rows a..b-1 of a picture, first n columns, as an array."""
    return np.asarray(im.crop((0, a, n, b)))


def cols(im, a, b, n):
    return np.asarray(im.crop((a, 0, b, n)))


def new_size(lv, f):
    """The smallest power-of-two size that keeps every texel the family reads, with its border."""
    W, H = f["size"]
    ex = [min(int(np.ceil(f["hi"][k])) + BORDER, f["size"][k]) for k in (0, 1)]
    out = [1 << int(np.ceil(np.log2(max(e, BORDER * 2)))) for e in ex]
    ims = [load(lv, r) for r in f["pictures"]] if out != [W, H] else []
    if f["lo"][1] < BORDER:                                     # the filter reads over the first row: the last ones
        while out[1] < H and any((rows(i, out[1] - BORDER, out[1], ex[0]) != rows(i, H - BORDER, H, ex[0])).any()
                                 for i in ims):
            out[1] *= 2
    if f["lo"][0] < BORDER:
        while out[0] < W and any((cols(i, out[0] - BORDER, out[0], ex[1]) != cols(i, W - BORDER, W, ex[1])).any()
                                 for i in ims):
            out[0] *= 2
    return tuple(out)


def texels(im, x, y):
    """Bilinear colour of a repeated picture at the points x, y (px)."""
    A = np.asarray(im).reshape(im.size[1], im.size[0], -1)
    x, y = np.asarray(x) - 0.5, np.asarray(y) - 0.5
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = (x - i)[:, None], (y - j)[:, None]
    g = lambda p, q: A[(j + q) % A.shape[0], (i + p) % A.shape[1]].astype(np.float64)
    return (g(0, 0) * (1 - a) + g(1, 0) * a) * (1 - b) + (g(0, 1) * (1 - a) + g(1, 1) * a) * b


def flat_page(im, points):
    """The picture at the smallest size that gives the same colour at every point, or None. The compressed blocks (4x4)
    the filter reads must hold one colour each, or the compression would mix it with its neighbours."""
    P, (W, H) = np.array(sorted(points)), im.size
    if im.mode not in ("L", "RGB", "RGBA"):
        return None
    want, n, A = texels(im, P[:, 0], P[:, 1]), FLAT_MIN, np.asarray(im)
    while n < min(W, H):
        s = A[(np.arange(n) * 2 + 1) * H // (2 * n)][:, (np.arange(n) * 2 + 1) * W // (2 * n)]
        x, y = P[:, 0] * n / W, P[:, 1] * n / H
        i, j = np.floor(x - 0.5).astype(int), np.floor(y - 0.5).astype(int)
        blocks = {(q % n // 4, p % n // 4) for a, b in zip(i, j) for p in (a, a + 1) for q in (b, b + 1)}
        one = all(len(np.unique(s[4 * b:4 * b + 4, 4 * a:4 * a + 4].reshape(16, -1), axis=0)) == 1 for b, a in blocks)
        s = Image.fromarray(s)
        if one and (texels(s, x, y) == want).all():
            return s
        n *= 2
    return None


def rescale(d, scale):
    """Multiplies the uvs of the materials in scale. True when something changed."""
    ch = False
    for m in d["meshes"]:
        if m["type"] != 0:
            continue
        t = None
        for name, ix, tv in prims(d, m):
            if name in scale and len(ix):
                t = tv.copy() if t is None else t
                u = np.unique(ix)
                t[u] = tv[u] * np.asarray(scale[name], np.float32)          # powers of two: exact
        if t is not None:
            n, e, _ = m["tverts"]
            m["tverts"] = (n, e, t.astype("<f4").tobytes())
            ch = True
    return ch


def textures_step(root, report=None, workers=1):
    t0 = time.time()
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    if os.path.exists(os.path.join(lv, MARK)):
        print("perf_textures: already run on this level (%s): nothing done" % MARK, flush=True)
        return {"skipped": "already run"}
    paths = sorted(glob.glob(f"{lv}/art/**/*.cdae", recursive=True))
    if not paths:
        print("perf_textures: no compiled shapes (.cdae) in this level: nothing done", flush=True)
        return {"skipped": "no .cdae"}
    M = read_materials(lv)
    F = families(lv, M)
    named_elsewhere(lv, F)
    by = {k: f for f in F for k in f["materials"]}
    shapes, missing = {}, set()
    for p in paths:
        d = cdae.read(p)
        if not any(m["name"] in by or m["name"] in MISSING for m in d["materials"]):
            continue
        used = scan(d, by)
        shapes[p] = used
        missing |= {k for k in used if k in MISSING and k not in M}
    st = dict(shapes_read=len(paths), pictures=0, mpx_before=0.0, mpx_after=0.0, shapes=0, cropped=[], flat=[],
              defined={}, left={f["pictures"][0]: f["why"] for f in F if f["why"]})
    new = {}                                                    # {path: path of the new file}

    def put(path, data):
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        new[path] = path + ".tmp"

    def png(r, im):
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=False)
        put(os.path.join(lv, r), buf.getvalue())
    try:
        changed, scale = set(), {}
        for f in F:
            W, H = f["size"]
            if f["why"] or not f["triangles"]:
                continue
            if f["flat"] and max(W, H) > FLAT_MIN:
                small = [(r, flat_page(load(lv, r), f["flat"])) for r in f["pictures"]]
                if all(s is not None and s.size == small[0][1].size for _, s in small):
                    for r, s in small:
                        png(r, s)
                    st["flat"].append(dict(pictures=f["pictures"], old=[W, H], new=list(small[0][1].size)))
                    continue
            w, h = new_size(lv, f)
            if (w, h) == (W, H):
                continue
            for r in f["pictures"]:
                png(r, load(lv, r).crop((0, 0, w, h)))
            scale.update({k: (W / w, H / h) for k in f["materials"]})
            st["cropped"].append(dict(pictures=f["pictures"], materials=f["materials"], old=[W, H], new=[w, h],
                                      read_to=[round(float(x), 1) for x in f["hi"]], triangles=f["triangles"]))
        for p, used in shapes.items():
            if used & set(scale):
                d = cdae.read(p)
                if rescale(d, scale):
                    put(p, cdae.encode_raw(d))
                    st["shapes"] += 1
        for k in sorted(missing):
            src = next((s for s in MISSING[k] if len(M.get(s, ())) == 1), None)
            if src:
                p, _, m = M[src][0]
                here = {q for q, u in shapes.items() if k in u}
                m = dict(m, name=k, mapTo=k, persistentId=str(uuid.uuid5(uuid.NAMESPACE_URL, LEVEL_NAME + "/" + k)))
                M[k] = [(p, k, m)]
                changed.add(p)
                st["defined"][k] = dict(like=src, shapes=sorted(os.path.basename(q) for q in here))
        for p in sorted(changed):
            with open(p, encoding="utf-8") as f:
                j = json.load(f)
            j.update({key: m for defs in M.values() for q, key, m in defs if q == p})
            put(p, json.dumps(j, indent=1).encode())
        for c in st["cropped"] + st["flat"]:
            n = len(c["pictures"])
            st["pictures"] += n
            st["mpx_before"] += n * c["old"][0] * c["old"][1] / 1e6
            st["mpx_after"] += n * c["new"][0] * c["new"][1] / 1e6
        st["mpx_before"] = round(st["mpx_before"], 2)
        st["mpx_after"] = round(st["mpx_after"], 2)
        if not new:
            print("perf_textures: nothing to crop or define: nothing done", flush=True)
            return dict(st, skipped="nothing to do")
        for p, q in new.items():                                # everything is ready: rename (never into the old file)
            os.replace(q, p)
    finally:
        for q in new.values():
            if os.path.exists(q):
                os.remove(q)
    st["seconds"] = round(time.time() - t0)
    for path in [os.path.join(lv, MARK)] + ([report] if report else []):
        with open(path + ".tmp", "wb") as f:
            f.write(json.dumps(st, indent=1).encode())
        os.replace(path + ".tmp", path)
    print("perf_textures:", json.dumps(dict(st, cropped=len(st["cropped"]), flat=len(st["flat"]))), flush=True)
    return st


if __name__ == "__main__":
    textures_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
