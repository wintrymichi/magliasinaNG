"""The drawn shop windows of a finished level replaced by renders of modelled ones (michi, 2027-01-01: the drawings are ugly).

The same rooms as in the Godot game (beamng/blender/shop_scenes.py), here as flat pictures (shop_flat.py). godot/export/shop_cells.json
says where in the atlases the drawn windows are and what they looked like; each gets its new picture in the same place, so no shape and no
texture coordinate changes. A cell that looks neither as it did nor as it will is left alone and reported.
In the other pictures of such a material the place of the window becomes plain glass: no relief, smooth, no dirt. Where a material shines at
night (emissiveMap) it shows the room; the buildings by hand have none and stay dark, as before.
Pictures with a hash in their name get a new one, with their materials and shapes (hand_signs.rename).
FINISH, after sign_names and hand_signs (they know their atlases by what the modules draw) and house_looks. Idempotent.
"""
import io, json, os, time
import numpy as np
from PIL import Image
import bng
import hand_signs
import shop_flat
from config import LEVEL_NAME

TABLE = os.path.join(shop_flat.REPO, "godot", "export", "shop_cells.json")
DIFFERENT = 16                          # as godot/export/shopwins.py
GLASS = {"normalMap": (128, 128, 255), "roughnessMap": (26, 26, 26), "ambientOcclusionMap": (255, 255, 255)}
SHINE = 2                               # the light of the windows at least at half the size of the picture: shelves, not a blur


def _mean(a, b):
    return float(np.abs(a - b).mean())


def _open(zi, name):
    im = Image.open(io.BytesIO(zi.read(name)))
    return im if im.mode in ("RGB", "RGBA", "L") else im.convert("RGB")


def _paste(im, new, box, size):
    """new (a picture or a colour) into the box of a picture that shows the same as one of the given size"""
    f = im.size[0] / size[0], im.size[1] / size[1]
    x0, y0, x1, y1 = (round(v * f[i % 2]) for i, v in enumerate(box))
    if isinstance(new, tuple):
        new = Image.new("RGB", (x1 - x0, y1 - y0), new)
    new = new.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    if im.mode == "RGBA":                                                # what is see-through stays so
        new = Image.merge("RGBA", (*new.split(), im.crop((x0, y0, x1, y1)).getchannel("A")))
    im.paste(new.convert(im.mode), (x0, y0))


def atlases(zi, lv, table):
    """{picture: (size, cells, the name of its place, [its materials])} of the level that have shop windows"""
    out = {}
    for mf in sorted(n for n in zi.namelist() if n.startswith(f"{lv}/art/") and n.endswith("materials.json")):
        for k, m in json.loads(zi.read(mf)).items():
            rows = table.get(shop_flat.plain(k)) if isinstance(m, dict) else None
            p = (m["Stages"][0].get("baseColorMap") or "").lstrip("/") if rows else ""
            if p not in zi.NameToInfo:
                continue
            if p in out:
                out[p][3].append(m)
                continue
            size = list(Image.open(io.BytesIO(zi.read(p))).size)
            cells = next((c for s, c in rows if s == size), None)
            if cells:
                out[p] = (size, cells, shop_flat.place(k), [m])
    return out


def shop_pictures_step(root, report=None, write=True):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rep = {"atlases": 0, "windows": 0, "done_before": 0, "other_pictures": []}
    for p, (size, cells, where, mats) in sorted(atlases(zi, lv, json.load(open(TABLE))).items()):
        img = _open(zi, p).copy()
        todo = {}
        for name, (box, day, light) in shop_flat.cells_of(cells, where).items():
            now = shop_flat.colours(img.crop(box))
            old, new = _mean(now, np.frombuffer(bytes.fromhex(cells[name][5]), np.uint8)), _mean(now, shop_flat.colours(day))
            if new < 2 and np.abs(np.asarray(img.crop(box).convert("RGB"), float) - np.asarray(day, float)).mean() < 3:
                rep["done_before"] += 1
            elif old > DIFFERENT:
                rep["other_pictures"].append(f"{where}/{name}")
            else:
                todo[name] = (box, day, light)
        if not todo:
            continue
        rep["atlases"] += 1
        rep["windows"] += len(todo)
        if not write:
            continue
        changed = {p: img}
        for m in mats:
            for st in m["Stages"]:
                for key, q in st.items():
                    q = q.lstrip("/") if isinstance(q, str) else ""
                    if (key in GLASS or key == "emissiveMap") and q not in changed and q in zi.NameToInfo:
                        im = _open(zi, q).copy()
                        if key == "emissiveMap" and im.size[0] * SHINE < size[0]:
                            im = im.resize((size[0] // SHINE, size[1] // SHINE), Image.BICUBIC)
                        for box, _, light in todo.values():
                            _paste(im, light if key == "emissiveMap" else GLASS[key], box, size)
                        changed[q] = im
        for box, day, _ in todo.values():
            _paste(img, day, box, size)
        hand_signs.rename(zi, os.path.dirname(p), changed)
        zi = bng.LevelFiles(root)                                        # pictures have new names
    rep["seconds"] = round(time.time() - t0)
    print("shop_pictures:", rep, flush=True)
    if report:
        with open(report, "w") as h:
            json.dump(rep, h, indent=1, ensure_ascii=False)
    return rep


def faults(root):
    """{"drawn_shop_windows": how many are left}; only reads."""
    return {"drawn_shop_windows": shop_pictures_step(root, write=False)["windows"]}


if __name__ == "__main__":
    import sys
    shop_pictures_step(sys.argv[1])
