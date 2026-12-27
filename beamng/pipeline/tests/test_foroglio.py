"""Foroglio and its waterfall by hand (step foroglio): the pieces build and stand in their place, the water lies on the rock and never runs
uphill, and the step does nothing elsewhere.

    python -m pytest beamng/pipeline/tests/test_foroglio.py
"""
import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import case_kit as ck  # noqa: E402
import foroglio  # noqa: E402
import foroglio_cascata as fc  # noqa: E402
import foroglio_case as fh  # noqa: E402
import foroglio_dati as fd  # noqa: E402
import foroglio_kit as fk  # noqa: E402
import foroglio_piazza as fp  # noqa: E402
import luoghi  # noqa: E402
import mogno_case as mh  # noqa: E402
import shapely  # noqa: E402
import zone_steps  # noqa: E402
from airolo import Pictures, finestre, pack  # noqa: E402
from PIL import Image  # noqa: E402


@pytest.fixture(scope="module")
def built():
    rng, P = np.random.default_rng(1), Pictures()
    finestre(P, rng)
    mh.pictures(P, rng)
    for k in ("affresco", "ins_froda", "ins_risto", "lavagna"):
        P.put(k, Image.new("RGBA", (90, 60), (90, 60, 40, 255)))
    A, _ = pack(P)
    H = [(np.mean(h["poly"], 0), np.reshape(h["roof"], (-1, 3))[:, 2].min() - 4.0) for h in fk.PAESE.data()["case"].values()]
    C, Z = np.array([c for c, _ in H]), np.array([z for _, z in H])

    def g(x, y):
        """A slope that lies some 4 m under the eaves of the nearest house."""
        w = 1 / np.maximum(np.hypot(*(C - [x, y]).T), 0.5) ** 3
        return float(w @ Z / w.sum())
    fp.Piazza.Z = {k: lambda u, v: np.full(np.shape(u), 690.0) for k in ("lane", "square")}
    fp.Piazza.LANE, fp.Piazza.YARD = shapely.LineString(fp.LANES[0][0]).buffer(0.8), fp.TERRACE
    out = []
    for c in [*fp.PARTS, *fh.CASE]:
        b = c()
        b.m, b.d = ck.Mesh(b.F), ck.Mesh(b.F)
        b.build(A, g)
        out.append(b)
    return out


@pytest.fixture(scope="module")
def rock():
    """The rock over a ground that is the survey's own, or a plane where it has none."""
    h, _ = fc.Cascata.read()

    def g(x, y):
        j, i = ((np.asarray(v) - o) / fd.CELL for v, o in ((y, fd.Y0), (x, fd.X0)))
        z = h[np.clip(j.astype(int), 0, len(h) - 1), np.clip(i.astype(int), 0, len(h) - 1)]
        return np.where(z > 0, z, 700.0)
    return fc.Cascata(g)


def test_what_it_cuts_lies_in_the_place():
    x0, y0, x1, y1 = zone_steps.PLACES["foroglio"][0]
    assert shapely.box(x0, y0, x1, y1).contains(fd.AREA)
    for c in fh.CASE:
        b = c()
        P = b.F.W(*shapely.get_coordinates(b.outline()).T, 0.0)
        assert P[:, 0].min() > x0 and P[:, 1].min() > y0 and P[:, 0].max() < x1 and P[:, 1].max() < y1, c.__name__


def test_every_piece_builds(built):
    for b in built:
        for mesh in (b.m, b.d):
            for p in mesh.parts.values():
                P, N = (np.array(p[k]).reshape(-1, 3) for k in (0, 1))
                assert np.isfinite(P).all() and np.isfinite(N).all() and 675 < P[:, 2].min() and P[:, 2].max() < 724, type(b).__name__


def test_no_wall_stands_through_its_roof():
    for c in fh.CASE:
        b = c()
        if not isinstance(b, fh.Rustico) or isinstance(b, fh.Oratorio):
            continue
        for s in mh.gk.sides(mh.gk.ccw(b.P)):
            if s.L < 0.5:
                continue
            z = np.array([b.roof.near(s, t) for t in np.arange(0.1, s.L - 0.1, 0.1)], float)
            assert not ((z[1:-1] - z[:-2] > 0.3) & (z[1:-1] - z[2:] > 0.3)).any() and z.max() < b.roof.T[..., 2].max() + 0.05, (b.N, s.a)


def test_places_name_every_house():
    P = [p for p in json.load(open(luoghi.PLACES))["places"] if p["kind"] == "foroglio"]
    U = shapely.unary_union([luoghi.outline(p) for p in P]).buffer(0.2)
    for h in fk.PAESE.data()["case"].values():
        assert shapely.Polygon(h["poly"]).within(U)
    assert set(fh.TABLE) == {int(k) for k in fk.PAESE.data()["case"]} - {23}


def test_the_lanes_stay_out_of_the_houses():
    walls = shapely.unary_union([shapely.Polygon(p).buffer(-0.6) for p in foroglio.houses()])
    for p, _ in fp.LANES:
        assert shapely.LineString(p).intersection(walls).length < 0.5, p[0]
    assert fp.SQUARE.is_valid and fp.TERRACE.is_valid


def test_the_railing_replaces_the_parapets_only():
    e = (fp.B1 - fp.B0) / np.hypot(*(fp.B1 - fp.B0))
    n = np.array([-e[1], e[0]])
    at = lambda s, t, z: np.array([[*(fp.B0 + s * e + (t + fp.MIDDLE) * n + fk.ORIGIN), np.interp(s, fp.DECK[:, 0], fp.DECK[:, 1]) + z]])
    for s in (3.0, 18.0, 34.0):
        assert fp.old_parapets(at(s, 1.3, 0.6), "roads/surfaces").all() and fp.old_parapets(at(s, -1.3, -0.3), "roads/surfaces").all()
        assert not fp.old_parapets(at(s, 0.6, 0.0), "roads/surfaces").any() and not fp.old_parapets(at(s, 1.3, 0.6), "walls").any()


def test_the_water_runs_down_over_the_rock(rock):
    c, _ = fc.fall_line()
    assert (np.diff(c[:, 2]) < 0).all() and 95 < c[0, 2] - c[-1, 2] < 115
    z = rock.at(c[:, 0], c[:, 1])
    assert (c[:, 2] - z > 0.05).all()                             # nowhere behind its cliff
    w = rock.way
    assert (np.diff(w[:, 2]) <= 1e-6).all() and abs(w[0, 2] - fd.FALL[-1, 1]) < 1.0
    k = rock.at(w[:, 0], w[:, 1])
    k = np.where(np.isnan(k), w[:, 2] - 1, k)
    assert (w[:, 2] - k > 0).mean() > 0.95


def test_the_rock_is_closed_and_in_its_area(rock):
    assert rock.inside.sum() * fd.CELL ** 2 > 0.95 * fd.AREA.area
    for name, (mb, o) in fc.water(rock).items():
        assert mb.triangle_count() > 0 and shapely.Point(o[:2]).distance(fd.AREA) < 30, name


def test_the_pictures_of_the_water_have_their_opacity_apart():
    P = fc.pictures()
    for m in fc.materials():
        s = m["Stages"][0]
        for k in ("baseColorMap", "opacityMap"):
            if k in s:
                assert s[k].rsplit(f"t_{fc.GROUP}_", 1)[1][:-4] in P
        assert m.get("translucent", False) == ("opacityMap" in s)
    assert all(im.mode != "RGBA" for im in P.values())


def test_nothing_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [])
    assert foroglio.foroglio_step(str(tmp_path)) is None and not os.listdir(tmp_path)


def test_nothing_on_a_level_that_has_it(tmp_path, monkeypatch):
    monkeypatch.setattr(luoghi, "places", lambda kind: [1])
    d = tmp_path / "levels" / foroglio.LEVEL_NAME / "art" / "shapes" / foroglio.GROUP
    d.mkdir(parents=True)
    assert foroglio.foroglio_step(str(tmp_path)) is None and not os.listdir(d)
