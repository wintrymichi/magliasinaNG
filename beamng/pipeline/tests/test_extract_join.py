"""extract_buildings.join_layers: roofs delivered under another UUID than their walls."""
import numpy as np
import pytest


def rec(uid, x, y, w, walls=False, roofs=False, egid=None):
    quad = lambda z: np.array([[[x, y, z], [x + w, y, z], [x + w, y + w, z]], [[x, y, z], [x + w, y + w, z], [x, y + w, z]]], float)
    side = np.array([[[x, y, 0], [x + w, y, 0], [x + w, y, 6]]], float)
    no = np.zeros((0, 3, 3))
    b = dict(uuid=uid, egid=egid, kind="Gebaeude Einzelhaus", name=None, walls=side if walls else no, roofs=quad(6) if roofs else no,
             floors=quad(0) if walls else no)
    p = np.concatenate([b["walls"], b["roofs"], b["floors"]]).reshape(-1, 3)
    b["bbox"] = [p.min(0).tolist(), p.max(0).tolist()]
    return b


def test_roofs_find_their_walls():
    eb = pytest.importorskip("extract_buildings")
    blds = [rec("a", 0, 0, 10, walls=True), rec("b", 10, 0, 10, walls=True), rec("whole", 40, 0, 10, walls=True, roofs=True),
            rec("ra", -0.5, -0.5, 11, roofs=True), rec("rb", 9.5, -0.5, 11, roofs=True), rec("shelter", 80, 0, 5, roofs=True)]
    out = {b["uuid"]: b for b in eb.join_layers(blds)}
    assert set(out) == {"a", "b", "whole", "shelter"}
    assert out["a"]["uuids"] == ["a", "ra"] and out["b"]["uuids"] == ["b", "rb"] and "uuids" not in out["whole"]
    assert out["a"]["bbox"][1][2] == 6 and len(out["a"]["roofs"]) == 2


def test_an_edition_with_one_uuid_stays_as_it_is():
    eb = pytest.importorskip("extract_buildings")
    blds = [rec("a", 0, 0, 10, walls=True, roofs=True), rec("s", 80, 0, 5, roofs=True)]
    assert eb.join_layers(blds) is blds
