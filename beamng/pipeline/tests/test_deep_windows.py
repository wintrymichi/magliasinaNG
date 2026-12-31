"""Openings set back into the wall (deep_windows.py), thick plinths (plinths.py), the step made again on a level with its first version."""
import json

import numpy as np
import pytest
import shapely

import deep_windows as dw
import house_looks as hl
import plinths


def one(w=1.0, h=1.4):
    """A window in a wall that looks south."""
    return dw.Holes(np.array([[5.0, 0.0, 301.5]]), np.array([[0.0, -1.0, 0.0]]), np.array([[w, h]]))


def test_a_triangle_keeps_its_area_without_the_window():
    P = np.array([(0, 0), (10, 0), (10, 6)], float)
    r = shapely.box(6, 1, 7, 2.4)
    got = dw.cut_triangles(P, [r])
    area = [float(np.cross(np.r_[q[1] - q[0], 0], np.r_[q[2] - q[0], 0])[2]) / 2 for q in got]
    assert min(area) > 0 and sum(area) == pytest.approx(30 - r.area)


def test_a_strip_stops_at_a_door():
    H = one(1.0, 2.2)
    a, b = np.array([0.0, 0.0, 301.0]), np.array([10.0, 0.0, 301.0])
    got = H.runs(a, b, -0.3, 0)
    assert np.allclose(got, [(0, 0.45), (0.55, 1)])
    assert H.runs(a + [0, 0, 3], b + [0, 0, 3], -0.3, 0) == [(0.0, 1.0)]                  # over it
    assert H.runs(a + [0, 2, 0], b + [0, 2, 0], -0.3, 0) == [(0.0, 1.0)]                  # another wall


def test_the_wall_behind_the_picture_is_found_and_a_floor_in_the_recess_is_not_a_wall():
    H = one()
    wall = np.array([[(0, 0.03, 300), (10, 0.03, 300), (10, 0.03, 306)], [(0, 0.03, 300), (10, 0.03, 306), (0, 0.03, 306)]], float)
    slab = np.array([[(0, 0.05, 301.5), (10, 0.05, 301.5), (10, 3, 301.5)]], float)
    through, on, _ = dw._layers(H, 0, np.concatenate([wall, wall + (0, 0.10, 0), wall + (0, 1, 0), slab]))
    assert through.tolist() == [True] * 4 + [False] * 3 and on.tolist() == [True] * 2 + [False] * 5


def test_two_plinths_meet_at_a_corner():
    P = np.array([(0.0, 0, 0), (0.0, 0, 0), (5.0, 0, 0)])
    n = np.array([(0.0, -1, 0), (-1.0, 0, 0), (0.0, -1, 0)])
    out = plinths.shift(P, n)
    assert np.allclose(out[0], out[1]) and np.allclose(out[0], (-plinths.OUT, -plinths.OUT, 0)) and np.allclose(out[2], (0, -plinths.OUT, 0))


def test_the_version_of_the_step_on_a_level(tmp_path):
    assert hl.made(tmp_path) == 0
    folder = tmp_path.joinpath(*hl.D.split("/"))
    folder.mkdir(parents=True)
    assert hl.made(tmp_path) == 1                                   # made before versions were written
    (folder / "version.json").write_text(json.dumps({"house_looks": hl.VERSION}))
    assert hl.made(tmp_path) == hl.VERSION


def test_every_new_name_has_its_old_one():
    assert set(hl.OLD_NAMES) == set(hl.SURFACES.values()) | {hl.ATLAS, hl.LIT}
    assert hl.OLD_NAMES["bld_plaster_old"] == "bld_plaster" and hl.OLD_NAMES["bld_roof_piode_f"] == "bld_roof_piode"


def band(xs, tops):
    """A decoded shape with one band of plinth pieces from x to x."""
    import cdae
    P = []
    for a, b, p, q in zip(xs[:-1], xs[1:], tops[:-1], tops[1:]):
        P += [(a, 0, 0), (b, 0, 0), (b, 0, q), (a, 0, 0), (b, 0, q), (a, 0, p)]
    P = np.array(P, float)
    a = dict(positions=P, tris=np.arange(len(P)).reshape(-1, 3), normals=np.tile((0.0, -1.0, 0.0), (len(P), 1)), uvs=np.c_[P[:, 0] / 4, P[:, 2]])
    return cdae.decode(cdae.encode_details([(100, a)], ["bld_plinth"], "x"))


def test_even_pieces_of_a_plinth_are_joined_and_a_piece_without_width_does_not_stop_it():
    even = band([0, 2, 4, 6], [0.5] * 4)
    assert plinths.fewer(even, hl.corners, hl.put_back, hl.plain) == (3, 1)
    bent = band([0, 2, 4, 6], [0.5, 0.5, 0.9, 0.9])
    assert plinths.fewer(bent, hl.corners, hl.put_back, hl.plain) == (3, 3)
    plinths.fewer(band([0, 2, 2, 4], [0.5] * 4), hl.corners, hl.put_back, hl.plain)
