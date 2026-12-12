"""The season of the level (v3.2): summer by default, the October look of v2.0-v3.1.2 as a preset.

michi, 2026-12-12 (thread "Aumentare molto il dettaglio del Malcantone"): summer by default (green flowering meadows,
sun), October kept as a preset. Build with MAGLIASO_SEASON=autumn for the October level.

- the meadows: groundcover.SUMMER_COVERS / AUTUMN_COVERS (groundcover.COVERS follows the season);
- the sky: SKY below, read by build_level.stage_sky. Summer: the solstice (day 172), few fair-weather clouds, a sun a
  little whiter and an ambient light a little higher than October's (the first live test, with ambient 0.95, made the
  terrain's grass detail texture a mottled carpet in the sun), less haze.

Tested live in the game before the pipeline (beamng/verifica/dettaglio/mngestate.lua, verifica/dettaglio/prova_estate):
the summer sky cost 0-2 fps at five spots and 9 fps at one (prato_nord, 87 -> 78; cause not known).

Finish step `season` (python build_level.py --finish season): on a built level (a zip can be patched) it replaces the
meadow GroundCovers (groundcover.MEADOW_COVER_NAMES, the undergrowth and the wood grass are left alone), adds the
meadow materials it needs to art/shapes/groundcover/main.materials.json and sets the sky fields. Idempotent.
"""
import json, os, re
import bng
import groundcover

SEASON = groundcover.SEASON
# object name -> {field: value}
SKY = {
    "autumn": {   # Street View capture: October 2022, late morning, hazy and mostly overcast
        "tod": {"day": 280},
        "clouds": {"coverage": 1.1, "exposure": 1.4},
        "sunsky": {"sunScale": [0.996, 0.831, 0.729, 1], "ambientScale": [1, 0.894, 0.78, 1]},
        "theLevelInfo": {"fogDensity": 1.3e-04},
    },
    "summer": {
        "tod": {"day": 172},
        "clouds": {"coverage": 0.35, "exposure": 1.6},
        "sunsky": {"sunScale": [0.97, 0.9, 0.8, 1], "ambientScale": [1.0, 0.97, 0.93, 1]},
        "theLevelInfo": {"fogDensity": 8e-05},
    },
}


def sky(name):
    """The season's fields of the sky object `name` (stage_sky)."""
    return dict(SKY.get(SEASON, SKY["summer"]).get(name, {}))


def season_step(root, report=None):
    zi = bng.LevelFiles(root)
    rep = {"season": SEASON, "covers_removed": [], "covers_added": [], "sky_fields": 0, "materials_added": []}
    with zi.writer() as zo:
        for i in zi.infolist():
            n = i.filename
            data = zi.read(i)
            if n.endswith("/art/shapes/groundcover/main.materials.json"):
                mats = json.loads(data.decode("utf-8"))
                for m in groundcover.materials():
                    if m["name"] not in mats or mats[m["name"]] != m:
                        rep["materials_added"].append(m["name"])
                    mats[m["name"]] = m
                data = json.dumps(mats, indent=1).encode("utf-8")
            elif n.endswith("level_objects/vegetation/items.level.json"):
                objs = [json.loads(l) for l in data.decode("utf-8").splitlines() if l.strip()]
                parent = next((o["__parent"] for o in objs if o.get("name") in groundcover.MEADOW_COVER_NAMES),
                              "vegetation")
                keep = []
                for o in objs:
                    if o.get("class") == "GroundCover" and o.get("name") in groundcover.MEADOW_COVER_NAMES:
                        rep["covers_removed"].append(o["name"])
                    else:
                        keep.append(o)
                for o in groundcover.objects():
                    o["__parent"] = parent
                    keep.append(o)
                    rep["covers_added"].append(o["name"])
                data = ("\n".join(json.dumps(o, separators=(",", ":")) for o in keep) + "\n").encode("utf-8")
            elif n.endswith("level_objects/sky_and_sun/items.level.json"):
                objs = [json.loads(l) for l in data.decode("utf-8").splitlines() if l.strip()]
                for o in objs:
                    for k, v in sky(o.get("name", "")).items():
                        o[k] = v
                        rep["sky_fields"] += 1
                    if o.get("class") == "TimeOfDay" and "day" in sky("tod"):
                        o["day"] = sky("tod")["day"]
                data = ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")
            zo.writestr(i, data, compress_type=i.compress_type)
    print("season:", {k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()})
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep
