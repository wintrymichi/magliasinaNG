"""The shared edits: one small JSON file per change, shared/edits/<zone>/<id>.json (format: README.md, schema/edit.schema.json).

An edit says what one thing was (`before`) and what it becomes (`after`). before null: added; after null: deleted. All numbers
are BeamNG's: metres, z up, the true local-to-world quaternion [x, y, z, w].
"""
import datetime
import glob
import hashlib
import json
import math
import os
import re
import uuid

import numpy as np

from . import ids, turn

SCHEMA = 1
TYPES = ("object", "terrain", "data", "note")
DATA_KINDS = ("spawn", "race", "sign", "light")
MODEL = "model:"                                # asset of a new building: model:<file in shared/models>
STATE = {"asset", "kind", "p", "q", "s", "fields", "sha256", "materials", "group"}
TOP = {"schema", "id", "zone", "tile", "type", "target", "before", "after", "linked", "terrain", "data", "note", "map_version",
       "author", "created", "origin", "comment"}
_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_FILE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*\.glb$")
MAX_SAMPLES = 256 * 256                         # one edit never holds a whole heightmap


class EditError(ValueError):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def after(edits):
    """A time for a new edit: now, but later than every edit there is (the clock of another PC may be ahead)."""
    last = max((order(e)[0] for e in edits), default=0.0) + 0.001
    return max(now(), datetime.datetime.fromtimestamp(last, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))


def new(zone, tile, type_, author, map_version, origin="godot", **kw):
    return {"schema": SCHEMA, "id": str(uuid.uuid4()), "zone": zone, "tile": list(tile), "type": type_, "author": author,
            "created": now(), "map_version": map_version, "origin": origin, **kw}


# ------------------------------------------------------------------ checks
def _num(v, n, what):
    ok = isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                     and math.isfinite(x) for x in v)
    if not ok:
        raise EditError(f"{what}: {n} finite numbers wanted, got {v!r}")


def check_state(st, what, grid, zone):
    if not isinstance(st, dict):
        raise EditError(f"{what}: an object or null wanted")
    if set(st) - STATE:
        raise EditError(f"{what}: unknown fields {sorted(set(st) - STATE)}")
    asset = st.get("asset")
    if not isinstance(asset, str) or not asset:
        raise EditError(f"{what}: no asset")
    if st.get("kind") not in ("tree", "object"):
        raise EditError(f"{what}: kind must be tree or object")
    _num(st.get("p"), 3, what + ".p")
    if "q" in st:
        _num(st["q"], 4, what + ".q")
        turn.norm(st["q"])
    s = st.get("s", 1)
    if isinstance(s, list) and st["kind"] == "object":
        _num(s, 3, what + ".s")
    else:
        _num([s], 1, what + ".s")
    if min(s if isinstance(s, list) else [s]) <= 0:
        raise EditError(f"{what}.s: must be above 0")
    if st["kind"] == "tree" and asset not in grid.type_index:
        raise EditError(f"{what}: {asset} is not a forest type of the plan")
    if asset.startswith(MODEL):
        if not _FILE.match(asset[len(MODEL):]):
            raise EditError(f"{what}: {asset}: a .glb file name without folders wanted")
        if not re.match(r"^[0-9a-f]{64}$", str(st.get("sha256", ""))):
            raise EditError(f"{what}: a model needs its sha256")
    zone_at = grid.zone_of_tile(*grid.tile_of(*st["p"][:2]))
    if zone_at != zone:
        raise EditError(f"{what}: stands in zone {zone_at}, the edit is of {zone} (delete it there and add it here)")


def check(e, grid, name=None):
    """Raises EditError when the edit is not well formed. name: its file name without .json."""
    if not isinstance(e, dict):
        raise EditError("not a JSON object")
    if e.get("schema") != SCHEMA:
        raise EditError(f"schema {e.get('schema')!r}, this version reads {SCHEMA}")
    if set(e) - TOP:
        raise EditError(f"unknown fields {sorted(set(e) - TOP)}")
    for k in ("id", "zone", "type", "map_version", "author", "created", "origin"):
        if not isinstance(e.get(k), str) or not e[k]:
            raise EditError(f"{k} is missing")
    if not _ID.match(e["id"]) or name is not None and name != e["id"]:
        raise EditError("the id must be a lower case UUID and the file's name")
    if e["type"] not in TYPES:
        raise EditError(f"type {e['type']!r} is none of {', '.join(TYPES)}")
    if e["zone"] not in grid.zones:
        raise EditError(f"zone {e['zone']!r} is not in the plan")
    try:
        datetime.datetime.fromisoformat(e["created"].replace("Z", "+00:00")).utctimetuple()
    except ValueError:
        raise EditError(f"created {e['created']!r} is no ISO date") from None
    t = e.get("tile")
    if not (isinstance(t, list) and len(t) == 2 and all(type(v) is int for v in t)) or grid.zone_of_tile(*t) != e["zone"]:
        raise EditError(f"tile {t!r} is not one of {e['zone']}")
    if e["type"] == "object":
        targets = set()
        for i, c in enumerate(changes(e)):
            what = "edit" if i == 0 else f"linked {i}"
            if not isinstance(c, dict) or not isinstance(c.get("target"), str):
                raise EditError(f"{what}: no target")
            if c["target"] in targets:
                raise EditError(f"{what}: {c['target']} twice")
            targets.add(c["target"])
            b, a = c.get("before"), c.get("after")
            if b is None and a is None:
                raise EditError(f"{what}: before and after are both null")
            if b is None and not ids.NEW.match(c["target"]):
                raise EditError(f"{what}: a new thing needs a target n:<uuid>")
            if not ids.editable(c["target"]):
                raise EditError(f"{what}: {why_not(c['target'])}")
            for k, st in (("before", b), ("after", a)):
                if st is not None:
                    check_state(st, f"{what}.{k}", grid, e["zone"])
            if b and a and b["kind"] != a["kind"]:
                raise EditError(f"{what}: a tree cannot become an object (delete one, add the other)")
    elif e["type"] == "terrain":
        samples(e, grid)
    elif e["type"] == "note":
        n = e.get("note")
        if not isinstance(n, dict) or not str(n.get("text", "")).strip():
            raise EditError("a note needs a text")
        _num(n.get("p"), 3, "note.p")
    else:
        d = e.get("data")
        if not isinstance(d, dict) or d.get("kind") not in DATA_KINDS or not d.get("key") or "before" not in d or "after" not in d:
            raise EditError(f"data needs a kind ({', '.join(DATA_KINDS)}), a key, before and after")


def why_not(target):
    """Why a thing cannot be edited, in the words the editor shows."""
    if target.startswith("s:"):
        return (f"{target} is a piece in which the pipeline merged many houses, roads or walls: it is made from the open data. "
                "Leave a note there instead")
    if target.startswith("b:"):
        return f"{target}: single houses need the index of the pipeline, which does not exist yet. Leave a note there instead"
    return f"{target} is no identifier"


def changes(e):
    """The changes [{target, before, after}] of an object edit: its own, then the linked ones (the light of a lamp)."""
    return [{k: e.get(k) for k in ("target", "before", "after")}, *(e.get("linked") or [])]


def samples(e, grid):
    """{'height': (gx, gy, before, after), 'layer': ...} as int64 arrays of a terrain edit's samples (global numbers)."""
    t, out, total = e.get("terrain"), {}, 0
    if not isinstance(t, dict) or not t or set(t) - {"height", "layer"}:
        raise EditError("terrain needs height and / or layer runs")
    for ch, top in (("height", 65535), ("layer", len(grid.layers) - 1)):
        parts = []
        for r in t.get(ch) or []:
            if not (isinstance(r, list) and len(r) == 4 and all(isinstance(v, list) for v in r[2:]) and len(r[2]) == len(r[3])
                    and r[2] and all(type(v) is int for v in (*r[:2], *r[2], *r[3]))):
                raise EditError(f"terrain.{ch}: a run is [first x, y, [before...], [after...]] in whole numbers")
            n = len(r[2])
            parts.append(np.array([np.arange(r[0], r[0] + n), np.full(n, r[1]), r[2], r[3]], np.int64))
        if not parts:
            continue
        a = np.concatenate(parts, 1)
        total += a.shape[1]
        if a[2:].min() < 0 or a[2:].max() > top:
            raise EditError(f"terrain.{ch}: values must be 0 to {top}" + (" (holes are the pipeline's)" if ch == "layer" else ""))
        if len(np.unique(a[:2], axis=1).T) != a.shape[1]:
            raise EditError(f"terrain.{ch}: a sample twice")
        k = grid.C
        for cx, cy in {(int(x), int(y)) for x, y in zip(a[0] // k, a[1] // k)}:
            if grid.zone_of_tile(cx, cy) != e["zone"]:
                raise EditError(f"terrain.{ch}: samples of tile {cx}_{cy} are not in {e['zone']} (one edit per zone)")
        out[ch] = a
    if not out:
        raise EditError("terrain: no samples")
    if total > MAX_SAMPLES:
        raise EditError(f"terrain: {total} samples, at most {MAX_SAMPLES} an edit")
    return out


def runs(gx, gy, before, after):
    """The runs of a terrain edit from arrays of samples."""
    o = np.lexsort((gx, gy))
    gx, gy, before, after = (np.asarray(v)[o] for v in (gx, gy, before, after))
    cut = np.flatnonzero((np.diff(gx) != 1) | (np.diff(gy) != 0)) + 1
    return [[int(x[0]), int(y[0]), b.tolist(), a.tolist()]
            for x, y, b, a in zip(*(np.split(v, cut) for v in (gx, gy, before, after)))]


# ------------------------------------------------------------------ files
def folder(root):
    return os.path.join(root, "edits")


def path_of(root, e):
    return os.path.join(folder(root), e["zone"], e["id"] + ".json")


def dumps(e):
    """One field a line, the terrain's runs one a line: readable, and small in a git diff."""
    out = []
    for k, v in e.items():
        if k == "terrain":
            chans = ",\n".join(f'  {json.dumps(c)}: [\n   ' + ",\n   ".join(json.dumps(r, separators=(",", ":")) for r in rs)
                               + "\n  ]" for c, rs in v.items())
            out.append(f' "terrain": {{\n{chans}\n }}')
        else:
            out.append(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}")
    return "{\n" + ",\n".join(out) + "\n}\n"


def save(root, e):
    p = path_of(root, e)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(e))
    os.replace(p + ".tmp", p)
    return p


def load(root, grid, zones=None):
    """(edits in the order they were made, [(file, what is wrong)]) of shared/edits/<zone>/*.json."""
    out, bad = [], []
    for p in sorted(glob.glob(os.path.join(folder(root), "*", "*.json"))):
        zone, name = os.path.basename(os.path.dirname(p)), os.path.basename(p)[:-5]
        if zone == "archive" or zones is not None and zone not in zones:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                e = json.load(f)
            check(e, grid, name)
            if e["zone"] != zone:
                raise EditError(f"of zone {e['zone']} in the folder of {zone}")
            check_models(e, root)
            out.append(e)
        except (ValueError, KeyError, TypeError) as x:
            bad.append((os.path.relpath(p, root).replace(os.sep, "/"), str(x)))
    return sorted(out, key=order), bad


def archived(root):
    return {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(folder(root), "archive", "*", "*.json"))}


def order(e):
    return datetime.datetime.fromisoformat(e["created"].replace("Z", "+00:00")).timestamp(), e["id"]


def check_models(e, root):
    if e["type"] != "object":
        return
    st = e.get("after")
    if st and st["asset"].startswith(MODEL):
        p = os.path.join(root, "models", st["asset"][len(MODEL):])
        if not os.path.exists(p):
            raise EditError(f"shared/models/{os.path.basename(p)} is missing")
        with open(p, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != st["sha256"]:
                raise EditError(f"shared/models/{os.path.basename(p)} is not the file the edit was made with")


def digest(e):
    """The hash of what an edit does (not of its comment or author)."""
    d = {k: e.get(k) for k in ("type", "target", "before", "after", "linked", "terrain", "data")}
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ------------------------------------------------------------------ comparing states
POS_TOL, ANG_TOL, SCALE_TOL = 0.05, 0.3, 0.005      # metres, degrees, share: the rounding of the level's files and one height step


def _s3(s):
    return [float(v) for v in s] if isinstance(s, list) else [float(s)] * 3


def distance(a, b):
    """How far the map's state a is from an edit's state b: 0 for equal, None when they are not the same thing in the same
    place (or one is None and the other not). An edit may leave fields out; the ones it names must be the map's."""
    if a is None or b is None:
        return 0.0 if a is b else None
    if a["asset"] != b["asset"] or not b.get("sha256", "").startswith(a.get("sha256", "")):     # (the level keeps 8 digits of it)
        return None
    d = math.dist(a["p"], b["p"])
    r = turn.angle(a.get("q", [0, 0, 0, 1]), b.get("q", [0, 0, 0, 1]))
    s = max(abs(x / y - 1) for x, y in zip(_s3(a.get("s", 1)), _s3(b.get("s", 1))))
    have = a.get("fields") or {}
    if d > POS_TOL or r > ANG_TOL or s > SCALE_TOL or any(have.get(k) != v for k, v in (b.get("fields") or {}).items()):
        return None
    return d + r / 100 + s
