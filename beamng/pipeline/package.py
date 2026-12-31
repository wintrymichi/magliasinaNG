"""Zip the built level as a BeamNG mod: <ROOT>/dist/<name>.zip with levels/magliaso_pura/... and the level's
missions (v3.0.40, races.py): gameplay/missions/magliaso_pura/... beside the level folder, and (v3.2, radars.py) the
mod's Lua: lua/ge/extensions/magliaso/*.lua, lua/vehicle/extensions/magliaso/*.lua and scripts/magliaso_*/modScript.lua.

Development files of the validation tour are left out. The archive goes into the user's
mods folder (or is installed from the zip).
"""
import hashlib, os, re, shutil, sys, zipfile, zlib
import pasta_bus
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from config import LEVEL_DIR, LEVEL_NAME, ROOT, ZONE

# a file of a GitHub release stays under 2 GiB: a dense Ticino zone (Lugano) goes over it. A zone's compiled shapes are
# packed last and go on in <name>_part2.zip from here on; all the rest is in the first zip, which region_base.py reads.
PART = 2_000_000_000
LEVEL = 6                      # of the deflate: zipfile's own; 9 takes three times as long for 1 % less
# the files are deflated in threads (zlib lets go of the GIL), ZIP_WORKERS of them, and written in the same order as by
# one thread: the zip is byte for byte the same (tests/test_package.py)
WORKERS = max(1, int(os.environ.get("ZIP_WORKERS", min(4, os.cpu_count() or 1))))
IN_FLIGHT = 1 << 30            # bytes of files read and deflated ahead of the writer, at most (one file over it alone)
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


class _Ready:
    """A compressor whose output is ready: nothing while the data is written (zipfile takes its size and CRC-32), the
    whole deflate stream at the flush."""
    def __init__(self, comp):
        self.comp = comp

    def compress(self, data):
        return b""

    def flush(self):
        return self.comp


def deflate(src):
    with open(src, "rb") as f:
        data = f.read()
    c = zlib.compressobj(LEVEL, zlib.DEFLATED, -15)
    return data, c.compress(data) + c.flush()


def deflated(items, workers=None):
    """items (src, arc, ctype) in their order, each with (data, deflated data) made ahead in threads; None in its place
    for the files stored as they are and with one worker (add() reads and deflates them)."""
    workers = WORKERS if workers is None else workers
    if workers <= 1:
        for item in items:
            yield (*item, None)
        return
    items, ahead, held = iter(items), deque(), 0
    with ThreadPoolExecutor(workers) as pool:
        more = True
        while more or ahead:
            while more and (not ahead or held < IN_FLIGHT):
                item = next(items, None)
                if item is None:
                    more = False
                    break
                size = os.path.getsize(item[0]) if item[2] == zipfile.ZIP_DEFLATED else 0
                ahead.append((item, pool.submit(deflate, item[0]) if item[2] == zipfile.ZIP_DEFLATED else None, size))
                held += size
            if ahead:
                item, job, size = ahead.popleft()
                yield (*item, job.result() if job is not None else None)
                held -= size


def add(z, src, arc, ctype, when, ready=None):
    """src into z as arc, dated `when` (the packaging time), not the file's own time: the game keeps compiled shapes
    (.cdae) and uses one as long as it is newer than its .dae, so a .dae changed by a later build or patch but dated
    by an earlier step lost to a cache made from the version before (v3.1 test: the island poles of the previous
    nightly, beacon and reflector included, 30 missing materials each).
    ready: (data, deflated data) of deflate(), the bytes zipfile's own compressor would write."""
    zi = zipfile.ZipInfo.from_file(src, arc)
    zi.date_time = when
    zi.compress_type = ctype
    with z.open(zi, "w", force_zip64=True) as w:
        if ready is not None:
            w._compressor = _Ready(ready[1])
            w.write(ready[0])
            return
        with open(src, "rb") as f:
            shutil.copyfileobj(f, w, 1 << 22)


def pack_parts(z, out, later, when):
    """The files `later` [(path, name in the zip)] into the open zip z until PART bytes, the others into
    <out>_part2.zip, _part3.zip...; returns those extra zips."""
    outs, cur = [], z
    for src, arc, ctype, ready in deflated((s, a, zipfile.ZIP_DEFLATED) for s, a in later):
        if cur.start_dir > PART:
            if cur is not z:
                cur.close()
            outs.append(f"{out[:-4]}_part{len(outs) + 2}.zip")
            cur = zipfile.ZipFile(outs[-1], "w", zipfile.ZIP_DEFLATED, compresslevel=LEVEL)
        add(cur, src, arc, ctype, when, ready)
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
    items, later = [], []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=LEVEL) as z:
        for root, _, files in os.walk(LEVEL_DIR):
            for f in files:
                if f in SKIP:
                    continue
                src = os.path.join(root, f)
                arc = os.path.join("levels", LEVEL_NAME, os.path.relpath(src, LEVEL_DIR)).replace("\\", "/")
                n += 1; size += os.path.getsize(src)
                if (ZONE or os.environ.get("MAGLIASO_STEP_BACK") == "1") and f.endswith(".cdae"):   # parts under 2 GiB
                    later.append((src, arc))
                    continue
                # already compressed formats are stored
                ctype = zipfile.ZIP_STORED if f.lower().endswith((".jpg", ".png", ".dds")) else zipfile.ZIP_DEFLATED
                items.append((src, arc, ctype))
        base = os.path.dirname(os.path.dirname(LEVEL_DIR))
        # v3.2: the mod's own Lua beside levels/ (radars.py: lua/ge/extensions/magliaso, scripts/magliaso_radar)
        for top in ("lua", "scripts"):
            for root, _, files in os.walk(os.path.join(base, top)):
                for f in sorted(files):
                    src = os.path.join(root, f)
                    rel = os.path.relpath(src, base).replace("\\", "/")
                    if not rel.startswith(("lua/ge/extensions/magliaso/", "lua/vehicle/extensions/magliaso/", "scripts/magliaso_")):
                        continue                         # only the mod's own files, never a test script left there
                    items.append((src, rel, zipfile.ZIP_DEFLATED))
                    n += 1; size += os.path.getsize(src)
        # v3.6: the mod's vehicle files (pasta_bus.py: bus, police cars), only those of beamng/mod/vehicles
        for rel in pasta_bus.mod_files():
            src = os.path.join(base, *rel.split("/"))
            if os.path.exists(src):
                ctype = zipfile.ZIP_STORED if rel.endswith((".png", ".jpg")) else zipfile.ZIP_DEFLATED
                items.append((src, rel, ctype))
                n += 1; size += os.path.getsize(src)
        missions = os.path.join(base, "gameplay", "missions", LEVEL_NAME)
        for root, _, files in os.walk(missions):
            for f in sorted(files):
                src = os.path.join(root, f)
                arc = os.path.join("gameplay", "missions", LEVEL_NAME, os.path.relpath(src, missions)).replace("\\", "/")
                ctype = zipfile.ZIP_STORED if f.lower().endswith((".jpg", ".png")) else zipfile.ZIP_DEFLATED
                items.append((src, arc, ctype))
                n += 1; size += os.path.getsize(src)
        for src, arc, ctype, ready in deflated(items):
            add(z, src, arc, ctype, when, ready)
        outs = pack_parts(z, out, sorted(later), when)
    for extra in outs:
        print(extra, "%.0f MB" % (os.path.getsize(extra) / 2**20))
    print(out, n, "files, %.0f MB level -> %.0f MB zip" % (size / 2**20, os.path.getsize(out) / 2**20))
    print("%s: %d entries, digest %s" % ((os.path.basename(out),) + digest(out)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else LEVEL_NAME)
