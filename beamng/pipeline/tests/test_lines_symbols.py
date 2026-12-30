"""lines_symbols on a drawn photo: the signs come back where they were painted."""
import types
import cv2
import numpy as np
import lines_symbols as ls
from scipy.spatial import cKDTree


def _canvas(polys, n=600, ground=120, paint=200):
    im = np.full((n * 4, n * 4), ground, np.float32)
    for p in polys:
        q = np.asarray(p, float) / ls.PX * 4
        cv2.fillPoly(im, [np.round(np.column_stack([q[:, 0], n * 4 - q[:, 1]])).astype(np.int32)], paint)
    im = cv2.GaussianBlur(cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA), (0, 0), .7) + np.random.default_rng(1).normal(0, 2, (n, n))
    m = n * ls.PX
    cv = types.SimpleNamespace(x0=0., y0=0., x1=m, y1=m, w=n, h=n, lg=(np.log(im) * 45).astype(np.uint8), q=np.full((n, n), 128 + 120, np.uint8),
                               color=np.zeros((n, n), np.uint8))
    for f in ("quality", "sample"):
        setattr(cv, f, types.MethodType(getattr(ls.lp.Canvas, f), cv))
    return cv


def _axes():
    s = np.arange(0, 60, .25)
    X = np.concatenate([np.column_stack([s, 0 * s + 30]), np.column_stack([0 * s + 40, s])])
    return types.SimpleNamespace(X=X, T=np.repeat([[1., 0], [0, 1.]], len(s), 0), road=np.repeat([0, 1], len(s)), half=np.full(2 * len(s), 4.), kd=cKDTree(X))


def test_signs_come_back():
    arrow = ls.place(np.asarray(ls.ARROWS["left"]), 10, 28, 0)
    stop = [(33, 26), (33.5, 26), (33.5, 30), (33, 30)]
    chunks = [[(33 + d, y), (33.5 + d, y), (33.5 + d, y + .7), (33 + d, y + .7)] for y, d in zip(np.arange(30.3, 33.6, .95), (0, .1, -.1, 0), strict=True)]
    row = [[(x, 45), (x + .5, 45), (x + .25, 45.65)] for x in 37 + .75 * np.arange(8)]
    out = ls.symbols(_canvas([arrow, stop, *chunks, *row]), [], None, _axes())
    by = {t: [np.asarray(p["p"]) for p in out if p["t"] == t] for t in ("arrow", "stop", "tooth", "triangle", "hatch")}
    assert [len(by[t]) for t in ("arrow", "tooth", "triangle", "hatch")] == [1, 8, 0, 0]
    assert np.abs(by["arrow"][0] - arrow).max() < .15
    assert np.abs(np.sort([p[:, 0].mean() for p in by["tooth"]]) - (37.25 + .75 * np.arange(8))).max() < .1
    assert len(by["stop"]) == 1                                          # whole in one lane, broken in the other
    assert np.abs(by["stop"][0].min(0) - [33, 26]).max() < .3 and np.abs(by["stop"][0].max(0) - [33.5, 33.85]).max() < .35


def test_filled_wedge_but_no_van():
    row = [[(x, 45), (x + .5, 45), (x + .25, 45.65)] for x in 37 + .75 * np.arange(8)]
    wedge = [(28, 31), (33, 31.7), (33, 30.3)]
    out = [(16, 30.9), (28, 30.9), (28, 31.1), (16, 31.1)]               # the outline that runs into its tip
    van = [(44, 34), (46, 34), (46, 39), (44, 39)]
    N = [np.asarray(p["p"]) for p in ls.symbols(_canvas([wedge, out, van, *row], ground=160, paint=225), [], None, _axes()) if p["t"] == "nose"]
    assert len(N) == 1
    assert np.hypot(*(N[0].mean(0) - [31, 31])) < 1.2 and 30.2 < N[0][:, 1].min() and N[0][:, 1].max() < 31.8


def test_a_sign_gantry_and_an_edge_line_are_no_symbols():
    from scipy.spatial import cKDTree
    s = np.arange(-30, 30, .25)
    axes = types.SimpleNamespace(T=np.repeat([[1., 0]], len(s), 0), kd=cKDTree(np.column_stack([s, 0 * s])))
    line = lambda y, a=-30, b=30: {"k": "solid", "p": [[a, y], [b, y]], "on": [[0, b - a]]}
    box = lambda x0, y0, x1, y1, t: {"t": t, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}
    gantry, edge, nose = box(0, -5, .5, 5, "stop"), box(5, 2.8, 12, 3.2, "nose"), box(5, -1, 9, .4, "nose")
    lines = [line(-3), line(0), line(3)]
    assert ls.sane([gantry, edge, nose], lines, axes) == [nose]
    assert ls.sane([gantry], [line(-3), line(0, -30, 0)], axes) == [gantry]             # the lines end at a stop line
    assert ls.sane([box(0, 1, 6, 1.5, "stop")], [], axes) == []                          # along the road
    arrow = {"t": "arrow", "p": [[0, -.1], [5, -.1], [5, .1], [0, .1]]}
    assert ls.sane([arrow], [line(-.9), line(.9)], axes) == [] and ls.sane([arrow], [line(-1.6), line(1.6)], axes) == [arrow]


def test_a_long_hatched_area_on_a_bend_is_read_whole():
    R, bars = 45.0, []                                                    # the bars lean over the lane and turn with the road
    for k in range(20):
        a = .25 + k * (2.1 - .012 * k) / R
        m, u = np.array([12 + R * np.sin(a), 65 - R * np.cos(a)]), np.array([np.cos(a), np.sin(a)])
        d = u * np.cos(.7) + np.array([-u[1], u[0]]) * np.sin(.7)
        bars.append(ls._rect(m, d, 3.0))
    s = np.arange(0, 1.4, .005)
    X = np.column_stack([12 + R * np.sin(s), 65 - R * np.cos(s)])
    axes = types.SimpleNamespace(X=X, T=np.column_stack([np.cos(s), np.sin(s)]), road=np.zeros(len(s), int), half=np.full(len(s), 6.), kd=cKDTree(X))
    H = np.array([np.mean(p["p"], 0) for p in ls.symbols(_canvas(bars), [], None, axes) if p["t"] == "hatch"])
    far = cKDTree(H).query([b.mean(0) for b in bars])[0]
    assert len(H) == 20 and far.max() < .25
