"""The finish step shared_edits on a made-up zone of one lamp (what the edits do in detail: shared/tests/test_plain.py)."""
import json
import struct
import sys

import numpy as np

import shared_edits as se

sys.path.insert(0, se.REPO)
from shared import edits  # noqa: E402
from shared.grid import Grid  # noqa: E402

CFG = {"origin_x": 0.0, "origin_y": 0.0, "square": 1.5, "block_samples": 32, "cell_samples": 16, "groups": {}}
PLAN = {"z0": 150.0, "maxHeight": 3500.0, "layers": ["Grass"], "forestTypes": ["tree_oak_large_a"], "zones": ["za"]}


def test_applied_once_then_quiet_and_a_conflict_does_not_stop(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(se, "LEVEL_NAME", "za")
    grid, lv = Grid(CFG, PLAN, {"za": [0, 0, 1]}), tmp_path / "levels" / "za"
    (lv / "main" / "MissionGroup").mkdir(parents=True), (lv / "forest").mkdir()
    (lv / "main" / "MissionGroup" / "items.level.json").write_text(json.dumps(
        {"class": "TerrainBlock", "position": [0, 0, 200.0], "maxHeight": 1000.0, "terrainFile": "/levels/za/theTerrain.ter"}) + "\n")
    row = {"type": "tree_oak_large_a", "pos": [10.0, 10.0, 300.0], "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1], "scale": 1.0}
    f = lv / "forest" / "tree_oak_large_a.forest4.json"
    f.write_text(json.dumps(row) + "\n")
    (lv / "theTerrain.terrain.json").write_text(json.dumps({"size": 32, "materials": ["Grass"]}))
    (lv / "theTerrain.ter").write_bytes(struct.pack("<BI", 9, 32) + np.full(1024, 9000, "<u2").tobytes() + bytes(1024))
    shared = tmp_path / "shared"
    st = {"asset": "tree_oak_large_a", "kind": "tree", "p": [10.0, 10.0, 300.0], "q": [0, 0, 0, 1], "s": 1.0}
    e = edits.new("za", (0, 0), "object", "michi", "v1", target="i:tree_oak_large_a@1000,1000", before=st,
                  after=dict(st, p=[12.0, 10.0, 300.0]))
    edits.save(str(shared), e)
    rep = se.shared_edits_step(str(tmp_path), str(tmp_path / "r.json"), str(shared), grid)
    assert rep["applied"] == [e["id"]] and sorted(rep["files"]) == ["forest/tree_oak_large_a.forest4.json", "shared_edits.json"]
    assert json.loads(f.read_text())["pos"] == [12.0, 10.0, 300.0]
    assert se.shared_edits_step(str(tmp_path), None, str(shared), grid)["files"] == []
    (lv / "shared_edits.json").unlink()
    f.write_text(json.dumps(dict(row, scale=2.0)) + "\n")
    rep = se.shared_edits_step(str(tmp_path), None, str(shared), grid)
    assert len(rep["conflicts"]) == 1 and rep["files"] == [] and "::warning::" in capsys.readouterr().out
    next(shared.glob("edits/za/*.json")).write_text("{")
    assert len(se.shared_edits_step(str(tmp_path), None, str(shared), grid)["broken"]) == 1
