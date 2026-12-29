"""mouth_ramps: a side road that falls away under the deck of a bridge comes up to the deck's edge, and only that road."""
import mouth_ramps as mr
import numpy as np
import pytest
import shapely


def grid(x0, x1, y0, y1, z, step=1.0):
    """Two triangles a square, counterclockwise."""
    out = []
    for x in np.arange(x0, x1, step):
        for y in np.arange(y0, y1, step):
            a, b, c, d = ((u, v, z(u, v)) for u, v in ((x, y), (x + step, y), (x + step, y + step), (x, y + step)))
            out += [(a, b, c), (a, c, d)]
    return np.array(out, float)


DECK = grid(-10, 10, 0, 8, lambda x, y: 100.0)
SIDE = grid(-2, 2, -20, 0, lambda x, y: 99.3 + 0.08 * y)      # 0.7 m under the deck's edge, falling away
P = mr.Place((0, 0, 100), [(-10, 0), (10, 0), (10, 8), (-10, 8)], [(-2, 0), (2, 0)], [(-6, -14), (6, -14), (6, 1), (-6, 1)])


@pytest.fixture(scope="module")
def lift():
    return mr.Lift(P, np.concatenate([DECK, SIDE]))


def up(lift, T, **kw):
    return T.reshape(-1, 3)[:, 2] + lift.up(T.reshape(-1, 3), **kw)


def test_the_side_road_meets_the_deck_and_ends_as_it_was(lift):
    assert abs(lift.ledge - 0.7) < 0.03
    z, y = up(lift, SIDE, lies=0.0), SIDE.reshape(-1, 3)[:, 1]
    assert np.allclose(z[y == 0], 100, atol=0.01)
    assert np.allclose(z[y < -14], SIDE.reshape(-1, 3)[y < -14, 2])
    x = np.arange(-13.0, 0.0)
    prof = np.array([z[y == q].mean() for q in x])
    grade = np.diff(np.append(prof, 100.0))
    assert (grade > 0).all() and grade.max() < 0.2


def test_the_deck_and_what_stands_on_it_stay(lift):
    assert not lift.up(DECK.reshape(-1, 3), lies=0.0).any()
    assert not lift.up(np.array([[5.0, 0.05, 101.0], [1.0, 3.0, 101.0]])).any()


def test_the_ground_comes_up_with_the_road_but_not_over_it(lift):
    road = np.array([[2.5, -2.0, 99.0]])
    bank = np.array([[2.5, -2.0, 102.0]])
    assert lift.up(road, ground=True)[0] > 0.3
    assert lift.up(bank, ground=True)[0] == 0
    assert lift.up(np.array([[0.0, 2.0, 95.0]]), ground=True)[0] == 0             # the bed of the stream under the bridge


def test_a_mouth_without_a_ledge_is_left_alone():
    assert mr.Lift(P, np.concatenate([DECK, grid(-2, 2, -20, 0, lambda x, y: 99.9 + 0.08 * y)])).ledge == 0


def test_a_long_face_of_the_side_road_ends_at_the_deck():
    W = np.array([[-2, -5, 99.0], [2, -5, 99.0], [0, 5, 99.0], [-9, 1, 100.0], [9, 1, 100.0], [0, 7, 100.0]], float)
    T = np.array([[0, 1, 2], [3, 4, 5]])
    ch = mr.clip_under(P, lambda q: mr.height_at(DECK, q))
    _, _, keep, new = ch(W, T, np.array(["a", "a"]), True, np.tile([0, 0, 1.0], (6, 1)), W[:, :2] / 2)
    assert keep.tolist() == [False, True]                                          # the deck's own face stays
    q = new.P[new.T]
    assert q[:, :, 1].max() < 0.04 and np.allclose(q[:, :, 2], 99)
    assert abs(shapely.area(shapely.polygons(q[:, :, :2])).sum() - 15) < 0.2       # a trapezium 4 and 2 m wide, 5 m long
    assert np.allclose(new.U, new.P[:, :2] / 2)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    assert (n[:, 2] > 0).all()


def test_a_parapet_across_the_lane_goes_or_is_drawn_back():
    W = np.array([[0, 0, 100.0], [0, 4, 100.0], [0, 4, 101.0], [5, 0, 100.0], [5, 4, 100.0], [5, 4, 101.0]])
    T, one = np.array([[0, 1, 2], [3, 4, 5]]), np.ones((6, 3))
    box = mr.strip((0, 0), (0, 4))
    for back, faces in ((None, 0), ((0, 3), 1)):
        p = mr.Place((0, 0, 100), P.deck.exterior.coords, P.mouth.coords, P.area.exterior.coords, [(box, (0, 0), back)])
        _, _, keep, new = mr.cut_parapet(p, 100.0)(W, T, None, True, one, one[:, :2])
        assert keep.tolist() == [False, True] and (new is None) == (faces == 0)
    assert new.P[:, 1].min() == 3


def test_the_places_are_sound():
    for z, p in mr.PLACES.items():
        assert p.deck.is_valid and p.area.is_valid, z
        assert shapely.boundary(p.deck).buffer(1.3).contains(p.mouth), z
        assert p.area.buffer(0.5).intersects(p.mouth), z
