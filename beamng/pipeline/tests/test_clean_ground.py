"""clean_ground and low_tubes: the ground ends under floors, not through them, blades and spikes go, the rest stays."""
import clean_ground as cg
import low_tubes as lt
import numpy as np

M = 24                      # squares
N = M * cg.SUB
V, U = (a.ravel() for a in np.mgrid[0:N, 0:N])
CS = cg.corners((U + 0.5) / cg.SUB, (V + 0.5) / cg.SUB)
LOW = 0.0


def flat(z=100.0):
    return np.full((M + 1, M + 1), z)


def floor(z, x0=0, x1=N, y0=0, y1=N):
    F = np.full((N, N), np.nan)
    F[y0:y1, x0:x1] = z
    return F.ravel()


def test_both_splits_give_the_vertices_and_the_higher_one_counts():
    H = flat()
    H[3, 4] = 104.0
    g = cg.ground(H, cg.corners(np.array([4.0]), np.array([3.0])))
    assert np.isclose(g[0], 104)
    H = flat()
    H[3, 3] = H[4, 4] = 102.0            # the middle of the square lies on the ridge on one split, in the ditch on the other
    assert np.isclose(cg.ground(H, cg.corners(np.array([3.5]), np.array([3.5])))[0], 102)


def test_ground_through_a_road_goes_under_it_and_leaves_no_ditch_beside():
    H = flat()
    H[10:14, 10:14] = 100.6
    F = floor(100.05, 32, 64, 32, 64)            # a road over a part of the ground, 5 cm over it
    g = cg.ground(H, CS)
    bad = cg.poked(np.where(g > F, F, np.nan), g, N)
    assert bad.any()
    cg.push(H, bad, F, CS, N, LOW, cg.EPS)
    g = cg.ground(H, CS)
    assert np.nanmax((g - F)[np.isfinite(F)]) <= 0.001
    assert H.min() > 99.6 and (H[:7] == 100).all() and (H[:, :7] == 100).all()


def test_a_hill_over_a_gallery_stays():
    g = cg.ground(flat(110.0), CS)
    assert not cg.poked(floor(100.0, 20, 60, 20, 60), g, N).any()


def test_a_blade_before_a_wall_goes_but_not_under_the_walls_foot():
    x = 12 * 1.5 + 0.9                           # a wall in the middle of a square: 100 on the low side, 104 on the high side
    H = flat()
    H[:, 13:] = 104.0
    q = [(x, 1.0, 99.0), (x, 34.0, 99.0), (x, 34.0, 104.5), (x, 1.0, 104.5)]
    T = np.array([(q[0], q[2], q[1]), (q[0], q[3], q[2])])
    W = cg.feet(T)
    assert (W[1][:, 0] < 0).all()                # looks to the low side
    before = cg.ground(H, cg.corners(np.array([(x - 0.12) / 1.5]), np.array([10.0])))[0]
    assert cg.blades(H, W, 0.0, 0.0, 1.5, LOW) > 0
    after = cg.ground(H, cg.corners(np.array([(x - 0.12) / 1.5]), np.array([10.0])))[0]
    assert before > 101.5 and after < 100.5
    assert (H[:, :13] == 100).all() and (H[:, 14:] == 104).all() and H.min() >= 99.0


def test_a_lone_spike_goes_a_ridge_stays():
    H = flat()
    H[5, 5] = 103.0
    H[:, 15] = 103.0
    assert cg.spikes(H, np.full(H.shape, np.nan)) == 1
    assert H[5, 5] == 100 and (H[1:-1, 15] == 103).all()


def test_what_the_groups_are():
    assert cg.kind("roads/surfaces") == "road" and cg.kind("railway") == "rail" and cg.kind("walls") == "wall"
    assert cg.kind("buildings") == "house" and cg.kind("props/lugano") == "place"
    assert cg.kind("props/shore") is None and cg.kind("tunnels") is None


def test_a_tube_is_pressed_under_the_square_but_never_too_low():
    f = np.array([100.0, 100.0, 100.0])
    k = lt.pressed(f, f + 6.8, np.array([108.0, 105.3, 101.0]), lt.CLEAR)
    assert k[0] == 1 and np.isclose(k[1] * 6.8, 5.0) and np.isclose(k[2] * 6.8, lt.CLEAR + lt.SHELL)


def test_plants_go_down_with_the_ground_of_their_own_level():
    class Files:
        def namelist(self):
            return ["levels/z/forest/g.forest4.json", "levels/z/main/items.level.json"]

        def read(self, name):
            return b'{"pos":[5004.5,-2998.5,100.0],"type":"g"}\n{"pos":[5004.5,-2998.5,104.0],"type":"g"}\n{"pos":[5020.0,-2980.0,100.0],"type":"g"}\n'

    class Ter:
        x0, y0, sq, n = 5000.0, -3000.0, 1.5, M + 1
    H1 = flat()
    H1[1, 3] = 99.0
    out, n = cg.forest_changes(Files(), "levels/z", Ter, flat(), H1)
    assert n == 1 and list(out) == ["levels/z/forest/g.forest4.json"]
    rows = out["levels/z/forest/g.forest4.json"].decode().splitlines()
    assert '99.0]' in rows[0] and '104.0]' in rows[1] and '100.0]' in rows[2]
