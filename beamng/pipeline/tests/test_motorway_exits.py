"""The signs of a motorway exit (motorway.py) and the guard rails beside it (guardrail_mesh.py), on a road drawn here:
a carriageway going north, its asphalt 11 m wide, and a ramp that leaves it to the right at y = 1500."""
import numpy as np
import pytest
import shapely

import guardrail_mesh as gm
import motorway as mw


def quad(x0, y0, x1, y1, z=0.0):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [(a, b, c), (a, c, d)]


def strip(pts, half, z=0.0):
    out = []
    for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
        a, b, c, d = (xa - half, ya, z), (xa + half, ya, z), (xb + half, yb, z), (xb - half, yb, z)
        out += [(a, b, c), (a, c, d)]
    return out


def way(nodes, pts, **tags):
    xy = np.array(pts, float)
    return {"id": nodes[0], "nodes": list(nodes), "xy": xy, "line": shapely.LineString(xy), "tags": {"oneway": "yes", **tags}}


RAMP = [(0, 1500), (4, 1530), (9, 1600), (22, 1700), (40, 1800)]


def ground(x, y):
    return np.zeros(len(np.atleast_1d(x)))


def scene(name="Lugano Nord", dest="Lugano Nord;Ponte Tresa", solid=None):
    """The ramp in three pieces, the first 30 m long, as OSM has them."""
    link = {"highway": "motorway_link"}
    ways = [way([1, 2], [(0, 0), (0, 1500)], highway="motorway", ref="A2", lanes="2"),
            way([2, 3], [(0, 1500), (0, 3000)], highway="motorway", ref="A2", lanes="2"),
            way([2, 10], RAMP[:2], **link, **({"destination": dest} if dest else {})),
            way([10, 11], RAMP[1:3], **link),
            way([11, 13, 12], RAMP[2:], **link)]
    tags = {"highway": "motorway_junction", **({"name": name, "ref": "49"} if name else {})}
    nodes = [{"id": 2, "tags": tags, "x": 0.0, "y": 1500.0}]
    tops = np.array(quad(-5.5, 0, 5.5, 3000) + strip(RAMP, 4.0), float)
    return ways, nodes, mw.Road(tops, ground, solid)


@pytest.fixture
def yard(monkeypatch):
    y = mw.Yard()
    monkeypatch.setattr(y, "picture", lambda key, img, lit=False: key)
    y.plates = []
    plate = y.plate
    monkeypatch.setattr(y, "plate", lambda mat, c, nrm, *a, **k: (y.plates.append((mat, np.array(c), np.array(nrm))), plate(mat, c, nrm, *a, **k)))
    return y


def test_an_exit_has_all_its_signs(yard):
    rep = mw.build(*scene(), yard)
    row = rep["rows"][0]
    assert (row["boards"], row["exit"], row["missing"]) == ([1000, 500], "gantry", [])
    x, y, _ = row["gore"]
    assert 1600 < y < 1800 and 5.5 < x < 40 - 4           # past the first piece of the ramp, between the two roads
    assert rep["gores"] == 1 and rep["no_room"] == 0
    for mat, c, n in yard.plates:                           # the big ones face the traffic that comes
        if mat.startswith(("b_", "x_", "s_")):
            assert n[1] < -0.9, mat
        if mat.startswith("b_"):
            assert c[0] > 5.5, mat                          # on the right of the asphalt


def test_no_gore_sign_where_the_roads_never_part():
    ways, nodes, road = scene()
    road = mw.Road(np.array(quad(-5.5, 0, 60, 3000), float), ground)
    assert mw.nose(road, mw.Ways(ways, nodes), 2, 1) is None


def test_no_gore_sign_in_a_wall():
    ways, nodes, road = scene()
    c = mw.nose(road, mw.Ways(ways, nodes), 2, 1)[0]
    x, y = c
    wall = np.array([[(x, y - 60, 0), (x, y + 200, 0), (x, y + 200, 2)], [(x, y - 60, 0), (x, y + 200, 2), (x, y - 60, 2)]], float)
    hit = mw.nose(mw.Road(road.S.t, ground, wall), mw.Ways(ways, nodes), 2, 1)
    assert hit is None or abs(hit[0][0] - x) > 0.3


def test_a_ramp_without_a_name_says_where_it_leads(yard):
    ways, nodes, road = scene(name=None, dest=None)
    ways.append(way([12, 20], [(40, 1800), (40, 4000)], highway="motorway", ref="A13"))
    rep = mw.build(ways, nodes, road, yard)
    assert rep["rows"][0]["to"] == mw.places_of(mw.LEADS["A13"][1])      # it does not run to the east
    ways.append(way([12, 21], [(40, 1800), (90, 2000)], highway="motorway_link"))       # a fork: not known
    assert mw.Ways(ways, nodes).leads(2) == ([], None)


def test_the_end_of_an_expressway_is_no_exit():
    ways, nodes, _ = scene()
    del ways[1]
    assert mw.Ways(ways, nodes).exits() == []


def test_a_walk_does_not_turn_round_at_a_tunnel_mouth():
    out = way([1, 2], [(0, 0), (0, 100)], highway="motorway")
    back = way([2, 3], [(0, 100), (5, 0)], highway="motorway")
    W = mw.Ways([out, back], [])
    assert W.back(1, 30.0, 60.0) is None and W.walk(0, 90.0, 20.0) is None


def test_over_the_border_is_said(yard, monkeypatch):
    monkeypatch.setattr(mw, "ZONE", {"core_local": [-100, 1600, 100, 3000]})
    ways, nodes, road = scene()
    road = mw.Road(np.array(quad(-5.5, 1480, 5.5, 3000) + strip(RAMP, 4.0), float), ground)
    rep = mw.build(ways, nodes, road, yard)
    row = rep["rows"][0]
    assert row["next_zone"] and row["boards"] == [] and rep["no_room"] == 0
    assert row["missing"] == ["1000 m: over the border of the zone", "500 m: over the border of the zone"]


def test_panels_hang_over_the_own_lanes(yard):
    ways, nodes, _ = scene()
    # both directions on one asphalt 28 m wide, this one on its right half
    road = mw.Road(np.array(quad(-22.0, 0, 5.5, 3000) + strip(RAMP, 4.0), float), ground)
    assert mw.build(ways, nodes, road, yard)["rows"][0]["exit"] == "gantry"
    assert all(c[0] > -6.5 for m, c, _ in yard.plates if m.startswith(("s_", "x_")))


# ------------------------------------------------------------------ guard rails
def test_a_rail_over_a_drop_stands_on_the_asphalt():
    d = np.r_[np.zeros(10), np.full(5, 3.0), np.zeros(10)]
    off = gm.edge_offset(d)
    assert (off[10:15] == gm.MW_ON).all() and off[0] == off[-1] == gm.EDGE_OUT
    assert np.abs(np.diff(off)).max() < 0.4
    assert (gm.edge_offset(np.zeros(6)) == gm.EDGE_OUT).all()


def test_panorama_rails_leave_the_motorway():
    s = np.arange(0, 200, 2.0)
    xy, z, half = np.column_stack([np.zeros(100), s]), np.zeros(100), np.full(100, 5.5)
    line = lambda x, h: {"pts": np.column_stack([np.full(30, x), np.linspace(50, 110, 30), np.full(30, h), np.full(30, .75)]), "side": 1}
    on, bridge, beside = line(0.5, 0.0), line(0.5, 6.0), line(20.0, 0.0)
    out = gm.off_motorways([on, bridge, beside], xy, z, half)
    assert [r["pts"][0, 0] for r in out] == [0.5, 20.0] and out[0]["pts"][0, 2] == 6.0


def test_a_joint_across_a_ramp_is_not_its_edge():
    from road_mesh import TriSurface
    S = TriSurface(np.array(quad(-5, 0, 2, 100) + quad(2.6, 0, 5, 100), float))
    P = np.column_stack([np.zeros(5), np.linspace(20, 80, 5)])
    right = np.tile([1.0, 0.0], (5, 1))
    probe = lambda slit: gm._probe(P, right, np.zeros(5), np.full(5, 3.5), S, slit)[0]
    assert np.allclose(probe(0.0), 2.0, atol=0.26) and np.allclose(probe(gm.MW_SLIT), 5.0, atol=0.26)
