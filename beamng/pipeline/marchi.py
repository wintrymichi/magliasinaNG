"""The invented chains of the shop signs, billboards and petrol stations (2026-12-31, michi: "tutte le catene, negozi e benzinai").

Up to v3.8 a chain had a parody of its name in its own colours (a letter turned, a mark much like the real one). A parody that near
is no protection for a game that may be sold, so every chain has a name, colours and a mark that belong to nobody. Small places of
their own (bars, grotti, hairdressers) keep their name slightly changed (shopfronts.parody_name).

- INVENTED: key of shopfronts.BRANDS -> (name, second line, board, letters, accent, lettering, mark);
- FUEL: key of fuel_stations.BRANDS -> (name, board, letters, accent, mark);
- CHAINS: other chains, found by their names in OpenStreetMap; they get a name of POOLS by their kind of shop;
- mark(): the marks, plain shapes.
The names were looked for on the web only; before a sale they have to be looked for in Swissreg and EUIPO.
"""
import hashlib, re
from config import ZONE

W, K = (255, 255, 255), (24, 26, 30)
LAKE, SAND, PLUM, PINK = (22, 98, 112), (250, 208, 120), (92, 58, 120), (244, 190, 215)
CREAM, MOSS, NIGHT, LIME = (240, 234, 216), (84, 104, 74), (28, 36, 74), (150, 220, 90)
SLATE, MINT, RUST, WOOD = (56, 62, 70), (126, 206, 190), (196, 92, 58), (120, 72, 40)

INVENTED = {
    # food
    "coop_city": ("Spesalago", "Centro", LAKE, W, SAND, "sans", "waves"),
    "coop_pronto": ("Spesalago", "Svelto", LAKE, W, SAND, "sans", "waves"),
    "coop": ("Spesalago", "", LAKE, W, SAND, "sans", "waves"),
    "migrolino": ("Valmerlino", "", PLUM, W, PINK, "sans", "bird"),
    "migrosbank": ("Banca Valmerlo", "", PLUM, W, PINK, "serif", "bird"),
    "voi": ("Valmerlino", "", PLUM, W, PINK, "sans", "bird"),
    "migros": ("Valmerlo", "", PLUM, W, PINK, "sans", "bird"),
    "denner": ("Botteghìn", "", WOOD, (255, 244, 222), (238, 178, 92), "serif", "barrel"),
    "lidl": ("Cestamatta", "", (236, 232, 214), (60, 82, 46), (150, 176, 84), "sans", "basket"),
    "aldi": ("La Mezzaluna", "", (38, 62, 58), (240, 226, 180), (208, 170, 92), "serif", "moon"),
    "manor": ("Palazzone", "", (70, 40, 44), (244, 226, 200), (206, 160, 110), "serif", "house"),
    "volg": ("Tredici Case", "", (214, 226, 232), (46, 74, 98), (196, 112, 82), "sans", "house"),
    "spar": ("Fruttapane", "", (206, 222, 190), (70, 60, 36), (190, 90, 60), "sans", "leaf"),
    "crai": ("Cascinello", "", (244, 222, 196), (96, 56, 70), (160, 90, 110), "serif", "house"),
    "topcc": ("Carrettone", "", (64, 72, 60), (236, 230, 200), (214, 160, 70), "sans", "wheel"),
    "aligro": ("Ingrossino", "", (92, 96, 104), W, (240, 190, 110), "sans", "crate"),
    # house and garden
    "jumbo": ("Martelmatto", "", SLATE, W, MINT, "sans", "hammer"),
    "obi": ("Martelmatto", "", SLATE, W, MINT, "sans", "hammer"),
    "brico": ("Vitestorta", "", (40, 70, 84), W, (240, 190, 110), "sans", "hammer"),
    "hilti": ("Trapanone", "", (66, 84, 92), W, (250, 208, 120), "sans", "wheel"),
    "landi": ("Zappa e Stivali", "", (112, 88, 52), CREAM, (196, 212, 120), "sans", "leaf"),
    "pangas": ("Fiammella", "Gas", (54, 48, 72), W, (250, 170, 110), "sans", "drop"),
    "ikea": ("Montamobili", "", (222, 206, 182), (74, 62, 88), (150, 110, 150), "sans", "crate"),
    "conforama": ("Casa Comodona", "", (70, 92, 100), W, (244, 206, 160), "sans", "house"),
    "poltronesofa": ("Pisolino", "", (106, 88, 120), (250, 236, 220), (230, 196, 150), "serif_it", "moon"),
    "casa": ("Soprammobile", "", (236, 226, 214), (92, 70, 80), (170, 120, 100), "serif", "crate"),
    # post and banks
    "posta": ("Piccione Espresso", "", (40, 104, 100), W, (250, 190, 150), "sans", "bird"),
    "postfinance": ("Contolino", "", (226, 214, 238), (76, 48, 116), (150, 112, 196), "sans", "coins"),
    "ubs": ("Banca Marmottina", "", MOSS, W, (228, 214, 160), "serif", "mountain"),
    "raiffeisen": ("Banca Formicaio", "", (112, 74, 60), (252, 240, 224), (236, 186, 130), "sans", "hill"),
    "bancastato": ("Banca del Castagno", "", (74, 92, 58), CREAM, (214, 160, 90), "serif", "leaf"),
    "corner": ("Banca Lanterna", "", (64, 56, 84), (244, 230, 190), (240, 196, 100), "serif", "drop"),
    "bps": ("Banca Tre Laghi", "", (62, 108, 122), W, (206, 230, 226), "serif", "waves"),
    "creditsuisse": ("Banca Salvadanaio", "", (150, 104, 112), W, (250, 220, 200), "serif", "coins"),
    # food to eat there
    "mcdonalds": ("Michetta Matta", "", (62, 88, 72), (252, 236, 200), (236, 170, 90), "sans", "bun"),
    "burgerking": ("Brace Allegra", "", (72, 52, 50), (250, 226, 196), (232, 130, 80), "sans", "drop"),
    "kfc": ("Gallo Croccante", "", (92, 74, 44), (255, 240, 206), (236, 180, 80), "sans", "bird"),
    "starbucks": ("Tazza Storta", "", (104, 70, 82), (250, 234, 224), (236, 190, 160), "serif", "cup"),
    "subway": ("Filoncino", "", (178, 132, 78), (52, 38, 28), (92, 60, 36), "sans", "bread"),
    # electronics and telephones
    "mediamarkt": ("Lo Spinotto", "", NIGHT, (214, 240, 160), LIME, "sans", "plug"),
    "interdiscount": ("Cavetto", "", (46, 80, 92), W, (190, 230, 130), "sans", "plug"),
    "fust": ("Lavagira", "", (88, 128, 142), W, (230, 240, 240), "sans", "wheel"),
    "salt": ("Fischietto", "", (120, 160, 150), (24, 40, 44), (40, 70, 76), "sans", "bird"),
    "swisscom": ("Marmottel", "", (16, 84, 92), W, (250, 150, 110), "sans", "signal"),
    "sunrise": ("Squillino", "", (110, 72, 130), W, (250, 214, 130), "sans", "signal"),
    "mobilezone": ("Cornetta", "", (222, 232, 220), (52, 84, 78), (110, 150, 130), "sans", "signal"),
    # sport, clothes, shoes
    "decathlon": ("Passolungo", "", RUST, (255, 250, 240), (60, 44, 40), "sans", "mountain"),
    "intersport": ("Cimalta", "", (70, 100, 92), W, (240, 214, 150), "sans", "mountain"),
    "ochsner": ("Scarponcino", "", (236, 220, 196), (100, 64, 40), (150, 100, 60), "sans", "boot"),
    "dosenbach": ("Passo Felpato", "", (134, 116, 146), W, (240, 226, 200), "sans", "boot"),
    "zara": ("Filo Nero", "", (44, 40, 48), (238, 228, 214), (190, 170, 150), "serif", "button"),
    "hm": ("Sciarpetta", "", (64, 34, 58), (250, 226, 232), (226, 140, 160), "sans", "stripes"),
    "lahalle": ("Bottoni & Bottoni", "", (150, 90, 104), W, (250, 224, 200), "sans", "button"),
    "ca": ("Cappotto", "", (86, 80, 66), (246, 236, 216), (206, 180, 130), "serif", "button"),
    "otto": ("Buonaffare", "", (226, 196, 150), (74, 48, 60), (130, 80, 96), "sans", "crate"),
    # the rest
    "tigota": ("Saponetta", "", (196, 220, 226), (54, 74, 110), (120, 140, 190), "sans", "bubbles"),
    "qualipet": ("Codalunga", "", (150, 116, 80), W, (250, 230, 190), "sans", "paw"),
    "maxizoo": ("Trottabau", "", (92, 120, 130), W, (250, 220, 170), "sans", "paw"),
    "mcoptik": ("Occhio di Lince", "", (96, 80, 60), (252, 240, 214), (230, 190, 110), "sans", "glasses"),
    "fielmann": ("Vistalago", "", (60, 96, 120), W, (200, 226, 236), "sans", "glasses"),
    "visilab": ("Occhialuto", "", (232, 224, 236), (84, 64, 104), (150, 120, 170), "sans", "glasses"),
    "kkiosk": ("Edicola Passerotto", "", (150, 90, 70), (255, 244, 226), (250, 210, 150), "sans", "bird"),
    "amavita": ("Farmacia Genzianella", "", W, (64, 66, 140), (0, 140, 65), "sans", "cross"),
    "sunstore": ("Farmacia Stella Alpina", "", W, (90, 96, 110), (0, 140, 65), "sans", "cross"),
    "ibis": ("Locanda Sbadiglio", "HOTEL", (72, 78, 112), W, (226, 214, 170), "sans", "moon"),
    "novotel": ("Cuscino d'Oro", "HOTEL", (92, 70, 56), (248, 232, 196), (222, 180, 96), "serif", "moon"),
    "axa": ("Ombrellone", "Assicurazioni", (116, 134, 100), W, (250, 236, 190), "sans", "umbrella"),
    # cars: makes that do not exist
    "emilfrey": ("Autocentro Ruotalago", "", (60, 88, 96), W, (190, 220, 214), "sans", "wheel"),
    "mercedes": ("Corvaia", "Autosalone", (48, 46, 58), (226, 220, 210), (190, 160, 120), "serif", "wheel"),
    "bmw": ("Stambecco", "Garage", (214, 216, 204), (64, 72, 52), (130, 140, 90), "sans", "mountain"),
    "porsche": ("Saettina", "Centro", (74, 34, 44), (240, 220, 200), (214, 150, 130), "serif", "bolt"),
    "jeep": ("Camoscio", "4x4", (126, 104, 74), W, (240, 226, 190), "sans", "mountain"),
    "toyota": ("Tassobarbasso", "", (70, 96, 84), W, (230, 220, 150), "sans", "leaf"),
    "volkswagen": ("Cinghialotto", "Garage", (90, 74, 66), W, (226, 196, 160), "sans", "wheel"),
    "audi": ("Altavelo", "Garage", (54, 66, 72), W, (240, 180, 130), "sans", "bird"),
    "skoda": ("Freccialunga", "Garage", (106, 118, 130), W, (240, 226, 170), "sans", "bolt"),
    "renault": ("Lucciolina", "Garage", (62, 60, 88), (240, 240, 190), (220, 226, 120), "sans", "drop"),
    "fiat": ("Zanzarino", "Garage", (172, 190, 196), (44, 56, 66), (90, 110, 124), "sans", "wheel"),
    "ford": ("Traversone", "Garage", (112, 82, 92), W, (240, 210, 200), "sans", "wheel"),
    "honda": ("Libellula", "Garage", (190, 216, 206), (36, 78, 80), (80, 130, 130), "sans", "leaf"),
    "peugeot": ("Volpacchiotto", "Garage", (164, 96, 60), W, (252, 224, 190), "sans", "paw"),
    "lexus": ("Argentera", "Garage", (140, 142, 150), (28, 30, 40), (60, 64, 80), "serif", "moon"),
    "volvo": ("Rennabella", "Garage", (92, 82, 72), (246, 240, 226), (206, 190, 160), "serif", "mountain"),
}

# petrol stations: name, board, letters, accent, mark
FUEL = {
    "ene": ("Benzalago", (30, 92, 104), W, (250, 196, 120), "waves"),
    "asso": ("Scintillona", (84, 60, 96), W, (250, 206, 130), "bolt"),
    "sokar": ("Pienotto", (62, 82, 66), (246, 240, 214), (226, 180, 100), "barrel"),
    "avya": ("Vialonga", (120, 78, 64), W, (244, 214, 170), "mountain"),
    "migrolini": ("Valmerlino", PLUM, W, PINK, "bird"),
    "migrul": ("Valmerlo Pieno", PLUM, W, PINK, "bird"),
    "coup": ("Spesalago Svelto", LAKE, W, SAND, "waves"),
    "piccadolly": ("Tornantino", (70, 76, 90), (250, 226, 190), (240, 150, 110), "wheel"),
    "quik": ("Presto e Pieno", (96, 112, 70), W, (246, 232, 160), "bolt"),
    "tamuil": ("Goccia Alpina", (206, 218, 214), (48, 70, 80), (90, 140, 150), "drop"),
    "shall": ("Lumacarbura", (140, 104, 120), W, (250, 220, 200), "wheel"),
    "pb": ("Quadrifoglietto", (70, 100, 92), W, (206, 226, 160), "leaf"),
    "erk": ("Cavalcavia", (220, 210, 196), (72, 58, 66), (150, 110, 100), "hill"),
    "agrula": ("Trattorella", (110, 92, 56), W, (232, 214, 140), "wheel"),
    "rusel": ("Serbatoione", (104, 122, 134), W, (246, 214, 170), "barrel"),
    "citty": ("Rondò", (228, 216, 226), (80, 54, 82), (150, 110, 150), "wheel"),
    "sereno": ("Pieno Sereno", (72, 84, 116), W, (244, 212, 150), "moon"),
    "local": ("Benzina Ticino" if ZONE else "Benzina Malcantone", (30, 85, 55), W, (240, 190, 40), "drop"),
}

# (names of a chain, as in OpenStreetMap, without accents and in lower case) by kind of the invented name they get
CHAINS = {
    "clothes": "repossi|pull ?& ?bear|bata|replay|samsonite|patek philippe|tourbillon|giorgio armani|birkenstock|brunello cucinelli|bucherer|calzedonia|carpisa|dkny|guess|gucci|gubelin|hermes|intimissimi|louis vuitton|"
               "marc o'?polo|massimo dutti|moncler|montblanc|new yorker|paul ?& ?shark|pennyblack|pkz|prada|swarovski|swatch|terranova|"
               "tezenis|tally weijl|benetton|valleverde|vogele|zadig ?& ?voltaire|zegna|claire'?s|united colors.*|mammut|max ?mara|beldona|yamamay|"
               "goldenpoint|les ambassadeurs|bally|dior|armani|versace|cartier|rolex|omega|chanel|burberry|fendi|bulgari|tissot|"
               "levi'?s|nike|adidas|puma|tommy hilfiger|lacoste|hugo boss|timberland|geox|foot ?locker|snipes|bershka|mango|"
               "stradivarius|esprit|vero moda|jack ?& ?jones|liu ?jo|assos|charles vogele|ferragamo|loro piana|bottega veneta|"
               "tod'?s|wolford|falconeri|napapijri|the north face|patagonia|salewa|schild|blackout|chicco|okaidi|vicunha",
    "furniture": "jysk|bauhaus|febal|siematic|scavolini|sanitas troesch|micasa|dorelan|risparmio casa|mondo risparmio|pfister|"
                 "maisons du monde|lipo|livique|xxxlutz|hornbach|lube|molteni|poliform|boffi",
    "bank": "hsbc|union bancaire privee|uno swiss bank|arner|banca julius bar|banca zarattini|.*kantonalbank|raiff.*|bsi|efg|banca ?cler|banco cler|cler|julius bar|deutsche bank|credinvest|zarattini|banca del sempione|lgt|"
            "banca cantonale|bper|banca stato|banco dello stato|banca dello stato|stato|credito bergamasco|"
            "banca popolare|cantunala|valiant|pictet|vontobel|lombard odier|intesa sanpaolo|unicredit|banca del ceresio|postomat",
    "beauty": "douglas|marionnaud|christian dior|muller|import parfumerie|l'?occitane|kiko|sephora|yves rocher|rituals|lush|"
              "la biosthetique|acqua dell'?elba|the body shop",
    "hairdresser": "jean louis david|dessange|la biosthetique|gidor|franck provost",
    "optician": "amplifon|audika|mc ?copti[ck]|mc opti[ck]|mcopti[ck]|neuroth|berdoz|kochoptik|grandoptical",
    "convenience": r"avec\b.*|eni\b.*|bp shop.*|piccadilly|shell shop|socar shop|spar express|carrefour.*|tigros|sigma|migross|conad|esselunga|"
                   "volg|agip.*|tamoil.*|carrefour market",
    "supermarket": "carrefour.*|tigros|sigma|migross|conad|esselunga|iper|globus|globi|prodega|aligro",
    "kiosk": "eni\\b.*|avec\\b.*|relay|press ?& ?books|naville|valora|k ?kiosk|chicco d'?oro|caffe chicco d'?oro",
    "cafe": "nespresso|mccafe|eni\\b.*|bar cafe eni|chicco d'?oro|illy|lavazza|segafredo|caffe vergnano.*|cafe vergnano.*",
    "bar": "bar tamoil|autogrill|bar eni|bar agip",
    "restaurant": "autogrill|movenpick.*|marche.*|vapiano|holy cow!?|nordsee|hard rock cafe|spiga|roadhouse|old wild west|"
                  "caffe vergnano.*|cafe vergnano.*|molino|segafredo",
    "bakery": "laderach|brezelkonig|lindt|sprungli|chocolat stella.*|merkur|paul|cioccolat italiani",
    "wine": "movenpick.*",
    "fast_food": "marche.*|10'? dieci|dieci|domino'?s|pizza hut|five guys|holy cow!?|pizzamania.*|old wild west|spontini|"
                 "fireaway|burgerlution|taco bell|popeyes|marche bellinzona.*",
    "pharmacy": "benu|pharmacieplus.*|pharamcieplus.*|farmacieplus|coop vitality|toppharm.*|dr\\.? bahler.*",
    "electronics": "centro fust|ep|link'?em shop|apple.*|wingo|yallo|digitec|galaxus|expert|euronics|unieuro|trony|gamestop|m-?electronics|melectronics|samsung.*",
    "car": "mclaren|amag.*|opel|seat|tesla|citroen|mitsubishi|nissan|hyundai|kia|mazda|suzuki|subaru|ferrari|maserati|lamborghini|alfa romeo|"
           "dacia|mini|land rover|jaguar|smart|cupra|byd|polestar|mg|ds|infiniti|chevrolet|cadillac|aston martin|bentley|"
           "auto storelli - citroen|auto luserte - concessionaria mits.*",
    "garage": "bestdrive|bosch car service.*|pneu egger|point s|midas|euromaster|adam touring|carglass|norauto",
    "sports": "11teamsports|bachli.*|assos.*|sportxx|sport ?xx|snowtrex|transa|stocker|athleticum|cisalfa|df sport|scott|specialized",
    "bicycle": "ktm|yamaha|ducati|kawasaki|harley.*|triumph|vespa|piaggio|gilera.*|klim.*|aprilia|bmw motorrad|canyon|trek|kymco|sym",
    "office": "adecco|allianz|assiwey|baloise|basilese|la basilese|concordia|engel ?& ?volkers|helsana|la mobiliare|re/?max.*|.*sotheby'?s.*|"
              "vaudoise|zurich|zurigo|generali|swiss ?life|css|groupe mutuel|visana|sanitas|swica|kpt|assura|helvetia|bosshard|"
              "sympany|atupri|okk|s&p immomarketing.*|avis|hertz|europcar|sixt|bluvacanze",
    "shop": "flying tiger.*|hotelplan|kuoni|allianz travel|lastminute.*|bluvacanze|tui|globetrotter|orell fussli|lego.*|"
            "depot|sostrene grene|normal|tedi|action|nanu-nana|swisscolor|robert aebi.*|avis|hertz|europcar|sixt|"
            "victorinox|toys ?r ?us|franz carl weber|weltbild",
    "hotel": ".*radisson.*|.*hilton.*|ramada.*|holiday inn.*|the chedi|motel one|best western.*|movenpick.*|ican h|7132.*|"
             "mercure.*|sheraton.*|marriott.*|swiss diamond.*|sunstar.*",
    "mall": "foxtown.*",
    "ice_cream": "grom|venchi|movenpick.*",
    "tyres": "michelin|pirelli|continental|bridgestone|fulda|goodyear|dunlop",
    "cinema": "cinestar.*|pathe.*|kitag.*",
    "charging": "gofast|ionity|tesla supercharger|evpass|move",
    "pet": "petfriends.*|fressnapf",
}
POOLS = {
    "clothes": ("Filo di Lago", "Spilla e Seta", "Il Ditale", "Asola Storta", "Guardaroba 21", "Lana Cotta", "Taschino", "Orlo Perfetto",
                "Nastro Lungo", "Attaccapanni", "Ago e Spago", "Vestibene", "Polsino", "Il Baule di Nonna", "Risvolto", "Cerniera Lampo",
                "Bavero Alto", "Manica Larga", "Tre Fodere", "Fazzoletto Rosso", "Rocchetto d'Oro", "Punto Croce", "Velluto a Coste", "Doppio Petto",
                "Cappello di Paglia", "Sottana e Panciotto", "Lo Strascico", "Bretella Allegra"),
    "furniture": ("Cassettone", "Mensola Dritta", "Il Comò", "Salotto Buono", "Quattro Gambe"),
    "bank": ("Banca della Fontana", "Banca Ghianda", "Cassa del Mulino", "Banca Ponte Vecchio di Sotto", "Banca del Gufo", "Cassa Scoiattolo"),
    "beauty": ("Profumo di Tiglio", "Acqua e Viola", "Il Flaconcino"),
    "hairdresser": ("Ricciolo Ribelle", "Forbici d'Autore"),
    "optician": ("Lente Contenta", "Orecchio Fino", "Civetta Ottica"),
    "convenience": ("Bottegone", "Ultimo Minuto", "Sosta e Spesa"),
    "supermarket": ("Bottegone", "Sportafoglio Piccolo", "Mercatone Lontra"),
    "kiosk": ("Edicola Volante", "Carta e Caramelle"),
    "cafe": ("Caffè Moka Pazza", "Caffè Cucchiaino", "Caffè Schiumetta"),
    "bar": ("Bar Autososta", "Bar Ruotino"),
    "restaurant": ("Forchettone", "Sosta Golosa", "Mestolo Felice"),
    "bakery": ("Nocciolina Reale", "Croccantino", "Trecciadoro"),
    "wine": ("Tappo di Sughero",),
    "fast_food": ("Spicchio Volante", "Mozzarella Corre", "Fame da Lupi"),
    "pharmacy": ("Farmacia Achillea", "Farmacia Malva", "Farmacia Tarassaco"),
    "electronics": ("Transistorino", "Pixelotto", "Doppia Spina"),
    "car": ("Autosalone Marmitta", "Autosalone Tornante", "Autosalone Bielletta", "Autosalone Freccialenta", "Autosalone Ghepardino"),
    "garage": ("Garage Gomma a Terra", "Garage Cricchetto", "Garage Pistoncino"),
    "sports": ("Scarpinata", "Fiatone Sport", "Zaino Leggero"),
    "bicycle": ("Due Ruote e Mezza", "Motofaina", "Pedalone"),
    "office": ("Studio Paracadute", "Assicura Lontra", "Agenzia Girasole", "Studio Quattro Chiavi"),
    "shop": ("Cianfrusaglia", "Valigia Pronta", "Il Mappamondo", "Trottolina"),
    "hotel": ("Albergo Camomilla", "Albergo Nuvola Rosa", "Albergo Valigino"),
    "mall": ("Outlet Vicolo Corto",),
    "ice_cream": ("Gelateria Pallina", "Gelateria Tre Gusti"),
    "tyres": ("Gommalesta", "Rotolino", "Battistrada Allegro", "Copertone & Figli", "Tassello", "Camera d'Aria"),
    "cinema": ("Cinema Lucciola",),
    "charging": ("Presalesta", "Saettapresa"),
    "pet": ("Amici a Quattro Zampe",),
}
_FLAT = str.maketrans("àáâäãåèéêëìíîïòóôöõùúûüçñš’", "aaaaaaeeeeiiiiooooouuuucns'")


def flat(name):
    return name.lower().translate(_FLAT).strip()


def chain_name(name, kind):
    """The invented name of a chain that BRANDS does not have, None for a place of its own. The same chain has the same name everywhere."""
    rx = CHAINS.get(kind)
    if not rx or not name:
        return None
    low = flat(name)
    m = re.match(r"(?:%s)(?=$|[^a-z0-9])" % rx, low)
    if not m:
        return None
    pool = POOLS[kind]
    word = re.split(r"[ .!-]", m.group(0))[0]
    return pool[int.from_bytes(hashlib.md5(f"chain:{word}".encode()).digest()[:4], "little") % len(pool)]


def mark(sk, name, box, c, bg):
    """The small mark beside the name: plain shapes, one for each kind of shop. False: no mark of this name."""
    x0, y0, x1, y1 = box
    s = min(x1 - x0, y1 - y0)
    x0, y0 = (x0 + x1 - s) / 2, (y0 + y1 - s) / 2
    U = lambda u, v: (x0 + u * s, y0 + v * s)
    E = lambda u, v, r, col: sk.ellipse(*U(u - r, v - r), *U(u + r, v + r), fill=col)
    if name == "waves":
        for v in (0.25, 0.5, 0.75):
            for u in (0.17, 0.5, 0.83):
                sk.arc((*U(u - 0.17, v - 0.14), *U(u + 0.17, v + 0.14)), 180 if u != 0.5 else 0, 360 if u != 0.5 else 180, c, s * 0.08)
    elif name == "bird":
        E(0.45, 0.55, 0.3, c); E(0.72, 0.3, 0.17, c); E(0.76, 0.27, 0.035, bg)
        sk.poly([U(0.86, 0.24), U(1.0, 0.32), U(0.86, 0.38)], c); sk.poly([U(0.25, 0.45), U(0.0, 0.85), U(0.35, 0.8)], c)
    elif name == "barrel":
        E(0.5, 0.5, 0.42, c); E(0.5, 0.5, 0.33, bg); E(0.5, 0.5, 0.1, c)
    elif name == "basket":
        sk.arc((*U(0.2, 0.05), *U(0.8, 0.85)), 180, 360, c, s * 0.08)
        sk.poly([U(0.05, 0.45), U(0.95, 0.45), U(0.8, 0.95), U(0.2, 0.95)], c)
    elif name == "moon":
        E(0.5, 0.5, 0.45, c); E(0.68, 0.4, 0.36, bg)
    elif name == "house":
        for u, h in ((0.0, 0.45), (0.35, 0.2), (0.7, 0.55)):
            sk.poly([U(u, 0.95), U(u, h), U(u + 0.15, h - 0.15), U(u + 0.3, h), U(u + 0.3, 0.95)], c)
    elif name == "stripes":
        for q in range(4):
            sk.poly([U(0.05 + q * 0.24, 0.05), U(0.19 + q * 0.24, 0.05), U(0.19 + q * 0.24, 0.95), U(0.05 + q * 0.24, 0.8)], c)
    elif name == "hammer":
        sk.poly([U(0.42, 0.3), U(0.58, 0.3), U(0.58, 0.98), U(0.42, 0.98)], c)
        sk.poly([U(0.1, 0.08), U(0.8, 0.08), U(0.95, 0.24), U(0.8, 0.36), U(0.1, 0.36)], c)
    elif name == "plug":
        for u in (0.3, 0.58):
            sk.poly([U(u, 0.02), U(u + 0.12, 0.02), U(u + 0.12, 0.35), U(u, 0.35)], c)
        sk.poly([U(0.15, 0.35), U(0.85, 0.35), U(0.7, 0.72), U(0.3, 0.72)], c); sk.poly([U(0.45, 0.7), U(0.55, 0.7), U(0.55, 1), U(0.45, 1)], c)
    elif name == "mountain":
        sk.poly([U(0.0, 0.9), U(0.38, 0.15), U(0.62, 0.58), U(0.74, 0.4), U(1.0, 0.9)], c)
    elif name == "coins":
        for v in (0.72, 0.5, 0.28):
            sk.ellipse(*U(0.1, v - 0.14), *U(0.9, v + 0.14), fill=c, outline=bg, width=s * 0.04)
    elif name == "signal":
        for q in range(4):
            sk.poly([U(0.04 + q * 0.25, 0.95), U(0.04 + q * 0.25, 0.75 - q * 0.2), U(0.2 + q * 0.25, 0.75 - q * 0.2), U(0.2 + q * 0.25, 0.95)], c)
    elif name == "leaf":
        sk.poly([U(0.08, 0.92), U(0.12, 0.45), U(0.4, 0.14), U(0.92, 0.08), U(0.86, 0.6), U(0.55, 0.88)], c)
        sk.line([U(0.02, 0.98), U(0.7, 0.3)], bg, s * 0.06)
    elif name == "wheel":
        E(0.5, 0.5, 0.46, c); E(0.5, 0.5, 0.32, bg); E(0.5, 0.5, 0.12, c)
        for a, b in ((0.0, 0.32), (0.32, 0.0), (0.23, 0.23), (0.23, -0.23)):
            sk.line([U(0.5 - a, 0.5 - b), U(0.5 + a, 0.5 + b)], c, s * 0.06)
    elif name == "crate":
        sk.poly([U(0.06, 0.2), U(0.94, 0.2), U(0.94, 0.9), U(0.06, 0.9)], c)
        for v in (0.4, 0.62):
            sk.line([U(0.06, v), U(0.94, v)], bg, s * 0.06)
    elif name == "hill":
        for v, r in ((0.95, 0.46), (0.68, 0.3), (0.45, 0.17)):
            sk.poly([U(0.5 - r, v), U(0.5 - r * 0.6, v - 0.26), U(0.5 + r * 0.6, v - 0.26), U(0.5 + r, v)], c)
    elif name == "bun":
        sk.arc((*U(0.24, 0.3), *U(0.76, 0.82)), 180, 360, c, s * 0.26)
        sk.line([U(0.08, 0.64), U(0.92, 0.64)], c, s * 0.08)
        sk.poly([U(0.1, 0.74), U(0.9, 0.74), U(0.82, 0.92), U(0.18, 0.92)], c)
    elif name == "boot":
        sk.poly([U(0.22, 0.08), U(0.56, 0.08), U(0.58, 0.5), U(0.94, 0.66), U(0.94, 0.8), U(0.22, 0.8)], c)
        sk.line([U(0.18, 0.9), U(0.96, 0.9)], c, s * 0.09)
    elif name == "button":
        E(0.5, 0.5, 0.45, c); E(0.5, 0.5, 0.35, bg); E(0.5, 0.5, 0.31, c)
        for u in (0.4, 0.6):
            for v in (0.4, 0.6):
                E(u, v, 0.055, bg)
    elif name == "bubbles":
        E(0.36, 0.62, 0.32, c); E(0.74, 0.34, 0.2, c); E(0.44, 0.16, 0.1, c); E(0.27, 0.52, 0.07, bg)
    elif name == "umbrella":
        sk.poly([U(0.04, 0.5), U(0.18, 0.24), U(0.5, 0.1), U(0.82, 0.24), U(0.96, 0.5)], c)
        sk.line([U(0.5, 0.5), U(0.5, 0.94)], c, s * 0.07)
    elif name == "drop":
        E(0.5, 0.64, 0.31, c)
        sk.poly([U(0.5, 0.02), U(0.79, 0.54), U(0.21, 0.54)], c)
    elif name == "bolt":
        sk.poly([U(0.62, 0.02), U(0.16, 0.56), U(0.46, 0.56), U(0.34, 0.98), U(0.84, 0.4), U(0.54, 0.4)], c)
    else:
        return False
    return True
