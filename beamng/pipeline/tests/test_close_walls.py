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
    assert np.hypot(*(a - b).T) == pytest.approx(0.2, abs=0.01) and (z0, z1) == (300, 312)


def test_a_slit_that_gets_narrower_has_one_strip_without_steps():
    """The round tower at the Pensilina, Lugano: strips with an upright far side left a black saw tooth each."""
    lean = wall((10.13, 0), (20, 0))
    lean[:, :, 0] -= np.where(lean[:, :, 0] < 11, (lean[:, :, 2] - 300) * 0.01, 0)             # 13 cm at the foot, 1 cm at the top
    P = np.concatenate([wall((0, 0), (10, 0)), lean])
    got = [g for g in cw.find(P, np.ones(len(P), bool), cw.MEET) if abs(g[3][0] - 10) < 1e-6]
    assert len(got) == 1 and (got[0][5], got[0][6]) == (300, 312)
    assert got[0][4][:, 0] == pytest.approx([10.13, 10.01], abs=0.004)


def test_an_edge_that_leans_is_closed_too():
    """A wall that lost one of its two triangles ends in a slope: half a metre on ten is no upright edge, but the sky shows beside it."""
    a = np.array([[[0, 0, 300], [10, 0, 300], [9.5, 0, 312]], [[0, 0, 300], [9.5, 0, 312], [0, 0, 312]]], float)
    P = np.concatenate([a, wall((10.1, 0), (10.1, 8))])
    of = lambda *more: [g for g in cw.find(P, np.ones(len(P), bool), cw.MEET, *more) if g[0] < 2]
    assert not of()
    assert sum(g[6] - g[5] for g in of(cw.LEAN)) >= 5                                          # (up to where the gap is wider than REACH)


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
