"""Slits between walls (close_walls.py), the relief in small tiles (relief_tiles.py), the windows of Piazza Indipendenza."""
import numpy as np
import pytest

import close_walls as cw
import relief_tiles as rt


def wall(a, b, z0=300.0, z1=312.0):
    p = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
    return np.array([[p[0], p[1], p[2]], [p[0], p[2], p[3]]], float)


def look(*walls):
    P = np.concatenate(walls)
    return cw.find(P, np.ones(len(P), bool))


def test_a_slit_between_two_walls_gets_one_strip():
    got = look(wall((0, 0), (10, 0)), wall((10.2, 0), (10.2, 8)))
    assert len(got) == 1
    _, _, _, a, b, z0, z1 = got[0]
    assert np.hypot(*(a - b)) == pytest.approx(0.2, abs=0.01) and (z0, z1) == (300, 312)


def test_walls_that_meet_and_passages_stay():
    assert not look(wall((0, 0), (10, 0)), wall((10, 0), (10, 8)))
    assert not look(wall((0, 0), (10, 0)), wall((10.025, 0), (10.025, 8)))               # a flat window frame
    assert not look(wall((0, 0), (10, 0)), wall((11, 0), (11, 8)))                       # a passage
    assert not look(wall((0, 0), (10, 0), 300, 301), wall((10.2, 0), (10.2, 8), 300, 301))         # trim


def test_both_triangles_of_a_face_are_in_one_tile():
    P = wall((250.0, 10.0), (258.0, 10.0), 300, 301)
    near, far = (rt.tiles_of(P, np.full(2, f)) for f in (False, True))
    assert (near[0] == near[1]).all() and (far[0] == far[1]).all() and far[0].tolist() == [1, 0, 0]


def test_only_big_roof_parts_show_from_far():
    assert rt.is_far("mp_hvac") and rt.is_far("bld_plaster_fine") and not rt.is_far("mp_coping") and not rt.is_far("mp_post_conc")


def test_shop_windows_are_not_all_alike():
    import lugano_vetrine as v
    kinds = {v.shop_of(4.0, i) for i in range(12)}
    assert len(kinds) >= 5


def test_the_count_knows_walls_of_slabs_and_bricks(tmp_path):
    import cdae
    import house_faults
    def count(side):
        """A front that ends at a wall of the material side, and a third wall 20 cm behind: one side not known changes the count."""
        t = np.concatenate([wall((0, 0), (10, 0)), wall((10, 0), (10, 8)), wall((10.2, 0), (10.2, 8))])
        d = dict(positions=t.reshape(-1, 3), tris=np.arange(18).reshape(-1, 3), tri_materials=np.array([0, 0, 1, 1, 0, 0]))
        p = tmp_path / f"{side}.cdae"
        p.write_bytes(cdae.encode_details([(50, d)], ["bld_plaster", side]))
        return len(house_faults.shape_work((str(p), np.zeros(3), False))[0])
    known = count("bld_plaster")
    assert [count(m) for m in ("bld_panel_gneiss", "bld_brick_red", "bld_plaster_old")] == [known] * 3
