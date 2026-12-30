"""lines_photo and lines_chain on a drawn photo: the lines come back where they were painted."""

import cv2
import numpy as np

import lines_chain as lc
import lines_photo as lp

N = 700                # px of 0.1 m


def _strip(im, P, a, b, w=.15):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = np.linspace(a, b, max(int((b - a) / .2), 2))
    Q = np.column_stack([np.interp(s, L, P[:, i]) for i in (0, 1)])
    d = np.gradient(Q, axis=0)
    d /= np.hypot(*d.T)[:, None]
    n = np.column_stack([-d[:, 1], d[:, 0]]) * w / 2
    q = np.concatenate([Q + n, (Q - n)[::-1]]) * 40
    cv2.fillPoly(im, [np.round(np.column_stack([q[:, 0], N * 4 - q[:, 1]]) * 16).astype(np.int32)], 205, cv2.LINE_AA, 4)


def _road(P):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    T = np.gradient(P, axis=0)
    return {"X": P, "T": T / np.hypot(*T.T)[:, None], "s": L, "w": np.full(len(P), 8.), "one": False}


def test_lines_come_back(tmp_path):
    x = np.arange(0, 70, .25)
    line = [np.column_stack([x, 0 * x + y]) for y in (62., 52., 42.)]
    a = np.linspace(-.2, np.pi + .2, 200)
    bend = np.column_stack([35 + 12 * np.cos(a), 12 + 12 * np.sin(a)])
    im = np.full((N * 4, N * 4), 118, np.float32)
    _strip(im, line[0], 9, 60)
    for k in range(6):
        _strip(im, line[1], 9 + 9 * k, 12 + 9 * k)
    for o in (-.18, .18):
        _strip(im, line[2] + [0, o], 9, 60)
    for k in range(5):
        _strip(im, bend, 3 + 9 * k, 6 + 9 * k)
    im = cv2.GaussianBlur(cv2.resize(im, (N, N), interpolation=cv2.INTER_AREA), (0, 0), .6) + np.random.default_rng(1).normal(0, 2, (N, N))
    im = np.repeat(im.clip(0, 255).astype(np.uint8)[..., None], 3, 2)
    road = np.ones((N, N), bool)
    P, T = lp.look(im, road)
    cv = lp.Canvas((0, 0, N / 10, N / 10), str(tmp_path))
    cv.lg[:] = (P.lg * 45).clip(0, 255).astype(np.uint8)
    cv.q[:] = (np.where(P.thing, 0, P.grey) * 120).astype(np.uint8) + 128
    T = [(np.column_stack([(t[:, 0] + .5) * .1, N / 10 - (t[:, 1] + .5) * .1, t[:, 2]]), f) for t, f in T]
    out = lc.export(lc.lines(T, cv, lc.Axes([_road(p) for p in (*line, bend)])))
    at = lambda y: [r for r in out if np.ptp([q[1] for q in r["p"]]) < .3 and abs(r["p"][0][1] - y) < .5]
    paint = lambda R: sum(b - a for r in R for a, b in r["on"])
    assert [len(at(y)) for y in (62, 52, 42)] == [1, 1, 2]
    assert at(62)[0]["k"] == "solid" and abs(paint(at(62)) - 51) < 1 and abs(at(62)[0]["p"][0][1] - 62) < .05
    assert len(at(52)[0]["on"]) == 6 and abs(paint(at(52)) - 18) < 1.5
    assert abs(abs(at(42)[0]["p"][0][1] - at(42)[1]["p"][0][1]) - .36) < .1
    arc = [r for r in out if max(q[1] for q in r["p"]) < 30]
    assert sum(len(r["on"]) for r in arc) == 5 and abs(paint(arc) - 15) < 2
    q = np.concatenate([r["p"] for r in arc])
    assert np.abs(np.hypot(q[:, 0] - 35, q[:, 1] - 12) - 12).max() < .15


def _photo(tmp_path, im):
    im = cv2.GaussianBlur(cv2.resize(im, (N, N), interpolation=cv2.INTER_AREA), (0, 0), .6) + np.random.default_rng(1).normal(0, 2, (N, N, 3))
    P, _ = lp.look(im.clip(0, 255).astype(np.uint8), np.ones((N, N), bool))
    cv = lp.Canvas((0, 0, N / 10, N / 10), str(tmp_path))
    cv.lg[:] = (P.lg * 45).clip(0, 255).astype(np.uint8)
    cv.q[:] = (np.where(P.thing, 0, P.grey) * 120).astype(np.uint8) + 128
    return cv


def test_edge_line_beside_the_grass_is_read_and_a_bare_edge_is_not(tmp_path):
    x = np.arange(0, 70, .25)
    mid = np.column_stack([x, 0 * x + 35])
    im = np.empty((N * 4, N * 4, 3), np.float32)
    im[:] = (45, 95, 70)                                                    # a meadow
    im[int((70 - 39) * 40):int((70 - 31) * 40)] = 118                       # 8 m of asphalt
    white = np.zeros(im.shape[:2], np.float32)
    _strip(white, mid + [0, 3.85], 0, 69)
    im[white > 100] = 205
    out = lc.export([], _photo(tmp_path, im), lc.Axes([_road(mid)]))
    assert len(out) == 1 and out[0]["k"] == "solid" and out[0]["c"] == "w"
    P = np.array(out[0]["p"])
    assert np.abs(P[:, 1] - 38.85).max() < .12 and lc._painted(out[0]) > 55


def test_two_roads_share_an_edge_and_only_the_rest_is_added():
    from scipy.spatial import cKDTree
    a = {"p": [[0, 0], [20, 0]], "on": [[0, 20]]}
    b = {"p": [[10, .2], [40, .2]], "on": [[0, 30]]}
    (r,) = lc._off(b, cKDTree(lc._dots(a)), .6)
    assert 9.9 < r["on"][0][0] < 11 and r["on"][0][1] == 30


def test_no_short_bits_on_a_track_far_from_the_road():
    x = np.arange(0, 70, .5)
    track, road = _road(np.column_stack([x, 0 * x + 10])), _road(np.column_stack([x, 0 * x + 50]))
    track["w"] = np.full(len(x), 3.5)
    bit = lambda y: {"p": [[30, y], [34, y]], "on": [[0, 4]]}
    out = lc._no_tracks([bit(10), bit(50)], lc.Axes([track, road]))
    assert [r["p"][0][1] for r in out] == [50]


def test_dashes_far_from_the_middle_of_the_map_stay_straight():
    """The spline pulled its unseen points to (0, 0): at (6500, 39800) a lane line strayed by 4 m."""
    s = np.arange(0, 100, lc.STEP)
    P = np.column_stack([6500 + .5 * s, 39800 + .866 * s])
    for lam in (12.0, 2.5):
        assert np.abs(lc.fair(P, (s % 18 < 5).astype(float), lam) - P).max() < .02


def test_a_photo_of_25_cm_is_told_from_one_of_10():
    import cv2
    im = cv2.GaussianBlur(np.random.default_rng(3).normal(120, 30, (600, 600)).astype(np.float32), (0, 0), .6)
    small = cv2.resize(im, (240, 240), interpolation=cv2.INTER_AREA)
    assert not lp.is_soft(im)
    assert lp.is_soft(cv2.resize(small, (600, 600), interpolation=cv2.INTER_CUBIC))
