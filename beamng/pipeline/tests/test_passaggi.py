"""passaggi.py (the passages for people under the station of Lugano): the pieces fit together and the platforms leave the wells free."""
import json
import os

import numpy as np
import pytest
import shapely

import area
import config
import passaggi as pa
import stazioni_ticino as st

HERE = os.path.dirname(os.path.abspath(pa.__file__))


@pytest.fixture(scope="module")
def place():
    return pa.LuganoSotto()


def test_only_in_the_zone_of_the_station(monkeypatch):
    for name, n in ((None, 0), ("ti_1_0", 1), ("ti_1_3", 0)):
        z = json.load(open(os.path.join(HERE, "..", "ticino", "zones", "ti", name + ".json"), encoding="utf-8")) if name else None
        monkeypatch.setattr(config, "ZONE", z)
        monkeypatch.setattr(area, "ZONE", z)
        assert len(pa.here()) == n, name


def test_the_floors_meet(place):
    """No step at a seam between two pieces, but round the stairs that stand free in the hall."""
    free = shapely.box(-18.7, -0.1, -9.5, 8.7)
    seams = 0
    for k, a, b, j in pa.edges(place.cells):
        if j is None or free.contains(shapely.Point((a + b) / 2)):
            continue
        for p in (a, b):
            dz = abs(float(place.cells[k].z(*p)) - float(place.cells[j].z(*p)))
            assert dz < 0.05, (p, dz)
        seams += 1
    assert seams > 40


def test_one_way_through(place):
    """Two passages, each in one piece from the square of Besso to the town."""
    n = len(place.cells)
    part = list(range(n))

    def find(i):
        while part[i] != i:
            i = part[i]
        return i
    for k, _, _, j in pa.edges(place.cells):
        if j is not None:
            part[find(k)] = find(j)
    assert len({find(i) for i in range(n)}) == 2


def test_room_and_steps(place):
    for c in place.cells:
        P = np.array(c.poly.exterior.coords)
        if c.top is not None:
            assert (c.top(P[:, 0], P[:, 1]) - c.z(P[:, 0], P[:, 1])).min() > 2.0
        if c.steps:
            a, b, _, n = c.steps
            rise = abs(float(c.z(*b)) - float(c.z(*a))) / n
            assert 0.13 < rise < 0.2 and np.hypot(*np.subtract(b, a)) / n > 0.25, (a, b, rise)


def test_the_wells_lie_in_the_platforms(place):
    s = st.Lugano()
    w = pa.wells("lugano")
    assert w.area > 100
    p = shapely.Polygon(s.osm("r8590259"))
    assert w.intersection(shapely.box(-40, 30, 40, 36)).difference(p).area < 0.01        # platforms 2/3
    assert pa.of("bellinzona") is None and pa.wells("bellinzona").is_empty
