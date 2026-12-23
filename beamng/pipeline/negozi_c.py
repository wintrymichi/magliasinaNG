"""The shops of group C of the 2026-12-20 shop list (/mnt/project-files/negozi_tutti/lista.md: Magliaso, Pura, Agno;
michi: "anche tutti i negozi"), dressed by hand from the open street photos (Mapillary 2016-2021, CC BY-SA 4.0, draft
release foto-negozi-c, never in git) and SWISSIMAGE:
- Magliaso, Via Castellaccio / Cantonale: the salmon house of the Panetteria Magliasino (OSM "Panetteria
  Magliasina"), its two parts with the shop windows on the Cantonale, and the bar umbrellas, tables and chairs in its
  back yard (Italy's own models, as street_life places them);
- Agno, the curved block on the Strada Regina north of the old square: the ochre house of the bike shop "Spartana
  Bike" (OSM "Spartano Bike": the white and green sign, the two shop windows with bikes) and the house at the north
  end with the hairdresser (a flat canopy over the shop window, "ACCONCIATURE");
- Agno, the hip-roofed house south of the square: the stationery "istampo" (OSM "istampa"). No open photo shows it:
  its corner shop on the Strada Regina is a guess from the orthophoto.
The other shops of group C are made elsewhere: the Magliaso convenience store at Via Cantonale 23 is the Eni's shop
(distributori_magliaso), the Agno post office is in the FLP station (agno_flp, "LA PASTA"), and Pura's Salone Dolly is
the cream house h9a of pura_cantonale (its "SALONE DALLY" board is in dati/pura_cantonale.json).

The houses are written in dati/negozi_c.json in pura_cantonale's format, dressed by scuole_paladina_agno's House (its
"auto" windows on the walls no spec facade covers). Every name on a sign is a parody (shopfronts.parody_name), as
michi asked on 2026-12-18. A finishing step after pura_arrivo:
    python build_level.py --finish negozi_c
Not idempotent: it refuses a level that has its shapes already.
"""
import json, math, os, time, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bng
from area import here
import da_renato as dr
import pura_cantonale as pc
import scuole_paladina_agno as spa
from config import LEVEL_NAME, PROJECT

GROUP = "negozi_c"
SPEC = os.path.join(PROJECT, "dati", "negozi_c.json")
IT = "/levels/italy/art/shapes/buildings"
# Italy's own café furniture (street_life.MODELS): shape, collision
PROPS = {"umbrella": (f"{IT}/italy_clutter_bar_umbrella.DAE", "None"),
         "table": (f"{IT}/italy_clutter_round_mtable.DAE", "Visible Mesh Final"),
         "chair": (f"{IT}/italy_clutter_metal_chair.DAE", "Visible Mesh Final")}
SITES = (("nc_magliaso", ("mag_panetteria",), (1500, -940, 1580, -880)),
         ("nc_agno_nord", ("agno_spartana", "agno_acconciature"), (2320, 600, 2400, 680)),
         ("nc_agno_sud", ("agno_istampo",), (2320, 530, 2390, 590)))


def _window(goods, seed, w=512, h=400, room=(58, 52, 46), light=(250, 226, 180)):
    """A shop window seen from outside: a lit room, the goods drawn by goods(d, rng), a soft reflection."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), room + (255,))
    d = ImageDraw.Draw(im)
    for x in range(40, w, 140):
        d.ellipse([x, 8, x + 46, 26], fill=light)
    goods(d, rng, w, h)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    a = np.asarray(im).astype(np.float32)
    a[..., :3] = a[..., :3] * 0.78 + np.linspace(70, 12, h)[:, None, None] * 0.55
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _bread(d, rng, w, h):
    # a wooden counter with baskets of loaves and a glass case of pastries, wicker shelves behind
    d.rectangle([0, 60, w, 230], fill=(120, 84, 52))
    for y in (100, 160, 220):
        d.rectangle([0, y, w, y + 6], fill=(170, 126, 80))
        for i in range(14):
            x = int(rng.integers(0, w - 40))
            c = tuple(int(v) for v in (rng.integers(176, 222), rng.integers(116, 150), rng.integers(52, 80)))
            d.ellipse([x, y - 26, x + int(rng.integers(30, 52)), y + 2], fill=c)
    d.rectangle([0, 270, w, h], fill=(196, 180, 160))
    d.rectangle([20, 250, w - 20, 300], fill=(214, 226, 230))
    for i in range(18):
        x = 30 + i * 26
        c = [(236, 200, 120), (190, 110, 60), (240, 228, 200), (160, 70, 60)][i % 4]
        d.ellipse([x, 266, x + 20, 284], fill=c)


def _bikes(d, rng, w, h):
    # bikes side by side on the floor, jerseys and helmets on the back wall
    d.rectangle([0, 0, w, 200], fill=(214, 216, 210))
    for i in range(5):
        x = 30 + i * 100
        c = [(200, 40, 40), (30, 120, 70), (240, 240, 240), (30, 60, 160), (250, 170, 20)][i]
        d.polygon([(x, 40), (x + 50, 40), (x + 58, 120), (x - 8, 120)], fill=c)
    d.rectangle([0, 200, w, h], fill=(70, 72, 74))
    for i in range(4):
        x = 40 + i * 120 + int(rng.integers(-10, 10))
        c = [(30, 30, 30), (200, 40, 40), (40, 110, 60), (220, 220, 220)][i % 4]
        for cx in (x, x + 80):
            d.ellipse([cx - 34, 250, cx + 34, 318], outline=(24, 24, 24), width=7)
        d.line([(x, 284), (x + 40, 250), (x + 80, 284), (x + 30, 284), (x, 284)], fill=c, width=6)
        d.line([(x + 40, 250), (x + 52, 236)], fill=(24, 24, 24), width=5)


def _hair(d, rng, w, h):
    # mirrors on the side wall, black chairs, a plant, posters
    d.rectangle([0, 0, w, h], fill=(226, 220, 214))
    for i in range(3):
        x = 40 + i * 160
        d.rectangle([x, 60, x + 100, 200], fill=(170, 190, 200), outline=(40, 40, 40), width=6)
        d.rectangle([x + 20, 220, x + 80, 330], fill=(30, 30, 32))
        d.rectangle([x + 10, 200, x + 90, 230], fill=(40, 40, 44))
    d.ellipse([450, 200, 510, 280], fill=(60, 120, 60))
    d.rectangle([0, 340, w, h], fill=(150, 140, 130))


def _paper(d, rng, w, h):
    # shelves of coloured folders, notebooks and pens, a printer counter
    d.rectangle([0, 0, w, h], fill=(220, 216, 206))
    for y in (50, 130, 210):
        d.rectangle([0, y + 60, w, y + 66], fill=(150, 150, 146))
        x = 0
        while x < w:
            bw = int(rng.integers(10, 26))
            c = tuple(int(v) for v in rng.integers(40, 240, 3))
            d.rectangle([x, y + int(rng.integers(4, 20)), x + bw, y + 60], fill=c)
            x += bw + 2
    d.rectangle([0, 300, w, h], fill=(90, 96, 104))
    d.rectangle([300, 270, 470, 330], fill=(236, 236, 232))


def _pictures(A, rng):
    A.put("bake0", _window(_bread, 1))
    A.put("bake1", _window(_bread, 2))
    A.put("bike0", _window(_bikes, 3))
    A.put("bike1", _window(_bikes, 4))
    A.put("hair0", _window(_hair, 5, room=(200, 196, 190)))
    A.put("stat0", _window(_paper, 6))
    A.put("stat1", _window(_paper, 7))
    # the bike shop's sign: a white panel with the dark name and a green band with its trades
    im = Image.new("RGBA", (1280, 300), (246, 246, 242, 255))
    d = ImageDraw.Draw(im)
    d.text((640, 112), "SPARTANA", font=dr._font(pc.INTER_BL, 150), fill=(40, 60, 50), anchor="mm")
    d.rectangle([0, 214, 1280, 300], fill=(64, 168, 60))
    d.text((640, 257), "BIKE  ·  VENDITA  ·  NOLEGGIO  ·  RIPARAZIONI", font=dr._font(pc.INTER_B, 52),
           fill=(250, 250, 250), anchor="mm")
    d.rectangle([0, 0, 1279, 299], outline=(64, 168, 60), width=10)
    A.put("spartana_sign", im)
    # the bakery's lettering: warm brown on cream, a wheat ear each side
    im = Image.new("RGBA", (1600, 140), (240, 230, 206, 255))
    d = ImageDraw.Draw(im)
    fs = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    d.text((800, 72), "Panetteria Magliasino", font=dr._font(fs if os.path.exists(fs) else pc.INTER_B, 96),
           fill=(120, 64, 30), anchor="mm")
    for x0, s in ((90, 1), (1510, -1)):
        d.line([(x0, 120), (x0 + 30 * s, 20)], fill=(186, 140, 60), width=6)
        for k in range(5):
            y = 30 + 18 * k
            d.ellipse([x0 + 22 * s - 12 + 8 * s * (4 - k) * 0.4, y - 7, x0 + 22 * s + 12 + 8 * s * (4 - k) * 0.4, y + 7],
                      fill=(206, 160, 70))
    A.put("panetteria_sign", im)


def props_items(ground, spec):
    """Italy's bar umbrellas with a table and chairs (spec "props": [x, y, kind, heading deg])."""
    out = []
    for x, y, kind, hd in spec.get("props", []):
        sn, colli = PROPS[kind]
        z = spa.road_top(x, y)
        if z is None:
            z = ground(x, y)
        a = math.radians(hd)
        o = {"class": "TSStatic", "persistentId": bng.pid(), "position": [x, y, z], "shapeName": sn,
             "useInstanceRenderData": True,
             "rotationMatrix": [math.cos(a), -math.sin(a), 0.0, math.sin(a), math.cos(a), 0.0, 0.0, 0.0, 1.0],
             "collisionType": colli, "decalType": "None", "__parent": GROUP}
        out.append(o)
    return out


def add_props(root, items):
    if not items:
        return 0
    zi = bng.LevelFiles(root)
    gi = f"levels/{LEVEL_NAME}/main/MissionGroup/props/{GROUP}/items.level.json"
    old = [json.loads(l) for l in zi.read(gi).decode("utf-8").splitlines() if l.strip()] if gi in zi.NameToInfo else []
    data = ("\n".join(json.dumps(o, separators=(",", ":")) for o in old + items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename == gi:
                zo.writestr(inf, data)
            else:
                zo.keep(inf)
        if gi not in zi.NameToInfo:
            zo.writestr(zipfile.ZipInfo(gi, time.localtime()[:6]), data)
    return len(items)


def negozi_c_step(root, report=None, only=None):
    """One shape (and its decor) per site, as scuole_paladina_agno: a shape spanning Magliaso and Agno (1.5 km apart)
    would have its origin in the fields between them."""
    spec = json.load(open(SPEC))
    for name, ids, box in SITES:
        ids = [i for i in ids if not only or i in only]
        if not ids or not here(*box):
            continue
        spa.load_road_tops(root, box)
        pc.pura_cantonale_step(root, report and report.replace(".json", f"_{name}.json"), ids, spec_path=SPEC,
                               group=GROUP, name=name, prefix="nc", house_cls=spa.House, pictures=_pictures,
                               keep_shapes=("house_pv",))
    if not here(1500, -940, 1580, -880):
        return 0
    g = pc.Ground(root, f"levels/{LEVEL_NAME}")
    spa.load_road_tops(root, (1500, -940, 1580, -880))
    n = add_props(root, props_items(g, spec))
    spa._ROADS[:] = []
    print("negozi_c: %d café props of Italy placed" % n, flush=True)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(negozi_c_step(sys.argv[1], only=sys.argv[2].split(",") if len(sys.argv) > 2 else None))
