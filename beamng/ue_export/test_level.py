"""The split level of the pipeline since v3.5 is put back together (level.py): python -m ue_export.test_level"""
import json
import os
import tempfile

from .level import Level

P = "/levels/magliaso_pura/art/shapes/"


def _write(root, rel, data):
    f = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(data)


def _static(shape, **k):
    return json.dumps({"class": "TSStatic", "shapeName": P + shape, "position": [1, 2, 0], "collisionType": "None", **k})


def main():
    with tempfile.TemporaryDirectory() as d:
        _write(d, "theTerrain.terrain.json", "{}")
        for s in ("roads/a_far", "roads/a_1_near", "roads/a_2_near", "roads/a_col", "roads/b", "roads/c", "roads/c_far"):
            _write(d, f"art/shapes/{s}.cdae", "x")
        _write(d, "main/G/roads/items.level.json", "\n".join([
            _static("roads/a_far.cdae", name="mgs_1"), _static("roads/c_far.cdae", name="mgs_2"),
            _static("roads/a_col.cdae", collisionType="Collision Mesh")]))
        _write(d, "stream/t_0_0.json", json.dumps([
            {"n": "mgs_1", "s": [P + "roads/a_1_near.cdae", P + "roads/a_2_near.cdae"], "p": [1, 2, 0], "f": {"collisionType": "None"}},
            {"n": "mgs_2", "s": P + "roads/c.cdae", "p": [1, 2, 0], "k": [2, 2, 2], "f": {"collisionType": "None"}},
            {"n": None, "s": P + "roads/b.cdae", "p": [5, 5, 0], "f": {"collisionType": "None"}}]))
        _write(d, "stream/index.json", "{}")
        lvl = Level(d)
        got = {os.path.basename(o["shapeName"]): o for o in lvl.objects()}
        assert sorted(got) == ["a.cdae", "b.cdae", "c.cdae"], sorted(got)
        assert got["a.cdae"]["collisionType"] == "Visible Mesh Final"       # its _col twin
        assert got["b.cdae"]["collisionType"] == "None"
        assert all(o["__group"] == "G/roads" for o in got.values())         # b has no far copy: its folder's group
        assert got["c.cdae"]["scale"] == [2, 2, 2]
        a = lvl.shape_file(P + "roads/a.cdae")
        assert [os.path.basename(x) for x in lvl.pieces[a]] == ["a_1_near.cdae", "a_2_near.cdae"]
        assert lvl.shape_file(P + "roads/missing.cdae") is None
    print("ok")


if __name__ == "__main__":
    main()
