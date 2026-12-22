"""A picture and a readable name for every spawn point in the level selector (v3.5).

info.json listed the spawn points with their object name only. The game (core/levels.lua) then looks for the picture
<level>_preview.png, the level has a .jpg, and the selector showed a broken picture beside "spawn_ponte_tresa".
Each entry gets "preview" (spawn_<place>.jpg in the level folder, from beamng/dati/spawn_previews) and the place's name
as "translationId" (the game shows a text it has no translation for as it is). The default spawn point shows the
level's own picture: that is the game's rule.

The pictures are drawn by spawn_pictures.py from the nightly level, from behind and above the spawn point, looking along the
road (the better of its two directions). No picture of a spawn point: its entry falls back on the level's picture. Idempotent.
Alone: python spawn_previews.py LEVELROOT [REPORT.json]
"""
import json
import os
import sys

from config import LEVEL_NAME
from perf_far import _write

HERE = os.path.dirname(os.path.abspath(__file__))
PICTURES = os.path.join(HERE, "..", "dati", "spawn_previews")
NAMES = {"spawn_magliaso": "Magliaso - road to Pura, start", "spawn_mid": "Road Magliaso - Pura, halfway",
         "spawn_pura": "Road Magliaso - Pura, top", "spawn_cassina_d_agno": "Cassina d'Agno"}
SMALL = ("di", "del", "della")


def title(name):
    if name in NAMES:
        return NAMES[name]
    w = name.removeprefix("spawn_").removesuffix("_paese").split("_")
    return " ".join(x if x in SMALL else x.capitalize() for x in w)


def spawn_previews_step(root, report=None, workers=1):
    lv = root if os.path.isdir(os.path.join(root, "main")) else os.path.join(root, "levels", LEVEL_NAME)
    with open(os.path.join(lv, "info.json"), encoding="utf-8") as f:
        info = json.load(f)
    st = dict(spawn_points=0, pictures=0, without=[])
    for s in info.get("spawnPoints", []):
        name = s["objectname"]
        st["spawn_points"] += 1
        s["translationId"] = title(name)
        src = os.path.join(PICTURES, name + ".jpg")
        if os.path.exists(src):
            with open(src, "rb") as f:
                _write(os.path.join(lv, name + ".jpg"), f.read())
            s["preview"] = name + ".jpg"
            st["pictures"] += 1
        else:
            s["preview"] = info["previews"][0]
            st["without"].append(name)
    _write(os.path.join(lv, "info.json"), json.dumps(info, indent=2).encode())
    print("spawn_previews:", json.dumps(st), flush=True)
    if report:
        _write(report, json.dumps(st, indent=1).encode())
    return st


if __name__ == "__main__":
    spawn_previews_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
