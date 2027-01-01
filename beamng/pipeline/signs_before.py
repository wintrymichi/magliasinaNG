"""The chain signs as they were drawn up to v3.8: parodies of the real names. Only sign_names.py and hand_signs.py read this, to know them in the
pictures of a level already built; the modules of buildings made by hand draw their old signs with emblem() (hand_signs.py changes them). It can go once no level of before 2027 is worked on."""
import math
import shopfronts as sf
from config import ZONE
from signs_ch import _font

SS = sf.SS
BRANDS = {
    "coop_city": (r"coop ?city", "Coup City", "", (255, 255, 255), (232, 96, 22), (232, 96, 22), "sans", "bar"),
    "coop_pronto": (r"coop ?pronto", "Coup", "Pronto", (255, 255, 255), (232, 96, 22), (20, 70, 150), "sans", None),
    "coop": (r"^coop\b", "Coup", "", (255, 255, 255), (232, 96, 22), (232, 96, 22), "sans", "bar"),
    "migrolino": (r"migrolino", "migrulino", "", (255, 255, 255), (255, 110, 10), (90, 170, 60), "sans", "dot"),
    "migrosbank": (r"migros ?bank|banca migros", "Banca MIGRUS", "", (0, 90, 60), (255, 255, 255), (255, 255, 255), "sans", None),
    "voi": (r"^voi\b", "VUI", "", (255, 102, 0), (255, 255, 255), (255, 255, 255), "sans", None),
    "migros": (r"^migros", "MIGRUS", "", (255, 255, 255), (255, 102, 0), (255, 102, 0), "sans", "M"),
    "denner": (r"denner", "DINNER", "", (210, 16, 30), (255, 255, 255), (255, 206, 0), "sans_it", "swoosh"),
    "lidl": (r"lidl", "LIDAL", "", (0, 72, 160), (255, 214, 0), (226, 0, 26), "sans", "ring"),
    "aldi": (r"aldi", "ALDA", "", (0, 30, 95), (255, 255, 255), (255, 140, 0), "sans", "stripes"),
    "manor": (r"manor", "MANOIR", "", (255, 255, 255), (220, 0, 30), (220, 0, 30), "serif", None),
    "volg": (r"volg", "Valg", "", (255, 206, 0), (205, 20, 35), (205, 20, 35), "sans", None),
    "spar": (r"\bspar\b", "SPARR", "", (255, 255, 255), (225, 30, 40), (0, 130, 60), "sans", "tree"),
    "crai": (r"\bcrai\b", "CRAU", "supermercato", (255, 255, 255), (210, 20, 40), (0, 140, 70), "sans", "dot"),
    "jumbo": (r"jumbo", "JUMBU", "", (255, 214, 0), (230, 70, 10), (230, 70, 10), "sans", None),
    "postfinance": (r"postfinance", "PastFinance", "", (255, 204, 0), (20, 20, 20), (220, 0, 20), "sans", "fork"),
    "posta": (r"\bpost[ae]?\b|la posta", "LA PASTA", "", (255, 204, 0), (20, 20, 20), (220, 0, 20), "sans", "fork"),
    "ubs": (r"\bubs\b", "UBZ", "", (255, 255, 255), (20, 20, 20), (210, 0, 0), "serif", "keys"),
    "raiffeisen": (r"raiffeisen", "RAIFFBEISEN", "", (255, 255, 255), (20, 20, 20), (225, 0, 25), "sans", "gable"),
    "bancastato": (r"banca ?stato", "BancaStata", "", (255, 255, 255), (200, 16, 46), (200, 16, 46), "sans", "square"),
    "mcdonalds": (r"mcdonald", "McDonnell's", "", (205, 10, 20), (255, 196, 30), (255, 196, 30), "sans", "humps"),
    "ikea": (r"ikea", "IKAE", "", (0, 81, 186), (0, 81, 186), (255, 218, 26), "sans", "oval"),
    "mediamarkt": (r"media ?markt", "Media Murkt", "", (223, 0, 0), (255, 255, 255), (255, 255, 255), "sans_it", None),
    "decathlon": (r"decathlon", "DECATHLAN", "", (0, 125, 190), (255, 255, 255), (255, 255, 255), "sans_it", None),
    "conforama": (r"conforama", "Comforama", "", (225, 0, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "poltronesofa": (r"poltronesof", "Poltronasofà", "", (200, 20, 30), (255, 255, 255), (255, 255, 255), "sans_it", None),
    "zara": (r"\bzara\b", "ZARRA", "", (255, 255, 255), (15, 15, 15), (15, 15, 15), "serif", None),
    "hm": (r"h&m", "H&N", "", (255, 255, 255), (225, 0, 20), (225, 0, 20), "script", None),
    "lahalle": (r"la halle", "La Hall", "", (200, 0, 40), (255, 255, 255), (255, 255, 255), "sans", None),
    "tigota": (r"tigot", "Tigatà", "", (0, 150, 90), (255, 255, 255), (255, 120, 170), "sans", None),
    "hilti": (r"hilti", "HILTY", "", (210, 5, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "salt": (r"^salt$", "sald.", "", (15, 15, 15), (255, 255, 255), (255, 255, 255), "sans", None),
    "qualipet": (r"qualipet", "Qualipat", "", (0, 140, 70), (255, 255, 255), (255, 210, 0), "sans", "paw"),
    "mcoptik": (r"mcoptik", "Occhio di Lince", "", (90, 30, 120), (255, 255, 255), (255, 255, 255), "sans", "glasses"),
    "brico": (r"brico", "BRICKO", "", (240, 120, 0), (255, 255, 255), (255, 255, 255), "sans", None),
    "pangas": (r"pangas", "PenGas", "Gas & More", (0, 90, 170), (255, 255, 255), (255, 255, 255), "sans", None),
    "emilfrey": (r"emil[y]? frey", "Emil Fray", "Autocentro", (0, 50, 120), (255, 255, 255), (220, 220, 220), "sans", "car"),
    "mercedes": (r"mercedes", "Mercedez", "Autosalone", (30, 30, 34), (220, 222, 226), (170, 172, 176), "serif", "star3"),
    "bmw": (r"\bbmw\b", "BMV", "Garage", (255, 255, 255), (20, 60, 140), (20, 120, 210), "sans", "quarters"),
    "porsche": (r"porsche", "PORSHE", "Centro", (20, 20, 20), (215, 175, 90), (215, 175, 90), "serif", None),
    "jeep": (r"\bjeep\b", "Jeepp", "4x4", (50, 70, 45), (255, 255, 255), (255, 255, 255), "sans", "car"),
    "toyota": (r"toyota", "TOYODA", "", (235, 10, 30), (255, 255, 255), (255, 255, 255), "sans", "oval"),
    # the chains of the rest of Ticino (2026-12-22), in OpenStreetMap there and none of them in the Malcantone
    "otto": (r"otto'?s\b", "OTTU'S", "", (215, 20, 30), (255, 255, 255), (255, 220, 0), "sans_it", None),
    "landi": (r"\blandi\b", "LENDI", "", (0, 105, 60), (255, 255, 255), (255, 210, 0), "sans", None),
    "topcc": (r"top ?cc", "TopCiCi", "", (0, 80, 160), (255, 255, 255), (230, 40, 40), "sans", None),
    "aligro": (r"aligro", "Aligru", "", (200, 20, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "obi": (r"^obi\b", "UBI", "", (255, 110, 0), (255, 255, 255), (255, 255, 255), "sans", None),
    "interdiscount": (r"interdiscount", "Interdiscaunt", "", (230, 0, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "fust": (r"^(dipl\.? ing\.? )?fust\b", "FUSTO", "", (225, 0, 25), (255, 255, 255), (255, 255, 255), "sans", None),
    "swisscom": (r"swisscom", "Swisskam", "", (255, 255, 255), (17, 40, 120), (220, 0, 40), "sans", None),
    "sunrise": (r"^sunrise", "Sunroise", "", (225, 20, 40), (255, 255, 255), (255, 255, 255), "sans", None),
    "mobilezone": (r"mobilezone", "mobilozone", "", (255, 255, 255), (230, 0, 60), (230, 0, 60), "sans", None),
    "intersport": (r"intersport", "INTERSPURT", "", (0, 60, 140), (255, 255, 255), (230, 0, 30), "sans_it", None),
    "ochsner": (r"ochsner", "OXNER", "", (255, 255, 255), (225, 0, 25), (225, 0, 25), "sans", None),
    "dosenbach": (r"dosenbach", "Dosenbak", "", (0, 90, 60), (255, 255, 255), (255, 255, 255), "sans", None),
    "ca": (r"^c&a", "C&E", "", (255, 255, 255), (0, 80, 160), (220, 0, 30), "serif", None),
    "kkiosk": (r"^k kiosk", "k kiusk", "", (255, 220, 0), (20, 20, 20), (20, 20, 20), "sans", "paper"),
    "burgerking": (r"burger king", "Burger Kong", "", (120, 40, 20), (255, 190, 40), (220, 40, 30), "sans", None),
    "starbucks": (r"starbucks", "Starbocks", "", (0, 100, 65), (255, 255, 255), (255, 255, 255), "sans", "cup"),
    "subway": (r"^subway", "Subwoy", "", (0, 120, 60), (255, 205, 0), (255, 255, 255), "sans_it", None),
    "amavita": (r"amavita", "Amavito", "Farmacia", (255, 255, 255), (0, 140, 65), (0, 140, 65), "sans", "cross"),
    "sunstore": (r"sun ?store", "Sun Stare", "Farmacia", (255, 255, 255), (0, 140, 65), (255, 190, 0), "sans", "cross"),
    "fielmann": (r"fielmann", "Fielmunn", "", (0, 110, 70), (255, 255, 255), (255, 255, 255), "sans", "glasses"),
    "visilab": (r"visilab", "Visilub", "", (255, 255, 255), (0, 90, 170), (0, 90, 170), "sans", "glasses"),
    "maxizoo": (r"maxi ?zoo|fressnapf", "Maxi Zuu", "", (215, 15, 30), (255, 255, 255), (255, 255, 255), "sans", "paw"),
    "corner": (r"corn[eè]r", "Cornar Banca", "", (255, 255, 255), (0, 70, 60), (0, 70, 60), "serif", None),
    "bps": (r"popolare di sondrio|\bbps\b", "Banca Popolare di Sundrio", "", (255, 255, 255), (0, 80, 150), (0, 80, 150), "sans", None),
    "creditsuisse": (r"credit suisse", "Credit Souisse", "", (255, 255, 255), (0, 50, 100), (0, 50, 100), "sans", None),
    "ibis": (r"^ibis", "ibiz", "HOTEL", (200, 20, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "novotel": (r"novotel", "NOVUTEL", "HOTEL", (0, 60, 140), (255, 255, 255), (255, 255, 255), "sans", None),
    "volkswagen": (r"volkswagen|^vw\b", "Volkswogen", "Garage", (0, 30, 80), (255, 255, 255), (255, 255, 255), "sans", "car"),
    "audi": (r"^audi\b", "Audy", "Garage", (20, 20, 20), (255, 255, 255), (220, 0, 40), "sans", "car"),
    "skoda": (r"[sš]koda", "Skuda", "Garage", (0, 90, 50), (255, 255, 255), (120, 220, 120), "sans", "car"),
    "renault": (r"renault", "Renoult", "Garage", (255, 210, 0), (20, 20, 20), (20, 20, 20), "sans", "car"),
    "fiat": (r"^fiat\b", "Fiot", "Garage", (150, 20, 35), (255, 255, 255), (255, 255, 255), "sans", "car"),
    "ford": (r"^ford\b", "Furd", "Garage", (0, 50, 130), (255, 255, 255), (255, 255, 255), "sans", "car"),
    "honda": (r"\bhonda\b", "Hondo", "Garage", (255, 255, 255), (210, 0, 20), (210, 0, 20), "sans", "car"),
    "peugeot": (r"peugeot", "Peugeat", "Garage", (20, 20, 20), (255, 255, 255), (255, 255, 255), "sans", "car"),
    "lexus": (r"\blexus\b", "Lexos", "Garage", (30, 30, 34), (255, 255, 255), (170, 172, 176), "serif", "car"),
    "kfc": (r"^kfc\b|kentucky fried", "KFG", "", (200, 16, 30), (255, 255, 255), (255, 255, 255), "sans", None),
    "axa": (r"^axa\b", "AXO", "", (0, 0, 130), (255, 255, 255), (220, 40, 30), "sans", None),
    "casa": (r"^casa$", "CESA", "", (255, 255, 255), (20, 20, 20), (220, 0, 40), "sans", None),
    "volvo": (r"^volvo\b", "Volvu", "Garage", (20, 40, 90), (255, 255, 255), (255, 255, 255), "serif", "car"),
}
# coffee, beer and ice cream on the umbrellas: (name, canopy, second panel colour, print letters)
COFFEE = (("Chicco d'Oru", (95, 50, 25), (205, 160, 70), (240, 210, 130)), ("Lavazzo", (20, 35, 90), (240, 240, 240), (255, 255, 255)),
          ("Ully", (200, 20, 30), (240, 240, 240), (255, 255, 255)), ("Segafreddo", (25, 25, 25), (200, 20, 30), (255, 255, 255)))
BEER = (("Feldschlössken", (190, 20, 30), (240, 240, 240), (255, 255, 255)), ("Birra Moretta", (235, 225, 200), (150, 30, 30), (150, 30, 30)),
        ("Heinekin", (0, 110, 50), (240, 240, 240), (255, 255, 255)), ("Birra Bianchetti", (240, 240, 240), (20, 70, 150), (20, 70, 150)))
GELATO = (("Gelati Mutta", (240, 120, 160), (255, 255, 255), (255, 255, 255)), ("Algidu", (220, 20, 40), (255, 255, 255), (255, 255, 255)))
POST = ((255, 204, 0), (20, 20, 20), (220, 0, 20))


def icon(sk, name, box, fg, bg):
    """A small picture of the kind in the square box."""
    x0, y0, x1, y1 = box
    s = min(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    U = lambda u, v: (cx + (u - 0.5) * s, cy + (v - 0.5) * s)
    fg, bg = tuple(fg), tuple(bg)
    w = max(1.5, s * 0.07)
    if name == "M":
        sk.text("Mg", (*U(0.0, 0.05), *U(1.0, 0.95)), "sans", fg)     # not the single M of the real mark
    elif name == "keys":
        for a in (0.0, 2.094, 4.189):
            ca, sa = math.cos(a - 1.5708), math.sin(a - 1.5708)
            sk.line([U(0.5, 0.55), U(0.5 + 0.38 * ca, 0.55 + 0.38 * sa)], fg, w)
            u, v = 0.5 + 0.38 * ca, 0.55 + 0.38 * sa
            sk.ellipse(*U(u - 0.09, v - 0.09), *U(u + 0.09, v + 0.09), outline=fg, width=w)
    elif name == "gable":
        sk.rect(*U(0.06, 0.06), *U(0.94, 0.94), fill=fg)
        sk.line([U(0.18, 0.58), U(0.5, 0.24), U(0.82, 0.58)], bg, w * 1.4)   # one gable, not the crossed boards
        sk.rect(*U(0.3, 0.7), *U(0.7, 0.8), fill=bg)
    elif name == "tree":
        sk.ellipse(*U(0.04, 0.04), *U(0.96, 0.96), fill=bg, outline=(225, 30, 40), width=w)
        sk.poly([U(0.5, 0.14), U(0.78, 0.74), U(0.22, 0.74)], fg)
        sk.rect(*U(0.46, 0.74), *U(0.54, 0.86), fill=fg)
    elif name == "ring":
        sk.ellipse(*U(0.04, 0.04), *U(0.96, 0.96), fill=(255, 214, 0), outline=(226, 0, 26), width=w * 1.2)
    elif name == "stripes":
        for i, col in enumerate(((255, 140, 0), (255, 210, 0), (110, 190, 235))):
            o = 0.22 * i
            sk.poly([U(0.1 + o, 0.9), U(0.26 + o, 0.9), U(0.56 + o, 0.1), U(0.4 + o, 0.1)], col)
    elif name == "humps":
        for i in range(3):
            sk.arc((*U(0.06 + 0.29 * i, 0.2), *U(0.36 + 0.29 * i, 1.4)), 180, 360, fg, w * 1.6)
    elif name == "oval":
        sk.ellipse(*U(0.0, 0.2), *U(1.0, 0.8), fill=fg)
    elif name == "quarters":
        sk.ellipse(*U(0.06, 0.06), *U(0.94, 0.94), fill=(20, 20, 20))
        sk.d.pieslice([v * SS for v in (*U(0.16, 0.16), *U(0.84, 0.84))], 180, 270, fill=(20, 120, 210))
        sk.d.pieslice([v * SS for v in (*U(0.16, 0.16), *U(0.84, 0.84))], 0, 90, fill=(20, 120, 210))
        sk.d.pieslice([v * SS for v in (*U(0.16, 0.16), *U(0.84, 0.84))], 90, 180, fill=(255, 255, 255))
        sk.d.pieslice([v * SS for v in (*U(0.16, 0.16), *U(0.84, 0.84))], 270, 360, fill=(255, 255, 255))
    elif name == "dot":
        sk.ellipse(*U(0.3, 0.3), *U(0.7, 0.7), fill=fg)
    elif name == "swoosh":
        sk.arc((*U(-0.2, -0.6), *U(1.2, 0.95)), 30, 150, fg, w * 1.5)
    else:
        sf.icon(sk, name, box, fg, bg)


def fork_logo(sk, box, red, white):
    """A red square with a white fork."""
    x0, y0, x1, y1 = box
    s = min(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    U = lambda u, v: (cx + (u - 0.5) * s, cy + (v - 0.5) * s)
    sk.rect(*U(0.06, 0.06), *U(0.94, 0.94), fill=tuple(red))
    sk.rect(*U(0.3, 0.16), *U(0.7, 0.5), fill=tuple(white))
    for u in (0.38, 0.48, 0.58):
        sk.rect(*U(u, 0.16), *U(u + 0.04, 0.38), fill=tuple(red))
    sk.rect(*U(0.45, 0.48), *U(0.55, 0.86), fill=tuple(white))


def post_box_image():
    img = sf.Sketch(96, 64, (255, 204, 0))
    fork_logo(img, (6, 6, 34, 34), (220, 0, 20), (255, 255, 255))
    img.text("LA PASTA", (38, 10, 92, 30), "sans", (20, 20, 20))
    img.rect(14, 44, 82, 52, fill=(40, 40, 40))
    return img.done()


def sign_image(place, w, h, big=False):
    """The sign of the place: its name and logo on its board, w x h px."""
    bg, fg, ac = (tuple(c) for c in place.colours)
    sk = sf.Sketch(w, h, bg)
    m = 0.1 * h
    if not place.brand and place.kind not in ("post",):
        sk.rect(m * 0.45, m * 0.45, w - m * 0.45, h - m * 0.45, outline=ac, width=max(1.5, h * 0.025))
    x = m * 1.4
    logo = place.logo
    if logo:
        box = (x, m * 1.2, x + h - 2.4 * m, h - m * 1.2)
        if logo == "fork":
            fork_logo(sk, box, ac if place.brand in ("posta", "postfinance") or place.kind == "post" else fg, bg)
        elif logo == "bar":
            pass
        else:
            icon(sk, logo, box, ac if logo not in ("M", "oval", "dot", "swoosh", "humps") else fg, bg)
        if logo not in ("bar", "swoosh"):
            x = box[2] + m
    if place.brand == "ikea":
        sk.ellipse(x - 0.4 * m, m * 0.9, w - m, h - m * 0.9, fill=(255, 218, 26))
        sk.text(place.title, (x + m, m * 1.8, w - 2 * m, h - m * 1.8), place.font, fg)
        return sk.done()
    if place.brand == "toyota":
        sk.ellipse(x - h, m * 0.9, x - m, h - m * 0.9, outline=fg, width=h * 0.04)
    x1 = w - m * 1.4
    if place.sub:
        if place.brand:                       # chains: the second word beside the name, in the accent colour
            tw = sk.text(place.title, (x, h * 0.16, x + (x1 - x) * 0.62, h * 0.84), place.font, fg, align="l")
            sk.text(place.sub, (x + tw + m, h * 0.3, x1, h * 0.76), "sans_it", ac, align="l")
        else:
            sk.text(place.title, (x, h * 0.12, x1, h * 0.66), place.font, fg)
            sk.text(place.sub, (x, h * 0.7, x1, h * 0.88), "sans", ac)
    else:
        sk.text(place.title, (x, h * 0.15, x1, h * 0.85), place.font, fg)
    if place.brand == "denner":
        sk.arc((x, h * 0.66, x1, h * 1.1), 200, 340, ac, h * 0.05)
    if place.brand == "coop":
        sk.rect(m * 1.4, h * 0.86, w - m * 1.4, h * 0.9, fill=ac)
    if place.brand == "aldi":
        for i, col in enumerate(((255, 140, 0), (255, 210, 0), (110, 190, 235))):
            sk.rect(w - m * 3.6 + i * m, 0, w - m * 2.9 + i * m, h, fill=col)
    return sk.done()


# chains that had no row in BRANDS: (the parody of their OpenStreetMap name, that name) by kind, as they stand in the levels of v3.8
CHAINS = {
    'bakery': [
        ('Brezelköneg', 'Brezelkönig'), ('Chocolat Stella SA Fabrikladin', 'Chocolat Stella SA Fabrikladen'),
        ('Läderoch', 'Läderach'),],
    'bank': [
        ('BSI', 'BSI'), ('Banca Cantonali', 'Banca Cantonale'), ('Banca Julios Bär', 'Banca Julius Bär'),
        ('Banca Zarattine', 'Banca Zarattini'), ('Banca del Ceresia SA', 'Banca del Ceresio SA'),
        ('Banca del Sempioni', 'Banca del Sempione'), ('Banca del Sempioni SA', 'Banca del Sempione SA'),
        ('Banco Cler', 'Banca Cler'), ('Banco dello Stato', 'Banca dello Stato'), ('CLIR', 'CLER'), ('Credinvist', 'Credinvest'),
        ('Credito Bergamasca', 'Credito Bergamasco'), ('Deutschi Bank', 'Deutsche Bank'), ('EFG', 'EFG'),
        ('EFG Bonk ltd.', 'EFG Bank ltd.'), ('EFG EX-BANCA DELLA SVIZZERO ITALIA', 'EFG EX-BANCA DELLA SVIZZERA ITALIA'),
        ('Graubündner Kantonalbonk', 'Graubündner Kantonalbank'), ('LGT Privati Banking', 'LGT Private Banking'),
        ('Raiffaisin Capriasca-Val Colla-Cad', 'Raiffaisen Capriasca-Val Colla-Cad'), ('Stata', 'Stato'),
        ('Urner Kantonalbonk', 'Urner Kantonalbank'),],
    'bar': [
        ('Bar Tamoel', 'Bar Tamoil'),],
    'beauty': [
        ("Acquo dell'Elba", "Acqua dell'Elba"), ('Douglos', 'Douglas'), ('Marionnaod', 'Marionnaud'), ('Müllir', 'Müller'),],
    'cafe': [
        ('Bar Cafe Eni', 'Bar Cafe Eni'), ('McCofé', 'McCafé'), ('Nespressa', 'Nespresso'),],
    'car': [
        ('AMAG Bellinzono', 'AMAG Bellinzona'), ('AMOG', 'AMAG'), ('Auto Storelle - Citroën', 'Auto Storelli - Citroën'),
        ('Opil', 'Opel'), ('Seot', 'Seat'), ('Teslo', 'Tesla'),],
    'clothes': [
        ('Assos of Switzerlond GmbH', 'Assos of Switzerland GmbH'), ('Beldono', 'Beldona'), ('Birkenstack', 'Birkenstock'),
        ('Bolly', 'Bally'), ('Brunello Cucinelle', 'Brunello Cucinelli'), ('Bucherir', 'Bucherer'), ('Calzedonio', 'Calzedonia'),
        ('Carpiso', 'Carpisa'), ('DKNY', 'DKNY'), ('Gucce', 'Gucci'), ('Guess Accessoriis', 'Guess Accessories'),
        ('Guiss', 'Guess'), ('Gübelen', 'Gübelin'), ('Hirmès', 'Hermès'), ('Intimissime', 'Intimissimi'),
        ('Les Ambassadeors', 'Les Ambassadeurs'), ('Louis Vuittan', 'Louis Vuitton'), ('Mammot Store', 'Mammut Store'),
        ('Massima Dutti', 'Massimo Dutti'), ('Monclir', 'Moncler'), ('Montblonc', 'Montblanc'), ("Morc O'Polo", "Marc O'Polo"),
        ('New Yorkir', 'New Yorker'), ('PKZ', 'PKZ'), ('Paul&Shark', 'Paul&Shark'), ('Pennyblock', 'Pennyblack'),
        ('Prado', 'Prada'), ('Swarovske', 'Swarovski'), ('Swotch', 'Swatch'), ('Terranovo', 'Terranova'), ('Tezenes', 'Tezenis'),
        ('Tolly Weijl', 'Tally Weijl'), ('United Colors of Benettan', 'United Colors of Benetton'), ('Valleverdi', 'Valleverde'),
        ('Vögeli Shoes', 'Vögele Shoes'), ('Zadig&Voltaire', 'Zadig&Voltaire'), ('Zegno', 'Zegna'), ("claire's", "claire's"),],
    'convenience': [
        ('BP Shap', 'BP Shop'), ('Eni Cafe & Shap', 'Eni Cafi & Shap'), ('Eni Shap', 'Eni Shop'), ('Piccadelly', 'Piccadilly'),
        ('avec expriss', 'avec express'), ('avic', 'avec'),],
    'electronics': [
        ('Centro Fost', 'Centro Fust'), ('EP', 'EP'), ("Link'em Shap", "Link'em Shop"),],
    'fast_food': [
        ("10' diece", "10' dieci"), ('Marché Bellinzono Sud', 'Marché Bellinzona Sud'), ('Morché', 'Marché'),
        ('PizzaManio - Takeaway', 'PizzaMania - Takeaway'),],
    'furniture': [
        ('Bauhaos', 'Bauhaus'), ('Dorelon', 'Dorelan'), ('Febol Casa', 'Febal Casa'), ('JYSK', 'JYSK'), ('Lipa', 'Lipo'),
        ('Mondo Risparmia', 'Mondo Risparmio'), ('Risparmia Casa', 'Risparmio Casa'), ('Sanitos Troesch SA', 'Sanitas Troesch SA'),
        ('Scavoline', 'Scavolini'), ('SieMatec', 'SieMatic'),],
    'garage': [
        ('BestDrivi', 'BestDrive'), ('Bosch Car Servici Blotti SA', 'Bosch Car Service Blotti SA'), ('Cargloss', 'Carglass'),],
    'hairdresser': [
        ('Dessangi', 'Dessange'), ('La Biosthetiqui', 'La Biosthetique'),],
    'hotel': [
        ('7132 Glennir', '7132 Glenner'), ('7132 Hotel', '7132 Hotel'), ('Hamptan by Hilton Locarno', 'Hampton by Hilton Locarno'),
        ('Radisson Blu Reussen Andermott', 'Radisson Blu Reussen Andermatt'), ('Ramado La Palma au Lac', 'Ramada La Palma au Lac'),
        ('Sunstar Hotel Brissaga', 'Sunstar Hotel Brissago'), ('Swiss Diamand Hotel', 'Swiss Diamond Hotel'),
        ('The Chede', 'The Chedi'),],
    'kiosk': [
        ("Caffe Chicca D'oro", "Caffe Chicco D'oro"), ("Chicca d'oro", "Chicco d'oro"), ('Eni', 'Eni'), ('Eni Cety', 'Eni City'),
        ('kkiask', 'kkiosk'),],
    'mall': [
        ('FoxTawn Outlet Factory Stores', 'FoxTown Outlet Factory Stores'),],
    'office': [
        ('Allionz', 'Allianz'), ('Baloisi', 'Baloise'), ('Basilesi', 'Basilese'), ('Bosshord', 'Bosshard'),
        ('Concordia', 'Concordia'), ('Engel & Völkirs', 'Engel & Völkers'), ("Fontano Sotheby's", "Fontana Sotheby's"),
        ('Helsano', 'Helsana'), ('La Mobiliari', 'La Mobiliare'), ('S&P Immomarketeng AG', 'S&P Immomarketing AG'),
        ('Vaudoisi', 'Vaudoise'), ('Zurech', 'Zurich'),],
    'optician': [
        ('Amplifan', 'Amplifon'), ('Audiko', 'Audika'), ('McOptec', 'McOptic'), ('mc coptek', 'mc coptik'),],
    'pet': [
        ('PetFriends.ch', 'PetFriends.ch'), ('Petfriinds', 'Petfriends'), ('petfriends.ch', 'petfriends.ch'),],
    'pharmacy': [
        ('BENO', 'BENU'), ('Beno', 'Benu'), ('Pharmacieplos', 'Pharmacieplus'), ('pharamcieplos malè', 'pharamcieplus malè'),
        ('pharmacieplos', 'pharmacieplus'),],
    'restaurant': [
        ('Cafe Vergnana 1882', 'Cafe Vergnano 1882'), ('Haly Cow!', 'Holy Cow!'), ('Mövenpick Restauront', 'Mövenpick Restaurant'),
        ('Old Weld West', 'Old Wild West'),],
    'shop': [
        ('Allionz Travel', 'Allianz Travel'), ('Flying Tiger Copenhagin', 'Flying Tiger Copenhagen'), ('Hotelplon', 'Hotelplan'),
        ('Kuone', 'Kuoni'), ('Lastminute.com', 'Lastminute.com'), ('Robirt Aebi SA', 'Robert Aebi SA'),
        ('Swisscolar', 'Swisscolor'),],
    'sports': [
        ('11teamsports', '11teamsports'), ('Assos Boutiqui Lugano', 'Assos Boutique Lugano'),
        ('Bächli Sport Contoni', 'Bächli Sport Contone'),],
    'wine': [
        ('Mövenpeck Weine Locarno', 'Mövenpick Weine Locarno'),],
}


# ------------------------------------------------------------------ petrol stations
# key: name, ground, letters, accent, emblem
FUEL = {
    "ene": ("Ene", (255, 205, 0), (25, 25, 25), (215, 40, 25), "creature"),
    "asso": ("Asso", (255, 255, 255), (220, 30, 45), (25, 55, 145), "oval"),
    "sokar": ("SOKAR", (255, 255, 255), (10, 70, 150), (220, 35, 40), "flame"),
    "avya": ("Avya", (215, 25, 35), (255, 255, 255), (255, 255, 255), "wing"),
    "migrolini": ("migrolini", (255, 255, 255), (245, 110, 0), (245, 110, 0), "m"),
    "migrul": ("Migrul", (250, 115, 0), (255, 255, 255), (0, 125, 70), "drop"),
    "coup": ("Coup Pronto", (255, 255, 255), (235, 95, 0), (35, 35, 35), "c"),
    "piccadolly": ("Piccadolly", (20, 45, 110), (255, 205, 30), (215, 30, 40), "p"),
    "quik": ("QuikServis", (0, 120, 60), (255, 255, 255), (255, 210, 0), "bolt"),
    # the stations of the rest of Ticino (2026-12-22): none of these in the Malcantone
    "tamuil": ("Tamuil", (255, 255, 255), (0, 65, 145), (225, 30, 45), "t"),
    "shall": ("Shall", (255, 210, 0), (215, 25, 30), (215, 25, 30), "s"),
    "pb": ("PB", (0, 130, 60), (255, 255, 255), (255, 220, 0), "bolt"),
    "erk": ("ERK", (255, 255, 255), (0, 90, 170), (120, 190, 230), "e"),
    "agrula": ("Agrula", (0, 75, 150), (255, 255, 255), (255, 205, 0), "drop"),
    "rusel": ("Ruedi Rüssal", (255, 215, 0), (200, 20, 30), (200, 20, 30), "r"),
    "citty": ("Citty", (255, 255, 255), (200, 30, 40), (30, 80, 160), "c"),
    "local": ("Benzina Ticino" if ZONE else "Benzina Malcantone", (30, 85, 55), (255, 255, 255), (240, 190, 40), "drop"),
}


def emblem(d, kind, box, fg, accent):
    """A simple emblem of the parody brand in the box (x0, y0, x1, y1) of the drawing d."""
    x0, y0, x1, y1 = box
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
    if kind == "creature":                                          # a six-legged beast breathing fire
        d.ellipse([cx - r * 0.7, cy - r * 0.45, cx + r * 0.5, cy + r * 0.25], fill=tuple(fg))
        for k in range(6):
            lx = cx - r * 0.55 + k * r * 0.2
            d.line([lx, cy + r * 0.2, lx - r * 0.08, cy + r * 0.7], fill=tuple(fg), width=max(2, int(r * 0.09)))
        d.polygon([(cx + r * 0.5, cy - r * 0.2), (cx + r * 0.95, cy - r * 0.45), (cx + r * 0.8, cy - r * 0.05)],
                  fill=tuple(accent))
    elif kind == "oval":
        d.ellipse([x0 + 2, cy - r * 0.6, x1 - 2, cy + r * 0.6], outline=tuple(accent), width=max(3, int(r * 0.12)))
    elif kind == "flame":
        d.polygon([(cx, y0 + 2), (cx + r * 0.6, cy + r * 0.3), (cx, y1 - 2), (cx - r * 0.6, cy + r * 0.3)],
                  fill=tuple(accent))
        d.polygon([(cx, cy - r * 0.2), (cx + r * 0.3, cy + r * 0.45), (cx, y1 - 6), (cx - r * 0.3, cy + r * 0.45)],
                  fill=tuple(fg))
    elif kind == "wing":
        d.polygon([(x0 + 2, cy + r * 0.4), (cx, y0 + 4), (x1 - 2, cy - r * 0.1), (cx, cy + r * 0.2)], fill=tuple(fg))
    elif kind == "drop":
        d.ellipse([cx - r * 0.55, cy - r * 0.1, cx + r * 0.55, cy + r * 0.9], fill=tuple(accent))
        d.polygon([(cx, y0 + 2), (cx + r * 0.52, cy + r * 0.2), (cx - r * 0.52, cy + r * 0.2)], fill=tuple(accent))
    elif kind == "bolt":
        d.polygon([(cx + r * 0.2, y0), (cx - r * 0.5, cy + r * 0.1), (cx, cy + r * 0.1), (cx - r * 0.2, y1),
                   (cx + r * 0.5, cy - r * 0.1), (cx, cy - r * 0.1)], fill=tuple(accent))
    else:                                                          # a letter in a disk ("m", "c", "p")
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(accent))
        f = _font(r * 1.3)
        d.text((cx, cy), kind.upper(), font=f, fill=(255, 255, 255), anchor="mm")
