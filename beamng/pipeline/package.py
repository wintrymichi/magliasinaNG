"""Zip the built level as a BeamNG mod: <ROOT>/dist/<name>.zip with levels/magliaso_pura/... and the level's
missions (v3.0.40, races.py): gameplay/missions/magliaso_pura/... beside the level folder, and (v3.2, radars.py) the
mod's Lua: lua/ge/extensions/magliaso/*.lua and scripts/magliaso_*/modScript.lua.

Development files of the validation tour are left out. The archive goes into the user's
mods folder (or is installed from the zip).
"""
import hashlib, os, re, shutil, sys, zipfile
from config import LEVEL_DIR, LEVEL_NAME, ROOT, ZONE

# a file of a GitHub release stays under 2 GiB: a dense Ticino zone (Lugano) goes over it. A zone's compiled shapes are
# packed last and go on in <name>_part2.zip from here on; all the rest is in the first zip, which region_base.py reads.
PART = 2_000_000_000
SKIP = {"validation_views.json", "validation_route.json"}


UUID = re.compile(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def digest(path):
    """(entries, sha256 of the sorted lines "name size crc"): for a .json entry the size and CRC-32 of its
    text with every uuid (the persistentIds and the keys made of them, random at every build) replaced. Two
    builds of the same commit on the same system give the same digest (PYTHONHASHSEED=0, MAGLIASO_OSM_PINNED=1):
    the zip of the build test and the one of the release can be compared."""
    rows = []
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.filename.endswith(".json"):
                b = UUID.sub(b"<id>", z.read(i))
                rows.append((i.filename, len(b), zipfile.crc32(b)))
            else:
                rows.append((i.filename, i.file_size, i.CRC))
    h = hashlib.sha256()
    for name, size, crc in sorted(rows):
        h.update(f"{name}\t{size}\t{crc:08x}\n".encode("utf-8"))
    return len(rows), h.hexdigest()


def add(z, src, arc, ctype, when):
    """src into z as arc, dated `when` (the packaging time), not the file's own time: the game keeps compiled shapes
    (.cdae) and uses one as long as it is newer than its .dae, so a .dae changed by a later build or patch but dated
    by an earlier step lost to a cache made from the version before (v3.1 test: the island poles of the previous
    nightly, beacon and reflector included, 30 missing materials each)."""
    zi = zipfile.ZipInfo.from_file(src, arc)
    zi.date_time = when
    zi.compress_type = ctype
    with open(src, "rb") as f, z.open(zi, "w", force_zip64=True) as w:
        shutil.copyfileobj(f, w, 1 << 22)


def pack_parts(z, out, later, when):
    """The files `later` [(path, name in the zip)] into the open zip z until PART bytes, the others into
    <out>_part2.zip, _part3.zip...; returns those extra zips."""
    outs, cur = [], z
    for src, arc in later:
        if cur.start_dir > PART:
            if cur is not z:
                cur.close()
            outs.append(f"{out[:-4]}_part{len(outs) + 2}.zip")
            cur = zipfile.ZipFile(outs[-1], "w", zipfile.ZIP_DEFLATED, compresslevel=9)
        add(cur, src, arc, zipfile.ZIP_DEFLATED, when)
    if cur is not z:
        cur.close()
    return outs


def main(name):
    import time
    when = time.localtime()[:6]
    out_dir = os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, name + ".zip")
    n = size = 0
    later = []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, _, files in os.walk(LEVEL_DIR):
            for f in files:
                if f in SKIP:
                    continue
                src = os.path.join(root, f)
                arc = os.path.join("levels", LEVEL_NAME, os.path.relpath(src, LEVEL_DIR)).replace("\\", "/")
                n += 1; size += os.path.getsize(src)
                if ZONE and f.endswith(".cdae"):
                    later.append((src, arc))
                    continue
                # already compressed formats are stored
                ctype = zipfile.ZIP_STORED if f.lower().endswith((".jpg", ".png", ".dds")) else zipfile.ZIP_DEFLATED
                add(z, src, arc, ctype, when)
        base = os.path.dirname(os.path.dirname(LEVEL_DIR))
        # v3.2: the mod's own Lua beside levels/ (radars.py: lua/ge/extensions/magliaso, scripts/magliaso_radar)
        for top in ("lua", "scripts"):
            for root, _, files in os.walk(os.path.join(base, top)):
                for f in sorted(files):
                    src = os.path.join(root, f)
                    rel = os.path.relpath(src, base).replace("\\", "/")
                    if not (rel.startswith("lua/ge/extensions/magliaso/") or rel.startswith("scripts/magliaso_")):
                        continue                         # only the mod's own files, never a test script left there
                    add(z, src, rel, zipfile.ZIP_DEFLATED, when)
                    n += 1; size += os.path.getsize(src)
        missions = os.path.join(base, "gameplay", "missions", LEVEL_NAME)
        for root, _, files in os.walk(missions):
            for f in sorted(files):
                src = os.path.join(root, f)
                arc = os.path.join("gameplay", "missions", LEVEL_NAME, os.path.relpath(src, missions)).replace("\\", "/")
                ctype = zipfile.ZIP_STORED if f.lower().endswith((".jpg", ".png")) else zipfile.ZIP_DEFLATED
                add(z, src, arc, ctype, when)
                n += 1; size += os.path.getsize(src)
        outs = pack_parts(z, out, sorted(later), when)
    for extra in outs:
        print(extra, "%.0f MB" % (os.path.getsize(extra) / 2**20))
    print(out, n, "files, %.0f MB level -> %.0f MB zip" % (size / 2**20, os.path.getsize(out) / 2**20))
    print("%s: %d entries, digest %s" % ((os.path.basename(out),) + digest(out)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else LEVEL_NAME)
