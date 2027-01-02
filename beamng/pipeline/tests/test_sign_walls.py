"""Shop signs one can read: on their wall (hand_signs, sign_walls), on their board (shopfronts.board_ink), with letters as large as they get."""
import numpy as np
import pytest
from PIL import Image

import hand_signs as hs
import shopfronts as sf
import sign_kit
import sign_names
import sign_walls


def old(ink):
    """a cell as a module draws it: a word cut out of nothing"""
    sk = sf.Sketch(300, 70, (*ink, 0), "RGBA")
    sk.text("TESSLA", (20, 8, 280, 62), "sans", (*ink, 255))
    return sk.done()


def test_letters_stay_change_or_get_a_board_as_the_wall_asks():
    cell = old((224, 226, 228))
    own = hs.draw("car:tesla", cell)
    assert hs.draw("car:tesla", cell, [(30, 30, 34)]).tobytes() == own.tobytes()                # light on dark: as it is
    pale = np.asarray(hs.draw("car:tesla", cell, [(235, 232, 225)]))
    assert (pale[..., 3] == np.asarray(own)[..., 3]).all() and sf.contrast(hs._ink(pale), (235, 232, 225)) >= hs.CUT_CONTRAST
    grey = np.asarray(hs.draw("car:tesla", cell, [(151, 151, 150)]))                              # the yellow palace at Piazza Indipendenza
    assert grey.shape == (70, 300, 4) and (grey[..., 3] == 255).all()


def test_every_board_can_be_read():
    for b in sf.BRANDS.values():
        assert sf.contrast(sf.board_ink(*b[3:6]), b[3]) >= sf.BOARD_CONTRAST, b[1]
    for k, st in sf.STYLES.items():
        for row in st[0]:
            assert sf.contrast(sf.board_ink(*row), row[0]) >= sf.BOARD_CONTRAST, k
    for ground in ((0, 0, 0), (128, 128, 128), (186, 186, 186), (255, 255, 255)):
        assert sf.contrast(sf.readable((128, 128, 128), ground, 4.0), ground) >= 4.0
    assert sf.readable((10, 20, 30), (255, 255, 255)) == (10, 20, 30)


def test_a_long_name_gets_two_lines_where_its_letters_get_larger():
    assert sign_kit._tall(["Autosalone", "Tornante"], False, 220, 66) > sign_kit._tall(["Autosalone Tornante"], False, 220, 66)
    assert sign_kit._tall(["Cassa del", "Mulino"], False, 900, 66) < sign_kit._tall(["Cassa del Mulino"], False, 900, 66)
    assert hs.before("car:tesla", old((0, 0, 0))).tobytes() != hs.draw("car:tesla", old((0, 0, 0))).tobytes()
    assert sign_kit.ROWS == "large"


def test_a_board_of_an_unknown_shop_is_lifted_once():
    bg, fg, ac = sf.STYLES["ice_cream"][0][0]
    sk = sf.Sketch(256, 64, bg)
    sk.text("Gelateria Qualunque", (10, 8, 246, 44), "sans", fg)
    sk.rect(10, 50, 246, 56, fill=ac)
    k = sign_names.Known()
    new = k.lifted(sk.done())
    a = np.asarray(new, int)
    assert (a[1, 1] == bg).all() and np.abs(a[53, 100] - ac).max() <= 2
    assert (np.abs(a - fg).max(2) <= 6).mean() < 0.001 and k.lifted(new) is None
    assert k.lifted(Image.new("RGB", (64, 64), (10, 20, 30))) is None


def test_the_ray_meets_the_nearest_wall():
    P = np.array([[(0, y, 0), (4, y, 0), (0, y, 4)] for y in (2.0, 1.0, 9.0)], float)
    t, i, b = sign_walls.hit(np.array([1.0, 0, 1]), np.array([0.0, 1, 0]), P, 5)
    assert i == 1 and t == pytest.approx(1) and sum(b) == pytest.approx(1)
    assert sign_walls.hit(np.array([1.0, 0, 1]), np.array([0.0, 1, 0]), P, 0.5) is None
