#!/usr/bin/env python3
"""What the map's search knows: addresses_ticino.csv.gz and names_ticino.csv.gz (both of swisstopo, fetch_swisstopo.py) in one small file.

    python godot/export/map/places.py [--out godot/game/ui/map/places.bin]

The same container as roads.bin (roads.py). Lists: counts [streets, towns, addresses, names, kinds]; town (street -> its town); first (street ->
its first address, one more at the end); ax, ay (addresses, dm in map metres); px, py (names, dm), kind, rank (names; the higher the sooner
it is shown). Text, a line each: streets, towns (postcode and place, tab, commune), house numbers, names, kinds.
"""
import argparse, csv, gzip, os, re
import numpy as np
from roads import CORNER, write

HERE = os.path.dirname(os.path.abspath(__file__))
# swissNAMES3D's kind -> what the player reads, rank + 3
KINDS = {"Ort": ("Paese", 6), "Ortsteil": ("Quartiere", 4), "Quartier": ("Quartiere", 4), "Quartierteil": ("Quartiere", 3), "Haltestelle Bahn": ("Stazione", 5),
         "Haltestelle Bus": ("Fermata del bus", 1), "Haltestelle Schiff": ("Battello", 3), "Pass": ("Passo", 4), "Strassenpass": ("Passo", 6),
         "Hauptgipfel": ("Montagna", 4), "Alpiner Gipfel": ("Montagna", 4), "Gipfel": ("Montagna", 3), "Haupthuegel": ("Collina", 3),
         "Huegel": ("Collina", 3), "Felskopf": ("Montagna", 2), "Massiv": ("Montagna", 3), "Grat": ("Cresta", 2), "See": ("Lago", 5), "Seeinsel": ("Isola", 4),
         "Tal": ("Valle", 2), "Haupttal": ("Valle", 5), "Landschaftsname": ("Regione", 5), "Gebiet": ("Zona", 2), "Gletscher": ("Ghiacciaio", 2),
         "Wasserfall": ("Cascata", 4), "Staumauer": ("Diga", 5), "Staudamm": ("Diga", 5), "Kraftwerkareal": ("Centrale elettrica", 3), "Gebaeude": ("Edificio", 2),
         "Offenes Gebaeude": ("Edificio", 2), "Turm": ("Torre", 3), "Historisches Areal": ("Monumento", 4), "Denkmal": ("Monumento", 3),
         "Sakrales Gebaeude": ("Chiesa", 3), "Kapelle": ("Cappella", 2), "Bildstock": ("Cappella", 1), "Klosterareal": ("Convento", 3),
         "Schul- und Hochschulareal": ("Scuola", 3), "Spitalareal": ("Ospedale", 4), "Strasse": ("Strada", 3), "Ausfahrt": ("Uscita dell'autostrada", 3),
         "Ein- und Ausfahrt": ("Uscita dell'autostrada", 3), "Verzweigung": ("Svincolo", 3), "Campingplatzareal": ("Campeggio", 3), "Schwimmbadareal": ("Lido", 4),
         "Oeffentliches Parkplatzareal": ("Parcheggio", 2), "Oeffentliches Parkareal": ("Parco", 3), "Rastplatzareal": ("Area di sosta", 3),
         "Zollamt 24h 24h": ("Dogana", 4), "Zollamt eingeschraenkt": ("Dogana", 3), "Golfplatzareal": ("Golf", 3), "Aussichtspunkt": ("Belvedere", 4),
         "Freizeitanlagenareal": ("Svago", 3), "Messeareal": ("Fiera", 3), "Zooareal": ("Zoo", 3), "Rodelbahn": ("Slittovia", 3), "Skilift": ("Sciovia", 2),
         "Sesselbahn": ("Seggiovia", 3), "Gondelbahn": ("Cabinovia", 3), "Luftseilbahn": ("Funivia", 3), "Uebrige Bahnen": ("Impianto", 2),
         "Privates Fahrareal": ("Pista", 4), "Flugfeldareal": ("Aerodromo", 4), "Flugplatzareal": ("Aeroporto", 6), "Heliport": ("Eliporto", 3),
         "Sportplatzareal": ("Centro sportivo", 4), "Lokalname swisstopo": ("Località", 1), "Flurname swisstopo": ("Località", 0),
         "Grotte, Hoehle": ("Grotta", 2), "Brunnen": ("Fontana", 2), "Normalspur": ("Ferrovia", 1), "Graben": ("Valle", 0), "Quelle": ("Sorgente", 0)}
PEOPLE = {"10'000 bis 49'999": 4, "2'000 bis 9'999": 3, "1'000 bis 1'999": 2, "100 bis 999": 1}
NEAR = 250.0                 # m: the same name and kind closer than this is one place (a tunnel in pieces, a stop on both sides)


def table(name):
    with gzip.open(os.path.join(HERE, name), "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def number_key(n):
    m = re.match(r"(\d+)(.*)", n)
    return (int(m[1]), m[2].lower()) if m else (10 ** 6, n.lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "game", "ui", "map", "places.bin"))
    a = ap.parse_args()
    streets = {}
    for r in table("addresses_ticino.csv.gz"):
        if r["street"].strip():
            streets.setdefault((r["street"].strip(), r["zip"] + "\t" + r["town"]), []).append((r["number"].strip(), float(r["x"]), float(r["y"])))
    names_s, town, first, num, xy, towns = [], [], [0], [], [], {}
    for (s, t), rows in sorted(streets.items()):
        # the register has garages and sheds without a number: they only say where a street without any number is
        rows = sorted({r for r in rows if r[0]}, key=lambda r: number_key(r[0])) or [rows[len(rows) // 2]]
        names_s.append(s)
        town.append(towns.setdefault(t, len(towns)))
        for n, x, y in rows:
            num.append(n)
            xy.append((x, y))
        first.append(len(num))
    kinds = sorted({k for k, _ in KINDS.values()})
    seen, P, unknown = {}, [], {}
    for r in table("names_ticino.csv.gz"):
        if r["kind"] not in KINDS:
            unknown[r["kind"]] = unknown.get(r["kind"], 0) + 1
            continue
        k, rank = KINDS[r["kind"]]
        x, y = float(r["x"]), float(r["y"])
        if any(np.hypot(x - u, y - v) < (3000 if k in ("Ferrovia", "Svincolo") else NEAR) for u, v in seen.setdefault((r["name"], k), [])):
            continue
        seen[(r["name"], k)].append((x, y))
        P.append((r["name"], x, y, kinds.index(k), rank + PEOPLE.get(r["people"], 0)))
    A, Q = np.array(xy) - CORNER, np.array([p[1:3] for p in P]) - CORNER
    dm = lambda v: np.round(v * 10).astype(int)
    parts = [("counts", "i", [len(names_s), len(towns), len(num), len(P), len(kinds)]), ("town", "i", town), ("first", "i", first), ("ax", "i", dm(A[:, 0])),
             ("ay", "i", dm(A[:, 1])), ("px", "i", dm(Q[:, 0])), ("py", "i", dm(Q[:, 1])), ("kind", "b", [p[3] for p in P]), ("rank", "b", [p[4] for p in P])]
    write(a.out, parts, names_s + list(towns) + num + [p[0] for p in P] + kinds)
    print(f"{len(names_s)} streets in {len(towns)} places, {len(num)} addresses, {len(P)} names, {os.path.getsize(a.out) / 1e6:.1f} MB; left out: {unknown}")


if __name__ == "__main__":
    main()
