"""rampe_lugano.py: the car park under Piazza Castello can be driven through, the closed ramps stay out of the lane."""
import json
import os

import numpy as np
import shapely

import area
import config
import lugano_casino as lc
import passaggi as pa
import rampe_lugano as ra
import zone_steps

HERE = os.path.dirname(os.path.abspath(ra.__file__))


def test_the_way_through_is_whole_and_not_steep():
    p = ra.Rampe()
    seams = 0
    for k, a, b, j in pa.edges(p.cells):
        if j is not None:
            for q in (a, b):
                assert abs(float(p.cells[k].z(*q)) - float(p.cells[j].z(*q))) < 0.03, q
            seams += 1
    assert seams >= 2 * (len(p.cells) - 1)                                   # one chain: ramp, storey, straight, spiral
    steep = lambda a, b, L: (b - a) / L
    assert steep(p.FLOOR, p.TOP_W, 31.0) < 0.12
    assert steep(p.FLOOR, p.TOP_E, p.C[0] - p.HALL[2] + np.pi * p.MID) < 0.12


def test_a_car_fits_under_every_ceiling():
    p = ra.Rampe()
    for c in p.cells:
        if not c.open:
            P = np.array(c.poly.exterior.coords)
            assert (c.top(P[:, 0], P[:, 1]) - c.z(P[:, 0], P[:, 1])).min() > 2.2


def test_the_ramps_come_out_flush_with_the_square():
    p = ra.Rampe()
    top = [c for c in p.cells if c.open]
    assert abs(float(top[0].z(6680.0, 1629.0)) - p.TOP_W) < 1e-6
    x, y = p.C[0], p.C[1] + p.MID
    assert abs(float(top[-1].z(x, y)) - float(p.square(x, y))) < 0.03
    holes = shapely.unary_union([c.poly for c in top])
    for q, _, _ in p.paved:
        assert q.intersection(holes).area < 0.01


def test_the_congress_hall_ends_over_the_storey():
    p = ra.Rampe()
    storey = p.cells[0].poly
    assert lc.STOREY.contains(storey) and p.FLOOR + p.CLEAR < lc.STOREY_TOP < 273.9
    H = [np.array(q[:2]) for q in lc.HALL]
    cut = 0
    for a, b in zip(H, H[1:] + H[:1]):
        feet = lc.wall_feet(a, b)
        assert feet[0][0] == 0.0 and feet[-1][1] == 1.0 and all(x[1] == y[0] for x, y in zip(feet, feet[1:]))
        for s, t, z in feet:
            in_storey = shapely.LineString([a + (b - a) * s, a + (b - a) * t]).intersection(storey).length > 1e-6
            assert not in_storey or z == lc.STOREY_TOP
            cut += in_storey
    assert cut >= 4


def test_nothing_new_in_the_lane():
    p = ra.Rampe()
    lane = shapely.LineString(ra.RIVA[:, :2]).buffer(3.0, cap_style="flat")
    for q, z, _ in p.closed:
        assert q.is_valid and q.intersection(lane).area < 0.01
    for q in p.pillars():
        assert all(not (x0 < q[0] - 0.3 and q[0] + 0.3 < x1 and y0 < q[1] - 0.6 and q[1] + 0.6 < y1) for x0, x1, y0, y1 in p.bays())


def test_only_in_the_zone_of_lugano(monkeypatch):
    for name, n in (("ti_1_0", True), ("ti_1_3", False)):
        z = json.load(open(os.path.join(HERE, "..", "ticino", "zones", "ti", name + ".json"), encoding="utf-8"))
        monkeypatch.setattr(config, "ZONE", z)
        monkeypatch.setattr(area, "ZONE", z)
        assert (zone_steps.skip("rampe_lugano") is None) == n


def test_the_paving_at_the_lights_of_paradiso_reaches_the_carriageway():
    p = ra.Rampe()
    q, z, _ = p.closed[-1]
    assert q.is_valid
    for x, y, h in ra.LIGHTS:
        assert abs(float(z(x, y)) - h - ra.KERB) < 1e-6 and q.distance(shapely.Point(x, y)) < 1e-6
    for x, y in ((5752.0, 108.0), (5757.0, 113.0), (5761.0, 121.0)):                 # in the pit of the picture, and on the old slabs
        assert q.contains(shapely.Point(x, y)) and 282.0 < float(z(x, y)) < 283.3
