"""A name of its own for every picture and material a Ticino zone made itself (the last finish step of a zone).

The region merges the zones' materials and pictures by NAME, the first zone's copy winning (region.copy_shared,
region_base.shared_wanted): a building atlas or a sign sheet drawn from one zone's own places (shopfronts, ristoranti,
photo_details, catene, mp_far_blur of perf_far...) has the same name in every zone and another content, so the shops of
one town would carry the signs of another (the October zones do: t_shop_signs0.color.png).

Here the content goes into the name: t_x.color.png becomes t_x__1a2b3c4d.color.png, the material mp_x becomes
mp_x__5e6f7a8b (the hash of its definition, with the pictures' new names). What is the same in two zones keeps one name
and is loaded once; what differs no longer meets. No list of steps to keep up to date: a new step is covered as it is.

Left with their names: what the forest items' shapes use (one fixed list for the region), the bld_ materials (constant,
farbld.py reads them by name), the terrain, whatever a file other than a materials.json names (AI roads, decals,
covers), and materials without a picture of the level. region_base.py logs any name that still means two things.

Works on .cdae and .dae shapes. Idempotent (a name that ends in a hash stays).
"""
import glob
import hashlib
import json
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor

import bng
import cdae
from config import LEVEL_NAME

HASHED = re.compile(r"__[0-9a-f]{8}$")
IMAGES = (".png", ".dds", ".jpg", ".jpeg")
KEEP = ("bld_",)
_DAE_NAME = re.compile(rb'"(#?)([^"\s<>]+?)(-mat|-fx)?"')


def digest(data):
    return hashlib.sha1(data).hexdigest()[:8]


def picture_name(name, h):
    """t_x.color.png -> t_x__<h>.color.png: the engine reads the kind of a picture from the end of its name."""
    stem, dot, rest = name.partition(".")
    return f"{stem}__{h}{dot}{rest}"


def shape_materials(path):
    if path.lower().endswith(".cdae"):
        return {m["name"] for m in cdae.read(path)["materials"]}
    data = open(path, "rb").read()
    return {m.decode() for m in re.findall(rb'<material id="[^"]*" name="([^"]*)"', data)}


def rename_shape(args):
    """The material names of one shape file changed; True when it was."""
    path, names = args
    if path.lower().endswith(".cdae"):
        d = cdae.read(path)
        if not any(m["name"] in names for m in d["materials"]):
            return False
        for m in d["materials"]:
            m["name"] = names.get(m["name"], m["name"])
        data = cdae.encode_raw(d)
    else:
        old = open(path, "rb").read()

        def sub(m):
            new = names.get(m.group(2).decode("utf-8", "replace"))
            return m.group(0) if new is None else b'"' + m.group(1) + new.encode() + (m.group(3) or b"") + b'"'
        data = _DAE_NAME.sub(sub, old)
        if data == old:
            return False
    _write(path, data)
    return True


def _write(path, data):
    """A new file in the place of the old one: the level may be a hard-linked copy (cp -al)."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


def forest_shape_files(lv):
    p = os.path.join(lv, "art", "forest", "managedItemData.json")
    out, pre = set(), f"/levels/{LEVEL_NAME}/"
    if os.path.exists(p):
        for v in json.load(open(p, encoding="utf-8")).values():
            s = str(v.get("shapeFile", ""))
            if ("/" + s.lstrip("/")).startswith(pre):
                out.add(os.path.join(lv, *("/" + s.lstrip("/"))[len(pre):].split("/")))
    return {p for p in out if os.path.exists(p)}


def zone_names_step(root, report=None, workers=None):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    pre = f"/levels/{LEVEL_NAME}/"
    M = {}
    for p in sorted(glob.glob(os.path.join(lv, "art", "**", "*materials.json"), recursive=True)):
        if "/art/terrains/" not in p.replace(os.sep, "/"):
            M[p] = json.load(open(p, encoding="utf-8"))
    # names other files use: the scene, the decals, the covers, the forest
    words = set()
    for dp, _, fs in os.walk(lv):
        for f in fs:
            p = os.path.join(dp, f)
            if f.endswith((".json", ".cs", ".prefab")) and p not in M and "/forest/" not in dp.replace(os.sep, "/") + "/":
                words |= set(re.findall(r'"([^"\\]+)"', open(p, encoding="utf-8", errors="replace").read()))
    fixed = set()
    for p in forest_shape_files(lv):
        fixed |= shape_materials(p)

    def pictures(o):
        """The level's own picture files a material names: {the text in the file: path}."""
        out = {}
        for s in set(re.findall(r'"([^"\\]+)"', json.dumps(o))):
            rel = "/" + s.lstrip("/")
            if s.lower().endswith(IMAGES) and rel.startswith(pre):
                p = os.path.join(lv, *rel[len(pre):].split("/"))
                if os.path.isfile(p):
                    out[s] = p
        return out

    defs = {}
    for d in M.values():
        for k, o in d.items():
            if isinstance(o, dict):
                defs.setdefault(k, set()).add(json.dumps({a: b for a, b in o.items() if a != "persistentId"}, sort_keys=True))
    fixed |= {k for k, v in defs.items() if len(v) > 1}        # one name, two definitions in one zone: left alone

    mats, stay_pics = [], set()             # what may change its name; the pictures of the materials that may not
    for f, d in M.items():
        for k, o in d.items():
            if not isinstance(o, dict):
                continue
            pics = pictures(o)
            name = o.get("name", k)
            if (o.get("class") != "Material" or not pics or k.startswith(KEEP) or k in words or name in words
                    or name in fixed or k in fixed or name != k or HASHED.search(k)):
                stay_pics |= set(pics.values())
            else:
                mats.append((f, k, pics))
    stay_pics |= {p for p in {q for _, _, pics in mats for q in pics.values()}
                  if pre + os.path.relpath(p, lv).replace(os.sep, "/") in words}
    moved = {}                              # picture path -> new path
    for _, _, pics in mats:
        for p in pics.values():
            if p in moved or p in stay_pics or HASHED.search(os.path.basename(p).split(".")[0]):
                continue
            moved[p] = os.path.join(os.path.dirname(p), picture_name(os.path.basename(p), digest(open(p, "rb").read())))
    names = {}
    for f, k, pics in mats:
        o = M[f].pop(k)
        o.pop("persistentId", None)
        text = json.dumps(o, sort_keys=True)
        for s, p in pics.items():
            if p in moved:
                text = text.replace(json.dumps(s), json.dumps(s[:-len(os.path.basename(p))] + os.path.basename(moved[p])))
        # a picture that keeps its name says nothing about its content: that goes into the hash as well
        still = "".join(digest(open(p, "rb").read()) for p in sorted(pics.values()) if p not in moved)
        new = f"{k}__{digest((text.replace(pre, '/') + still).encode())}"
        o = json.loads(text)
        o["name"] = new
        if o.get("mapTo", k) == k:
            o["mapTo"] = new
        o["persistentId"] = bng.pid()
        M[f][new] = o
        names[k] = new
    shapes = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(lv, "art")) for f in fs
              if f.lower().endswith((".dae", ".cdae"))]
    n = 0
    if names:
        with ProcessPoolExecutor(workers or int(os.environ.get("PATCH_WORKERS", "2"))) as ex:
            n = sum(ex.map(rename_shape, ((p, names) for p in shapes), chunksize=8))
        for f, d in M.items():
            _write(f, json.dumps(d, indent=1).encode("utf-8"))
        for p, q in moved.items():
            os.replace(p, q)
    rep = {"materials": len(names), "pictures": len(moved), "pictures_kept": len(stay_pics), "shapes": n,
           "names": names, "seconds": round(time.time() - t0)}
    print("zone names: %d materials and %d pictures named by their content, %d of %d shapes rewritten (%d s)" % (
        len(names), len(moved), n, len(shapes), rep["seconds"]), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep
