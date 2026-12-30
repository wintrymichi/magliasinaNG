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
