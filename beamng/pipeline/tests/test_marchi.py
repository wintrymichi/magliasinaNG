"""The invented brands: no name near a real one, every sign has its drawing, finished stations are recognised."""
import difflib

import hand_signs
import marchi
import shopfronts
import sign_kit
import signs_before
from PIL import Image

REAL = ["Migros", "Coop", "Denner", "Lidl", "Aldi", "Volg", "Manor", "Jumbo", "MediaMarkt", "Raiffeisen", "PostFinance", "La Posta", "Salt", "Decathlon",
        "Spar", "Landi", "Swisscom", "Sunrise", "UBS", "BancaStato", "Ikea", "Eni", "Agip", "Migrol", "Socar", "Avia", "BP", "Shell", "Tamoil", "Esso",
        "Piccadilly", "Euro Servici", "Repsol", "Michelin", "Pirelli", "Goodyear", "Bridgestone", "Tesla", "Ionity", "Zara", "Benetton", "Swatch"]


def names():
    out = {v[0] for v in marchi.FUEL.values()} - {marchi.FUEL["local"][0]}
    out |= {b[1] for b in shopfronts.BRANDS.values()}
    for pool in marchi.POOLS.values():
        out |= {n if isinstance(n, str) else n[0] for n in pool}
    return out


def test_no_name_near_a_real_one():
    near = {(n, r) for n in names() for r in REAL if difflib.SequenceMatcher(None, n.lower(), r.lower()).ratio() >= 0.7}
    assert near <= {("Montamobili", "Tamoil")}             # furniture; the two only share letters


def specs(s):
    if isinstance(s, list):
        for x in s:
            if len(x) == 2:
                yield from specs(x[1])
    else:
        yield s


def test_every_hand_made_sign_can_be_drawn():
    seen = set()
    for mod, (_, cells) in hand_signs.CELLS.items():
        for cell, spec in cells.items():
            for s in specs(spec):
                if s in seen:
                    continue
                seen.add(s)
                im = hand_signs.draw(s, Image.new("RGBA", (240, 80), (255, 255, 255, 255)))
                assert im.size == (240, 80), (mod, cell)
                assert len(im.convert("RGB").getcolors(100000)) > 2, (mod, cell)


def test_parts_of_a_scaled_picture_follow_its_scale():
    old = Image.new("RGBA", (75, 100), (255, 255, 255, 255))
    new = hand_signs.draw([(150,), ((0, 100, 150, 200), "coop")], old)
    assert new.getpixel((40, 30)) == (255, 255, 255, 255) and new.crop((0, 50, 75, 100)).tobytes() != old.crop((0, 50, 75, 100)).tobytes()


def test_every_old_station_name_leads_to_an_invented_one():
    rows = hand_signs.titles()
    assert {k for _, _, k in rows} >= {k for k in signs_before.FUEL if k != "local"}
    assert all(o != n for o, n, _ in rows)
    lengths = [len(o) for o, _, _ in rows]
    assert lengths == sorted(lengths, reverse=True)
    for _, _, k in rows:
        assert sign_kit.name(k) == marchi.FUEL[k][0]
