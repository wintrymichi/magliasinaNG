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


class NoPictures:
    """An atlas without pictures (the test machine may lack the fonts)."""

    def uv(self, name):
        return [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


@pytest.mark.parametrize("C", [C for C, _ in st.STATIONS], ids=lambda C: C.NAME)
def test_each_station_can_be_built(C):
    b = C()
    b.m, b.d = st.ck.Mesh(b.F), st.ck.Mesh(b.F)
    b.build(NoPictures(), lambda x, y: b.ZLO + 1.5)
    x0, y0, x1, y1 = b.bounds()
    P = np.array([p for part in b.m.parts.values() for p in part[0]]).reshape(-1, 3)
    assert 8000 * 3 < len(P) < 45000 * 3 and np.isfinite(P).all()
    # platforms reach along the tracks past the outline of what is cut, the walls stay between the cut's heights
    assert P[:, 0].min() > x0 - 400 and P[:, 0].max() < x1 + 400 and P[:, 1].min() > y0 - 400 and P[:, 1].max() < y1 + 400
    assert P[:, 2].min() > b.ZLO - 4 and P[:, 2].max() < b.ZHI + 6
