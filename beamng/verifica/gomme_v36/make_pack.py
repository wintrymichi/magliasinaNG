"""ramps.zip of the in-game test: the ramps within RADIUS of the places of plan.json, as files of the level for the user
folder (they win over the zip in mods): python make_pack.py LEVELROOT_WITH_RAMPS PLAN OUT.zip"""
import json
import os
import shutil
import sys
import tempfile
import zipfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
import wheel_ramps as wr  # noqa: E402

RADIUS = 60.0
LV = "levels/" + wr.LEVEL_NAME


def main(root, plan, dst):
    with open(plan, encoding="utf-8") as f:
        plan_ = json.load(f)
    at = np.array([p["at"][:2] for p in plan_["places"]])
    tiles, mats = [], []
    with open(f"{root}/{LV}/main/MissionGroup/roads/ramps/items.level.json", encoding="utf-8") as f:
        rows = [json.loads(ln) for ln in f]
    for o in rows:
        P, T, TM, names = wr.mesh(root, o)
        c = P[T][:, :, :2].mean(1)
        k = (np.hypot(*(c[:, None] - at[None]).transpose(2, 0, 1)) < RADIUS).any(1)
        if k.any():
            ij = tuple(int(v // wr.TILE) for v in o["position"][:2])
            mats += [n for n in names if n not in mats]
            tiles.append((ij, P[T[k]][:, ::-1], np.array([mats.index(n) for n in names])[TM[k]]))
    tmp = tempfile.mkdtemp()
    lv = os.path.join(tmp, LV)
    os.makedirs(lv + "/main/MissionGroup/roads")
    shutil.copy(f"{root}/{LV}/main/MissionGroup/roads/items.level.json", lv + "/main/MissionGroup/roads/items.level.json")
    n = wr.write(lv, tiles, mats)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for d, _, files in os.walk(tmp):
            for name in sorted(files):
                z.write(os.path.join(d, name), os.path.relpath(os.path.join(d, name), tmp))
    shutil.rmtree(tmp)
    plan_["ramps"] = n
    with open(plan, "w", encoding="utf-8") as f:
        json.dump(plan_, f, indent=0)
    print(n, "shapes,", sum(len(t) for _, t, _ in tiles), "triangles,", os.path.getsize(dst), "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:4])
