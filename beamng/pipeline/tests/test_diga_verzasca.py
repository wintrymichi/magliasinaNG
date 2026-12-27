"""diga_verzasca.py and diga_dintorni.py: the shape of the dam and what goes out of the level under it."""
import json
import os

import numpy as np
import shapely

import diga_dintorni as side
import diga_verzasca as dv
import finish_guard
import zone_steps

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "dati")


def test_the_body_has_the_published_thickness():
    a = np.linspace(dv.GATES[0][1], dv.GATES[1][0], 30)
    t = lambda z: dv.lake_side(a, z) - dv.valley_side(a, z)
    assert (t(dv.CREST) > 6.5).all() and (t(dv.CREST) < 10).all()
    assert (np.abs(t(dv.FOOT) - 25.5) < 2).all()
    thick = np.array([t(z).mean() for z in np.linspace(dv.FOOT, dv.CREST, 40)])
    assert (np.diff(thick) < 0).all()


def test_the_slides_step_down_to_their_lips():
    for side in (0, 1):
        assert (np.diff(dv.LIP_D) < 0).all() and (np.diff(dv.LIP_Z[side]) < 0).all()
        for k in range(dv.OPENINGS):
            c = dv.slide(side, k)
            assert np.allclose(c[0], (-2.0, dv.SILL)) and np.allclose(c[-1], (dv.LIP_D[k], dv.LIP_Z[side][k]))
            assert (np.diff(c[:, 0]) < 0).all()
            a = dv.GATES[side][0] + (dv.GATES[side][1] - dv.GATES[side][0]) * ((k + 0.5) / 6 if side == 0 else (5.5 - k) / 6)
            lip, z = dv.slides_at(a, -10.0)                           # the bank's slide is number 0 on both sides
            assert lip == dv.LIP_D[k] and abs(z - dv.slide_z(side, k, -10.0)) < 1e-9


def test_the_crest_meets_the_roads_and_is_level_between():
    d = np.linspace(-1, 4.5, 12)
    for (z0, k), end in zip(dv.LEAN, dv.ENDS):
        assert np.allclose(dv.deck(end, d), z0 + k * d)
    assert np.allclose(dv.deck(dv.MID, d), dv.CREST + dv.DECK_LIFT)
    a = np.linspace(*dv.ENDS, 2000)                                   # no step a wheel would feel
    for q in d:
        z = dv.deck(a, q)
        assert np.abs(np.diff(z) / (np.diff(a) * np.pi / 180 * dv.R)).max() < 0.06


def test_what_goes_and_what_stays():
    p = lambda a, d, z: np.array([[*(float(v) for v in dv.xy(a, d)), z]])
    assert dv.old_pieces(p(84, 0, 473.5))[0] and dv.old_pieces(p(84, -8, 380))[0]        # the old crest, the old front
    assert not dv.old_pieces(p(84, -40, 300))[0]                                          # the valley
    for a, d in ((38, 0), (129, 1), (131, -3)):                                           # the roads that arrive
        assert not dv.old_pieces(p(a, d, 473.4))[0]
    assert dv.old_pieces(p(131, 5, 474))[0]                                               # the torn lay-by


def test_the_terrain_never_comes_out_of_the_dam():
    """Also as the game draws it from afar (every 2nd, 4th vertex), on a level whose old crest is a plateau 14 m out."""
    from scipy.ndimage import map_coordinates
    sq = 1.5
    X, Y = np.meshgrid(np.arange(-2260, -1790, sq), np.arange(22500, 22790, sq))
    a, d = dv.polar(X, Y)
    foot = lambda a: np.interp(a, (40, 53, 74, 84, 90, 114, 127), (430, 400, 325, 264, 300, 395, 445))
    H = np.where(d > 12, 416.0, np.where(d > -14.5, 473.4, foot(a)))
    N, _ = dv.core(a, d, H, foot(a))
    assert np.array_equal(N[d > 40], H[d > 40]) and np.array_equal(N[d < -42], H[d < -42])
    q = np.linspace(54.2, 112.3, 300)
    q, z = np.meshgrid(q, np.linspace(262, 470, 60), indexing="ij")
    f, w = np.meshgrid(np.linspace(41, 126, 400), np.linspace(-30, 5, 70), indexing="ij")
    lip, floor = dv.slides_at(f, w)
    on = dv.in_gate(f, -0.2) & (w > lip + 0.3)
    floor = np.where(w > -2, dv.SILL - 1, floor)
    for k in (1, 2, 4):
        for o in range(0, k, max(1, k // 2)):
            at = lambda x, y: map_coordinates(N[o::k, o::k], [((y - 22500) / sq - o) / k, ((x + 2260) / sq - o) / k], order=1, mode="nearest")
            out = at(*dv.xy(q, dv.valley_side(q, z) - 0.2)) - z      # over the front of the arch: only the ground at its foot
            assert out[z > foot(q) + 12].max() < 0
            assert (at(*dv.xy(f, w)) - floor)[on].max() < 0


def test_the_lake_ends_inside_the_body():
    strips = dv.pieces(-2150.0, -1900.0, 23000.0)
    assert strips[0][0] == -2150.0 and strips[-1][1] == -1900.0
    for x0, x1, y0, _ in strips:
        a, d = dv.polar(np.linspace(x0, x1, 20), np.full(20, y0))
        k = (a > dv.ENDS[0]) & (a < dv.ENDS[1])
        assert (d[k] > dv.valley_side(a, 417.0)[k]).all() and (d[k] < dv.lake_side(a, 417.0)[k]).all()


def test_paint_lies_on_the_car_park():
    side.SURFACE.clear()
    z = lambda x, y: 470 + 0.05 * (x + 1840) + 0.07 * (y - 22540)
    c = [(-1846, 22500), (-1828, 22500), (-1828, 22578), (-1846, 22578)]
    t = np.array([[(*c[i], z(*c[i])) for i in k] for k in ((0, 1, 2), (0, 2, 3))], float)
    side.keep_surface(t)
    assert abs(side.lot_z(-1840, 22530) - z(-1840, 22530)) < 1e-6
    assert abs(side.lot_z(-1850, 22500) - z(-1846, 22500)) < 1e-6          # beside it: the nearest corner
    side.SURFACE.clear()


def test_the_place_is_known_to_the_build():
    place = next(p for p in json.load(open(os.path.join(DATI, "luoghi_ticino.json")))["places"] if p["kind"] == "diga")
    assert shapely.Polygon(place["poly"]).symmetric_difference(dv.footprint()).area < 5
    assert "diga_verzasca" in finish_guard.STEPS
    box = shapely.box(*zone_steps.PLACES["diga_verzasca"][0])
    assert box.contains(shapely.Polygon(side.WALL)) and box.contains(shapely.MultiPoint([p[:2] for p in side.EDGE]))
    x, y = dv.xy(np.linspace(*dv.ENDS, 50), 0.0)
    assert box.contains(shapely.MultiPoint(np.c_[x, y]))
