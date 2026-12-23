"""Roadside billboards (2026-12-21, michi: "per le migros i denner i cartelloni pubblicitari, parti da quelli del
malcantone e per tutto il ticino fai una specie di media"): finishing step `cartelloni`.

Where: only where Mapillary saw a billboard (map feature object--billboard, triangulated from several photos,
dati/billboards_mly.json from mly_points.py), never invented spots. The point is snapped to the nearest AI road
(within SNAP m) and the board stands beside the carriageway, parallel to it, facing the traffic, at least CLEAR m
from the road edge; a board that would touch a building is slid along the road, else left out.

What: the Swiss roadside "F12" board (268.5 x 128 cm poster, the common format of the APG|SGA type boards seen on
the photos of the Malcantone, and the LA SELVAGGINA board of pura_cantonale): a grey aluminium frame 6 cm proud, two
grey posts, the poster from 1.0 m over the ground, a plain grey back. Two boards side by side where Mapillary saw a
group (points within PAIR m). The posters are parody ads of the chains of shopfronts.BRANDS (the same names as the
hand-made shops: MIGRUS, DINNER, Coup, LIDAL ...) with generic Italian slogans: no made-up local business.

Pieces go in MissionGroup/props/cartelloni (one shape per 512 m tile). Not idempotent (refuses a level that has it).
    python cartelloni.py <level root>
"""
import json, math, os, shutil, sys, tempfile, time, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
import case_auto as ca
import catene
import lamps as pl
import shopfronts as sf
import sidewalks
from config import ZONE

LEVEL_NAME = ca.LEVEL_NAME
GROUP = "cartelloni"
D = "art/shapes/props/cartelloni"
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
POINTS = os.path.join(DATI, "billboards_mly.json")
SNAP = 18.0                 # m: a Mapillary point further from any AI road is left out
CLEAR = 1.3                 # m from the road edge to the board
BACK = 4.0                  # m: at most this far from the road edge
POSTER = (2.685, 1.28)      # m, F12
FRAME = 0.06
FOOT = 1.0                  # m: poster bottom over the ground
PAIR = 6.0                  # m: Mapillary points closer than this are one group of two boards
FREE_M = 4.0               # m: an advertisement point nearer a wall is a shop sign, not a board
SAME_SIDE = 20.0            # m: two boards facing the same way stand at least this far apart, else one was seen twice
ANY_SIDE = 10.0             # m: and any two boards
AREA_R, AREA_MAX = 400.0, 8  # at most this many spots within AREA_R of one another (thin())
BLD_GAP = 0.6               # m from any wall point
TILE = 512.0
NO_BOARDS = {              # zone: [(x0, y0, x1, y1), ...], pedestrian squares where a roadside board is out of place
    "ti_1_0": [(6295.0, 1444.0, 6376.0, 1500.0)],         # Piazza Riforma, Lugano
}
CELL = (1024, 488)          # px per poster
FRAME_COL = (150, 152, 154)
POST_COL = (120, 122, 124)
BACK_COL = (110, 112, 114)

# (brand, real name for shopfronts' regex, slogans): the poster says the parody name and one slogan
ADS = [
    ("migros", "Migros", ["Prezzi bassi ogni giorno", "Frutta e verdura della regione", "Natale a buon prezzo"]),
    ("coop", "Coop", ["Per me e per te", "Offerte della settimana", "-30% sulla carne"]),
    ("denner", "Denner", ["Il discount svizzero", "Vino a prezzi bassi", "Questa settimana -40%"]),
    ("lidl", "Lidl", ["Più qualità, meno prezzo", "Nuovo ogni giovedì"]),
    ("aldi", "Aldi", ["Sempre conveniente", "Prodotti svizzeri, prezzi ALDA"]),
    ("volg", "Volg", ["Fresco e vicino", "Il negozio del paese"]),
    ("manor", "Manor", ["Saldi fino al -50%", "Moda per tutta la famiglia"]),
    ("jumbo", "Jumbo", ["Fai da te e giardino", "Tutto per la casa"]),
    ("mediamarkt", "MediaMarkt", ["Tecnologia ai prezzi più bassi", "Super offerte TV"]),
    ("raiffeisen", "Raiffeisen", ["La banca della regione", "Il tuo mutuo casa"]),
    ("postfinance", "PostFinance", ["Il conto per tutti", "Paga con l'app"]),
    ("salt", "Salt", ["Internet illimitato", "5G in tutto il Ticino"]),
    ("decathlon", "Decathlon", ["Sport per tutti", "Pronti per la neve"]),
]


NO_PRICE = {"raiffeisen", "postfinance", "salt"}
# no IKEA, Toyota or McDonald's: their logos drawn by shopfronts.icon still read as the real marks on a big poster


def posters():
    """[(PIL image CELL, brand)] of every poster."""
    out = []
    for i, (brand, real, slogans) in enumerate(ADS):
        p = sf.Place(f"poster_{brand}", 0.0, 0.0, "supermarket", {"name": real, "brand": real})
        if p.brand is None:
            continue
        for j, s in enumerate(slogans):
            out.append((poster(p, s, i * 7 + j), brand))
    return out[:32]


def poster(p, slogan, k):
    """A plain ad: the chain's sign at the top, the slogan big on its colour, a band with a dot pattern."""
    from PIL import Image
    W, H = CELL
    bg, fg, ac = (tuple(c) for c in p.colours)
    # the poster's field: the brand's accent if the sign is white, else the sign's own background
    field = ac if bg == (255, 255, 255) else bg
    lum = 0.299 * field[0] + 0.587 * field[1] + 0.114 * field[2]
    txt = (255, 255, 255) if lum < 150 else (25, 25, 25)
    sk = sf.Sketch(W, H, field)
    rng = np.random.default_rng(k)
    style = k % 3
    if style == 2 and p.brand in NO_PRICE:      # no discount burst on a bank, a phone or a car ad
        style = 0
    if style == 0:          # a big circle of the sign colour bleeding off the right edge
        r = H * 0.75
        sk.ellipse(W - r * 0.9, H * 0.5 - r, W + r * 1.1, H * 0.5 + r, fill=tuple(int(c * 0.82) for c in field))
    elif style == 1:        # diagonal stripes at the bottom
        for q in range(6):
            x = W * 0.5 + q * 90
            sk.poly([(x, H), (x + 45, H), (x + 45 + 160, H * 0.62), (x + 160, H * 0.62)],
                    tuple(min(255, int(c * 1.15 + 10)) for c in field))
    else:                   # a price burst
        cx, cy, r = W * 0.82, H * 0.62, H * 0.27
        pts = [(cx + (r if q % 2 == 0 else r * 0.78) * math.cos(q * math.pi / 12),
                cy + (r if q % 2 == 0 else r * 0.78) * math.sin(q * math.pi / 12)) for q in range(24)]
        sk.poly(pts, (255, 214, 0) if field[2] > 120 or field[0] < 150 else (255, 255, 255))
        sk.text("%d%%" % int(rng.choice([20, 25, 30, 40, 50])), (cx - r * 0.7, cy - r * 0.45, cx + r * 0.7,
                cy + r * 0.45), "sans", (200, 20, 30))
    x1 = W * (0.66 if style == 2 else 0.9)
    words = slogan.split()
    if len(slogan) > 18 and len(words) > 1:     # two lines, split near the middle
        cut = min(range(1, len(words)), key=lambda q: abs(len(" ".join(words[:q])) - len(slogan) / 2))
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
    else:
        lines = [slogan]
    hl = H * (0.2 if len(lines) == 1 else 0.17)
    y = H * 0.48
    longest = max(len(ln) for ln in lines)
    for ln in lines:      # the same letter size on both lines: a shorter line gets a shorter box
        sk.text(ln, (44, y, 44 + (x1 - 44) * len(ln) / longest, y + hl), "sans", txt, align="l")
        y += hl * 1.15
    img = sk.done().convert("RGB")
    sign = sf.sign_image(p, 520, 150).convert("RGB")
    img.paste(sign, (36, 30))
    return img


class Atlas(catene.Atlas):
    """Posters in rows of four (4096 px wide, at most 32 posters: 8 rows)."""

    def __init__(self):
        super().__init__()

    def image(self):
        from PIL import Image
        cols = 4
        rows = (len(self.cells) + cols - 1) // cols
        H = 1 << max(8, int(math.ceil(math.log2(rows * CELL[1]))))
        self.W, self.H = cols * CELL[0], H
        im = Image.new("RGB", (self.W, H), (200, 200, 200))
        for i, (img, _) in enumerate(self.cells):
            im.paste(img, ((i % cols) * CELL[0], (i // cols) * CELL[1]))
        return im

    def uv(self, k):
        x, y = (k % 4) * CELL[0], (k // 4) * CELL[1]
        return (x / self.W, 1 - (y + CELL[1]) / self.H, (x + CELL[0]) / self.W, 1 - y / self.H)


def groups(pts):
    """Mapillary points joined into groups (closer than PAIR m): [(mean x, y, count)]."""
    if not len(pts):
        return []
    tree = cKDTree(pts)
    lab = -np.ones(len(pts), int)
    k = 0
    for i in range(len(pts)):
        if lab[i] >= 0:
            continue
        stack, lab[i] = [i], k
        while stack:
            j = stack.pop()
            for q in tree.query_ball_point(pts[j], PAIR):
                if lab[q] < 0:
                    lab[q] = k
                    stack.append(q)
        k += 1
    return [(pts[lab == g].mean(0), int((lab == g).sum())) for g in range(k)]


def place(c0, ai, aitree, wtree, wpts, n_boards):
    """(centre (2,), t (2,) along the road, f (2,) facing the road, width) of the boards, or None."""
    d, i = aitree.query(c0)
    if d > SNAP:
        return None
    q = ai[i, :2]
    near = ai[aitree.query_ball_point(q, 6.0), :2]
    if len(near) < 2:
        return None
    u, s, vt = np.linalg.svd(near - near.mean(0))
    t = vt[0] / np.linalg.norm(vt[0])
    n = np.array([-t[1], t[0]])
    side = 1.0 if (c0 - q) @ n >= 0 else -1.0
    hw = ai[i, 2]
    off = float(np.clip(abs((c0 - q) @ n), hw + CLEAR, hw + BACK))
    width = n_boards * (POSTER[0] + 2 * FRAME) + (n_boards - 1) * 0.3
    for slide in (0.0, 2.5, -2.5, 5.0, -5.0):
        for extra in (0.0, 0.8, 1.6):
            c = q + n * side * (off + extra) + t * slide
            ends = [c + t * (width / 2 + 0.3), c - t * (width / 2 + 0.3), c]
            # every end clear of the carriageway of any road
            ok = True
            for e in ends:
                for j in aitree.query_ball_point(e, 15.0):
                    if np.hypot(*(ai[j, :2] - e)) - ai[j, 2] < CLEAR - 0.2:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                continue
            if wtree is not None:
                hit = False
                for e in np.linspace(c - t * width / 2, c + t * width / 2, 7):
                    if wtree.query_ball_point(e, BLD_GAP + 0.15):
                        hit = True
                        break
                if hit:
                    continue
            return c, t, -n * side, width
    return None


def thin(spots):
    """The indices, in order, of the spots that stay; spots: [(centre (2,), facing (2,), Mapillary points)].
    object--sign--advertisement takes every sign with an ad on it, so in a town the points are ten times as dense as
    billboards are (Lugano 2026-12-23: 1.9 boards per km of road, the Malcantone 0.3), many a few metres apart: the same
    board triangulated twice, shop signs on a post, posters on a wall. The spots seen most often are taken first."""
    keep = []
    for i in sorted(range(len(spots)), key=lambda i: -spots[i][2]):
        c, f, _ = spots[i]
        near = 0
        for j in keep:
            d = float(np.hypot(*(c - spots[j][0])))
            if d < (SAME_SIDE if f @ spots[j][1] > 0.5 else ANY_SIDE):
                break
            near += d < AREA_R
        else:
            if near < AREA_MAX:
                keep.append(i)
    return sorted(keep)


def in_square(c, zone):
    """Whether a board at c (level x, y) stands in a square without billboards (NO_BOARDS)."""
    return any(x0 <= c[0] <= x1 and y0 <= c[1] <= y1 for x0, y0, x1, y1 in NO_BOARDS.get(zone, ()))


def cartelloni_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    gi = f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"
    if gi in zi.NameToInfo:
        print("cartelloni: the level has the billboards already, nothing done", flush=True)
        return 0
    if ZONE:
        import zone_data
        pts = zone_data.billboards()
        if not pts:
            print("cartelloni: no billboard of Mapillary in the zone (dati/ticino_mly.json.gz, mly_points.py --ticino)",
                  flush=True)
            return 0
    elif not os.path.exists(POINTS):
        print("cartelloni: no", POINTS, "(run mly_points.py), nothing done", flush=True)
        return 0
    else:
        pts = json.load(open(POINTS))
    # Mapillary's object--billboard is empty here: every ad is an object--sign--advertisement, which also takes
    # the shop signs on facades. A free-standing board is one whose point lies FREE_M from any wall.
    P = np.array([[o["x"], o["y"]] for o in pts if o["v"] in ("billboard", "advertisement")], float).reshape(-1, 2)
    rep = {"mapillary_points": len(P), "groups": 0, "boards": 0, "skipped_far": 0, "skipped_no_room": 0}
    ai = sidewalks.ai_lines(zi, lv)
    aitree = cKDTree(ai[:, :2])
    blds = catene.buildings(zi, lv)
    wpts = np.concatenate([b[1][:, :2] for b in blds]) if blds else np.zeros((0, 2))
    wtree = cKDTree(wpts) if len(wpts) else None
    if wtree is not None and len(P):
        dw, _ = wtree.query(P)
        rep["on_facades"] = int((dw < FREE_M).sum())
        P = P[dw >= FREE_M]
    ground = ca.pc.Ground(root, lv)
    posts = posters()
    A = Atlas()
    for img, _ in posts:
        A.add(img)
    atlas = A.image()
    tiles = {}
    rng = np.random.default_rng(1221)
    spots = []
    for c0, cnt in groups(P):
        rep["groups"] += 1
        nb = 2 if cnt >= 2 else 1
        r = place(c0, ai, aitree, wtree, wpts, nb)
        if r is None and nb == 2:
            nb = 1
            r = place(c0, ai, aitree, wtree, wpts, nb)
        if r is None:
            d, _ = aitree.query(c0)
            rep["skipped_far" if d > SNAP else "skipped_no_room"] += 1
            continue
        if in_square(r[0], LEVEL_NAME):
            rep["skipped_square"] = rep.get("skipped_square", 0) + 1
            continue
        spots.append((cnt, nb, r))
    kept = thin([(r[0], r[2], cnt) for cnt, _, r in spots])
    rep["spots"], rep["too_dense"] = len(kept), len(spots) - len(kept)
    for _, nb, (c, t, f, width) in (spots[i] for i in kept):
        rep.setdefault("where", []).append([round(float(c[0]), 1), round(float(c[1]), 1), round(float(f[0]), 3),
                                            round(float(f[1]), 3), nb])
        key = (int(math.floor(c[0] / TILE)), int(math.floor(c[1] / TILE)))
        S = tiles.get(key)
        if S is None:
            S = tiles[key] = catene.Shape(((key[0] + 0.5) * TILE, (key[1] + 0.5) * TILE, 0.0))
        bw = POSTER[0] + 2 * FRAME
        for b in range(nb):
            bc = c + t * ((b - (nb - 1) / 2) * (bw + 0.3))
            pl_ = [bc - t * (bw / 2 - 0.25), bc + t * (bw / 2 - 0.25)]
            gs = [ground(*p) for p in pl_]
            z0 = max(gs) + FOOT
            z1 = z0 + POSTER[1]
            # the frame: a slab 10 cm deep, the poster on its face towards the road
            S.box("mp_cart_metal", bc, t, bw, 0.1, z0 - FRAME, z1 + FRAME, FRAME_COL)
            for p, g in zip(pl_, gs):
                S.box("mp_cart_metal", p - f * 0.1, t, 0.1, 0.1, g - 0.3, z0 - FRAME, POST_COL, skip=("-z",))
            k = int(rng.integers(len(posts)))
            # a viewer on the road looks along -f: his right is (-f_y, f_x), and right x up = f (the quad's normal)
            right = np.array([-f[1], f[0]])
            fc = bc + f * 0.051
            pa, pb = fc - right * POSTER[0] / 2, fc + right * POSTER[0] / 2
            u0, v0, u1, v1 = A.uv(k)
            S.quad("mp_cart_poster", [np.r_[pa, z0], np.r_[pb, z0], np.r_[pb, z1], np.r_[pa, z1]],
                   [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (255, 255, 255))
            rep["boards"] += 1
    tmp = tempfile.mkdtemp(prefix="magliaso_cartelloni_")
    new_files = {}
    try:
        objs = []
        for key, S in sorted(tiles.items()):
            mb = S.builder()
            rel = f"{D}/cart_{key[0]:+03d}_{key[1]:+03d}.dae"
            fpath = os.path.join(tmp, os.path.basename(rel))
            mb.write_dae(fpath, name="cartelloni", origin=(0, 0, 0), detail=2)
            new_files[f"{lv}/{rel}"] = open(fpath, "rb").read()
            ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{rel}", tuple(S.o), collision=True)
            ob["__parent"] = GROUP
            objs.append(ob)
        from PIL import Image
        for fn, im in (("t_cart_posters.png", atlas), ("t_cart_white.png", Image.new("RGB", (16, 16), (255,) * 3))):
            ap = os.path.join(tmp, fn)
            im.save(ap)
            new_files[f"{lv}/{D}/{fn}"] = open(ap, "rb").read()
        mf = os.path.join(tmp, "m.json")
        bng.write_materials(mf, materials(D))
        new_files[f"{lv}/{D}/{GROUP}.materials.json"] = open(mf, "rb").read()
        grp = f"{lv}/main/MissionGroup/props/items.level.json"
        gitems = [g for g in pl.read_items(zi, grp) if g.get("name") != GROUP]
        gitems.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
        enc = lambda objs_: ("\n".join(json.dumps(x, separators=(",", ":")) for x in objs_) + "\n").encode("utf-8")
        new_files[grp] = enc(gitems)
        new_files[gi] = enc(objs)
        with zi.writer() as zo:
            for inf in zi.infolist():
                if inf.filename in new_files:
                    continue
                zo.keep(inf)
            now = time.localtime()[:6]
            for name, data in sorted(new_files.items()):
                zo.writestr(zipfile.ZipInfo(name, now), data)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rep["seconds"] = round(time.time() - t0)
    print("cartelloni:", rep, flush=True)
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    metal = bng.material("mp_cart_metal", color_map=f"{L}/t_cart_white.png", roughness=0.5, vert_color=True,
                         ground_type="METAL")
    poster_ = bng.material("mp_cart_poster", color_map=f"{L}/t_cart_posters.png", roughness=0.6, vert_color=True,
                           ground_type="METAL")
    return [metal, poster_]


if __name__ == "__main__":
    cartelloni_step(sys.argv[1])
