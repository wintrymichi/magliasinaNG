"""The zip(s) of a released level with the files a swap changed: python rezip.py FOLDER MARKER ZIP [ZIP...]
FOLDER is the zips unpacked together, MARKER a file older than the swap. What changed goes back into the zip that had it (a
new file into the first), what the swap took out leaves its zip, the rest is copied as it is, not packed again."""
import os, subprocess, sys, zipfile


def rezip(folder, marker, zips):
    t0 = os.path.getmtime(marker)
    changed = set()
    for d, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(d, f)
            if os.path.getmtime(p) > t0:
                changed.add(os.path.relpath(p, folder).replace(os.sep, "/"))
    names = {}
    for z in zips:
        with zipfile.ZipFile(z) as h:
            names[z] = [n for n in h.namelist() if not n.endswith("/")]
    known = {n for v in names.values() for n in v}
    counts = []
    for k, z in enumerate(zips):
        put = sorted((changed & set(names[z])) | ((changed - known) if k == 0 else set()))
        gone = sorted(n for n in names[z] if not os.path.exists(os.path.join(folder, n)))
        for args, rows in ((["-q", "-X"], put), (["-q", "-d"], gone)):
            if rows:
                subprocess.run(["zip", *args, os.path.abspath(z), "-@"], input="\n".join(rows) + "\n", text=True, cwd=folder,
                               check=True)
        with zipfile.ZipFile(z) as h:
            bad = [n for n in put if h.getinfo(n).file_size != os.path.getsize(os.path.join(folder, n))]
        if bad:
            raise SystemExit(f"{z}: {bad[:3]} not put back")
        counts.append((len(put), len(gone)))
        print(f"{os.path.basename(z)}: {len(put)} files put back, {len(gone)} taken out, {os.path.getsize(z):,} B", flush=True)
    return counts


if __name__ == "__main__":
    rezip(sys.argv[1], sys.argv[2], sys.argv[3:])
