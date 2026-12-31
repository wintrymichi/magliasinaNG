import copy
import json
import os

import numpy as np
import pytest

from shared import edits

from test_apply import lamp, moved


def test_saved_and_read_back(level, grid, shared, make):
    id_, st = lamp(level)
    a, b = make(st, moved(st, 1.0), id_), make.ground(np.arange(3, 9), np.full(6, 5), np.arange(6), np.arange(6) + 1)
    pa, pb = edits.save(shared, a), edits.save(shared, b)
    got, bad = edits.load(shared, grid)
    assert got == [a, b] and not bad and json.load(open(pa)) == a
    assert "[3,5,[0,1,2,3,4,5],[1,2,3,4,5,6]]" in open(pb).read()


def bad(e, **kw):
    e = copy.deepcopy(e)
    for k, v in kw.items():
        *path, last = k.split("__")
        d = e
        for p in path:
            d = d[p]
        d[last] = v
    return e


def test_refused(level, grid, make):
    id_, st = lamp(level)
    e = make(st, moved(st, 1.0), id_)
    for kw, why in ((dict(schema=2), "schema"), (dict(id="../x"), "UUID"), (dict(zone="zz"), "not in the plan"), (dict(extra=1), "unknown"),
                    (dict(tile=[9, 9]), "tile"), (dict(created="soon"), "ISO"), (dict(before=None), "n:<uuid>"),
                    (dict(before=None, after=None), "both null"), (dict(target="s:za/buildings/bld"), "Leave a note"),
                    (dict(after__p=[1, 2]), "3 finite"), (dict(after__p=[1, 2, float("nan")]), "3 finite"), (dict(after__s=0), "above 0"),
                    (dict(after__asset="tree_unknown"), "not a forest type"), (dict(after__p=[90.0, 30.0, 1.0]), "stands in zone zb"),
                    (dict(linked=[{"target": id_, "before": st, "after": None}]), "twice")):
        with pytest.raises(edits.EditError, match=why):
            edits.check(bad(e, **kw), grid)
    g = make.ground([3], [5], [10], [20])
    for runs, why in (([[3, 5, [1], [2, 3]]], "a run"), ([[3, 5, [1], [70000]]], "0 to"), ([[3, 5, [1], [2]], [3, 5, [1], [2]]], "twice"),
                      ([[70, 5, [1], [2]]], "one edit per zone"), ([], "no samples")):
        with pytest.raises(edits.EditError, match=why):
            edits.check(bad(g, terrain__height=runs), grid)
    with pytest.raises(edits.EditError, match="holes"):
        edits.check(bad(g, terrain={"layer": [[3, 5, [0], [255]]]}), grid)
    m = make(None, dict(st, asset="tree_oak_large_a"), "n:0123abcd")
    for asset in ("model:../x.glb", "model:a/b.glb", "model:x.dae"):
        with pytest.raises(edits.EditError, match="glb"):
            edits.check(bad(m, after=dict(st, asset=asset, kind="object", sha256="0" * 64)), grid)


def test_the_schema_file_agrees(level, grid, make):
    js = pytest.importorskip("jsonschema")
    schema = json.load(open(os.path.join(os.path.dirname(edits.__file__), "schema", "edit.schema.json")))
    id_, st = lamp(level)
    e, g = make(st, moved(st, 1.0), id_), make.ground([3], [5], [10], [20])
    note = edits.new("za", (0, 0), "note", "michi", "v1", note={"p": [0.0, 30.0, 300.0], "text": "wider road"})
    data = edits.new("za", (0, 0), "data", "michi", "v1", data={"kind": "spawn", "key": "agno", "before": None, "after": {"p": [1, 2, 3]}})
    for x in (e, g, note, data):
        edits.check(x, grid)
        js.validate(x, schema)
    for x in (bad(e, schema=2), bad(e, after__p=[1, 2]), bad(g, terrain__height=[]), bad(note, note={"p": [0, 0, 0]}), bad(e, extra=1)):
        with pytest.raises(js.ValidationError):
            js.validate(x, schema)
