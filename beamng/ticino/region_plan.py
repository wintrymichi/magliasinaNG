"""The fixed plan of the Ticino streaming level (zones/ticino_plan.json): what every zone slice (region_slice.py) and
the base (region_base.py) must agree on without seeing each other.

    z0, maxHeight     one height scale for every terrain block (uint16 over [z0, z0 + maxHeight])
    layers            the terrain materials by internalName, in the order of the blocks' layer bytes
    forestTypes       the forest item types, in the order of the forest tiles' type numbers
    groundTypes       the collision cells' ground types, in the order of their type bytes
    zones             the zones of the level (their zip on the draft release ticino-zones; the zones that failed to
                      build, Italy without roads, are not there)

The lists only grow (--add): a new zone's new layer goes to the end, so the slices already built stay valid. Changing
z0 / maxHeight or the order of a list means building every slice again.

    python region_plan.py [--add] [--cache <folder>]       (reads the zone zips by HTTP range, about a minute)
    python region_plan.py --level <level folder> ...       only grows the lists by what these built levels have (a zone,
                                                           or the Malcantone: the pipeline that builds both), no download
"""
import argparse
import glob
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blocks  # noqa: E402
import zipremote  # noqa: E402

PLAN = os.path.join(HERE, "zones", "ticino_plan.json")
SWAP = "ticino-zones-swap"       # the draft of swap_buildings.yml: finished zones with some buildings changed


# there while a version is under test that was made without the swapped zones: a slice or a base made again for it must not take
# them (its other slices do not have those buildings). Take the file away before the version that has them.
SWAP_OFF = os.path.join(HERE, "swap_off.txt")


def zones_tags():
    """The draft releases with the zone zips (zones_release.txt, the file the workflows read too): the first is the one
    the builds write to; a zone that is not there yet is taken from the next ones."""
    path = os.path.join(HERE, "zones_release.txt")
    tags = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            tags = [line.split()[0] for line in fh if line.strip() and not line.lstrip().startswith("#")]
    return tags or ["ticino-zones"]


def zone_assets(tags):
    """{zip name: asset id}: every zone with all its parts from the first release that has it, or from the SWAP draft when the
    zip there is newer than that (asset ids grow with time): a zone built whole again leaves an older swap behind."""
    out, have = {}, set()
    for tag in tags:
        ids = {n: i for n, i in zipremote.assets(tag).items() if re.fullmatch(r"ti_[m0-9]+_[m0-9]+(_part\d+)?\.zip", n)}
        new = {re.sub(r"(_part\d+)?\.zip$", "", n) for n in ids} - have
        out.update({n: i for n, i in ids.items() if re.sub(r"(_part\d+)?\.zip$", "", n) in new})
        have |= new
    if os.path.exists(SWAP_OFF):
        return out
    ids = {n: i for n, i in zipremote.assets(SWAP).items() if re.fullmatch(r"ti_[m0-9]+_[m0-9]+(_part\d+)?\.zip", n)}
    for zone in zone_names(ids):
        if ids[zone + ".zip"] > out.get(zone + ".zip", 0):
            own = re.compile(rf"{zone}(_part\d+)?\.zip")
            out = {n: i for n, i in out.items() if not own.fullmatch(n)}
            out.update({n: i for n, i in ids.items() if own.fullmatch(n)})
    return out


TAG = zones_tags()[0]
# Lake Maggiore lies at 193 m and Lake Lugano at 271: a lake bed under 150 m is clipped there (out of sight under the
# water). Two zones carve far lower (ti_1_2 -116 m, ti_m3_9 -704 m: not real ground). The zones' terrains reach the
# peaks round the canton (3,633 m): 150 + 3,500 m. One step is 5.3 cm (the Malcantone level alone had 1 cm).
Z0, MAXH = 150.0, 3500.0
SMALL = ("theTerrain.terrain.json", "art/forest/managedItemData.json")


def zone_names(names):
    return sorted(n[:-4] for n in names if re.fullmatch(r"ti_[m0-9]+_[m0-9]+\.zip", n))


def fetch(zone, asset_id, cache):
    """The zone's scene, terrain json, forest item data and material files under cache/<zone>/levels/<zone>/."""
    out = os.path.join(cache, zone)
    if os.path.exists(os.path.join(out, "done")):
        return zone
    zf = zipremote.open_zip(asset_id)
    pre = f"levels/{zone}/"
    want = [i.filename for i in zf.infolist() if not i.filename.endswith("/") and (
        i.filename.startswith(pre + "main/") or i.filename.endswith("materials.json")
        or i.filename[len(pre):] in SMALL)]
    zipremote.extract(zf, want, out)
    open(os.path.join(out, "done"), "w").write("1")
    return zone


def scan(zone, cache, ld=None):
    ld = ld or os.path.join(cache, zone, "levels", zone)
    sc = blocks.scene_files(ld)
    tb = next(o for objs in sc.values() for o in objs if o.get("class") == "TerrainBlock")
    z0 = float(tb["position"][2])
    lay = json.load(open(os.path.join(ld, "theTerrain.terrain.json")))["materials"]
    p = os.path.join(ld, "art", "forest", "managedItemData.json")
    ft = sorted(json.load(open(p))) if os.path.exists(p) else []
    gt = set()
    for p in glob.glob(os.path.join(ld, "**", "*materials.json"), recursive=True):
        for m in json.load(open(p, encoding="utf-8")).values():
            if isinstance(m, dict) and m.get("groundType"):
                gt.add(str(m["groundType"]).upper())
    return {"z0": z0, "top": z0 + float(tb["maxHeight"]), "layers": lay, "forest": ft, "ground": sorted(gt)}


def grow(lst, new):
    for v in new:
        if v not in lst:
            lst.append(v)


def grow_from(plan, levels):
    """The plan's lists grown by the layers, forest types and ground types of built levels. Not the pair shapes of
    perf_forest (edge_tuft_pair_..., made out of one level's own plants: no zone has them, zone_steps.ZONE_SKIP)."""
    for ld in levels:
        r = scan(None, None, ld)
        grow(plan["layers"], r["layers"])
        grow(plan["forestTypes"], [t for t in r["forest"] if "_pair_" not in t])
        grow(plan["groundTypes"], r["ground"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--add", action="store_true", help="keep the plan's lists and append what is new")
    ap.add_argument("--cache", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "ticino_plan_cache"))
    ap.add_argument("--level", nargs="+", help="level folders whose layers and types join the plan's lists")
    ap.add_argument("--assets", metavar="ZONE", help="print the asset ids of the zone's zips, the first one first")
    a = ap.parse_args()
    if a.assets:
        own = {n: i for n, i in zone_assets(zones_tags()).items() if re.fullmatch(rf"{a.assets}(_part\d+)?\.zip", n)}
        print(*(own[n] for n in sorted(own)))
        return
    if a.level:
        plan = json.load(open(PLAN))
        n = [len(plan[k]) for k in ("layers", "forestTypes", "groundTypes")]
        grow_from(plan, a.level)
        with open(PLAN, "w") as f:
            json.dump(plan, f, indent=1)
        print("layers, forest types, ground types:", n, "->", [len(plan[k]) for k in ("layers", "forestTypes", "groundTypes")])
        return
    ids = zone_assets(zones_tags())
    zones = zone_names(ids)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda z: fetch(z, ids[z + ".zip"], a.cache), zones))
    old = json.load(open(PLAN)) if a.add and os.path.exists(PLAN) else {}
    plan = {"z0": old.get("z0", Z0), "maxHeight": old.get("maxHeight", MAXH), "layers": list(old.get("layers", [])),
            "forestTypes": list(old.get("forestTypes", [])), "groundTypes": list(old.get("groundTypes", ["default"])),
            "zones": list(old.get("zones", []))}
    heights = {}
    for z in zones:
        r = scan(z, a.cache)
        heights[z] = [r["z0"], r["top"]]
        grow(plan["layers"], r["layers"])
        grow(plan["forestTypes"], r["forest"])
        grow(plan["groundTypes"], r["ground"])
        grow(plan["zones"], [z])
    assert len(plan["layers"]) < 255 and len(plan["groundTypes"]) < 256
    top = plan["z0"] + plan["maxHeight"]
    over = {z: h for z, h in heights.items() if h[1] > top}
    assert not over, f"zones higher than the plan's top {top}: {over}"
    plan["zoneHeights"] = {z: heights.get(z) for z in plan["zones"]}
    with open(PLAN, "w") as f:
        json.dump(plan, f, indent=1)
    print(len(plan["zones"]), "zones,", len(plan["layers"]), "layers,", len(plan["forestTypes"]), "forest types,",
          len(plan["groundTypes"]), "ground types; clipped at", plan["z0"], ":",
          {z: h[0] for z, h in heights.items() if h[0] < plan["z0"]})


if __name__ == "__main__":
    main()
