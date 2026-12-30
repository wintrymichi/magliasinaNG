"""lines_words on a drawn photo: a painted word comes back as clean letters, other paint does not."""
import math
import types
import cv2
import numpy as np
import lines_words as lw


def _canvas(polys, n=300, ground=120, paint=190):
    im = np.full((n * 4, n * 4), ground, np.float32)
    for p in polys:
        q = np.asarray(p, float) / lw.PX * 4
        cv2.fillPoly(im, [np.round(np.column_stack([q[:, 0], n * 4 - q[:, 1]])).astype(np.int32)], paint)
    im = cv2.GaussianBlur(cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA), (0, 0), .7) + np.random.default_rng(1).normal(0, 2, (n, n))
    m = n * lw.PX
    cv = types.SimpleNamespace(x0=0., y0=0., x1=m, y1=m, w=n, h=n, lg=(np.log(im) * 45).astype(np.uint8), q=np.full((n, n), 128 + 120, np.uint8),
                               color=np.zeros((n, n), np.uint8), soft=np.zeros((n // 10, n // 10), np.uint8))
    for f in ("quality", "sample", "blur"):
        setattr(cv, f, types.MethodType(getattr(lw.lp.Canvas, f), cv))
    return cv


def _axes():
    s = np.arange(13.6, 15, .25)
    return types.SimpleNamespace(s=s, X=np.column_stack([s, 0 * s + 15]), T=np.repeat([[1., 0]], len(s), 0), road=np.zeros(len(s), int), half=np.full(len(s), 3.))


def _words(polys, monkeypatch):
    monkeypatch.setattr(lw, "TURNS", (-4, 0, 4))
    monkeypatch.setattr(lw, "LETTERS", ["TRESA", "ZONA", "STOP"])
    return lw.words(_canvas(polys), None, _axes())


def test_words_come_back(monkeypatch):
    a = math.radians(183)                                  # read by who drives west
    got = _words(lw.place("ZONA", 14, 16, a, 1.9, 1.5) + lw.place("30", 16.1, 16.1, a, 1.6, 2.1), monkeypatch)
    assert {p["s"] for p in got} == {"ZONA", "30"} and {p["t"] for p in got} == {"word"} and {p["c"] for p in got} == {"w"}
    for s, x, y in (("ZONA", 14, 16), ("30", 16.1, 16.1)):
        q = np.vstack([p["p"] for p in got if p["s"] == s])
        assert np.hypot(*((q.min(0) + q.max(0)) / 2 - (x, y))) < .15


def test_a_zebra_is_not_a_word(monkeypatch):
    bars = [[(13, y), (16, y), (16, y + .5), (13, y + .5)] for y in np.arange(12, 18, 1.)]
    assert _words(bars, monkeypatch) == []


def test_letters_are_simple_rings():
    from shapely.geometry import Polygon
    for w in ("PONTE", "BASEL", "30"):
        assert all(Polygon(q).is_valid for q in lw.letters(w))
        assert np.vstack(lw.letters(w)).min() > -.01 and np.vstack(lw.letters(w)).max() < 1.01
