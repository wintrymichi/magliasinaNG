"""The licence check of the Godot port: fails (exit 1) when a package holds a file of BeamNG or one of unknown origin.

    python shared/assets/check.py PACKAGE_DIR     a zone folder as godot/FORMAT.md describes it
    python shared/assets/check.py --repo          the binary files in git under godot/ and shared/: each must be in godot/CREDITS.md

A package says where its files come from in origins.json: {"textures/<file>": "<origin>", "mesh/<id>.tdm": "<origin>"}.
An origin is a path of the level ("/levels/ticino/art/...": our pipeline's; a texture must also match a key of "textures" in
shared/asset_map.json), or a file named by shared/asset_map.json ("textures/asphalt_albedo.png", "meshes/tree_oak_large_a.tdm", a
download address). Anything else is refused: the game's folders, a missing entry, a file nobody uses, a format of BeamNG.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from fnmatch import fnmatchcase

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MAP = os.path.join(REPO, "shared", "asset_map.json")
CREDITS = os.path.join(REPO, "godot", "CREDITS.md")
OURS = "/levels/ticino/"
LICENCES = {"CC0-1.0", "CC BY 3.0", "CC BY 4.0", "CC BY-NC 4.0", "public domain", "swisstopo OGD", "ODbL-1.0", "OFL-1.1", "MIT"}
# what may lie in a package, and nothing else
LAYOUT = [re.compile(p) for p in (r"(manifest|materials|origins)\.json", r"textures/[\w.-]+\.(png|jpg|webp)", r"terrain/-?\d+_-?\d+\.bin",
                                  r"tiles/-?\d+_-?\d+\.json", r"mesh/[\w.-]+\.tdm", r"col/c_-?\d+_-?\d+\.bin")]
GAME_PATH = re.compile(r"(?<![\w/])/?(levels/(?!ticino/)\w+/|assets/|art/|vehicles/|core/|gameengine)[\w./-]*", re.I)
IMAGE = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "webp": b"RIFF"}
BINARY = (".png", ".ico", ".svg", ".jpg", ".jpeg", ".webp", ".dds", ".tga", ".exr", ".hdr", ".ktx", ".glb", ".gltf", ".tdm", ".dae", ".cdae", ".fbx", ".obj", ".blend",
          ".ogg", ".ogv", ".webm", ".mp4", ".wav", ".mp3", ".ttf", ".otf", ".woff2", ".pck", ".res", ".scn", ".mesh", ".zip", ".dll", ".so", ".dylib", ".exe")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def map_files(amap):
    """Every file shared/asset_map.json names, except the level's own."""
    out = {v[k] for v in amap["materials"].values() for k in ("albedo", "normal", "orm") if v.get(k)}
    out |= {v["mesh"] for v in amap["shapes"].values() if "mesh" in v}
    return {p for p in out if not p.startswith("/")}


def check_map(amap):
    """Errors of the map itself: a missing licence or source, a source inside the game."""
    err = []
    for table in ("materials", "textures", "shapes"):
        for k, v in amap[table].items():
            if v.get("licence") not in LICENCES:
                err.append(f"asset_map {table} {k}: licence {v.get('licence')!r}")
            files = [v.get(f) or "" for f in ("albedo", "normal", "orm", "mesh", "source")]
            if not v.get("source") or any(GAME_PATH.search(f) for f in files):
                err.append(f"asset_map {table} {k}: no source, or a file of the game")
            if table == "textures" and not k.startswith(OURS):
                err.append(f"asset_map textures {k}: only textures of our level can be cleared")
    return err


def origin_error(name, origin, amap, known):
    """Why this file may not be in the package, or None."""
    if not isinstance(origin, str) or not origin:
        return "unknown origin"
    if origin in known:
        return None
    if ".." in origin.replace("\\", "/").split("/"):
        return f"unknown origin {origin}"
    if not origin.startswith(OURS):
        return f"file of the game: {origin}" if GAME_PATH.search(origin) else f"unknown origin {origin}"
    if name.startswith("mesh/"):
        return None
    if any(fnmatchcase(origin, k) for k in amap["textures"]):
        return None
    return f"texture not cleared in shared/asset_map.json: {origin}"


def tdm_materials(path):
    with open(path, "rb") as f:
        if f.read(4) != b"TDM1":
            raise ValueError("not a TDM1 file")
        head = json.loads(f.read(int.from_bytes(f.read(4), "little")))
    return {s["material"] for lod in head["lods"] for s in lod["surfaces"]}


def check_package(root, amap):
    """List of errors, empty when every file of the package is ours or free."""
    err = check_map(amap)
    files = sorted(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for d, _, fs in os.walk(root) for f in fs)
    for need in ("manifest.json", "materials.json", "origins.json"):
        if need not in files:
            return err + [f"{need}: missing"]
    mats, origins, known = load(os.path.join(root, "materials.json")), load(os.path.join(root, "origins.json")), map_files(amap)
    used = set()
    for name, m in mats.items():
        if m.get("licence") not in LICENCES:
            err.append(f"material {name}: licence {m.get('licence')!r}")
        if not m.get("source"):
            err.append(f"material {name}: no source")
        elif GAME_PATH.search(m["source"]):
            err.append(f"material {name}: source in the game: {m['source']}")
        for k in ("albedo", "normal", "orm"):
            if m.get(k):
                used.add(m[k])
                if m[k] not in files:
                    err.append(f"material {name}: {k} {m[k]} is not in the package")
    for f in files:
        path = os.path.join(root, f)
        if os.path.islink(path) or not any(p.fullmatch(f) for p in LAYOUT):
            err.append(f"{f}: does not belong in a package")
            continue
        if f.startswith(("textures/", "mesh/")):
            e = origin_error(f, origins.get(f), amap, known)
            if e:
                err.append(f"{f}: {e}")
        if f.startswith("textures/"):
            if f not in used:
                err.append(f"{f}: no material uses it")
            with open(path, "rb") as h:
                if not h.read(12).startswith(IMAGE[f.rsplit(".", 1)[1]]):
                    err.append(f"{f}: not the picture its name says")
        elif f.startswith("mesh/"):
            try:
                for m in sorted(tdm_materials(path) - set(mats)):
                    err.append(f"{f}: material {m} is not in materials.json")
            except (ValueError, KeyError, TypeError) as e:
                err.append(f"{f}: {e}")
        elif f.startswith("tiles/"):
            with open(path, encoding="utf-8") as h:
                if hit := GAME_PATH.search(h.read()):
                    err.append(f"{f}: names a file of the game: {hit.group(0)}")
    return err


def check_repo(files, credits):
    """files: paths in git. Every binary one under godot/ or shared/ needs its line in godot/CREDITS.md."""
    listed = set(re.findall(r"`([^`]+)`", credits))
    return [f"{f}: not in godot/CREDITS.md" for f in files
            if f.startswith(("godot/", "shared/")) and f.lower().endswith(BINARY) and not any(fnmatchcase(f, k) for k in listed if "/" in k)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("package", nargs="?")
    ap.add_argument("--repo", action="store_true")
    ap.add_argument("--map", default=MAP)
    a = ap.parse_args(argv)
    if not a.package and not a.repo:
        ap.error("a package folder or --repo")
    err = []
    if a.repo:
        files = subprocess.run(["git", "ls-files", "godot", "shared"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split("\n")
        with open(CREDITS, encoding="utf-8") as f:
            err += check_map(load(a.map)) + check_repo(files, f.read())
    if a.package:
        err += check_package(a.package, load(a.map))
    for e in err:
        print("LICENCE", e)
    print(f"licence check: {len(err)} errors" if err else "licence check: ok")
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
