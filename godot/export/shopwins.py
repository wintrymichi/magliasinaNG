#!/usr/bin/env python3
"""The shop windows of an exported zone: every drawn one (a cell of an atlas with shelves or dummies painted on it) becomes a plain pane
of the material mp_shop_scene, behind which the game shows a modelled scene with depth (shaders/shopwin.gdshaderinc).

    python shopwins.py ZONE_FOLDER [--words FILE]

--words: keeps what the signs say from one run to the next, by the names of their pictures.

Runs after export_zone.py and before build_pack.py; a second run finds nothing left to do. The zones themselves stay as they are.

Which cells are shop windows, and of what kind, says shop_cells.json (made once from the atlases of the map, tools/shop_cells.py). Each
entry holds the mean colours of its cell: where a picture has changed since, the cell is left alone.
What a shop sells says its sign, if there is one above the window: the pictures of the signs are read with OCR (pip install
rapidocr-onnxruntime; without it, signs count as not readable). A window under a sign that cannot be read, or without one, gets any
shop, never the same as the windows next to it.

A pane says with its vertices what it is: uv are metres from the middle and the foot of the window, in the size of the scene; COLOR is
the scene's number, width and height (5 cm), and bits (1 mirrored, 2 a door, 4 dark at night, 8 and 16 the colour of the frame)."""
import difflib, functools, glob, hashlib, json, os, re, sys, unicodedata
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "..", "beamng", "pipeline"))
import shop_flat                                                                 # noqa: E402
import tdm                                                                       # noqa: E402

NAME = "mp_shop_scene"
SCENES = ("abiti_donna", "abiti_uomo", "boutique", "scarpe", "sportive", "borse", "orologi", "libri", "pane", "dolci", "fiori", "occhiali",
          "lampade", "mobili", "poltrone", "supermercato", "alimentari", "enoteca", "bar", "ristorante", "farmacia", "parrucchiere", "auto",
          "ufficio", "agenzia", "vuoto", "affittasi", "casalinghi", "macelleria", "ferramenta", "giocattoli", "elettronica", "edicola",
          "auto_blu", "auto_bianca")
# what stands next to each other without anybody wondering, for more than one window of a shop
KINDS = {"moda": ("abiti_donna", "abiti_uomo", "boutique", "borse", "scarpe"), "casa": ("mobili", "poltrone", "lampade", "casalinghi"),
         "abiti_donna": ("abiti_donna", "boutique"), "abiti_uomo": ("abiti_uomo", "boutique"), "mobili": ("mobili", "poltrone", "lampade"),
         "ufficio": ("ufficio", "agenzia"), "agenzia": ("agenzia", "ufficio"), "bar": ("bar", "ristorante"), "ristorante": ("ristorante", "bar"),
         "dolci": ("dolci", "pane"), "pane": ("pane", "dolci"), "alimentari": ("alimentari", "supermercato", "enoteca"),
         "supermercato": ("supermercato", "alimentari"), "auto": ("auto", "auto_blu", "auto_bianca")}
# of a shop that says nothing: some are empty, as in any street; what needs a sign (a chemist's, a garage) is not in it
ANY = ("abiti_donna", "abiti_uomo", "boutique", "scarpe", "borse", "orologi", "libri", "dolci", "fiori", "occhiali", "lampade", "mobili",
       "poltrone", "alimentari", "enoteca", "ufficio", "agenzia", "vuoto", "affittasi", "casalinghi", "giocattoli", "elettronica", "sportive", "pane")
WRITTEN = ("affittasi",)                # scenes with words in them: never mirrored
# the first that fits counts
WORDS = ((r"AUTOSA|GARAGE|CARROZZ|GOMM[EI]|PNEUM|CONCESSION", "auto"), (r"OTTIC", "occhiali"), (r"FARMAC|DROGHER|APOTH", "farmacia"),
         (r"PARRUCCH|COIFF|HAIR|BARBIER|BARBER|ACCONCIAT|ESTETIC|BELLEZZA|BEAUTY|PROFUM|NAIL", "parrucchiere"), (r"LIBR[EAI]|CARTOLER", "libri"),
         (r"EDICOL|TABACC|KIOSK|GIORNAL", "edicola"), (r"PASTICC|GELAT|CIOCC|DOLC[IE]\b|CONFISER", "dolci"), (r"PANETT|PRESTIN|BAKERY|FORNO\b", "pane"),
         (r"MACELL|SALUMER", "macelleria"), (r"FRUTTA|ALIMENTAR|MINIMARK|BIO\b", "alimentari"),
         (r"MIGR[OU]|LIDAL|\bCOUP|\bCOOP|DENN[AE]R|DINNER|\bALDA\b|SUPERMERC|SPESA", "supermercato"), (r"ENOTEC|\bVIN[IO]\b|BIRR", "enoteca"),
         (r"RIST[OB]|OSTERIA|TRATTOR|PIZZ|TAKE ?AWAY|GROTTO|LOCAND|SUSHI|KEB[AO]|MENSA|ALBERGO|HOTEL", "ristorante"), (r"CAFF|\bBAR\b|\bPUB\b|TEA.?ROOM|SNACK|LOUNGE", "bar"),
         (r"FIOR[IA]?\b|FLOR", "fiori"), (r"GIOIELL|OROLOG|BIJOU|\bORO\b", "orologi"), (r"SCARP|CALZAT", "scarpe"), (r"\bBORS|PELLETT", "borse"),
         (r"SPORT|CICLI|BIKE|NOLEGG", "sportive"), (r"\bMODA\b|ABBIGL|BOUTIQ|INTIMO|CORSETT", "moda"), (r"ARRED|MOBILI|POLTRON|DIVAN|HOME\b", "mobili"),
         (r"FERRAMEN", "ferramenta"), (r"CASALING", "casalinghi"), (r"GIOCAT|GIOCH", "giocattoli"), (r"ELETTRON|TELEFON|SWISSKAM|COMPUTER|INFORMAT|\bFOTO", "elettronica"),
         (r"VIAGG|IMMOBIL|AGENZI|TOURIS", "agenzia"), (r"BANC[AO]\b|RAIFF|STUDIO|ARCHIT|ASSICUR|FIDUCIAR|AVVOC|NOTAI|MEDIC|UFFICI|\bPOSTA\b|CASSA", "ufficio"))
SIGNS = re.compile(r"^mp_shop_(sign|board)\d+$")
WIDE, SIDE = 3.3, 2.7                   # m: a window is at most so wide, else it becomes several of about this width
LOW = 0.2                               # m: as little as a window may be to count
DIFFERENT = 16                          # mean difference of the colours of a cell that is no longer the same picture


def plain(name):
    return re.sub(r"__[0-9a-f]{8}$", "", name)


def dice(*what):
    """0 to 1, the same for the same place in every run"""
    return int.from_bytes(hashlib.sha256(repr(what).encode()).digest()[:6], "little") / 2 ** 48


def letters(word):
    w = unicodedata.normalize("NFD", word.upper())
    return "".join(c for c in w if not unicodedata.combining(c))


@functools.lru_cache(None)
def brand(word):
    """what a shop with an invented name sells (shop_names.json, from beamng/pipeline/marchi.py); a letter may be read wrong"""
    global _names
    if _names is None:
        _names = json.load(open(os.path.join(HERE, "shop_names.json")))
    w = re.sub(r"[^A-Z0-9]", "", letters(word))
    if len(w) < 5:
        return None
    hit = difflib.get_close_matches(w, _names, 1, 0.84) or difflib.get_close_matches(w[1:], _names, 1, 0.9)      # a mark before it is read as a letter
    return _names[hit[0]] if hit else None


_names = None


def kind_of(words):
    w = letters(" ".join(words))
    return next((b for x in words if (b := brand(x))), None) or brand(" ".join(words)) or next((k for r, k in WORDS if re.search(r, w)), None)


class Pictures:
    """What the atlases of the zone hold: the cells that are shop windows, and the words that are written in them."""

    def __init__(self, folder, mats):
        self.folder, self.mats, self._im, self._words, self.read = folder, mats, {}, {}, None
        self.table = json.load(open(os.path.join(HERE, "shop_cells.json")))
        try:
            from rapidocr_onnxruntime import RapidOCR
            self.read = RapidOCR()
        except ImportError:
            print("no rapidocr_onnxruntime: the signs are not read")
        self.changed = []
        self.keep = sys.argv[sys.argv.index("--words") + 1] if "--words" in sys.argv else None
        if self.keep and os.path.exists(self.keep):
            self._words = json.load(open(self.keep))

    def image(self, mat):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        p = self.mats[mat].get("albedo")
        if p not in self._im:
            self._im = {p: Image.open(os.path.join(self.folder, p)).convert("RGB")}          # one at a time, they are big
        return self._im[p]

    def cells(self, mat):
        """[(u0, v0, u1, v1, kind, door)] of the shop windows of a material, v from above"""
        out = []
        for size, cells in self.table.get(plain(mat), ()):
            im = self.image(mat)
            if list(im.size) != size:
                continue
            later = None
            for name, (x0, y0, x1, y1, kind, sig) in cells.items():
                now = np.asarray(im.crop((x0, y0, x1, y1)).resize((3, 3), 4), float).ravel()
                if np.abs(now - np.frombuffer(bytes.fromhex(sig), np.uint8)).mean() > DIFFERENT:
                    later = later or shop_flat.cells_of(cells, shop_flat.place(mat))          # a zone that has beamng/pipeline/shop_pictures.py behind it
                    if name not in later or np.abs(now - shop_flat.colours(later[name][1])).mean() > DIFFERENT:
                        self.changed.append((plain(mat), name))
                        continue
                k, _, door = kind.partition("+")
                out.append((x0 / im.size[0], y0 / im.size[1], x1 / im.size[0], y1 / im.size[1], k, bool(door)))
            if out:
                break
        return out

    def words(self, mat):
        """[(u, v, word)], the middle of each"""
        p = self.mats[mat].get("albedo")
        if p not in self._words:
            out = []
            if self.read and p:
                im = self.image(mat)
                half = im.resize((im.size[0] // 2, im.size[1] // 2)) if im.size[0] > 2048 else im
                for box, word, sure in self.read(np.asarray(half))[0] or ():
                    if float(sure) > 0.5:
                        m = np.mean(box, 0) / half.size
                        out.append((m[0], m[1], word))
            self._words[p] = out
        return self._words[p]


def parts(F, P, N):
    """which triangles lie in one plane and touch: a label for each"""
    n = N[F[:, 0]]
    _, at = np.unique(np.round(P, 2) + 0.0, axis=0, return_inverse=True)
    at = at.ravel()
    turn = np.unique(np.round(n, 1) + 0.0, axis=0, return_inverse=True)[1].ravel()
    off = np.einsum("ij,ij->i", n, P[F].mean(1))
    order = np.lexsort((off, turn))                      # planes: where the next triangle is more than 3 cm further, not where a rounding falls
    step = np.r_[True, (np.diff(turn[order]) != 0) | (np.diff(off[order]) > 0.03)]
    key = np.empty(len(F), int)
    key[order] = np.cumsum(step)
    pairs = np.unique(np.c_[at[F].ravel(), np.repeat(key, 3)], axis=0, return_inverse=True)[1].ravel().reshape(-1, 3)
    t, m = len(F), pairs.max() + 1
    return connected_components(coo_matrix((np.ones(3 * t), (np.repeat(np.arange(t), 3), t + pairs.ravel())), shape=(t + m, t + m)), directed=False)[1][:t]


def slices(x, w):
    """Cuts a front at the borders of its panes into windows: [(from, to)]. x: [(from, to)] of the panes"""
    x0, x1 = min(a for a, _ in x), max(b for _, b in x)
    if x1 - x0 <= w:
        return [(x0, x1)]
    n = max(1, round((x1 - x0) / SIDE))
    ends = sorted({round(b, 2) for _, b in x if not any(a + 0.02 < b < c - 0.02 for a, c in x)})
    out = [x0]
    for i in range(1, n):
        want = x0 + (x1 - x0) * i / n
        best = min(ends, key=lambda e: abs(e - want), default=want)
        best = best if abs(best - want) < 0.45 * SIDE else want
        if best > out[-1] + 0.8 and best < x1 - 0.8:
            out.append(best)
    return list(zip(out, out[1:] + [x1]))


class Ground:
    """Height of the zone's ground (not of the pavement on it, some 12 cm more)."""

    def __init__(self, folder, man):
        self.dir, self.man, self.tiles = os.path.join(folder, "terrain"), man, {}

    def __call__(self, p):
        q, n = self.man["square"], 257                 # the heights come first in the file, then the layers
        t = (int(p[0] // 384), int(-p[2] // 384))
        if t not in self.tiles:
            path = os.path.join(self.dir, "%d_%d.bin" % t)
            self.tiles[t] = np.fromfile(path, "<u2", n * n).reshape(n, n) if os.path.exists(path) else None
        a = self.tiles[t]
        if a is None:
            return None
        x, y = (p[0] - t[0] * 384) / q, (-p[2] - t[1] * 384) / q
        i, j = min(int(x), n - 2), min(int(y), n - 2)
        u, v = x - i, y - j
        return self.man["z0"] + self.man["max_height"] / 65535 * ((a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v)


class Window:
    """A pane to be: middle of its foot in the zone, the axis to the right and the one towards the street."""

    def __init__(self, at, right, out, w, h, kind, door, mesh):
        self.at, self.right, self.out, self.w, self.h, self.kind, self.door, self.mesh = at, right, out, w, h, kind, door, mesh
        self.scene, self.flip, self.sign, self.sunk = None, False, None, 0.0      # sunk: m of it that are under the pavement


def find(s, cells, origin, mesh):
    """the windows of a surface, and which of its triangles they replace"""
    P, N, UV = (np.asarray(s[k], float) for k in ("pos", "normal", "uv"))
    F = np.asarray(s["index"]).reshape(-1, 3)
    c = UV[F].mean(1)
    c -= np.floor(c)                                       # whole numbers stand on top of the place in an atlas
    which = np.full(len(F), -1)
    for i, (u0, v0, u1, v1, _, _) in enumerate(cells):
        which[(c[:, 0] > u0) & (c[:, 0] < u1) & (c[:, 1] > v0) & (c[:, 1] < v1)] = i
    drop = [i for i, v in enumerate(cells) if v[4] == "drop"]
    out, gone = [], np.isin(which, drop)
    k = np.flatnonzero((which >= 0) & ~gone & (np.abs(N[F[:, 0], 1]) < 0.3))
    if not len(k):
        return out, gone
    lab = parts(F[k], P, N)
    for q in np.unique(lab):
        ids = k[lab == q]
        t = F[ids]
        n = N[t[0, 0]] * (1, 0, 1)
        n /= np.linalg.norm(n)
        right = np.array([n[2], 0, -n[0]])
        x, y = P[t] @ right, P[t][..., 1]
        x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        area = np.abs((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])).sum() / 2
        if x1 - x0 < LOW or y1 - y0 < 2 * LOW or area < 0.9 * (x1 - x0) * (y1 - y0) or area > 1.1 * (x1 - x0) * (y1 - y0):
            # steps or arches: each rectangle by itself, if it is one
            groups = {}
            for i in ids:
                q3 = P[F[i]]
                groups.setdefault((round(float((q3 @ right).min()), 2), round(float(q3[:, 1].min()), 2)), []).append(i)
            boxes = []
            for g in groups.values():
                xx, yy = P[F[g]] @ right, P[F[g]][..., 1]
                a = np.abs((xx[:, 1] - xx[:, 0]) * (yy[:, 2] - yy[:, 0]) - (xx[:, 2] - xx[:, 0]) * (yy[:, 1] - yy[:, 0])).sum() / 2
                w, h = xx.max() - xx.min(), yy.max() - yy.min()
                # one triangle that is half a rectangle: the other one is in the next mesh (the zone is cut by triangles), see main
                if w > LOW and h > 2 * LOW and (abs(a - w * h) < 0.03 * w * h or len(g) == 1 and abs(2 * a - w * h) < 0.03 * w * h):
                    boxes.append((g, xx.min(), xx.max(), yy.min(), yy.max()))
        else:
            boxes = [(list(ids), x0, x1, y0, y1)]
        for g, x0, x1, y0, y1 in boxes:
            gone[g] = True
            x = P[F[g]] @ right
            cc = [cells[which[i]] for i in g]
            d = float(P[F[g[0], 0]] @ n)
            for a, b in slices(list(zip(x.min(1).tolist(), x.max(1).tolist())), WIDE):
                m = [v for v, e in zip(cc, x.mean(1)) if a <= e <= b] or cc
                kind = max({v[4] for v in m}, key=lambda z: (sum(v[4] == z for v in m), z))
                at = right * (a + b) / 2 + n * d + np.array([0, y0, 0])
                out.append(Window(at + origin, right, n, b - a, y1 - y0, kind, all(v[5] for v in m) and b - a < 1.8, mesh))
    return out, gone


def signs_of(s, words, origin):
    """[(x, y, z of the middle, normal, kind)] of the boards of a surface whose words say what is sold"""
    P, N, UV = (np.asarray(s[k], float) for k in ("pos", "normal", "uv"))
    F = np.asarray(s["index"]).reshape(-1, 3)
    T = UV[F] - np.floor(UV[F].mean(1))[:, None]
    lo, hi = T.min(1) - 1e-4, T.max(1) + 1e-4
    hit = {}
    for u, v, w in words:
        for t in np.flatnonzero((lo[:, 0] < u) & (hi[:, 0] > u) & (lo[:, 1] < v) & (hi[:, 1] > v)):
            hit.setdefault(int(t), []).append(w)
    out = {}
    for t, w in hit.items():
        k = kind_of(w)
        if k:
            p = P[F[t]]
            m = (p.min(0) + p.max(0)) / 2 + origin
            out[tuple(np.round(m, 1))] = (m, N[F[t, 0]], k)
    return list(out.values())


def choose(wins, signs):
    """gives every window its scene: by its sign, by its own kind, else any; not the one of its neighbours"""
    S = np.array([s[0] for s in signs]).reshape(-1, 3)
    SN = np.array([s[1] for s in signs]).reshape(-1, 3)
    for w in wins:
        if len(S):
            d = S - (w.at + np.array([0, w.h, 0]))
            along, up, off = np.abs(d @ w.right), d[:, 1], np.abs(d @ w.out)
            blade = np.abs(SN @ w.out) < 0.5
            k = (up > -1.2) & (up < 2.6) & (off < 1.6) & (along < np.where(blade, 2.5, w.w / 2 + 3.0))
            if k.any():
                w.sign = signs[int(np.flatnonzero(k)[np.argmin((along + 0.3 * np.abs(up))[k])])][2]
    wins.sort(key=lambda w: tuple(np.round(w.at, 1)))
    at = np.array([w.at for w in wins])
    for i, w in enumerate(wins):
        near = [wins[j] for j in np.flatnonzero((np.linalg.norm(at[:i] - w.at, axis=1) < 14))] if i else []
        where = tuple(np.round(w.at, 0).astype(int).tolist())
        kind = w.sign or (w.kind if w.kind != "any" else None)
        pool = list(KINDS.get(kind, (kind,))) if kind else list(ANY)
        first = {s: j if kind else dice(where, s) for j, s in enumerate(pool)}
        w.scene = min(pool, key=lambda s: (sum(n.scene == s for n in near), first[s]))
        same = [n for n in near if n.scene == w.scene]
        w.flip = w.scene not in WRITTEN and ((not same[-1].flip) if same else dice(where, "flip") < 0.5)
        w.dark = dice(tuple(np.round(w.at / 12).astype(int).tolist()), "dark") < 0.22


def size_of(w):
    """metres of the scene for a metre of the window: low ones show small things, not legs"""
    return float(np.clip((w.h - w.sunk) / 2.45, 0.55, 1.12))


def surface(wins, origin):
    pos, nor, uv, col, idx = [], [], [], [], []
    for w in wins:
        s = size_of(w)
        up = np.array([0, w.h, 0])
        a = w.at - origin
        half = w.right * w.w / 2
        bits = int(w.flip) | 2 * w.door | 4 * w.dark | 8 * int(dice(tuple(np.round(w.at / 10).astype(int).tolist()), "frame") * 4)
        c = (SCENES.index(w.scene), min(255, round(w.w / s / 0.05)), min(255, round((w.h - w.sunk) / s / 0.05)), bits)
        n = len(pos)
        pos += [a - half, a + half, a + half + up, a - half + up]
        lo, hi = -w.sunk / s, (w.h - w.sunk) / s                          # the floor of the room is where the pavement is
        uv += [(-w.w / 2 / s, lo), (w.w / 2 / s, lo), (w.w / 2 / s, hi), (-w.w / 2 / s, hi)]
        nor += [w.out] * 4
        col += [c] * 4
        idx += [n, n + 1, n + 2, n, n + 2, n + 3]
    return {"material": NAME, "pos": np.array(pos), "normal": np.array(nor), "uv": np.array(uv, float), "uv2": None, "color": np.array(col, np.uint8),
            "marks": None, "index": np.array(idx, np.uint32)}


def turned(s):
    """whether the triangles of a surface run against their normals, as Godot wants them"""
    P, N, F = np.asarray(s["pos"], float), np.asarray(s["normal"], float), np.asarray(s["index"]).reshape(-1, 3)[:200]
    g = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    return float(np.einsum("ij,ij->i", g, N[F[:, 0]]).sum()) < 0


def without(s, gone):
    F = np.asarray(s["index"]).reshape(-1, 3)[~gone]
    if not len(F):
        return None
    use, ix = np.unique(F, return_inverse=True)
    return {**s, **{k: np.asarray(s[k])[use] for k in ("pos", "normal", "uv", "uv2", "color", "marks") if s.get(k) is not None}, "index": ix.reshape(-1).astype(np.uint32)}


def write(path, b):
    """a new file, so that a copy of the folder made with hard links stays as it was"""
    os.remove(path)
    with open(path, "wb") as f:
        f.write(b)


def glow_of(wins):
    """{tile: [[x, y, z of the foot in the tile, x and z of the direction to the street, width, height, scene]]} of the windows with light.
    One that stands right behind another throws none."""
    at = np.array([w.at for w in wins]).reshape(-1, 3)
    out = {}
    for w in wins:
        if w.dark or w.w < 1.0 or w.h < 1.6:
            continue
        d = at - w.at
        ahead = d @ w.out
        if ((ahead > 0.005) & (ahead < 0.5) & (np.abs(d @ w.right) < w.w / 2) & (np.abs(d[:, 1]) < 1.0)).any():
            continue
        t = (int(w.at[0] // 384), int(-w.at[2] // 384))
        p = w.at - (t[0] * 384.0, -w.sunk, -t[1] * 384.0)
        out.setdefault(t, []).append([*np.round(p, 2).tolist(), *np.round(w.out[[0, 2]], 3).tolist(), round(float(w.w), 2), round(float(w.h - w.sunk), 2), SCENES.index(w.scene)])
    return out


def first(seen, lod, w):
    """whether no mesh before had this window"""
    x, y, z = np.floor(w.at).astype(int).tolist()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                for o in seen.get((lod, x + a, y + b, z + c), ()):
                    if o.mesh != w.mesh and np.abs(o.at - w.at).max() < 0.03 and abs(o.w - w.w) < 0.03 and o.out @ w.out > 0.9:
                        return False
    seen.setdefault((lod, x, y, z), []).append(w)
    return True


def main():
    folder = sys.argv[1]
    man = json.load(open(os.path.join(folder, "manifest.json")))
    mats = json.load(open(os.path.join(folder, "materials.json")))
    pics = Pictures(folder, mats)
    cells = {m: c for m in mats if plain(m) in pics.table and (c := pics.cells(m))}
    at, often = {}, {}
    for f in glob.glob(os.path.join(folder, "tiles", "*.json")):
        t = tuple(map(int, os.path.basename(f)[:-5].split("_")))
        for o in json.load(open(f)).get("objects", []):
            if "mesh" in o:
                often[o["mesh"]] = often.get(o["mesh"], 0) + 1
                if "q" not in o:
                    at.setdefault(o["mesh"], np.array([t[0] * 384.0, 0, -t[1] * 384.0]) + np.array(o["p"], float))
    todo, signs, wins, seen = {}, [], [], {}
    for mesh, origin in sorted(at.items()):
        path = os.path.join(folder, "mesh", mesh + ".tdm")
        if not os.path.exists(path):
            continue
        b = open(path, "rb").read()
        head = b[8:8 + int.from_bytes(b[4:8], "little")].decode()
        used = set(re.findall(r'"material":"([^"]+)"', head))
        if used & set(cells):
            lods = tdm.decode(b)["lods"]
            new, cut = [], False
            for i, lod in enumerate(lods):
                got = []
                for j, s in enumerate(lod["surfaces"]):
                    if s["material"] in cells and s["uv"] is not None:
                        w, gone = find(s, cells[s["material"]], origin, mesh)
                        if w or gone.any():
                            got += [q for q in w if first(seen, i, q)]
                            cut = True
                            lod["surfaces"][j] = (s, gone)
                new.append(got)
            if cut:
                todo[mesh] = (path, lods, new, origin)
                wins += next((g for g in new if g), [])
        lit = [m for m in used if m in mats and (SIGNS.match(plain(m)) or plain(m) in pics.table or plain(m).endswith("_cut"))]
        if lit and pics.read:
            for s in tdm.decode(b)["lods"][0]["surfaces"]:
                if s["material"] in lit and s["uv"] is not None:
                    signs += signs_of(s, pics.words(s["material"]), origin)
    if pics.keep:
        json.dump(pics._words, open(pics.keep, "w"))
    choose(wins, signs)
    ground = Ground(folder, man)
    for w in wins:
        y = ground(w.at + 0.7 * w.out)
        w.sunk = float(np.clip(y + 0.12 - w.at[1], 0, 0.4 * w.h)) if y is not None else 0.0
    tree = np.array([w.at for w in wins])
    flat = 0
    for mesh, (path, lods, new, origin) in todo.items():
        for lod, got in zip(lods, new):
            for w in got:                                                # of a coarser level: the scene of the window that stands there
                if w.scene is None:
                    o = wins[int(np.linalg.norm(tree - w.at, axis=1).argmin())]
                    w.scene, w.flip, w.dark, w.sunk = o.scene, o.flip, o.dark, o.sunk
            turn, keep = False, []
            for s in lod["surfaces"]:
                if isinstance(s, tuple):
                    turn = turned(s[0])
                    s = without(*s)
                if s is not None:
                    keep.append(s)
            if got:
                n = surface(got, origin)
                if turn:
                    n["index"] = n["index"].reshape(-1, 3)[:, ::-1].ravel()
                keep.append(n)
            lod["surfaces"] = keep
        b = tdm.encode(lods)
        write(path, b)
        man["meshes"][mesh] = hashlib.sha256(b).hexdigest()
        flat += 1
    for t, rows in glow_of(wins).items():                                 # where a lit window throws light on the pavement (world/shop_lights.gd)
        path = os.path.join(folder, "tiles", "%d_%d.json" % t)
        if not os.path.exists(path):
            continue
        tile = json.load(open(path))
        tile["shops"] = rows
        b = json.dumps(tile, separators=(",", ":")).encode()
        write(path, b)
        man["tiles"]["%d_%d" % t]["objects"] = hashlib.sha256(b).hexdigest()
    if wins:
        mats[NAME] = {"albedo": None, "normal": None, "orm": None, "alpha": "opaque", "cutoff": 0.5, "color": [1.0] * 4, "roughness": 0.05, "metallic": 0.0,
                      "two_sided": False, "vertex_color": True, "uv_scale": [1, 1], "world_m": None, "decal_order": 0, "ground": "default",
                      "licence": "CC BY-NC 4.0", "source": "godot/export/shopwins.py"}
        b = json.dumps(mats, indent=1, sort_keys=True).encode()
        write(os.path.join(folder, "materials.json"), b)
        man["materials"] = hashlib.sha256(b).hexdigest()
    write(os.path.join(folder, "manifest.json"), json.dumps(man, separators=(",", ":")).encode())
    count = {}
    for w in wins:
        count[w.scene] = count.get(w.scene, 0) + 1
    print(len(wins), "shop windows in", flat, "meshes,", sum(w.sign is not None for w in wins), "by their sign,", len(signs), "signs read;", count)
    if pics.changed:
        print("other pictures than in shop_cells.json, left as they are:", sorted(set(pics.changed)))


if __name__ == "__main__":
    main()
