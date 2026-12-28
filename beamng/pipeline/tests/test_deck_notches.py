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
