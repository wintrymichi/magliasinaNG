"""The vehicles of the mod: the yellow bus of the Ticino valleys (a configuration of the game's Wentward DT40L, v3.6) and
the two police cars of Ticino (configurations of the ETK 800 wagon and of the Cherrier Tograc).

michi (2026-12-24): "si può aggiungere nella prossima nightly?" The livery, the number plate of Ticino and the sign
controller are by rayselmoni, a friend of michi's, who agrees to its publication with the map (michi, 2026-12-24). Company
names on the map are parodies (michi, 2026-12-18), so the lettering says "PastaAuto" and the emblem is a farfalla; the
real wordmark and horn of the livery as it came are not in the repository.

The police cars (michi, 2026-12-25): the livery is drawn by us after photos of the real cars, white and orange with the
numbers 5273 (cantonal police) and 7182 (municipal police); a public body, so no parody. Light bar, sirens and car are the
game's own parts: a configuration names only the parts that differ from the model's defaults. They carry the number plate
of the bus, with the text wintrymichi on all three (michi).

What it writes, beside levels/ (as radars.py does with the mod's Lua): the files of beamng/mod/vehicles, that is
vehicles/citybus/mng_pastaauto* (configuration, its picture for the selector, skin, material), its controller, which writes FUORI SERVIZIO on the
destination signs, vehicles/etk800/mng_polizia_cantonale*, vehicles/vivace/mng_polizia_comunale* and
vehicles/common/licenseplates/mng_pastaauto_ti. In every level folder: mng_police.vehGroup.json (beamng/mod/level), from
which the game takes the patrol cars of the traffic (gameplay/police.lua). No file of the game is copied or replaced: the
names all carry mng_, and the configuration names the game's own parts and textures.

A finishing step of build_level.py (FINISH); alone: python build_level.py --finish pasta_bus
Idempotent: a rerun writes the same files again. Takes the level folder's root (the folder that has levels/ in it).
"""
import json, os

MOD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mod")


def mod_files():
    """The files of beamng/mod/vehicles, as paths from the root of the mod."""
    out = []
    for d, _, files in os.walk(os.path.join(MOD, "vehicles")):
        out += [os.path.relpath(os.path.join(d, f), MOD).replace("\\", "/") for f in files]
    return sorted(out)


def level_files():
    """The files of beamng/mod/level: they go into the level's own folder, whatever the level is called."""
    return sorted(os.listdir(os.path.join(MOD, "level")))


def pasta_bus_step(root, report=None):
    pairs = [(rel, rel) for rel in mod_files()]
    levels = os.path.join(root, "levels")
    for lv in sorted(os.listdir(levels)) if os.path.isdir(levels) else ():
        if os.path.isdir(os.path.join(levels, lv)):
            pairs += [(f"level/{f}", f"levels/{lv}/{f}") for f in level_files()]
    rep = {"files": [rel for _, rel in pairs]}
    for src, rel in pairs:
        with open(os.path.join(MOD, *src.split("/")), "rb") as f:
            data = f.read()
        dst = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst + ".tmp", "wb") as f:      # a new file: the level may be a hard-linked copy (cp -al)
            f.write(data)
        os.replace(dst + ".tmp", dst)
    print("pasta_bus:", len(rep["files"]), "files", flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep
