"""tunnels.passing: a long tunnel is built in the zone it crosses without a portal, and only there."""
import numpy as np

import tunnels

CORE = (0.0, 0.0, 100.0 * 76.8, 100.0 * 76.8)


def row(points, joined=(False, False), group=0):
    return ("road", {}, np.array(points, float), list(joined), group)


def test_passing():
    rows = [
        row([[3000, -4000, 500], [3000, 12000, 500]], group=0),                     # through the zone
        row([[3000, 2000, 500], [3000, 12000, 500]], group=1),                      # one portal in the zone
        row([[3000, -200, 500], [3000, 12000, 500]], group=2),                      # portal in the strip built round it
        row([[9000, -4000, 500], [9000, 12000, 500]], group=3),                     # beside the zone
        row([[4000, -30000, 500], [4000, 27000, 500]], group=4),                    # 57 km
        row([[4000, 3000, 500], [4400, 3000, 500]], joined=(True, True), group=4),  # and a short link of it
        row([[5000, -4000, 500], [5000, 3000, 500]], joined=(False, True), group=5),    # two pieces of one tunnel
        row([[5000, 3000, 500], [5000, 12000, 500]], joined=(True, False), group=5),
    ]
    assert tunnels.passing(rows, CORE) == {0, 6, 7}


def test_a_fork_whose_lanes_start_beside_the_line():
    """The north end of the Gotthard road tunnel: the two lanes start 1.4 and 1.3 m beside the end of the tunnel's line."""
    p = {"OBJEKTART": "Autostrasse"}
    rows = tunnels.chain([("road", p, np.array(q, float)) for q in (
        [[0, 0, 500], [0, 5000, 500]],
        [[-1.4, 5000.1, 500], [-5, 5400, 490]],
        [[1.3, 5000, 500], [5, 5400, 490]])])
    assert sorted(r[3] for r in rows) == [[False, False], [True, False]] and len({r[4] for r in rows}) == 1
    # the lanes of a portal 4.6 m apart stay apart
    rows = tunnels.chain([("road", p, np.array(q, float)) for q in ([[0, 0, 500], [0, 900, 500]], [[4.6, 0, 500], [4.6, 900, 500]])])
    assert [r[3] for r in rows] == [[False, False]] * 2


class Flat:
    """The ground: a road 5 m over the way in its middle."""

    def __init__(self, up=5.0):
        self.up = up

    def sample(self, x, y):
        y = np.asarray(y, float)
        return np.where((y > 12) & (y < 28), 500.0 + self.up, 500.5)


def box(length=40.0, art="3m Strasse", wide=3.6):
    # chain() keeps the cross-section in columns 3 to 5: carriageway, gallery, underpass
    y = np.linspace(0, length, 9)
    Q = np.column_stack([0 * y, y, 0 * y + 500, 0 * y + wide, 0 * y, 0 * y + 1])
    return tunnels.Tube("road", {"OBJEKTART": art}, Q)


def test_an_underpass_stays_under_the_road_over_it():
    tb = box()
    tb.under(Flat())
    assert tb.sticks == 0 and tunnels.BOX_CROWN[0] <= tb.crown <= tunnels.BOX_CROWN[1]
    assert (tb.floor + tb.crown + tb.shell)[len(tb.s) // 2] <= 505.0
    tb = box()
    tb.under(Flat(3.0))                                     # too low: it dips, its ends stay
    assert tb.sticks <= tunnels.BOX_STICKS and tb.floor[len(tb.s) // 2] < 500.0 and tb.floor[0] == tb.floor[-1] == 500.0
    tb = box(30.0)                                          # and here its ends are too near
    tb.under(Flat(1.8))
    assert tb.sticks > tunnels.BOX_STICKS
    # the road over it stands on a bridge, the ground lies on the floor (Morcote): it is the road that says how high
    road = np.column_stack([np.arange(-20.0, 21.0), np.full(41, tb.P[len(tb.s) // 2, 1]), np.full(41, 503.3), np.full(41, 6.8)])
    high, low = box(10.0), box(10.0)
    road[:, 1] = high.P[len(high.s) // 2, 1]
    high.under(Flat(0.0))
    low.under(Flat(0.0), road)
    assert high.crown > 4.5 and 500.0 + low.crown + low.shell <= 503.3


def test_a_street_gets_a_lower_underpass_before_none():
    way, street, lorry = box(30.0), box(30.0, "4m Strasse", 4.4), box(26.0, "6m Strasse", 7.0)
    way.under(Flat(2.4))
    street.under(Flat(2.6))
    lorry.under(Flat(4.8))
    assert way.sticks > tunnels.BOX_STICKS and way.crown == tunnels.BOX_CROWN[0]
    assert street.sticks <= tunnels.BOX_STICKS and street.crown >= tunnels.BOX_LOW - 0.01
    assert lorry.sticks <= tunnels.BOX_STICKS and lorry.crown > 3.0      # no lower than it has to be
    grade = np.abs(np.diff(street.floor) / np.diff(street.s)).max()
    assert grade <= tunnels.BOX_SINK_LOW + 0.01


def test_two_boxes_side_by_side_leave_each_other_room():
    road, way = box(20.0, "6m Strasse", 7.0), box(20.0, "4m Strasse", 4.6)
    way.P[:, 0] += 6.3
    way.turn()
    assert tunnels.side_by_side([road, way]) == [way]
    inner = np.abs(way.P[:, 0]).min() - way.hw
    assert inner >= road.hw + tunnels.TWIN_GAP - 0.01 and 2.99 <= way.cw < 4.6 and road.cw > 6.99
    assert tunnels.side_by_side([road, way]) == []          # done once
    far = box(20.0, "4m Strasse", 4.6)
    far.P[:, 0] += 12.0
    far.turn()
    assert tunnels.side_by_side([road, far]) == []


class Beside:
    """The meshes in front of a portal at y = 0: a lane 5 m wide right of the line (x 0 to 5), a road 6.5 m over it left of x = -1."""

    def __init__(self, wall=-1.0):
        self.wall = wall

    def height(self, x, y, kind, zhint, dz=3.0):
        z = 506.5 if x < self.wall else 500.0 if (self.wall < -9 or x >= 0) and x <= 5 else np.nan
        return z if abs(z - zhint) < dz else np.nan


def portal():
    tb = box(60.0)
    tb.live = [True, False]
    tb.cw, tb.half = 9.0, np.full(len(tb.s), 4.5)
    tb.hw = tb.cw / 2 + tunnels.WALK
    tb.hw_out = tb.hw + tb.shell
    tb.ahead[0] = np.full(len(tunnels.AHEAD), 500.0)
    return tb


def test_a_tube_starts_beside_the_road_over_its_mouth():
    tb = portal()
    tb.room(Beside())
    assert 1.5 < tb.P[0, 0] < 3.0 and abs(tb.P[-1, 0]) < 1e-6           # the mouth goes to the lane, the far end stays
    assert tb.half[0] < 2.6 and tb.half[-1] == 4.5
    assert tb.P[0, 0] - tb.half[0] > -0.6
    tb = portal()                                                       # nothing over it: as it was
    tb.room(Beside(wall=-50.0))
    assert tb.room_at == [None, None] and abs(tb.P[0, 0]) < 1e-6 and tb.half[0] == 4.5


def test_a_ledge_in_front_of_a_portal_is_no_road():
    zs = np.r_[np.full(4, 621.9), np.full(10, 620.6)]                   # the paving under the hill, then the road
    tunnels.no_ledge(zs, 620.4)
    assert np.isnan(zs[:4]).all() and (zs[4:] == 620.6).all()
    zs = np.r_[np.full(4, 620.5), np.full(10, 622.0)]                   # here the far one is another road
    tunnels.no_ledge(zs, 620.4)
    assert (zs[:4] == 620.5).all()
    zs = 500.0 + 0.12 * tunnels.AHEAD                                   # a slope
    tunnels.no_ledge(zs, 500.0)
    assert np.isfinite(zs).all()


def test_the_strip_of_a_road_over_a_tube():
    tb = portal()
    top = 500.0 + tb.crown + tb.shell
    across = [[-30, 20, top + 1, 8], [30, 20, top + 1, 8]]
    area, _, over = tunnels.lid_area(tb, across)
    assert abs(area.area - 8 * 2 * (tb.hw_out + tunnels.HEAD_W + 2)) < 1.0 and over.contains(area.buffer(-0.01))
    assert tunnels.lid_area(tb, [[x, y, z + 5, w] for x, y, z, w in across]) is None        # a bridge far over it
    assert tunnels.lid_area(tb, [[x, y, 500, w] for x, y, _, w in across]) is None          # a road at its floor
    front = tunnels.lid_area(tb, [[-30, -4, top + 1, 6], [30, -4, top + 1, 6]])[0]
    import shapely
    assert not front.intersects(shapely.box(-4.5, -8, 4.5, -0.1))                           # never over the way out


def test_the_ai_road_follows_its_portal(tmp_path):
    import json
    d = tmp_path / "main" / "MissionGroup" / "AIRoads"
    d.mkdir(parents=True)
    f = d / "items.level.json"
    f.write_text("".join(json.dumps({"class": "DecalRoad", "name": n, "nodes": q}) + "\n" for n, q in (
        ("in", [[0, y, 500, 9] for y in (-80, -60, -40, -20, -10, 0)]), ("across", [[-20, 1, 500, 5], [0, 1, 500, 5]]))))
    tb = portal()
    tb.room(Beside())
    assert tunnels.ai_aside(tb, str(tmp_path)) == 1
    a, b = tunnels.read_items(str(f))
    assert abs(a["nodes"][-1][0] - tb.P[0, 0]) < 0.01 and a["nodes"][-1][3] < 5.5 and a["nodes"][0] == [0, -80, 500, 9]
    assert b["nodes"][-1][0] == 0


def test_a_footway_is_no_road_tunnel(monkeypatch):
    """The Visierstollen (1 m wide) 3.5 m under a road: its roof stays under it. Outside the zones as before."""
    Q = np.array([[0, 0, 500], [0, 60, 500]], float)
    monkeypatch.setattr(tunnels, "ZONE", {"name": "x"})
    way = tunnels.Tube("road", {"OBJEKTART": "1m Weg", "KUNSTBAUTE": "Tunnel"}, Q)
    assert way.extrados(0.0) < 3.3 and way.wall < way.crown
    assert tunnels.Tube("road", {"OBJEKTART": "4m Strasse", "KUNSTBAUTE": "Tunnel"}, Q).crown > 5
    monkeypatch.setattr(tunnels, "ZONE", None)
    assert tunnels.Tube("road", {"OBJEKTART": "1m Weg", "KUNSTBAUTE": "Tunnel"}, Q).crown > 5


def test_what_hangs_into_an_underpass():
    tb = tunnels.Tube("road", {"OBJEKTART": "4m Strasse", "KUNSTBAUTE": tunnels.UNDER}, np.array([[0, 0, 500], [0, 40, 500]], float))
    tb.live = [True, False]
    P = np.array([[0, 20, 500.4], [0, -2, 500.4], [0, 42, 500.4], [0, 20, 500 + tb.crown + 0.3], [tb.hw + 1, 20, 500.4]])
    assert tunnels.way_in(tb, P).tolist() == [True, True, False, False, False]


def test_the_bores_of_a_motorway_end_on_the_tube_they_meet(monkeypatch):
    """The north fork of the Gotthard: the bores move onto their carriageways, 5 m aside, but not at the end of the two-way tube."""
    two = ("road", {"OBJEKTART": "Autostrasse", "RICHTUNGSG": "Falsch"}, np.array([[0, -5000, 1080], [0, 0, 1080]], float))
    y = np.linspace(0, 390, 15)
    bores = [("road", {"OBJEKTART": "Autostrasse", "RICHTUNGSG": "Wahr"}, np.column_stack([x + k * y / 6, y, 1080 - y / 26])[::d])
             for x, k, d in ((-1.4, -1, -1), (1.3, 1, 1))]
    rows = tunnels.on_the_lane([two] + bores)
    for (_, _, Q), (_, _, N) in zip(bores, rows[1:]):
        near = 0 if Q[0, 1] == 0 else -1
        assert np.abs(N[near, :2] - Q[near, :2]).max() < 0.01                       # on the end of the tube
        assert np.linalg.norm(N[-1 - near, :2] - Q[-1 - near, :2]) > 3              # on its carriageway at the portal
        assert np.degrees(np.abs(np.diff(np.unwrap(np.arctan2(*np.diff(N[:, :2], axis=0).T))))).max() < 8
    assert len({g for *_, g in tunnels.chain(rows)}) == 1


def test_the_floor_of_a_fork_has_no_wedges():
    """The two bores and the tube of the Gotthard at their fork: every place of the carriageways within 60 m of it has a floor, and no wall
    stands across it."""
    import shapely
    two = ("road", {"OBJEKTART": "Autostrasse", "RICHTUNGSG": "Falsch"}, np.array([[0, -400, 1080], [0, 0, 1080]], float))
    y = np.linspace(0, 390, 15)
    bores = [("road", {"OBJEKTART": "Autostrasse", "RICHTUNGSG": "Wahr"}, np.column_stack([x + k * y / 6, y, 1080 - y / 26])[::d])
             for x, k, d in ((-1.4, -1, -1), (1.3, 1, 1))]
    tubes = []
    for kind, props, Q, joined, group in tunnels.chain(tunnels.on_the_lane([two] + bores)):
        tb = tunnels.Tube(kind, props, Q, joined, group)
        tb.live = [False, False]
        tubes.append(tb)
    floor, walls = [], []
    for tb in tubes:
        parts = tunnels.build_tube(tb, [])
        tunnels.open_junction(tb, parts, tubes)
        floor.append(parts["mp_road_asphalt"])
        walls += [parts[m] for m in ("mp_tunnel_wall", "mp_tunnel_panel") if m in parts]
    F = np.concatenate(floor)
    area = shapely.union_all(shapely.polygons(F[np.abs(F[:, :, 1]).max(1) < 90][:, :, :2]))
    for tb in tubes:
        s = np.flatnonzero(np.abs(tb.P[:, 1]) < 60)
        lane = shapely.LineString(tb.P[s, :2]).buffer(tb.cw / 2 - 0.3, cap_style="flat")
        assert lane.difference(area.buffer(0.02)).area < 0.05
        C = np.concatenate(walls).mean(1)
        C = C[C[:, 2] < 1080 - np.maximum(C[:, 1], 0) / 26 + 3.0]          # what a car would hit
        near = shapely.contains_xy(shapely.LineString(tb.P[s, :2]).buffer(tb.cw / 2 - 0.5, cap_style="flat"), C[:, 0], C[:, 1])
        assert not near.any()


def test_an_emptied_shape_goes_with_its_object(tmp_path):
    import json
    lv = tmp_path
    d = lv / "main" / "MissionGroup" / "roads"
    d.mkdir(parents=True)
    rows = [{"class": "TSStatic", "shapeName": "/levels/x/art/%s.dae" % n} for n in ("a", "b")] + [{"class": "SimGroup", "name": "g"}]
    (d / "items.level.json").write_text("".join(json.dumps(o) + "\n" for o in rows))
    (lv / "art").mkdir()
    (lv / "art" / "a.dae").write_text('<triangles material="m-mat" count="0"><p></p></triangles>')
    (lv / "art" / "b.dae").write_text('<triangles material="m-mat" count="0"></triangles><triangles material="n-mat" count="12"></triangles>')
    tunnels.drop_empty(str(lv), [str(lv / "art" / "a.dae"), str(lv / "art" / "b.dae")])
    assert [json.loads(l) for l in open(d / "items.level.json")] == rows[1:]
    assert not (lv / "art" / "a.dae").exists() and (lv / "art" / "b.dae").exists()


def test_the_mound_of_a_railway_tube_stays_under_the_road_over_it():
    """Biaschina (ti_0_6, 2026-12-25): the road crosses 0.4 m over the shell and was buried under the mound."""
    from types import SimpleNamespace
    y = np.linspace(0, 90, 19)
    tb = tunnels.Tube("rail", {"OBJEKTART": "Normalspur"}, np.column_stack([0 * y + 60, y + 10, 0 * y + 500]))
    wall, z = tb.wall, float(tb.floor[0]) + tb.crown + tb.shell + 0.05
    x = np.arange(20.0, 101.0)
    road = np.column_stack([x, 0 * x + 55, 0 * x + z, 0 * x + 6])
    n = 80
    ter = SimpleNamespace(x0=0.0, y0=0.0, z0=0.0, sq=1.5, maxh=1000.0, n=n, h=np.full((n, n), z - 0.3), q=np.zeros((n, n), np.uint16))
    tb.under_roads(road, ter)
    assert tb.wall == wall and tb.floor[0] + tb.crown + tb.shell < z - 0.1
    assert tunnels.mound(tb, ter, None, road) > 0
    yy = np.arange(n) * 1.5
    on = np.abs(yy - 55) < 3.0
    assert ter.h[on].max() < z - 0.1 and ter.h[~on].max() > z
    low = road + [0, 0, -3.0, 0]                            # a road that goes through the hill at the height of the tube: none of its business
    crown = tb.crown
    tb.under_roads(low, ter)
    assert tb.crown == crown


def test_a_road_tunnel_fits_under_the_tracks_of_a_station():
    """Chiasso (ti_2_m3, 2026-12-25): a 4 m street, tunnel in swissTLM3D, 4.6 m under the tracks."""
    y = np.linspace(0, 120, 25)
    tb = tunnels.Tube("road", {"OBJEKTART": "4m Strasse"}, np.column_stack([0 * y, y, 0 * y + 500]))
    x = np.arange(-20.0, 21.0)
    track = np.column_stack([x, 0 * x + 60, 0 * x + 504.6, 0 * x + 5])

    class High:
        def sample(self, x, y):
            return np.full(len(np.asarray(x)), 520.0)
    tb.under_roads(track, High())
    assert tb.low and 3.5 < tb.crown < 504.6 - 500 - tb.shell and tb.wall < tb.crown
    far = tunnels.Tube("road", {"OBJEKTART": "4m Strasse"}, np.column_stack([0 * y, y, 0 * y + 500]))
    far.under_roads(track + [0, 0, 30, 0], High())          # deep under them: a vault
    assert not far.low and far.crown > 5


def test_a_branch_opens_the_vault_no_more_than_its_width():
    """The Vedeggio-Cassarate (ti_1_0, 2026-12-25): whole faces of the vault went where the service access opens into it."""
    y = np.linspace(-6, 6, 7)
    branch = tunnels.Tube("road", {"OBJEKTART": "3m Strasse"}, np.column_stack([0 * y, y, 0 * y + 500]))
    x, z = 30.0, 512.0                                      # a wall 60 m long across the branch, in two faces
    wall = np.array([[[-x, 0, 499], [x, 0, 499], [x, 0, z]], [[-x, 0, 499], [x, 0, z], [-x, 0, z]]], float)
    left, n = tunnels.carve(wall, [branch])
    area = np.linalg.norm(np.cross(left[:, 1] - left[:, 0], left[:, 2] - left[:, 0]), axis=1).sum() / 2
    inside = 2 * branch.hw * branch.crown
    assert n and 60 * 13 - 1.1 * inside < area < 60 * 13 - 0.6 * inside
    far = wall + [0, 100, 0]
    assert tunnels.carve(far, [branch])[1] == 0 and len(tunnels.carve(far, [branch])[0]) == 2


def test_an_apron_lies_down_on_a_yard_that_falls_away():
    class Yard:
        def sample(self, x, y):
            return np.asarray(x) * 0.1

    import tunnels
    low, high, deep = tunnels.apron_corners([np.array([-4.0, 0, 0]), np.array([4.0, 0, 0]), np.array([-40.0, 0, 0])], Yard())
    assert abs(low[2] + 0.43) < 1e-9 and high[2] == 0 and deep[2] == -tunnels.APRON_DROP
