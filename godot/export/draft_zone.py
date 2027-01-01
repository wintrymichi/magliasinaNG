"""A finished zone that is not in the slices of ticino_all yet (a zone zip of a draft), as sources for export_zone.py:

    python draft_zone.py ti_m1_0 <folder> --tag ticino-zones-v40 [--workers 4]

<folder>/zone   its slice, made with MagliasinaNG's own region_slice.py
<folder>/over   its materials and pictures at the paths of the level: they go before the base in the list of sources, which has those
                of the last ticino_all (region_base.py merges them there). With --base also the forest types, their item data and
                shapes that the base does not have yet

    python draft_zone.py ti_1_1 <folder> --border-of "ti_1_0=ticino-zones-v41 ti_0_0=ticino-zones-v40" --base <base>

<folder>/ground the ground of those of the named zones that touch ti_1_1. A tile shares its last row with the next one's first: a neighbour
                exported with the old ground leaves a step there (up to 2 m at the south of ti_0_m1, 2026-12-31)

What the base alone holds stays that of the last ticino_all: the far view, the water, the spawn points."""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "..", "..")
sys.path[:0] = [HERE, os.path.join(REPO, "beamng", "ticino")]
import fetch_zone  # noqa: E402
import zipremote  # noqa: E402

PICTURES = (".png", ".jpg", ".dds")
BASE_OWN = ("art/terrains/", "far/", "main/")            # region_base.py makes these for the whole canton


def zips(names, zone):
    """The zone's zips on a release of zones: <zone>.zip, <zone>_part2.zip..."""
    return sorted(n for n in names if re.fullmatch(re.escape(zone) + r"(_part\d+)?\.zip", n))


def overlay(level, zone, out):
    """The materials and pictures of the zone's level folder under out/levels/ticino. Gives back (material files, pictures)."""
    n = [0, 0]
    for d, _, files in os.walk(level):
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, level).replace(os.sep, "/")
            mat = f.endswith("materials.json")
            if rel.startswith(BASE_OWN) or not (mat or f.lower().endswith(PICTURES)):
                continue
            q = os.path.join(out, fetch_zone.LEVEL, rel)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            if mat:
                with open(p, encoding="utf-8") as a, open(q, "w", encoding="utf-8") as b:
                    b.write(a.read().replace(f"levels/{zone}/", fetch_zone.LEVEL))
            else:
                shutil.copyfile(p, q)
            n[not mat] += 1
    return tuple(n)


def newer(base, level, zone, out):
    """The forest types the plan got after the last ticino_all (the squares' things of piazze.py): region_slice.py numbers the trees by the plan, the
    base still has the shorter list. Writes the base's stream.json and item data with them, and the shapes of the new items, under out."""
    lv = fetch_zone.LEVEL
    with open(os.path.join(REPO, "beamng", "ticino", "zones", "ticino_plan.json"), encoding="utf-8") as f:
        types = json.load(f)["forestTypes"]
    with open(os.path.join(base, lv, "stream.json"), encoding="utf-8") as f:
        st = json.load(f)
    old = st["forestTypes"]
    if types[:len(old)] != old:
        raise SystemExit("the forest types of the base are not the first ones of the plan: the base needs a ticino_all")
    items = "art/forest/managedItemData.json"
    with open(os.path.join(base, lv, items), encoding="utf-8") as f:
        data = json.load(f)
    with open(os.path.join(level, items), encoding="utf-8") as f:
        mine = json.loads(f.read().replace(f"/levels/{zone}/", "/" + lv))
    new = {t: mine[t] for t in types[len(old):] if t in mine}
    for t, d in new.items():
        sh = d.get("shapeFile", "")
        if sh.startswith("/" + lv):
            q = os.path.join(out, sh.lstrip("/"))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copyfile(os.path.join(level, sh[len(lv) + 1:]), q)
    st["forestTypes"] = types
    for name, d in (("stream.json", st), (items, {**data, **new})):
        q = os.path.join(out, lv, name)
        os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, "w", encoding="utf-8") as f:
            json.dump(d, f)
    return len(types) - len(old), len(new)


def touching(stream, zone, others):
    """Which of the zones share a border block with the zone."""
    return [z for z in others if z != zone and z in fetch_zone.border_blocks(stream, zone)[0]]


def make_slice(zone, folder, tag, workers):
    """Downloads the zone's zips and cuts them: <folder>/src the level, <folder>/zone the slice."""
    have = zipremote.assets(tag)
    names = zips(have, zone)
    if f"{zone}.zip" not in names:
        raise SystemExit(f"{tag} has no zip of {zone}")
    src = os.path.join(folder, "src")
    os.makedirs(src, exist_ok=True)
    for n in names:
        p = os.path.join(folder, n)
        fetch_zone.download(have[n], p)
        fetch_zone.unpack(p, src, lambda m: m.startswith(f"levels/{zone}/"))
        print(n, have[n], flush=True)
    level = os.path.join(src, "levels", zone)
    with open(os.path.join(level, "finish_steps.json"), encoding="utf-8") as f:
        done = f.read()
    missing = [s for s in ("house_looks", "low_tubes", "clean_ground") if f'"{s}"' not in done]
    if missing:
        raise SystemExit(f"{zone} of {tag} lacks the steps {missing}")
    # the same two commands as in ticino_all.yml
    env = dict(os.environ, MAGLIASO_ROOT=os.path.abspath(folder))
    subprocess.run([sys.executable, os.path.join(REPO, "beamng", "pipeline", "tunnel_passages.py"), src, "--level", zone], check=True, env=env)
    subprocess.run([sys.executable, "region_slice.py", "--zone", zone, "--src", os.path.abspath(src),
                    "--out", os.path.abspath(os.path.join(folder, "zone")), "--workers", workers],
                   check=True, cwd=os.path.join(REPO, "beamng", "ticino"), env=env)
    return level


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zone")
    ap.add_argument("folder")
    ap.add_argument("--tag")
    ap.add_argument("--border-of", help="zone=release of finished zones whose ground the border takes")
    ap.add_argument("--base", help="the unpacked base: needed for --border-of, and for the forest types it does not have yet")
    ap.add_argument("--workers", default="4")
    a = ap.parse_args()
    if a.border_of:
        tags = dict(x.split("=") for x in a.border_of.split())
        with open(os.path.join(a.base, fetch_zone.LEVEL, "stream.json"), encoding="utf-8") as f:
            near = touching(json.load(f), a.zone, tags)
        ground = os.path.join(a.folder, "ground", fetch_zone.LEVEL, "blocks", "terrain")
        os.makedirs(ground, exist_ok=True)
        for z in near:
            d = os.path.join(a.folder, "of_" + z)
            make_slice(z, d, tags[z], a.workers)
            for p in glob.glob(os.path.join(d, "zone", fetch_zone.LEVEL, "blocks", "terrain", "*.bin")):
                shutil.copy(p, ground)
            shutil.rmtree(d)
        print("ground of the border from", *(near or ["no draft"]))
        return
    level = make_slice(a.zone, a.folder, a.tag, a.workers)
    print("materials and pictures: %d, %d" % overlay(level, a.zone, os.path.join(a.folder, "over")))
    if a.base:
        print("forest types the base does not have yet: %d, %d of them in the zone" % newer(a.base, level, a.zone, os.path.join(a.folder, "over")))
    shutil.rmtree(os.path.join(a.folder, "src"))


if __name__ == "__main__":
    main()
