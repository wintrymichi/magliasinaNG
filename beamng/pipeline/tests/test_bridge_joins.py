"""bridges.no_parapet_at_joins and the piers of a bridge over another one."""
import numpy as np
import shapely

import bridges


def deck(x0, z, hw=4.0, kind="road", n=21):
    y = np.linspace(0, 40, n)
    P = np.column_stack([np.full(n, float(x0)), y])
    return dict(s={"kind": kind, "id": 0}, P=P, N=np.tile([1.0, 0.0], (n, 1)), z=np.full(n, float(z)), hw=hw,
                foot=shapely.LineString(P).buffer(hw, cap_style="flat"))


class NoNet:
    ptree = None


def test_no_parapet_where_a_lane_joins():
    a, b, high = deck(0, 10), deck(8.3, 10.1), deck(-6, 15)
    bridges.no_parapet_at_joins([a, b, high], NoNet)
    assert not a["joins"][1].any() and a["joins"][0].all()          # b beside it on the right, the higher one is no neighbour
    assert b["joins"][1].all() and not b["joins"][0].any()
    assert not any(j.any() for j in high["joins"])


def test_below():
    a, b = deck(0, 10), deck(1, 16)
    assert bridges._below(a, b) and not bridges._below(b, a)


def road_deck(x0, z, tlm, hw=3.0, id=0):
    d = deck(x0, z, hw)
    d["s"].update(tlm=tlm, id=id, length=40.0)
    return d


def test_twins_only_at_one_height(monkeypatch):
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    a, low, twin = road_deck(0, 10, "a"), road_deck(10, 5, "low"), road_deck(-10, 10.2, "twin")
    bridges.twin_pairs([a, low, twin])
    assert not a["no_parapet"][0].any() and a["no_parapet"][1].all()     # the deck 5 m lower keeps the parapet
    assert bridges.median_geometry(a, low) is None
    foot = bridges.median_geometry(a, twin)[2]
    lane = road_deck(-5, 7, "lane", hw=1.0)                               # and a lane between the two stays free
    assert foot.area > 150 and bridges.median_geometry(a, twin, [lane["foot"]])[2].intersection(lane["foot"]).area < 0.1


def test_a_deck_raised_to_the_ground_takes_its_line_along(monkeypatch):
    """The bridge at the Brueggwaldbodengalerie (ti_m3_9): its open end went up 2 m to the gallery, the AI road did not."""
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    monkeypatch.setattr(bridges, "load_overrides", lambda: {})
    monkeypatch.setattr(bridges, "survey_decks", lambda *a: [])
    kept = []
    monkeypatch.setattr(bridges, "_keep_heights", lambda z: kept.append(z.copy()))
    n = 21

    class Net:
        ptree = None
        x, y, z, g = np.zeros(n), np.linspace(0, 40, n), np.full(n, 100.0), np.zeros(n)
        nx, ny, w, seg = np.ones(n), np.zeros(n), np.full(n, 6.0), np.zeros(n, int)
        deck_tops = []
        segs = [dict(id=0, tlm="t", bridge=True, kind="road", first=0, n=n, nodes=[0, 1], length=40.0, surface="hard",
                     name="", **{"class": "6m Strasse"}),
                dict(id=1, tlm="u", bridge=False, kind="road", first=0, n=0, nodes=[0, 2], length=9.0)]
    monkeypatch.setattr(bridges, "deck_edges", lambda *a: {})
    ground = lambda x, y: np.where(np.asarray(y, float) > 39, 102.0, 80.0)
    tops = []
    bridges.build(Net, ground, lambda x, y, m, uv, T, kind: tops.append(T) if kind == "top" else None, lambda *a: None,
                  np.arange(-10, 60.0), np.arange(-10, 60.0))
    assert abs(Net.z[-1] - 102.0) < 1e-6 and abs(Net.z[0] - 100.0) < 1e-6 and len(kept) == 1
    top = np.concatenate(tops).reshape(-1, 3)
    assert np.abs(np.interp(top[:, 1], Net.y, Net.z) - top[:, 2]).max() < 0.01


def test_a_bridge_that_ends_at_a_tunnel_meets_its_height():
    # Mergoscia (ti_0_3 -3067, 23918): the ground at the mouth is the hill over the portal, 2.4 m over the road
    P, N, z = np.array([[0.0, y] for y in range(5)]), np.tile([1.0, 0.0], (5, 1)), np.full(5, 620.4)
    ground = lambda x, y: np.where(np.asarray(y, float) > 3.5, 622.8, 620.4)
    s = {"nodes": [0, 1]}
    mouth = np.array([[0.5, 4.5, 620.5]])
    assert np.allclose(bridges.ends_to_ground(P, N, z, s, {0: 2, 1: 1}, ground, mouths=mouth)[2][[0, -1]], [620.4, 620.5])
    far = mouth + [0, 0, 20.0]                          # a tunnel far below is not where this road goes on
    assert bridges.ends_to_ground(P, N, z, s, {0: 2, 1: 1}, ground, mouths=far)[2][-1] > 622.7


def bent(r, tlm):
    a = np.linspace(0, 1.2, 40)
    N = np.column_stack([np.cos(a), np.sin(a)])
    d = road_deck(0, 10, tlm, hw=5.0)
    d.update(P=N * r, N=N, z=np.full(40, 10.0), foot=shapely.LineString(N * r).buffer(5.0, cap_style="flat"))
    return d


def test_the_deck_between_two_bent_twins_stays_between_them(monkeypatch):
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    a, b = bent(200, "a"), bent(212, "b")
    bridges.twin_pairs([a, b])
    foot = bridges.median_geometry(a, b)[2]
    r = np.hypot(*np.array(foot.exterior.coords).T)
    assert foot.area > 0.9 * 2 * 206 * 1.2 and r.min() > 204.5 and r.max() < 207.5


def test_between_a_lane_and_its_slip_road_no_kerb(monkeypatch):
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    for other, up in (("Autobahn", bridges.MEDIAN_KERB), ("Ausfahrt", 0.0)):
        a, b = road_deck(0, 10, "a", hw=4.0), road_deck(12, 10, "b", hw=4.0)
        a["s"]["class"], b["s"]["class"] = "Autobahn", other
        bridges.twin_pairs([a, b])
        top = bridges.median_geometry(a, b)[0]
        assert np.allclose(top[:, :, 2], 10 + up)


def bend(P0, P1, z, hw, id, n=11):
    P = np.linspace(P0, P1, n)
    t = np.subtract(P1, P0) / np.linalg.norm(np.subtract(P1, P0))
    N = np.tile([-t[1], t[0]], (n, 1))
    return dict(s={"kind": "road", "id": id, "tlm": str(id)}, P=P, N=N, z=np.full(n, float(z)), hw=hw, top=np.zeros((0, 3, 3)),
                foot=shapely.LineString(P).buffer(hw, cap_style="flat"))


def test_two_decks_that_follow_one_another_end_on_one_line():
    a, b = bend((0, 0), (20, 0), 10, 12, 1), bend((20, 0), (40, 1), 10, 12, 2)
    assert bridges.one_seam([(d["P"], d["N"], d["s"]) for d in (a, b)]) == 1
    assert np.allclose(a["N"][-1], b["N"][0]) and np.allclose(a["N"][0], [0, 1])
    a, b, link = bend((0, 0), (20, 0), 10, 12, 1), bend((20, 0), (40, 1), 10, 12, 2), bend((20, 0), (20, 20), 10, 4, 3)
    assert bridges.one_seam([(d["P"], d["N"], d["s"]) for d in (link, a, b)]) == 1 and np.allclose(a["N"][-1], b["N"][0])      # a link there too
    c = bend((20, 0), (20, 20), 10, 4, 3)                                 # a street that turns off: as it was
    assert bridges.one_seam([(d["P"], d["N"], d["s"]) for d in (bend((0, 0), (20, 0), 10, 4, 1), c)]) == 0


def test_the_corner_between_two_decks_is_closed():
    """Chiasso Centro: the exit lane leaves the wide deck, its first stations lie on it and have no parapet, 4 m stood open."""
    def ground(x, y):
        return np.zeros(len(x))
    wide, lane = bend((0, 0), (20, 0), 10, 6, 1), bend((18, -4), (40, -7), 10, 3, 2)
    bridges.no_parapet_at_joins([wide, lane], NoNet)
    (top, sides, par), = bridges.corners([wide, lane], ground)
    ends = par.reshape(-1, 3)
    assert abs(ends[:, 2].max() - 10 - bridges.PARAPET) < 1e-6 and ends[:, 1].max() < -5 and 15.9 < ends[:, 0].min() < ends[:, 0].max() < 26
    lane["z"] += 3.0                                                      # a deck higher up is no neighbour
    assert not bridges.corners([wide, lane], ground)


def test_the_outer_side_of_a_ramp_keeps_its_parapet(monkeypatch):
    """The twin of a deck lies on one side of it: near its end the other side was near enough too."""
    monkeypatch.setattr(bridges, "ZONE", {"name": "x"})
    a, twin = road_deck(0, 10, "a", hw=1.0), road_deck(-3, 10, "twin", hw=1.5)
    bridges.twin_pairs([a, twin])
    assert a["no_parapet"][1].all() != a["no_parapet"][0].all()
    assert not (a["no_parapet"][0] & a["no_parapet"][1]).any()
