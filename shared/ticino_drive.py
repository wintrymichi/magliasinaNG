"""Copies the whole Godot game project into the repository Ticino-Drive, without the history of this one.

    python shared/ticino_drive.py <clone of Ticino-Drive> [--check]

This repository stays the source. What is copied: godot/, shared/, and of beamng/ only what those two import, read or name as the
origin of a picture (shared/asset_map.json), in the same folders, so that every path still holds. `SOURCE.json` there says from which commit
and lists the files; a file that left the list is removed there, one that was made there is never touched. --check only says what differs.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ("godot/", "shared/", "beamng/blender/", "beamng/dati/missions/", "beamng/dati/piazze/", "beamng/dati/case_foto/", "beamng/dati/case_pezzi/",
           "beamng/ticino/zones/", "beamng/ticino/dati/")
ENTRIES = ["beamng/pipeline/tunnel_passages.py", "beamng/pipeline/shared_edits.py"]       # run by a path, not imported
DATA = ["asset_bounds.json", "foroglio_cascata.jpg", "lamp_places.json", "lavertezzo_gola.jpg", "neggio_bandiera.png", "neggio_stemma.png",
        "registro_ticino.npz", "vanilla_shape_materials.json", "osm_semafori.json.gz", "osm_area.json.gz", "semafori_aggiunti.json"]
DOCS = ["LICENSE", "docs/sources_and_licences.md", "docs/lezioni/godot.md"]
WORKFLOWS = ["godot_assets", "godot_jet_sounds", "godot_sounds", "godot_zones"]            # they write releases of this repository: not active there


def tracked():
    return subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip("\0").split("\0")


def imported(files):
    """The modules of beamng/ that the files import, and those that these import."""
    modules = {}
    for f in files:
        if re.match(r"beamng/(pipeline|ticino|blender)/[^/]+\.py$", f):
            modules.setdefault(os.path.basename(f)[:-3], []).append(f)
    found, todo = set(), [f for f in files if f.endswith(".py") and f.startswith(("godot/", "shared/"))] + ENTRIES
    while todo:
        f = todo.pop()
        if f in found:
            continue
        found.add(f)
        with open(os.path.join(ROOT, f), encoding="utf-8") as h:
            tree = ast.parse(h.read())
        for n in ast.walk(tree):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.module else []
            for name in names:
                todo += modules.get(name.split(".")[0], [])
    return found


def chosen():
    """{path there: path here}"""
    files = tracked()
    keep = {f for f in files if f.startswith(FOLDERS)} | imported(files)
    with open(os.path.join(ROOT, "shared", "asset_map.json"), encoding="utf-8") as h:
        amap = json.load(h)
    for group in amap.values():
        for v in group.values() if isinstance(group, dict) else ():
            if isinstance(v, dict) and v.get("source"):
                keep.add(re.split("[;:]", v["source"])[0])
    keep |= {"beamng/dati/" + d for d in DATA} | set(DOCS)
    out = {f: f for f in sorted(keep & set(files))}
    out.update({f"ci/{w}.yml": f".github/workflows/{w}.yml" for w in WORKFLOWS})
    return out


def same(a, b):
    if not os.path.isfile(b) or os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as x, open(b, "rb") as y:
        return x.read() == y.read()


def main(target, check=False):
    files = chosen()
    note = os.path.join(target, "SOURCE.json")
    before = []
    if os.path.isfile(note):
        with open(note, encoding="utf-8") as h:
            before = json.load(h)["files"]
    changed = [f for f, src in files.items() if not same(os.path.join(ROOT, src), os.path.join(target, f))]
    gone = [f for f in before if f not in files and os.path.isfile(os.path.join(target, f))]
    print(f"{len(files)} files, {len(changed)} new or changed, {len(gone)} gone")
    if check:
        print("\n".join(changed + ["gone: " + f for f in gone]))
        return int(bool(changed or gone))
    if subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=ROOT).returncode:
        sys.exit("commit first: SOURCE.json names a commit")
    for f in changed:
        os.makedirs(os.path.dirname(os.path.join(target, f)) or ".", exist_ok=True)
        shutil.copy2(os.path.join(ROOT, files[f]), os.path.join(target, f))
    for f in gone:
        os.remove(os.path.join(target, f))
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    with open(note, "w", encoding="utf-8", newline="\n") as h:
        json.dump({"repository": "wintrymichi/magliasinaNG", "commit": commit, "files": sorted(files)}, h, indent=1)
        h.write("\n")
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--check"]
    if len(a) != 1 or not os.path.isdir(a[0]):
        sys.exit(__doc__)
    sys.exit(main(a[0], "--check" in sys.argv))
