"""The shop signs of a finished level drawn again with the invented chains of marchi.py (2026-12-31).

Up to v3.8 a chain had a parody of its name in its own colours. A whole build draws the new signs itself; this step does it for a level
that is built already, without moving a shop: it knows the old drawings (signs_before.py), finds them in the pictures of the shop
fronts, the chain stores and the petrol stations, and puts the new ones in their place. The signs of places of their own stay.

- the sign pages of shopfronts.py (props/shopfronts): new pages, each picture once and packed closely: up to v3.8 every page was two
  thirds empty (Lugano: 45 pages of 2048 x 2048). The faces get the new texture coordinates and pages;
- the page of the props (names on canopies, umbrellas, flags, the post box): in place;
- the plain colours of a chain on both (the sides of its boards, the band of a big store);
- the atlas of catene.py: in place, and the colour of the fascia in its shapes.
In a Ticino zone pictures and materials carry the hash of their content (zone_names.py), so what changes gets a new name.
A second run finds no old sign and changes nothing.
"""
import hashlib, io, json, os, re, time, types, uuid
import numpy as np
from PIL import Image
import bng
import catene
import cdae
import level_shapes as ls
import marchi
import optimize_level
import shopfronts as sf
import signs_before as old
from config import LEVEL_NAME

SURE = 1.0              # mean difference (of 255) up to which a cut-out is the old drawing: the same drawing gives 0
PAD = 4                 # px round each picture (mipmaps)
PAGE = 2048
SCALE = 0.75            # of the signs' pictures: 128 px for a board 0.65 m high was twice what the walls round it have
PACKED = "t_shop_names" # the pages this step made (t_shop_signs: those of shopfronts.py, never made smaller twice)
PROP = re.compile(r"^mp_shop_(props|glass)")
SIGN = re.compile(r"^mp_shop_(sign|board)(\d+)$")


def _place(brand, kind, title, sub, colours, font, logo):
    return types.SimpleNamespace(brand=brand, kind=kind, title=title[:34], sub=sub, colours=colours, font=font, logo=logo)


def _own(kind, title, colours):
    """A place without a row in BRANDS, as shopfronts.Place makes it."""
    st = sf.STYLES[kind]
    sub = "" if any(w in title.lower() for w in sf.STYLE_SUB.get(kind, ())) or not st[3] else st[3]
    return _place(None, kind, title, sub, colours, st[1], st[2])


def pairs():
    """[(the place as it was, as it is today)] of every chain."""
    out = []
    for k, b in old.BRANDS.items():
        n = sf.BRANDS[k]
        kind = {"posta": "post"}.get(k, "shop")
        out.append((_place(k, kind, b[1], b[2], b[3:6], b[6], b[7]), _place(k, kind, n[1], n[2], n[3:6], n[6], n[7])))
    for kind, names in old.CHAINS.items():
        for title, name in names:
            new = marchi.chain_name(name, kind)
            out += [(_own(kind, title, c), _own(kind, new, c)) for c in sf.STYLES[kind][0]]
    c = sf.STYLES["bank"][0][0]
    out.append((_own("bank", "Banca Popolare", c), _own("bank", sf.STYLES["bank"][4][0], c)))
    return out


# (board, letters, accent) of the styles whose letters are hard to read
DIM = [row for st in sf.STYLES.values() for row in st[0] if sf.board_ink(*row) != tuple(row[1])]


def _near(a, b, d=6):
    return max(abs(int(x) - int(y)) for x, y in zip(a, b)) <= d


def _small(img):
    """The picture at an eighth of its size: enough to tell most signs apart."""
    return np.asarray(img.resize((max(img.size[0] // 8, 4), max(img.size[1] // 8, 4)), Image.BOX), np.int16)


class Known:
    """The old drawings: new(img) gives today's picture for a cut-out that is one of them, None for any other."""

    def __init__(self):
        self.pairs = pairs()
        self.cache, self.small = {}, {}
        self.used = {}                       # old colour -> new colour of the chains found
        self.names = []

    def drawings(self, w, h, at):
        """[(old drawing, new drawing, old place, new place)] as functions, of the size w x h, that have the colour `at` in the corner."""
        for a, b in self.pairs:
            if not _near(a.colours[0], at):
                continue
            if (w, h) == (96, 96):
                yield (lambda: self.projecting(a, old)), (lambda: self.projecting(b, sf)), a, b
            elif (w, h) == (64, 108):
                yield (lambda: self.blade(a, old)), (lambda: self.blade(b, sf)), a, b
            else:
                yield (lambda: old.sign_image(a, w, h)), (lambda: sf.sign_image(b, w, h)), a, b

    def prints(self, w, h, at):
        """The same for the props' page."""
        for a, b in self.pairs:
            if not _near(a.colours[0], at):
                continue
            if h == 320 and w == 64:
                yield (lambda: sf.band_image(a, 320, 64, 1).rotate(90, expand=True)), (
                    lambda: sf.band_image(b, 320, 64, 1).rotate(90, expand=True)), a, b
            elif h in (40, 48):
                for n in range(1, 5 if w == 512 else 2):
                    yield (lambda: sf.band_image(a, w, h, n)), (lambda: sf.band_image(b, w, h, n)), a, b
        if (w, h) == (256, 40):
            for was, now in ((old.COFFEE, sf.COFFEE), (old.BEER, sf.BEER), (old.GELATO, sf.GELATO)):
                for p, q in zip(was, now):
                    if _near(p[1], at):
                        yield (lambda: self.umbrella(p)), (lambda: self.umbrella(q)), None, None
        if (w, h) == (96, 64) and _near(old.POST[0], at):
            yield old.post_box_image, sf.post_box_image, None, None

    @staticmethod
    def projecting(p, mod):
        img = sf.Sketch(96, 96, p.colours[0])
        bg, fg, ac = p.colours
        if mod is old and (p.logo == "fork" or p.kind == "post"):
            old.fork_logo(img, (8, 6, 88, 66), ac, (255, 255, 255))
            img.text("LA PASTA" if p.kind == "post" else p.title, (6, 70, 90, 90), "sans", fg)
        elif p.logo:
            mod.icon(img, p.logo, (14, 8, 82, 64), ac, bg)
            img.text(p.title, (6, 70, 90, 90), p.font, fg)
        else:
            img.text(p.title, (6, 20, 90, 76), p.font, fg)
        return img.done()

    @staticmethod
    def blade(p, mod):
        bg, fg, ac = p.colours
        img = sf.Sketch(64, 108, bg)
        mod.icon(img, p.logo or "cup", (8, 6, 56, 54), ac, bg)
        img.text(sf.STYLES[p.kind][3] if not p.brand else p.title, (4, 62, 60, 98), "sans", fg)
        return img.done()

    @staticmethod
    def umbrella(row):
        name, c1, _, letters = row
        img = sf.Sketch(256, 40, c1)
        img.text(name, (10, 5, 246, 35), "sans", letters)
        return img.done()

    def new(self, img, which="drawings"):
        a = np.asarray(img, np.int16)
        key = (which, a.shape, a.tobytes())
        if key in self.cache:
            return self.cache[key]
        best = None
        small = _small(img)
        for n, (was, now, p, q) in enumerate(getattr(self, which)(img.size[0], img.size[1], a[1, 1])):
            k = (which, img.size, tuple(int(v) // 13 for v in a[1, 1]), id(p) if p is not None else n, n)
            if k not in self.small:
                self.small[k] = _small(was())
            if np.abs(self.small[k] - small).mean() > 3 * SURE:
                continue
            d = float(np.abs(np.asarray(was(), np.int16) - a).mean())
            if d < SURE and (best is None or d < best[0]):
                best = (d, now(), p, q)
                if d == 0:
                    break
        if best is None:
            self.cache[key] = None
            return None
        _, out, p, q = best
        if p is not None and out.tobytes() != img.tobytes():
            self.names.append((p.title, q.title))
            white = sum(p.colours[0]) > 690
            self.used[tuple(p.colours[2 if white else 0])] = tuple(q.colours[0])
        self.cache[key] = out if np.asarray(out).tobytes() != np.asarray(img).tobytes() else None
        return self.cache[key]

    def lifted(self, img):
        """The board of any shop whose letters one cannot read on it (shopfronts.board_ink), with the letters in a colour that can be; None for
        the others. The names are not known here: every pixel is split into board, letters and accent, and the letters get the new colour."""
        a = np.asarray(img, float)
        for bg, fg, ac in DIM:
            new = sf.board_ink(bg, fg, ac)
            if not _near(bg, a[1, 1], 3) or (np.abs(a - fg).max(2) <= 6).mean() < 0.003:
                continue
            B = np.array([fg, ac], float) - bg
            k = np.clip((a - bg).reshape(-1, 3) @ np.linalg.pinv(B), 0, 1)
            k[:, 1] = np.minimum(k[:, 1], 1 - k[:, 0])
            out = np.array(bg, float) + k @ (np.array([new, ac], float) - bg)
            return Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8).reshape(a.shape))
        return None

    def colour(self, c):
        """The new colour of a plain patch that has a chain's old one, else the same."""
        own = {tuple(int(v) for v in x) for st in sf.STYLES.values() for row in st[0] for x in row}
        for a, b in self.used.items():
            if _near(a, c, 2) and a not in own:
                return b
        return tuple(int(v) for v in c)


# ---------------------------------------------------------------- the faces and their rectangles
class Faces:
    """The textured faces of a group's shapes: for every material (plain name) the triangles' texture coordinates."""

    def __init__(self, zi, folder):
        self.zi = zi
        self.files = sorted(n for n in zi.NameToInfo if n.startswith(folder + "/") and n.endswith((".cdae", ".dae")))
        self.docs = {}

    def triangles(self):
        """(file, mesh index, first index, material name, uv (k, 3, 2)) of every run of triangles."""
        for f in self.files:
            if f.endswith(".cdae"):
                d = self.docs.get(f)
                if d is None:
                    d = self.docs[f] = cdae.decode(self.zi.read(f))
                for i, m in enumerate(d["meshes"]):
                    if m["type"] != 0 or not m["verts"][0]:
                        continue
                    a = cdae.mesh_arrays(m)
                    for s, c, k in a["primitives"]:
                        yield f, i, int(s), d["materials"][int(k) & cdae.PRIM_MATERIAL_MASK]["name"], \
                            a["tverts"][a["indices"][s:s + c]].reshape(-1, 3, 2)
            else:
                _, _, U, _, parts, _ = optimize_level.parse(self.zi.read(f).decode("utf-8"))
                for i, (mat, ix) in enumerate(parts):
                    yield f, i, 0, mat, U[ix[:, 2]].reshape(-1, 3, 2) * (1, -1) + (0, 1)


def rectangles(uvs, W, H, half=0.5):
    """The pictures the faces cut out of a page: [(x0, y0, x1, y1)] px, whole ones only; a point is a patch of colour (24 x 24).
    half: how far inside the picture's edge the faces stay (shopfronts.Atlas half a pixel, catene.Atlas nothing). perf_* steps move
    texture coordinates by whole pages."""
    P = np.concatenate(uvs)
    P = (P - np.floor(P.min(1) + 1e-4)[:, None]) * (W, H)
    lo, hi = P.min(1), P.max(1)
    pt = (hi - lo).max(1) < 0.6
    R = np.c_[np.round(lo - half), np.round(hi + half)].astype(int)
    c = np.round(lo[pt]).astype(int)
    R[pt] = np.c_[c - 12, c + 12]
    out = []
    for r in sorted({tuple(r) for r in R}, key=lambda r: ((r[0] - r[2]) * (r[3] - r[1]), r)):
        if not any(q[0] - 1 <= r[0] and q[1] - 1 <= r[1] and q[2] + 1 >= r[2] and q[3] + 1 >= r[3] for q in out):
            out.append(tuple(int(v) for v in r))
    return out


def inside(rects, uv, W, H):
    """The rectangle (index) each triangle lies in, -1 for none."""
    P = uv * (W, H)
    lo, hi = P.min(1), P.max(1)
    out = np.full(len(uv), -1)
    for i, r in enumerate(rects):
        ok = (lo[:, 0] >= r[0] - 1) & (lo[:, 1] >= r[1] - 1) & (hi[:, 0] <= r[2] + 1) & (hi[:, 1] <= r[3] + 1)
        out[ok & (out < 0)] = i
    return out


def pack(sizes, W=PAGE, H=PAGE):
    """[(page, x, y)] of the boxes (w, h, with their border) and the pages' heights: rows of one height, the widest first."""
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0], i))
    at, rows, tops = [None] * len(sizes), [], []
    for i in order:
        w, h = (int(-(-v // 4) * 4) for v in sizes[i])
        fit = [r for r in rows if r[2] >= h and r[2] <= h * 1.35 and r[3] + w <= W]
        if fit:
            r = min(fit, key=lambda r: (r[2] - h, W - r[3] - w))
        else:
            p = next((p for p, t in enumerate(tops) if t + h <= H), None)
            if p is None:
                p = len(tops)
                tops.append(0)
            r = [p, tops[p], h, 0]
            rows.append(r)
            tops[p] += h
        at[i] = (r[0], r[3], r[1])
        r[3] += w
    return at, [1 << int(np.ceil(np.log2(max(t, 64)))) for t in tops]


def _paste(page, img, x, y):
    """The picture at (x, y) with its edges spread into the border, as shopfronts.Atlas does."""
    w, h = img.size
    page.paste(img.resize((w + 2 * PAD, h + 2 * PAD), Image.NEAREST), (x - PAD, y - PAD))
    page.paste(img, (x, y))


def _crop(img, r):
    """The rectangle of the page; what lies past its edge (a sign as wide as the page) repeats the last pixels."""
    q = (max(r[0], 0), max(r[1], 0), min(r[2], img.size[0]), min(r[3], img.size[1]))
    if q == tuple(r):
        return img.crop(r)
    a = np.asarray(img.crop(q))
    return Image.fromarray(np.pad(a, ((q[1] - r[1], r[3] - q[3]), (q[0] - r[0], r[2] - q[2]), (0, 0)), "edge"))


def _part(known, img, r):
    """The new picture for a sign that a later step cut (a wall or a roof in front of it): the faces show a part of its drawing, so the
    whole one is looked for round it. shopfronts.sign_texture: 128 or 256 px high, 32 k px wide."""
    w, h = r[2] - r[0], r[3] - r[1]
    if w < 48 or h < 48 or (w % 32 == 0 and h in (128, 256)):
        return None
    H = 128 if h <= 128 else 256
    ys = {r[1], r[3] - H} if h != H else {r[1]}
    for y in sorted(ys):
        for W in range(max(32 * -(-w // 32), 2 * H), 8 * H + 1, 32):
            for x in {r[0], r[2] - W}:
                if x < 0 or y < 0 or x + W > img.size[0] or y + H > img.size[1]:
                    continue
                new = known.new(img.crop((x, y, x + W, y + H)))
                if new is not None:
                    return new.crop((r[0] - x, r[1] - y, r[2] - x, r[3] - y))
    return None


def _png(img):
    b = io.BytesIO()
    img.save(b, "PNG", optimize=True)
    return b.getvalue()


def _picture(zi, lv, m):
    n = m["Stages"][0].get("baseColorMap", "").lstrip("/")
    return n if n in zi.NameToInfo else None


def _materials(zi, folder):
    """(file, {name: material}) of the group."""
    f = [n for n in zi.NameToInfo if n.startswith(folder + "/") and n.endswith("materials.json")]
    return (f[0], json.loads(zi.read(f[0]))) if len(f) == 1 else (None, {})


def _named(base, data, hashed):
    """The picture's file name, with the hash of its content where the level's names have one (zone_names.py)."""
    stem, dot, ext = base.partition(".")
    return f"{stem.partition('__')[0]}__{hashlib.sha1(data).hexdigest()[:8]}{dot}{ext}" if hashed else base


def _material(m, name, pic):
    m = json.loads(json.dumps(m))
    if name != m["name"]:                        # several pages come from one: two materials must not share the id
        m["persistentId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, pic + "/" + name))
    m["name"] = m["mapTo"] = name
    for st in m["Stages"]:
        for k, v in st.items():
            if k.endswith("Map"):
                st[k] = "/" + pic
    return m


# ---------------------------------------------------------------- the shop fronts
def shops(zi, lv, known, out, rep):
    """The pages and shapes of shopfronts.py. out: {file: bytes or None}."""
    folder = f"{lv}/{sf.D}"
    mf, M = _materials(zi, folder)
    if mf is None:
        return
    F = Faces(zi, folder)
    runs = [(f, i, s, mat, uv) for f, i, s, mat, uv in F.triangles() if mat in M]
    pics = {m: _picture(zi, lv, M[m]) for m in M}
    pages = {}
    for f, i, s, mat, uv in runs:
        if SIGN.match(ls.plain(mat)) or PROP.match(ls.plain(mat)):
            pages.setdefault((pics[mat], bool(SIGN.match(ls.plain(mat)))), []).append(uv)
    load = {p: Image.open(io.BytesIO(zi.read(p))).convert("RGB") for p, _ in pages}
    sign_old = sorted(p for p, s in pages if s)
    small = {p for p in sign_old if os.path.basename(p).startswith(PACKED)}
    cells, where = [], {}                       # the pictures of the new sign pages; (page, rectangle) -> its picture
    rects, fresh, patches = {}, {}, []
    content = {}
    for (p, is_sign), uvs in sorted(pages.items()):
        img = load[p]
        rects[p] = R = rectangles(uvs, *img.size)
        for j, r in enumerate(R):
            cut = _crop(img, r)
            if cut.size == (24, 24) or min(cut.size) <= 2:       # a plain colour, or the edge of a board whose front is gone
                patches.append((p, is_sign, j, cut.getpixel((cut.size[0] // 2, cut.size[1] // 2))))
                continue
            new = known.new(cut, "drawings") or (_part(known, img, r) if p not in small else None) if is_sign else known.new(cut, "prints")
            rep["signs" if is_sign else "prints"] += new is not None
            if new is None and (new := known.lifted(cut)) is not None:
                rep["lifted"] += 1
            if is_sign:
                pic = new or cut
                k = content.setdefault((pic.size, pic.tobytes()), len(cells))
                if k == len(cells):
                    cells.append(pic if p in small or pic.size[1] < 128 else
                                 pic.resize(tuple(int(round(v * SCALE)) for v in pic.size), Image.LANCZOS))
                where[p, j] = k
            elif new is not None:
                fresh.setdefault(p, []).append((r, new))
    for p, is_sign, j, c in patches:            # after the signs: only now the chains of this level are known
        n = known.colour(c)
        rep["patches"] += n != tuple(c)
        if is_sign:
            k = content.setdefault(n, len(cells))
            if k == len(cells):
                cells.append(Image.new("RGB", (8, 8), n))
            where[p, j] = k
        elif n != tuple(c):
            r = rects[p][j]
            fresh.setdefault(p, []).append((r, Image.new("RGB", (r[2] - r[0], r[3] - r[1]), n)))
    rep["pages_before"] += len(sign_old)
    at, heights = pack([(c.size[0] + 2 * PAD, c.size[1] + 2 * PAD) for c in cells])
    area = sum(load[p].size[0] * load[p].size[1] for p in sign_old)
    rep["pixels_before"] += area
    if not (rep["signs"] or rep["lifted"] or rep["prints"] or rep["patches"]) and PAGE * sum(heights) >= area:
        rep["pages_after"] += len(sign_old)
        rep["pixels_after"] += area
        return
    hashed = any("__" in m for m in M)
    keep = {m: M[m] for m in M if not SIGN.match(ls.plain(m))}
    rename, moved = {}, {}
    # the props' page in place, with only what the faces show: an umbrella that is gone leaves no name behind
    for p, todo in fresh.items():
        img = Image.new("RGB", load[p].size, (120, 120, 120))
        for r in rects[p]:
            _paste(img, load[p].crop(r), r[0], r[1])
        for r, new in todo:
            _paste(img, new, r[0], r[1])
        data = _png(img)
        name = f"{folder}/{_named(os.path.basename(p), data, hashed)}"
        out.setdefault(p, None)
        out[name] = data
        for m in [m for m in keep if pics.get(m) == p]:
            n = f"{ls.plain(m)}__{name.rpartition('__')[2][:8]}" if hashed else m
            keep[n] = _material(keep.pop(m), n, name)
            rename[m] = n
    # the sign pages anew
    sheets = [Image.new("RGB", (PAGE, h), (90, 90, 90)) for h in heights]
    for c, (q, x, y) in zip(cells, at):
        _paste(sheets[q], c, x + PAD, y + PAD)
    rep["pages_after"] += len(sheets)
    rep["pixels_after"] += sum(s.size[0] * s.size[1] for s in sheets)
    like = {k: next(M[m] for m in sorted(M) if (g := SIGN.match(ls.plain(m))) and g.group(1) == k)
            for k in {SIGN.match(ls.plain(m)).group(1) for m in M if SIGN.match(ls.plain(m))}}
    names = {}
    for p in sign_old:
        out[p] = None
    for q, s in enumerate(sheets):
        data = _png(s)
        name = f"{folder}/{_named(f'{PACKED}{q}.color.png', data, hashed)}"
        out[name] = data
        for k in like:
            n = f"mp_shop_{k}{q}" + (f"__{name.rpartition('__')[2][:8]}" if hashed else "")
            names[k, q] = n
            keep[n] = _material(like[k], n, name)
    # the faces
    for f, i, s, mat, uv in runs:
        g = SIGN.match(ls.plain(mat))
        if not g:
            continue
        p = pics[mat]
        W, H = load[p].size
        j = inside(rects[p], uv, W, H)
        if (j < 0).any():
            raise ValueError(f"sign_names: {f}: a face lies in no picture of {p}")
        ks = np.array([where[p, x] for x in j])
        q = np.array([at[k][0] for k in ks])
        P = uv * (W, H)
        point = np.array([cells[k].size == (8, 8) for k in ks])
        for t in range(len(ks)):
            r, (_, x, y) = rects[p][j[t]], at[ks[t]]
            P[t] = (x + PAD + 4, y + PAD + 4) if point[t] else \
                (P[t] - r[:2]) * np.divide(cells[ks[t]].size, (r[2] - r[0], r[3] - r[1])) + (x + PAD, y + PAD)
        P /= np.c_[np.full(len(q), PAGE), np.array(heights)[q]][:, None]
        moved[f, i, s] = (P, [names[g.group(1), v] for v in q])
    used = set()
    # a shape may list a sign page that none of its faces shows any more: such a line must not name a material that is gone
    gone = {m: names[SIGN.match(ls.plain(m)).group(1), 0] for m in M if SIGN.match(ls.plain(m)) and m not in names.values() and sheets}
    for f in F.files:
        if not f.endswith(".cdae") and not any(r[0] == f for r in runs) and b"<triangles" not in (data := zi.read(f)):
            new = data                            # an empty shape, left as it is by compile_shapes: its list of materials only
            for m, n in {**gone, **rename}.items():
                new = re.sub(rb"(?<![\w])" + re.escape(m.encode()) + rb"(?![0-9A-Za-z_])", n.encode(), new)
            used |= {m.decode() for m in re.findall(rb'<material id="[^"]*" name="([^"]+)"', new)}
            if new != data:
                out[f] = new
            continue
        if not f.endswith(".cdae"):
            raise ValueError(f"sign_names: {f} is not compiled: run the step after compile_shapes")
        data, seen = _rewrite(F.docs[f], {k[1:]: v for k, v in moved.items() if k[0] == f}, rename, gone)
        used |= seen
        if data is not None:
            out[f] = data
    keep = {n: m for n, m in keep.items() if n in used or n not in names.values()}
    out[mf] = (json.dumps(keep, indent=1) + "\n").encode("utf-8")


def _rewrite(d, moved, rename, gone=None):
    """(the compiled shape with new texture coordinates and materials, the materials it uses). moved: {(mesh, first index):
    (uv (k, 3, 2), [material of each triangle])}. gone: {material that is no more: one that stands in for it where no face shows it}."""
    mats = [rename.get(m["name"], m["name"]) for m in d["materials"]]
    hit = any(a != m["name"] for a, m in zip(mats, d["materials"]))
    first = {}
    for i, m in enumerate(d["meshes"]):
        mine = {s: v for (j, s), v in moved.items() if j == i}
        if not mine:
            continue
        a = cdae.mesh_arrays(m)
        I, uv = a["indices"].copy(), a["tverts"].copy()
        val = uv[I].copy()
        rows = []
        for s, c, k in a["primitives"]:
            if int(s) not in mine:
                rows.append((s, c, k))
                continue
            was = int(k) & cdae.PRIM_MATERIAL_MASK
            P, to = mine[int(s)]
            to = np.array(to)
            o = np.argsort(to, kind="stable")
            I[s:s + c] = I[s:s + c].reshape(-1, 3)[o].ravel()
            val[s:s + c] = P[o].reshape(-1, 2)
            at = int(s)
            for n in sorted(set(to)):
                if n not in mats:
                    if was in first:                     # one more page for this shape: a copy of its material
                        d["materials"].append(dict(d["materials"][was]))
                        if d["materials"][was]["reflectanceMap"] == was:
                            d["materials"][-1]["reflectanceMap"] = len(mats)
                        mats.append(n)
                    else:
                        mats[was] = n
                        first[was] = n
                w = int((to == n).sum()) * 3
                rows.append((at, w, int(k) & ~cdae.PRIM_MATERIAL_MASK | mats.index(n)))
                at += w
        m["primitives"] = (len(rows), m["primitives"][1], np.array(rows, "<i4").tobytes())
        nv = m["verts"][0]
        val = val.astype("<f4")
        uv = uv.astype("<f4")
        uv[I] = val
        bad = np.flatnonzero((uv[I] != val).any(1))      # faces that need a vertex with other texture coordinates
        if len(bad):
            key = np.empty(len(bad), [("i", "<u4"), ("u", "<u4"), ("v", "<u4")])
            key["i"], key["u"], key["v"] = I[bad], *val[bad].copy().view("<u4").T
            _, one, inv = np.unique(key, return_index=True, return_inverse=True)
            extra = I[bad][one].astype(np.int64)
            uv = np.concatenate([uv, val[bad][one]])
            I[bad] = nv + inv.ravel()
            if len(uv) > cdae.MAX_MESH_VERTS:
                raise ValueError("sign_names: too many vertices in a shape")
            for v in ("verts", "tverts", "tverts2", "colors", "norms", "encodedNorms", "tangents"):
                n, e, data = m[v]
                if n == nv and v != "tverts":
                    x = np.frombuffer(data, np.uint8).reshape(nv, e)
                    m[v] = (nv + len(extra), e, np.concatenate([x, x[extra]]).tobytes())
            m["vertsPerFrame"] = nv + len(extra)
        m["indices"] = (m["indices"][0], m["indices"][1], I.astype("<u4").tobytes())
        m["tverts"] = (len(uv), m["tverts"][1], uv.tobytes())
        hit = True
    left = [(gone or {}).get(n, n) for n in mats]
    hit = hit or left != mats
    mats = left
    for m, n in zip(d["materials"], mats):
        m["name"] = n
    return (cdae.encode_raw(d) if hit else None), set(mats)


# ---------------------------------------------------------------- the chain stores
def stores(zi, lv, known, out, rep):
    """The atlas of catene.py in place, the fascias' colour in the shapes."""
    folder = f"{lv}/{catene.D}"
    mf, M = _materials(zi, folder)
    mats = [m for m in M if ls.plain(m) == "mp_catene_sign"]
    if len(mats) != 1:
        return
    p = _picture(zi, lv, M[mats[0]])
    F = Faces(zi, folder)
    img = Image.open(io.BytesIO(zi.read(p))).convert("RGB")
    uvs = [uv for *_, mat, uv in F.triangles() if mat == mats[0]]
    before, known.used = known.used, {}
    n = 0
    for r in rectangles(uvs, *img.size, half=0.0) if uvs else ():
        new = known.new(img.crop(r))
        if new is not None:
            img.paste(new, r[:2])
            n += 1
    colours, known.used = known.used, {**before, **known.used}
    if not n:
        return
    rep["stores"] += n
    data = _png(img)
    hashed = "__" in mats[0]
    name = f"{folder}/{_named(os.path.basename(p), data, hashed)}"
    new_mat = f"mp_catene_sign__{name.rpartition('__')[2][:8]}" if hashed else mats[0]
    out[p] = None
    out[name] = data
    out[mf] = (json.dumps({(new_mat if k == mats[0] else k): (_material(m, new_mat, name) if k == mats[0] else m)
                           for k, m in M.items()}, indent=1) + "\n").encode("utf-8")
    for f, d in F.docs.items():
        for m in d["meshes"]:
            c, e, raw = m["colors"] if m["type"] == 0 else (0, 0, b"")
            if not c:
                continue
            C = np.frombuffer(raw, np.uint8).reshape(c, e).copy()
            was = C.copy()
            for a, b in colours.items():
                C[(np.abs(was[:, :3].astype(int) - a) <= 2).all(1), :3] = b
            m["colors"] = (c, e, C.tobytes())
        for x in d["materials"]:
            x["name"] = new_mat if x["name"] == mats[0] else x["name"]
        out[f] = cdae.encode_raw(d)


def sign_names_step(root, report=None, write=True):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    known = Known()
    rep = {k: 0 for k in ("signs", "prints", "lifted", "patches", "stores", "pages_before", "pages_after", "pixels_before", "pixels_after")}
    out = {}
    for part in (shops, stores):
        part(zi, lv, known, out, rep)
    if write and out:
        ls.write_files(zi, out)
    rep["names"] = sorted({f"{a} -> {b}" for a, b in known.names})
    rep["seconds"] = round(time.time() - t0)
    print("sign_names:", rep, flush=True)
    if report:
        with open(report, "w") as h:
            json.dump(rep, h, indent=1, ensure_ascii=False)
    return rep


def faults(root):
    """{"near_brand_signs": the signs and prints that still copy a real chain}; only reads."""
    r = sign_names_step(root, write=False)
    return {"near_brand_signs": r["signs"] + r["prints"] + r["stores"]}
