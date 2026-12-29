"""deck_notches.py: the floor of a filled notch is flush with the surfaces round it, and only the zone of the place gets it."""
import numpy as np
import shapely

import area
import deck_notches as dn
import zone_steps


def test_the_corners_make_a_ring_with_its_open_side_out_of_the_lane():
    for p in dn.PLACES.values():
        R = np.array(p.RING)
        ring = shapely.LinearRing(R[:, :2])
        assert ring.is_valid and ring.is_ccw
        a, b = p.OPEN
        assert b == (a + 1) % len(R)
        assert R[:, 2].min() - p.FOOT > 2                                    # walls down into the ground under the deck


def test_the_floor_is_flush_with_every_corner_and_not_steep():
    for p in dn.PLACES.values():
        q = dn.Place(p)
        x, y, z = q.ring.T
        assert np.allclose(q.z(x, y), z, atol=1e-6)
        assert np.ptp(z) < 0.25
        assert np.allclose(q.F.W(x, y, z), np.array(p.RING))                    # not turned, not mirrored


def test_only_the_zone_of_the_place_and_only_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(area, "ZONE", "ti_0_0")
    monkeypatch.setattr(dn, "LEVEL_NAME", "ti_0_0")
    assert dn.deck_notches_step(str(tmp_path)) == 0
    assert "no such place" in capsys.readouterr().out
    monkeypatch.setattr(dn, "LEVEL_NAME", "ti_1_m2")
    (tmp_path / "levels" / "ti_1_m2" / "art" / "shapes" / dn.GROUP).mkdir(parents=True)
    assert dn.deck_notches_step(str(tmp_path)) == 0
    assert "has it already" in capsys.readouterr().out


def test_the_place_lies_in_the_box_of_the_step():
    for p in dn.PLACES.values():
        x, y = np.array(p.RING)[:, :2].T
        assert any(a <= x.min() and b <= y.min() and x.max() <= c and y.max() <= d for a, b, c, d in zone_steps.PLACES["deck_notches"])


def test_a_parapet_across_the_hole_goes_and_nothing_else():
    p = dn.PLACES["ti_1_m2"]
    rule = dn.across(p)
    mid = lambda *q: np.mean(np.array(q), 0)
    a, b = (8905.95, -12520.57), (8907.66, -12520.78)                        # the block bridges.py set there (2026-12-29)
    assert rule(np.array([mid((*a, 306.81), (*b, 306.78), (*b, 307.78)), mid((*a, 307.81), (*b, 307.78), (*a, 307.81))])).all()
    R = np.array(p.RING)
    stay = [mid(R[0], R[1], R[2]), mid(R[4], R[5], R[6]),                    # the road and the deck round it
            mid(R[10] + [0, 0, 1], R[11] + [0, 0, 1], R[10]),                # the new parapet of the open side
            R[10] + [0.3, 0.3, 0.5],                                         # the end of the deck's own parapet
            R[4] + [1.0, 0, 0.5], R[1] + [0, 0, 3.0]]
    assert not rule(np.array(stay)).any()


def test_the_spur_in_the_exit_lane_at_chiasso_goes_and_the_parapets_of_the_edge_stay():
    p = dn.PLACES["ti_2_m3"]
    rule = dn.across(p)
    o0, o1, i0, i1 = (13208.51, -16682.44), (13209.01, -16685.23), (13208.72, -16682.65), (13209.21, -16685.45)
    tris = [q for a, b in ((o0, o1), (i0, i1), (o0, i1)) for z in (237.58, 238.6) for q in
            (((*a, 238.6), (*b, 238.56), (*a, z)), ((*a, 238.6), (*b, 238.56), (*b, z)))]
    assert rule(np.mean(np.array(tris), 1)).all()
    edge = [((13208.72, -16682.65, 237.6), (13208.72, -16682.65, 238.6), (13209.72, -16681.6, 238.63)),
            ((13208.51, -16682.44, 238.6), (13208.51, -16682.44, 237.6), (13206.71, -16679.59, 238.53)),
            ((13208.33, -16684.48, 237.52), (13209.01, -16685.23, 237.56), (13208.51, -16682.44, 237.6))]      # and the asphalt
    assert not rule(np.mean(np.array(edge), 1)).any()
