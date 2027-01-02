"""The chain signs of the buildings made by hand and of the petrol stations, with the invented names, colours and marks of marchi.py (michi, 2026-12-31).

Some 60 modules draw the signs of their buildings into one atlas picture each, and drew parodies of real chains there. Every module
keeps its drawing: it says where a cell lies and what it looked like. This step goes over the finished level, draws every module's
atlas again, and where a cell of CELLS lies in the level's picture as the module draws it, puts the invented sign in its place (same
size, so the shapes and their texture coordinates stay). It works the same on a new build and on a zone built long ago.

A picture that changes gets a new name (its hash) with its materials, where zone_names has named it before: the map of all zones
joins pictures and materials by name.
CELLS: module: (folder of its shapes, {cell: spec}). A spec is "key", "key|other words", "kind:chain" (sign_kit.look), "logo:key",
"postbox", ("disc", words, ground, letters), or a list of (box in px, spec) for parts of a cell
(first (width,) where the module makes its drawings smaller), or ("shop", OSM id): the board of shopfronts.sign_image.
FINISH, after compile_shapes and before zone_names. Idempotent: a changed cell is no longer the module's drawing.
"""
import hashlib, importlib, io, json, os, re, sys, time, types
import numpy as np
from PIL import Image, ImageDraw
import cdae
import level_shapes as ls
import marchi
import osm
import shopfronts as sf
import sign_kit
import sign_walls
import signs_before
import zone_names
from config import LEVEL_NAME

INTER = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
SAME = 3.0                    # mean difference of the colours of a cell the level has as the module draws it
AMBER, BLOND, RED = ("AMBRATA", (222, 180, 70), (70, 44, 20)), ("BIONDA", (52, 74, 60), (240, 226, 180)), ("ROSSA", (110, 46, 40), (246, 226, 200))
WINDOW = (0, 0, 300, 45)      # the name over a shop window of Via Nassa
FACE = (0, 0, 300, 110)       # the head of a petrol pump

CELLS = {
    "agno_flp": ("agno_flp", {"posta": "posta"}),
    "airolo": ("airolo", {
        "coup": "coop", "dennar": "denner", "raiffeison": "raiffeisen", "statto": "bancastato", "chicco": "cafe:chicco d'oro",
        "borello": ("board", "BORELLO  FOTO LAMPO", (72, 92, 84), (246, 236, 210)),
        "birra": [(120,), ((0, 226, 120, 340), ("disc", *BLOND))],
        "totem": [(150,), ((0, 138, 150, 214), "coop"), ((0, 298, 150, 358), "sokar"), ((0, 362, 150, 422), "raiffeisen")]}),
    "ambri": ("ambri", {"bianco": "bank:efg", "giallo": "cafe:chicco d'oro"}),
    "aree_a2_bellinzona": ("aree_a2_sud|aree_a2_nord", {
        "b_coup": "coop_pronto", "in_coup": "coop_pronto", "pil_coup": "coop_pronto", "coup_l": "coop", "mia": "migrolini|Spuntinella",
        "shall": "logo:shall", "vpiu": "shall|Super", "b_marcetto": "restaurant:marche", "marcetto": "restaurant:marche",
        "in_verde": "restaurant:marche", "pil_marcetto": "restaurant:marche", "gofest": [((0, 0, 150, 70), "charging:gofast")],
        "ionicy": [((0, 0, 150, 70), "charging:ionity")]}),
    "aree_a2_coldrerio": ("aree_a2_ovest|aree_a2_est", {
        "ene_l": "ene", "ene_p": [((0, 0, 110, 62), "ene")], "pb": "logo:pb", "izi_l": "convenience:avec", "izi_s": "convenience:avec",
        "b_izi": "convenience:avec", "pil_ene": [((0, 0, 300, 258), "ene")], "gofest": [((0, 0, 150, 70), "charging:gofast")],
        "pil_pb": [((0, 0, 260, 279), "pb"), ((0, 279, 260, 365), "convenience:avec")]}),
    "biasca": ("biasca", {"statto": "bancastato", "valiante": "bank:valiant", "zurigo": "office:zurich",
                          "indiano": [((0, 0, 200, 85), "convenience:avec|Birra Bionda"), ((0, 211, 200, 300), "cafe:chicco d'oro")]}),
    "bioggio": ("bioggio", {
        "alda": "aldi", "coup": "coop", "hilty": "hilti", "lahall": "lahalle", "m_box": "logo:migros", "migrulino": "migrolino",
        "migrus": "migros", "sokar": "sokar", "tigata": "tigota",
        "pylon": [((0, 0, 320, 180), "sokar"), ((0, 700, 320, 1000), "migrolino")]}),
    "breno": ("breno", {"c_sign": "crai"}),
    "cadenazzo_centro": ("cadenazzo_centro", {
        "astor": [((0, 40, 250, 420), "car:aston martin")], "mclaven": [((0, 40, 250, 420), "car:mclaren")],
        "marche": "car:aston martin|Auto sportive", "chicco_banda": "cafe:chicco d'oro",
        "chicco_totem": [((0, 0, 300, 260), "cafe:chicco d'oro"), ((14, 437, 286, 578), "raiffeisen")],
        "raffa_palo": "raiffeisen", "raffaisen": "raiffeisen"}),
    "cadenazzo_ovest": ("cadenazzo_ovest", {
        "coup": "coop", "cp_totem": [((0, 0, 280, 184), "coop_pronto")], "migrusino": "migrolino", "piccadelli": "piccadolly",
        "sokar": "sokar", "poster_blu": [((0, 236, 660, 324), "bancastato")],
        "sk_totem": [((0, 0, 264, 216), "sokar"), ((0, 689, 264, 826), "migrolino"), ((0, 834, 264, 961), "piccadolly")]}),
    "cadenazzo_ponte": ("cadenazzo_ponte", {"nissin": [((0, 20, 300, 290), "car:nissan")]}),
    "caslano_flp": ("caslano_flp", {
        "m_box": "logo:migros", "migrus_letters": "migros", "pasta_box": "posta", "pasta_fascia": "posta", "postbox": "postbox",
        **{f"poster{k}": [((0, 0, 500, 120), "migros")] for k in range(4)}}),
    "caslano_giro2": ("caslano_giro2", {
        "dinner_box": "denner", "dinner_flag": "denner", "migrulino": "migrolino", "picc_band": "piccadolly", "quik_letters": "quik",
        "quik_shop": "quik|Bottega", "dinner_pylon": [((0, 0, 700, 420), "denner"), ((340, 1260, 661, 1381), "denner")],
        "picc_totem": [((0, 0, 560, 451), "piccadolly"), ((40, 1340, 520, 1521), "migrolino")],
        "quik_totem": [((6, 6, 494, 345), "quik"), ((10, 1440, 490, 1570), "quik|Bottega")],
        "pump_picc": [(FACE, "piccadolly")], "pump_quik": [(FACE, "quik")]}),
    "chiasso_corso": ("chiasso_corso", {"s_banca": "bancastato"}),
    "chiasso_nord": ("chiasso_nord", {"s_kodak": "sunrise|Foto Lampo"}),
    "chiasso_piazza": ("chiasso_piazza", {
        "s_bips": "bps", "bancomat": [((0, 28, 180, 88), "bps")], "s_debito": "creditsuisse", "s_moeven": "restaurant:movenpick",
        "s_orologi": "clothes:rolex|Orologeria Lancetta Storta", "s_posta": "posta", "s_telefoni": "swisscom"}),
    "cinestar_intorno": ("cinestar_intorno", {
        "arena": "corner|Arena Lanterna", "arena_g": "corner|Arena Lanterna", "pilone": [((0, 100, 100, 184), "cinema:cinestar|Clienti Lucciola")]}),
    "cinestar_palazzo": ("cinestar_palazzo", {"cartello": "cinema:cinestar", "scritta": "cinema:cinestar", "scritta_r": "mirror:cinema:cinestar"}),
    "coop_caslano": ("coop_caslano", {
        "coup_box": "coop", "coup_letters": "coop", "pasta_sign": "posta", "postbox": "postbox", "raiff_fascia": "raiffeisen",
        "raiff_totem": [((0, 0, 500, 1420), "raiffeisen")], **{f"coop_poster{k}": [((0, 0, 420, 91), "coop")] for k in range(3)}}),
    "curio_bedigliora": ("curio_bedigliora", {"beer": ("disc", *AMBER), "shop_window": [((331, 24, 482, 131), "sunrise|Gratta e Spera")]}),
    "da_renato": ("da_renato", {"sign": ("renata",), "swisslos": "sunrise|Gratta e Spera"}),
    "distributori_magliaso": ("distributori_magliaso", {
        "avya_box": "avya", "avya_totem": [((0, 0, 600, 331), "avya")], "ene_letters": "ene", "ene_shop": "ene|Bottega",
        "ene_totem": [((0, 0, 500, 461), "ene")], "pump_avya": [(FACE, "avya")], "pump_ene": [(FACE, "ene")], "flag_pirello": "tyres:pirelli",
        "tyres": [((0, 0, 800, 300), "tyres:pirelli"), ((800, 0, 1600, 300), "tyres:fulda")]}),
    "edifici_mcd": ("edifici_mcd", {"coup": "coop", "hall": [((380, 262, 560, 320), "coop")]}),
    "faido": ("faido", {"avio": "avya", "migrus": "migros", "posta": "posta", "raiffeison": "raiffeisen", "statto": "bancastato",
                        "birra": ("disc", *RED)}),
    "gurin": ("gurin", {"spaccio": "coop|Spesalago alimentari"}),
    "locarno_nord": ("locarno_nord", {"s_debit": "creditsuisse", "s_lavoro": "office:adecco", "s_manior": "manor"}),
    "locarno_ovest": ("locarno_ovest", {"s_coup": "coop"}),
    "locarno_sud": ("locarno_sud", {"s_cler": "bank:cler", "s_efg": "bank:efg", "s_posta": "posta", "s_zurigo": "office:zurich"}),
    "lugano_indipendenza": ("lugano_indipendenza", {"credito": "creditsuisse", "tessla": "car:tesla"}),
    "lugano_manzoni": ("lugano_manzoni", {
        "aerias": "bank:arner", "duttilo": "clothes:massimo dutti", "hsbz": "bank:hsbc", "nespressa": "cafe:nespresso",
        "repolli": "clothes:repossi", "sunrice": "sunrise", "uno": "bank:uno swiss bank"}),
    "lugano_riforma": ("lugano_riforma", {"assicura": "axa", "banca": "creditsuisse", "stato": "bancastato", "ubp": "bank:union bancaire privee"}),
    "lugano_stadio": ("lugano_stadio", {"pala": "raiffeisen|Pala Formicaio", "pub_1": "migros", "pub_2": "coop", "pub_3": "raiffeisen",
                                        "pub_4": "sokar", "pub_7": "crai"}),
    "lugano_sud_centro": ("lugano_sud_centro", {
        "b_ikae": "ikea", "b_ikae2": "ikea", "coup": "coop", "ikae_giallo": "ikea", "medio": "mediamarkt", "rimorchio": "ikea|Montamobili a domicilio",
        "rimorchio2": "coop|Spesalago ogni giorno", "t_coup": "coop", "t_ikae": "ikea", "t_medio": "mediamarkt",
        "t_moda": [((0, 0, 210, 108), "hm"), ((210, 0, 420, 108), "ochsner")], "t_moda2": [((0, 0, 210, 108), "zara"), ((210, 0, 420, 108), "ca")],
        "loghi": [((140 * (k % 3) + 4, 64 * (k // 3) + 11, 140 * (k % 3) + 136, 64 * (k // 3) + 69), s) for k, s in enumerate((
            "coop", "hm", "clothes:massimo dutti", "ochsner", "zara", "clothes:guess", "clothes:bershka", "ca", "clothes:bata", "salt",
            "clothes:swatch", "beauty:kiko", "clothes:tally weijl", "clothes:yamamay", "visilab", "clothes:foot locker", "clothes:claire's",
            "clothes:chicco"))]}),
    "lugano_sud_nord": ("lugano_sud_nord", {"decath": "decathlon", "poltrona": "poltronesofa", "b_poltrona": "poltronesofa", "t_poltrona": "poltronesofa"}),
    "lugano_sud_parco": ("lugano_sud_parco", {
        "b_comfo": "conforama", "comfo_l": "conforama", "comfo_s": "conforama", "b_jumbu": "jumbo", "jumbu": "jumbo", "b_migrus": "migros",
        "migrus": "migros", "migrus_b": "migros", "divano": "furniture:lipo", "fusto": "fust", "jysp": "furniture:jysk",
        "maisons": "furniture:maisons du monde", "noves_b": "clothes:vogele", "otto": "otto", "quali": "qualipet", "scarpa": "clothes:bata",
        "tolly": "clothes:tally weijl"}),
    "lugano_sud_tondo": ("lugano_sud_tondo", {
        "dinner": "denner", "tigata": "tigota", "g_comfo": "conforama", "g_fusto": "fust", "g_jumbo": "jumbo", "g_migrus": "migros",
        "g_quali": "qualipet", "noves": "clothes:vogele", "arche": "clothes:new yorker", "ovale": "furniture:risparmio casa",
        "st_centro": "otto|Centro Tondo"}),
    "lugano_vela": ("lugano_vela", {"benettone": "clothes:benetton", "bucherone": "clothes:bucherer", "douglone": "beauty:douglas",
                                    "vittone": "clothes:louis vuitton", "vittone_o": "clothes:louis vuitton"}),
    "lungolago_ponte_tresa": ("lungolago_ponte_tresa", {
        "ubz": "ubs", "ubz_keys": "logo:ubs", "ubz_blade": "ubs", "posta_blade": "posta", "n2462551024": ("shop", "ubs"), "n10811060134": ("shop", "posta")}),
    "manno": ("manno", {
        "prodiga": "supermarket:prodega", "tot_galleria": [(150,), ((3, 105, 147, 165), "supermarket:prodega")],
        "tot_gomme": [(140,), ((3, 110, 137, 182), "tyres:michelin"), ((3, 186, 137, 258), "tyres:pirelli"), ((3, 266, 137, 339), "tyres:continental"),
                      ((3, 343, 137, 416), "tyres:bridgestone")]}),
    "mcd_locarno": ("mcd_locarno", {"board": "mcdonalds", "humps": "logo:mcdonalds", "mcname": "mcdonalds"}),
    "melide_case": ("melide_case", {"spesa": "denner"}),
    "mendrisio_foxtown": ("mendrisio_foxtown", {
        "band1": "mall:foxtown", "volpe": "mall:foxtown", "l_adidos": "clothes:adidas", "l_burbero": "clothes:burberry", "l_dewar": "clothes:dior",
        "l_guchi": "clothes:gucci", "l_naik": "clothes:nike", "l_riplay": "clothes:replay", "l_tomi": "clothes:tommy hilfiger",
        "l_versage": "clothes:versace", "neg0": "clothes:prada", "neg1": "clothes:puma", "neg2": "clothes:dior", "neg3": "clothes:bally",
        "neg4": "clothes:samsonite", "neg5": "clothes:lacoste"}),
    "mendrisio_kfc": ("mendrisio_kfc", {"banda": "kfc", "bandiera0": "kfc", "bandiera1": "kfc", "logo": "kfc"}),
    "muralto": ("muralto", {"banca": "bancastato", "interdisco": "interdiscount", "jusk": "furniture:jysk", "mcocchik": "mcoptik",
                            "mildwest": "restaurant:old wild west"}),
    "negozi_d": ("nd_bioggio|nd_manno|nd_gravesano", {
        "s_pasta": "posta", "s_pasta_box": "logo:posta", "s_bricko": "brico", "s_bricko_s": "brico", "s_lidal": "lidl", "s_lidal_w": "lidl",
        "s_metabo": "hilti", "s_schlupp": [((20, 30, 420, 170), "hilti"), ((1680, 30, 2380, 170), "brico")]}),
    "negozi_magliaso": ("negozi_magliaso", {
        "coup_flag": "coop", "coup_letters": "coop", "dinner_box": "denner", "dinner_flag": "denner", "humps": "logo:mcdonalds",
        "mcd_flag0": "mcdonalds", "mcd_flag1": "mcdonalds", "mcd_flag2": "mcdonalds", "mcd_letters": "mcdonalds", "pronto_sign": "coop_pronto",
        "pronto_poster": [((1260, 540, 1561, 651), "coop_pronto")], "pyl_coup": "coop_pronto", "pyl_dinner": "denner", "pyl_mcd": "mcdonalds"}),
    "negozi_novaggio": ("negozi_novaggio", {"posta_plate": "posta", "raiff_letters": "raiffeisen", "sign_krai": "crai"}),
    "negozi_ovest": ("negozi_ovest", {"letterbox": "postbox", "posta": "posta"}),
    "pensilina_case": ("pensilina_case", {"ubx": "ubs"}),
    "piazza_dante": ("piazza_dante", {"minor": "manor", "minor_alto": "manor", "minora": "manor|Il Palazzone", "fiore": "logo:manor",
                                      "manifesto": [((14, 12, 200, 60), "manor")]}),
    "piazza_dante_case": ("piazza_dante_case", {"en": "hm", "minor_t": "manor", "banca": "bank:banca del ceresio"}),
    "pura_arrivo": ("pura_arrivo", {"postbox": "postbox"}),
    "raiffeisen_agno": ("raiffeisen_agno", {"letters": "raiffeisen", "pylon": "raiffeisen"}),
    "riva": ("riva", {"birra": ("disc", *BLOND)}),
    "serfontana_centro": ("serfontana_centro", {
        "w_berska": "clothes:bershka", "w_cb": "ca", "w_coup": "coop", "w_disconto": "interdiscount", "w_dosen": "dosenbach",
        "w_douglas": "beauty:douglas", "w_fai": "migros|Valmerlo Giardino", "w_fusto": "fust", "w_hn": "hm", "w_mmn": "migros",
        "w_noeplanet": "clothes:new yorker", "w_pull": "clothes:pull & bear", "w_tigata": "tigota", "w_ubz": "ubs", "mmm": "migros",
        "fai": "migros|Valmerlo Giardino", "fai_l": "migros|Valmerlo Giardino"}),
    "serfontana_piazzale": ("serfontana_piazzale", {"b_mmn": "migros"}),
    "via_nassa_nord": ("nassa_nord", {
        "ermetico": "clothes:hermes", "guccioli": "clothes:gucci", "montebianco": "clothes:montblanc", "omegone": "clothes:omega",
        "turbiglione": "clothes:tourbillon", "ermete": [(WINDOW, "clothes:hermes")], "felippo": [(WINDOW, "clothes:patek philippe")],
        "guccio": [(WINDOW, "clothes:gucci")], "turbo": [(WINDOW, "clothes:tourbillon")]}),
    "via_nassa_sud": ("nassa_sud", {
        "bulgheri": "clothes:bulgari", "cartierino": "clothes:cartier", "coof": "coop_city", "dogless": "beauty:douglas",
        "montebianco": "clothes:montblanc", "zadigo": "clothes:zadig & voltaire", "antoniolo": [(WINDOW, "clothes:armani")],
        "balli": [(WINDOW, "clothes:bally")], "pravda": [(WINDOW, "clothes:prada")]}),
    "via_zurigo": ("via_zurigo", {
        "febalkasa": "furniture:febal", "fusto": "fust", "hertzog": "office:hertz", "migrolo": "migrul", "raiffa": "raiffeisen",
        "sanitax": "furniture:sanitas troesch", "pompa": [(110,), ((0, 0, 110, 36), "migrul")], "totem_m": [(150,), ((3, 3, 147, 98), "migrul")]}),
}


# ------------------------------------------------------------------ one cell
def _ink(a):
    """The colour of letters cut out: the middle of the opaque pixels."""
    k = a[..., 3] > 200
    return tuple(int(v) for v in np.median(a[k][:, :3], axis=0)) if k.any() else None


def _bbox(a):
    """The box of what is drawn on nothing; the whole cell where the drawing fills most of it."""
    k = np.argwhere(a[..., 3] > 40)
    if not len(k):
        return None
    (y0, x0), (y1, x1) = k.min(0), k.max(0) + 1
    h, w = a.shape[:2]
    return (0, 0, w, h) if (y1 - y0) * (x1 - x0) > 0.3 * h * w else (int(x0), int(y0), int(x1), int(y1))


def _shop(image, brands, key, w, h):
    """The board shopfronts drew for a chain, today's or the one before."""
    b = brands[key]
    kind = {"posta": "post", "ubs": "bank"}[key]
    p = types.SimpleNamespace(brand=key, kind=kind, title=b[1], sub=b[2], colours=b[3:6], font=b[6], logo=b[7])
    return image(p, w, h).convert("RGBA")


def draw(spec, old, walls=()):
    """The picture that takes the place of the cell `old` (RGBA), of the same size. walls: the colours behind it (sign_walls.py); letters cut
    out get a colour one can read on all of them, as near to their own as it goes, or their board where no colour can be read."""
    w, h = old.size
    if isinstance(spec, list):
        im = old.copy()
        k = 1.0
        if len(spec[0]) == 1:                       # (width,) of the drawing the boxes are of: some atlases make their pictures smaller
            k, spec = w / spec[0][0], spec[1:]
        for box, s in spec:
            x0, y0, x1, y1 = (round(v * k) for v in box)
            x1, y1 = min(x1, w), min(y1, h)
            im.paste(draw(s, old.crop((x0, y0, x1, y1)), walls), (x0, y0))
        return im
    if isinstance(spec, tuple) and spec[0] == "shop":
        return _shop(sf.sign_image, sf.BRANDS, spec[1], w, h)
    if spec == ("renata",):                             # a small local place keeps its name, not the beer beside it
        import da_renato
        return da_renato.sign_face(beer=False).resize((w, h))
    if isinstance(spec, tuple) and spec[0] == "board":
        sk = sf.Sketch(w, h, (*spec[2], 255), "RGBA")
        sk.text(spec[1], (w * 0.04, h * 0.2, w * 0.96, h * 0.8), "sans", (*spec[3], 255))
        return sk.done()
    if isinstance(spec, tuple):
        _, words, bg, fg = spec
        sk = sf.Sketch(w, h, (0, 0, 0, 0), "RGBA")
        n, cx, cy = min(w, h) * 0.47, w / 2, h / 2
        sk.ellipse(cx - n, cy - n, cx + n, cy + n, fill=(*fg, 255))
        sk.ellipse(cx - n * 0.92, cy - n * 0.92, cx + n * 0.92, cy + n * 0.92, fill=(*bg, 255))
        sk.text(words, (cx - n * 0.75, cy - n * 0.2, cx + n * 0.75, cy + n * 0.2), "sans", (*fg, 255))
        ground = old.getpixel((1, 1))
        return Image.alpha_composite(Image.new("RGBA", old.size, ground), sk.done())
    if spec == "postbox":
        _, _, bg, _, _, _, _ = sign_kit.look("posta")
        im = Image.new("RGBA", (w, h), (*bg, 255))
        d = ImageDraw.Draw(im)
        d.rectangle([w * 0.13, h * 0.14, w * 0.87, h * 0.2], fill=(24, 30, 30))
        d.rectangle([0, h * 0.95, w, h], fill=tuple(int(v * 0.6) for v in bg))
        return sign_kit.put(im, (w * 0.05, h * 0.26, w * 0.95, h * 0.9), "posta")
    if spec.startswith("mirror:"):
        return draw(spec[7:], old.transpose(Image.Transpose.FLIP_LEFT_RIGHT), walls).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    logo = spec.startswith("logo:")
    key, _, text = spec.removeprefix("logo:").partition("|")
    a = np.asarray(old)
    cut = float((a[..., 3] < 40).mean()) > 0.25
    if not cut:
        if logo:
            _, _, bg, _, _, _, _ = sign_kit.look(key)
            im = Image.new("RGBA", (w, h), (*bg, 255))
            n = min(w, h)
            im.paste(sign_kit.logo(key, n), ((w - n) // 2, (h - n) // 2))
            return im
        return sign_kit.sign(key, w, h, vertical=h > 1.9 * w, text=text or None, second="" if text else None)
    c = _ink(a)
    box = _bbox(a)
    light = sum(c) > 460
    im = Image.new("RGBA", (w, h), (*c, 0))
    bw, bh = box[2] - box[0], box[3] - box[1]
    if logo:
        n = min(bw, bh)
        s = sign_kit.logo(key, n, board=w == h, colour=c if light else None)
        im.paste(s, (box[0] + (bw - n) // 2, box[1] + (bh - n) // 2))
        return im if w == h else on_walls(im, walls)
    s = sign_kit.sign(key, bw, bh, cut=True, light=light, vertical=bh > 1.9 * bw, text=text or None, second="" if text else None,
                      colour=c if ":" in key else None)
    im.paste(s, box[:2])
    if hard(im, walls) and any(MIDDLE[0] < sf.light(k) < MIDDLE[1] for k in walls):      # neither dark nor light letters stand out there
        return sign_kit.sign(key, w, h, vertical=h > 1.9 * w, text=text or None, second="" if text else None)
    return on_walls(im, walls)


CUT_LEAST, CUT_CONTRAST = 3.3, 4.0     # letters on a bare wall below the first get at least the second (its shade and dirt are not in the numbers)


MIDDLE = 0.10, 0.46                    # luminance of the walls of a middle tone (grey stone, brick): the sign gets its board


def hard(im, walls):
    """Whether letters cut out are hard to read on one of the walls behind them"""
    c = _ink(np.asarray(im))
    return c is not None and bool(walls) and min(sf.contrast(c, w) for w in walls) < CUT_LEAST


def on_walls(im, walls):
    """Letters cut out in a colour that stands out from the walls behind them; the same picture where it does already."""
    if not hard(im, walls):
        return im
    c = _ink(np.asarray(im))
    worst = lambda k: min(sf.contrast(k, w) for w in walls)
    c = max((sf.readable(c, w, CUT_CONTRAST) for w in walls), key=worst)
    return Image.merge("RGBA", (*Image.new("RGB", im.size, c).split(), im.getchannel("A")))


def before(spec, old):
    """The drawing of the signs up to 2027-01-01 in zones that have them already."""
    sign_kit.ROWS = "before"
    try:
        return draw(spec, old)
    finally:
        sign_kit.ROWS = "large"


# ------------------------------------------------------------------ the atlas of a module
def modules(zi):
    """[(module, folder, atlas picture, its opacity map or None)] of the hand-made places the level has."""
    lv = f"levels/{LEVEL_NAME}/art/shapes/"
    pics = {}
    for n in zi.namelist():
        m = re.fullmatch(re.escape(lv) + r"([^/]+)/(t_\w+?_atlas)(_o|_a)?(?:__[0-9a-f]{8})?(\.data|\.color)?\.png", n)
        if m:
            pics.setdefault(m[1], {})[m[3] or ""] = n
    return [(mod, g, pics[g][""], pics[g].get("_o"), pics[g].get("_a")) for mod, (folders, _) in CELLS.items() for g in folders.split("|") if "" in pics.get(g, {})]


def cells(mod, folder):
    """{cell: box in px (x0, y0, x1, y1)}, the module's atlas."""
    m = importlib.import_module(mod)
    if mod == "lungolago_ponte_tresa":
        # on a finished zone the download of the full build is not there, and osm.source gives a zone no other: the extract of the Malcantone
        A = m.textures(m.places(osm.source(osm.POIS, osm.POIS_PINNED) or osm.POIS_PINNED))
        for c, spec in CELLS[mod][1].items():
            if isinstance(spec, tuple) and c in A.cells:           # the shop boards come from shopfronts.py: as they were
                u0, _, u1, v1 = A.cells[c]
                x0, x1, y0 = round(u0 * A.S), round(u1 * A.S), round((1 - v1) * A.S)
                A.im.paste(_shop(signs_before.sign_image, signs_before.BRANDS, spec[1], x1 - x0, 150), (x0, y0))
    else:
        A = (m.textures(m.GROUPS[folder][1]) if mod == "negozi_d" else m.textures())[1]
    n = A.S if hasattr(A, "S") else A.im.size[0]
    return {k: (round(u0 * n), round((1 - v1) * n), round(u1 * n), round((1 - v0) * n)) for k, (u0, v0, u1, v1) in A.cells.items()}, A.im.convert("RGBA")


def _apart(img, was, box):
    """Mean difference of the two pictures where `was` is not see-through."""
    a, b = (np.asarray(im.crop(box), np.int16) for im in (img, was))
    k = b[..., 3] > 40 if img.mode == "RGBA" and was.mode == "RGBA" else np.ones(b.shape[:2], bool)
    return float(np.abs(a[..., :3] - b[..., :3])[k].mean()) if k.any() else 0.0


def _png(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def redraw(zi, mod, folder, pic, omap, amap, walls=None):
    """({cell: box} changed, cells of CELLS that are neither the old drawing nor the new one, the picture or None)."""
    where, was = cells(mod, folder)
    img = Image.open(io.BytesIO(zi.read(pic)))
    img = img.convert("RGBA" if img.mode == "RGBA" else "RGB").copy()
    if img.size != was.size:
        raise ValueError(f"hand_signs: {pic} is {img.size}, {mod} draws {was.size}: run it before textures_dds")
    done, odd = {}, []
    walls = (walls or sign_walls.Walls(zi)).behind(folder, pic, {c: where[c] for c in CELLS[mod][1] if c in where}, img.size)
    for c, spec in CELLS[mod][1].items():
        if c not in where:
            if mod != "negozi_d":
                raise KeyError(f"hand_signs: {mod} has no cell {c}")
            continue
        box = where[c]
        new = draw(spec, was.crop(box), walls.get(c, ()))
        then = _at(was.size, before(spec, was.crop(box)), box)
        old_d, new_d = min(_apart(img, was, box), _apart(img, then, box)), _apart(img, _at(was.size, new, box), box)
        if new_d <= min(old_d, SAME):                   # done before; a small sign in a big picture is near both
            continue
        if old_d < SAME:
            img.paste(new if img.mode == "RGBA" else new.convert("RGB"), box[:2])
            done[c] = (box, new)
        else:
            odd.append(c)
    return done, odd, img


def _at(size, cell, box):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    im.paste(cell, box[:2])
    return im


def rename(zi, folder, changed):
    """The new pictures {old name: (PIL image or bytes)} into the level: under a new name with the materials that use them where the
    names carry a hash (zone_names.py), under the old one elsewhere. Other places may use the same pictures from their own folders
    (via_zurigo_sud and via_zurigo_mezzo those of via_zurigo): their materials and shapes follow."""
    out, names, base = {}, {}, {}
    for n, img in changed.items():
        data = img if isinstance(img, bytes) else _png(img)
        f = os.path.basename(n)
        if "__" in f:
            to = f"{os.path.dirname(n)}/{re.sub(r'__[0-9a-f]{8}', '__' + hashlib.sha1(data).hexdigest()[:8], f)}"
            if to != n:
                out[n], base[f] = None, os.path.basename(to)
            out[to] = data
        else:
            out[n] = data
    if base:
        folders = {folder}
        art = folder[:folder.index("/art/") + 5] if "/art/" in folder else folder + "/"
        for mf in [n for n in zi.namelist() if n.startswith(art) and n.endswith("materials.json")]:
            raw = zi.read(mf)
            if not any(a.encode() in raw for a in base):
                continue
            folders.add(os.path.dirname(mf))
            mats, new = json.loads(raw), {}
            for k, m in mats.items():
                text = json.dumps(m)
                t2 = text
                for a, b in base.items():
                    t2 = t2.replace(a, b)
                if t2 != text and "__" in k:
                    to = re.sub(r"__[0-9a-f]{8}", "__" + hashlib.sha1(t2.encode()).hexdigest()[:8], k)
                    names[k] = to
                    t2, k = t2.replace(k, to), to
                new[k] = json.loads(t2)
            out[mf] = (json.dumps(new, indent=1) + "\n").encode("utf-8")
        n = sum(zone_names.rename_shape((zi.path(f), names)) for f in zi.namelist()
                if f.startswith(tuple(d + "/" for d in folders)) and f.endswith((".cdae", ".dae")))
        if names and not n:
            raise ValueError(f"hand_signs: no shape in {folder} uses {sorted(names)}")
    ls.write_files(zi, out)
    return names


# ------------------------------------------------------------------ petrol stations
WHITE = (242, 242, 238)
# brand: (colour the fascia had, colours of its bands and totem), benzinai.py and benzinai_auto.py up to v3.8
FASCIA_WAS = {"ene": ((184, 186, 186), ((255, 206, 0),)), "migrul": ((62, 64, 68), ((245, 115, 0),)), "migrolini": ((62, 64, 68), ((245, 115, 0),)),
              "sokar": (WHITE, ((10, 70, 150),)), "sereno": (WHITE, ((0, 60, 140),))}
SOKAR_TOTEM = (24, 28, 34)
HAND_STATIONS = {"eni": "ene", "migrol": "migrul", "socar": "sokar", "ip": "sereno"}      # benzinai.SITES: the start of the key


def titles():
    """[(the brand at the start of a station's name in the game as it was, the invented one, key)], the longest first."""
    old = {**{k: v[0] for k, v in signs_before.FUEL.items() if k != "local"}, "sereno": "Euro Servici"}
    return sorted(((o, marchi.FUEL[k][0], k) for k, o in old.items()), key=lambda r: -len(r[0]))


def station_names(zi, lv):
    """({name of the first pump: brand} of the level's stations, {file: the names changed} or {})."""
    f = f"{lv}/facilities/facilities.facilities.json"
    if f not in zi.NameToInfo:
        return {}, {}
    d = json.loads(zi.read(f))
    brand, n = {}, 0
    # a canopy of benzinai_auto without islands has no pump: its zone, written in the same order, tells which one it is
    sp = f"{lv}/facilities.sites.json"
    zones = [z["name"] for z in json.loads(zi.read(sp)).get("zones", [])] if sp in zi.NameToInfo else []
    with_pumps = {g["pumps"][0][0].rpartition("_pump_area_")[0] for g in d.get("gasStations", []) if g["pumps"]}
    bare = [z for z in zones if z.startswith("benzinaio_auto_") and z not in with_pumps]
    if len(bare) != sum(not g["pumps"] for g in d.get("gasStations", [])):
        raise ValueError(f"hand_signs: {lv}: the stations without pumps are not the zones {bare}")
    bare = iter(bare)
    for g in d.get("gasStations", []):
        key = g["pumps"][0][0] if g["pumps"] else next(bare) + "_pump_area_1"
        for o, new, k in titles():
            if g["name"].startswith(o):
                g["name"] = new + g["name"][len(o):]
                n += 1
            elif not g["name"].startswith(new):
                continue
            brand[key] = k
            break
        else:
            brand[key] = "local"
    return brand, ({f: json.dumps(d, indent=1).encode("utf-8")} if n else {})


def _recolour(zi, f, colours):
    """The vertex colours of a shape changed, {old: new}; True when any was."""
    d = cdae.read(zi.path(f))
    hit = False
    for m in d["meshes"]:
        c, e, raw = m["colors"] if m["type"] == 0 else (0, 0, b"")
        if not c:
            continue
        C = np.frombuffer(raw, np.uint8).reshape(c, e).copy()
        was = C[:, :3].astype(int)
        for a, b in colours.items():
            k = (np.abs(was - a) <= 1).all(1)
            C[k, :3] = b
            hit |= bool(k.any())
        m["colors"] = (c, e, C.tobytes())
    if hit:
        ls.write_files(zi, {f: cdae.encode_raw(d)})
    return hit


def _gutters(img, where):
    """Share of the pixels just right of and below the cells that are the empty white of the atlas: the cells lie as `where` says."""
    a = np.asarray(img.convert("RGB"))
    n = a.shape[0]
    out = []
    for x0, y0, x1, y1 in where.values():
        if x1 + 3 < n:
            out.append((a[y0:y1, x1 + 1] > 250).all(1).mean())
        if y1 + 3 < n:
            out.append((a[y1 + 1, x0:x1] > 250).all(1).mean())
    return float(np.mean(out))


def stations(zi, lv, write):
    """The atlases of benzinai.py and benzinai_auto.py, the fascias' colours, the stations of fuel_stations.py; how many brands."""
    import benzinai as bz
    import benzinai_auto as ba
    import fuel_stations as fs
    brand, out = station_names(zi, lv)
    n = 0
    names = list(zi.namelist())
    for folder, base in (("benzinai", "t_benzinai"), ("benzinai_auto", "t_benzauto")):
        d = f"{lv}/art/shapes/{folder}/"
        pic = [f for f in names if re.fullmatch(re.escape(d + base) + r"_atlas(__[0-9a-f]{8})?\.png", f)]
        if not pic:
            continue
        omap = next(f for f in names if f.startswith(d + base + "_atlas_o"))
        if folder == "benzinai_auto":
            for f in names:                       # a second station with the name of another one is in no list (benzinai.refuel)
                g = re.fullmatch(re.escape(d) + r"benzauto_(\d+)_\d+\.cdae", f)
                if g and f"benzinaio_auto_{g[1]}_pump_area_1" not in brand:
                    brand[f"benzinaio_auto_{g[1]}_pump_area_1"] = _brand_by_colour(zi, f, sorted(set(brand.values())))
        mine = {k for p, k in brand.items() if p.startswith("benzinaio_auto_")} if folder == "benzinai_auto" else set()
        img = Image.open(io.BytesIO(zi.read(pic[0])))
        files, A = bz.textures(ba.brand_cells(mine) if mine else None)
        new = files["t_benzinai_atlas.png"]
        if new.size == img.size and _same(img, new):
            continue
        S = new.size[0]
        where = {k: (round(u0 * S), round((1 - v1) * S), round(u1 * S), round((1 - v0) * S)) for k, (u0, v0, u1, v1) in A.cells.items()}
        if img.size != new.size or _gutters(img, where) < 0.98:
            raise ValueError(f"hand_signs: the cells of {pic[0]} are not those of {sorted(mine)}")
        n += len(mine) or len(HAND_STATIONS)
        if not write:
            continue
        rename(zi, d[:-1], {pic[0]: new, omap: files["t_benzinai_atlas_o.data.png"]})
        for f in names:
            if not f.startswith(d) or not f.endswith(".cdae") or "_decor" in f:       # signs and lights: no brand colour
                continue
            key = os.path.basename(f).split("_")
            k = brand.get(f"benzinaio_auto_{key[1]}_pump_area_1") if folder == "benzinai_auto" else \
                next((b for a, b in HAND_STATIONS.items() if key[1].startswith(a)), None)
            if k is None:
                raise ValueError(f"hand_signs: no brand for {f}")
            was, bands = FASCIA_WAS.get(k) or _style_was(k)
            bg, band = bz.fascia_of("migrul" if k == "migrolini" else k)
            _recolour(zi, f, {was: bg, **{b: band for b in bands}, **({SOKAR_TOTEM: bg} if k == "sokar" else {})})
    n += _fuel(zi, lv, brand, fs, write)
    if out and write:
        ls.write_files(zi, out)
    return n


def _brand_by_colour(zi, f, brands):
    """The one of the brands whose fascia colours, old or new, the shape has."""
    import benzinai as bz
    C = np.concatenate([np.frombuffer(m["colors"][2], np.uint8).reshape(m["colors"][:2])[:, :3].astype(int)
                        for m in cdae.read(zi.path(f))["meshes"] if m["type"] == 0 and m["colors"][0]] or [np.zeros((0, 3), int)])
    fit = []
    for k in brands:
        was, bands = FASCIA_WAS.get(k) or _style_was(k)
        if any(all((np.abs(C - c) <= 1).all(1).any() for c in colours)
               for colours in ((was, *bands), bz.fascia_of("migrul" if k == "migrolini" else k))):
            fit.append(k)
    if len(fit) != 1:
        raise ValueError(f"hand_signs: no brand for {f}: {fit or 'no colours'} fit of {brands}")
    return fit[0]


def _style_was(k):
    _, bg, fg, ac, _ = signs_before.FUEL[k]
    return bg, ((ac if bg == (255, 255, 255) else fg),)


def _same(a, b):
    x, y = (np.asarray(i.convert("RGB").resize((256, 256), Image.BOX), float) for i in (a, b))
    return np.abs(x - y).mean() < 0.5


def _prices(fs, sid, key, old):
    """The totem drawn again when it has the usual three grades (the numbers ran over their boxes before), else None."""
    grades = ("95", "98", "diesel")
    w, h = old.size
    for i, g in enumerate(grades):
        px = old.getpixel((round(w * 0.11), round(h * (0.32 + 0.68 * (i + 0.5) / 3))))
        if max(abs(a - b) for a, b in zip(px, fs.GRADES[g][2])) > 12:
            return None
    return fs.prices_image({"brand": key, "grades": grades, "prices": fs.prices_of(int(sid) if sid.isdigit() else sid, grades)}, w, h)


def _fuel(zi, lv, brand, fs, write):
    """fuel_stations.py: the fascia of each brand, the heads of the totems and pumps."""
    d = f"{lv}/{fs.D}"
    changed, heads = {}, {}
    for f in [f for f in zi.namelist() if f.startswith(d + "/t_fuel_") and ".png" in f]:
        k = re.match(r"t_fuel_(\w+?)_(fascia|totem|pump)_b", os.path.basename(f))
        if not k:
            continue
        key = k[1] if k[2] == "fascia" else brand.get(f"fuel_{k[1]}_pump_area_1", "local")
        if key == "local":
            continue
        img = Image.open(io.BytesIO(zi.read(f))).convert("RGB")
        w, h = img.size
        _, _, bg, _, accent, _, _ = sign_kit.look(key)
        if k[2] == "fascia":
            new = fs.fascia_image(key).resize(img.size)
            heads[key] = bg
        else:
            new = _prices(fs, k[1], key, img) if k[2] == "totem" else None
            new = new or img.copy()
            sign_kit.put(new, (0, 0, w, round(h * (0.32 if k[2] == "totem" else 0.16))), key)
            if k[2] == "pump":
                ImageDraw.Draw(new).rectangle([0, round(h * 0.96), w, h], fill=tuple(accent))
        if np.abs(np.asarray(new, float) - np.asarray(img, float)).mean() > 0.5:
            changed[f] = new
    if changed and write:
        mf = next(f for f in zi.namelist() if f.startswith(d + "/") and f.endswith("materials.json"))
        M = json.loads(zi.read(mf))
        for k, c in heads.items():
            for st in M.get(f"mp_fuel_{k}_header", {}).get("Stages", [])[:1]:
                st["baseColorFactor"] = [v / 255 for v in c] + [1.0]
        ls.write_files(zi, {mf: (json.dumps(M, indent=1) + "\n").encode("utf-8")})
        rename(zi, d, changed)
    return len(changed)


# ------------------------------------------------------------------ the step
def hand_signs_step(root, report=None, write=True, rep=None):
    import bng
    if not os.path.exists(INTER):                  # another font draws other cells: not one old sign would be known, and nothing would say so
        raise FileNotFoundError(f"hand_signs: {INTER} is missing (apt install fonts-inter)")
    t0 = time.time()
    zi = bng.LevelFiles(root)
    rep = {} if rep is None else rep
    rep.update(signs=0, places={}, unknown=[], stations=0)
    walls = sign_walls.Walls(zi)
    for mod, folder, pic, omap, amap in modules(zi):
        done, odd, img = redraw(zi, mod, folder, pic, omap, amap, walls)
        rep["unknown"] += [f"{folder}:{c}" for c in odd]
        if not done:
            continue
        rep["signs"] += len(done)
        rep["places"][folder] = len(done)
        if not write:
            continue
        changed = {pic: img}
        for extra, alpha in ((omap, True), (amap, False)):
            if extra is None:
                continue
            o = Image.open(io.BytesIO(zi.read(extra))).copy()
            for box, new in done.values():
                a = np.asarray(new)[..., 3]
                o.paste(Image.fromarray(np.dstack([a, a, a])).convert(o.mode) if alpha else new.convert(o.mode), box[:2])
            changed[extra] = o
        rename(zi, os.path.dirname(pic), changed)
    rep["stations"] = stations(zi, f"levels/{LEVEL_NAME}", write)
    rep["seconds"] = round(time.time() - t0)
    print("hand_signs:", rep, flush=True)
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    return rep["signs"] + rep["stations"]


def faults(root):
    """{"near_brand_hand_signs": chain signs of the hand-made places still drawn as before, "unknown_hand_signs": the ones that are neither
    the old drawing nor the new one: nobody knows what they say}; only reads."""
    rep = {}
    n = hand_signs_step(root, write=False, rep=rep)
    return {"near_brand_hand_signs": n, "unknown_hand_signs": len(rep["unknown"])}


if __name__ == "__main__":
    hand_signs_step(*sys.argv[1:3])
