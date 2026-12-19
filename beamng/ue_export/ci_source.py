"""Pick the map zip ue_sync.yml exports: the newest magliaso_pura zip of a stable release or of the nightly.

    python ci_source.py <releases.json> <previous sync_manifest.json> <commit> <force> <source.json out>

Prints GitHub step outputs (tag=, zips=, skip=) and writes source.json (tag, zips with their updated_at, exporter
commit). skip=true when the previous export came from the same zips and the same exporter (beamng/ue_export unchanged
since its commit is not checked here: a new commit only counts when force is set or the zips changed).
"""
import json
import os
import re
import sys

MAP = re.compile(r"^magliaso_pura_(.+?)(_skin)?\.zip$")


def candidates(releases):
    """[(updated_at, tag, [zip names])] of every published release with a map zip (and its skin zip, if any)."""
    out = []
    for r in releases:
        if r.get("draft"):
            continue
        maps = {}
        for a in r.get("assets", []):
            m = MAP.match(a["name"])
            if m:
                maps.setdefault(m.group(1), {})["skin" if m.group(2) else "map"] = a
        for ver, parts in maps.items():
            if "map" not in parts:
                continue
            zips = [parts["map"]] + ([parts["skin"]] if "skin" in parts else [])
            out.append((parts["map"]["updated_at"], r["tag_name"], [a["name"] for a in zips],
                        {a["name"]: a["updated_at"] for a in zips}, ver))
    # only real map builds: no test zips (opt_A, opt_B...) of a pre-release that is not the nightly
    return [c for c in out if c[1] == "nightly" or not any(x in c[4] for x in ("opt_", "test"))]


def main(argv):
    rel_path, prev_path, commit, force, out_path = argv[1:6]
    with open(rel_path, encoding="utf-8") as f:
        releases = json.load(f)
    c = sorted(candidates(releases))
    if not c:
        raise SystemExit("no release with a magliaso_pura zip")
    updated, tag, zips, stamps, ver = c[-1]
    source = {"tag": tag, "version": ver, "zips": stamps, "exporter_commit": commit}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(source, f, indent=1)
    prev = {}
    if os.path.isfile(prev_path) and os.path.getsize(prev_path):
        with open(prev_path, encoding="utf-8") as f:
            prev = json.load(f).get("source", {})
    same = prev.get("tag") == tag and prev.get("zips") == stamps
    skip = same and force.lower() != "true"
    print(f"tag={tag}")
    print(f"zips={' '.join(zips)}")
    print(f"skip={'true' if skip else 'false'}")


if __name__ == "__main__":
    main(sys.argv)
