"""pad_zip.py <zip> <out> <bytes>: the zip's files in a zip of exactly that size (a base with the release's size, launcher.yml)."""
import os
import sys
import zipfile


def write(src, out, pad):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in a.namelist():
            z.writestr(n, a.read(n))
        info = zipfile.ZipInfo("pad.bin")
        info.file_size = pad
        with z.open(info, "w") as f:
            block = bytes(1 << 20)
            while pad > 0:
                f.write(block[:min(pad, len(block))])
                pad -= len(block)
    return os.path.getsize(out)


src, out, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
got = write(src, out, size - write(src, out, 0))
sys.exit(0 if got == size else f"{got} bytes, not {size}")
