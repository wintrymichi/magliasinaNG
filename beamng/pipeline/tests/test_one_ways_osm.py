"""ai_roads.both_ways_apart: a road that OpenStreetMap draws as two carriageways and swissTLM3D as one line runs both ways."""
import numpy as np
import shapely

import ai_roads

P = np.array([[0.0, 0], [60, 0]])


def way(a, b, **tags):
    return {"line": shapely.LineString([a, b]), "tags": dict(highway="primary", **tags)}


def test_two_carriageways():
    out, back = way((0, -3), (60, -3), oneway="yes"), way((60, 5), (0, 5), oneway="yes")
    assert ai_roads.both_ways_apart(P, [out, back], 1)
    assert ai_roads.both_ways_apart(P, [out, back], -1)
    assert ai_roads.both_ways_apart(P[::-1], [out, back], 1)


def test_a_real_one_way_stays():
    out = way((0, -3), (60, -3), oneway="yes")
    for other in (way((0, 5), (60, 5), oneway="yes"), way((60, 30), (0, 30), oneway="yes"), way((60, 5), (0, 5)),
                  way((30, 40), (30, 2), oneway="yes"), way((60, 5), (45, 5), oneway="yes")):
        assert not ai_roads.both_ways_apart(P, [out, other], 1)
