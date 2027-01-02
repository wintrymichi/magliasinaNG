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


def test_a_heap_round_a_buried_roof_goes_a_slope_and_a_road_stay():
    n = 161
    y, x = np.mgrid[0:n, 0:n] * 1.5
    slope = 100 + 0.1 * x
    H = slope + 6 * np.exp(-((x - 120) ** 2 + (y - 120) ** 2) / 12 ** 2)
    B, R = np.zeros((n, n), bool), np.zeros((n, n), bool)
    B[77:84, 77:84] = True
    R[:, 90:93] = True
    top = H.copy()
    foot = np.full((n, n), np.inf)
    foot[80, 80] = 114.0
    assert cg.level_mounds(H, B, R, foot, 1.5) == 1
    assert H[80, 80] == 114.0 and np.abs(H[80, 74] - slope[80, 74]) < 0.5
    assert np.allclose(H[R], top[R]) and np.allclose(H[:40], top[:40]) and (H <= top + 1e-9).all()


def test_every_tube_is_pressed_by_its_own_floor():
    F = np.array([[0.0, 0.0, 100.0], [10.0, 0.0, 100.0]])
    a, b = lt.Press(F, np.array([0.5, 0.5])), lt.Press(F + [0, 0, 50.0], np.array([1.0, 1.0]))
    P = np.array([[5.0, 0.0, 106.3], [5.0, 0.0, 100.2]])
    assert np.allclose(a(P), [-3.0, 0.0]) and np.allclose(b(P), 0)


def test_the_ground_comes_back_to_a_walls_foot_but_not_over_a_floor():
    H0, H = flat(), flat(98.0)
    x = 12 * 1.5 + 0.9
    q = [(x, 1.0, 99.5), (x, 34.0, 99.5), (x, 34.0, 104.5), (x, 1.0, 104.5)]
    W = cg.feet(np.array([(q[0], q[2], q[1]), (q[0], q[3], q[2])]))
    F0 = np.full(H.shape, np.nan)
    F0[:8] = 98.5
    assert cg.feet_back(H, H0, W, F0, 0.0, 0.0, 1.5) > 0
    g = cg.ground(H, cg.corners(np.full(2, (x - 0.12) / 1.5), np.array([4.5, 16.5])))
    assert abs(g[0] - 98.5) < 0.05 and abs(g[1] - 99.5) < 0.05
    assert (H <= H0).all() and (H[:, :11] == 98).all()


def test_the_edge_of_a_rock_face_is_no_spike():
    H = flat()
    H[:, 12:] = 160.0
    H[6, 11] = 130.0
    assert cg.spikes(H, np.full(H.shape, np.nan)) == 0


def test_a_value_is_worse_only_when_it_grew_clearly():
    import ground_check as gc
    a = {"paved": 1000, "gap": 1000, "spikes": 0}
    assert gc.worse(a, {"paved": 1080, "gap": 1020, "spikes": 9}) == []
    assert gc.worse(a, {"paved": 1200, "gap": 900, "spikes": 40}) == ["paved", "spikes"]
    assert gc.reject(a, {"paved": 0, "gap": 1200, "spikes": 0}) == ["gap"] and gc.reject(a, {"paved": 0, "gap": 1101, "spikes": 0}) == ["gap"]
    assert gc.reject({"paved": 5000, "gap": 300}, {"paved": 0, "gap": 380}) == []
    assert gc.surface("roads/surfaces", "mp_asphalt_1") == "paved" and gc.surface("roads/sidewalks", "mp_asphalt_1") == "walk"


def test_the_cap_of_a_tube_goes_under_the_paving_over_it():
    F = np.full((40, 40), -np.inf)
    F[:, :20] = 100.0                       # paving up to x = 7.5
    V = np.array([[2, 2, 100.3], [6, 2, 100.4], [2, 6, 100.2], [12, 2, 100.5]], float)
    z = cg.under_floor(V, np.array([[0, 1, 2], [1, 3, 2]]), F, 0.0, 0.0)
    assert (z[:3] < 100).all() and z[3] >= 100.5 - cg.CAP_BESIDE
    far = cg.under_floor(V + [0, 0, 5.0], np.array([[0, 1, 2], [1, 3, 2]]), F, 0.0, 0.0)
    assert (far == V[:, 2] + 5).all()       # a hill over a gallery


def test_a_hedge_on_the_edge_of_a_step_goes_up_and_not_beside_another():
    def ground(x, y):                                   # a step of 5 m that waves round x = 10
        return np.where(np.asarray(x) > 10 + 0.4 * np.cos(np.asarray(y) * 2.1), 105.0, 100.0)
    y = np.arange(0, 20, 2.0)
    x = np.full(10, 10.0)
    row = np.c_[x, y, ground(x, y)]
    yaw = np.full(10, np.pi / 2)
    p, gone = cg.hedges_up(row, yaw, ground)
    assert np.ptp(row[:, 2]) == 5 and not gone.any() and (p[:, 0] <= 11.0).all() and np.allclose(p[:, 2], 104.8)
    flat_row = np.c_[x + 1, y, np.full(10, 105.0)]
    p, gone = cg.hedges_up(np.r_[row, flat_row], np.r_[yaw, yaw + np.pi], ground)
    assert gone[:10].all() and not gone[10:].any() and np.allclose(p[10:], flat_row)
    slope = np.c_[x, y, 100 + 0.5 * y]
    p, gone = cg.hedges_up(slope, yaw, ground)
    assert np.allclose(p, slope) and not gone.any()
