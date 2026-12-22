"""Windmill palms of the gardens by the lake: BeamNG's own fan palms (v3.3.1; v2.4 to v3.3 drew a palm of its own).

The palm is the tree of the lakeside gardens of Ticino. The aerial data cannot tell a palm from a small deciduous
tree, so which trees are palms is a guess, kept small and set by the constants below: among the trees measured in
gardens (survey 'giardino') within NEAR_LAKE m of the lake and below MAX_Z m, those of palm size (HEIGHT m tall,
crown at most MAX_CROWN m) become a palm with probability SHARE (a fixed random draw); every palm keeps the
position and the height measured.

The model is Italy's fan palm (fanpalm_short, italy_palm_1_short: trunk, fronds with their opacity maps, LODs,
trunk collision and the game's own imposters). v2.4 drew a 70-triangle palm whose leaves were a cut-out without an
opacityMap: in the game every leaf was a black square (michi, 2026-12-19: "usa quelle di BeamNG"). Italy's palms are
10-12 m high and the measured ones 3-9 m: they are drawn at h / model height, at least SCALE_MIN.
vanilla_palms_step turns the drawn palms of a built level into these (finish step, idempotent).
"""
import glob
import json
import os
import numpy as np
import bng
DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")

NEAR_LAKE = 400.0       # m from the lake shore
MAX_Z = 320.0           # m above sea level (the lake is at 271 m)
HEIGHT = (3.0, 9.0)     # m, measured height of a candidate
MAX_CROWN = 6.0         # m, measured crown diameter of a candidate
SHARE = 0.25            # of the candidates
SEED = 53
I = "/levels/italy/art/shapes/trees/trees_italy/"
MODELS = [I + "fanpalm_short.dae", I + "italy_palm_1_short.dae"]
MODEL_H = {I + "fanpalm_short.dae": 10.61, I + "italy_palm_1_short.dae": 11.66}   # top - max(bottom, -0.5), as vegetation
SCALE_MIN = 0.42        # a fan palm drawn smaller has fronds like a shrub's leaves
OLD = "palm_trachycarpus"   # the palm drawn up to v3.3
OLD_H = 4.6449              # its height at scale 1


def materials():
    """Definitions of the palm's materials (Italy's; a level must carry the materials of the shapes it uses)."""
    return json.load(open(os.path.join(DATI, "palm_materials.json")))


def add_materials(path):
    """Add the palm materials to a materials.json (those already defined there stay as they are)."""
    d = json.load(open(path)) if os.path.exists(path) else {}
    new = {k: v for k, v in materials().items() if k not in d}
    if new:
        d.update(new)
        tmp = path + ".tmp"
        json.dump(d, open(tmp, "w"), indent=1)
        os.replace(tmp, path)
    return len(new)


def candidates(x, y, z, h, d, lc):
    """Boolean mask of the measured trees that become palms (see the module doc)."""
    import pickle
    import shapely
    from config import WORK
    from landcover import CODE
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    lake = [g for g, _ in av["LCSF"].get("specchio_acqua", []) if g.area > 1e5]
    if not lake:
        return np.zeros(len(x), bool)
    shore = shapely.union_all(lake)
    m = (lc == CODE["giardino"]) & (h >= HEIGHT[0]) & (h <= HEIGHT[1]) & (d <= MAX_CROWN) & (z < MAX_Z)
    idx = np.flatnonzero(m)
    near = shapely.distance(shore, shapely.points(x[idx], y[idx])) < NEAR_LAKE
    idx = idx[near]
    rng = np.random.default_rng(SEED)
    pick = idx[rng.random(len(idx)) < SHARE]
    out = np.zeros(len(x), bool)
    out[pick] = True
    return out


def _place(lvl, spots, seed):
    """Fan palms at [(x, y, z, height)] where no palm stands within 0.5 m yet; returns how many were added."""
    have = []
    for p in MODELS:
        f = os.path.join(lvl, "forest", os.path.basename(p).replace(".dae", ".forest4.json"))
        if os.path.exists(f):
            have += [json.loads(l)["pos"][:2] for l in open(f) if l.strip()]
    have = np.array(have).reshape(-1, 2)
    rng = np.random.default_rng(seed)
    add = {}
    for i, (x, y, z, h) in enumerate(spots):
        if len(have) and np.hypot(*(have - (x, y)).T).min() < 0.5:
            continue
        p = MODELS[i % len(MODELS)]
        t = os.path.splitext(os.path.basename(p))[0]
        yaw = rng.uniform(0, 2 * np.pi)
        add.setdefault(t, []).append({"ctxid": 1, "pos": [round(float(x), 3), round(float(y), 3), round(float(z) - 0.15, 3)],
                                      "rotationMatrix": bng.rot_local_x_to(yaw),
                                      "scale": round(max(h / MODEL_H[p], SCALE_MIN), 4), "type": t})
    for t, lst in add.items():
        f = os.path.join(lvl, "forest", f"{t}.forest4.json")
        with open(f, "a") as fo:
            for it in lst:
                fo.write(json.dumps(it, separators=(",", ":")) + "\n")
    md = os.path.join(lvl, "art", "forest", "managedItemData.json")
    managed = json.load(open(md))
    changed = False
    for p in MODELS:
        t = os.path.splitext(os.path.basename(p))[0]
        if t in add and t not in managed:
            managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(),
                          "radius": 0.5, "shapeFile": p}
            changed = True
    if changed:
        json.dump(managed, open(md + ".tmp", "w"), indent=1)
        os.replace(md + ".tmp", md)
    if add:
        add_materials(os.path.join(lvl, "art", "forest", "main.materials.json"))
    return sum(len(v) for v in add.values())


def _hide(mat_file, names, tex_dir_rel):
    """Make the drawn palms' materials invisible (cut-outs with a clear opacity map): the shapes of a built level
    are .cdae, so the triangles stay (their collision too, where the new palm's trunk stands anyway)."""
    d = json.load(open(mat_file))
    lvl_dir = os.path.dirname(mat_file)
    png = "t_hidden_o.data.png"
    n = 0
    for k in names:
        m = d.get(k)
        if not m:
            continue
        st = m.setdefault("Stages", [{}])[0]
        if st.get("opacityMap", "").endswith(png):
            continue
        st["opacityMap"] = f"{tex_dir_rel}/{png}"
        m["alphaTest"], m["alphaRef"] = True, 128
        n += 1
    if n:
        from PIL import Image
        f = os.path.join(lvl_dir, png)
        if os.path.exists(f):
            os.remove(f)
        Image.new("L", (4, 4), 0).save(f)
        json.dump(d, open(mat_file + ".tmp", "w"), indent=1)
        os.replace(mat_file + ".tmp", mat_file)
    return n


def hand_made(root):
    """The palms of the hand-made buildings that were drawn as meshes (Albergo Gardenia): fan palms instead."""
    out = {}
    import gardenia_caslano as gc
    lvl = os.path.join(root, "levels", gc.LEVEL_NAME)
    mf = os.path.join(lvl, "art", "shapes", gc.GROUP, f"{gc.GROUP}.materials.json")
    if os.path.exists(mf):
        out["gardenia_palms_added"] = _place(lvl, gc.palm_spots(root), SEED + 11)
        out["gardenia_materials_hidden"] = _hide(mf, gc.DRAWN_PALM_MATERIALS,
                                                 f"/levels/{gc.LEVEL_NAME}/art/shapes/{gc.GROUP}")
    return out


def vanilla_palms_step(root, report=None):
    """Finish step: the drawn palms of a built level (v2.4 to v3.3) become Italy's fan palms, at the same place,
    yaw and height; the old shape, its textures and materials go. Does nothing where there is no drawn palm."""
    out = {"palms": 0}
    for lvl in glob.glob(os.path.join(root, "levels", "*")):
        ff = os.path.join(lvl, "forest", f"{OLD}.forest4.json")
        if not os.path.exists(ff):
            continue
        name = os.path.basename(lvl)
        items = [json.loads(l) for l in open(ff) if l.strip()]
        rng = np.random.default_rng(SEED + 7)
        new = {}
        for it in items:
            h = float(it["scale"]) * OLD_H
            p = MODELS[int(rng.integers(len(MODELS)))]
            t = os.path.splitext(os.path.basename(p))[0]
            new.setdefault(t, []).append(dict(it, type=t, scale=round(max(h / MODEL_H[p], SCALE_MIN), 4)))
        fdir = os.path.join(lvl, "forest")
        for t, lst in new.items():
            f = os.path.join(fdir, f"{t}.forest4.json")
            old = [json.loads(l) for l in open(f) if l.strip()] if os.path.exists(f) else []
            tmp = f + ".tmp"
            with open(tmp, "w") as fo:
                for it in old + lst:
                    fo.write(json.dumps(it, separators=(",", ":")) + "\n")
            os.replace(tmp, f)
        os.remove(ff)
        md = os.path.join(lvl, "art", "forest", "managedItemData.json")
        managed = json.load(open(md))
        managed.pop(OLD, None)
        for p in MODELS:
            t = os.path.splitext(os.path.basename(p))[0]
            if t in new and t not in managed:
                managed[t] = {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": bng.pid(),
                              "radius": 0.5, "shapeFile": p}
        tmp = md + ".tmp"
        json.dump(managed, open(tmp, "w"), indent=1)
        os.replace(tmp, md)
        out["materials_added"] = add_materials(os.path.join(lvl, "art", "forest", "main.materials.json"))
        gone = []
        d = os.path.join(lvl, "art", "shapes", "trees")
        for f in glob.glob(os.path.join(d, f"{OLD}.*")) + glob.glob(os.path.join(d, "palm_*.png")) + \
                [os.path.join(d, "palm.materials.json")]:
            if os.path.exists(f):
                os.remove(f)
                gone.append(os.path.basename(f))
        out["palms"] += len(items)
        out["by_model"] = {t: len(v) for t, v in new.items()}
        out["files_removed"] = gone
        print(name, "vanilla palms:", out)
    out.update(hand_made(root))
    if report:
        json.dump(out, open(report, "w"), indent=1)
    return out


if __name__ == "__main__":
    import sys
    print(vanilla_palms_step(sys.argv[1]))
