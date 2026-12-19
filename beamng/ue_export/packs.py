"""Hash an export and pack it for the Unreal project's sync, so the PC downloads only what changed.

    python -m ue_export.packs <export folder> <packs folder> [--previous sync_manifest.json] [--source source.json]

Writes <packs folder>/sync_manifest.json and the zip packs it names. Every file of the export gets its sha256 and
the pack that holds it. Files are grouped by kind (meshes/<folder>, terrain, textures, gameplay, core) and a big group
is split into buckets by a hash of the file's path, not by sorted order: a new file only changes the bucket it falls
in, the other packs keep their members and so their names (a pack is named by the hash of its members' names and
contents). A pack whose name is already in --previous is not written again: the release keeps it.

The Unreal project (Grand-Theft-Ticino, tools/ue_sync) compares the manifest with the one of its last sync, downloads
the packs that hold a changed file and reimports only those files.
"""
import argparse
import hashlib
import json
import os
import time
import zipfile
import zlib

FORMAT = 1
PACK_MAX = 300 * 1024 * 1024          # bytes of members per pack, before compression (release assets: < 2 GB)
SKIP = ("sync_manifest.json",)


def sha256(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                return h.hexdigest()
            h.update(b)


def group_of(rel):
    """meshes/roads/x.glb -> meshes_roads; terrain/tiles/0_0/heightmap.png -> terrain; statics.json -> core."""
    parts = rel.split("/")
    if len(parts) == 1:
        return "core"
    if parts[0] == "meshes" and len(parts) > 2:
        return "meshes_" + "".join(c if c.isalnum() else "_" for c in parts[1])
    return "".join(c if c.isalnum() else "_" for c in parts[0])


def scan(export):
    """{rel: {"sha": hex, "size": bytes}} of every file under export (forward slashes)."""
    out = {}
    for d, _, files in os.walk(export):
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, export).replace(os.sep, "/")
            if rel in SKIP:
                continue
            out[rel] = {"sha": sha256(p), "size": os.path.getsize(p)}
    return out


def plan(files):
    """{pack name: [rel, ...]}; also sets files[rel]["pack"]."""
    groups = {}
    for rel, e in files.items():
        groups.setdefault(group_of(rel), []).append(rel)
    packs = {}
    for g, rels in sorted(groups.items()):
        size = sum(files[r]["size"] for r in rels)
        k = max(1, -(-size // PACK_MAX))
        buckets = {}
        for r in rels:
            buckets.setdefault(zlib.crc32(r.encode()) % k, []).append(r)
        for b, members in sorted(buckets.items()):
            members.sort()
            h = hashlib.sha256("\n".join(f"{r} {files[r]['sha']}" for r in members).encode()).hexdigest()[:12]
            name = f"{g}_{b:02d}_{h}.zip"
            packs[name] = members
            for r in members:
                files[r]["pack"] = name
    return packs


def write_pack(export, members, path):
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for r in members:
            z.write(os.path.join(export, r), r)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export")
    ap.add_argument("out")
    ap.add_argument("--previous", help="sync_manifest.json of the last published export (its packs are not rewritten)")
    ap.add_argument("--source", help="json describing where the level came from (release, zips, exporter commit)")
    a = ap.parse_args(argv)
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    files = scan(a.export)
    packs = plan(files)
    prev = {}
    if a.previous and os.path.isfile(a.previous):
        with open(a.previous, encoding="utf-8") as f:
            prev = json.load(f).get("packs", {})
    written, kept = [], []
    pack_info = {}
    for name, members in packs.items():
        p = os.path.join(a.out, name)
        if name in prev:
            kept.append(name)
            pack_info[name] = prev[name]
            continue
        write_pack(a.export, members, p)
        written.append(name)
        pack_info[name] = {"size": os.path.getsize(p), "files": len(members),
                           "bytes": sum(files[r]["size"] for r in members)}
    source = {}
    if a.source:
        with open(a.source, encoding="utf-8") as f:
            source = json.load(f)
    manifest = {"format": FORMAT, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "source": source,
                "files": files, "packs": pack_info, "new_packs": sorted(written)}
    with open(os.path.join(a.out, "sync_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=0, sort_keys=True)
    print(f"packs: {len(packs)} ({len(written)} written, {len(kept)} unchanged), {len(files)} files, "
          f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
