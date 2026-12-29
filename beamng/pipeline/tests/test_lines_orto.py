"""lines_orto.py: the old paint goes where the photo sees the road and stays where it does not, the new paint lies on the right level."""
import numpy as np
import pytest
import shapely
import lines_orto as lo
import straight_lines as sl


def plate(x0, y0, x1, y1, z, n=1):
    X = np.linspace(x0, x1, n + 1)
    return np.concatenate([[[[a, y0, z], [b, y0, z], [b, y1, z]], [[a, y0, z], [b, y1, z], [a, y1, z]]] for a, b in zip(X[:-1], X[1:])]).astype(float)


def strip(x0, x1, y, z=0.0, w=0.15, step=0.5):
    n = int(round((x1 - x0) / step))
    return plate(x0, y - w / 2, x1, y + w / 2, z + lo.LIFT, n)


def seen(x0=0, x1=100, y0=-10, y1=10):
    """A mask of 200 x 40 m from (-50, -20), open in the box."""
    m = np.zeros((40, 200), bool)
    m[int(y0) + 20:int(y1) + 20, int(x0) + 50:int(x1) + 50] = True
    return lo.Seen.pack(m, -50.0, -20.0)


def data(lines=(), polys=(), **box):
    return {"lines": [{"c": "w", "w": 0.15, "k": "solid", "p": p, "on": on} for p, on in lines],
            "polys": [{"c": "w", "t": "stop", "p": p} for p in polys], "seen": seen(**box)}


ROAD = lo.Ground(plate(-50, -8, 150, 8, 0.0, 20), np.zeros((0, 3, 3)))
NONE = np.zeros((0, 3, 3))


def length(T):
    return sl.area_of(T).sum() / 0.15


def test_the_mask_comes_back():
    s = lo.Seen(seen(0, 100))
    assert s.at([0.5, 99.5, 100.5, -0.5, 9999], [0, 0, 0, 0, 0]).tolist() == [True, True, False, False, False]


def test_seen_paint_goes_hidden_paint_stays_with_a_square_end():
    W, _, rep = lo.paint(strip(-40, 60, 2.0), NONE, data(), ROAD)
    assert W[:, :, 0].min() == pytest.approx(-40, abs=0.05) and -1.2 < W[:, :, 0].max() < 0.6
    e = W.reshape(-1, 3)
    assert np.ptp(e[e[:, 0] > e[:, 0].max() - 0.01, 1]) == pytest.approx(0.15, abs=0.01)
    assert rep["white"]["cut"] == 1


def test_a_car_does_not_leave_a_stub():
    d = data()
    s = lo.Seen(d["seen"])
    s.m[:, 70:75] = False
    d["seen"] = lo.Seen.pack(s.m, -50.0, -20.0)
    assert not len(lo.paint(strip(5, 60, 2.0), NONE, d, ROAD)[0])


def test_the_old_line_is_led_to_the_new_one():
    W, _, rep = lo.paint(strip(-40, 60, 2.0), NONE, data([([[0, 2.5], [90, 2.5]], [[0, 90]])]), ROAD)
    P = W.reshape(-1, 3)
    at = lambda x: P[np.abs(P[:, 0] - x) < 0.3, 1].mean()
    assert at(-30) == pytest.approx(2.0, abs=0.02) and at(-0.5) == pytest.approx(2.5, abs=0.06) and at(40) == pytest.approx(2.5, abs=0.01)
    assert rep["white"]["led"] == 1
    assert length(W) == pytest.approx(130, abs=1.5)


def test_paint_under_a_bridge_stays_and_a_line_on_it_keeps_its_level():
    G = lo.Ground(np.concatenate([plate(-50, -8, 150, 8, 0.0, 20), plate(40, -15, 50, 15, 6.0, 2)]), NONE)
    W, _, _ = lo.paint(strip(0, 100, 0.0), NONE, data([([[5, 0], [95, 0]], [[0, 90]])]), G)
    assert W[:, :, 2].max() < 1                               # the line on the road below goes on under the bridge
    across, _, _ = lo.paint(strip(-40, -30, 0.0), NONE, data([([[45, -14], [45, 14]], [[0, 28]])], x0=-10), G)
    top = across[across[:, :, 0].min(1) > 0]
    assert len(top) and np.allclose(top[:, :, 2], 6 + lo.LIFT)


def test_a_line_under_the_kerb_moves_onto_the_asphalt():
    G = lo.Ground(plate(-50, -8, 150, 8, 0.0, 20), plate(-50, 3, 150, 8, 0.12, 4))
    W, _, _ = lo.paint(strip(-40, -30, 0.0), NONE, data([([[5, 3.1], [95, 3.1]], [[0, 90]])], x0=-20), G)
    new = W[W[:, :, 0].min(1) > 0]
    assert length(new) == pytest.approx(90, abs=1.5) and new[:, :, 1].max() < 3.0


def test_crossings_keep_their_bars_and_the_lines_stop():
    Y = np.concatenate([plate(20, y - 0.25, 24, y + 0.25, lo.LIFT) for y in np.arange(-4, 4.5, 1.0)])
    W, Y2, _ = lo.paint(strip(-40, -30, 0.0), Y, data([([[0, 1], [60, 1]], [[0, 60]])], x0=-20), ROAD)
    assert len(Y2) == len(Y)
    x = W[:, :, 0]
    assert not ((x.min(1) < 23.5) & (x.max(1) > 20.5)).any()


def test_a_stop_line_and_a_dash_pattern():
    p = [[30, -3], [30.5, -3], [30.5, 0], [30, 0]]
    W, _, rep = lo.paint(strip(-40, -30, 0.0), NONE, data([([[0, 2], [60, 2]], [[a, a + 3] for a in range(0, 54, 9)])], [p], x0=-20), ROAD)
    new = W[W[:, :, 0].min(1) > -1]
    assert sl.area_of(new).sum() == pytest.approx(6 * 3 * 0.15 + 1.5, abs=0.05)
    assert rep["laid_w_m"] == 18


def test_words_stay():
    ring = lambda x: shapely.box(x, 0, x + 0.6, 1.6).difference(shapely.box(x + 0.15, 0.15, x + 0.45, 1.45))
    T = np.concatenate([sl.polygon_tris(ring(20 + k * 0.8), 0.0, ROAD.S) for k in range(4)])
    assert len(lo.paint(T, NONE, data(), ROAD)[0]) == len(T)
    assert not len(lo.paint(sl.polygon_tris(shapely.box(20, 0, 20.5, 3), 0.0, ROAD.S), NONE, data(), ROAD)[0])


def test_no_survey_no_change(tmp_path, monkeypatch):
    monkeypatch.setattr(lo, "FOLDER", str(tmp_path))
    assert lo.load("ti_9_9", str(tmp_path)) is None
