"""One kind of tree (2026-12-29, michi: "un solo tipo di albero con lod"): the far trees in the game's own tree models.

Since v2.7 the trees away from the roads were drawn models of ours (far_trees.py: far_broad_*, far_narrow_*, far_fir_*: a mesh of
150-300 triangles within about 12 m, beyond that a picture of it), the ones by the roads the game's (vegetation.py): two kinds of tree side
by side, seen as such from the air, on foot and at the edge of the woods. Here every far tree becomes one of the game's models, by the rule
of vegetation.build: a model of its kind (broad-leaved, conifer) drawn within SCALE_MIN..SCALE_MAX of its own size, the one whose crown is
closest to the tree's, among the best two at random. The game's models carry their own detail levels down to a picture, made from the same
mesh by the game's authors, so nothing of ours is drawn any more and no file is added: the shapes are named by their path in the game.

The converted trees are a type of their own, far_<model>, with the same shape as <model> and `collidable` off: the far trees never collided
(their models had no collision mesh), and half a million trunks more would go into the static collision. The place, the turn and
the height of every tree stay; one tree stays one item. No crown grows more than WIDER over the old one where a model allows it, so the
clearance of the paths (far_trees.select) holds; run before trees_off_houses, which knows these types (canopy.model_sizes).

What it costs in the game is NOT measured yet: the detail sizes of the game's trees are only in the game's files. Up to v2.2 the woods within
150 m of the roads were as dense in vanilla models and the views of the hairpins were slow (CHANGELOG v2.3).

Idempotent (a second run finds no far_broad_* and the like). Only the forest files, the item types and our old far models change.
    python one_tree.py LEVELROOT [--box x0 y0 x1 y1] [--report x.json]        (--box: only the trees in there, a trial)
"""
import argparse, glob, json, os, re, sys, time, uuid
import numpy as np
import canopy
import far_trees
import vegetation
from config import LEVEL_NAME

OLD = re.compile(r"far_(broad|narrow|fir)_[a-z]$")
PREFIX = "far_"
SEED = 29
SECOND = 0.15            # the second best model is as good within this (vegetation.build)
WIDER = 1.15             # crown of the model / crown of the tree: wider ones only where there is no other


def models(kind):
    """[(name, shape path, height, crown diameter)] of the game's trees of a kind ('broadleaf', 'conifer')."""
    sizes = canopy.model_sizes()
    classes = ("conifer",) if kind == "conifer" else ("deciduous_large", "deciduous_narrow", "deciduous_small")
    out = {}
    for c in classes:
        for p in vegetation.MODELS[c]:
            n = os.path.splitext(os.path.basename(p))[0]
            if n in sizes:
                out[n] = (n, p, sizes[n][0], 2 * sizes[n][1])
    return [out[n] for n in sorted(out)]


def choose(cands, h, d, u):
    """The model (index in cands) of every tree of height h and crown diameter d; u: a random number 0..1 of each."""
    H0 = np.array([c[2] for c in cands])[None]
    s = h[:, None] / H0
    w = np.array([c[3] for c in cands])[None] * s / d[:, None]
    err = np.abs(np.log(w))
    off = np.maximum(np.log(vegetation.SCALE_MIN / s), np.log(s / vegetation.SCALE_MAX))        # over 0: out of the range
    err = err + np.where(w > WIDER, 10.0, 0.0) + np.where(off > 0, 5.0 + 20.0 * off, 0.0)
    order = np.argsort(err, axis=1, kind="stable")[:, :2]
    if order.shape[1] < 2:
        return order[:, 0]
    i = np.arange(len(h))
    two = err[i, order[:, 1]] < err[i, order[:, 0]] + SECOND
    return np.where(two & (u < 0.5), order[:, 1], order[:, 0])


def random01(x, y):
    """A number 0..1 of a place: the same tree gets the same model in every run and in every zone."""
    a = (np.round(x * 100).astype(np.int64) * 73856093) ^ (np.round(y * 100).astype(np.int64) * 19349663) ^ SEED
    a = a & 0xFFFFFFFF
    for _ in range(2):
        a = ((a ^ (a >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    return (a ^ (a >> 16)) / 2.0 ** 32


def item_type(name, path):
    t = PREFIX + name
    return {"name": t, "internalName": t, "class": "TSForestItemData", "persistentId": str(uuid.uuid5(uuid.NAMESPACE_URL, "magliasina/" + t)),
            "radius": 0.5, "collidable": False, "shapeFile": path}


def _put(path, text):
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)                              # the level may be a hard-linked copy


def one_tree_step(root, report=None, box=None):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    fdir = os.path.join(lv, "forest")
    new, left, count = {}, {}, {}
    ratio = []
    for f in sorted(glob.glob(os.path.join(fdir, "far_*.forest4.json"))):
        n = os.path.basename(f)[:-len(".forest4.json")]
        m = OLD.match(n)
        if not m:
            continue
        with open(f, encoding="utf-8") as g:
            items = [json.loads(ln) for ln in g if ln.strip()]
        kind, diam = far_trees.FORMS[m.group(1)]
        cands = models(kind)
        P = np.array([[o["pos"][0], o["pos"][1], float(o.get("scale", 1.0))] for o in items], float).reshape(-1, 3)
        inside = np.ones(len(P), bool)
        if box is not None:
            inside = (P[:, 0] >= box[0]) & (P[:, 1] >= box[1]) & (P[:, 0] < box[2]) & (P[:, 1] < box[3])
        h, d = far_trees.H0 * P[:, 2], diam * P[:, 2]
        k = choose(cands, h, d, random01(P[:, 0], P[:, 1])) if len(P) else np.zeros(0, int)
        rest = []
        for i, o in enumerate(items):
            if not inside[i]:
                rest.append(o)
                continue
            name, path, H, W = cands[k[i]]
            o["type"], o["scale"] = PREFIX + name, round(float(h[i] / H), 4)
            ratio.append(W * o["scale"] / d[i])
            new.setdefault((name, path), []).append(o)
        left[n] = (f, rest)
        count[n] = len(items) - len(rest)
    mf = os.path.join(lv, "art", "forest", "managedItemData.json")
    managed = json.load(open(mf, encoding="utf-8")) if os.path.exists(mf) else {}
    before = dict(managed)

    def text(lst):
        return "".join(json.dumps(o, separators=(",", ":")) + "\n" for o in lst)
    for (name, path), lst in sorted(new.items()):
        f = os.path.join(fdir, PREFIX + name + ".forest4.json")
        have = open(f, encoding="utf-8").read() if os.path.exists(f) else ""
        _put(f, have + text(lst))
        managed[PREFIX + name] = item_type(name, path)
    for n, (f, rest) in left.items():
        if rest:
            _put(f, text(rest))
        else:
            os.remove(f)
    # our own models go with the last of their trees
    gone = [n for n in managed if OLD.match(n) and not os.path.exists(os.path.join(fdir, n + ".forest4.json"))]
    for n in gone:
        del managed[n]
    if managed != before:
        _put(mf, json.dumps(managed, indent=1))
    removed = 0
    if gone and not any(OLD.match(n) for n in managed):
        for f in glob.glob(os.path.join(lv, "art", "shapes", "trees", "far_*")):
            os.remove(f)
            removed += 1
    r = np.array(ratio) if ratio else np.ones(1)
    out = {"trees": int(sum(count.values())), "from": count, "to": {PREFIX + n: len(v) for (n, _), v in sorted(new.items())},
           "crown_ratio": {"median": round(float(np.median(r)), 3), "p99": round(float(np.percentile(r, 99)), 3),
                           "wider": int((r > WIDER + 1e-3).sum())},
           "old_model_files_removed": removed}
    print("one_tree: %d far trees in %d models of the game, crowns %.2f of the old ones (median), %d wider than %.2f, %d old files out (%.0f s)"
          % (out["trees"], len(new), out["crown_ratio"]["median"], out["crown_ratio"]["wider"], WIDER, removed, time.time() - t0), flush=True)
    if report and isinstance(report, (str, os.PathLike)):
        with open(report, "w", encoding="utf-8") as g:
            json.dump(out, g, indent=1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root")
    ap.add_argument("--report")
    ap.add_argument("--box", nargs=4, type=float)
    a = ap.parse_args()
    one_tree_step(a.root, a.report, a.box)
    sys.exit(0)
