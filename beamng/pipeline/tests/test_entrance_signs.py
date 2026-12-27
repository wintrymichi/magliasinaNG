"""entrance_signs.py: where a motorway ramp leads, what stands before it, and on which of two crossing roads a sign stands. A road goes
north; at y = 0 a ramp leaves it to the right and forks into the two directions of an A2 that crosses at y = 300."""
import numpy as np
import pytest
import shapely

import entrance_signs as es


def way(i, nodes, pts, **tags):
    xy = np.array(pts, float)
    return {"id": i, "nodes": list(nodes), "xy": xy, "line": shapely.LineString(xy), "tags": tags}


def junction(dest=("Milano;Chiasso", "Bellinzona"), before=None):
    link = dict(highway="motorway_link", oneway="yes")
    d = [dict(destination=v) if v else {} for v in dest]
    return [way(1, [1, 2], [(0, -300), (0, 0)], highway="primary"),
            way(2, [2, 3], [(0, 0), (0, 200)], highway="primary"),
            way(3, [2, 4], [(0, 0), (60, 60)], **link, **({"destination": before} if before else {})),
            way(4, [4, 5], [(60, 60), (150, 290)], **link, **d[0]),
            way(5, [4, 6], [(60, 60), (20, 200)], **link, **d[1]),
            way(6, [6, 7], [(20, 200), (-150, 310)], **link),
            way(7, [8, 5, 9], [(-500, 290), (150, 290), (900, 290)], highway="motorway", oneway="yes", ref="A2"),
            way(8, [10, 7, 11], [(900, 310), (-150, 310), (-900, 310)], highway="motorway", oneway="yes", ref="A2")]


def test_a_ramp_leads_where_its_two_ways_say():
    net = es.Net(junction())
    assert [(n, b) for n, b, _ in net.entrances()] == [(2, 4)]
    todo, rows = es.plan(net)
    assert sorted(rows[0]["to"]) == [("A2", ["Bellinzona"]), ("A2", ["Milano", "Chiasso"])]
    assert len(todo["forks"]) == 1
    left, right = todo["forks"][0]["ways"]
    assert left[1] == ["Bellinzona"] and right[1] == ["Milano", "Chiasso"]


def test_the_board_faces_both_approaches_with_its_own_arrow():
    todo, _ = es.plan(es.Net(junction()))
    turn = {o["key"][1]: o["fields"][0]["turn"] for o in todo["boards"]}
    assert turn[1] > es.STRAIGHT                                      # from the south the ramp goes off to the right
    assert 3 not in turn or turn[3] < -es.STRAIGHT                    # from the north to the left (or too sharp to be signed)


def test_a_forbidden_turn_has_no_sign():
    todo, _ = es.plan(es.Net(junction(), {(1, 2): [("no_right_turn", 3)]}))
    assert 1 not in {o["key"][1] for o in todo["boards"]}


def test_a_ramp_for_the_maintenance_has_no_sign():
    ways = junction()
    ways[2]["tags"].update(access="no", motor_vehicle="permit")
    assert es.plan(es.Net(ways))[1] == []


def test_the_sign_before_the_fork_counts_for_a_way_without_one():
    _, rows = es.plan(es.Net(junction(dest=(None, None), before="Lugano")))
    assert {tuple(to) for _, to in rows[0]["to"]} == {("Lugano",)}


def test_names_as_a_sign_has_them():
    assert es.places("MILANO;MILANO;San Gottardo") == ["Milano", "S. Gottardo"]
    assert es.places("a;b;c;d") == ["a", "b", "c"] and es.places(None) == []


class Around:
    """A bridge at 6 m over a road at 0 m (the ground); the bridge's road comes down to the ground at both ends."""

    def __init__(self):
        self.geo, self.z = [], []
        for y in np.arange(-200, 200, 4.0):
            h = 6.0 * min(1.0, max(0.0, (120 - abs(y + 2)) / 80))
            self.geo.append(shapely.box(-4, y, 4, y + 4)), self.z.append((h, h))
        self.geo.append(shapely.box(-90, -12, 90, 12)), self.z.append((0.0, 0.0))
        self.geo, self.z = np.array(self.geo), np.array(self.z)

    def near(self, g, r, kind, lo, hi):
        i = np.flatnonzero(shapely.dwithin(self.geo, g, r)) if kind == "road" else np.zeros(0, int)
        return i[(self.z[i, 1] > lo) & (self.z[i, 0] < hi)]


@pytest.mark.parametrize("path,at_crossing", [([(0, 0), (0, 190)], 6.0), ([(0, -190), (0, 190)], 6.0), ([(0, 0), (80, 0)], 0.0)])
def test_a_road_keeps_its_level_where_two_cross(path, at_crossing):
    site = es.Site(Around(), lambda x, y: 0.0)
    P = np.array(path, float)
    s = float(np.hypot(*P[0]))
    assert site.heights(P)(s) == pytest.approx(at_crossing, abs=0.5)
    assert site.deck((0.0, 0.0), site.heights(P)(s)) == pytest.approx(at_crossing, abs=0.5)


def test_the_pictures():
    f = [{"to": ["Lugano", "S. Gottardo"], "road": "A2", "turn": 45.0}]
    board = es.board_image(f)
    r, g, b = board.convert("RGB").getpixel((board.width - 40, board.height - 30))
    assert g > r + 50 and g > b + 20
    a, b = (np.asarray(es.pointer_image("Chiasso", "A2", right=side).convert("RGB")).astype(int) for side in (True, False))
    assert a.shape == b.shape and (a != b).any()


def test_every_entrance_of_ticino_has_a_destination():
    todo, rows = es.plan(es.Net(*es.load()))
    assert len(rows) > 60 and all(to for r in rows for _, to in r["to"])
    for o in todo["boards"]:
        assert 1 <= len(o["fields"]) and all(f["to"] for f in o["fields"])
