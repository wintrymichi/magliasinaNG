"""Walls whose top goes on calmly, pavements without fins, yards with a line for an edge (calm_lines.py)."""
import types

import numpy as np
import pytest

import calm_lines as cl
import cdae as cl_cdae


def ring(n=60, thick=0.4):
    x = np.linspace(0, 30, n)
    return np.r_[np.c_[x, 0 * x], np.c_[x[::-1], 0 * x + thick]]


def calm(top, foot, least=None):
    xy = ring()
    z, f = (np.array([g(x) for x in xy[:, 0]]) for g in (top, foot))
    k = np.full(len(z), -np.inf) if least is None else np.array([least(x) for x in xy[:, 0]])
    return xy[:, 0], z, cl.calm_ring(xy, z, f, k)


def test_a_wave_goes():
    x, z, y = calm(lambda x: 2 + 4 * np.exp(-((x - 15) / 2) ** 2), lambda x: 0)
    assert y.max() < 2.4 and (y <= z + 1e-9).all()
    assert abs(y[0] - 2) < 0.05


def test_a_wall_that_climbs_up_a_house_becomes_a_wedge():
    x, z, y = calm(lambda x: 2 + 6 / (1 + np.exp(-(x - 15) * 2)), lambda x: 0)
    assert np.diff(y[:60]).max() <= cl.RISE * 30 / 59 + 0.08


def test_a_wall_on_a_steep_road_keeps_its_height():
    x, z, y = calm(lambda x: 2 + 0.6 * x, lambda x: 0.6 * x)
    assert np.abs(y - z)[(x > 2) & (x < 28)].max() < cl.SEEN


def test_a_wall_goes_no_lower_than_what_it_holds():
    x, z, y = calm(lambda x: 2 + 4 * (abs(x - 15) < 3), lambda x: 0, lambda x: 5.5 if abs(x - 15) < 2 else -np.inf)
    assert y[abs(x - 15) < 1.9].min() > 5.4


def test_a_second_run_changes_nothing():
    x, z, y = calm(lambda x: 2 + 4 * np.exp(-((x - 15) / 2) ** 2), lambda x: 0)
    again = cl.calm_ring(ring(), y, 0 * y, np.full(len(y), -np.inf))
    assert (y - again).max() < cl.SEEN


def test_envelope_goes_round_the_ring():
    y = cl.envelope(np.array([0, 9, 9, 9, 9, 9.0]), np.ones(6))
    assert y.tolist() == [0, 1, 2, 3, 2, 1]
    assert cl.envelope(-np.array([0, 9, 9, 9, 9, 9.0]), np.ones(6), low=False).tolist() == [0, -1, -2, -3, -2, -1]


def flat(m=24):
    return np.zeros((m + 1, m + 1)) + 10.0


def test_the_ground_comes_up_to_a_hanging_edge():
    lo, hi, none = np.zeros(2), np.full(2, 36.0), (np.zeros(0, int), np.zeros(0))
    a, b = np.array([[6.0, 18.2, 10.9]]), np.array([[30.0, 18.2, 10.9]])
    H = flat()
    cl.at_edges(H, a, b, none, lo, hi, 1.5)
    q = np.linspace(8, 28, 30)
    g = cl.cg.ground(H, cl.cg.corners(q / 1.5, np.full(30, 18.2 / 1.5)))
    assert (np.abs(g - 10.9) < 0.12).all()
    H = flat()
    cl.at_edges(H, a + [0, 0, 5], b + [0, 0, 5], none, lo, hi, 1.5)
    assert np.allclose(H, 10)                                    # a real drop
    n = int(36 / cl.cg.STEP)
    v, u = np.mgrid[0:n, 0:n]
    for side in (18.0, 18.4):
        k = np.abs((v + 0.5) * cl.cg.STEP - side) < 0.3
        cl.at_edges(H, a, b, none, lo, hi, 1.5, ((v * n + u)[k], None))
        assert np.allclose(H, 10)                                # a wall holds it


@pytest.mark.parametrize("wall", [False, True])
def test_the_ground_does_not_climb_a_front(wall):
    H = flat()
    H[:, :12] = 14                                               # under the house (x < 16.5) and up to its front
    H[:, 12] = 13
    y = np.arange(9, 27, 0.5)
    W = np.c_[0 * y + 16.6, y], np.tile([1.0, 0], (len(y), 1)), 0 * y + 9, 0 * y + 25
    n = 24 * cl.cg.SUB
    c, r = np.meshgrid(np.arange(48, 52), np.arange(n))
    tops = ((r * n + c).ravel(), np.full(c.size, 14.0)) if wall else None
    Q, L, P = cl.fronts(H, W, tops, 0.0, 0.0, 1.5)
    assert (len(P) == 0) if wall else (len(P) == len(y) and L.max() < 10.5)


@pytest.mark.parametrize("f", [np.min, np.max, np.mean, np.median])
def test_slide_is_the_plain_window(f):
    r = np.random.default_rng(1)
    z = r.random(50)
    s = np.r_[0, np.cumsum(r.random(49) + 0.05)]
    a, b = cl.window(s, s[-1] + 0.4, 2.7)
    Z = np.tile(z, 3)
    assert np.allclose(cl.slide(z, a, b, f), [f(Z[i:j]) for i, j in zip(a, b)])


def test_ground_that_comes_up_stays_under_the_paving_beside_it():
    lo, hi = np.zeros(2), np.full(2, 36.0)
    a, b = np.array([[6.0, 18.2, 11.2]]), np.array([[30.0, 18.2, 11.2]])
    n = int(36 / cl.cg.STEP)
    v, u = np.mgrid[0:n, 0:n]
    k = np.abs((v + 0.5) * cl.cg.STEP - 17.0) < 0.6               # a road 1 m off, at the height of the ground
    cell = (v * n + u)[k]
    H = flat()
    cl.at_edges(H, a, b, (cell, np.full(len(cell), 10.06)), lo, hi, 1.5)
    g = cl.cg.ground(H, cl.cg.corners((u[k] + 0.5) / cl.cg.SUB, (v[k] + 0.5) / cl.cg.SUB))
    assert g.max() < 10.06


class Level:
    """A level of shapes made here: {(group, file): [(material, faces)]}."""

    def __init__(self, parts):
        self.data = {f: (g, t) for (g, f), t in parts.items()}
        self.shapes = [cl.ls.Shape(f, None, None, None, g, f, None) for f, (g, _) in self.data.items()]
        self.zi = self
        cl._KEPT.clear()                                         # another level has files of the same names

    def tris(self, s):
        return self.data[s.file][1]

    def materials(self, s):
        return [m for m, _ in self.tris(s)]

    def bounds(self, s):
        P = np.concatenate([t.reshape(-1, 3) for _, t in self.tris(s)])
        return P.min(0), P.max(0)

    def read(self, f):
        t = self.tris(next(s for s in self.shapes if s.file == f))
        P = np.concatenate([q for _, q in t]).reshape(-1, 3)
        return cl_cdae.encode(P, np.arange(len(P)).reshape(-1, 3), uvs=P[:, :2], material=[m for m, _ in t],
                              tri_materials=np.repeat(np.arange(len(t)), [len(q) for _, q in t]))


def sheet(x0, x1, y0, y1, z=lambda x: 0 * x, step=2.0):
    x, y = (np.arange(a, b, step) for a, b in ((x0, x1), (y0, y1)))
    X, Y = (a.ravel() for a in np.meshgrid(x, y))
    c = [np.c_[X + a, Y + b, z(X + a)] for a, b in ((0, 0), (step, 0), (step, step), (0, step))]
    return np.concatenate([np.stack([c[0], c[1], c[2]], 1), np.stack([c[0], c[2], c[3]], 1)])


def test_stains_without_asphalt_go_and_the_others_stay():
    L = Level({("roads/surfaces", "a.cdae"): [("mp_hard_asphalt", sheet(0, 10, 0, 10))],
               ("roads/markings", "b.cdae"): [("mp_wear_variation", sheet(0, 20, 0, 10, lambda x: 0 * x + 0.02)),
                                              ("mp_line_white", sheet(12, 16, 0, 2, lambda x: 0 * x + 0.02))]})
    _, data, m2, at = cl.lone_wear_job({"L": L, "near": cl.Near(L)}, L.shapes[1])
    assert m2 == pytest.approx(100) and at[:, 0].min() > 10
    d = cl_cdae.decode(data)
    n = [int(c) // 3 for m in cl_cdae.finest_meshes(d) for _, c, _ in cl_cdae.mesh_arrays(m)["primitives"]]
    assert sorted(n) == [4, 50]                                  # paint is not wear
    assert cl.lone_wear_job({"L": L, "near": cl.Near(L)}, cl.ls.Shape("a.cdae", None, None, None, "roads/markings", "a", None))[1] is None


def test_scraps_of_a_yard_on_a_bank_go():
    steep = sheet(10, 14, 0, 10, lambda x: (x - 10) * 0.8)       # joined to the yard at its edge
    scrap = sheet(30, 32, 0, 4, lambda x: (x - 30) * 0.3)
    ramp = sheet(50, 70, 0, 4, lambda x: (x - 50) * 0.25)
    slab = sheet(80, 82, 0, 2)
    L = Level({("roads/surfaces", "a.cdae"): [("mp_hard_asphalt", np.concatenate([sheet(0, 10, 0, 10), steep, scrap, ramp, slab]))]})
    gone, _ = cl.scraps_of(L, L.shapes[0])
    x = gone.mean(1)[:, 0]
    assert ((x > 10) & (x < 14)).sum() == len(steep) and ((x > 30) & (x < 32)).sum() == len(scrap) and len(x) == len(steep) + len(scrap)


def test_a_terrace_beside_a_wall_is_held_but_not_the_patch_under_a_house():
    class Ground:
        def at(self, x, y):
            return np.where(y > 0, 18.0, np.where(x < 100, 10.0, 10.0))
    x = np.arange(0, 40, 1.0)
    P = np.c_[x, 0 * x, 0 * x + 18]
    house = sheet(-10, 20, 1, 20, lambda x: 0 * x + 25)
    L = Level({("buildings", "h.cdae"): [("wall", house)]})
    held = cl.beside(L, cl.Near(L, Ground()), P, np.tile([0.0, 1.0], (40, 1)))[2]
    assert (held[x > 22] == 18).all() and (held[x < 18] == 10).all()


def straight(y, z, foot, x0=0, x1=40, thick=0.4):
    """A wall along x as wall_of gives it."""
    x = np.arange(x0, x1 + 0.1, 1.0)
    xy = np.r_[np.c_[x, 0 * x + y], np.c_[x[::-1], 0 * x + y + thick]]
    n = len(xy)
    return cl.Wall(xy, np.full(n, float(z)), np.full(n, float(foot)), np.full(n, float(z)), np.zeros(n, int), np.zeros((0, 3, 3)))


class Flat:
    def __init__(self, f=lambda x, y: 0 * x):
        self.f = f

    def at(self, x, y):
        return self.f(x, y)


def two(front, back, parts, ground=lambda x, y: 0 * x):
    L = Level({("roads/surfaces", "far.cdae"): [("mp_road_asphalt", sheet(0, 40, -60, -58))], **parts})
    w = [front, back]
    return cl.doubles(L, cl.Near(L, Flat(ground)), w), w


def test_of_two_walls_side_by_side_the_one_at_the_road_stays():
    road = {("roads/sidewalks", "p.cdae"): [("mp_sidewalk", sheet(0, 40, -4, 0))]}
    (n, m, _), (front, back) = two(straight(0.2, 3, 0), straight(1.6, 5, 2.5), road)
    assert n == 1 and m > 38 and not front.sunk.any() and back.sunk.all()
    assert back.new.max() < 2.5 and np.allclose(back.level, 3)   # out of sight; the ground behind goes by the one that stays
    # nearly as high: still the one at the road stays, whichever is higher
    (n, _, _), (front, back) = two(straight(0.2, 3.3, 0), straight(1.6, 3, 1), road)
    assert n == 1 and not front.sunk.any() and back.sunk.all()


def test_two_walls_stay_with_a_terrace_or_a_path_between_or_ground_to_hold():
    (n, _, _), _ = two(straight(0, 3, 0), straight(2.6, 5, 2.5), {})
    assert n == 0                                                # 2.2 m of ground: a terrace
    path = {("roads/surfaces", "p.cdae"): [("mp_path_gravel", sheet(0, 40, 0.4, 1.6, lambda x: 0 * x + 2.5, 0.4))]}
    (n, _, _), _ = two(straight(0, 3, 0), straight(1.6, 5, 2.5), path)
    assert n == 0
    (n, _, _), _ = two(straight(0, 3, 0), straight(1.6, 5, 2.5), {}, lambda x, y: np.where(y > 1.8, 5.0, 2.5))
    assert n == 0                                                # it holds level ground at its top


def test_a_wall_that_holds_a_road_stays():
    road = {("roads/surfaces", "r.cdae"): [("mp_road_asphalt", sheet(0, 40, 1.6, 7.6, lambda x: 0 * x + 4.9))]}
    (n, _, _), _ = two(straight(0, 3, 0), straight(1.1, 5, 2.5), road)
    assert n == 0


def test_no_short_leftover_of_a_double_stays():
    (n, m, _), (front, back) = two(straight(0, 3, 0, 0, 36), straight(1.4, 5, 2.5), {})
    assert n == 1 and back.sunk.all() and m == pytest.approx(40, abs=1.5)
    (n, _, _), _ = two(straight(0, 3, 0, 18, 20), straight(1.4, 5, 2.5), {})
    assert n == 0


def test_a_wall_with_another_one_beside_half_of_it_stays_whole():
    (n, _, _), (front, back) = two(straight(0, 3, 0, 0, 20), straight(1.4, 5, 2.5), {})
    assert n == 0 and np.allclose(back.new, 5) and not back.sunk.any()


def test_the_choice_between_two_walls_does_not_change_along_them():
    front, back = straight(0, 3, 0), straight(1.4, 3, 0)
    for w, f in ((front, 0.0), (back, np.pi)):                   # now the one is a little higher, now the other
        w.top = w.new = 3 + 0.2 * np.sin(w.xy[:, 0] / 3 + f)
    (n, _, _), _ = two(front, back, {})
    assert n == 1 and front.sunk.all() != back.sunk.all() and front.sunk.any() != back.sunk.any()


def test_of_three_walls_one_stays():
    w = [straight(0, 3, 0), straight(0.9, 4, 1), straight(1.8, 5, 2)]
    L = Level({("roads/surfaces", "far.cdae"): [("mp_road_asphalt", sheet(0, 40, -60, -58))]})
    assert cl.doubles(L, cl.Near(L, Flat()), w)[0] == 2 and [q.sunk.all() for q in w] == [False, True, True]


def test_two_walls_that_touch_get_one_top():
    front, back = straight(0, 3, 0), straight(0.4, 3.8, 0)
    (n, _, _), _ = two(front, back, {})
    assert n == 1 and not front.sunk.any() and not back.sunk.any() and np.allclose(back.new, 3) and np.allclose(front.new, 3)


def test_a_wall_under_the_ground_is_not_the_one_that_stays():
    (n, _, _), (front, back) = two(straight(0.2, 0, -1), straight(1.0, 0.9, -1), {}, lambda x, y: 0 * x + 0.3)
    assert n == 0 and not front.sunk.any() and not back.sunk.any()


def test_a_shape_that_lost_all_its_faces_is_no_yard():
    """The scraps were all a shape of ti_m2_3 had: the next part of the step stopped there."""
    s = types.SimpleNamespace(group="roads/surfaces")
    L = types.SimpleNamespace(materials=lambda s: ["mp_hard_asphalt"], tris=lambda s: [])
    assert cl.yard_of(L, s) is None and cl.scraps_of(L, s) is None


def filled(top, foot=lambda x: 0.0, held=lambda x: 5.0):
    xy = ring(61)
    z, f, h = (np.array([float(g(x)) for x in xy[:, 0]]) for g in (top, foot, held))
    return xy[:, 0], z, cl.fill_ring(xy, z, f, h)


def notch(x):
    return 3 - max(0, 2.5 - 0.5 * abs(x - 15))


def test_a_notch_in_a_wall_that_holds_earth_is_filled():
    x, z, y = filled(notch)
    assert z.min() < 0.6 and y.min() > 2.95 and y.max() < 3.01


def test_a_low_wall_at_a_way_through_stays_low():
    x, z, y = filled(notch, held=lambda x: 0.0)
    assert (y == z).all()


def test_one_low_corner_is_filled_whatever_lies_behind():
    x, z, y = filled(lambda x: 0.5 if abs(x - 15) < 0.1 else 3.0, held=lambda x: 0.0)
    assert y.min() > 2.95


def test_a_wall_that_goes_down_with_its_ground_is_left_alone():
    x, z, y = filled(lambda x: notch(x), foot=lambda x: notch(x) - 2, held=lambda x: notch(x))
    assert (y == z).all()


def test_a_wall_under_the_ground_is_not_pulled_out():
    x, z, y = filled(notch, foot=lambda x: notch(x) if abs(x - 15) < 5 else 0.0)
    assert (y == z).all()
