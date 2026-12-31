"""A finished zone that is not in the slices of ticino_all yet (a zone zip of a draft), as sources for export_zone.py:

    python draft_zone.py ti_m1_0 <folder> --tag ticino-zones-v40 [--workers 4]

<folder>/zone   its slice, made with MagliasinaNG's own region_slice.py
<folder>/over   its materials and pictures at the paths of the level: they go before the base in the list of sources, which has those
                of the last ticino_all (region_base.py merges them there)
What the base alone holds stays that of the last ticino_all: the far view, the water, the spawn points."""
import argparse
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zone")
    ap.add_argument("folder")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--workers", default="4")
    a = ap.parse_args()
    have = zipremote.assets(a.tag)
    names = zips(have, a.zone)
    if f"{a.zone}.zip" not in names:
        raise SystemExit(f"{a.tag} has no zip of {a.zone}")
    src = os.path.join(a.folder, "src")
    os.makedirs(src, exist_ok=True)
    for n in names:
        p = os.path.join(a.folder, n)
        fetch_zone.download(have[n], p)
        fetch_zone.unpack(p, src, lambda m: m.startswith(f"levels/{a.zone}/"))
        print(n, have[n], flush=True)
    level = os.path.join(src, "levels", a.zone)
    with open(os.path.join(level, "finish_steps.json"), encoding="utf-8") as f:
        done = f.read()
    missing = [s for s in ("house_looks", "low_tubes", "clean_ground") if f'"{s}"' not in done]
    if missing:
        raise SystemExit(f"{a.zone} of {a.tag} lacks the steps {missing}")
    # the same two commands as in ticino_all.yml
    env = dict(os.environ, MAGLIASO_ROOT=os.path.abspath(a.folder))
    subprocess.run([sys.executable, os.path.join(REPO, "beamng", "pipeline", "tunnel_passages.py"), src, "--level", a.zone], check=True, env=env)
    subprocess.run([sys.executable, "region_slice.py", "--zone", a.zone, "--src", os.path.abspath(src),
                    "--out", os.path.abspath(os.path.join(a.folder, "zone")), "--workers", a.workers],
                   check=True, cwd=os.path.join(REPO, "beamng", "ticino"), env=env)
    print("materials and pictures: %d, %d" % overlay(level, a.zone, os.path.join(a.folder, "over")))
    shutil.rmtree(src)


if __name__ == "__main__":
    main()
