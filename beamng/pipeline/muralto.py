"""The houses round the station of Locarno by hand (2026-12-28, michi: "puoi modellare manualmente anche locarno vicino alla stazione"), FINISH step
"muralto": 30 houses from Largo Zorzi along Via Stazione to the crossing with Via San Gottardo and round the station square (muralto_case.py), in Muralto,
zone ti_m1_2; nothing elsewhere, nothing on a level that has them. The station itself belongs to "stazioni_ticino", the restaurant with the portal to
"mcd_locarno", the lower station of the funicular with the two houses beside it to "madonna_sasso": they stay as they are."""
import glob
import json
import os
import re
import sys

import airolo
import airolo_portale as ap
import bng
import case_kit as ck
import da_renato as dr
import gottardo_kit as gk
import muralto_case as mc
import numpy as np
import zone_steps
from case_kit import INTER_B, INTER_BL, SERIF
from config import LEVEL_NAME
from manno import cut
from manno_kit import doghe, mattoni
from manno_kit import materials as manno_materials
from muralto_kit import MURALTO
from PIL import Image, ImageDraw
from shapely import contains_xy, unary_union
from shapely.affinity import translate
from shapely.geometry import Polygon

cz = airolo.cz
GROUP = "muralto"
WHITE, INK, RED, BLUE = (240, 240, 236), (40, 42, 46), (206, 36, 44), (30, 78, 160)


def windows(A, rng):
    dark, grey, white, green = (62, 66, 72), (120, 128, 136), (228, 230, 228), (34, 74, 58)
    A.put("nas_g", cz.finestra(190, 200, rng, frame=grey, leaves=2, base=(40, 54, 68), sky=56))
    A.put("nas_g2", cz.finestra(190, 200, rng, frame=grey, leaves=2, blind=0.4, blind_col=white, base=(40, 54, 68), sky=44))
    A.put("fin_v", cz.finestra(130, 180, rng, frame=green, leaves=2, trans=0.32, curtain=0.18))
    A.put("fin_v2", cz.finestra(130, 180, rng, frame=green, leaves=2, trans=0.32, blind=0.3, blind_col=(206, 204, 190)))
    A.put("vet_v", cz.vetrina(300, 260, rng, frame=green, panes=3, trans=0.3))
    A.put("vet_g", ck.curtain_cell(300, 260, rng, frame=grey, mull=2, trans=0.75, base=(52, 74, 90), sky=54))
    A.put("vet_n", cz.vetrina(300, 260, rng, frame=(30, 32, 36), panes=2, base=(40, 44, 50)))
    A.put("spec", ck.curtain_cell(150, 270, rng, frame=(116, 148, 160), mull=1, trans=0.5, base=(112, 158, 176), sky=70))
    A.put("spec_b", ck.curtain_cell(150, 270, rng, frame=(116, 148, 160), mull=1, trans=0.5, base=(92, 136, 160), sky=56))
    A.put("vetrata", ck.curtain_cell(150, 540, rng, frame=(92, 100, 108), mull=1, trans=0.5, base=(58, 88, 118), sky=80))
    A.put("arco_g", cz.vetrina(260, 170, rng, frame=(112, 96, 74), panes=3, trans=0.4))
    A.put("buio", Image.new("RGBA", (24, 24), (34, 38, 44, 255)))
    A.put("silo_buio", Image.new("RGBA", (24, 24), (26, 27, 30, 255)))
    im = Image.new("RGBA", (330, 190), (166, 164, 160, 255))      # the lattice: square holes, the dark of the decks behind, a lit rim
    k = ImageDraw.Draw(im)
    for i in range(11):
        for j in range(6):
            x, y = 4 + i * 30, 6 + j * 31
            v = 30 + int(rng.integers(0, 16))
            k.rectangle([x, y, x + 22, y + 22], fill=(v, v + 2, v + 6))
            k.rectangle([x, y, x + 22, y + 4], fill=(92, 91, 90))
            k.rectangle([x, y, x + 4, y + 22], fill=(118, 116, 114))
    A.put("grigliato", im)
    im = sk_louvre((150, 40, 46))
    A.put("anta_r", im)


def sk_louvre(col, w=100, h=230):
    """A pair of closed shutters."""
    im = Image.new("RGBA", (w, h), (*col, 255))
    k = ImageDraw.Draw(im)
    for y in range(8, h - 6, 7):
        k.line([(6, y), (w // 2 - 5, y)], fill=tuple(int(c * 0.66) for c in col), width=2)
        k.line([(w // 2 + 5, y), (w - 7, y)], fill=tuple(int(c * 0.66) for c in col), width=2)
    k.rectangle([w // 2 - 1, 0, w // 2 + 1, h], fill=tuple(int(c * 0.45) for c in col))
    return im


def shop(A, rng, name, text, bg, fg, size, w=420, h=280, frame=(196, 198, 196), h1=0.2, low=None):
    """A shop window with its name on the fascia over the glass."""
    im = Image.new("RGBA", (w, h), (*bg, 255))
    im.paste(cz.vetrina(w - 8, int(h * (1 - h1)) - 4, rng, frame=frame, panes=3), (4, int(h * h1)))
    ImageDraw.Draw(im).text((w / 2, h * h1 / 2), text, font=cz.font(INTER_B, size), fill=fg, anchor="mm")
    if low:
        ImageDraw.Draw(im).rectangle([0, int(h * 0.82), w, h], fill=low)
    A.put(name, im)


def signs(A, rng):
    """Every name is a parody."""
    def board(n, t, w, h, bg, fg, s, fnt=INTER_B, **kw):
        A.put(n, cz.testo(t, w, h, (*bg, 255), (*fg, 255), s, fnt, **kw))
    board("serai", "SERAI KEBAB  TAKE AWAY", 560, 66, (236, 206, 90), RED, 40, INTER_BL)
    im = Image.new("RGBA", (640, 220), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    k.text((300, 72), "Rondinotta", font=cz.font(SERIF, 104), fill=(52, 70, 120, 255), anchor="mm")
    k.text((430, 172), "GARNI", font=cz.font(INTER_B, 74), fill=(196, 92, 60, 255), anchor="mm")
    A.put("rondinotta", im)
    board("gelateria", "GELATERIA STAZIONCINA", 560, 66, (244, 244, 238), RED, 38)
    board("ottica", "OTTICA REICHMUTO", 600, 60, (72, 58, 52), WHITE, 42)
    board("banca", "BANCA DELLO STATTO", 600, 64, (30, 74, 130), WHITE, 42)
    board("farmacia", "+  FARMACIA MURALTINA", 640, 64, (40, 140, 84), WHITE, 42)
    A.put("sensini", cut("Sensini", 400, 74, 66, (110, 60, 46), SERIF))
    A.put("sale", cut("Sale.", 200, 66, 62, WHITE, SERIF))
    board("librarto", "librarto  libri · Bücher", 460, 68, (236, 236, 230), INK, 34, SERIF)
    im = Image.new("RGBA", (340, 170), (24, 62, 140, 255))
    k = ImageDraw.Draw(im)
    k.rectangle([10, 10, 329, 159], outline=(240, 240, 240), width=4)
    k.text((206, 86), "JUSK", font=cz.font(INTER_BL, 80), fill=WHITE, anchor="mm")
    k.polygon([(22, 122), (50, 52), (78, 122)], fill=WHITE)
    A.put("jusk", im)
    A.put("ticinno", cut("ticinno.com", 360, 70, 58, WHITE))
    A.put("fiduciaria", cz.testo("FIDUCIARIA\nGROSSINI SA", 400, 90, (0, 0, 0, 0), (40, 60, 84, 255), 38, INTER_B))
    A.put("panino", cut("PANINETTO", 300, 46, 40, WHITE))
    im = cz.testo("VALLEROSSA", 560, 92, (232, 226, 210, 255), (110, 40, 40, 255), 62, SERIF)
    A.put("vallerossa", im)
    A.put("belcanto", cut("BELCANTO", 300, 46, 40, (240, 214, 210)))
    A.put("interdisco", cut("INTERDISCO", 300, 46, 40, (250, 222, 70)))
    A.put("seconda", cut("secondadonna", 300, 46, 40, WHITE))
    A.put("kingo_b", cut("KINGO OUTLET", 300, 46, 38, WHITE))
    A.put("lash_b", cut("LASH", 300, 46, 44, WHITE, INTER_BL))
    A.put("foglie", cut("DIVINE FOGLIE", 300, 45, 36, WHITE))
    for n, t, bg, fg, s, f in (("kingo", "KINGO OUTLET\nGRANDI FERME", (240, 240, 236), (92, 92, 90), 26, SERIF), ("lash", "LASH", (28, 28, 30), WHITE, 76, INTER_BL)):
        im = Image.new("RGBA", (260, 170), (*bg, 255))
        for i, row in enumerate(t.split("\n")):
            ImageDraw.Draw(im).text((130, 98 + 32 * i), row, font=cz.font(f, s), fill=fg, anchor="mm")
        A.put(n, im)
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))              # the painted rosette
    k = ImageDraw.Draw(im)
    rose = (186, 74, 74, 255)
    k.ellipse([4, 4, 155, 155], outline=rose, width=9)
    k.ellipse([44, 44, 115, 115], outline=rose, width=5)
    for i in range(12):
        a = i * np.pi / 6
        x, y = 80 + 54 * np.cos(a), 80 + 54 * np.sin(a)
        k.ellipse([x - 10, y - 10, x + 10, y + 10], fill=rose)
    for i in range(8):
        a = i * np.pi / 4
        k.line([(80, 80), (80 + 30 * np.cos(a), 80 + 30 * np.sin(a))], fill=rose, width=6)
    A.put("rosone", im)
    im = Image.new("RGBA", (640, 90), (0, 0, 0, 0))               # wrought iron, a long run
    k = ImageDraw.Draw(im)
    c = (54, 56, 60, 255)
    for y in (2, 80):
        k.rectangle([0, y, 640, y + 6], fill=c)
    for x in range(0, 640, 40):
        k.rectangle([x, 0, x + 4, 90], fill=c)
        k.ellipse([x + 8, 14, x + 36, 42], outline=c, width=4)
        k.ellipse([x + 8, 46, x + 36, 74], outline=c, width=4)
    A.put("ferro_b", im)
    board("mcocchik", "McOcchik", 360, 60, (196, 34, 42), WHITE, 44, INTER_BL)
    shop(A, rng, "silo_bar", "BAR SOLO", (234, 186, 60), (54, 44, 36), 38, low=(120, 132, 84))
    shop(A, rng, "silo_bigl", "LA BIGLIETTERIA FORT", (40, 104, 168), WHITE, 30, frame=(40, 104, 168))
    shop(A, rng, "silo_mac", "MACELLERIA STALDINI", (228, 224, 220), RED, 32, frame=(196, 44, 48), low=(206, 60, 62))
    A.put("barsolo", cut("BAR-SOLO", 420, 82, 78, (212, 56, 58), INTER_BL))
    A.put("autosolo", cut("AUTOSOLO", 620, 66, 64, (212, 56, 58), INTER_BL, spacing=20))
    A.put("macelleria", cut("MACELLERIA  STALDINI", 740, 62, 56, (212, 40, 46), INTER_BL))
    im = Image.new("RGBA", (360, 250), (226, 70, 120, 255))
    k = ImageDraw.Draw(im)
    for i in range(7):
        x = 10 + i * 50
        c = [(250, 220, 90), (90, 200, 190), (250, 250, 246), (80, 110, 190)][i % 4]
        k.ellipse([x + 12, 26 + (i % 3) * 12, x + 34, 48 + (i % 3) * 12], fill=(232, 180, 150))
        k.polygon([(x + 6, 150), (x + 14, 52 + (i % 3) * 12), (x + 34, 52 + (i % 3) * 12), (x + 42, 150)], fill=c)
    k.text((110, 200), "fitnesse", font=cz.font(INTER_BL, 50), fill=WHITE, anchor="mm")
    k.text((270, 200), "Qualità e sudore\nper tutto l'anno", font=cz.font(INTER_B, 14), fill=WHITE, anchor="mm")
    A.put("fitnesse", im)
    A.put("mildwest", cut("OLD MILD WEST", 680, 94, 76, (240, 226, 196), SERIF))
    A.put("burger", cut("BURGER", 210, 40, 36, (240, 226, 196), SERIF))
    A.put("steak", cut("STEAK HOUSE", 260, 42, 30, (240, 226, 196), SERIF))
    board("montaldini", "HOTEL GARNI\nMONTALDINI", 190, 120, (200, 34, 42), WHITE, 26)
    A.put("montaldini_t", cut("HOTEL MONTALDINI", 720, 88, 64, (196, 40, 44), INTER_BL))
    A.put("garbini", cut("FOTO GARBINI", 360, 42, 38, WHITE))
    A.put("kuono", cut("KUONO", 240, 42, 40, WHITE, INTER_BL))
    A.put("stivale", cut("OTTICA STIVALE", 360, 42, 36, WHITE))
    A.put("pausa", cut("PIZZERIA  SNACK  BAR PAUSA", 520, 24, 21, (60, 62, 66)))
    A.put("rivo", cut("RIVO GARNI", 340, 60, 44, (120, 118, 112), SERIF))
    A.put("garanio", cut("HOTEL GARANIO", 780, 102, 92, RED, INTER_BL))
    im = Image.new("RGBA", (300, 104), (232, 216, 176, 255))      # the frieze under the eaves of the tower, with the cross
    k = ImageDraw.Draw(im)
    for x in range(12, 300, 24):
        k.ellipse([x - 8, 12, x + 8, 28], outline=(170, 60, 54), width=4)
        k.arc([x - 12, 70, x + 12, 98], 180, 360, fill=(170, 60, 54), width=4)
    k.polygon([(126, 30), (174, 30), (174, 66), (150, 84), (126, 66)], fill=(196, 34, 40))
    k.rectangle([146, 38, 154, 70], fill=WHITE)
    k.rectangle([136, 48, 164, 56], fill=WHITE)
    A.put("fregio", im)


def textures():
    rng = np.random.default_rng(6600)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    for k in ("grata", "portone", "garage", "garage_b", "fiori", "bandiera_ch", "bandiera_ti"):
        A.pop(k)
    A.put("keb", cz.vetrina(300, 260, rng, frame=(196, 44, 44), panes=2, posters=(((0.04, 0.72, 0.6, 0.98), (206, 60, 50)), ((0.66, 0.1, 0.96, 0.5), (236, 170, 60)))))
    windows(A, rng)
    signs(A, rng)
    A, k = airolo.pack(A)
    print(f"{GROUP}: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"], f["mattoni"], f["doghe"] = ap.beton(rng), mattoni(rng), doghe(rng)
    return f, A


def _replace(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def old_shops(root, B, place=MURALTO, group=GROUP):
    """The automatic shop fronts and awnings of the old houses hang up to 2 m before their walls: they go with them (JUSK had the old board under its canopy)."""
    lv = f"levels/{LEVEL_NAME}"
    row = f"{lv}/main/MissionGroup/props/shopfronts/items.level.json"
    zi = bng.LevelFiles(root)
    if row not in zi.NameToInfo:
        return
    keep = [Polygon(place.uv(*q["poly"])).buffer(1.3) for k, q in place.data()["case"].items() if int(k) not in place.made]
    area = translate(unary_union([b.outline().buffer(1.2) for b in B]).difference(unary_union(keep)), *place.origin)
    new, lines, n = {}, [], 0
    for ln in zi.read(row).decode("utf-8").splitlines():
        o = json.loads(ln) if ln.strip() else {}
        sn = o.get("shapeName", "").lstrip("/")
        if sn.endswith(".dae") and re.search(r"/shop_(front|awning)_", sn) and sn in zi.NameToInfo:
            s, k, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), np.asarray(o.get("position", [0, 0, 0]), float), lambda c: contains_xy(area, c[..., 0], c[..., 1]))
            n += k
            if k and "<triangles" not in s:
                continue
            if k:
                new[sn] = s
        lines.append(ln)
    for sn, s in new.items():
        _replace(os.path.join(root, sn), s)
    _replace(os.path.join(root, row), "\n".join(lines) + "\n")
    print(f"{group}: {n} triangles of the old shop fronts gone", flush=True)


def green(root, B, place=MURALTO, group=GROUP):
    """No plant of the level stays inside a wall or under an arcade, no street object inside a wall."""
    walls, inside = (unary_union([translate(b.outline().buffer(-x), *place.origin) for b in B]) for x in (0.5, 1.2))
    gone = 0
    for f in glob.glob(os.path.join(root, "levels", LEVEL_NAME, "forest", "*.forest4.json")):
        with open(f, encoding="utf-8") as h:
            L = [x for x in h.read().splitlines() if x.strip()]
        P = np.array([json.loads(x)["pos"] for x in L], float).reshape(-1, 3)
        prop = np.array(['"prop_' in x for x in L], bool)
        bad = np.where(prop, contains_xy(inside, P[:, 0], P[:, 1]), contains_xy(walls, P[:, 0], P[:, 1]))
        if bad.any():
            gone += int(bad.sum())
            _replace(f, "".join(x + "\n" for x, b in zip(L, bad) if not b))
    print(f"{group}: {gone} plants out of the walls", flush=True)


def muralto_step(root, report=None):
    """report: a json file for what was done."""
    if not any(zone_steps.here(*b, r=zone_steps.NEAR) for b in zone_steps.PLACES[GROUP]) or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print(f"{GROUP}: not in this level, or there already: nothing done", flush=True)
        return None
    MURALTO.made.update(b.N for b in mc.CASE)
    r = ck.run_step(GROUP, mc.CASE, textures, root, report, origin_z=200.0, near=60.0, mats=manno_materials)
    B = [b() for b in mc.CASE]
    old_shops(root, B)
    green(root, B)
    return r


if __name__ == "__main__":
    muralto_step(sys.argv[1])
