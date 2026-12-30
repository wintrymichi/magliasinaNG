"""Downloads what export_zone needs of one zone of a Ticino release and unpacks it.

    python fetch_zone.py ti_0_0 <folder> [--tag ticino-nightly] [--parts 1,2,3,4]     the zone, and its neighbours' border terrain
    python fetch_zone.py base <folder> [--parts 1,2,3,4] [--far-of ti_0_0]            the base: 1 the scene, 2-4 the far view; of
                                                          that only the tiles the zone's package holds (far: the coarse ones)

The package carries the ground of the ring of tiles round the zone, so the 20 blocks round it come along, read out of the neighbours'
zips without downloading those. stream.json (base part 1) must be in <base> for that: --base <folder>."""
import argparse
import concurrent.futures
import json
import os
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "beamng", "ticino")]
import export_zone  # noqa: E402
import zipremote  # noqa: E402

LEVEL = "levels/ticino/"
PIECE = 1 << 26


def download(asset, path):
    """A whole release asset, in pieces that are asked again when they break."""
    f = zipremote.RangeFile(asset)
    with open(path, "wb") as out:
        for a in range(0, f.size, PIECE):
            want = min(a + PIECE, f.size) - a
            for left in range(5, -1, -1):
                try:
                    req = urllib.request.Request(f.url, headers={"Range": f"bytes={a}-{a + want - 1}"})
                    data = urllib.request.urlopen(req, timeout=180).read()
                    if len(data) == want:
                        break
                except OSError as e:
                    print("asked again:", e, file=sys.stderr, flush=True)
                if not left:
                    raise SystemExit(f"{path}: the download keeps breaking")
                f._resolve()
            out.write(data)


def far_filter(folder, zone):
    """Which members of the base a package needs: all but the far tiles of others."""
    with open(os.path.join(folder, LEVEL, "stream.json"), encoding="utf-8") as f:
        stream = json.load(f)
    keep = {v.lstrip("/") for v in export_zone.far_shapes(stream, [] if zone == "far" else export_zone.zone_tiles(stream, zone)).values()}
    return lambda n: n in keep or not (n.endswith(".cdae") and n.startswith(tuple(LEVEL + d for d in ("farlod/", "fartrees/", "farbld/"))))


def unpack(path, folder, want=None):
    with zipfile.ZipFile(path) as z:
        z.extractall(folder, [n for n in z.namelist() if want(n)] if want else None)            # zipfile keeps every member under folder
    os.remove(path)


def border_blocks(stream, zone):
    """{zone: [(bx, by)]}: the blocks of the neighbours all round the zone; and the set of the blocks that are in no zone's core.
    Those lie beyond the end of the map, and the zip of any one zone that touches them may hold them: all of these are asked."""
    o, m = stream["origin"], stream["block"] * stream["square"]
    core = {z: [int(round((v - o[k % 2]) / m)) for k, v in enumerate(c)] for z, c in stream["zoneCores"].items()}
    x0, y0, x1, y1 = core[zone]
    loose = set()
    want, out = [(x, y) for x in range(x0 - 1, x1 + 1) for y in range(y0 - 1, y1 + 1) if not (x0 <= x < x1 and y0 <= y < y1)], {}
    for b in want:
        z = next((z for z, c in core.items() if c[0] <= b[0] < c[2] and c[1] <= b[1] < c[3]), None)
        if not z:
            loose.add(b)
        for n in [z] if z else [n for n, c in core.items() if n != zone and c[0] - 1 <= b[0] <= c[2] and c[1] - 1 <= b[1] <= c[3]]:
            out.setdefault(n, []).append(b)
    return out, loose


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zone")
    ap.add_argument("folder")
    ap.add_argument("--tag", default="ticino-nightly")
    ap.add_argument("--parts", default="", help="only these parts of the zip")
    ap.add_argument("--border-only", action="store_true", help="the zone itself is there already")
    ap.add_argument("--far-of", help="of the far view only what the package of this zone holds")
    ap.add_argument("--base", help="the unpacked base, for the border")
    a = ap.parse_args()
    have = zipremote.assets(a.tag)
    stem = "ticino_%s_" % a.zone
    names = sorted(n for n in have if n.startswith(stem) and n.endswith(".zip") and n[len(stem):-4].isdigit() and (not a.parts or n[len(stem):-4] in a.parts.split(",")))
    if not names:
        raise SystemExit(f"{a.tag} has no zip of {a.zone}")
    os.makedirs(a.folder, exist_ok=True)

    def one(n):
        p = os.path.join(a.folder, n)
        download(have[n], p)
        return p
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for p in pool.map(one, [] if a.border_only else names):         # in order: stream.json is in the first part of the base
            unpack(p, a.folder, far_filter(a.folder, a.far_of) if a.far_of and p.endswith(".zip") and not p.endswith("_1.zip") else None)
    if a.base and a.zone != "base":
        with open(os.path.join(a.base, LEVEL, "stream.json"), encoding="utf-8") as f:
            border, loose = border_blocks(json.load(f), a.zone)

        def edge(item):
            z, blocks = item
            left = {LEVEL + "blocks/terrain/t_%d_%d.bin" % b for b in blocks}
            for n in sorted(n for n in have if n.startswith("ticino_%s_" % z) and n.endswith(".zip")):
                zf = zipremote.open_zip(have[n])
                got = sorted(left & set(zf.namelist()))
                zipremote.extract(zf, got, a.folder)
                left -= set(got)
            sure = set(blocks) - loose
            return z, len(sure), sorted(left & {LEVEL + "blocks/terrain/t_%d_%d.bin" % b for b in sure})
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for z, n, left in pool.map(edge, border.items()):
                print(f"border: {n - len(left)} of {n} blocks of {z}", *left)
    print(a.zone, *names)


if __name__ == "__main__":
    main()
