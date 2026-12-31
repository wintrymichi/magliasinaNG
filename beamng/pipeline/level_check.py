"""Last look at a finished light level before it is packed (nightly_v35.yml): it stops the build on a fault.

Every shape, material and picture the level names must be there, every .cdae must decode, no persistentId twice, the
loader's files (stream/) and Lua must be in place, and the counts must be near those of the levels that were checked by
hand on 2026-12-22 (WITH_SKIN) and 2026-12-24 (LIMITS). It reads only. Alone: python level_check.py LEVELROOT [REPORT.json]
"""
import collections
import glob
import json
import os
import re
import sys
import xml.dom.minidom

import numpy as np
from PIL import Image

import cdae
from config import LEVEL_NAME, ZONE

LIMITS = {"statics": (6500, 9500), "streamed": (3000, 4500), "forest_items": (1_800_000, 2_800_000),
          "always_loaded_mb": (1000, 2300), "streamed_mb": (2800, 4200), "collision_triangles": (9e6, 14e6),
          "roads": (400, 460), "races": (1, 200), "spawn_pictures": (33, 60)}
WITH_SKIN = {"statics": (9000, 13000), "streamed": (4000, 8000), "streamed_mb": (3000, 6000),
             "collision_triangles": (15e6, 26e6)}      # a level that still has its terrain skin (before one_ground.py)
NEEDED = (f"levels/{LEVEL_NAME}/theTerrain.ter", f"levels/{LEVEL_NAME}/stream/index.json",
          f"levels/{LEVEL_NAME}/art/forest/managedItemData.json", f"levels/{LEVEL_NAME}/info.json",
          "lua/ge/extensions/magliaso/stream.lua", "scripts/magliaso_stream/modScript.lua")
if ZONE:                    # a Ticino zone: no streamer of its own (perf_stream), and as many things as its place has
    NEEDED, LIMITS = NEEDED[:1] + NEEDED[2:4], {}


def check(root):
    lv = os.path.join(root, "levels", LEVEL_NAME)
    st, bad = collections.Counter(), []
    seen, ids, used = {}, collections.Counter(), collections.defaultdict(set)

    def shape(ref, where):
        """Size in MB of a shape of the level the first time it is named, 0 afterwards."""
        if ref in seen or f"/{LEVEL_NAME}/" not in ref:
            return 0
        p = os.path.join(root, ref.lstrip("/"))
        seen[ref] = p
        if not os.path.exists(p):
            bad.append(f"missing shape {ref} ({where})")
            return 0
        if p.endswith(".cdae"):
            try:
                d = cdae.read(p)
                for m in d["materials"]:
                    used[m["name"]].add(ref)
                for m in d["meshes"]:
                    if m["type"] != 4 and m["vertsPerFrame"] > 65535:
                        bad.append(f"mesh over 65535 vertices in {ref}")
                if not np.isfinite([d["radius"], *np.ravel(d["bounds"])]).all():
                    bad.append(f"bounds of {ref}")
                if "_col.cdae" in ref:
                    st["collision_triangles"] += sum(m["indices"][0] // 3
                                                    for m in d["meshes"] if m["type"] == 0)
            except Exception as e:                                      # any fault of a file is a finding
                bad.append(f"unreadable {ref}: {e!r}")
        elif p.lower().endswith(".dae") and not where.startswith("art"):   # a scene shape: compile_shapes leaves only
            try:                                                           # the ones without triangles
                with open(p, "rb") as h:
                    b = h.read()
                xml.dom.minidom.parseString(b)
                if b"<triangles" in b:
                    bad.append(f"not compiled {ref}")
            except Exception as e:
                bad.append(f"unreadable {ref}: {e!r}")
        return os.path.getsize(p) / 1e6

    for f in glob.glob(f"{lv}/main/**/items.level.json", recursive=True):
        with open(f, encoding="utf-8") as h:
            for line in h:
                if not line.strip():
                    continue
                o = json.loads(line)
                ids[o.get("persistentId")] += 1
                if o.get("class") == "TSStatic":
                    st["statics"] += 1
                    st["roads"] += "/roads/road_m3" in o["shapeName"] and "_col" not in o["shapeName"]
                    st["always_loaded_mb"] += shape(o["shapeName"], os.path.relpath(f, lv))
    for f in glob.glob(f"{lv}/stream/t_*.json"):
        with open(f, encoding="utf-8") as h:
            for e in json.load(h):
                st["streamed"] += 1
                for s in e["s"] if isinstance(e["s"], list) else [e["s"]]:
                    st["streamed_mb"] += shape(s, os.path.relpath(f, lv))
    races = f"{lv}/stream/races.json"
    if os.path.exists(races):
        with open(races, encoding="utf-8") as h:
            ways = json.load(h)["races"]
        st["races"] = len(ways)
        have = {"/".join(f.replace(os.sep, "/").split("/")[-4:-1])
                for f in glob.glob(f"{root}/gameplay/missions/{LEVEL_NAME}/*/*/race.race.json")}
        bad += [f"mission {m} is not both in gameplay/missions and in stream/races.json" for m in sorted(have ^ set(ways))]
    for p in NEEDED:
        f = os.path.join(root, p)
        if not os.path.exists(f) or not os.path.getsize(f):
            bad.append(f"missing {p}")

    index = f"{lv}/stream/index.json"
    if os.path.exists(index):
        with open(index, encoding="utf-8") as h:
            idx = json.load(h)
        tiles = len(glob.glob(f"{lv}/stream/t_*.json"))
        for k, have in (("objects", st["streamed"]), ("tiles", tiles)):
            want = idx.get(k)
            want = len(want) if isinstance(want, (list, dict)) else want
            if want != have:
                bad.append(f"stream/index.json says {want} {k}, the files hold {have}")
    managed = f"{lv}/art/forest/managedItemData.json"
    if os.path.exists(managed):
        with open(managed, encoding="utf-8") as h:
            for k, m in json.load(h).items():
                shape(m.get("shapeFile", ""), "art/forest/managedItemData.json")

    mats, pictures = set(), {}
    for f in glob.glob(f"{lv}/**/*materials.json", recursive=True):
        with open(f, encoding="utf-8") as h:
            for k, m in json.load(h).items():
                if not isinstance(m, dict):
                    continue
                ids[m.get("persistentId")] += 1
                mats |= {k, m.get("name"), m.get("mapTo")}
                for ref in re.findall(rf'"(/?levels/{LEVEL_NAME}/[^"]+\.(?:png|jpg|dds))"', json.dumps(m)):
                    f2 = os.path.join(root, ref.lstrip("/"))
                    if f2 in pictures:
                        continue
                    pictures[f2] = k
                    if not os.path.exists(f2):
                        bad.append(f"missing picture {ref} ({k})")
                    elif not f2.endswith(".dds"):
                        try:
                            with Image.open(f2) as im:
                                im.verify()
                        except Exception as e:
                            bad.append(f"broken picture {ref} ({k}): {e!r}")
    for m in sorted(used.keys() - mats):
        bad.append(f"material {m!r} is not defined ({len(used[m])} shapes, e.g. {min(used[m])})")
    bad += [f"persistentId {k} stands {n} times" for k, n in ids.items() if k and n > 1]
    for f in glob.glob(f"{lv}/forest/*.forest4.json"):
        with open(f, encoding="utf-8") as h:
            st["forest_items"] += sum(1 for _ in h)
    with open(f"{lv}/info.json", encoding="utf-8") as h:
        st["spawn_pictures"] = sum(os.path.exists(os.path.join(lv, s.get("preview") or "-"))
                                   for s in json.load(h)["spawnPoints"])
    skin = any("/terrain_skin/" in ref for ref in seen)
    for k, (lo, hi) in {**LIMITS, **(WITH_SKIN if skin else {})}.items():
        if not lo <= st[k] <= hi:
            bad.append(f"{k}: {st[k]:.0f}, expected {lo:.0f} to {hi:.0f}")
    return {k: round(float(v), 1) for k, v in st.items()}, bad


if __name__ == "__main__":
    counts, faults = check(sys.argv[1])
    import fault_count                  # faults repaired by rule: numbers for the report, they stop nothing
    swapped = os.path.join(os.path.dirname(sys.argv[2]), "swap_faults.json") if len(sys.argv) > 2 else ""
    if os.path.exists(swapped):         # swap_buildings.py has just counted them
        with open(swapped, encoding="utf-8") as f:
            wrong = json.load(f)["after"]
    else:
        wrong = fault_count.count(sys.argv[1])
    counts.update({"fault " + k: v for k, v in wrong.items()})
    print("level_check:", json.dumps(counts))
    print("\n".join(faults[:200]) or "level_check: no fault")
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as out:
            json.dump({"counts": counts, "faults": faults}, out, indent=1)
    sys.exit(bool(faults))
