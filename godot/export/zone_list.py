"""The list of the zone packages on the release (zones.json) and the check of the joints between zones.

    python godot/export/zone_list.py MANIFESTS SIZES OUT

MANIFESTS: a folder with the <zone>.manifest.json files. SIZES: a text file with "<file name> <bytes>" a line, the files of the release.
OUT: zones.json = {"zones": {name: {"tiles": [x0, y0, x1, y1], "bytes": n, "files": {name: bytes}}}, "textures": {name: bytes}, "bytes": all}.
Two zones that touch must agree: the ground each has round itself is the other's own ground, a mesh of the same name is the same file, no
tile and no collision cell is in two of them. Exit 1 when one does not hold."""
import glob
import json
import os
import re
import sys


def ground(man):
    """tile -> hash of its ground file"""
    return {t: v["terrain"] for t, v in man["tiles"].items() if v.get("terrain")}


def check(mans):
    """mans: {zone: manifest}. The problems found, and the number of tiles compared across a joint."""
    bad, joints, tiles, cells, meshes = [], 0, {}, {}, {}
    for z, m in sorted(mans.items()):
        for what, seen, mine in (("tile", tiles, m["tiles"]), ("collision cell", cells, m["col"])):
            for k in mine:
                if k in seen:
                    bad.append(f"{what} {k} is in {seen[k]} and {z}")
                seen[k] = z
        for k, h in m["meshes"].items():
            z0, h0 = meshes.setdefault(k, (z, h))
            if h0 != h:
                bad.append(f"mesh {k} differs between {z0} and {z}")
    own = {t: (z, h) for z, m in mans.items() for t, h in ground(m).items()}
    for z, m in sorted(mans.items()):
        for t, h in m.get("border", {}).items():
            if t in own:
                joints += 1
                if own[t][1] != h:
                    bad.append(f"ground {t}: {z} has another one round itself than {own[t][0]}")
    return bad, joints


def listing(mans, sizes):
    zones = {}
    for z, m in sorted(mans.items()):
        files = {n: b for n, b in sorted(sizes.items()) if re.fullmatch(re.escape(z) + r"(\.part\d+)?\.pck", n)}
        xy = [tuple(map(int, t.split("_"))) for t in m["tiles"]]
        box = [min(x for x, _ in xy), min(y for _, y in xy), max(x for x, _ in xy), max(y for _, y in xy)] if xy else None
        zones[z] = {"tiles": box, "bytes": sum(files.values()), "files": files}
    textures = {n: b for n, b in sorted(sizes.items()) if re.fullmatch(r"textures_\d+\.pck", n)}
    return {"zones": zones, "textures": textures, "bytes": sum(v["bytes"] for v in zones.values()) + sum(textures.values())}


def main(folder, sizes, out):
    mans = {}
    for f in glob.glob(os.path.join(folder, "*.manifest.json")):
        with open(f, encoding="utf-8") as fh:
            mans[os.path.basename(f)[:-len(".manifest.json")]] = json.load(fh)
    with open(sizes, encoding="utf-8") as f:
        size = {n: int(b) for n, b in (r.split() for r in f if r.strip())}
    made = listing(mans, size)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(made, f, indent=1)
    bad, joints = check(mans)
    bad += [f"{z}: no package on the release" for z, v in made["zones"].items() if not v["files"]]
    things = sum(c["source"] + c["trees"] for m in mans.values() for c in m["counts"].values())
    print(f"{len(mans)} packages, {things} things, {made['bytes'] / 1e9:.1f} GB; {joints} tiles compared across the joints, {len(bad)} problems")
    print("\n".join(bad[:50]))
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
