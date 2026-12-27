"""Portals of the Ticino zones that stood on other roads (2026-12-26)."""
import numpy as np
import pytest
import tunnels


def outside(lines):
    """tunnels.Outside of [(class, separated, points, width)], points every 2 m."""
    segs, st = [], {k: [] for k in ("x", "y", "z_tlm", "seg", "width")}
    for k, (cls, sep, a, b, w) in enumerate(lines):
        n = max(int(np.hypot(*(np.subtract(b, a)[:2])) / 2), 1) + 1
        P = np.linspace(a, b, n)
        segs.append({"kind": "road", "class": cls, "separated": sep})
        for name, v in zip(st, (P[:, 0], P[:, 1], P[:, 2], np.full(n, k), np.full(n, w))):
            st[name].append(v)
    return tunnels.Outside(segs, {k: np.concatenate(v) for k, v in st.items()})


@pytest.fixture
def tube():
    """40 m along x, its first portal at the origin, looking to -x."""
    return tunnels.Tube("road", {"OBJEKTART": "4m Strasse"}, [[0, 0, 100.0], [20, 0, 100], [40, 0, 100]])


def test_a_two_way_tube_starts_between_the_lines_of_its_lanes():
    lanes = outside([("Autostrasse", True, (0, 2.8, 100), (-30, 2.8, 100), 11.0), ("Autostrasse", True, (-30, -2.2, 100), (0, -2.2, 100), 7.0)])
    p, t = np.array([0.0, 0, 100]), np.array([-1.0, 0])
    move, w = lanes(p, t, False)
    assert np.allclose(move, [0, 0.3]) and w == pytest.approx(14.0)
    assert np.allclose(lanes(p, t)[0], [0, -2.2])                                # a one-way tube: its own lane


def test_a_portal_on_a_street_goes_back(tube):
    street = ("4m Strasse", False, (0, -30, 100), (0, 30, 100), 5.0)
    off = tube.trim(outside([street, ("3m Strasse", False, (-30, 0, 100), (0, 0, 100), 3.2)]))
    assert off == [6.0, 0.0] and tube.P[0, 0] == pytest.approx(6.0, abs=0.01) and tube.s[0] == 0 and tube.length == pytest.approx(34.0, abs=0.01)
    assert tube.P[0, 0] - tunnels.PORTAL_OUT - tunnels.HEAD >= 2.49              # the headwall is off the street
    assert len(tube.s) == len(tube.P) == len(tube.half) == len(tube.open_side) == len(tube.floor)


def test_a_portal_stays_where_no_street_crosses(tube):
    link = ("Verbindung", False, (0, -4, 100), (0, 4, 100), 5.0)                 # joins the two lanes of the road itself
    high = ("4m Strasse", False, (0, -30, 106), (0, 30, 106), 5.0)
    assert tube.trim(outside([("4m Strasse", False, (-30, 0, 100), (0, 0, 100), 4.5), link, high])) == [0.0, 0.0]


def test_the_headwall_stays_under_the_road_over_the_portal(tube):
    road = np.column_stack([np.full(61, -2.0), np.arange(-30.0, 31), np.full(61, 106.9), np.full(61, 4.5)])
    tunnels.low_heads([tube], road)
    assert tube.head_up_at[1] == tube.head_up
    top = tube.floor[0] + tube.crown + tube.shell + tube.head_up_at[0] + 0.3
    assert tube.head_up_at[0] == 0.0 or top <= 106.9
    tube.head_up_at = [tube.head_up] * 2
    road[:, 2] = 120.0
    tunnels.low_heads([tube], road)
    assert tube.head_up_at == [tube.head_up] * 2


def test_no_cornice_where_the_road_lies_on_the_slab(tube):
    z = tube.floor[0] + tube.crown + tube.shell + 0.14
    road = np.column_stack([np.full(61, -2.0), np.arange(-30.0, 31), np.full(61, z), np.full(61, 4.5)])
    tunnels.low_heads([tube], road)
    assert tube.no_cornice == [True, False]
    top = tunnels.headwall(tube, 0, 1)[:, :, 2].max()
    assert tube.floor[0] + tube.crown <= top < z


def test_the_headwall_ends_at_the_road_beside_the_portal(tube):
    tube.live = [True, True]
    x = np.arange(-20.0, 3.0)
    z = np.full(len(x), tube.floor[0])
    beside = np.column_stack([x, np.full(len(x), tube.hw + 3.0), z, np.full(len(x), 4.0)])
    own = np.column_stack([x, np.zeros(len(x)), z, np.full(len(x), 5.0)])
    tunnels.heads_beside_roads([tube], np.concatenate([beside, own]))
    sides = sorted((v for v in tube.head_w[0].values() if v is not None))
    assert sides == [pytest.approx(tube.hw + 1.0)] and tube.head_w[1] == {1: None, -1: None}


def test_no_box_across_a_street_at_the_height_of_its_floor(tube):
    # Contone, ti_1_2 4088, 17714: the ramps were paved at the height of the Cantonale, the box stood across it
    across = lambda z: np.column_stack([np.full(61, 20.0), np.arange(-30.0, 31) + 0.3, np.full(61, z), np.full(61, 12.3)])
    assert tunnels.street_through(tube, across(tube.floor[0] + 0.8)) == pytest.approx(0.8, abs=0.05)
    assert tunnels.street_through(tube, across(tube.floor[0] + 3.0)) is None
    along = np.column_stack([np.arange(-30.0, 31), np.full(61, 0.1), np.full(61, tube.floor[0]), np.full(61, 4.0)])
    assert tunnels.street_through(tube, along) is None


def test_a_side_road_opens_into_the_gallery():
    a = tunnels.Tube("road", {"OBJEKTART": "6m Strasse"}, [[-60, 0, 100.0], [60, 0, 100]], group=0)
    b = tunnels.Tube("road", {"OBJEKTART": "3m Strasse"}, [[1, 2.5, 99.6], [1, 40, 98]], group=1)
    far = tunnels.Tube("road", {"OBJEKTART": "3m Strasse"}, [[30, 2.5, 92.0], [30, 40, 92]], group=2)       # passes under it
    assert tunnels.branches([a, b, far]) == 1
    assert b.joined == [True, False] and b.group == 0 and far.group == 2 and a.joined == [False, False]


def test_the_carriageway_goes_on_over_the_mouth_of_a_branch(monkeypatch):
    import road_mesh
    monkeypatch.setattr(tunnels, "ZONE", {"name": "test"})
    a = tunnels.Tube("road", {"OBJEKTART": "6m Strasse"}, [[-40, 0, 100.0], [40, 0, 100]], group=0)
    b = tunnels.Tube("road", {"OBJEKTART": "4m Strasse"}, [[0, 0, 99.8], [1, 9, 99.3]], (True, False), 0)
    tubes, mats = [a, b], tunnels.materials()
    a.live, b.live = [True, True], [False, True]
    parts = [tunnels.build_tube(t, mats) for t in tubes]
    for t, p in zip(tubes, parts):
        tunnels.open_junction(t, p, tubes)
    s = road_mesh.TriSurface(np.concatenate([p["mp_road_asphalt"] for p in parts]))
    x = np.arange(-20, 20, 0.25)
    for y in (-2.0, 0.0, 2.0):
        z = s.height(x, np.full(len(x), y), mode="near", zhint=np.full(len(x), 100.0))
        assert np.all(np.abs(z - 100.0) < 0.3)


def test_where_two_tubes_part_there_is_floor_and_wall_everywhere(monkeypatch):
    import road_mesh
    monkeypatch.setattr(tunnels, "ZONE", {"name": "test"})
    a = tunnels.Tube("road", {"OBJEKTART": "8m Strasse"}, [[-80, 0, 100.0], [80, 0, 100]], group=0)
    b = tunnels.Tube("road", {"OBJEKTART": "8m Strasse"}, [[0, 1, 100.0], [70, 15, 100]], (True, False), 0)
    tubes, mats = [a, b], tunnels.materials()
    a.live, b.live = [True, True], [False, True]
    parts = [tunnels.build_tube(t, mats) for t in tubes]
    for t, p in zip(tubes, parts):
        tunnels.open_junction(t, p, tubes)
    floor = road_mesh.TriSurface(np.concatenate([p[m] for p in parts for m in ("mp_road_asphalt", "mp_tunnel_walk") if m in p]))
    x, y = (v.ravel() for v in np.meshgrid(np.arange(2, 60, 0.5), np.arange(-3, 14, 0.5)))
    p = np.column_stack([x, y, np.full(len(x), 101.0)])
    k = tunnels.inside_inner(a, p) | tunnels.inside_inner(b, p)
    z = floor.height(x[k], y[k], mode="near", zhint=np.full(k.sum(), 100.0))
    assert k.sum() > 1000 and np.isfinite(z).all() and np.abs(z - 100).max() < 0.2
    # nothing of either tube stands on the lanes of the other
    for t, other in ((a, parts[1]), (b, parts[0])):
        for m in ("mp_tunnel_wall", "mp_tunnel_panel"):
            c = other[m].mean(1)
            assert not tunnels.inside_inner(t, c, 0.45, 0.05).any(), m


def test_the_edge_of_a_road_beside_the_portal_leans_on_the_shell(tube):
    # Furka, ti_m2_9 -16338, 73830: a triangle of the main road had one corner in the gallery's wall and was taken out whole
    y = np.array([0.0, tube.hw - 0.1, (tube.hw + tube.hw_out) / 2])
    P = np.column_stack([np.full(3, 20.0), y, np.full(3, 100.5)])
    assert tunnels.in_volume(tube, P, front=False).tolist() == [True, True, True]
    assert tunnels.in_volume(tube, P, front=False, clear=True).tolist() == [True, True, False]
    assert not tunnels.in_volume(tube, P + [0, 0, tube.crown], front=False, clear=True).any()     # a road on the slab


def test_the_headwall_of_a_railway_ends_at_its_shell_under_a_road_higher_up(tube):
    # the hairpin of the Furka pass over the mouth of the railway tunnel, ti_m5_8 -40448, 62297
    tube.live = [True, True]
    x = np.arange(-20.0, 3.0)
    road = np.column_stack([x, np.full(len(x), tube.hw + 2.0), np.full(len(x), tube.floor[0] + 4.5), np.full(len(x), 7.5)])
    tunnels.heads_beside_roads([tube], road)
    assert [v for v in tube.head_w[0].values() if v is not None] == [pytest.approx(tube.hw_out)]
    tube.head_w = [{1: None, -1: None}, {1: None, -1: None}]
    tunnels.heads_beside_roads([tube], road + [0, 0, 10, 0])                      # far over it
    assert tube.head_w[0] == {1: None, -1: None}
