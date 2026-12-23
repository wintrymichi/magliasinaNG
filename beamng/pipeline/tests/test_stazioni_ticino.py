"""stazioni_ticino.py (the five railway stations by hand): where they build, their data and the credits of the photos."""
import json
import os

import numpy as np
import pytest
import shapely

import area
import config
import stazioni_ticino as st
import zone_steps

HERE = os.path.dirname(os.path.abspath(st.__file__))
ZONES = os.path.join(HERE, "..", "ticino", "zones", "ti")
WHERE = {"lugano": "ti_1_0", "bellinzona": "ti_1_3", "locarno": "ti_m1_2", "chiasso": "ti_2_m3", "mendrisio": "ti_1_m2"}


@pytest.fixture
def in_zone(monkeypatch):
    def put(name):
        z = json.load(open(os.path.join(ZONES, name + ".json"), encoding="utf-8")) if name else None
        monkeypatch.setattr(config, "ZONE", z)
        monkeypatch.setattr(area, "ZONE", z)
    return put


def test_nothing_in_the_malcantone(in_zone):
    in_zone(None)
    assert st.here() == [] and st.areas() == []


def test_each_station_builds_in_its_zone(in_zone):
    for name, z in WHERE.items():
        in_zone(z)
        assert name in [C.NAME for C, _ in st.here()], (name, z)
        assert zone_steps.skip("stazioni_ticino") is None
        c = shapely.unary_union(st.areas())
        C = next(C for C, _ in st.STATIONS if C.NAME == name)
        assert c.distance(shapely.Point(*C.CENTRE)) < 40


def test_zone_steps_boxes_are_the_outlines():
    boxes = zone_steps.PLACES["stazioni_ticino"]
    assert len(boxes) == len(st.STATIONS)
    for (C, _), b in zip(st.STATIONS, boxes):
        assert np.abs(np.array(C().bounds()) - b).max() < 1.5, C.NAME


def test_every_photo_has_author_and_licence():
    d = json.load(open(os.path.join(HERE, "..", "dati", "stazioni_ticino_foto.json"), encoding="utf-8"))
    for name in WHERE:
        assert d[name], name
        for p in d[name]:
            assert p["page"].startswith("https://") and p["author"] and p["licence"], p
