"""Puts the vehicles of beamng/mod (pasta_bus.py: bus, police cars, plate, patrol group) into a copy of a released zip.

    python add_vehicles.py RELEASED.zip COPY.zip        COPY.zip is a copy of RELEASED.zip and is changed in place

Files that are the same in the zip stay; changed ones are taken out (zip -d) and written at the end with the new ones, so the
update file of the launcher stays small. At the end every other entry must be as in the released zip.
"""
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "pipeline"), os.path.join(HERE, "..", "release")]
import pasta_bus  # noqa: E402
import zip_patch  # noqa: E402

LEVEL = "magliaso_pura"


def wanted():
    """{name in the zip: bytes}"""
    pairs = [(n, n) for n in pasta_bus.mod_files()]
    pairs += [(f"level/{n}", f"levels/{LEVEL}/{n}") for n in pasta_bus.level_files()]
    out = {}
    for src, name in pairs:
        with open(os.path.join(pasta_bus.MOD, *src.split("/")), "rb") as f:
            out[name] = f.read()
    return out


def main(old, new):
    want = wanted()
    with zipfile.ZipFile(old) as z:
        before = {i.filename: (i.CRC, i.file_size) for i in z.infolist()}
        todo = {n: b for n, b in want.items() if n not in before or z.read(n) != b}
    drop = sorted(set(todo) & set(before))
    print(len(todo), "files to write,", len(drop), "of them replaced:", drop)
    assert todo
    if drop:
        subprocess.run(["zip", "-q", "-d", new, *drop], check=True)
    with zipfile.ZipFile(new, "a") as z:
        for n, b in sorted(todo.items()):
            i = zipfile.ZipInfo(n, (2026, 12, 25, 20, 0, 0))            # fixed: the same bytes at every run
            i.compress_type = zipfile.ZIP_STORED if n.endswith((".png", ".jpg")) else zipfile.ZIP_DEFLATED
            i.external_attr = 0o644 << 16
            z.writestr(i, b, compresslevel=6)
    zip_patch.normalise(new, new + ".n")                                # the layout the update files need
    if os.path.exists(new + ".n"):
        os.replace(new + ".n", new)
    with zipfile.ZipFile(new) as z:
        assert z.testzip() is None
        after = {i.filename: (i.CRC, i.file_size) for i in z.infolist()}
        assert len(after) == len(z.infolist())
        assert {n: v for n, v in after.items() if n not in todo} == {n: v for n, v in before.items() if n not in todo}
        assert all(z.read(n) == b for n, b in want.items())
    print(len(before), "->", len(after), "entries, zip ok")


if __name__ == "__main__":
    main(*sys.argv[1:])
