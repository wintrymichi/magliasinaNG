"""Update files (.mngpatch): what a launcher needs to build the new zip of a release from the zips a player has.

A build changes most files of the map by a few bytes, so downloading the changed files saves little; the changed bytes
inside them are about 1 % (v3.5 -> nightly v3.6: 618 MB of files, about 6 MB of bytes). Beside every zip of a release
lies <zip>.<old version>.mngpatch (patch_name), one for each old version. With it the launcher (beamng/launcher/Core/ZipPatch.cs)
  - copies the members its old zips have already,
  - makes the changed ones from the old ones (steps of zip_delta.c, then deflated again),
  - downloads the rest out of the new zip itself (HTTP ranges),
and the result is the release's zip byte for byte (its sha256 is checked). Any old version works: a member without
steps for the player's version is downloaded.

    python zip_patch.py normalise IN.zip OUT.zip
    python zip_patch.py make --new N1.zip [N2.zip] --old O1.zip [O2.zip] [--old P1.zip ...] [--out DIR] [--jobs 4]
    python zip_patch.py apply --patch N1.zip.123-456.mngpatch --new N1.zip --old O1.zip [O2.zip] --out BUILT.zip   (a check)

A changed member can only be deflated again to the same bytes when the zip was written by Python's zipfile (zlib,
level 6): that is what .NET Framework's DeflateStream writes too (checked on 8,921 files, Windows Server 2022 and 2025).
The Ticino's zips are. The Malcantone's come from Info-ZIP (`zip`), whose deflate differs: `normalise` writes such a
zip again (same names, dates and contents) BEFORE it is published.

File: "MNGPATCH", u32 version, then gzip of (little endian)
    u64 size and 32 bytes sha256 of the new zip, u32 number of members, then per member in the zip's order
        u16 n, n bytes           everything of the zip before the member's data (its local header)
        u8  method, u8 again     again: 1 = deflated by zlib at level 6
        u32 crc, u32 packed size, u32 size, 8 bytes: start of the sha256 of the packed data
        u8  number of steps lists, each: u32 crc and u32 size of the old file, u32 n, n bytes (zip_delta.c)
    u32 n, n bytes               the end of the zip (what follows the last data: directory and end record)
"""
import argparse
import ctypes
import gzip
import hashlib
import io
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
MAGIC, VERSION, SUFFIX = b"MNGPATCH", 1, ".mngpatch"
WORTH = 0.7             # steps bigger than this share of the packed member: it is downloaded instead
_lib = None


def lib():
    """zip_delta.c, compiled at the first use (gcc: on every GitHub Linux runner)."""
    global _lib
    if _lib is None:
        so = os.path.join(tempfile.mkdtemp(prefix="zip_delta_"), "zip_delta.so")
        subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", so, os.path.join(HERE, "zip_delta.c")], check=True)
        _lib = ctypes.CDLL(so)
        _lib.zip_delta.restype = ctypes.c_int64
        _lib.zip_delta.argtypes = [ctypes.c_char_p, ctypes.c_int64, ctypes.c_char_p, ctypes.c_int64, ctypes.c_char_p,
                                   ctypes.c_int64]
    return _lib


def delta(old, new, cap):
    """Steps from old to new, or None when they would take more than cap bytes."""
    out = ctypes.create_string_buffer(max(int(cap), 16))
    n = lib().zip_delta(old, len(old), new, len(new), out, len(out))
    return None if n < 0 else out.raw[:n]


def undelta(old, steps, size):
    """The launcher's side of delta()."""
    out, at, side = io.BytesIO(), 0, 0

    def num():
        nonlocal at
        v = s = 0
        while True:
            b = steps[at]
            at += 1
            v |= (b & 127) << s
            s += 7
            if b < 128:
                return v

    while out.tell() < size:
        n = num()
        out.write(steps[at:at + n])
        at += n
        side += n
        if out.tell() >= size:
            break
        n, d = num(), num()
        side += -((d + 1) >> 1) if d & 1 else d >> 1
        if side < 0 or side + n > len(old):
            raise ValueError("a copy outside the old file")
        out.write(old[side:side + n])
        side += n
    if out.tell() != size:
        raise ValueError("wrong size")
    return out.getvalue()


def deflate(data):
    c = zlib.compressobj(6, zlib.DEFLATED, -15)
    return c.compress(data) + c.flush()


def inflate(raw, method):
    return raw if method == 0 else zlib.decompress(raw, -15)


class Zip:
    """A zip's members with the place of their packed data."""

    def __init__(self, path):
        self.path, self.f = path, open(path, "rb")
        with zipfile.ZipFile(path) as z:
            self.infos = sorted(z.infolist(), key=lambda i: i.header_offset)
        self.data = {}          # place of the header -> place of the packed data
        for i in self.infos:
            if i.compress_type not in (0, 8) or i.flag_bits & 1:
                raise SystemExit("%s: %s is packed in a way the launcher does not know" % (path, i.filename))
            h = self.at(i.header_offset, 30)
            self.data[i.header_offset] = i.header_offset + 30 + sum(struct.unpack("<HH", h[26:30]))

    def at(self, start, n):
        return os.pread(self.f.fileno(), n, start)

    def raw(self, i):
        return self.at(self.data[i.header_offset], i.compress_size)

    def read(self, i):
        d = inflate(self.raw(i), i.compress_type)
        if zlib.crc32(d) != i.CRC:
            raise SystemExit("%s: %s is damaged" % (self.path, i.filename))
        return d


def patch_name(new, old):
    """<new zip>.<sizes of the old version's zips>.mngpatch: one file per old version, or everybody would download the
    steps of all the versions (v3.6 skin: 4.5 MB from v3.5, 215 MB with v3.4 in the same file). The launcher takes the
    one whose sizes it has on the disk."""
    return "%s.%s%s" % (os.path.basename(new), "-".join(str(n) for n in sorted(os.path.getsize(o) for o in old)), SUFFIX)


def make(new, olds, out, jobs=4):
    """The .mngpatch of one zip. olds: a list of versions, each the list of its zips. Returns the numbers printed."""
    z = Zip(new)
    versions = []
    for v in olds:
        zips = [Zip(p) for p in v]
        by_name = {i.filename: (o, i) for o in zips for i in o.infos}
        versions.append((by_name, {(i.CRC, i.file_size, i.compress_size) for o in zips for i in o.infos}))
    stats = {"members": len(z.infos), "changed": 0, "steps": 0, "not_again": 0, "download": [0] * len(olds)}

    def one(i):
        raw = z.raw(i)
        data = inflate(raw, i.compress_type)
        if zlib.crc32(data) != i.CRC:
            raise SystemExit("%s: %s is damaged" % (new, i.filename))
        same = [(i.CRC, i.file_size, i.compress_size) in exact for _, exact in versions]
        again = i.compress_type == 8 and (all(same) and bool(same) or deflate(data) == raw)
        lists, down = {}, []
        for (by_name, _), there in zip(versions, same):
            o = by_name.get(i.filename)
            ok = there
            if not there and o and (again or i.compress_type == 0):
                key = (o[1].CRC, o[1].file_size)
                if key == (i.CRC, i.file_size):
                    ok = True                       # the same content packed another way
                elif key in lists:
                    ok = True
                elif i.compress_size > 200:
                    d = delta(o[0].read(o[1]), data, i.compress_size * 2)
                    if d is not None and len(zlib.compress(d, 6)) < WORTH * i.compress_size:
                        lists[key] = d
                        ok = True
            down.append(0 if ok else i.compress_size)
        rec = struct.pack("<BBIII", i.compress_type, again, i.CRC, i.compress_size, i.file_size)
        rec += hashlib.sha256(raw).digest()[:8] + struct.pack("<B", len(lists))
        for (crc, size), d in lists.items():
            rec += struct.pack("<III", crc, size, len(d)) + d
        return rec, not all(same), bool(lists), i.compress_type == 8 and not again, down

    sha = hashlib.sha256()
    with open(new, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            sha.update(b)
    lib()
    size, end = os.path.getsize(new), 0
    tmp = out + ".part"
    # threads: zlib, hashlib and the C code all let go of the interpreter
    with open(tmp, "wb") as f, ThreadPoolExecutor(jobs) as pool:
        f.write(MAGIC + struct.pack("<I", VERSION))
        with gzip.GzipFile(fileobj=f, mode="wb", filename="", compresslevel=9, mtime=0) as g:
            g.write(struct.pack("<Q", size) + sha.digest() + struct.pack("<I", len(z.infos)))
            for k in range(0, len(z.infos), 64):            # in groups: the results wait in memory
                part = z.infos[k:k + 64]
                for i, (rec, changed, steps, not_again, down) in zip(part, pool.map(one, part)):
                    start = z.data[i.header_offset]
                    head = z.at(end, start - end)
                    g.write(struct.pack("<H", len(head)) + head + rec)
                    end = start + i.compress_size
                    stats["changed"] += changed
                    stats["steps"] += steps
                    stats["not_again"] += changed and not_again
                    stats["download"] = [a + b for a, b in zip(stats["download"], down)]
            tail = z.at(end, size - end)
            g.write(struct.pack("<I", len(tail)) + tail)
    os.replace(tmp, out)
    stats["patch"] = os.path.getsize(out)
    print("%s: %.1f MB, %d of %d members changed, %d with steps; update file %.1f MB, still to download per old version: %s"
          % (os.path.basename(new), size / 1e6, stats["changed"], stats["members"], stats["steps"], stats["patch"] / 1e6,
             ", ".join("%.1f MB" % (d / 1e6) for d in stats["download"]) or "-"), flush=True)
    if stats["not_again"]:
        print("::warning::%s: %d changed members cannot be deflated again (not written by Python's zipfile): players "
              "download them whole. Run `zip_patch.py normalise` before publishing." % (os.path.basename(new),
                                                                                        stats["not_again"]), flush=True)
    return stats


def read_patch(path):
    with open(path, "rb") as f:
        if f.read(8) != MAGIC or struct.unpack("<I", f.read(4))[0] != VERSION:
            raise ValueError("not an update file")
        b = io.BytesIO(gzip.decompress(f.read()))

    def u(fmt):
        return struct.unpack("<" + fmt, b.read(struct.calcsize("<" + fmt)))
    size, sha, n = u("Q32sI")
    members = []
    for _ in range(n):
        head = b.read(u("H")[0])
        method, again, crc, packed, full = u("BBIII")
        check, k = u("8sB")
        steps = {}
        for _ in range(k):
            c, s, m = u("III")
            steps[c, s] = b.read(m)
        members.append((head, method, again, crc, packed, full, check, steps))
    return size, sha, members, b.read(u("I")[0])


def apply(patch, new, olds, out):
    """What the launcher does, `new` standing in for the zip on the release. Returns the bytes taken from it."""
    size, sha, members, tail = read_patch(patch)
    have = {}
    for p in olds:
        o = Zip(p)
        for i in o.infos:
            have.setdefault((i.CRC, i.file_size), []).append((o, i))
    got = 0
    h = hashlib.sha256()
    with open(new, "rb") as src, open(out, "wb") as f:
        def put(b):
            f.write(b)
            h.update(b)
        for head, method, again, crc, packed, full, check, steps in members:
            put(head)
            same = have.get((crc, full), [])
            raw = next((o.raw(i) for o, i in same if (i.compress_type, i.compress_size) == (method, packed)), None)
            if raw is not None and hashlib.sha256(raw).digest()[:8] != check:
                raw = None
            if raw is None and (again or method == 0):
                data = same[0][0].read(same[0][1]) if same else None
                for key, d in steps.items():
                    if data is None and key in have:
                        data = undelta(have[key][0][0].read(have[key][0][1]), d, full)
                if data is not None:
                    raw = deflate(data) if method == 8 else data
                    if hashlib.sha256(raw).digest()[:8] != check:
                        raw = None
            if raw is None:
                src.seek(f.tell())
                raw = src.read(packed)
                got += packed
            put(raw)
        put(tail)
        n = f.tell()
    if n != size or h.digest() != sha:
        raise SystemExit("%s: not the release's zip" % out)
    print("%s: built, identical to the release's; %.1f MB of its %.1f MB downloaded, and the update file of %.1f MB"
          % (os.path.basename(out), got / 1e6, size / 1e6, os.path.getsize(patch) / 1e6), flush=True)
    return got


def normalise(src, dst):
    """The zip written again by zipfile at level 6: same members, order, dates and contents. Nothing written and False
    when every member is that already."""
    z = Zip(src)
    if all(i.compress_type == 0 or deflate(z.read(i)) == z.raw(i) for i in z.infos):
        print("%s: nothing to do" % os.path.basename(src), flush=True)
        return False
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst + ".part", "w") as b:
        for i in a.infolist():
            n = zipfile.ZipInfo(i.filename, i.date_time)
            n.external_attr, n.create_system, n.compress_type = i.external_attr, i.create_system, i.compress_type
            b.writestr(n, a.read(i), compresslevel=6 if i.compress_type == 8 else None)
    os.replace(dst + ".part", dst)
    print("%s: %d -> %d bytes" % (os.path.basename(src), os.path.getsize(src), os.path.getsize(dst)), flush=True)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("normalise")
    p.add_argument("src")
    p.add_argument("dst")
    p = sub.add_parser("make")
    p.add_argument("--new", nargs="+", required=True)
    p.add_argument("--old", nargs="+", action="append", required=True, help="the zips of one old version")
    p.add_argument("--out", help="folder (default: beside the new zip)")
    p.add_argument("--jobs", type=int, default=4)
    p = sub.add_parser("apply")
    p.add_argument("--patch", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--old", nargs="+", required=True)
    p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "normalise":
        normalise(a.src, a.dst)
    elif a.cmd == "make":
        for n in a.new:
            for old in a.old:
                make(n, [old], os.path.join(a.out or os.path.dirname(n), patch_name(n, old)), a.jobs)
    else:
        apply(a.patch, a.new, a.old, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
