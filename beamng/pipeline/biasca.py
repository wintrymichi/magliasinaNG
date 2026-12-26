"""The centre of Biasca by hand (2026-12-26, michi: "vai tutti", number 7 of the list), FINISH step "biasca": the church of San
Pietro e Paolo over the village (biasca_pietro.py), San Carlo (biasca_carlo.py), the houses along Via Lucomagno, Contrada
Cavalier Pellanda and the Vecchio Borgo (biasca_paese.py). Zone ti_1_5; nothing elsewhere, nothing on a level that has them."""
import os
import sys

import airolo
import airolo_portale as ap
import cadenazzo_kit as cz
import case_kit as ck
import gottardo_kit as gk
import luoghi
import numpy as np
from biasca_kit import BIASCA, corsi, materials
from case_kit import INTER_B, SERIF
from config import LEVEL_NAME
from facciate import panel_door
from PIL import Image, ImageDraw, ImageFilter

GROUP = "biasca"
STONE, STONE_D = (176, 170, 156), (120, 114, 104)


def leaded(w, h, rng, tint, step=22):
    """A church window: small leaded panes with a little colour."""
    im = Image.new("RGBA", (w, h), (40, 44, 50, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, h, step):
        for x in range(0, w, step):
            c = np.asarray(tint[rng.integers(len(tint))], float) * rng.uniform(0.75, 1.15)
            d.rectangle([x + 1, y + 1, x + step - 2, y + step - 2], fill=tuple(int(min(255, q)) for q in c))
    return im


def rose(n=320):
    """A round window of San Carlo: dark glass between a cross and eight spokes of lead."""
    im = Image.new("RGBA", (n, n), (62, 70, 78, 255))
    d = ImageDraw.Draw(im)
    c, r = n / 2, 0.3 * n
    P = [(c + r * np.cos(np.pi / 8 + i * np.pi / 4), c + r * np.sin(np.pi / 8 + i * np.pi / 4)) for i in range(8)]
    d.polygon(P, fill=(78, 88, 98))
    d.polygon([(c - r, c - 0.4 * r), (c + 0.2 * r, c - r), (c + 0.6 * r, c - 0.8 * r), (c - 0.6 * r, c + 0.7 * r)], fill=(98, 108, 118))
    lead, w = (150, 150, 146), max(3, n // 60)
    d.line([*P, P[0]], fill=lead, width=w)
    for q in P:
        d.line([q, (c + (q[0] - c) * 1.8, c + (q[1] - c) * 1.8)], fill=lead, width=w)
    for x in (c - r * 0.38, c, c + r * 0.38):
        d.line([(x, c - r), (x, c + r)], fill=lead, width=w)
        d.line([(c - r, x), (c + r, x)], fill=lead, width=w)
    d.ellipse([1, 1, n - 2, n - 2], outline=(120, 118, 112), width=2 * w)
    return im


def lattice(w, h):
    """A tall window of San Carlo: dark glass in a lattice of lead, one paler pane at its head."""
    im = Image.new("RGBA", (w, h), (56, 60, 66, 255))
    d = ImageDraw.Draw(im)
    d.polygon([(0, h * 0.2), (w, h * 0.42), (w, h * 0.6), (0, h * 0.36)], fill=(76, 82, 88))
    d.ellipse([w * 0.26, h * 0.06, w * 0.74, h * 0.06 + w * 0.48], outline=(132, 142, 118), width=6)
    for x in np.linspace(0, w, 6):
        d.line([(x, 0), (x, h)], fill=(112, 112, 108), width=3)
    for y in np.linspace(0, h, 13):
        d.line([(0, y), (w, y)], fill=(112, 112, 108), width=3)
    return im


def church_door(w, h):
    """San Carlo's south door: a fan of glass over a carved lintel, two brown leaves."""
    im = Image.new("RGBA", (w, h), (70, 80, 88, 255))
    d = ImageDraw.Draw(im)
    y = h * 0.4
    for a in np.linspace(np.pi, 2 * np.pi, 9):
        d.line([(w / 2, y), (w / 2 + w * np.cos(a), y + w * np.sin(a))], fill=(156, 158, 156), width=4)
    for r in (0.18, 0.34):
        d.arc([w / 2 - r * w, y - r * w, w / 2 + r * w, y + r * w], 180, 360, fill=(156, 158, 156), width=4)
    d.rectangle([0, y, w, y + 0.07 * h], fill=(168, 164, 156))
    im.paste(panel_door(w, int(h * 0.53) + 1, (92, 50, 36)), (0, int(h * 0.47)))
    return im


def loggia(n, w, h):
    """Arches on small columns before an ochre wall, stone round them."""
    im = Image.new("RGBA", (w, h), (*STONE, 255))
    d = ImageDraw.Draw(im)
    p = w / n
    for i in range(n):
        x0, x1 = i * p + 0.12 * p, (i + 1) * p - 0.12 * p
        r = (x1 - x0) / 2
        top = 0.1 * h
        d.pieslice([x0, top, x1, top + 2 * r], 180, 360, fill=(158, 88, 52))
        d.rectangle([x0, top + r, x1, h], fill=(176, 100, 58))
        d.rectangle([x0, top + r, x0 + 0.16 * p, h], fill=(132, 72, 44))
        d.arc([x0 - 4, top - 4, x1 + 4, top + 2 * r + 4], 180, 360, fill=(204, 196, 180), width=5)
    if n == 5:                                                    # the round window behind the middle arches
        r = 0.36 * h
        disc = Image.new("L", (w, h), 0)
        ImageDraw.Draw(disc).ellipse([w / 2 - r, 0.62 * h - r, w / 2 + r, 0.62 * h + r], fill=255)
        a, m = np.asarray(im).copy(), np.asarray(disc) > 0
        m &= a[..., 0].astype(int) - a[..., 2] > 60
        a[m] = (58, 54, 54, 255)
        im = Image.fromarray(a)
        d = ImageDraw.Draw(im)
    for i in range(1, n):                                         # the columns with base and capital
        x = i * p
        d.rectangle([x - 0.07 * p, 0.1 * h + p * 0.38, x + 0.07 * p, h], fill=(206, 200, 186))
        d.rectangle([x + 0.03 * p, 0.1 * h + p * 0.38, x + 0.07 * p, h], fill=(164, 158, 144))
        for y in (0.1 * h + p * 0.36, h - 14):
            d.rectangle([x - 0.12 * p, y, x + 0.12 * p, y + 12], fill=(216, 210, 196))
    return im


def bell(w, h):
    """An opening of the belfry: the dark room, a bell in it."""
    im = Image.new("RGBA", (w, h), (34, 34, 36, 255))
    d = ImageDraw.Draw(im)
    c, y = w / 2, h * 0.34
    d.rectangle([0, y - 10, w, y - 2], fill=(74, 60, 48))
    d.polygon([(c - 0.17 * w, y), (c + 0.17 * w, y), (c + 0.24 * w, y + 0.24 * h), (c + 0.36 * w, y + 0.33 * h), (c - 0.36 * w, y + 0.33 * h), (c - 0.24 * w, y + 0.24 * h)],
              fill=(92, 84, 58))
    d.line([(c - 0.1 * w, y + 4), (c - 0.18 * w, y + 0.26 * h)], fill=(142, 130, 92), width=5)
    return im


def fresco(w, h, rng):
    """The faded painting over the church door: Christ between the two apostles."""
    im = Image.new("RGB", (w, h), (176, 164, 140))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, int(h * 0.62)], fill=(122, 132, 140))
    for x, robe, cloak, s in ((0.5, (150, 74, 60), (74, 88, 116), 1.0), (0.23, (92, 104, 120), (178, 146, 86), 0.86), (0.77, (92, 112, 88), (156, 82, 66), 0.86)):
        X, H = x * w, s * h * 0.86
        y = h
        d.ellipse([X - 0.12 * H, y - H * 1.02, X + 0.12 * H, y - 0.78 * H], fill=(204, 176, 104))
        d.polygon([(X - 0.14 * H, y - 0.74 * H), (X + 0.14 * H, y - 0.74 * H), (X + 0.24 * H, y), (X - 0.24 * H, y)], fill=robe)
        d.polygon([(X - 0.14 * H, y - 0.74 * H), (X + 0.02 * H, y - 0.74 * H), (X + 0.2 * H, y), (X - 0.24 * H, y)], fill=cloak)
        d.ellipse([X - 0.065 * H, y - 0.98 * H, X + 0.065 * H, y - 0.8 * H], fill=(196, 158, 126))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.5)), np.float32)
    lo = np.asarray(Image.fromarray((rng.random((9, 14)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32)[..., None] / 255
    a = a * (0.72 - 0.3 * lo) + np.array([198, 188, 168.0]) * (0.28 + 0.3 * lo)      # worn by the weather
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    ImageDraw.Draw(out).rectangle([0, 0, w - 1, h - 1], outline=(150, 104, 78), width=6)
    return out


def dial(n=360):
    """The tower's clock: a pale painted face with Roman figures."""
    im = Image.new("RGBA", (n, n), (214, 206, 186, 255))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([4, 4, n - 5, n - 5], outline=(110, 84, 62), width=10)
    d.ellipse([0.2 * n, 0.2 * n, 0.8 * n, 0.8 * n], outline=(150, 128, 98), width=4)
    f = cz.font(SERIF, int(n * 0.1))
    for i, t in enumerate(("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
        a = np.radians(30 * i - 90)
        d.text((c + 0.375 * n * np.cos(a), c + 0.375 * n * np.sin(a)), t, font=f, fill=(66, 52, 44), anchor="mm")
    for a, r, w in ((np.radians(-150), 0.22, 11), (np.radians(-36), 0.32, 7)):
        d.line([(c, c), (c + r * n * np.cos(a), c + r * n * np.sin(a))], fill=(40, 36, 34), width=w)
    return im


def churches(A, rng):
    A.put("nero", Image.new("RGBA", (24, 48), (34, 34, 36, 255)))
    b = leaded(84, 250, rng, ((70, 78, 88), (84, 88, 90), (92, 84, 66)), 14)
    A.put("bifora", b)
    A.put("feritoia", leaded(60, 180, rng, ((66, 74, 84), (80, 84, 86)), 12))
    A.put("grata", airolo.cz.finestra(90, 180, rng, frame=(70, 66, 60), leaves=1, base=(44, 46, 48)))
    A.put("portale", panel_door(230, 360, (98, 68, 48)))
    A.put("affresco", fresco(400, 240, rng))
    A.put("lunetta", leaded(220, 160, rng, ((86, 96, 108), (102, 108, 112)), 26))
    A.put("campana", bell(90, 280))
    A.put("orologio", dial())
    A.put("rosone", rose())
    A.put("oculo", rose(200))
    A.put("vetrata", lattice(130, 380))
    A.put("portale_c", church_door(260, 480))
    A.put("loggia5", loggia(5, 520, 270))
    A.put("loggia3", loggia(3, 320, 270))


def signs(A, rng):
    """The shop signs, every name a parody (michi: all company names), and the windows of the special houses."""
    board = lambda n, t, w, h, bg, fg, s, fnt=INTER_B, **kw: A.put(n, cz.testo(t, w, h, (*bg, 255) if len(bg) == 3 else bg, (*fg, 255), s, fnt, **kw))
    W, K = (240, 240, 234), (40, 38, 36)
    board("comunale", "CASA COMUNALE", 420, 60, (196, 192, 184), (60, 58, 56), 44, SERIF)
    board("pretorio", "PRETORIO", 470, 84, (206, 124, 92), (62, 34, 30), 68, SERIF)
    board("statto", "BANCA STATTO", 620, 80, (112, 48, 44), W, 62)
    board("farmacia", "FARMACIA", 620, 84, (236, 214, 190), (84, 88, 92), 74)
    board("zurigo", "Z  ZURICCO", 440, 104, (240, 240, 238), (36, 98, 176), 60)
    board("kebab", "PIZZERIA DA LEA", 700, 84, (32, 30, 32), (240, 204, 52), 60)
    board("gambirinus", "gambirinus  SNACK BAR", 760, 102, (30, 30, 32), W, 56)
    board("natura", "ERBE E NATURA", 420, 70, (92, 134, 76), W, 46)
    board("cicala", "CICALA 99", 460, 76, (30, 30, 32), W, 54)
    board("macelleria", "Macelleria Reginetta", 480, 120, W, (38, 54, 120), 44, SERIF)
    board("snack", "SNACK BAR", 440, 72, (142, 40, 46), W, 54)
    board("trattoria", "TRATTORIA", 440, 66, (214, 172, 138), (136, 88, 74), 50)
    board("papi", "Caffe Papi", 280, 74, (236, 182, 162), (84, 58, 54), 48, SERIF)
    board("conto", "F.lli Conto", 300, 58, (206, 82, 54), (246, 196, 140), 42, SERIF)
    board("valiante", "VALIANTE\nBanca", 200, 200, (30, 62, 128), W, 34)
    board("bellotto", "BELLOTTO\nottica", 200, 200, (178, 178, 120), (44, 50, 44), 32)
    board("bisca", "Bar\nBisca", 180, 180, (34, 32, 34), W, 46, SERIF)
    b = Image.new("RGBA", (200, 300), (*K, 255))                  # the beer sign with the coffee's yellow foot
    k = ImageDraw.Draw(b)
    k.rectangle([0, 0, 200, 84], fill=(238, 238, 232))
    k.rectangle([0, 210, 200, 300], fill=(248, 214, 32))
    k.text((100, 42), "ELCHHOF", font=cz.font(INTER_B, 36), fill=(196, 60, 40), anchor="mm")
    k.multiline_text((100, 146), "SNACK BAR\nINDIANO", font=cz.font(INTER_B, 32), fill=W, anchor="mm", align="center")
    k.multiline_text((100, 255), "CHICCO\nD'ARGENTO", font=cz.font(INTER_B, 28), fill=(150, 34, 34), anchor="mm", align="center")
    A.put("indiano", b)
    c = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    k = ImageDraw.Draw(c)
    k.rectangle([40, 2, 80, 118], fill=(24, 132, 66, 255))
    k.rectangle([2, 40, 118, 80], fill=(24, 132, 66, 255))
    A.put("croce", c)
    f = Image.new("RGBA", (160, 160), (196, 34, 42, 255))         # the commune's colours
    ImageDraw.Draw(f).polygon([(0, 160), (160, 0), (160, 160)], fill=(236, 200, 60))
    A.put("bandiera_bi", f)
    A.put("fin_g", cz.finestra(150, 170, rng, frame=(78, 80, 84), leaves=2, curtain=0.12))
    v = cz.finestra(130, 180, rng, frame=(112, 72, 50), leaves=2, base=(150, 152, 150), curtain=0.3)
    k = ImageDraw.Draw(v)
    for x in (22, 42, 86, 106):
        k.line([(x, 8), (x, 172)], fill=(112, 72, 50), width=3)
    for y in (42, 76, 110, 144):
        k.line([(6, y), (124, y)], fill=(112, 72, 50), width=3)
    A.put("fin_br", v)
    A.put("arco_m", cz.vetrina(220, 310, rng, frame=(54, 44, 40), panes=2, trans=0.3))
    A.put("persiana", airolo.sk.louvre(150, 280, col=(226, 224, 218)))
    A.put("tapparella", airolo.sk.louvre(240, 150, col=(86, 66, 56)))
    g = Image.new("RGBA", (110, 500), (126, 146, 150, 255))
    k = ImageDraw.Draw(g)
    for x in range(0, 111, 27):
        k.line([(x, 0), (x, 500)], fill=(84, 96, 98), width=4)
    for y in range(0, 500, 62):
        k.line([(0, y), (110, y)], fill=(84, 96, 98), width=4)
    A.put("vetro", g)


def textures():
    rng = np.random.default_rng(1512)
    A = airolo.Pictures()
    airolo.finestre(A, rng)
    churches(A, rng)
    signs(A, rng)
    A, k = airolo.pack(A)
    print(f"biasca: pictures at {k:.2f} of their size", flush=True)
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    f["corsi"] = corsi(rng)
    return f, A


def buildings():
    from biasca_carlo import SanCarlo
    from biasca_paese import CASE
    from biasca_pietro import SanPietro
    return [SanPietro, SanCarlo, *CASE]


def biasca_step(root, report=None):
    """report: a json file for what was done."""
    if not luoghi.places("biasca") or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("biasca: not in this level, or there already: nothing done", flush=True)
        return None
    B = buildings()
    BIASCA.made.update(b.N for b in B if b.N is not None)
    return ck.run_step(GROUP, B, textures, root, report, origin_z=310.0, near=90.0, mats=materials)


if __name__ == "__main__":
    biasca_step(sys.argv[1])
