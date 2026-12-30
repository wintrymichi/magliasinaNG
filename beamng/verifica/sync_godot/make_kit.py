#!/usr/bin/env python3
"""patch.json and plan.json of the in-game test: make_kit.py <map> <overlay> [folder]

<map> holds levels/ticino as published, <overlay> is what `sync.py to-beamng --overlay` wrote. The patch holds only the
bytes that differ, so nothing of the map is in git; kit.ps1 puts the files together from the zip installed on the PC."""
import base64
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np


def pieces(name, b):
    if name.endswith(".bin"):
        return [b[i:i + 64] for i in range(0, len(b), 64)]
    return re.findall(rb"[^\]}]*[\]}]|[^\]}]+$", b)


def splices(name, old, new):
    a, b = pieces(name, old), pieces(name, new)
    out, pos = [], [0]
    for p in a:
        pos.append(pos[-1] + len(p))
    if name.endswith(".bin"):
        ops = [("replace", i, i + 1, i, i + 1) for i, (x, y) in enumerate(zip(a, b)) if x != y]
    else:
        ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    for op, i, j, k, m in ops:
        if op != "equal":
            out.append({"o": pos[i], "n": pos[j] - pos[i], "b": base64.b64encode(b"".join(b[k:m])).decode()})
    return out


def apply(old, sp):
    out, at = [], 0
    for s in sp:
        out += [old[at:s["o"]], base64.b64decode(s["b"])]
        at = s["o"] + s["n"]
    return b"".join(out + [old[at:]])


def main():
    level, over = Path(sys.argv[1]) / "levels/ticino", Path(sys.argv[2]) / "levels/ticino"
    here = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).parent
    sha, files = lambda b: hashlib.sha256(b).hexdigest(), []
    for f in sorted(p for p in over.rglob("*") if p.is_file()):
        rel, new = f.relative_to(over).as_posix(), f.read_bytes()
        old = (level / rel).read_bytes() if (level / rel).is_file() else None
        sp = splices(rel, old, new) if old is not None else [{"o": 0, "n": 0, "b": base64.b64encode(new).decode()}]
        assert apply(old or b"", sp) == new, rel
        files.append({"path": "levels/ticino/" + rel, "before": sha(old) if old is not None else "", "after": sha(new), "splices": sp})
    (here / "patch.json").write_text(json.dumps({"files": files}, indent=1) + "\n")

    B, ground = 1280, []
    for f in (over / "blocks/terrain").glob("t_*.bin"):
        bx, by = map(int, f.stem.split("_")[1:])
        o = np.fromfile(level / "blocks/terrain" / f.name, "<u2", B * B).astype(int)
        n = np.fromfile(f, "<u2", B * B).astype(int)
        for i in np.flatnonzero(o != n):
            r, c = divmod(int(i), B)
            z = [round(150 + int(v[i]) * 3500 / 65535, 3) for v in (o, n)]
            ground.append([round(-7230 + 1.5 * (bx * B + c), 2), round(-4731 + 1.5 * (by * B + r), 2), *z])
    plan = {"ground": ground,
            "car": [-86.0, -694.0, 409.6],
            "grid": {"x": [-70, -42], "y": [-702, -672], "top": 425.0},
            "shape": "casa-cc8d87",
            # eye, target, height of the field of view; the first two look from where the pictures of Godot's editor were taken
            "shots": [{"name": "lampione_albero", "eye": [-44.05, -735.26, 426.8], "at": [-72.05, -707.26, 404.8], "fov": 65},
                      {"name": "casa", "eye": [-32.05, -713.26, 426.8], "at": [-60.05, -685.26, 402.8], "fov": 65},
                      {"name": "terreno", "eye": [-72.0, -710.0, 414.0], "at": [-86.0, -694.0, 408.5], "fov": 60},
                      {"name": "casa_vicina", "eye": [-36.0, -707.0, 406.0], "at": [-55.0, -689.0, 402.5], "fov": 60},
                      {"name": "notte", "eye": [-44.05, -735.26, 426.8], "at": [-72.05, -707.26, 404.8], "fov": 65, "time": 0.36}]}
    (here / "plan.json").write_text(json.dumps(plan) + "\n")
    print(len(files), "files,", len(ground), "ground points,", (here / "patch.json").stat().st_size, "bytes of patch")


if __name__ == "__main__":
    main()
