"""Stable identifiers of what stands in the finished Ticino level.

BeamNG's persistentId is new at every build, so an ID is made from what a thing is and where it stands:

    i:<name>@<x cm>,<y cm>      one thing that can be edited: a forest item (name = forest type), a shape of the game or a
                                light (name = scene group / file name without extension, or the class)
    s:<zone>/<path>             a shape the pipeline made (path after art/shapes/, no extension): many houses or roads merged
                                into one piece. It is seen but cannot be edited
    n:<uuid>                    added by an edit; the uuid is in the edit
    b:<uuid>                    one house (UUID of swissBUILDINGS3D). Reserved: needs the index of the pipeline (README.md)

cm(v) = floor(v * 100 + 0.5) of the BeamNG coordinate as a double. Two things of one name on the same centimetre of a tile are
numbered ~2, ~3 in the order of (z, yaw). A thing an edit moved keeps its first ID: the level's shared_edits.json maps the
ID made from the new place to the old one (alias).
"""
import math
import re

from .turn import row_yaw

INST = re.compile(r"^i:(?P<name>.+)@(?P<x>-?\d+),(?P<y>-?\d+)(?:~(?P<n>\d+))?$")
NEW = re.compile(r"^n:[0-9a-f-]{8,36}$")
# shapes of the pipeline used by several objects: models, not merged pieces of the map
MODELS = ("props/radars/",)
# ground cover: placed by the million by the pipeline, not worth an ID (far_tree_* are real trees, a lighter shape away from the roads)
COVER = ("edge_", "skin_")
_OWN = re.compile(r"^/levels/ticino/z/([^/]+)/(?:art/shapes/)?(.+?)(?:\.c?dae)?$", re.I)


def cm(v):
    return int(math.floor(float(v) * 100 + 0.5))


def is_cover(forest_type):
    return forest_type.startswith(COVER)


def editable(id_):
    return id_[:2] in ("i:", "n:")


def tree_key(name, row):
    """(base ID, order among equals) of a forest row [type, x, y, z, yaw, scale, ...]."""
    return f"i:{name}@{cm(row[1])},{cm(row[2])}", (row[3], row_yaw(row))


def object_key(e):
    """(base ID, order among equals) of an entry of tiles/o_*.json."""
    shape = str(e.get("shapeName", ""))
    m = _OWN.match(shape)
    p = e["p"]
    order = (p[2], str(e.get("q")))
    if m and not m.group(2).startswith(MODELS):
        return f"s:{m.group(1)}/{m.group(2)}", order
    stem = m.group(2).rsplit("/", 1)[-1] if m else shape.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return f"i:{e.get('g', '')}/{stem or e['class']}@{cm(p[0])},{cm(p[1])}", order


def number(keys):
    """The IDs of one tile's things from their [(base ID, order)], in the same order as given."""
    first, many = {}, {}
    for i, (base, _) in enumerate(keys):
        if base in first:
            many.setdefault(base, [first[base]]).append(i)
        else:
            first[base] = i
    out = [base for base, _ in keys]
    for base, idx in many.items():
        for n, i in enumerate(sorted(idx, key=lambda i: keys[i][1])):
            if n:
                out[i] = f"{base}~{n + 1}"
    return out


def tree_ids(rows, types, alias=None, cover=False):
    """The IDs of a trees tile's rows, None for ground cover (unless cover). alias: the tile's part of shared_edits.json."""
    idx = [i for i, r in enumerate(rows) if cover or not is_cover(types[r[0]])]
    out = [None] * len(rows)
    for i, id_ in zip(idx, number([tree_key(types[rows[i][0]], rows[i]) for i in idx])):
        out[i] = (alias or {}).get(id_, id_)
    return out


def object_ids(entries, alias=None):
    """The IDs of an objects tile's entries."""
    return [(alias or {}).get(i, i) for i in number([object_key(e) for e in entries])]


def parse(id_):
    """(name, x, y) in metres of an i: ID, or None."""
    m = INST.match(id_)
    return (m["name"], int(m["x"]) / 100, int(m["y"]) / 100) if m else None
